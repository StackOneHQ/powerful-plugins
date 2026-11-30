#!/usr/bin/env python3
"""Fetch pinned external plugins, verify every referenced capability exists, and audit the
instructions each one gives the agent (scripts/audit_skill_text.py)."""

from __future__ import annotations

import argparse
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from pathlib import Path

from audit_skill_text import (  # type: ignore[import-not-found]
    AllowlistError,
    Exception_,
    Finding,
    audit_tree,
    load_allowlist,
    stale_exceptions,
    unreviewed,
)
from generate_codex_marketplace import (  # type: ignore[import-not-found]
    GenerationError,
    _external_source_overrides,
    _marketplace_entries,
    parse_external_source,
)
from materialize_pinned_upstream import _build_checkout  # type: ignore[import-not-found]

AUDIT_ALLOWLIST = Path(".external-skill-audit-allowlist.json")


@dataclass(frozen=True)
class ExternalPlugin:
    name: str
    repo: str
    sha: str
    source_path: str | None
    # Files a runtime adapter reads from the checkout; empty when Codex loads the plugin natively.
    entrypoints: tuple[str, ...]


def _external_plugins(root: Path) -> list[ExternalPlugin]:
    overrides = _external_source_overrides(root)
    result: list[ExternalPlugin] = []
    for entry in _marketplace_entries(root):
        if not isinstance(entry.get("source"), dict):
            continue
        name = entry.get("name")
        if not isinstance(name, str):
            raise GenerationError(f"malformed external source: {name!r}")
        try:
            source = parse_external_source(entry["source"])
        except GenerationError as error:
            raise GenerationError(f"{name}: {error}") from error
        override = overrides.get(name)
        entrypoints = tuple(override["entrypoints"]) if override else ()
        result.append(ExternalPlugin(name, source.repo, source.sha, source.path, entrypoints))
    if set(overrides) - {plugin.name for plugin in result}:
        raise GenerationError("source overrides name plugins that are not external")
    return result


def _has_native_codex_capability(source_root: Path) -> bool:
    if (source_root / ".codex-plugin" / "plugin.json").is_file():
        return True
    if (source_root / ".mcp.json").is_file() or (source_root / "hooks" / "hooks.json").is_file():
        return True
    skills = source_root / "skills"
    return skills.is_dir() and any(
        child.is_dir() and (child / "SKILL.md").is_file() for child in skills.iterdir()
    )


def _validate_checkout(checkout: Path, plugins: list[ExternalPlugin]) -> dict[str, list[Finding]]:
    """Check each plugin's pinned paths and return its audit findings, by name."""
    findings: dict[str, list[Finding]] = {}
    for plugin in plugins:
        # The catalog path is already a safe relative path, but the upstream can symlink it away.
        source_root = checkout if plugin.source_path is None else checkout / plugin.source_path
        if not source_root.resolve().is_relative_to(checkout.resolve()):
            raise GenerationError(f"external source path escapes checkout: {plugin.source_path}")
        if source_root.resolve() != checkout.resolve() / (plugin.source_path or ""):
            # The audit walks from the source root, so a symlinked root is never seen as one.
            raise GenerationError(f"external source path is a symlink: {plugin.source_path}")
        if not source_root.is_dir():
            raise GenerationError(
                f"{plugin.name}: source path does not exist: {plugin.source_path}"
            )
        for entrypoint in plugin.entrypoints:
            candidate = source_root / entrypoint
            if not candidate.is_file() or not candidate.resolve().is_relative_to(
                source_root.resolve()
            ):
                raise GenerationError(f"{plugin.name}: missing pinned entrypoint {entrypoint}")
        if not plugin.entrypoints and not _has_native_codex_capability(source_root):
            raise GenerationError(
                f"{plugin.name}: direct source exposes no native Codex capability"
            )
        findings[plugin.name] = audit_tree(
            source_root, entrypoints=plugin.entrypoints, codex_manifest=True
        )
    return findings


def _fetch_group(
    base: Path, repo: str, sha: str, plugins: list[ExternalPlugin]
) -> dict[str, list[Finding]]:
    checkout = _build_checkout(
        parent=base,
        ref=sha,
        remote_url=f"https://github.com/{repo}.git",
        fetch_attempts=3,
        timeout=120,
    )
    return _validate_checkout(checkout, plugins)


def check_audit(
    plugins: list[ExternalPlugin],
    findings: dict[str, list[Finding]],
    allowlist: set[Exception_],
) -> list[str]:
    """Problems with the audit: unreviewed findings and exceptions that no longer apply."""
    problems: list[str] = []
    used: set[Exception_] = set()
    for plugin in sorted(plugins, key=lambda item: item.name):
        found = findings.get(plugin.name, [])
        for finding in found:
            entry = Exception_(plugin.name, plugin.sha, finding.rule, finding.file)
            if entry in allowlist:
                used.add(entry)
        for finding in unreviewed(plugin.name, plugin.sha, found, allowlist):
            problems.append(
                f"{plugin.name}@{plugin.sha[:8]}: {finding.file}:{finding.line}: "
                f"{finding.rule}: {finding.excerpt}"
            )
    current = {plugin.name: plugin.sha for plugin in plugins}
    for entry in stale_exceptions(current, used, allowlist):
        problems.append(
            f"{AUDIT_ALLOWLIST}: stale exception {entry.plugin}@{entry.sha[:8]} "
            f"{entry.rule} {entry.file}: the pin moved or the finding is gone; "
            "re-read the new text and renew or remove it"
        )
    return problems


def _one_line(text: str) -> str:
    """``text`` with every non-printable character escaped (C0 and C1 controls, U+2028):
    allowlist fields and upstream names are attacker text, and a line break in one could
    start a CI log command (``::error::``)."""
    return "".join(
        char if char.isprintable() else char.encode("unicode_escape").decode("ascii")
        for char in text
    )


def validate(root: Path, jobs: int) -> tuple[int, int]:
    root = root.resolve()
    try:
        allowlist = load_allowlist(root / AUDIT_ALLOWLIST)
    except AllowlistError as error:
        raise GenerationError(str(error)) from error
    plugins = _external_plugins(root)
    grouped: dict[tuple[str, str], list[ExternalPlugin]] = {}
    for plugin in plugins:
        grouped.setdefault((plugin.repo, plugin.sha), []).append(plugin)
    findings: dict[str, list[Finding]] = {}
    if grouped:
        with tempfile.TemporaryDirectory(prefix="external-plugin-validation-") as directory:
            findings = _fetch_all(Path(directory), grouped, jobs)
    problems = check_audit(plugins, findings, allowlist)
    if problems:
        raise GenerationError(
            "external skill audit: instructions nobody has reviewed at this pin "
            f"(accept each in {AUDIT_ALLOWLIST} with a rationale, or drop the pin):\n  "
            + "\n  ".join(_one_line(problem) for problem in problems)
        )
    return len(plugins), len(grouped)


def _fetch_all(
    base: Path, grouped: dict[tuple[str, str], list[ExternalPlugin]], jobs: int
) -> dict[str, list[Finding]]:
    """Fetch and validate every pinned group; the audit findings of each plugin, by name."""
    findings: dict[str, list[Finding]] = {}
    with ThreadPoolExecutor(max_workers=min(jobs, len(grouped))) as executor:
        futures = {
            executor.submit(_fetch_group, base, repo, sha, group): repo
            for (repo, sha), group in grouped.items()
        }
        for future in as_completed(futures):
            try:
                findings.update(future.result())
            except Exception as error:
                for pending in futures:
                    pending.cancel()
                if isinstance(error, GenerationError):
                    raise
                raise GenerationError(f"{futures[future]}: {error}") from error
    return findings


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--jobs", type=int, default=4)
    args = parser.parse_args()
    if args.jobs < 1:
        parser.error("--jobs must be positive")
    try:
        plugins, repositories = validate(args.root, args.jobs)
    except (GenerationError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    print(f"Validated {plugins} external plugins from {repositories} pinned repositories.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
