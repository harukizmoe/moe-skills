"""Tests for how much review a change needs (the change-size range).

The range is chosen by the gate, not by the author. `change_base` starts at the
newest boundary behind the handoff, and a boundary is only a *settled* declared
dependency: a task running in parallel does not cut the range short, and a
handoff naming someone else's interior commit buys nothing until its author also
produces the evidence and the review that commit needs.

Every case builds its repository in a temporary directory, as D-003 requires,
and imports the gate from the skill source so the tests cover what installs.

Each case states its standing against 0.3.0 in a line starting `Regression:` or
`Guard:` (or `New rule:` where 0.3.0 has no equivalent call at all):

* regression - fails under 0.3.0 ("parent of the last commit that touched code"),
  so it is a real test of this change;
* guard      - passes under both rules; it pins a property the new rule makes
  easy to lose, and is not evidence the defect is fixed.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SKILL = REPO_ROOT / "skills" / "ai-workflow-bootstrap"
TOOLS = SKILL / "tools"
sys.path.insert(0, str(TOOLS))

from wfcheck import rules  # noqa: E402
from wfcheck.cli import _status_rows  # noqa: E402
from wfcheck.gitinfo import (  # noqa: E402
    EMPTY_TREE,
    change_base,
    commit_tree,
    carries_only_installer_output,
    diff_size,
    install_anchor,
)
from wfcheck.model import SchemaError  # noqa: E402
from wfcheck.rules import (  # noqa: E402
    Memo,
    Workspace,
    gate,
    needs_review,
    task_boundaries,
    task_state,
)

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

    def write_tasks(self, ids: list[str], deps: dict[str, list[str]] | None = None) -> None:
        deps = deps or {}
        tasks = [
            {"id": task_id, "title": task_id, "depends_on": deps.get(task_id, [])}
            for task_id in ids
        ]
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

    def evidence(self, task_id: str, sha: str, kind: str = "test") -> str:
        """Record a passing evidence run against `sha`'s own tree."""
        rel = f".ai-workflow/evidence/{task_id}-{kind}.json"
        self.write(
            rel,
            json.dumps(
                {
                    "task_id": task_id,
                    "kind": kind,
                    "exit_code": 0,
                    "command": "true",
                    "tree": commit_tree(self.root, sha),
                },
                indent=2,
            ),
        )
        return rel

    def both_evidence(self, task_id: str, sha: str) -> list[str]:
        return [self.evidence(task_id, sha, kind) for kind in ("test", "check")]

    def review(
        self,
        task_id: str,
        sha: str,
        verdict: str = "approved",
        round_no: int = 1,
        reviewer: str = "RevT-1",
    ) -> str:
        rel = f".ai-workflow/reviews/{task_id}-r{round_no}.json"
        self.write(
            rel,
            json.dumps(
                {
                    "task_id": task_id,
                    "round": round_no,
                    "reviewed_sha": sha,
                    "verdict": verdict,
                    "findings": [],
                    "reviewer": reviewer,
                    "reviewer_role": "reviewer",
                },
                indent=2,
            ),
        )
        return rel

    def handoff(
        self,
        task_id: str,
        sha: str | None = None,
        evidence: list[str] | None = None,
        message: str = "chore: evidence",
    ) -> str:
        """Record a handoff for `sha` (default HEAD) in its own commit."""
        sha = sha or self.git("rev-parse", "HEAD")
        payload = {
            "task_id": task_id,
            "commit_sha": sha,
            "tree": commit_tree(self.root, sha),
            "evidence": evidence or [],
            "author": f"Dev{task_id}",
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

    def report(self, task_id: str = TASK, strict: bool = True):
        return gate(Workspace(self.repo.root), task_id, strict=strict)

    def codes(self, report) -> set[str]:
        return {problem.code for problem in report.problems}

    def size(self, task_id: str = TASK) -> int:
        """The size the gate measures for `task_id`, read from its own rules."""
        ws = Workspace(self.repo.root)
        handoff = ws.handoff(task_id)
        base = change_base(ws.root, handoff.commit_sha, task_boundaries(ws, task_id))
        return diff_size(ws.root, base, handoff.commit_sha)

    # --- the defect itself -------------------------------------------------

    def test_a_task_split_over_four_commits_is_measured_as_one_change(self) -> None:
        # Regression: under 0.3.0 the base was the parent of the last commit that
        # touched code, so this repository reported "300 lines, no review under
        # 400" and gated green with no reviewer — the commit layout decided the
        # review tier. The boundary rule measures the whole task.
        self.repo.install(review_max=400)
        for index in range(4):
            self.repo.write(f"src/part{index}.py", lines(300, f"PART{index}"))
            self.repo.commit(f"part {index}")
        self.repo.handoff(TASK)

        report = self.report()
        self.assertEqual("1200 lines, review required over 400", report.facts["change_size"])
        self.assertIn("review-missing", self.codes(report))

    def test_installer_output_is_not_counted_as_authored_work(self) -> None:
        # Guard: 0.3.0 also skipped the install (through its state-only walk), so
        # this pins the property rather than proving the fix. The ~1500 lines of
        # vendored tooling are not what the task's author wrote.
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
        # Regression: under 0.3.0 this reported the last commit only (5 lines), so
        # the 400 lines that rode along with the install were invisible and no
        # reviewer was demanded.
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
        # Guard: holds under 0.3.0 too, through its state-only walk. The install
        # is frequently the repository's first commit, so the anchor must be
        # classified without a parent to diff against — a `rev^`-based shortcut
        # fails there and the whole repository would be measured.
        self.repo.install()
        self.repo.write("src/fix.py", lines(7))
        self.repo.commit("seven-line fix")
        self.repo.handoff(TASK)

        report = self.report()
        self.assertEqual("7 lines, no review under 400", report.facts["change_size"])
        self.assertNotIn("review-missing", self.codes(report))

    def test_a_task_range_ends_at_the_previous_task_handoff(self) -> None:
        # Regression: under 0.3.0 this read 250 — the final commit alone, because
        # the base was that commit's parent. The previous task's settled handoff
        # is the boundary, so this task pays for 500 lines and not for 3000.
        self.repo.install()
        self.repo.write("src/prior.py", lines(3000, "PRIOR"))
        prior = self.repo.commit("prior task work")
        prior_evidence = self.repo.both_evidence("T-0", prior)
        self.repo.review("T-0", prior)
        boundary = self.repo.handoff("T-0", sha=prior, evidence=prior_evidence)

        self.repo.write_tasks(["T-0", TASK], deps={TASK: ["T-0"]})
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
        # Guard: holds under 0.3.0 too, through its state-only walk; it guards
        # that walk's removal. The usual order is code, then evidence and handoff
        # in a commit of their own — that commit changed nothing but
        # `.ai-workflow/`, so measuring from it would report zero lines.
        self.repo.install(review_max=5)
        self.repo.write("src/app.py", lines(20))
        code = self.repo.commit("twenty-line change")
        self.repo.handoff(TASK, sha=code)
        self.assertNotEqual(code, self.repo.git("rev-parse", "HEAD"))

        report = self.report()
        self.assertIn("review required", report.facts["change_size"])

    def test_without_a_boundary_the_range_starts_at_the_empty_tree(self) -> None:
        # New rule: 0.3.0's `change_base` has no boundaries argument, so there is
        # no call to compare against. The honest fallback measures from the start
        # of history rather than from nothing: undercounting is the unrecoverable
        # direction, so the empty tree is the safe answer.
        self.repo.write("early.py", lines(3, "EARLY"))
        early = self.repo.commit("work predating the workflow")
        self.repo.install()

        ws = Workspace(self.repo.root)
        self.assertIsNone(install_anchor(ws.root, early))
        self.assertEqual(EMPTY_TREE, change_base(ws.root, early, []))
        self.assertGreater(diff_size(ws.root, change_base(ws.root, early, []), early), 0)

    # --- REV-001 / REV-002: a boundary must be earned ----------------------

    def test_a_forged_sibling_handoff_does_not_shrink_the_range(self) -> None:
        # Regression: REV-001's reproduction. 0.3.0 measured 300; the round-1
        # boundary rule measured 600, because any other listed task's handoff
        # counted. Only declared dependencies count now, so a sibling handoff
        # naming this task's interior commit is ignored and the whole 1200 is
        # measured. (The forged task itself is refused when it is gated.)
        self.repo.install(review_max=400)
        shas = []
        for index in range(4):
            self.repo.write(f"src/part{index}.py", lines(300, f"PART{index}"))
            shas.append(self.repo.commit(f"part {index}"))
        # A forged sibling: a real commit, a real tree, no evidence, not a dep.
        self.repo.write_tasks([TASK, "T-9"])
        self.repo.handoff("T-9", sha=shas[1])
        self.repo.handoff(TASK, sha=shas[-1])

        ws = Workspace(self.repo.root)
        self.assertEqual([], task_boundaries(ws, TASK))
        report = gate(ws, TASK)
        self.assertEqual("1200 lines, review required over 400", report.facts["change_size"])
        self.assertIn("review-missing", self.codes(report))

    def test_a_parallel_task_does_not_cut_the_range_short(self) -> None:
        # Regression: REV-002's reproduction, and the honest version of the same
        # defect. T-0 is not a dependency of T-1, so its handoff landing in the
        # middle of T-1's work must not bound T-1's range. 0.3.0 read 300; the
        # round-1 rule read 300, 600 or 900 depending on the interleaving. The
        # safe direction is an overcount, never a silent 300.
        self.repo.install(review_max=400)
        self.repo.write_tasks([TASK, "T-0"])
        for index in range(4):
            self.repo.write(f"src/part{index}.py", lines(300, f"PART{index}"))
            sha = self.repo.commit(f"part {index}")
            if index == 1:
                # A settled parallel task, landing mid-range.
                evidence = self.repo.both_evidence("T-0", sha)
                self.repo.review("T-0", sha)
                self.repo.handoff("T-0", sha=sha, evidence=evidence)
        self.repo.handoff(TASK, sha=sha)

        ws = Workspace(self.repo.root)
        self.assertEqual([], task_boundaries(ws, TASK))
        report = gate(ws, TASK)
        size = int(report.facts["change_size"].split()[0])
        self.assertGreaterEqual(size, 1200, report.facts["change_size"])
        self.assertIn("review-missing", self.codes(report))

    def test_a_dependency_that_cannot_settle_is_refused(self) -> None:
        # Regression: REV-001's forger now declares the dependency it forged, so
        # the boundary would apply. It must not: the dep carries no evidence, so
        # it has not earned the right to bound anything, and the gate names it
        # instead of quietly measuring the tail.
        self.repo.install(review_max=400)
        shas = []
        for index in range(4):
            self.repo.write(f"src/part{index}.py", lines(300, f"PART{index}"))
            shas.append(self.repo.commit(f"part {index}"))
        self.repo.write_tasks([TASK, "T-9"], deps={TASK: ["T-9"]})
        self.repo.handoff("T-9", sha=shas[1])
        self.repo.handoff(TASK, sha=shas[-1])

        ws = Workspace(self.repo.root)
        self.assertEqual([], task_boundaries(ws, TASK))
        report = gate(ws, TASK)
        problems = {problem.code: problem.detail for problem in report.problems}
        self.assertIn("boundary-unsettled", problems)
        self.assertIn("T-9", problems["boundary-unsettled"])
        # The printed state must not claim more than the problems do.
        self.assertEqual("revise", report.facts["state"])
        # The refused boundary is also not used, so the size is the whole task.
        self.assertEqual("1200 lines, review required over 400", report.facts["change_size"])

    def test_a_forged_dependency_that_settles_still_costs_its_own_review(self) -> None:
        # Regression: under 0.3.0 this task read 300 (its last commit alone), so
        # the claimed work of the "forged" dependency was invisible. The property
        # D-008 protects is that shrinking a task requires the work to be claimed
        # by another task that passes its own gate at its own size: here the
        # dependency is fully settled — evidence at its own tree plus an approved
        # review, because its 600 lines are over the limit — so the boundary is
        # accepted and the pair still totals 1200.
        self.repo.install(review_max=400)
        shas = []
        for index in range(4):
            self.repo.write(f"src/part{index}.py", lines(300, f"PART{index}"))
            shas.append(self.repo.commit(f"part {index}"))
        boundary = shas[1]
        self.repo.write_tasks([TASK, "T-9"], deps={TASK: ["T-9"]})
        evidence = self.repo.both_evidence("T-9", boundary)
        self.repo.review("T-9", boundary)
        self.repo.handoff("T-9", sha=boundary, evidence=evidence)
        self.repo.handoff(TASK, sha=shas[-1])

        ws = Workspace(self.repo.root)
        self.assertEqual([boundary], task_boundaries(ws, TASK))
        self.assertNotIn("boundary-unsettled", self.codes(gate(ws, TASK)))
        self.assertEqual(600, self.size(TASK))
        # The dep's own range starts at the install, so the pair covers all 1200.
        self.assertEqual(600, self.size("T-9"))
        self.assertEqual(1200, self.size(TASK) + self.size("T-9"))

    # --- chains keep their exact sizes -------------------------------------

    def test_a_dependency_chain_measures_each_task_exactly(self) -> None:
        # Guard: the safe direction must not become a tax. A sequential chain
        # partitions the history, so each task pays for its own work and no more.
        self.repo.install(review_max=400)
        self.repo.write_tasks(
            ["T-A", "T-B", "T-C"], deps={"T-B": ["T-A"], "T-C": ["T-B"]}
        )
        self.repo.commit("chore: plan three tasks")

        sizes = {"T-A": 300, "T-B": 200, "T-C": 100}
        previous = None
        for task_id, count in sizes.items():
            self.repo.write(f"src/{task_id}.py", lines(count, task_id.replace("-", "")))
            sha = self.repo.commit(f"{task_id} work")
            evidence = self.repo.both_evidence(task_id, sha)
            self.repo.handoff(task_id, sha=sha, evidence=evidence)
            previous = sha
        self.assertIsNotNone(previous)

        for task_id, expected in sizes.items():
            self.assertEqual(expected, self.size(task_id), task_id)
            report = gate(Workspace(self.repo.root), task_id, strict=False)
            self.assertTrue(report.ok, f"{task_id}: {[str(p) for p in report.problems]}")
            self.assertFalse(needs_review(Workspace(self.repo.root), Workspace(self.repo.root).handoff(task_id)))

    # --- INSTALL_PATHS cannot drift silently (REV-004) ---------------------

    def test_the_real_installer_output_is_classified_as_installer_output(self) -> None:
        # Guard: pins INSTALL_PATHS to what scripts/install.sh actually writes. If
        # the installer grows a path the list does not know, the install commit
        # stops being recognised and vendored tooling starts counting as authored
        # work — the failure criterion 8 promises will not happen.
        env = {**os.environ, "GIT_AUTHOR_NAME": "gate", "GIT_AUTHOR_EMAIL": "gate@example.test"}
        env.update({"GIT_COMMITTER_NAME": "gate", "GIT_COMMITTER_EMAIL": "gate@example.test"})
        self.repo.write("README.md", "# project\n")
        self.repo.commit("initial")
        proc = subprocess.run(
            ["sh", str(SKILL / "scripts" / "install.sh"), str(self.repo.root)],
            check=False,
            capture_output=True,
            text=True,
            env=env,
        )
        self.assertEqual(0, proc.returncode, proc.stderr)
        install = self.repo.commit("chore: install the workflow")

        self.assertTrue(
            carries_only_installer_output(self.repo.root, install),
            "install.sh wrote a path INSTALL_PATHS does not list",
        )
        self.assertEqual(install, install_anchor(self.repo.root, install))

    # --- a boundary must be a claim its own gate would pass (REV-005) ------

    def _four_commits_and_dep(self, commit_sha: str) -> list[str]:
        """T-9's handoff names `commit_sha`; T-1 depends on it and owns the tail.

        Returns the four 300-line shas, so a caller can choose the interior
        commit a forged or imperfect dependency claims.
        """
        self.repo.install(review_max=400)
        shas = []
        for index in range(4):
            self.repo.write(f"src/part{index}.py", lines(300, f"PART{index}"))
            shas.append(self.repo.commit(f"part {index}"))
        self.repo.write_tasks([TASK, "T-9"], deps={TASK: ["T-9"]})
        return shas

    def _dep_handoff(self, sha: str, evidence: list[str], reviewer: str = "RevT-9") -> None:
        if evidence:
            self.repo.review("T-9", sha, reviewer=reviewer)
        self.repo.handoff("T-9", sha=sha, evidence=evidence)

    def test_a_self_reviewed_dependency_cannot_bound_the_range(self) -> None:
        # Regression: REV-005 A. The dependency's own review names its author, so
        # its gate refuses `review-self`. `_settled` used to re-derive settlement
        # from a subset of the gate's checks and accepted it, letting 300 of 1200
        # authored lines merge with no review. Settlement now *is* the claim check.
        shas = self._four_commits_and_dep("")
        boundary = shas[1]
        self._dep_handoff(boundary, self.repo.both_evidence("T-9", boundary), reviewer="DevT-9")
        self.repo.handoff(TASK, sha=shas[-1])

        ws = Workspace(self.repo.root)
        self.assertIn("review-self", {p.code for p in gate(ws, "T-9").problems})
        self.assertEqual([], task_boundaries(ws, TASK))
        report = gate(ws, TASK)
        self.assertIn("boundary-unsettled", self.codes(report))
        self.assertEqual("1200 lines, review required over 400", report.facts["change_size"])

    def test_a_dependency_whose_tree_does_not_match_its_commit_cannot_bound(self) -> None:
        # Regression: REV-005 B. Handoff and evidence agree on a tree that is not
        # the commit's, so settlement's local comparison passed while the gate
        # refused `tree-mismatch`. Same hole, different check.
        shas = self._four_commits_and_dep("")
        boundary = shas[1]
        evidence = self.repo.both_evidence("T-9", boundary)
        forged = "f" * 40
        for rel in evidence:
            payload = json.loads((self.repo.root / rel).read_text())
            payload["tree"] = forged
            self.repo.write(rel, json.dumps(payload))
        self.repo.review("T-9", boundary)
        self.repo.write(
            ".ai-workflow/handoffs/T-9.json",
            json.dumps(
                {
                    "task_id": "T-9",
                    "commit_sha": boundary,
                    "tree": forged,
                    "evidence": evidence,
                    "author": "DevT-9",
                    "author_role": "developer",
                },
                indent=2,
            ),
        )
        self.repo.commit("chore: T-9 handoff")
        self.repo.handoff(TASK, sha=shas[-1])

        ws = Workspace(self.repo.root)
        self.assertIn("tree-mismatch", {p.code for p in gate(ws, "T-9").problems})
        self.assertEqual([], task_boundaries(ws, TASK))
        self.assertIn("boundary-unsettled", self.codes(gate(ws, TASK)))

    def test_evidence_belonging_to_another_task_cannot_settle_a_dependency(self) -> None:
        # Regression: REV-005 C. The records are green at the dependency's tree but
        # name a different task; the gate refuses `evidence-task`, so the boundary
        # must be refused too.
        shas = self._four_commits_and_dep("")
        boundary = shas[1]
        rels = []
        for kind in ("test", "check"):
            rel = f".ai-workflow/evidence/T-9-{kind}.json"
            self.repo.write(
                rel,
                json.dumps(
                    {
                        "task_id": "T-OTHER",
                        "kind": kind,
                        "exit_code": 0,
                        "command": "true",
                        "tree": commit_tree(self.repo.root, boundary),
                    },
                    indent=2,
                ),
            )
            rels.append(rel)
        self.repo.review("T-9", boundary)
        self.repo.handoff("T-9", sha=boundary, evidence=rels)
        self.repo.handoff(TASK, sha=shas[-1])

        ws = Workspace(self.repo.root)
        dep_codes = {p.code for p in gate(ws, "T-9").problems}
        self.assertIn("evidence-task", dep_codes)
        self.assertEqual([], task_boundaries(ws, TASK))
        self.assertIn("boundary-unsettled", self.codes(gate(ws, TASK)))

    # --- state and gate agree (REV-006) ------------------------------------

    def test_a_task_refused_for_an_open_dependency_is_not_merged(self) -> None:
        # Regression: REV-006. T-1's own artifacts are clean and approved; only its
        # dependency is untouched. `task_state` used to map just `boundary-unsettled`
        # to revise, so it printed `merged`, and T-2 then read `dep:T-1 merged` and
        # passed — an unstarted dependency laundered through two levels.
        self.repo.install(review_max=400)
        self.repo.write_tasks(["T-0", TASK, "T-2"], deps={TASK: ["T-0"], "T-2": [TASK]})
        self.repo.commit("chore: plan")
        self.repo.write("src/t1.py", lines(900, "T1"))
        sha = self.repo.commit("T-1 work")
        evidence = self.repo.both_evidence(TASK, sha)
        self.repo.review(TASK, sha)
        self.repo.handoff(TASK, sha=sha, evidence=evidence)
        self.repo.write("src/t2.py", lines(5, "T2"))
        sha2 = self.repo.commit("T-2 work")
        evidence2 = self.repo.both_evidence("T-2", sha2)
        self.repo.handoff("T-2", sha=sha2, evidence=evidence2)

        ws = Workspace(self.repo.root)
        report = gate(ws, TASK)
        self.assertIn("dependency-open", self.codes(report))
        self.assertEqual("revise", report.facts["state"])
        self.assertEqual("revise", task_state(ws, TASK))
        # And the dependent cannot inherit the laundering.
        dependent = gate(ws, "T-2")
        self.assertIn("dependency-open", self.codes(dependent))

    # --- a dependency that never started is not a boundary claim (REV-007) -

    def test_a_dependency_without_a_handoff_is_open_not_a_stale_boundary(self) -> None:
        # Guard: the code already deferred this case; the docs said it was
        # `boundary-unsettled`. Pin the behaviour so prose and code agree: no
        # handoff means no boundary claim to judge, only missing work.
        self.repo.install(review_max=400)
        self.repo.write_tasks(["T-0", TASK], deps={TASK: ["T-0"]})
        self.repo.commit("chore: plan")
        self.repo.write("src/t1.py", lines(5, "T1"))
        sha = self.repo.commit("T-1 work")
        evidence = self.repo.both_evidence(TASK, sha)
        self.repo.handoff(TASK, sha=sha, evidence=evidence)

        report = gate(Workspace(self.repo.root), TASK)
        self.assertIn("dependency-open", self.codes(report))
        self.assertNotIn("boundary-unsettled", self.codes(report))

    # --- duplicate dependencies are a schema error (REV-008) ---------------

    def test_a_duplicate_dependency_is_rejected(self) -> None:
        # Regression: repeated entries duplicated the refusal line and overwrote
        # the same fact; the graph shape the schema accepts should be the one the
        # gate can report once.
        self.repo.install()
        self.repo.write_tasks(["T-0", TASK], deps={TASK: ["T-0", "T-0"]})
        with self.assertRaises(SchemaError) as caught:
            Workspace(self.repo.root).tasks()
        self.assertIn("twice", str(caught.exception))

    # --- a queue entry is not a refusal (REV-009) --------------------------

    def test_an_unreviewed_over_limit_claim_at_head_is_review(self) -> None:
        # Regression: REV-009. The claim check reported the absent review as one
        # of its problems, so `_derive_state` returned `revise` and the branch
        # that returns `review` was dead. A coordinator reading `status` then
        # re-dispatched a developer instead of a reviewer, and SKILL.md and
        # templates/AGENTS.md both promise `review` for exactly this shape.
        self.repo.install(review_max=400)
        self.repo.write("src/big.py", lines(1200, "BIG"))
        sha = self.repo.commit("1200-line change")
        evidence = self.repo.both_evidence(TASK, sha)
        self.repo.handoff(TASK, sha=sha, evidence=evidence)

        ws = Workspace(self.repo.root)
        report = gate(ws, TASK)
        self.assertEqual("1200 lines, review required over 400", report.facts["change_size"])
        self.assertIn("review-missing", self.codes(report))
        self.assertEqual("review", report.facts["state"])
        self.assertEqual("review", task_state(ws, TASK))

    def test_a_changes_requested_review_on_the_same_shape_is_revise(self) -> None:
        # Guard: this shape already reads `revise` under 0.3.0, so it is not
        # evidence of a fix — it pins the *other* mapping, the one a careless fix
        # for REV-009 would lose. Same commit, same size, same HEAD as the test
        # above; only the verdict differs, and that difference must move the state
        # from "waiting for a reviewer" to "needs another pass". A change that
        # mapped every over-limit claim to `review` would pass the previous test
        # and fail this one.
        self.repo.install(review_max=400)
        self.repo.write("src/big.py", lines(1200, "BIG"))
        sha = self.repo.commit("1200-line change")
        evidence = self.repo.both_evidence(TASK, sha)
        self.repo.review(TASK, sha, verdict="changes_requested")
        self.repo.handoff(TASK, sha=sha, evidence=evidence)

        ws = Workspace(self.repo.root)
        report = gate(ws, TASK)
        self.assertIn("not-approved", self.codes(report))
        self.assertNotIn("review-missing", self.codes(report))
        self.assertEqual("revise", report.facts["state"])
        self.assertEqual("revise", task_state(ws, TASK))

    # --- the working tree is not part of a settled task's state (REV-012) --

    def test_a_dirty_worktree_fails_the_gate_but_not_the_state(self) -> None:
        # Guard: 0.3.0's `task_state` also reports `merged` for a clean claim with
        # an unrelated edit in the tree, so this passes under both rules and is
        # not evidence of a fix. It pins the decision recorded in `task_state`'s
        # docstring instead: `merged` says the claim agrees with git, not that the
        # tree is clean. The docstring once claimed the gate "has nothing to say
        # against it", which the `worktree-dirty` problem below disproves.
        self.repo.install()
        self.repo.write("src/fix.py", lines(5))
        sha = self.repo.commit("five-line fix")
        evidence = self.repo.both_evidence(TASK, sha)
        # The handoff is left uncommitted on purpose: state churn is not dirt
        # (`status_lines` excludes `.ai-workflow/`), so this is the one shape in
        # which HEAD is exactly the handoff commit and the tree has an unrelated
        # edit in it. The state must not care; the gate must.
        self.repo.write(
            f".ai-workflow/handoffs/{TASK}.json",
            json.dumps(
                {
                    "task_id": TASK,
                    "commit_sha": sha,
                    "tree": commit_tree(self.repo.root, sha),
                    "evidence": evidence,
                    "author": f"Dev{TASK}",
                    "author_role": "developer",
                },
                indent=2,
            ),
        )
        self.repo.write("src/later.py", "LATER = 1\n")

        ws = Workspace(self.repo.root)
        report = gate(ws, TASK)
        self.assertEqual("merged", report.facts["state"])
        self.assertEqual("merged", task_state(ws, TASK))
        self.assertIn("worktree-dirty", self.codes(report))

        # Committing the edit satisfies the gate; the state never moved.
        self.repo.commit("later work")
        self.assertTrue(gate(Workspace(self.repo.root), TASK, strict=False).ok)

    # --- no state survives a call, and none is keyed by task id alone ------

    def test_declared_commands_do_not_leak_between_gate_calls(self) -> None:
        # Guard: 0.3.0 takes `declared` as a parameter per call and never stores
        # it, so this passes there too — it is not evidence of a fix. It pins the
        # property the per-call parameter exists for: whoever supplies the
        # commands decides what "verified" means, so a mapping must not outlive
        # the call that passed it. The regression it guards against was
        # introduced inside this branch (c067c8f stored the mapping on the
        # Workspace), where a wrong mapping silently exempted every later gate on
        # that object from `evidence-command`.
        self.repo.install(review_max=400)
        self.repo.write_tasks([TASK, "T-2"])
        self.repo.commit("chore: plan two tasks")
        for task_id in (TASK, "T-2"):
            self.repo.write(f"src/{task_id}.py", lines(5, task_id.replace("-", "")))
            sha = self.repo.commit(f"{task_id} work")
            evidence = self.repo.both_evidence(task_id, sha)
            self.repo.handoff(task_id, sha=sha, evidence=evidence)

        ws = Workspace(self.repo.root)
        forged = gate(ws, TASK, declared={"test": "false", "check": "false"})
        self.assertIn("evidence-command", self.codes(forged))
        # A later call on the same workspace reads the project's own commands and
        # finds the records honest.
        other = gate(ws, "T-2")
        self.assertNotIn("evidence-command", self.codes(other))
        self.assertTrue(other.ok, [str(p) for p in other.problems])

    def test_a_second_handoff_for_the_same_task_is_judged_on_its_own_commit(self) -> None:
        # Regression: REV-010's second half. The claim cache was keyed by task id,
        # and `Workspace.claim` ignored its `handoff` argument, so a handoff
        # rewritten during one run replayed the answer for the old commit.
        install = self.repo.install()
        self.repo.write("src/fix.py", lines(5))
        sha = self.repo.commit("five-line fix")
        evidence = self.repo.both_evidence(TASK, sha)
        self.repo.handoff(TASK, sha=sha, evidence=evidence)

        ws = Workspace(self.repo.root)
        self.assertEqual("merged", task_state(ws, TASK))

        # Same task id, different claim: a handoff naming the install commit,
        # against which those evidence records did not run. Judged on its own it
        # is not merged; a task-id-only memo would replay `merged`.
        self.repo.write(
            f".ai-workflow/handoffs/{TASK}.json",
            json.dumps(
                {
                    "task_id": TASK,
                    "commit_sha": install,
                    "tree": commit_tree(self.repo.root, install),
                    "evidence": evidence,
                    "author": f"Dev{TASK}",
                    "author_role": "developer",
                },
                indent=2,
            ),
        )
        self.assertEqual("revise", task_state(ws, TASK))

    # --- a memo answer never outlives the artifacts it read (REV-014) ------

    def _merged_over_limit_claim(self) -> str:
        """A merged, over-limit task: 1200 lines, green evidence, approved review."""
        self.repo.install(review_max=400)
        self.repo.write("src/big.py", lines(1200, "BIG"))
        sha = self.repo.commit("1200-line change")
        evidence = self.repo.both_evidence(TASK, sha)
        self.repo.review(TASK, sha, reviewer="RevT-1")
        self.repo.handoff(TASK, sha=sha, evidence=evidence)
        return sha

    def test_a_reused_workspace_rejudges_rewritten_artifacts(self) -> None:
        # Regression: REV-014. The memos were keyed by (task, commit, tree,
        # declared), so on one `Workspace` an answer survived a rewrite of
        # anything else `check_claim` reads: the handoff's author, an evidence
        # record's exit code, a review file appearing. `status` then printed
        # `merged` beside a gate that refused `review-self`.
        sha = self._merged_over_limit_claim()
        handoff_path = self.repo.root / ".ai-workflow" / "handoffs" / f"{TASK}.json"
        original = json.loads(handoff_path.read_text())

        ws = Workspace(self.repo.root)
        self.assertEqual("merged", task_state(ws, TASK))

        # Same commit, same tree, only the author changes: the reviewer that
        # approved it now claims to have written it.
        forged = dict(original, author="RevT-1")
        handoff_path.write_text(json.dumps(forged, indent=2))
        self.assertEqual("revise", task_state(ws, TASK))
        self.assertIn("review-self", {p.code for p in gate(ws, TASK).problems})

        # Restoring the record restores the answer: no answer survives the call
        # that computed it, so there is no first-answer-wins to overwrite.
        handoff_path.write_text(json.dumps(original, indent=2))
        self.assertEqual("merged", task_state(ws, TASK))

        # An evidence record that now records a failure.
        rel = self.repo.root / ".ai-workflow" / "evidence" / f"{TASK}-test.json"
        passing = json.loads(rel.read_text())
        rel.write_text(json.dumps(dict(passing, exit_code=1), indent=2))
        self.assertEqual("revise", task_state(ws, TASK))
        rel.write_text(json.dumps(passing, indent=2))
        self.assertEqual("merged", task_state(ws, TASK))

        # A review file appears (a second round asking for changes).
        self.repo.review(TASK, sha, verdict="changes_requested", round_no=2)
        self.assertEqual("revise", task_state(ws, TASK))

    def test_a_reused_workspace_rejudges_when_head_moves(self) -> None:
        # Regression: REV-014's HEAD case. `review` and `merged` are statements
        # about where the commit sits, but HEAD was not part of the state key, so
        # an unreviewed over-limit task kept reading `review` after its work had
        # been overtaken — "dispatch a reviewer" about a commit no longer at the
        # tip. A fresh Workspace would have said `revise`.
        self.repo.install(review_max=400)
        self.repo.write("src/big.py", lines(1200, "BIG"))
        sha = self.repo.commit("1200-line change")
        evidence = self.repo.both_evidence(TASK, sha)
        self.repo.handoff(TASK, sha=sha, evidence=evidence)

        ws = Workspace(self.repo.root)
        self.assertEqual("review", task_state(ws, TASK))

        self.repo.write("src/later.py", lines(5, "LATER"))
        self.repo.commit("unrelated later work")
        self.assertEqual("revise", task_state(ws, TASK))

    # --- a memo answer never outlives its command (REV-017) ----------------

    def test_a_next_command_reads_a_rewritten_tasks_file(self) -> None:
        # Regression: REV-017. The memos lived on the `Workspace` and no key
        # included `tasks.json`, although a task's state depends on the graph:
        # `depends_on` refuses an unsettled dependency, and `boundary_problems`
        # bounds the range by it. Editing the graph and asking again on the same
        # Workspace replayed the answer computed from the old graph.
        self.repo.install()
        self.repo.write_tasks([TASK, "T-2"], {"T-2": [TASK]})
        self.repo.write("src/fix.py", lines(5))
        sha = self.repo.commit("five-line fix")
        evidence = self.repo.both_evidence("T-2", sha)
        self.repo.handoff("T-2", sha=sha, evidence=evidence)

        ws = Workspace(self.repo.root)
        rows = {row["task_id"]: row["state"] for row in _status_rows(ws)}
        self.assertEqual("revise", rows["T-2"])
        self.assertEqual("todo", rows[TASK])

        # The coordinator drops the dependency; `T-1` is still unstarted, so the
        # only thing that changed is the graph.
        self.repo.write_tasks([TASK, "T-2"])
        rows = {row["task_id"]: row["state"] for row in _status_rows(ws)}
        self.assertEqual("merged", rows["T-2"])

    def test_a_next_command_reads_a_rewritten_dependency_claim(self) -> None:
        # Regression: REV-017's other half. A dependency's own state is an input
        # to its dependents, and it was not part of any key: a review rewritten
        # under the same commit turned the dependency into `revise` while the
        # dependent kept reading `review` — "dispatch a reviewer" for work whose
        # prerequisite had just been sent back.
        self.repo.install(review_max=400)
        self.repo.write_tasks([TASK, "T-2"], {"T-2": [TASK]})

        self.repo.write("src/small.py", lines(5))
        first = self.repo.commit("T-1 fix")
        self.repo.review(TASK, first, reviewer="RevT-1")
        self.repo.handoff(TASK, sha=first, evidence=self.repo.both_evidence(TASK, first))

        self.repo.write("src/big.py", lines(1200, "BIG"))
        second = self.repo.commit("T-2 big change")
        self.repo.handoff("T-2", sha=second, evidence=self.repo.both_evidence("T-2", second))

        ws = Workspace(self.repo.root)
        rows = {row["task_id"]: row["state"] for row in _status_rows(ws)}
        self.assertEqual("merged", rows[TASK])
        self.assertEqual("review", rows["T-2"])

        # Same reviewed commit, different verdict: only the review file changed.
        self.repo.review(TASK, first, verdict="changes_requested", reviewer="RevT-1")
        rows = {row["task_id"]: row["state"] for row in _status_rows(ws)}
        self.assertEqual("revise", rows[TASK])
        self.assertEqual("revise", rows["T-2"])

    def test_a_shared_memo_does_not_replay_a_state_across_declared_maps(self) -> None:
        # Regression: REV-019. The claim key carried the declared mapping but the
        # state key did not, so one `Memo` shared by callers with different
        # mappings returned the first caller's state: a gate that refused
        # `evidence-command` printed `state merged` beside its own problem, and a
        # fresh memo said `revise`. Same sticky-mapping shape as REV-010.
        self.repo.install(review_max=400)
        self.repo.write("src/fix.py", lines(5))
        sha = self.repo.commit("five-line fix")
        evidence = self.repo.both_evidence(TASK, sha)
        self.repo.handoff(TASK, sha=sha, evidence=evidence)

        ws = Workspace(self.repo.root)
        memo = Memo()
        honest = {"test": "true", "check": "true"}
        forged = {"test": "false", "check": "false"}
        self.assertEqual("merged", task_state(ws, TASK, None, honest, memo))

        report = gate(ws, TASK, declared=forged, memo=memo)
        self.assertIn("evidence-command", self.codes(report))
        self.assertEqual("revise", report.facts["state"])
        # The same claim judged with a fresh memo must agree with the shared one:
        # the mapping is part of the question, not of the invocation's luck.
        self.assertEqual("revise", task_state(ws, TASK, None, forged))

    # --- `review` means the work is in this branch (REV-015) ---------------

    def test_a_handoff_on_another_branch_is_revise_not_review(self) -> None:
        # Regression: REV-015. `only_state_between` is a set difference, so on a
        # branch that shares no work with the handoff, a state-only commit after
        # the shared base made it vacuously true. `_at_head` then read the claim
        # as a queue entry — "dispatch a reviewer" — while `gate` refused
        # `commit-not-merged` about the same task. `review` requires the commit
        # to be in the branch.
        install = self.repo.install(review_max=400)
        self.repo.write("src/big.py", lines(1200, "BIG"))
        sha = self.repo.commit("1200-line change")
        evidence = self.repo.both_evidence(TASK, sha)
        self.repo.handoff(TASK, sha=sha, evidence=evidence)
        self.assertEqual("review", task_state(Workspace(self.repo.root), TASK))
        # The records are stored under `.ai-workflow/`, which the branch switch
        # below removes; read them while they are still there.
        records = {rel: (self.repo.root / rel).read_text() for rel in evidence}
        handoff_record = (
            self.repo.root / ".ai-workflow/handoffs" / f"{TASK}.json"
        ).read_text()

        # A side branch from the install: it carries the claim's records but not
        # the claimed work, and its only commit besides the base is state.
        self.repo.git("checkout", "-q", "-B", "side", install)
        for rel, text in records.items():
            self.repo.write(rel, text)
        self.repo.write(f".ai-workflow/handoffs/{TASK}.json", handoff_record)
        self.repo.commit("chore: carry the claim onto a side branch")

        ws = Workspace(self.repo.root)
        report = gate(ws, TASK)
        self.assertEqual("revise", task_state(ws, TASK))
        self.assertEqual("revise", report.facts["state"])
        self.assertIn("commit-not-merged", self.codes(report))

    # --- status stays linear in the task count (REV-010's constraint) ------

    def _merged_chain(self, count: int) -> None:
        """`count` settled tasks in a dependency chain, each merged."""
        ids = [f"T-{index}" for index in range(count)]
        self.repo.install(review_max=400)
        self.repo.write_tasks(ids, deps={ids[i]: [ids[i - 1]] for i in range(1, count)})
        self.repo.commit("chore: plan the chain")
        for task_id in ids:
            self.repo.write(f"src/{task_id}.py", lines(3, task_id.replace("-", "")))
            sha = self.repo.commit(f"{task_id} work")
            evidence = self.repo.both_evidence(task_id, sha)
            self.repo.review(task_id, sha, reviewer="RevChain")
            self.repo.handoff(task_id, sha=sha, evidence=evidence)

    def _claim_work_for_status(self, count: int) -> tuple[int, int]:
        """`status` on `count` tasks: (claim-check calls, actual derivations).

        The first number counts every `check_claim` entry (memo hits included);
        the second counts only the ones that had to walk git. What keeps `status`
        linear is the second staying equal to the task count.
        """
        self._merged_chain(count)
        asked = 0
        judged = 0
        original_check = rules.check_claim
        original_judge = rules._judge_claim

        def counting_check(*args, **kwargs):
            nonlocal asked
            asked += 1
            return original_check(*args, **kwargs)

        def counting_judge(*args, **kwargs):
            nonlocal judged
            judged += 1
            return original_judge(*args, **kwargs)

        rules.check_claim = counting_check
        rules._judge_claim = counting_judge
        try:
            rows = _status_rows(Workspace(self.repo.root))
        finally:
            rules.check_claim = original_check
            rules._judge_claim = original_judge
        self.assertTrue(all(row["gate_ok"] for row in rows))
        return asked, judged

    def test_status_derives_each_task_state_exactly_once(self) -> None:
        # Guard: `status` is linear in both rules, so this is not evidence of a
        # fix — it pins the cost of the per-invocation `Memo`, which is what keeps
        # `status` usable now that there is no cross-call cache. The assertion is
        # on *derivations*, not on calls: one `check_claim` per task must actually
        # walk git, and every other caller must hit the invocation's memo. A
        # design that shared nothing would derive a task once per dependent and
        # turn the walk quadratic; a design that cached across commands is the
        # defect this round removed.
        small = self._claim_work_for_status(6)
        # A fresh repository per measurement: two chains in one repo would share
        # task ids and the second install would be measured against the first.
        self.repo.cleanup()
        self.repo = Repo()
        self.addCleanup(self.repo.cleanup)
        large = self._claim_work_for_status(12)
        # Exactly one derivation per task, whatever else asks: `_status_rows`
        # states each task and gates it (3n - 1 entries for a chain), and every
        # entry after the first is a memo hit.
        self.assertEqual(6, small[1])
        self.assertEqual(12, large[1])
        self.assertLessEqual(small[0], 3 * 6)
        self.assertLessEqual(large[0], 3 * 12)


if __name__ == "__main__":
    unittest.main()
