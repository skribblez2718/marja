"""Behavioral tests for the validator, using disposable local fixtures."""

import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from validate import Validator


WRAPPER = ".claude/skills/setup/SKILL.md"
WRAPPER_TEXT = (
    "---\nname: setup\ndescription: Route setup requests to the canonical skill.\n---\n\n"
    "- [Canonical setup skill](../../../.agents/skills/setup/SKILL.md): "
    "MUST READ FOR every setup invocation — read it in full and carry out its "
    "instructions with the original user arguments unchanged.\n"
)


class ValidationTests(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.corpus = self.root / "docs/agents/security"
        self.put(
            "AGENTS.md", "# Root\n\n- [Index](docs/agents/AGENTS.md): READ WHEN editing — guidance.\n"
        )
        self.put(
            "CLAUDE.md", "# Claude\n\n- [Root](AGENTS.md): MUST READ FOR project work — guidance.\n"
        )
        self.put("README.md", "# README\n")
        self.put("docs/humans/index.md", "# Docs\n")
        self.put("docs/humans/setup.md", "# Setup\n")
        self.put("docs/agents/project.md", "# Project\n")
        self.put(
            "docs/agents/AGENTS.md",
            "# Agents\n\n"
            "- [Project](project.md): MUST READ FOR editing — maintenance.\n"
            "- [Security](security/AGENTS.md): READ WHEN assessing — security.\n",
        )
        self.put(
            "docs/agents/security/AGENTS.md",
            "# Security\n\n"
            "- [Evidence](evidence.md): READ WHEN migrating — source.\n"
            "- [Guide](guide.md): READ WHEN editing — guide.\n",
        )
        self.put("docs/agents/security/fixture.txt", "Original fixture data\n")
        self.put(
            "docs/agents/security/evidence.md", "# Evidence\n\n[Fixture data](fixture.txt)\n"
        )
        self.put(
            "docs/agents/security/guide.md",
            "# Guide\n\n"
            "## Heading with `code`\n\n[Self](#heading-with-code) and [source][p].\n\n"
            "[p]: evidence.md#evidence\n",
        )
        self.put(
            ".agents/skills/setup/SKILL.md",
            "---\nname: setup\n"
            "description: Migrate guidance.\n---\n# Setup\n\n## Inputs\n\n"
            "`recommended <target>` or `integrate <target>`\n\n"
            "## Analyze and propose\n\n## Recommended layout\n\n"
            "## Integrate with an existing system\n\n## Apply, verify and recover\n",
        )
        self.put(WRAPPER, WRAPPER_TEXT)
        self.expected = {
            path.relative_to(self.corpus).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(self.corpus.rglob("*")) if path.is_file()
        }
        self.pinned = "".join(f"{digest}  {name}\n" for name, digest in self.expected.items())

    def cli(self, *args: str) -> subprocess.CompletedProcess[str]:
        self.put("tools/corpus.sha256", self.pinned)
        script = self.root / "tools/validate.py"
        shutil.copyfile(Path(__file__).with_name("validate.py"), script)
        return subprocess.run(
            [sys.executable, "-B", str(script), *args],
            cwd=self.corpus, capture_output=True, text=True, check=False,
        )

    def put(self, relative: str, text: str) -> None:
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def rejects(self, *expected: str, corpus_only: bool = False) -> None:
        check = Validator(self.corpus if corpus_only else self.root, corpus_only, self.expected)
        self.assertFalse(check.run())
        for message in expected:
            self.assertIn(message, "\n".join(check.errors))

    def test_valid_full_project_and_corpus(self) -> None:
        for root, corpus_only in ((self.root, False), (self.corpus, True)):
            with self.subTest(corpus_only=corpus_only):
                check = Validator(root, corpus_only, self.expected)
                self.assertTrue(check.run(), check.errors)

    def test_removing_page_and_its_route_still_fails(self) -> None:
        (self.corpus / "guide.md").unlink()
        index = self.corpus / "AGENTS.md"
        index.write_text(
            index.read_text(encoding="utf-8").replace(
                "- [Guide](guide.md): READ WHEN editing — guide.\n", ""
            ), encoding="utf-8",
        )
        for args in ((), ("--corpus", str(self.corpus))):
            with self.subTest(args=args):
                result = self.cli(*args)
                self.assertEqual(result.returncode, 1, result)
                self.assertIn("guide.md: missing inventory file", result.stderr)
                self.assertIn("AGENTS.md: SHA-256 mismatch", result.stderr)
                self.assertNotIn("route:", result.stderr)

    def test_changed_bytes_and_unexpected_hidden_file_fail(self) -> None:
        self.put("docs/agents/security/fixture.txt", "Different fixture data\n")
        self.put("docs/agents/security/__pycache__/unexpected.bin", "extra")
        for corpus_only in (False, True):
            self.rejects(
                "fixture.txt: SHA-256 mismatch", "__pycache__/unexpected.bin: unexpected inventory file",
                corpus_only=corpus_only,
            )

    def test_renamed_standalone_copy_uses_source_inventory(self) -> None:
        copy = self.root / "standalone" / "renamed"
        shutil.copytree(self.corpus, copy)
        result = self.cli("--corpus", str(copy))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("exact match to Marja inventory", result.stdout)
        # A target-supplied inventory cannot mask a change.
        (copy / "fixture.txt").write_bytes(b"altered\n")
        (copy / "corpus.sha256").write_text(self.pinned, encoding="utf-8")
        result = self.cli("--corpus", str(copy))
        self.assertEqual(result.returncode, 1, result)
        self.assertIn("fixture.txt: SHA-256 mismatch", result.stderr)
        self.assertIn("corpus.sha256: unexpected inventory file", result.stderr)

    def test_candidate_command_does_not_refresh_pin(self) -> None:
        self.put("docs/agents/security/fixture.txt", "Changed fixture data\n")
        result = self.cli("--inventory-candidate")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotEqual(result.stdout, self.pinned)
        self.assertEqual((self.root / "tools/corpus.sha256").read_bytes(), self.pinned.encode())
        self.assertNotEqual(self.cli().returncode, 0)

    def test_adaptation_requires_mapped_paths_and_approved_bytes(self) -> None:
        copy = self.root / "adapted"
        shutil.copytree(self.corpus, copy)
        (copy / "guide.md").rename(copy / "other.md")
        index = (copy / "AGENTS.md").read_text(encoding="utf-8").replace("guide.md", "other.md")
        (copy / "AGENTS.md").write_text(index, encoding="utf-8")
        plan = {
            "source_inventory_sha256": hashlib.sha256(self.pinned.encode()).hexdigest(),
            "changes": {
                "guide.md": {
                    "destination": "other.md", "sha256": self.expected["guide.md"],
                    "delta": "Rename for local placement; bytes unchanged.",
                },
                "AGENTS.md": {
                    "destination": "AGENTS.md", "sha256": hashlib.sha256(index.encode()).hexdigest(),
                    "delta": "Point the route at the renamed guide.",
                },
            },
        }
        record = self.root / "approved.json"
        record.write_text(json.dumps(plan), encoding="utf-8")
        self.assertNotEqual(self.cli("--corpus", str(copy)).returncode, 0)
        args = ("--corpus", str(copy), "--adaptation", str(record))
        result = self.cli(*args)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("not an exact copy", result.stdout)
        (copy / "other.md").write_bytes((copy / "other.md").read_bytes() + b"\nExtra prose.\n")
        result = self.cli(*args)
        self.assertEqual(result.returncode, 1, result)
        self.assertIn("other.md: SHA-256 mismatch", result.stderr)
        plan["source_inventory_sha256"] = "0" * 64
        record.write_text(json.dumps(plan), encoding="utf-8")
        result = self.cli(*args)
        self.assertEqual(result.returncode, 1, result)
        self.assertIn("different source inventory", result.stderr)

    def test_existing_sibling_file_is_still_a_corpus_escape(self) -> None:
        self.put(
            "docs/agents/security/guide.md", "# Guide\n\n[Outside](../project.md)\n"
        )
        self.rejects("reference escapes corpus")

    def test_bare_and_quoted_repository_paths_are_audited(self) -> None:
        self.put(
            "docs/agents/security/guide.md",
            "# Guide\n\nSee docs/agents/project.md and `../project.md`.\n",
        )
        self.rejects("reference escapes corpus", corpus_only=True)

    def test_missing_fragment_and_undefined_reference(self) -> None:
        self.put(
            "docs/agents/security/guide.md",
            "# Guide\n\n[Source][x], [Missing][y].\n\n[x]: evidence.md#not-present\n",
        )
        self.rejects("undefined link reference", "missing fragment")

    def test_skipped_index_and_missing_route(self) -> None:
        self.put("docs/agents/security/deep/child.md", "# Child\n")
        self.put(
            "docs/agents/security/AGENTS.md",
            "# Security\n\n- [Child](deep/child.md): READ WHEN editing — guide.\n",
        )
        self.rejects(
            "missing direct-child route: deep/AGENTS.md",
            "not a direct-child route",
            "missing direct-child route: evidence.md",
        )

    def test_absolute_paths_in_examples_and_links_are_rejected(self) -> None:
        self.put(
            "docs/agents/security/guide.md",
            "# Guide\n\n"
            "[Doc](%2Fprivate%2Fguide.md)\n\n```text\nC:\\example\\doc\n```\n",
        )
        self.rejects("nonportable local path", "nonportable filesystem path")

    def test_file_budgets_are_enforced(self) -> None:
        self.put("AGENTS.md", "# Root\n" + "\n" * 60)
        self.put("docs/agents/security/guide.md", "# Guide\n" + "a" * 16_384)
        self.rejects("exceeds 60-line budget", "expected 1–16384 bytes")

    def test_claude_wrapper_rejects_the_old_directory_symlink(self) -> None:
        directory = (self.root / WRAPPER).parent
        shutil.rmtree(directory)
        directory.symlink_to("../../.agents/skills/setup", target_is_directory=True)
        self.rejects("unexpected symlink", "expected a real setup directory")

    def test_claude_wrapper_rejects_extra_entries(self) -> None:
        directory = Path(WRAPPER).parent.as_posix()
        for extra, is_dir in (("extra.md", False), ("empty", True), (".hidden", True), ("__pycache__", True)):
            with self.subTest(extra=extra):
                path = self.root / directory / extra
                if is_dir:
                    path.mkdir()
                else:
                    self.put(f"{directory}/{extra}", "# Extra\n")
                self.rejects("expected a real setup directory containing only regular SKILL.md")
                if is_dir:
                    path.rmdir()
                else:
                    path.unlink()

    def test_claude_wrapper_cannot_replace_the_canonical_skill(self) -> None:
        (self.root / ".agents/skills/setup/SKILL.md").unlink()
        self.rejects("missing local link target", "missing setup section")

    def test_corpus_symlinks_are_not_followed(self) -> None:
        (self.corpus / "outside.md").symlink_to("../project.md")
        self.put("docs/agents/security/guide.md", "# Guide\n\n[Outside](outside.md)\n")
        self.rejects("unexpected symlink", "reference traverses symlink")

    def test_skill_must_be_portable(self) -> None:
        self.put(
            ".agents/skills/setup/SKILL.md",
            "---\nname: setup\n"
            "description: Migrate.\nmetadata: invalid\n---\n# Setup\n$ARGUMENTS\n",
        )
        self.rejects(
            "portable name/description frontmatter",
            "harness-specific argument substitution",
            "missing invocation form",
        )

    def test_claude_shim_requires_only_a_triggered_route_to_root(self) -> None:
        route = "- [Root](AGENTS.md): READ WHEN editing — guidance."
        for body in (
            "@AGENTS.md",
            "# Claude\n\n- [Root](AGENTS.md)",
            "# Claude\n\n" + route.replace("AGENTS.md", "docs/agents/AGENTS.md"),
            "# Claude\n\n" + route + "\n" + route,
            "# Claude <!--\n\n" + route,
        ):
            with self.subTest(body=body):
                self.put("CLAUDE.md", body + "\n")
                self.rejects("expected one H1 and one triggered Markdown route to AGENTS.md")

    def test_root_requires_a_triggered_direct_route(self) -> None:
        for entry in (
            "[Index](docs/agents/AGENTS.md)",
            "- [Security](docs/agents/security/AGENTS.md): READ WHEN editing — guidance.",
            "```markdown\n- [Index](docs/agents/AGENTS.md): READ WHEN editing — guidance.\n```",
            "<!--\n- [Index](docs/agents/AGENTS.md): READ WHEN editing — guidance.\n-->",
        ):
            with self.subTest(entry=entry):
                self.put("AGENTS.md", "# Root\n\n" + entry + "\n")
                self.rejects("one triggered route to the next-level agent index")

    def test_historical_path_exception_does_not_allow_broken_successor(self) -> None:
        self.put(
            "docs/agents/security/assurance/acceptance/module-acceptance-records.md",
            "# Records\n\n- **Second-stage path history (packet membership unchanged):**\n"
            "  - `docs/agents/security/old.md` → `docs/agents/security/new.md`\n",
        )
        check = Validator(self.corpus, True, self.expected)
        self.assertFalse(check.run())
        diagnostics = "\n".join(check.errors)
        self.assertNotIn("old.md", diagnostics)
        self.assertIn("missing prose path: 'docs/agents/security/new.md'", diagnostics)

    def test_claude_wrapper_rejects_wrong_target_or_missing_trigger(self) -> None:
        for old, new in (
            ("../../../.agents/skills/setup/SKILL.md", "../../.agents/skills/setup/SKILL.md"),
            ("../../../.agents/skills/setup/SKILL.md", "../../../README.md"),
            ("MUST READ FOR every setup invocation", "See setup"),
            ("with the original user arguments unchanged", "without any arguments"),
        ):
            with self.subTest(new=new):
                self.put(WRAPPER, WRAPPER_TEXT.replace(old, new))
                self.rejects("expected only the triggered canonical setup route")

    def test_claude_wrapper_rejects_duplicated_workflow(self) -> None:
        canonical = (self.root / ".agents/skills/setup/SKILL.md").read_text(encoding="utf-8")
        for body in (canonical, WRAPPER_TEXT + "\n## Inputs\n\nChoose a mode.\n"):
            with self.subTest(body=body):
                self.put(WRAPPER, body)
                self.rejects("expected only the triggered canonical setup route")

    def test_claude_wrapper_rejects_harness_arguments_and_extra_metadata(self) -> None:
        self.put(WRAPPER, WRAPPER_TEXT.replace("\n---", "\nmetadata: extra\n---", 1) + "$ARGUMENTS\n")
        self.rejects("portable name/description frontmatter", "harness-specific argument substitution")
