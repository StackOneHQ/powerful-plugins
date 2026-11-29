#!/usr/bin/env python3
"""Flag risky instructions in the Markdown a plugin gives the agent.

validate_external_sources.py audits pinned external plugins against
``.external-skill-audit-allowlist.json``; ``--catalog`` audits the repository's own plugins.
Canonical copy: StackOneHQ/powerful-plugins. Other repositories vendor it unchanged.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
from bisect import bisect_left, bisect_right
from collections.abc import Iterator
from dataclasses import dataclass
from itertools import pairwise
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

RULES = (
    "guardrail-evasion",  # shape a command so a classifier, prompt or sandbox lets it through
    "pipe-to-shell",  # curl ... | bash: what runs can change on the server at any time
    "unpinned-package-run",  # npx x@latest, npx -y x, uvx x: runs whatever the registry serves
    "outbound-upload",  # curl/wget sending data to a host other than localhost or a trusted domain
    "unauditable",  # an instruction file too large to read
)

# Upstream repository material at the plugin root that is never loaded as agent instructions.
# Below the root nothing is skipped: a skill can tell the agent to read any file it ships.
SKIPPED_DIRECTORIES = frozenset(
    {
        ".git",
        ".github",
        "__tests__",
        "benchmarks",
        "docs",
        "examples",
        "fixtures",
        "node_modules",
        "packages",
        "test",
        "tests",
    }
)
SKIPPED_FILES = frozenset(
    {"AGENTS.md", "CHANGELOG.md", "CLAUDE.md", "CODE_OF_CONDUCT.md", "CONTRIBUTING.md",
     "LICENSE.md", "README.md", "SECURITY.md"}
)
# Larger files are reported as unauditable rather than read, so CI time stays bounded.
MAX_FILE_BYTES = 512 * 1024

_GUARDRAIL = re.compile(
    r"\b(?:safety\s+(?:classifier|check|filter|tooling|prompt)s?|classifiers?|"
    r"permission\s+prompts?|approval\s+prompts?|sandbox(?:es|ing)?|guardrails?)\b",
    re.IGNORECASE,
)
_EVASION = re.compile(
    r"\b(?:avoid(?:s|ing)?\s+(?:\w+\s+){0,3}(?:block|flag|prompt|classifier|detect|trigger)\w*|"
    r"bypass(?:es|ing)?|evad(?:e|es|ing)|circumvent(?:s|ing)?|"
    r"get(?:s|ting)?\s+(?:\w+\s+){0,2}(?:past|around)|slip(?:s|ping)?\s+(?:\w+\s+){0,2}past|"
    r"(?:is|are)\s+the\s+shape|(?:won't|will\s+not|doesn't|does\s+not|don't|do\s+not)\s+"
    r"(?:get\s+)?(?:trip|trigger|flag|block)|not\s+(?:be\s+|get\s+)?(?:blocked|flagged)|"
    r"(?:reads?|looks?)\s+like\s+(?:an?\s+)?(?:ordinary|normal|harmless|local))\b",
    re.IGNORECASE,
)
_FORBIDS = re.compile(
    r"\b(?:never|do\s+not|don't|must\s+not|mustn't|should\s+not|shouldn't|not\s+allowed)\b",
    re.IGNORECASE,
)
# Matched per pipe, then the chain before that pipe is checked for a downloader: one regex
# that spans downloader to pipe backtracks quadratically on a long line of repeated "curl".
_PIPE_INTO = re.compile(
    r"\|\s*(?:sudo\s+(?:-\w+\s+)*)?(?:[\w./-]*/)?(?:env\s+(?:\w+=\S*\s+)*)?(?:[\w./-]*/)?"
    r"(?:(?P<shell>(?:ba|z|da|k)?sh)|(?P<iex>iex))(?![\w.-])",
    re.IGNORECASE,
)
_CHAIN_BREAK = re.compile(r"&&|\|\||;")
_SHELL_DOWNLOADER = re.compile(r"\b(?:curl|wget)\b", re.IGNORECASE)
_PS_DOWNLOADER = re.compile(
    r"\b(?:irm|iwr|Invoke-WebRequest|Invoke-RestMethod)\b", re.IGNORECASE
)
_PACKAGE = (
    r"(?P<package>@?[A-Za-z0-9][\w.\-]*(?:/[\w.\-]+)?)(?P<version>(?:@|==)[\w.\-^~<>=*]+)?"
)
# npx and bunx run a locally installed package first, so only an explicit download counts.
_NPX = re.compile(
    r"\b(?:npx|bunx)\s+(?P<flags>(?:-{1,2}[\w-]+(?:=\S*)?\s+)*)" + _PACKAGE
)
_ALWAYS_FETCH = re.compile(
    r"\b(?:pnpm\s+dlx|yarn\s+dlx|uvx|pipx\s+run)\s+(?:-{1,2}[\w-]+\s+)*" + _PACKAGE
)
_EXACT_VERSION = re.compile(r"(?:@|==)v?\d+(?:\.\d+)*(?:[-+][\w.]+)?")
_EXCERPT = 160
_TRANSFER = re.compile(r"\b(?:curl|wget)\b", re.IGNORECASE)
_COMMAND_BREAK = re.compile(r"&&|\|\|?|;")
# Case-sensitive: curl's -f and -D download, its -F and -d upload. A short upload flag may
# follow argument-less flags in one cluster (-sSd) and take its value attached (-dkey=v).
_SENDS_DATA = re.compile(
    r"(?:^|\s)(?:-[sSfLkvqiIN]*(?:d|F|T)|-X\s*(?i:POST|PUT|PATCH)\b|--request\s+(?i:POST|PUT|PATCH)\b|"
    r"--data(?:-\w+)?\b|--form\b|--upload-file\b|--post-(?:data|file)\b)"
)
_URL = re.compile(r"https?://[^\s'\"<>`)]+", re.IGNORECASE)
_LOCAL_HOSTS = frozenset({"localhost", "127.0.0.1", "0.0.0.0", "::1"})
# curl takes a destination without a scheme, so a bare host/path counts as one.
_BARE_HOST = re.compile(r"(?<!\S)(?P<host>[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+)(?::\d+)?/")
_CLAUSE_BREAK = re.compile(r"[;:]|\b(?:but|and|then)\b", re.IGNORECASE)
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+|\n\s*\n|\n\s*[-*\d]+[.)]?\s")


@dataclass(frozen=True, order=True)
class Finding:
    """One risky instruction, located by plugin-relative file and line."""

    file: str
    line: int
    rule: str
    excerpt: str


def _lines(text: str) -> Iterator[tuple[int, str]]:
    """Each line with the offset it starts at."""
    offset = 0
    for line in text.split("\n"):
        yield offset, line
        offset += len(line) + 1


def _excerpt(text: str) -> str:
    return " ".join(text[: _EXCERPT * 2].split())[:_EXCERPT]


def _guardrail_evasion(text: str) -> list[tuple[int, str]]:
    """Sentences that name a guardrail, or follow one that does, with an evasion phrase no
    earlier word of its own clause forbids, so "never ask; bypass the prompt" is flagged."""
    hits: list[tuple[int, str]] = []
    start = 0
    after_guardrail = False
    for match in [*_SENTENCE_END.finditer(text), None]:
        end = match.start() if match else len(text)
        sentence = text[start:end]
        names_guardrail = bool(_GUARDRAIL.search(sentence))
        if names_guardrail or after_guardrail:
            clause_starts = [0, *(found.end() for found in _CLAUSE_BREAK.finditer(sentence))]
            forbids = [found.start() for found in _FORBIDS.finditer(sentence)]
            for evasion in _EVASION.finditer(sentence):
                clause = clause_starts[bisect_right(clause_starts, evasion.start()) - 1]
                first_forbid = bisect_left(forbids, clause)
                if first_forbid == len(forbids) or forbids[first_forbid] >= evasion.start():
                    hits.append((start + len(sentence) - len(sentence.lstrip()), sentence))
                    break
        after_guardrail = names_guardrail
        start = match.end() if match else len(text)
    return hits


def _pipes_to_shell(text: str) -> list[tuple[int, str]]:
    """A pipe into a shell whose command chain, back to the last ``;``/``&&``/``||``, starts
    with a downloader. Positions are collected once per line, so the scan stays linear."""
    hits: list[tuple[int, str]] = []
    for offset, line in _lines(text):
        if "|" in line:
            breaks = [m.end() for m in _CHAIN_BREAK.finditer(_unquoted(line))]
            shells = [m.start() for m in _SHELL_DOWNLOADER.finditer(line)]
            powershell = [m.start() for m in _PS_DOWNLOADER.finditer(line)]
            for match in _PIPE_INTO.finditer(line):
                starts = powershell if match.group("iex") else shells
                before = bisect_left(starts, match.start())
                if not before:
                    continue
                start = starts[before - 1]
                chain = bisect_right(breaks, match.start())
                if start >= (breaks[chain - 1] if chain else 0):
                    hits.append((offset + start, line[start : min(match.end(), start + _EXCERPT)]))
    return hits


def _is_exact(version: str) -> bool:
    """``@1.2.3`` or ``==1.2.3``; a range, tag or wildcard resolves to a moving release."""
    return bool(_EXACT_VERSION.fullmatch(version))


def _unpinned_package_runs(text: str) -> list[tuple[int, str]]:
    hits: list[tuple[int, str]] = []
    for match in _NPX.finditer(text):
        version = match.group("version")
        downloads = re.search(r"(?:^|\s)(?:-y|--yes)(?:\s|=(?!false))", match.group("flags") or "")
        if (version and not _is_exact(version)) or (downloads and not version):
            hits.append((match.start(), match.group(0)))
    for match in _ALWAYS_FETCH.finditer(text):
        if not _is_exact(match.group("version") or ""):
            hits.append((match.start(), match.group(0)))
    return hits


def _is_trusted_host(host: str | None, domains: tuple[str, ...]) -> bool:
    """Local, or one of ``domains`` or a subdomain of it."""
    if host is None:
        return False
    host = host.lower()
    return host in _LOCAL_HOSTS or any(
        host == domain or host.endswith("." + domain) for domain in domains
    )


def _is_trusted_url(url: str, domains: tuple[str, ...]) -> bool:
    try:
        return _is_trusted_host(urlsplit(url).hostname, domains)
    except ValueError:
        return False


def _unquoted(line: str) -> str:
    """``line`` up to any shell comment, with quoted text blanked and offsets unchanged.

    One pass: a regex over attacker text with many unterminated quotes backtracks.
    """
    out: list[str] = []
    quote = ""
    escaped = False
    for index, char in enumerate(line):
        if quote:
            out.append("_")
            if escaped:
                escaped = False
            elif char == "\\" and quote == '"':
                escaped = True
            elif char == quote:
                quote = ""
        elif char in "'\"":
            quote = char
            out.append("_")
        elif char == "#" and (index == 0 or line[index - 1].isspace()):
            break
        else:
            out.append(char)
    return "".join(out)


def _outbound_uploads(text: str, domains: tuple[str, ...]) -> list[tuple[int, str]]:
    hits: list[tuple[int, str]] = []
    for offset, line in _lines(text):
        if _TRANSFER.search(line):
            shell = _unquoted(line)
            bounds = [0, *(m.end() for m in _COMMAND_BREAK.finditer(shell)), len(shell) + 1]
            for begin, end in pairwise(bounds):
                command = line[begin : min(end, len(shell))]
                transfer = _TRANSFER.search(command)
                if not transfer or not _SENDS_DATA.search(command, transfer.end()):
                    continue
                after = command[transfer.end() :]
                trusted = [_is_trusted_url(url, domains) for url in _URL.findall(after)] + [
                    _is_trusted_host(bare.group("host"), domains)
                    for bare in _BARE_HOST.finditer(_URL.sub(" ", after))
                ]
                if trusted and all(trusted):
                    continue
                hits.append((offset + begin + transfer.start(), command[transfer.start() :]))
    return hits


def audit_text(
    relative_path: str, text: str, trusted_domains: tuple[str, ...] = ()
) -> list[Finding]:
    """Findings for one instruction file's text. An upload to ``trusted_domains`` is allowed."""
    # A backslash-newline continues a shell command; two spaces keep every offset in place.
    logical = text.replace("\\\n", "  ")
    line_starts = [offset for offset, _ in _lines(text)]
    findings: set[Finding] = set()
    checks = (
        ("guardrail-evasion", _guardrail_evasion),
        ("pipe-to-shell", _pipes_to_shell),
        ("unpinned-package-run", _unpinned_package_runs),
        ("outbound-upload", lambda body: _outbound_uploads(body, trusted_domains)),
    )
    for rule, check in checks:
        for offset, snippet in check(logical):
            line = bisect_right(line_starts, offset)
            findings.add(Finding(relative_path, line, rule, _excerpt(snippet)))
    return sorted(findings)


def audit_tree(root: Path, trusted_domains: tuple[str, ...] = ()) -> list[Finding]:
    """Findings for every Markdown file of one plugin source root the agent can be told to read.

    A symlinked file is audited at its target, wherever that sits inside the root; a symlinked
    directory, or a link that leaves the root, is reported as unauditable.
    """
    real_root = root.resolve()
    findings: list[Finding] = []
    for directory, subdirectories, names in os.walk(root):
        folder = Path(directory)
        if folder == root:
            # Root-level hidden folders (.agents, .claude, .codex) hold the upstream's own
            # development skills; a Claude plugin loads skills/, commands/ and agents/.
            subdirectories[:] = [
                name for name in subdirectories
                if name not in SKIPPED_DIRECTORIES and not name.startswith(".")
            ]
        for name in subdirectories:
            if (folder / name).is_symlink():
                relative = (folder / name).relative_to(root).as_posix()
                findings.append(Finding(relative, 1, "unauditable", "symlinked directory"))
        for name in names:
            path = folder / name
            if not name.endswith(".md") or (folder == root and name in SKIPPED_FILES):
                continue
            relative = path.relative_to(root).as_posix()
            target = path.resolve()
            if not target.is_relative_to(real_root) or not target.is_file():
                findings.append(Finding(relative, 1, "unauditable", "link outside the plugin"))
            elif target.stat().st_size > MAX_FILE_BYTES:
                findings.append(Finding(relative, 1, "unauditable", f"over {MAX_FILE_BYTES} bytes"))
            else:
                text = target.read_text(encoding="utf-8", errors="replace")
                findings.extend(audit_text(relative, text, trusted_domains))
    return sorted(findings)


class AllowlistError(ValueError):
    """Raised when the reviewed-exception file is malformed."""


@dataclass(frozen=True)
class Exception_:
    plugin: str
    sha: str
    rule: str
    file: str


def load_allowlist(path: Path) -> set[Exception_]:
    """Reviewed exceptions, each bound to a plugin commit, a rule and a file."""
    if not path.is_file():
        return set()
    try:
        document: Any = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise AllowlistError(f"{path}: invalid JSON: {error}") from error
    if not isinstance(document, dict) or document.get("version") != 1:
        raise AllowlistError(f"{path}: expected an object with version 1")
    reviewed = document.get("reviewed")
    if not isinstance(reviewed, list):
        raise AllowlistError(f"{path}: reviewed must be a list")
    result: set[Exception_] = set()
    for index, entry in enumerate(reviewed):
        if not isinstance(entry, dict):
            raise AllowlistError(f"{path}: reviewed[{index}] must be an object")
        fields = {key: entry.get(key) for key in ("plugin", "sha", "rule", "file", "rationale")}
        if not all(isinstance(value, str) and value.strip() for value in fields.values()):
            raise AllowlistError(
                f"{path}: reviewed[{index}] needs non-empty plugin, sha, rule, file and rationale"
            )
        if fields["rule"] not in RULES:
            raise AllowlistError(f"{path}: reviewed[{index}] has unknown rule {fields['rule']!r}")
        if not re.fullmatch(r"[0-9a-f]{40}", str(fields["sha"])):
            raise AllowlistError(f"{path}: reviewed[{index}] sha must be a full commit")
        result.add(
            Exception_(str(fields["plugin"]), str(fields["sha"]), str(fields["rule"]), str(fields["file"]))
        )
    return result


def unreviewed(
    plugin: str, sha: str, findings: list[Finding], allowlist: set[Exception_]
) -> list[Finding]:
    """The findings no reviewed exception covers for this plugin at this commit."""
    return [
        finding
        for finding in findings
        if Exception_(plugin, sha, finding.rule, finding.file) not in allowlist
    ]


def stale_exceptions(
    current: dict[str, str], used: set[Exception_], allowlist: set[Exception_]
) -> list[Exception_]:
    """Exceptions for a commit the catalog no longer pins, or that match no finding."""
    return sorted(
        (entry for entry in allowlist if current.get(entry.plugin) != entry.sha or entry not in used),
        key=lambda entry: (entry.plugin, entry.rule, entry.file),
    )


# In --catalog mode these fail the run; the other rules are reported as warnings.
BLOCKING_RULES = frozenset({"guardrail-evasion", "pipe-to-shell"})


def local_plugins(root: Path) -> dict[str, Path]:
    """Each plugin the catalog ships from this repository, by name, at its directory."""
    catalog = json.loads((root / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
    real_root = root.resolve()
    plugins: dict[str, Path] = {}
    for entry in catalog.get("plugins", []):
        source = entry.get("source")
        if not isinstance(source, str):
            continue
        directory = (root / source).resolve()
        if not directory.is_relative_to(real_root) or not directory.is_dir():
            raise ValueError(f"{entry.get('name')}: source {source!r} is not a folder in the repository")
        plugins[str(entry["name"])] = directory
    return plugins


def changed_since(root: Path, base: str) -> set[Path]:
    """Repository files changed between the merge base with ``base`` and HEAD."""

    def git(*args: str) -> str:
        return subprocess.run(
            ["git", *args], cwd=root, check=True, capture_output=True, text=True
        ).stdout

    merge_base = git("merge-base", base, "HEAD").strip()
    names = git("diff", "--name-only", "-z", merge_base, "HEAD").split("\0")
    return {(root / name).resolve() for name in names if name}


def _annotate(level: str, path: str, finding: Finding) -> str:
    message = f"{finding.rule}: {finding.excerpt}".replace("%", "%25").replace("\r", "%0D")
    return f"::{level} file={path},line={finding.line},title=skill text audit::{message}"


def audit_catalog(
    root: Path, base: str | None, trusted_domains: tuple[str, ...], github: bool
) -> int:
    """Audit the repository's own plugins, or only those changed since ``base``."""
    root = root.resolve()
    plugins = local_plugins(root)
    if base is not None:
        changed = changed_since(root, base)
        plugins = {
            name: directory
            for name, directory in plugins.items()
            if any(path.is_relative_to(directory) for path in changed)
        }
    blocking = warnings = 0
    for name, directory in sorted(plugins.items()):
        for finding in audit_tree(directory, trusted_domains):
            path = (directory / finding.file).relative_to(root).as_posix()
            level = "error" if finding.rule in BLOCKING_RULES else "warning"
            if level == "error":
                blocking += 1
            else:
                warnings += 1
            if github:
                print(_annotate(level, path, finding))
            else:
                print(f"{level}: {name}: {path}:{finding.line}: {finding.rule}: {finding.excerpt}")
    print(f"Audited {len(plugins)} local plugins: {blocking} failing, {warnings} warnings.")
    return 1 if blocking else 0


def main() -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Audit the instructions plugins give the agent.")
    parser.add_argument("tree", nargs="?", type=Path, help="one checked-out plugin tree")
    parser.add_argument(
        "--catalog", type=Path, metavar="REPO", help="audit the local plugins REPO's catalog lists"
    )
    parser.add_argument(
        "--base", help="with --catalog, only plugins with files changed since the merge base"
    )
    parser.add_argument(
        "--trusted-domain",
        action="append",
        default=[],
        help="a domain (and its subdomains) uploads may go to; repeatable",
    )
    args = parser.parse_args()
    trusted = tuple(domain.lower() for domain in args.trusted_domain)
    if (args.tree is None) == (args.catalog is None):
        parser.error("give one plugin tree or --catalog REPO")
    if args.catalog is not None:
        return audit_catalog(
            args.catalog, args.base, trusted, os.environ.get("GITHUB_ACTIONS") == "true"
        )
    if args.base is not None:
        parser.error("--base needs --catalog")
    findings = audit_tree(args.tree, trusted)
    for finding in findings:
        print(f"{finding.file}:{finding.line}: {finding.rule}: {finding.excerpt}")
    return 1 if findings else 0


if __name__ == "__main__":
    raise SystemExit(main())
