#!/usr/bin/env python3
"""Validate the skill contract for every directory under skills/.

The contract is the one the README states:

* every skill directory has a ``SKILL.md`` whose frontmatter opens with a bare
  ``---`` line and names ``name``, ``description`` and ``metadata.version``;
* ``name`` equals the directory name and is unique across the repository;
* ``metadata.version`` is ``X.Y.Z``;
* every skill has a ``CHANGELOG.md``;
* local links to ``references/``, ``scripts/`` and ``tests/`` resolve;
* every file in ``scripts/`` is executable and every ``*.sh`` parses.

Only the Python standard library is imported on purpose: the check has to run
before a push on a machine that has Python and nothing else (D-001).

Frontmatter is parsed with a deliberate subset, not a YAML engine (D-002): plain
scalars, double- or single-quoted single-line scalars, and one level of nesting
under a top-level key. Anything else is reported with its line number instead of
being guessed at.

Usage:
    python3 scripts/validate_skills.py [--root DIR]

Findings go to stderr as ``<path>: <message>`` (``<path>:<line>:`` when the
problem is a specific line); valid skills print ``ok: <name>`` on stdout. Exit
status is 1 if anything is wrong, 0 otherwise.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

VERSION_RE = re.compile(r"\d+\.\d+\.\d+")
# Frontmatter keys are plain identifiers; quoting or spaces would need a real
# YAML parser to interpret, so they are refused rather than guessed.
KEY_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_.-]*")
# Local markdown link targets, in the three forms markdown allows:
#   [a](references/x.md)         inline
#   [a](<references/x.md>)       inline with an angle-bracket destination
#   [a]: references/x.md         reference definition, at line start
# `#fragment` and `?query` are stripped before the path is resolved.
INLINE_LINK_RE = re.compile(r"\]\(\s*(?:<([^>\n]*)>|([^)\s>]+))")
REF_LINK_RE = re.compile(r"^ {0,3}\[[^\]\n]+\]:[ \t]*(?:<([^>\n]*)>|(\S+))", re.MULTILINE)
LOCAL_PREFIXES = ("./references/", "./scripts/", "./tests/",
                  "references/", "scripts/", "tests/")
# Interpreters whose syntax `bash -n` is an acceptable check for. A `#!` naming
# something else (python, node, zsh) is left to its own tooling: judging a
# language bash does not parse would report a false error.
SHELLS = frozenset({"sh", "bash", "dash", "ksh", "ash", "mksh"})
FENCE = "---"


@dataclass(frozen=True)
class Finding:
    """One violation, positioned so the reader can open the exact line."""

    path: Path
    message: str
    line: int | None = None

    def __str__(self) -> str:
        where = f"{self.path}:{self.line}" if self.line is not None else str(self.path)
        return f"{where}: {self.message}"


def parse_scalar(value: str) -> tuple[object, str | None]:
    """Parse one scalar; return (value, error message).

    Double-quoted values are decoded with ``json.loads`` because JSON string
    escapes are a subset of YAML's and descriptions in this repository are long
    quoted strings containing ``\\"``. ``json.loads`` rejects a malformed escape
    with a precise message, which is what we want to report.
    """
    if value == "":
        return "", None
    if value.startswith('"'):
        if len(value) < 2 or not value.endswith('"'):
            return None, "unterminated double-quoted value"
        try:
            return json.loads(value), None
        except json.JSONDecodeError as exc:
            return None, f"invalid double-quoted value ({exc.msg})"
    if value.startswith("'"):
        if len(value) < 2 or not value.endswith("'"):
            return None, "unterminated single-quoted value"
        return value[1:-1].replace("''", "'"), None
    return value, None


def parse_frontmatter(text: str, path: Path) -> tuple[dict, list[Finding]]:
    """Parse the block between the first two ``---`` lines.

    Returns whatever was understood plus every finding. Callers must not weigh
    fields when findings exist: a half-parsed block would make the rest a guess.
    """
    findings: list[Finding] = []
    lines = text.splitlines()
    if not lines or lines[0] != FENCE:
        return {}, [Finding(path, "frontmatter must start with a '---' line", 1)]
    try:
        # A closing fence, not an opening one: search only after line 1.
        close = lines.index(FENCE, 1)
    except ValueError:
        return {}, [Finding(path, "frontmatter closing '---' line is missing")]

    data: dict[str, object] = {}
    parent: str | None = None
    for number, raw in enumerate(lines[1:close], start=2):
        line = raw.rstrip()
        if not line.strip():
            continue
        if "\t" in line:
            findings.append(Finding(path, "tab characters are not supported in frontmatter", number))
            continue
        indent = len(line) - len(line.lstrip(" "))
        stripped = line[indent:]
        if stripped.startswith("- ") or stripped == "-":
            findings.append(Finding(path, "YAML lists are not supported in frontmatter", number))
            continue
        if ":" not in stripped:
            findings.append(Finding(path, "expected 'key: value'", number))
            continue

        key, _, raw_value = stripped.partition(":")
        key = key.strip()
        if not KEY_RE.fullmatch(key):
            findings.append(Finding(path, f"unsupported frontmatter key {key!r}", number))
            continue
        value = raw_value.strip()
        if value[:1] in ("|", ">"):
            findings.append(Finding(path, "block scalars are not supported in frontmatter", number))
            continue
        parsed, error = parse_scalar(value)
        if error is not None:
            findings.append(Finding(path, error, number))
            continue

        if indent == 0:
            if key in data:
                findings.append(Finding(path, f"duplicate frontmatter key {key!r}", number))
                continue
            # An empty value at column 0 opens a mapping for the indented lines.
            data[key] = {} if value == "" else parsed
            parent = key
            continue

        children = data.get(parent) if parent is not None else None
        if not isinstance(children, dict):
            findings.append(Finding(path, f"indented line without a mapping parent: {key!r}", number))
            continue
        if value == "":
            findings.append(Finding(path, "nested mappings deeper than one level are not supported", number))
            continue
        if key in children:
            findings.append(Finding(path, f"duplicate frontmatter key {key!r}", number))
            continue
        children[key] = parsed

    return data, findings


def link_targets(text: str) -> list[str]:
    """Every inline and reference-style link destination in ``text``."""
    targets: list[str] = []
    for match in INLINE_LINK_RE.finditer(text):
        # Group 1 is the angle-bracket form, group 2 the bare form.
        targets.append(match.group(1) if match.group(1) is not None else match.group(2))
    for match in REF_LINK_RE.finditer(text):
        targets.append(match.group(1) if match.group(1) is not None else match.group(2))
    return targets


def check_links(text: str, skill_dir: Path, skill_md: Path) -> list[Finding]:
    """Every local references/scripts/tests link must resolve inside the skill.

    The scope is deliberately narrow: `skills/...` links point at another skill
    and external URLs are not this check's business, so only destinations that
    start with one of those three directories are resolved.
    """
    findings: list[Finding] = []
    for raw in link_targets(text):
        target = re.split(r"[#?]", raw.strip(), maxsplit=1)[0]
        if not target.startswith(LOCAL_PREFIXES):
            continue
        # Normalize first: OS path resolution needs every intermediate
        # component to exist, so `scripts/../references/x.md` would fail merely
        # because the skill has no `scripts/` directory.
        target = os.path.normpath(target.removeprefix("./"))
        if not (skill_dir / target).exists():
            findings.append(Finding(skill_md, f"local link target not found: {target}"))
    return findings


def looks_like_shell(entry: Path) -> bool:
    """A `*.sh` name, or a `#!` line that names a shell interpreter."""
    if entry.name.endswith(".sh"):
        return True
    try:
        with entry.open("rb") as handle:
            first = handle.readline(200)
    except OSError:
        return False
    if not first.startswith(b"#!"):
        return False
    # `#!/usr/bin/env bash -e`, `#!/bin/sh`, `#!/usr/bin/env -S dash` all count.
    words = first[2:].decode("utf-8", "replace").split()
    return any(os.path.basename(word) in SHELLS for word in words if not word.startswith("-"))


def check_scripts(skill_dir: Path) -> list[Finding]:
    """Entries under scripts/ must be executable regular files; shells must parse.

    The replaced CI ran `bash -n` over every entry, not just `*.sh`, so an
    extension-less script with a syntax error has to fail here too: the trigger
    is the shebang, not the name. Directories are reported rather than walked —
    a nested tree under scripts/ is not a layout the contract describes.
    """
    findings: list[Finding] = []
    scripts_dir = skill_dir / "scripts"
    if not scripts_dir.is_dir():
        return findings
    bash = shutil.which("bash")
    for entry in sorted(scripts_dir.iterdir()):
        # `exists()` follows symlinks: false here means a dangling one, which is
        # exactly the case a bare `is_file()` check would drop on the floor.
        if not entry.exists():
            findings.append(Finding(entry, "dangling symlink"))
            continue
        if not entry.is_file():
            findings.append(Finding(entry, "not a regular file"))
            continue
        # Check the mode bits, not os.access: the latter ignores them for root.
        if not (entry.stat().st_mode & 0o111):
            findings.append(Finding(entry, "not executable"))
        # A missing bash is not this repository's failure; skip that half.
        if bash and looks_like_shell(entry):
            proc = subprocess.run(
                [bash, "-n", str(entry)],
                capture_output=True,
                text=True,
                check=False,
            )
            if proc.returncode != 0:
                detail = (proc.stderr.strip().splitlines() or ["bash -n failed"])[-1]
                findings.append(Finding(entry, f"shell syntax error: {detail}"))
    return findings


def check_skill(skill_dir: Path) -> tuple[list[Finding], str | None]:
    """Validate one skill directory; return its findings and its name if valid."""
    findings: list[Finding] = []
    skill_md = skill_dir / "SKILL.md"
    if not skill_md.is_file():
        return [Finding(skill_md, "SKILL.md is missing")], None
    try:
        text = skill_md.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        return [Finding(skill_md, f"not valid UTF-8 ({exc.reason})")], None

    data, parse_findings = parse_frontmatter(text, skill_md)
    if parse_findings:
        # Do not weigh fields from a block that did not parse cleanly.
        return parse_findings, None

    name = data.get("name")
    if not isinstance(name, str) or not name.strip():
        findings.append(Finding(skill_md, "frontmatter 'name' must be a non-empty string"))
    elif name != skill_dir.name:
        findings.append(
            Finding(skill_md, f"frontmatter name {name!r} is not the directory name {skill_dir.name!r}")
        )

    description = data.get("description")
    if not isinstance(description, str) or not description.strip():
        findings.append(Finding(skill_md, "frontmatter 'description' must be a non-empty string"))

    metadata = data.get("metadata")
    version = metadata.get("version") if isinstance(metadata, dict) else None
    if not isinstance(version, str) or not VERSION_RE.fullmatch(version):
        findings.append(Finding(skill_md, "frontmatter 'metadata.version' must be X.Y.Z"))

    changelog = skill_dir / "CHANGELOG.md"
    if not changelog.is_file():
        findings.append(Finding(changelog, "CHANGELOG.md is missing"))

    findings.extend(check_links(text, skill_dir, skill_md))
    findings.extend(check_scripts(skill_dir))
    return findings, (name if isinstance(name, str) else None)


def validate(root: Path) -> tuple[list[Finding], list[str]]:
    """Validate every skill under ``root``; return findings and valid names."""
    skills_dir = root / "skills"
    if not skills_dir.is_dir():
        return [Finding(skills_dir, "skills/ directory is missing")], []
    # Same set a shell's `skills/*/` would match: dot directories are skipped.
    dirs = sorted(p for p in skills_dir.iterdir() if p.is_dir() and not p.name.startswith("."))
    if not dirs:
        return [Finding(skills_dir, "no skill directories under skills/")], []

    findings: list[Finding] = []
    ok: list[str] = []
    seen: dict[str, Path] = {}
    for skill_dir in dirs:
        skill_findings, name = check_skill(skill_dir)
        if name is not None:
            if name in seen:
                skill_findings.append(
                    Finding(
                        skill_dir / "SKILL.md",
                        f"duplicate skill name {name!r} (also used by {seen[name]})",
                    )
                )
            else:
                # Record the name even when the skill has other findings: a
                # duplicate is a fact about the pair, not about one of them.
                seen[name] = skill_dir
        if skill_findings:
            findings.extend(skill_findings)
            continue
        ok.append(skill_dir.name)
    return findings, ok


def main(argv: list[str] | None = None) -> int:
    """Run the validator; returning an exit code keeps it callable from tests."""
    parser = argparse.ArgumentParser(description="Validate every skill under skills/.")
    parser.add_argument(
        "--root",
        default=None,
        help="repository root (default: the parent of this script's directory)",
    )
    args = parser.parse_args(argv)
    root = Path(args.root).resolve() if args.root else Path(__file__).resolve().parent.parent

    findings, ok = validate(root)
    for name in ok:
        print(f"ok: {name}")
    for finding in findings:
        print(finding, file=sys.stderr)
    return 1 if findings else 0


if __name__ == "__main__":
    raise SystemExit(main())
