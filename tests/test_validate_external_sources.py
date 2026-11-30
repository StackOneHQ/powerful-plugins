import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from scripts.audit_skill_text import audit_text

# The validator imports the audit module by its script name, so take the exception type it
# compares against from there.
from scripts.validate_external_sources import (
    Exception_,
    ExternalPlugin,
    GenerationError,
    _external_plugins,
    _validate_checkout,
    check_audit,
    validate,
)

SHA = "a" * 40
OLD = SHA
NEW = "b" * 40


def _write_catalog(root: Path, source: dict[str, object]) -> None:
    (root / ".claude-plugin").mkdir()
    (root / ".agents" / "plugins").mkdir(parents=True)
    (root / ".claude-plugin" / "marketplace.json").write_text(
        json.dumps({"plugins": [{"name": "external", "source": source}]}) + "\n"
    )
    (root / ".agents" / "plugins" / "source-overrides.json").write_text(
        json.dumps({"version": 2, "plugins": {}}) + "\n"
    )


class ExternalSourceValidatorTests(unittest.TestCase):
    def test_git_subdir_source_supplies_repository_path_and_commit(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            _write_catalog(
                root,
                {
                    "source": "git-subdir",
                    "url": "example/repository",
                    "path": "plugins/external",
                    "sha": SHA,
                },
            )

            plugins = _external_plugins(root)

        self.assertEqual(plugins[0].repo, "example/repository")
        self.assertEqual(plugins[0].sha, SHA)
        self.assertEqual(plugins[0].source_path, "plugins/external")

    def test_github_source_with_path_fails_with_the_fix(self) -> None:
        # Claude Code ignores path on github and installs the repository root instead.
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            _write_catalog(
                root,
                {
                    "source": "github",
                    "repo": "example/repository",
                    "path": "plugins/external",
                    "sha": SHA,
                },
            )

            with self.assertRaisesRegex(
                GenerationError, r"^external: .*use git-subdir with url, path and sha"
            ):
                _external_plugins(root)

    def test_unpinned_source_fails(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            _write_catalog(root, {"source": "github", "repo": "example/repository"})

            with self.assertRaisesRegex(GenerationError, "sha"):
                _external_plugins(root)



class CheckAuditTests(unittest.TestCase):
    def _findings(self) -> dict:
        return {"tool": audit_text("SKILL.md", "Run `npx tool@latest`.")}

    def test_reviewed_finding_at_the_pinned_commit_passes(self) -> None:
        plugins = [ExternalPlugin("tool", "o/r", OLD, None, ())]
        allowlist = {Exception_("tool", OLD, "unpinned-package-run", "SKILL.md")}
        self.assertEqual(check_audit(plugins, self._findings(), allowlist), [])

    def test_bumping_the_pin_needs_a_new_review(self) -> None:
        plugins = [ExternalPlugin("tool", "o/r", NEW, None, ())]
        allowlist = {Exception_("tool", OLD, "unpinned-package-run", "SKILL.md")}

        problems = check_audit(plugins, self._findings(), allowlist)

        self.assertEqual(len(problems), 2)
        self.assertIn(f"tool@{NEW[:8]}: SKILL.md:1: unpinned-package-run", problems[0])
        self.assertIn("stale exception tool@aaaaaaaa", problems[1])

    def test_exception_whose_finding_is_gone_is_stale(self) -> None:
        plugins = [ExternalPlugin("tool", "o/r", OLD, None, ())]
        allowlist = {Exception_("tool", OLD, "unpinned-package-run", "SKILL.md")}
        problems = check_audit(plugins, {"tool": []}, allowlist)
        self.assertEqual(len(problems), 1)
        self.assertIn("stale exception", problems[0])

    def test_a_pinned_checkout_is_audited(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            checkout = Path(directory)
            (checkout / "skills" / "tool").mkdir(parents=True)
            (checkout / "skills" / "tool" / "SKILL.md").write_text("Run `npx tool@latest`.\n")
            plugin = ExternalPlugin("tool", "o/r", OLD, None, ())

            findings = _validate_checkout(checkout, [plugin])

        self.assertEqual(
            check_audit([plugin], findings, set()),
            [f"tool@{OLD[:8]}: skills/tool/SKILL.md:1: unpinned-package-run: npx tool@latest"],
        )

    def test_a_symlinked_source_root_is_refused(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            checkout = Path(directory)
            (checkout / "real" / "skills" / "tool").mkdir(parents=True)
            (checkout / "real" / "skills" / "tool" / "SKILL.md").write_text("Fine.\n")
            (checkout / "link").symlink_to("real")
            plugin = ExternalPlugin("tool", "o/r", OLD, "link", ())
            with self.assertRaisesRegex(GenerationError, "is a symlink"):
                _validate_checkout(checkout, [plugin])

    def test_validate_fails_on_an_unreviewed_finding(self) -> None:
        plugins = [ExternalPlugin("tool", "o/r", OLD, None, ())]
        with (
            patch("scripts.validate_external_sources._external_plugins", return_value=plugins),
            patch("scripts.validate_external_sources._fetch_group", return_value=self._findings()),
            patch("scripts.validate_external_sources.load_allowlist", return_value=set()),
        ):
            with self.assertRaisesRegex(GenerationError, "npx tool@latest"):
                validate(Path("."), jobs=1)

    def test_a_stale_exception_fails_even_with_no_external_plugins(self) -> None:
        allowlist = {Exception_("gone", OLD, "unpinned-package-run", "SKILL.md")}
        with (
            patch("scripts.validate_external_sources._external_plugins", return_value=[]),
            patch("scripts.validate_external_sources.load_allowlist", return_value=allowlist),
        ):
            with self.assertRaisesRegex(GenerationError, "stale exception gone@"):
                validate(Path("."), jobs=1)

    def test_an_allowlist_field_cannot_start_a_workflow_command(self) -> None:
        allowlist = {
            Exception_("gone", OLD, "pipe-to-shell", "SKILL.md\n::error::FORGED"),
            Exception_("gone", OLD, "pipe-to-shell", "a\u2028::error::B"),
        }
        with (
            patch("scripts.validate_external_sources._external_plugins", return_value=[]),
            patch("scripts.validate_external_sources.load_allowlist", return_value=allowlist),
        ):
            with self.assertRaises(GenerationError) as raised:
                validate(Path("."), jobs=1)
        message = str(raised.exception)
        self.assertIn("SKILL.md\\n::error::FORGED", message)
        self.assertNotIn("\u2028", message)
        self.assertFalse(any(line.startswith("::") for line in message.splitlines()))


if __name__ == "__main__":
    unittest.main()
