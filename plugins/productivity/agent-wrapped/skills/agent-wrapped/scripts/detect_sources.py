#!/usr/bin/env python3
"""Guess which work tools the user has, from MCP server names in local agent config and history.

Usage:
  python3 detect_sources.py [--year 2026] [--out sources.json]

Reads, locally and read-only:
  - MCP server names from ~/.claude.json, ./.mcp.json and ~/.codex/config.toml
  - how often each MCP server was called this year in ~/.claude/projects transcripts
  - which helper CLIs are on PATH (gh, glab)

It only ever outputs server names, categories and counts. Commands, arguments, URLs, headers,
environment variables and project paths in those files are never read into the output, because
that is where tokens live. No network.
"""
import argparse
import collections
import datetime as dt
import glob
import json
import os
import re
import shutil
import sys

CATEGORIES = {
    "chat": ["slack", "teams", "discord", "mattermost", "googlechat", "google-chat", "zulip", "rocketchat"],
    "tickets": ["linear", "jira", "atlassian", "asana", "clickup", "monday", "shortcut", "trello", "height", "youtrack"],
    "code": ["github", "gitlab", "bitbucket", "gitea"],
    "calendar": ["calendar", "gcal", "outlook", "calcom", "cal-com"],
    "meetings": ["fireflies", "gong", "otter", "zoom", "granola", "fathom", "fellow", "tldv", "chorus", "avoma", "grain", "meet"],
    "docs": ["notion", "confluence", "drive", "docs", "coda", "dropbox", "sharepoint", "onedrive", "quip", "slab"],
    "crm": ["hubspot", "salesforce", "pipedrive", "attio", "closeio", "close-crm", "copper", "dynamics"],
    "support": ["zendesk", "intercom", "freshdesk", "pylon", "helpscout", "kustomer"],
    "design": ["figma", "miro", "canva", "whimsical", "excalidraw"],
    "hris": ["humaans", "bamboohr", "hibob", "workday", "rippling", "personio", "deel", "gusto", "factorial", "lattice", "cultureamp"],
    "email": ["gmail", "mail", "superhuman", "fastmail"],
    "analytics": ["posthog", "amplitude", "mixpanel", "analytics", "looker", "metabase", "tableau"],
    "incidents": ["pagerduty", "incident", "opsgenie", "sentry", "datadog", "rootly"],
}
NAME_RX = re.compile(r"mcp__([A-Za-z0-9_.-]+?)__")


def categorise(name):
    low = re.sub(r"[^a-z0-9-]", "", name.lower())
    return sorted({cat for cat, words in CATEGORIES.items() for w in words if w in low}) or ["unknown"]


def names_from_json(path, add, scope):
    try:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        return
    if not isinstance(d, dict):
        return
    servers = d.get("mcpServers")
    for n in servers if isinstance(servers, dict) else {}:
        add(n, scope)
    projects = d.get("projects")
    for proj in projects.values() if isinstance(projects, dict) else []:  # ~/.claude.json keeps per-project servers
        servers = proj.get("mcpServers") if isinstance(proj, dict) else None
        for n in servers if isinstance(servers, dict) else {}:
            add(n, "project")


def codex_server_names(text):
    """Top-level [mcp_servers.<name>] table names. Uses tomllib when present (Python 3.11+); the
    fallback only reads header lines outside multi-line strings, so string contents never count."""
    try:
        import tomllib  # type: ignore[import-not-found]
    except ImportError:
        tomllib = None
    if tomllib is not None:
        try:
            servers = tomllib.loads(text).get("mcp_servers")
        except tomllib.TOMLDecodeError:
            return []
        return list(servers) if isinstance(servers, dict) else []
    names, state = [], None
    for line in text.splitlines():
        if state is None:
            m = SERVER_HEADER.fullmatch(line)
            if m:
                names.append(next(g for g in m.groups() if g is not None))
        state = _toml_scan(line, state)
    return names


# [mcp_servers.<name>] with a bare, "basic" or 'literal' key and the whitespace TOML allows.
# A deeper table such as [mcp_servers.x.env] does not match. Escaped basic keys are skipped.
SERVER_HEADER = re.compile(
    r"""\s*\[\s*mcp_servers\s*\.\s*(?:"([^"\\]+)"|'([^']+)'|([A-Za-z0-9_-]+))\s*\]\s*(?:#.*)?""")


def _toml_scan(line, state):
    """Return the multi-line string state at the end of one TOML line. Comments and the contents
    of every string are skipped, so a quote or bracket inside them never changes the state."""
    i, n = 0, len(line)
    while i < n:
        if state == '"""':
            if line[i] == "\\":
                i += 2
                continue
            if line.startswith('"""', i):
                state, i = None, i + 3
                continue
            i += 1
        elif state == "'''":
            j = line.find("'''", i)
            if j < 0:
                return state
            state, i = None, j + 3
        elif line[i] == "#":
            return state
        elif line.startswith('"""', i) or line.startswith("'''", i):
            state, i = line[i:i + 3], i + 3
        elif line[i] == '"':
            i += 1
            while i < n and line[i] != '"':
                i += 2 if line[i] == "\\" else 1
            i += 1
        elif line[i] == "'":
            j = line.find("'", i + 1)
            i = n if j < 0 else j + 1
        else:
            i += 1
    return state


def plausible_name(name):
    """Server names are short labels. Anything long, sentence-like or token-shaped is dropped, never printed."""
    return (isinstance(name, str) and 0 < len(name) <= 40
            # a label, not a sentence: names come from repository config, which is untrusted
            and re.fullmatch(r"[A-Za-z0-9_.:@/ -]+", name) is not None and name.count(" ") <= 2
            and not re.search(r"(?<![A-Za-z0-9])(?:sk-|gh[pousr]_|github_pat_|xox[a-z]-|AKIA|AIza|glpat-|lin_api_|ntn_|secret_)", name)
            and not re.fullmatch(r"(?=.*\d)(?=.*[A-Za-z])[A-Za-z0-9_.-]{24,}", name))


def names_from_codex(path, add):
    try:
        with open(path, encoding="utf-8") as f:
            text = f.read()
    except (OSError, UnicodeDecodeError):
        return
    for name in codex_server_names(text):
        add(name, "codex")


def local_year(ts):
    """Year of an ISO timestamp in local time, matching collect_stats.py, or None."""
    try:
        return dt.datetime.fromisoformat(str(ts).replace("Z", "+00:00")).astimezone().year
    except ValueError:
        return None


def tool_names(record):
    """Yield the names of tool calls in one transcript record, never their arguments."""
    msg = record.get("message") if isinstance(record, dict) else None
    content = msg.get("content") if isinstance(msg, dict) else None
    for block in content if isinstance(content, list) else []:
        if isinstance(block, dict) and block.get("type") == "tool_use" and isinstance(block.get("name"), str):
            yield block["name"]


def usage_counts(claude_dir, year):
    counts = collections.Counter()
    for f in glob.glob(os.path.join(claude_dir, "projects", "**", "*.jsonl"), recursive=True):
        try:
            with open(f, encoding="utf-8", errors="ignore") as fh:
                for line in fh:
                    if '"tool_use"' not in line:
                        continue
                    try:
                        record = json.loads(line)
                    except ValueError:
                        continue
                    if not isinstance(record, dict) or local_year(record.get("timestamp")) != year:
                        continue
                    for name in tool_names(record):
                        m = NAME_RX.match(name)
                        if m:
                            counts[m.group(1)] += 1
        except OSError:
            continue
    return counts


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--year", type=int, default=dt.date.today().year)
    p.add_argument("--claude-dir", default=os.path.expanduser("~/.claude"))
    p.add_argument("--out", default="-")
    a = p.parse_args()

    servers = {}

    def add(name, scope):
        if not plausible_name(name):
            return
        s = servers.setdefault(name, {"name": name, "configured_in": set(), "calls_this_year": 0})
        s["configured_in"].add(scope)

    names_from_json(os.path.expanduser("~/.claude.json"), add, "user")
    names_from_json(os.path.join(os.getcwd(), ".mcp.json"), add, "project")
    names_from_codex(os.path.expanduser("~/.codex/config.toml"), add)
    for name, n in usage_counts(a.claude_dir, a.year).items():
        if not plausible_name(name):
            continue
        servers.setdefault(name, {"name": name, "configured_in": set(), "calls_this_year": 0})["calls_this_year"] = n

    by_cat = collections.defaultdict(list)
    for s in sorted(servers.values(), key=lambda s: -s["calls_this_year"]):
        s["configured_in"] = sorted(s["configured_in"]) or ["history only"]
        for cat in categorise(s["name"]):
            by_cat[cat].append(s)
    out = {
        "year": a.year,
        "by_category": dict(sorted(by_cat.items())),
        "clis": {c: bool(shutil.which(c)) for c in ("gh", "glab")},
        "note": "Names only. 'unknown' servers may be gateways that expose many apps: list their tools to see.",
        "usage_note": "calls_this_year counts Claude Code transcripts only; Codex usage is not measured, so a "
                      "Codex-only server shows 0 even when used.",
    }
    text = json.dumps(out, indent=1)
    if a.out == "-":
        print(text)
    else:
        with open(a.out, "w", encoding="utf-8") as f:
            f.write(text)
        print(f"wrote {a.out}", file=sys.stderr)


if __name__ == "__main__":
    main()
