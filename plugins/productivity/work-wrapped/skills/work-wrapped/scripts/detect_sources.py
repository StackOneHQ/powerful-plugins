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
    for n in (d.get("mcpServers") or {}):
        add(n, scope)
    for proj in (d.get("projects") or {}).values():  # ~/.claude.json keeps per-project servers
        if isinstance(proj, dict):
            for n in (proj.get("mcpServers") or {}):
                add(n, "project")


def names_from_codex(path, add):
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                m = re.match(r"\s*\[mcp_servers\.\"?([A-Za-z0-9_.-]+)\"?\]", line)
                if m:
                    add(m.group(1), "codex")
    except OSError:
        return


def usage_counts(claude_dir, year):
    counts = collections.Counter()
    for f in glob.glob(os.path.join(claude_dir, "projects", "**", "*.jsonl"), recursive=True):
        try:
            with open(f, encoding="utf-8", errors="ignore") as fh:
                for line in fh:
                    if '"tool_use"' in line and f'"{year}-' in line[:4000]:
                        counts.update(NAME_RX.findall(line))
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
        s = servers.setdefault(name, {"name": name, "configured_in": set(), "calls_this_year": 0})
        s["configured_in"].add(scope)

    names_from_json(os.path.expanduser("~/.claude.json"), add, "user")
    names_from_json(os.path.join(os.getcwd(), ".mcp.json"), add, "project")
    names_from_codex(os.path.expanduser("~/.codex/config.toml"), add)
    for name, n in usage_counts(a.claude_dir, a.year).items():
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
