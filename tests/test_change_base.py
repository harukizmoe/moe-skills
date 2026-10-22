"""Regression tests for how much review a change needs (the change-size range).

The range is chosen by the gate, not by the author: `change_base` starts at the
newest task boundary — another task's handoff commit, or the workflow install —
so the number of commits a task happens to be split into cannot shrink it.

Every case builds its repository in a temporary directory, as D-003 requires,
and imports the gate from the skill source so the tests cover what installs.

Each case names the rule it distinguishes. A case that holds under the old
"parent of the last commit that touched code" rule as well is a guard for a
mistake the new rule makes easy, not a regression test, and says so.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
TOOLS = REPO_ROOT / "skills" / "ai-workflow-bootstrap" / "tools"
sys.path.insert(0, str(TOOLS))

from wfcheck.gitinfo import (  # noqa: E402
    EMPTY_TREE,
    change_base,
    commit_tree,
    diff_size,
    install_anchor,
)
from wfcheck.rules import Workspace, gate, task_boundaries  # noqa: E402

TASK = "T-1"


def lines(count: int, stem: str = "VALUE") -> str:
    """`count` distinct lines, so a commit really adds that many."""
    return "".join(f"{stem}_{i} = {i}\n" for i in range(count))


class Repo:
    """A temporary git repository holding just enough workflow state to gate."""

    def __init__(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.email", "gate@example.test")
        self.git("config", "user.name", "gate")

    def cleanup(self) -> None:
        self._tmp.cleanup()

    def git(self, *args: str) -> str:
        proc = subprocess.run(
            ["git", "-C", str(self.root), *args], check=False, capture_output=True, text=True
        )
        if proc.returncode != 0:
            raise AssertionError(f"git {' '.join(args)}: {proc.stderr}")
        return proc.stdout.strip()

    def write(self, rel: str, text: str) -> None:
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def commit(self, message: str) -> str:
        self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "-m", message)
        return self.git("rev-parse", "HEAD")

    def write_tasks(self, ids: list[str]) -> None:
        tasks = [{"id": task_id, "title": task_id, "depends_on": []} for task_id in ids]
        self.write(".ai-workflow/tasks/tasks.json", json.dumps({"tasks": tasks}, indent=2))

    def configure(self, review_max: int | None = None) -> None:
        """Declare the threshold, the way a project's config.sh does."""
        line = "" if review_max is None else f'WF_REVIEW_MAX="{review_max}"\n'
        self.write(".ai-workflow/config.sh", line + 'WF_TEST="true"\nWF_CHECK="true"\n')

    def install(self, extra: dict[str, str] | None = None, review_max: int | None = None) -> str:
        """One commit carrying what install.sh writes, plus optional real work."""
        self.write_tasks([TASK])
        self.configure(review_max)
        self.write(".ai-workflow/bin/test.sh", "#!/bin/sh\nexit 0\n")
        self.write(".ai-workflow/gate/wfcheck/__init__.py", '"""gate"""\n')
        self.write(".omp/agents/developer.md", "# developer\n")
        self.write("AGENTS.md", "# agents\n")
        self.write(".gitignore", "__pycache__/\n*.pyc\n")
        for rel, text in (extra or {}).items():
            self.write(rel, text)
        return self.commit("chore: install the workflow")

    def handoff(self, task_id: str, sha: str | None = None, message: str = "chore: evidence") -> str:
        """Record a handoff for `sha` (default HEAD) in its own commit."""
        sha = sha or self.git("rev-parse", "HEAD")
        payload = {
            "task_id": task_id,
            "commit_sha": sha,
            "tree": commit_tree(self.root, sha),
            "evidence": [],
            "author": "DevT-1",
            "author_role": "developer",
            "recorded_at": "2026-10-22T00:00:00Z",
        }
        self.write(f".ai-workflow/handoffs/{task_id}.json", json.dumps(payload, indent=2))
        self.commit(message)
        return sha


class ChangeBaseTest(unittest.TestCase):
    def setUp(self) -> None:
        self.repo = Repo()
        self.addCleanup(self.repo.cleanup)

    def report(self, task_id: str = TASK):
        return gate(Workspace(self.repo.root), task_id)

    def codes(self, report) -> set[str]:
        return {problem.code for problem in report.problems}

    def test_a_task_split_over_four_commits_is_measured_as_one_change(self) -> None:
        # The defect T-002 fixes: 1200 lines as four 300-line commits.
        #
        # Under the 0.3.0 rule the base was the parent of the last commit that
        # touched code, so this repository reported "300 lines, no review under
        # 400" and gated green with no reviewer — the commit layout decided the
        # review tier. The boundary rule measures the whole task, so the same
        # repository must report 1200 and refuse.
        self.repo.install(review_max=400)
        for index in range(4):
            self.repo.write(f"src/part{index}.py", lines(300, f"PART{index}"))
            self.repo.commit(f"part {index}")
        self.repo.handoff(TASK)

        report = self.report()
        self.assertEqual("1200 lines, review required over 400", report.facts["change_size"])
        self.assertIn("review-missing", self.codes(report))

    def test_installer_output_is_not_counted_as_authored_work(self) -> None:
        # A commit that carried only installer output is outside the range: the
        # ~1500 lines of vendored tooling are not what the task's author wrote.
        self.repo.write("README.md", "# project\n")
        self.repo.commit("initial")
        self.repo.install()
        self.repo.write("src/fix.py", lines(5))
        self.repo.commit("five-line fix")
        self.repo.handoff(TASK)

        report = self.report()
        self.assertEqual("5 lines, no review under 400", report.facts["change_size"])
        self.assertNotIn("review-missing", self.codes(report))

    def test_authored_work_mixed_into_the_install_commit_is_counted(self) -> None:
        # The install must never hide work that rode along with it: the anchor
        # falls back to the install's parent, so its 400 authored lines count.
        #
        # Under the 0.3.0 rule this reported the last commit only (5 lines), so
        # the mixed-in work was invisible and no reviewer was demanded.
        self.repo.write("README.md", "# project\n")
        self.repo.commit("initial")
        self.repo.install(extra={"big.py": lines(400, "BIG")})
        self.repo.write("src/fix.py", lines(5))
        self.repo.commit("five-line fix")
        self.repo.handoff(TASK)

        report = self.report()
        size = int(report.facts["change_size"].split()[0])
        self.assertGreaterEqual(size, 400, report.facts["change_size"])
        self.assertIn("review-missing", self.codes(report))

    def test_an_install_as_the_root_commit_is_still_excluded(self) -> None:
        # The install is frequently the repository's first commit, so the anchor
        # must be classified without a parent to diff against. Guards the
        # `rev^`-based shortcut: it fails on a root commit, so the install would
        # not be recognised and the whole repository would be measured.
        self.repo.install()
        self.repo.write("src/fix.py", lines(7))
        self.repo.commit("seven-line fix")
        self.repo.handoff(TASK)

        report = self.report()
        self.assertEqual("7 lines, no review under 400", report.facts["change_size"])
        self.assertNotIn("review-missing", self.codes(report))

    def test_a_task_range_ends_at_the_previous_task_handoff(self) -> None:
        # 500 lines delivered after the previous task settled must read as 500 —
        # not as the whole history, and not as the last of the task's commits.
        #
        # Under the 0.3.0 rule this read 250: the final commit alone, because the
        # base was that commit's parent.
        self.repo.install()
        self.repo.write("src/prior.py", lines(3000, "PRIOR"))
        self.repo.commit("prior task work")
        boundary = self.repo.handoff("T-0")

        self.repo.write_tasks(["T-0", TASK])
        self.repo.commit("chore: plan the next task")
        for half in range(2):
            self.repo.write(f"src/this{half}.py", lines(250, f"THIS{half}"))
            self.repo.commit(f"this task, half {half}")
        self.repo.handoff(TASK)

        ws = Workspace(self.repo.root)
        self.assertEqual([boundary], task_boundaries(ws, TASK))
        sized = gate(ws, TASK)
        self.assertEqual("500 lines, review required over 400", sized.facts["change_size"])

    def test_the_handoff_commit_does_not_become_the_whole_range(self) -> None:
        # The usual order is code, then evidence and handoff in a commit of their
        # own. That commit changed nothing but `.ai-workflow/`, so measuring from
        # it would report zero lines. Holds under 0.3.0 too, through its
        # state-only walk; it guards that walk's removal, since the new base is a
        # boundary and a boundary must never be the task's own handoff.
        self.repo.install(review_max=5)
        self.repo.write("src/app.py", lines(20))
        code = self.repo.commit("twenty-line change")
        self.repo.handoff(TASK, sha=code)
        self.assertNotEqual(code, self.repo.git("rev-parse", "HEAD"))

        report = self.report()
        self.assertIn("review required", report.facts["change_size"])

    def test_without_a_boundary_the_range_starts_at_the_empty_tree(self) -> None:
        # The honest fallback: a commit with no boundary behind it measures from
        # the start of history rather than from nothing. Undercounting is the
        # unrecoverable direction, so the empty tree is the safe answer.
        self.repo.write("early.py", lines(3, "EARLY"))
        early = self.repo.commit("work predating the workflow")
        self.repo.install()

        ws = Workspace(self.repo.root)
        self.assertIsNone(install_anchor(ws.root, early))
        self.assertEqual(EMPTY_TREE, change_base(ws.root, early, []))
        self.assertGreater(diff_size(ws.root, change_base(ws.root, early, []), early), 0)


if __name__ == "__main__":
    unittest.main()
