"""Tests for scripts/validate_skills.py.

Every case builds its tree in a temporary directory (D-003): a fixture skill
committed next to the real ones would be walked by the validator, and a reader
would eventually mistake it for a published skill.

The validator is loaded by path rather than imported as a module so the tests do
not depend on a package layout that the repository does not have.
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
VALIDATOR_PATH = REPO_ROOT / "scripts" / "validate_skills.py"

_spec = importlib.util.spec_from_file_location("validate_skills", VALIDATOR_PATH)
assert _spec and _spec.loader
validator = importlib.util.module_from_spec(_spec)
sys.modules["validate_skills"] = validator
_spec.loader.exec_module(validator)


def write(path: Path, text: str, mode: int | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    if mode is not None:
        path.chmod(mode)


def frontmatter(
    name: str,
    description: str = 'A test skill. "quoted" and escaped \\" too.',
    version: str = "1.0.0",
) -> str:
    return (
        "---\n"
        f"name: {name}\n"
        f"description: {description}\n"
        "license: MIT\n"
        "metadata:\n"
        f"  version: {version}\n"
        "  owner: someone\n"
        "---\n"
        "\n"
        "# Test skill\n"
        "\n"
        "Body text.\n"
    )


def make_skill(root: Path, name: str, **fields: str) -> Path:
    """Create a minimal valid skill named ``name`` under ``root/skills``."""
    skill_dir = root / "skills" / name
    write(skill_dir / "SKILL.md", frontmatter(name, **fields))
    write(skill_dir / "CHANGELOG.md", "# Changelog\n")
    return skill_dir


def run_validator(root: Path) -> tuple[int, str, str]:
    """Call the validator in-process; return (exit code, stdout, stderr)."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = validator.main(["--root", str(root)])
    return code, out.getvalue(), err.getvalue()


class ValidatorTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        (self.root / "skills").mkdir()
        self.addCleanup(self._tmp.cleanup)

    def assertFailsNaming(self, path: Path, needle: str = "") -> tuple[int, str, str]:
        code, out, err = run_validator(self.root)
        self.assertEqual(code, 1, f"expected failure, got:\nstdout={out}\nstderr={err}")
        self.assertIn(str(path), err, f"stderr does not name {path}:\n{err}")
        if needle:
            self.assertIn(needle, err)
        return code, out, err

    # -- clean tree ---------------------------------------------------------

    def test_clean_tree_passes(self) -> None:
        make_skill(self.root, "alpha")
        make_skill(self.root, "beta")
        code, out, err = run_validator(self.root)
        self.assertEqual(code, 0, err)
        self.assertEqual(out.splitlines(), ["ok: alpha", "ok: beta"])
        self.assertEqual(err, "")

    def test_subprocess_cli_contract(self) -> None:
        """The real entry point: exit status, stdout, stderr, no arguments."""
        make_skill(self.root, "alpha")
        ok = subprocess.run(
            [sys.executable, str(VALIDATOR_PATH), "--root", str(self.root)],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(ok.returncode, 0, ok.stderr)
        self.assertEqual(ok.stdout, "ok: alpha\n")

        (self.root / "skills" / "alpha" / "CHANGELOG.md").unlink()
        bad = subprocess.run(
            [sys.executable, str(VALIDATOR_PATH), "--root", str(self.root)],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(bad.returncode, 1)
        self.assertIn(str(self.root / "skills" / "alpha" / "CHANGELOG.md"), bad.stderr)
        self.assertEqual(bad.stdout, "")

    def test_real_repository_passes(self) -> None:
        """Integration: the committed tree is what CI sees."""
        proc = subprocess.run(
            [sys.executable, str(VALIDATOR_PATH)],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("ok: ai-workflow-bootstrap", proc.stdout)
        self.assertIn("ok: herdr-collab", proc.stdout)
        code, out, _ = run_validator(REPO_ROOT)
        self.assertEqual(code, 0)
        self.assertIn("ok: ai-workflow-bootstrap", out)

    # -- one violation per test --------------------------------------------

    def test_missing_skill_md(self) -> None:
        skill_dir = make_skill(self.root, "alpha")
        (skill_dir / "SKILL.md").unlink()
        self.assertFailsNaming(skill_dir / "SKILL.md")

    def test_name_differs_from_directory(self) -> None:
        skill_dir = make_skill(self.root, "alpha")
        write(skill_dir / "SKILL.md", frontmatter("beta"))
        self.assertFailsNaming(skill_dir / "SKILL.md", "directory")

    def test_duplicate_name(self) -> None:
        make_skill(self.root, "alpha")
        other = self.root / "skills" / "beta"
        write(other / "SKILL.md", frontmatter("alpha"))
        write(other / "CHANGELOG.md", "# Changelog\n")
        self.assertFailsNaming(other / "SKILL.md", "duplicate")

    def test_empty_description(self) -> None:
        skill_dir = make_skill(self.root, "alpha")
        write(skill_dir / "SKILL.md", frontmatter("alpha", description='""'))
        self.assertFailsNaming(skill_dir / "SKILL.md", "description")

    def test_version_not_semver(self) -> None:
        skill_dir = make_skill(self.root, "alpha")
        write(skill_dir / "SKILL.md", frontmatter("alpha", version='"v1"'))
        self.assertFailsNaming(skill_dir / "SKILL.md", "metadata.version")

    def test_missing_changelog(self) -> None:
        skill_dir = make_skill(self.root, "alpha")
        (skill_dir / "CHANGELOG.md").unlink()
        self.assertFailsNaming(skill_dir / "CHANGELOG.md")

    def test_dangling_reference_link(self) -> None:
        skill_dir = make_skill(self.root, "alpha")
        text = frontmatter("alpha") + "\nSee [protocol](references/protocol.md#top).\n"
        write(skill_dir / "SKILL.md", text)
        self.assertFailsNaming(skill_dir / "SKILL.md", "references/protocol.md")

        write(skill_dir / "references" / "protocol.md", "# Protocol\n")
        code, out, err = run_validator(self.root)
        self.assertEqual(code, 0, err)
        self.assertEqual(out.splitlines(), ["ok: alpha"])

    def test_nonexecutable_script(self) -> None:
        skill_dir = make_skill(self.root, "alpha")
        script = skill_dir / "scripts" / "check.sh"
        write(script, "#!/bin/sh\nexit 0\n", mode=0o644)
        self.assertFailsNaming(script, "not executable")

    def test_shell_syntax_error(self) -> None:
        skill_dir = make_skill(self.root, "alpha")
        script = skill_dir / "scripts" / "bad.sh"
        write(script, "#!/bin/sh\nif [ 1 = 1 ]; then\n", mode=0o755)
        self.assertFailsNaming(script, "syntax")

    def test_shell_syntax_error_without_extension(self) -> None:
        """REV-001: the shebang, not the name, makes a script shell."""
        skill_dir = make_skill(self.root, "alpha")
        script = skill_dir / "scripts" / "run"
        write(script, "#!/bin/bash\nfor i in 1 2; do\n", mode=0o755)
        self.assertFailsNaming(script, "syntax")

    def test_non_shell_extensionless_file_is_not_parsed_as_shell(self) -> None:
        """A python helper is executable and valid; `bash -n` must not judge it."""
        skill_dir = make_skill(self.root, "alpha")
        write(skill_dir / "scripts" / "helper", "#!/usr/bin/env python3\nprint(1)\n", mode=0o755)
        code, out, err = run_validator(self.root)
        self.assertEqual(code, 0, err)
        self.assertEqual(out.splitlines(), ["ok: alpha"])

    def test_dangling_symlink_in_scripts(self) -> None:
        """REV-002: a link to a missing file is not a file, and is not skipped."""
        skill_dir = make_skill(self.root, "alpha")
        link = skill_dir / "scripts" / "gone.sh"
        link.parent.mkdir(parents=True, exist_ok=True)
        link.symlink_to(skill_dir / "scripts" / "nowhere")
        self.assertFailsNaming(link, "dangling")

    def test_directory_in_scripts(self) -> None:
        """REV-002: a nested directory is reported, not walked or ignored."""
        skill_dir = make_skill(self.root, "alpha")
        nested = skill_dir / "scripts" / "helpers"
        nested.mkdir(parents=True)
        self.assertFailsNaming(nested, "not a regular file")

    def test_angle_bracket_link(self) -> None:
        """REV-003: `](<references/x.md>)` is a link like any other."""
        skill_dir = make_skill(self.root, "alpha")
        text = frontmatter("alpha") + "\nSee [p](<references/missing.md>?x=1#top).\n"
        write(skill_dir / "SKILL.md", text)
        self.assertFailsNaming(skill_dir / "SKILL.md", "references/missing.md")

        write(skill_dir / "references" / "missing.md", "# ok\n")
        code, _, err = run_validator(self.root)
        self.assertEqual(code, 0, err)

    def test_reference_definition_link(self) -> None:
        """REV-003: `[label]: references/x.md` is checked too."""
        skill_dir = make_skill(self.root, "alpha")
        text = frontmatter("alpha") + "\nSee [protocol][p].\n\n[p]: ./references/absent.md\n"
        write(skill_dir / "SKILL.md", text)
        self.assertFailsNaming(skill_dir / "SKILL.md", "references/absent.md")

        write(skill_dir / "references" / "absent.md", "# ok\n")
        code, _, err = run_validator(self.root)
        self.assertEqual(code, 0, err)

    def test_external_and_inter_skill_links_are_ignored(self) -> None:
        skill_dir = make_skill(self.root, "alpha")
        text = (
            frontmatter("alpha")
            + "\n[site](https://example.com/references/x.md)\n"
            + "[other](../beta/references/x.md)\n"
            '[def]: https://example.com/tests/x.md\n'
        )
        write(skill_dir / "SKILL.md", text)
        code, _, err = run_validator(self.root)
        self.assertEqual(code, 0, err)

    def test_double_quoted_description_with_escape(self) -> None:
        """REV-004: the `json.loads` branch decodes escapes, not just strips quotes."""
        skill_dir = make_skill(self.root, "alpha")
        text = (
            "---\n"
            "name: alpha\n"
            'description: "He said \\"hi\\" — ok"\n'
            "metadata:\n"
            "  version: 1.0.0\n"
            "---\n"
        )
        write(skill_dir / "SKILL.md", text)
        code, out, err = run_validator(self.root)
        self.assertEqual(code, 0, err)
        self.assertEqual(out.splitlines(), ["ok: alpha"])
        # And the decoded value is what the field rule sees.
        data, findings = validator.parse_frontmatter(text, skill_dir / "SKILL.md")
        self.assertEqual(findings, [])
        self.assertEqual(data["description"], 'He said "hi" — ok')

    def test_malformed_escape_in_quoted_value(self) -> None:
        """REV-004: a bad escape is refused with its line, never guessed at."""
        skill_dir = make_skill(self.root, "alpha")
        write(
            skill_dir / "SKILL.md",
            '---\nname: alpha\ndescription: "bad \\q escape"\nmetadata:\n  version: 1.0.0\n---\n',
        )
        _, _, err = self.assertFailsNaming(skill_dir / "SKILL.md", "double-quoted")
        self.assertIn(":3:", err)

    # -- parser rules -------------------------------------------------------

    def test_frontmatter_must_open_with_fence(self) -> None:
        skill_dir = make_skill(self.root, "alpha")
        write(skill_dir / "SKILL.md", "name: alpha\n" + frontmatter("alpha"))
        self.assertFailsNaming(skill_dir / "SKILL.md", "---")

    def test_unclosed_frontmatter(self) -> None:
        skill_dir = make_skill(self.root, "alpha")
        write(skill_dir / "SKILL.md", "---\nname: alpha\ndescription: x\n")
        self.assertFailsNaming(skill_dir / "SKILL.md", "closing")

    def test_unparseable_construct_names_line(self) -> None:
        skill_dir = make_skill(self.root, "alpha")
        write(
            skill_dir / "SKILL.md",
            '---\nname: alpha\ndescription: "x"\ntags:\n  - one\nmetadata:\n  version: 1.0.0\n---\n',
        )
        _, _, err = self.assertFailsNaming(skill_dir / "SKILL.md", "list")
        self.assertIn(":5:", err)

    def test_no_skill_directories(self) -> None:
        code, _, err = run_validator(self.root)
        self.assertEqual(code, 1)
        self.assertIn(str(self.root / "skills"), err)


if __name__ == "__main__":
    unittest.main()
