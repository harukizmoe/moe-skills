"""Git facts the gates depend on.

Every helper is read-only with one deliberate exception: tree hashing stages into
a throwaway index file, so it can hash a working tree or a commit's tree without
touching the repository's own index, refs, or history.

`.ai-workflow` is excluded from every fingerprint. Workflow state is committed
for auditability, but recording state (evidence, handoffs, reviews) must not
change the hash that binds evidence to code — otherwise the act of recording a
result would invalidate the result.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from collections.abc import Iterable
from pathlib import Path

UNBORN = "0" * 40
# The empty tree: the honest start of a range for a repository's first task.
EMPTY_TREE = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"
# The gate, its entry points, and the workflow's own records all live under
# STATE_DIR, so excluding that one directory keeps vendored tooling out of the
# change-size measurement: installing the workflow is not authored work.
STATE_DIR = ".ai-workflow"
# The one file a project edits; it lives inside STATE_DIR so no project file can
# collide with it.
STATE_CONFIG = f"{STATE_DIR}/config.sh"
# What the installer writes. A commit that added the workflow and touched nothing
# else is bootstrapping; a commit that mixed real work into the install is not,
# and is measured from its parent instead. Keep in step with scripts/install.sh.
INSTALL_PATHS = (
    f"{STATE_DIR}/",
    ".omp/",
    "AGENTS.md",
    ".gitignore",
)


class GitError(RuntimeError):
    """A git invocation the caller needed failed."""


def _git(repo: Path, *args: str, env: dict[str, str] | None = None) -> str:
    proc = subprocess.run(
        ["git", "-C", str(repo), *args],
        check=False,
        capture_output=True,
        env={**os.environ, **(env or {})},
    )
    if proc.returncode != 0:
        detail = proc.stderr.decode("utf-8", "replace").strip()
        raise GitError(f"git {' '.join(args)} failed: {detail}")
    return proc.stdout.decode("utf-8", "replace")


def repo_root(start: Path) -> Path:
    """Nearest ancestor that is a git work tree."""
    out = _git(start, "rev-parse", "--show-toplevel").strip()
    if not out:
        raise GitError(f"{start} is not inside a git work tree")
    return Path(out)


def head_sha(repo: Path) -> str:
    """Current HEAD commit, or UNBORN when the branch has no commit yet."""
    try:
        return _git(repo, "rev-parse", "--verify", "HEAD").strip()
    except GitError:
        return UNBORN


def commit_exists(repo: Path, sha: str) -> bool:
    if not sha:
        return False
    proc = subprocess.run(
        ["git", "-C", str(repo), "cat-file", "-e", f"{sha}^{{commit}}"],
        check=False,
        capture_output=True,
    )
    return proc.returncode == 0


def is_ancestor(repo: Path, sha: str, ref: str = "HEAD") -> bool:
    proc = subprocess.run(
        ["git", "-C", str(repo), "merge-base", "--is-ancestor", sha, ref],
        check=False,
        capture_output=True,
    )
    return proc.returncode == 0


def status_lines(repo: Path) -> list[str]:
    """Porcelain status for tracked work, excluding workflow state churn."""
    out = _git(repo, "status", "--porcelain=v1", "-uall", "--", ".")
    return [
        line
        for line in out.splitlines()
        if line.strip() and not line[3:].startswith(f"{STATE_DIR}/")
    ]


def worktree_tree(repo: Path) -> str:
    """Content hash of the working tree, independent of commits and HEAD.

    Stages every tracked and untracked (non-ignored) file into a temporary index
    and writes a tree object, so the same content yields the same id before and
    after it is committed.
    """
    scratch = Path(tempfile.mkdtemp(prefix="wfcheck-index-"))
    try:
        env = {"GIT_INDEX_FILE": str(scratch / "index")}
        _git(repo, "add", "-A", env=env)
        _git(repo, "rm", "-r", "-q", "--cached", "--ignore-unmatch", STATE_DIR, env=env)
        return _git(repo, "write-tree", env=env).strip()
    finally:
        shutil.rmtree(scratch, ignore_errors=True)


def touches_only_state(repo: Path, rev: str) -> bool:
    """True when a commit changed nothing outside `.ai-workflow/`.

    A root commit has no parent to diff against; it is never "state only", which
    keeps the walk from treating the first commit as bookkeeping.
    """
    try:
        out = _git(repo, "diff", "--name-only", f"{rev}^", rev)
    except GitError:
        return False
    files = [line for line in out.splitlines() if line.strip()]
    return bool(files) and all(f.startswith(STATE_DIR + "/") for f in files)


def only_state_between(repo: Path, base: str, rev: str) -> bool:
    """True when every commit in `base..rev` touched nothing but workflow state.

    Used to decide whether HEAD moved past the handoff in any meaningful way: a
    handoff commit, and any commit after it that only records state, is
    bookkeeping rather than unreviewed work.
    """
    if base == rev:
        return True
    try:
        out = _git(repo, "rev-list", f"{base}..{rev}")
    except GitError:
        return False
    commits = [line for line in out.splitlines() if line.strip()]
    if not commits:
        return False
    return all(touches_only_state(repo, sha) for sha in commits)


def commit_files(repo: Path, rev: str) -> list[str]:
    """Paths one commit changed, root commits included.

    `git diff <rev>^ <rev>` fails on the repository's first commit, which is the
    usual shape of an install; `diff-tree --root` lists a root commit's whole tree
    instead, so the install can be classified rather than silently mishandled.
    """
    out = _git(repo, "diff-tree", "--no-commit-id", "--name-only", "-r", "--root", rev)
    return [line for line in out.splitlines() if line.strip()]


def carries_only_installer_output(repo: Path, rev: str) -> bool:
    """True when a commit added the workflow and touched nothing else.

    Installer output is vendored tooling, not authored work, so a commit that
    carried nothing but `INSTALL_PATHS` is where measurement starts *after*.
    A commit that mixed real work into the install is not this: excluding it would
    hide that work, so measurement starts at its parent instead.
    """
    files = commit_files(repo, rev)
    if not files:
        return False
    return all(any(f == path or f.startswith(path) for path in INSTALL_PATHS) for f in files)


def install_anchor(repo: Path, rev: str) -> str | None:
    """Where the workflow install sits in `rev`'s history, or None if absent.

    The anchor is the first commit that added `STATE_DIR`. When that commit carried
    only installer output the anchor is the commit itself, so the install is
    outside the measured range; when it also carried real work the anchor is its
    parent, because the install must never be skipped past the work it hid.

    The history scan starts at `rev` rather than at a `root..rev` range: the
    install frequently *is* the root commit, and a range from a later commit
    misses it.
    """
    try:
        out = _git(
            repo,
            "log",
            "--reverse",
            "--format=%H",
            "--diff-filter=A",
            rev,
            "--",
            STATE_DIR,
        )
    except GitError:
        return None
    added = [line for line in out.splitlines() if line.strip()]
    if not added:
        return None
    install = added[0]
    if carries_only_installer_output(repo, install):
        return install
    parents_of_install = parents(repo, install)
    return parents_of_install[0] if parents_of_install else None


def _distance(repo: Path, ancestor: str, rev: str) -> int:
    """Commits between `ancestor` and `rev`; larger means older.

    One `rev-list --count` per candidate, which is a handful of candidates per
    gate: cheap, and exact where a date comparison would be wrong across rebases.
    """
    return int(_git(repo, "rev-list", "--count", f"{ancestor}..{rev}").strip() or 0)


def change_base(repo: Path, rev: str, boundaries: Iterable[str] = ()) -> str:
    """The commit a task's change starts from, for a handoff naming `rev`.

    The base is the newest strict ancestor of `rev` among the task boundaries
    the caller supplies (other tasks' handoff commits) and the workflow install
    anchor. Boundaries are artifacts — recorded claims and install history —
    rather than the author's commit layout, so splitting a task over more commits
    cannot shrink the measured range; that was the defect this rule replaces.

    No boundary at all means the honest start is the empty tree: overcounting
    demands a review that may not have been needed, while undercounting merges
    code nobody read, and only one of those is recoverable afterwards.
    """
    if not commit_exists(repo, rev):
        return EMPTY_TREE
    candidates: list[str] = []
    for sha in (*boundaries, install_anchor(repo, rev)):
        if not sha or sha == rev or sha in candidates:
            continue
        if commit_exists(repo, sha) and is_ancestor(repo, sha, rev):
            candidates.append(sha)
    if not candidates:
        return EMPTY_TREE
    # Newest is the one with the fewest commits between it and `rev`. The sha
    # tie-break keeps the answer stable if two candidates are equally far away.
    return max(candidates, key=lambda sha: (-_distance(repo, sha, rev), sha))


def commit_tree(repo: Path, rev: str) -> str:
    """Content hash of a commit's tree, excluding workflow state.

    Uses the same exclusion as `worktree_tree`, so a handoff's claimed hash can
    be compared against a commit and against the working tree identically.
    """
    scratch = Path(tempfile.mkdtemp(prefix="wfcheck-commit-"))
    try:
        env = {"GIT_INDEX_FILE": str(scratch / "index")}
        _git(repo, "read-tree", rev, env=env)
        # `-f` is required: git refuses to unstage a path whose staged content
        # matches neither HEAD nor the working tree, which is the normal case
        # once workflow state has been committed and then edited.
        _git(
            repo,
            "rm",
            "-r",
            "-f",
            "-q",
            "--cached",
            "--ignore-unmatch",
            STATE_DIR,
            env=env,
        )
        return _git(repo, "write-tree", env=env).strip()
    finally:
        shutil.rmtree(scratch, ignore_errors=True)


def parents(repo: Path, rev: str) -> list[str]:
    """Parent shas of one commit, in git's order."""
    out = _git(repo, "rev-list", "--parents", "-n", "1", rev).split()
    return out[1:]


def diff_size(repo: Path, base: str, rev: str = "HEAD") -> int:
    """Lines added or removed between `base` and `rev`, excluding workflow state.

    Measured over a range, not a single commit: a task's work and its evidence can
    land in separate commits, and a handoff commit that only touches state would
    otherwise measure zero lines and skip review entirely.

    Size is what decides how much review a change needs, so it is read from git
    rather than written into an artifact: a declared "this is small" is exactly
    the kind of value an agent can lie about.
    """
    excludes = [f":(exclude){STATE_DIR}"]
    out = _git(repo, "diff", "--numstat", base, rev, "--", ".", *excludes)
    total = 0
    for line in out.splitlines():
        parts = line.split("\t")
        if len(parts) < 2:
            continue
        added, removed = parts[0], parts[1]
        # Binary files report "-": they still changed, so count them as one.
        total += 1 if added == "-" else int(added) + int(removed)
    return total
