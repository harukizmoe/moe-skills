"""Workflow gates: the machine-checkable half of the pipeline.

A handoff is a *claim*. These rules decide whether the repository can confirm
it. They are deliberately mechanical: every rule either compares a stored value
against git or against another artifact, so a wrong or stale claim fails.

Invariant that carries most of the weight: evidence records the content hash of
the tree it ran against, so a test run cannot be reused for code that changed
afterwards.
"""

from __future__ import annotations

import hashlib
import subprocess
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from .gitinfo import (
    STATE_CONFIG,
    UNBORN,
    GitError,
    change_base,
    commit_exists,
    commit_tree,
    diff_size,
    head_sha,
    is_ancestor,
    only_state_between,
    status_lines,
)
from .model import Evidence, Handoff, Review, SchemaError, read_json

# A task's state is derived from its artifacts, never stored: a stored status is
# a value an agent can write, and a value an agent can write is not evidence.
# See task_state() for the derivation.
REQUIRED_EVIDENCE = ("test", "check")
# A change of at most this many lines needs no reviewer: the evidence re-run is
# already an independent check, and a review round costs minutes to tens of
# minutes. Over it, a reviewer must name the commit. The number is a project
# decision, so `.ai-workflow/config.sh` supplies it; this is the default.
DEFAULT_REVIEW_THRESHOLD = 400
# Distinguishes "not asked yet" from "asked, and it can bound" (None) in the
# per-workspace settled memo.
_UNSET = object()
# The identity of the declared command mapping a memoized answer was derived
# with: None means "read the project's configuration", a mapping is its contents.
# Part of every memo key because the same task judged against different commands
# is a different question.
_DeclaredKey = tuple[tuple[str, str], ...] | None
# A claim's identity: a digest of the handoff, the evidence records it names, and
# the task's reviews, plus the declared commands. Anything `check_claim` reads
# that git does not content-address is in here (see `_claim_key`).
_ClaimKey = str
# A state's identity: the claim, whether a handoff exists at all, HEAD, and the
# declared commands. HEAD is part of it because `review` and `merged` are both
# statements about where the commit sits. `todo` has no handoff to digest, so
# presence is its own component rather than inferred from an empty digest.
_StateKey = tuple[str, str, _ClaimKey, str, _DeclaredKey]


@dataclass(frozen=True)
class Problem:
    code: str
    detail: str

    def __str__(self) -> str:
        return f"{self.code}: {self.detail}"


@dataclass
class Report:
    task_id: str
    problems: list[Problem]
    facts: dict[str, str]

    @property
    def ok(self) -> bool:
        return not self.problems

    def lines(self) -> list[str]:
        out = [f"task {self.task_id}"]
        for key, value in self.facts.items():
            out.append(f"  {key:<16} {value}")
        if self.problems:
            out.append("  problems")
            out.extend(f"    - {p}" for p in self.problems)
        else:
            out.append("  verdict          PASS")
        return out


class Workspace:
    """Everything the rules read, resolved from a repository root."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.flow = root / ".ai-workflow"
        self.review_threshold = _review_threshold(root)
        # Whether a dependency is settled, and each task's derived state: both
        # are the same "asked more than once" case, and both must agree within a
        # run or `status` and `gate` could disagree about the same task.
        #
        # The keys cover everything the answer was derived from: the handoff and
        # the evidence records it names (by content), the task's review files (by
        # content), HEAD, and the declared command mapping. Never the task id
        # alone — a rewritten handoff, a review that just appeared, an evidence
        # file whose exit code changed, or a HEAD that moved is a different
        # question and gets a different answer.
        self.settled_cache: dict[_ClaimKey, str | None] = {}
        self.state_cache: dict[_StateKey, str] = {}

    def handoff_or_none(self, task_id: str) -> Handoff | None:
        """The task's handoff, or None when it is missing or unreadable."""
        try:
            return self.handoff(task_id)
        except SchemaError:
            return None

    def path(self, *parts: str) -> Path:
        return self.flow.joinpath(*parts)

    def tasks(self) -> dict[str, dict]:
        data = read_json(self.path("tasks", "tasks.json"))
        raw = data.get("tasks")
        if not isinstance(raw, list):
            raise SchemaError(".ai-workflow/tasks/tasks.json: 'tasks' must be a list")
        out: dict[str, dict] = {}
        for item in raw:
            if not isinstance(item, dict):
                raise SchemaError("tasks.json: each task must be an object")
            task_id = item.get("id")
            if not isinstance(task_id, str) or not task_id:
                raise SchemaError("tasks.json: each task needs a string 'id'")
            if task_id in out:
                raise SchemaError(f"tasks.json: duplicate task id '{task_id}'")
            if "status" in item:
                raise SchemaError(
                    f"tasks.json: task '{task_id}' still has a 'status'; it is derived now, "
                    "remove the field"
                )
            depends = item.get("depends_on", [])
            if not isinstance(depends, list) or any(not isinstance(d, str) for d in depends):
                raise SchemaError(f"tasks.json: task '{task_id}' depends_on must list ids")
            if len(set(depends)) != len(depends):
                raise SchemaError(
                    f"tasks.json: task '{task_id}' lists a dependency twice; "
                    "each dependency is one entry"
                )
            out[task_id] = item
        for task_id, item in out.items():
            for dep in item.get("depends_on", []):
                if dep not in out:
                    raise SchemaError(f"tasks.json: task '{task_id}' depends on unknown '{dep}'")
                if dep == task_id:
                    raise SchemaError(f"tasks.json: task '{task_id}' depends on itself")
        _reject_cycles(out)
        return out

    def handoff(self, task_id: str) -> Handoff:
        return Handoff.load(self.path("handoffs", f"{task_id}.json"))

    def evidence(self, handoff: Handoff) -> list[Evidence]:
        out = []
        for rel in handoff.evidence:
            candidate = self._resolve(rel)
            out.append(Evidence.load(candidate))
        return out

    def review_paths(self, task_id: str) -> list[Path]:
        """Every review file for a task, valid or not, so callers can tell them apart."""
        folder = self.path("reviews")
        if not folder.is_dir():
            return []
        return sorted(folder.glob(f"{task_id}-r*.json"))

    def reviews(self, task_id: str) -> list[Review]:
        found = [Review.load(path) for path in self.review_paths(task_id)]
        found.sort(key=lambda r: r.round)
        return found

    def _resolve(self, rel: str) -> Path:
        """Evidence paths are repository-relative; absolute paths are refused."""
        candidate = Path(rel)
        if candidate.is_absolute():
            raise SchemaError(f"evidence path must be repository-relative: {rel}")
        return self.root / candidate


def _review_threshold(root: Path) -> int:
    """Lines a change may touch before it needs a reviewer, from .ai-workflow/config.sh.

    Read once per Workspace so every caller agrees: a threshold supplied per call
    is a second source of truth, and the one the gate happened to be given wins.
    """
    value = _config_probe(root, 'printf "%s" "${WF_REVIEW_MAX:-}"')
    return int(value) if value.isdigit() else DEFAULT_REVIEW_THRESHOLD


def _config_probe(root: Path, body: str) -> str:
    """Run `body` with the project's config.sh sourced, and return stdout.

    The configuration is a shell file, so reading it means running it, and every
    read of it goes through here: one probe, so the threshold, the declared
    commands, and the evidence comparison cannot disagree about what the project
    said.
    """
    script = root / STATE_CONFIG
    if not script.is_file():
        return ""
    # wf_python first: config.sh interpolates it into the command values.
    probe = f'wf_python=${{WF_PYTHON:-python3}}\n. "{script}"\n{body}\n'
    proc = subprocess.run(
        ["sh", "-c", probe], cwd=root, check=False, capture_output=True, text=True
    )
    return proc.stdout.strip()


def declared_command(root: Path, kind: str) -> str:
    """The command this project declares for an evidence kind, or "" if none.

    The gate must never take a command from its caller: whoever writes the
    command decides what "verified" means, and a caller is exactly the party
    being checked. This reads the project's own configuration and nothing else,
    so `WF_TEST=true` in the environment cannot redefine it.
    """
    return _config_probe(root, f'wf_command {kind} "$WF_{kind.upper()}"')


def declared_commands(root: Path, kinds: Iterable[str] = REQUIRED_EVIDENCE) -> dict[str, str]:
    """The commands this project declares, for the gate to compare records against.

    A project with no configuration still gets a verdict: the gate reports what it
    can see (missing evidence, stale trees, an unapproved review) instead of
    failing on the absent file. The command comparison is the one check that needs
    the file, so it is the one check that is skipped.
    """
    out: dict[str, str] = {}
    for kind in kinds:
        command = declared_command(root, kind)
        if command:
            out[kind] = command
    return out


def _reject_cycles(tasks: dict[str, dict]) -> None:
    state: dict[str, int] = {}

    def visit(task_id: str, trail: tuple[str, ...]) -> None:
        mark = state.get(task_id, 0)
        if mark == 1:
            raise SchemaError(f"tasks.json: dependency cycle {' -> '.join((*trail, task_id))}")
        if mark == 2:
            return
        state[task_id] = 1
        for dep in tasks[task_id].get("depends_on", []):
            visit(dep, (*trail, task_id))
        state[task_id] = 2

    for task_id in tasks:
        visit(task_id, ())


@dataclass(frozen=True)
class Claim:
    """What one task's artifacts say, compared against git. No state, no deps.

    This is the single answer to "is this claim trustworthy": `gate` prints it,
    `task_state` derives the task's state from it, and a dependency is allowed to
    bound another task's range only when the whole answer is clean. One
    implementation on purpose — a second, weaker one drifts the moment a check is
    added here.

    A review that is *owed* but not written is reported apart from `problems`:
    the claim says nothing wrong, it is simply still waiting for a reviewer, and
    that is the difference between the `review` and `revise` states. A review
    that exists and is wrong (unapproved, stale, self-written, with blockers) is
    a problem like any other, because the claim then *is* contradicted.
    """

    problems: tuple[Problem, ...]
    facts: dict[str, str]
    # True only when the size requires a review and no review file exists yet.
    missing_review: bool

    @property
    def ok(self) -> bool:
        """Whether every artifact the claim needs and has agrees with git.

        The review requirement is separate (`missing_review`): a caller deciding
        whether to *settle* a dependency or *gate* a task must look at both, and
        they are kept apart so a coordinator can tell a queue entry from a
        refusal.
        """
        return not self.problems


def check_claim(
    ws: Workspace,
    task_id: str,
    handoff: Handoff,
    declared: dict[str, str] | None = None,
) -> Claim:
    """Compare a handoff's evidence, tree, and review against git.

    Deliberately local to the task: it reads the commit, its evidence records,
    and its reviews, and says whether they agree with each other and with git.
    It does not ask about other tasks (`gate` adds dependencies and boundaries)
    and it does not ask about HEAD's position (that is `head-advanced`, which is
    about merging, not about whether the claim is honest).

    `declared` is the project's own command for each evidence kind. A per-call
    argument rather than workspace state: the answer must not depend on which
    task was gated first, and there is no cache to go stale when a caller passes
    a mapping it read for a different task. When omitted, the project's
    configuration is read here, so the comparison is always against what the
    project declared — never against what a caller asserts.

    What it returns is everything it learned, including whether a review is owed:
    `review-missing` is not a problem here, because the claim itself is not
    contradicted. `gate` turns `missing_review` into that problem and `_settled`
    refuses a dependency on it, so both still refuse — but the state derivation
    can read the difference.
    """
    if declared is None:
        declared = declared_commands(ws.root)
    facts: dict[str, str] = {}
    problems: list[Problem] = []
    facts["claimed_sha"] = handoff.commit_sha[:12] or "(empty)"
    facts["claimed_tree"] = handoff.tree[:12] or "(empty)"
    # Who claims the work is a fact of the record, not a comment: it is printed
    # so a coordinator can see it, and compared below so one agent cannot both
    # implement and approve.
    facts["author"] = f"{handoff.author} ({handoff.author_role})"

    exists = commit_exists(ws.root, handoff.commit_sha)
    if not exists:
        problems.append(
            Problem(
                "commit-unknown", f"commit {handoff.commit_sha or '(empty)'} is not in this repo"
            )
        )
    else:
        try:
            claimed_tree = commit_tree(ws.root, handoff.commit_sha)
        except GitError as exc:
            problems.append(Problem("commit-unreadable", str(exc)))
        else:
            facts["actual_tree"] = claimed_tree[:12]
            if claimed_tree != handoff.tree:
                problems.append(
                    Problem(
                        "tree-mismatch",
                        f"handoff claims tree {handoff.tree[:12]}, commit "
                        f"{handoff.commit_sha[:12]} is {claimed_tree[:12]}",
                    )
                )

    evidence = _load_evidence(ws, handoff, problems, declared)
    kinds = {e.kind for e in evidence if e.exit_code == 0 and e.tree == handoff.tree}
    facts["evidence"] = ",".join(sorted(kinds)) or "(none)"
    for kind in REQUIRED_EVIDENCE:
        if kind not in kinds:
            problems.append(
                Problem(
                    "evidence-missing", f"no passing '{kind}' evidence for tree {handoff.tree[:12]}"
                )
            )

    size, needed = _claim_size(ws, handoff, declared)
    threshold = ws.review_threshold
    if size is None:
        facts["change_size"] = "unreadable, review required"
    else:
        facts["change_size"] = (
            f"{size} lines, review required over {threshold}"
            if needed
            else f"{size} lines, no review under {threshold}"
        )

    reviews = _load_reviews(ws, task_id, problems)
    missing_review = False
    if reviews:
        latest = reviews[-1]
        facts["review"] = f"r{latest.round} {latest.verdict} @ {latest.reviewed_sha[:12]}"
        facts["reviewer"] = f"{latest.reviewer} ({latest.reviewer_role})"
        # A developer that reviews its own work is the failure this kit exists to
        # prevent, and prose cannot catch it: compare the recorded identities.
        if latest.reviewer.strip() and latest.reviewer.strip() == handoff.author.strip():
            problems.append(
                Problem(
                    "review-self",
                    f"r{latest.round} was written by '{latest.reviewer}', the same agent that "
                    f"handed the task off; a task needs a second agent's verdict",
                )
            )
        if latest.reviewed_sha != handoff.commit_sha:
            problems.append(
                Problem(
                    "review-stale",
                    f"latest review r{latest.round} covers {latest.reviewed_sha[:12]} "
                    f"but handoff claims {handoff.commit_sha[:12]}",
                )
            )
        if latest.verdict != "approved":
            problems.append(
                Problem("not-approved", f"latest review r{latest.round} is {latest.verdict}")
            )
        blockers = [f for f in latest.findings if f.severity == "blocker"]
        if blockers:
            problems.append(
                Problem(
                    "open-blockers",
                    f"r{latest.round} lists blockers: {', '.join(b.id for b in blockers)}",
                )
            )
        if latest.round != len(reviews):
            problems.append(
                Problem(
                    "review-sequence",
                    f"review rounds are not contiguous: have {[r.round for r in reviews]}",
                )
            )
    elif needed:
        # Not a problem: nothing about the claim is contradicted, a reviewer has
        # simply not answered yet. `gate` reports it, and `_settled` refuses the
        # dependency, so the refusal still happens on every path that needs it —
        # only the *state* can tell the two apart.
        missing_review = True

    return Claim(tuple(problems), facts, missing_review)


def _claim_size(
    ws: Workspace, handoff: Handoff, declared: dict[str, str] | None = None
) -> tuple[int | None, bool]:
    """The change size and whether it needs a reviewer; None when unreadable.

    Unreadable means "assume review", the same way an unmeasurable range does:
    a size nobody can compute cannot excuse a review.

    `declared` is forwarded to settlement: the boundaries this size depends on
    must be judged by the same commands the caller is judging the claim with.
    """
    try:
        base = change_base(
            ws.root,
            handoff.commit_sha,
            task_boundaries(ws, handoff.task_id, declared),
        )
        size = diff_size(ws.root, base, handoff.commit_sha)
    except GitError:
        return None, True
    return size, size > ws.review_threshold


def _digest(entries: Iterable[tuple[str, Path | None]]) -> str:
    """A stable digest of labeled files' contents, missing files included.

    Deliberately content-based: the point of a memo key here is to notice that an
    artifact changed, and the artifacts are JSON files an agent can rewrite
    without touching the commit or the tree. A missing file is hashed as its
    absence, so deleting a review or an evidence record also changes the key. A
    `None` path is an entry that cannot be read at all (an absolute evidence path
    is refused by `Workspace._resolve`); its label still counts, so the answer is
    keyed by what the handoff names rather than by nothing.
    """
    accumulator = hashlib.blake2b(digest_size=16)
    for label, path in entries:
        accumulator.update(label.encode("utf-8"))
        accumulator.update(b"\0")
        if path is not None:
            try:
                accumulator.update(path.read_bytes())
            except OSError:
                accumulator.update(b"\0missing")
        accumulator.update(b"\0")
    return accumulator.hexdigest()


def _claim_key(
    ws: Workspace, task_id: str, handoff: Handoff, declared: dict[str, str] | None
) -> _ClaimKey:
    """The identity of the claim an answer was derived from.

    Everything `check_claim` reads goes in: the handoff itself (so its author,
    role, commit, tree, and evidence list all count), the evidence records it
    names, and every review file for the task — by content, because all three are
    editable JSON. The commit's own tree is content-addressed by git, so a
    changed commit sha already changes the digest through the handoff.

    The declared command mapping is included because the same records are judged
    differently against different commands. HEAD is *not* included: no check in
    `check_claim` reads it (see its docstring), and adding it would make every
    settlement miss whenever a commit landed.

    Building a key never raises: an evidence path `_resolve` refuses is digested
    by its label alone, so the state keeps reporting `revise` (as
    `evidence-invalid`) instead of turning a bad artifact into an exception.
    """
    entries: list[tuple[str, Path | None]] = [(str(handoff.path), handoff.path)]
    for rel in handoff.evidence:
        try:
            entries.append((rel, ws._resolve(rel)))
        except SchemaError:
            entries.append((rel, None))
    entries.extend((str(path), path) for path in ws.review_paths(task_id))
    payload = "\0".join((task_id, _digest(entries), repr(_declared_key(declared))))
    return hashlib.blake2b(payload.encode("utf-8"), digest_size=16).hexdigest()


def _settled(
    ws: Workspace, task_id: str, handoff: Handoff, declared: dict[str, str] | None = None
) -> str | None:
    """Why `task_id` cannot bound another task's range, or None if it can.

    The rule is the one D-008 states: the dependency's evidence ran green against
    the tree its handoff names, and, when its own change needs a review, an
    approved review of that commit exists. Graph position is not part of it — a
    boundary is about work already landed, not about whether that task is
    mergeable right now — so an open dependency of *its*, a HEAD that has moved
    on, a commit not yet an ancestor of HEAD, and a dirty worktree do not stop it
    from bounding a range. Those are `gate`'s questions about the task being
    gated, and asking them here would make a task's size depend on another task's
    queue position.

    Enforcement is by *calling* the same `check_claim` the gate calls rather than
    by re-listing its checks: a dependency whose review is self-written, whose
    evidence belongs to another task, or whose tree does not match its commit is
    refused, and so is one whose size needed a review it does not have. The only
    condition added here is that last one, because `review-missing` is reported
    separately from the claim's problems (so the state can tell a queue entry from
    a refusal) and settlement does need a reviewer's verdict.

    Termination: `task_boundaries` only follows `depends_on`, `Workspace.tasks`
    rejects cycles and self-dependencies, and each answer is memoized by the
    claim's content (see `_claim_key`), so the walk is a DAG traversal with one
    visit per (task, claim).
    """
    key = _claim_key(ws, task_id, handoff, declared)
    cached = ws.settled_cache.get(key, _UNSET)
    if cached is not _UNSET:
        return cached  # type: ignore[return-value]
    claim = check_claim(ws, task_id, handoff, declared)
    codes = {p.code for p in claim.problems}
    if claim.missing_review:
        codes.add("review-missing")
    if codes:
        reason = f"its own gate refuses it ({', '.join(sorted(codes))})"
    else:
        reason = None
    ws.settled_cache[key] = reason
    return reason


def task_boundaries(
    ws: Workspace, task_id: str, declared: dict[str, str] | None = None
) -> list[str]:
    """The handoff commits a task's range may start from: its *settled* deps.

    Only declared dependencies count, and only once they are settled. A task
    running in parallel with this one therefore does not cut its range short; the
    range starts further back and the change reads larger, which is the direction
    that costs a review rather than a merge. Declaring the dependency makes the
    boundary exact.

    A dependency that has not started (no handoff) is not a boundary: it cannot
    bound work that has not happened, and it is refused as `dependency-open`
    instead. A dependency with an unreadable handoff is skipped here and refused
    as `boundary-unsettled`, since there is a claim but it cannot be judged.

    `declared` is forwarded to settlement so a boundary is earned against the
    commands the caller is judging the range with.
    """
    out: list[str] = []
    for dep in ws.tasks().get(task_id, {}).get("depends_on", []):
        handoff = ws.handoff_or_none(dep)
        if handoff is None:
            continue
        if handoff.commit_sha and _settled(ws, dep, handoff, declared) is None:
            if handoff.commit_sha not in out:
                out.append(handoff.commit_sha)
    return out


def boundary_problems(
    ws: Workspace, task_id: str, declared: dict[str, str] | None = None
) -> list[Problem]:
    """`boundary-unsettled` for each dependency that cannot bound the range.

    Stated as a problem rather than left to the silent effect of skipping the
    boundary: the dependent task would still be measured (from further back and
    therefore larger), but the coordinator should learn why the number is what it
    is rather than discover it after the review round.

    `declared` is forwarded to settlement so a dependency is judged against the
    project commands the caller is gating with, not against a second reading of
    the configuration that could differ.
    """
    problems: list[Problem] = []
    for dep in ws.tasks().get(task_id, {}).get("depends_on", []):
        if not ws.path("handoffs", f"{dep}.json").is_file():
            # A dependency that never started is `dependency-open`'s job: there is
            # no boundary claim to judge, only missing work.
            continue
        handoff = ws.handoff_or_none(dep)
        if handoff is None:
            problems.append(
                Problem(
                    "boundary-unsettled",
                    f"dependency {dep} has an unreadable handoff, so its commit cannot "
                    "bound this task's range",
                )
            )
            continue
        reason = _settled(ws, dep, handoff, declared)
        if reason is not None:
            problems.append(
                Problem(
                    "boundary-unsettled",
                    f"dependency {dep} cannot bound this task's range: {reason}",
                )
            )
    return problems


def needs_review(ws: Workspace, handoff: Handoff) -> bool:
    """Whether this change is big enough to require a reviewer's verdict.

    The range comes from git (see `change_base`), so it works in a repository's
    first task as well as its hundredth, and it does not depend on how a task's
    commits happen to be split.
    """
    return _claim_size(ws, handoff)[1]


def task_state(
    ws: Workspace,
    task_id: str,
    tasks: dict[str, dict] | None = None,
    declared: dict[str, str] | None = None,
) -> str:
    """A task's state, derived from its artifacts instead of stored.

    Four states, in the order they occur:

    * `todo`     - no handoff, so nobody has claimed the work yet;
    * `review`   - a handoff big enough to need a reviewer, at HEAD, and no review
                   written yet: the work is waiting for a reviewer, and the next
                   step is to dispatch one;
    * `revise`   - the claim is contradicted or its place in the graph is wrong:
                   an unreadable artifact, bad evidence, a review that asked for
                   changes or covers another commit, an open or unsettled
                   dependency, or unapproved work already behind HEAD;
    * `merged`   - the claim agrees with git and its commit is HEAD or an ancestor
                   of it.

    `merged` is derived from the gate's own claim check, not from a second
    opinion: a claim problem keeps a task out of `merged`, so `status` cannot
    launder a refusal into a dependency's `dep:... merged` line. What `merged`
    deliberately does *not* cover is the working tree: `gate` refuses a dirty
    tree because uncommitted edits are nobody's verified work yet, but dirt
    belongs to whoever is working now, not to a task whose work already landed.
    A task can therefore read `merged` while `status` prints `gate FAIL` — the
    two answer different questions.

    `review` versus `revise` is decided by whether a review is the *only*
    outstanding requirement (`Claim.missing_review`), never by matching problem
    codes here: `review-missing` is not a claim problem at all, so a refusal and
    a queue entry cannot be confused.

    The answers are memoized by what they were derived from — the claim's
    content, whether a handoff exists at all, HEAD, and the declared commands
    (see `_claim_key` and `_StateKey`) — so `status` walks each task once and
    stays linear. Rewriting a handoff, adding a review, editing an evidence
    record, or moving HEAD changes the key rather than returning a stale answer.

    Because nothing here is stored, there is nothing to forge: an agent cannot
    "mark a task done", it can only produce a handoff, a review, and a commit
    that the gate then reads back.

    The size threshold is the one place the workflow spends review effort in
    proportion to risk: re-running the evidence is already an independent check,
    so a small change does not also pay for a human-shaped round.
    """
    tasks = tasks or ws.tasks()
    if task_id not in tasks:
        raise SchemaError(f"no task '{task_id}' in tasks.json")
    present = ws.path("handoffs", f"{task_id}.json").is_file()
    handoff = ws.handoff_or_none(task_id)
    head = "" if handoff is None else head_sha(ws.root)
    # A missing handoff, an unreadable one, and a readable one are three
    # different answers; for the readable case the key is the claim's content
    # plus HEAD, because `review` and `merged` are statements about where the
    # commit sits as well as about the artifacts.
    key: _StateKey = (
        task_id,
        "present" if present else "",
        "" if handoff is None else _claim_key(ws, task_id, handoff, declared),
        head,
        _declared_key(declared),
    )
    cached = ws.state_cache.get(key)
    if cached is not None:
        return cached
    state = _derive_state(ws, task_id, tasks, declared, handoff, present, head)
    ws.state_cache[key] = state
    return state


def _declared_key(declared: dict[str, str] | None) -> _DeclaredKey:
    """A hashable identity for a per-call command mapping.

    None means "read the project's configuration", which is deterministic per
    workspace; a mapping is identified by its contents, so two callers that read
    the same configuration share the memo and two that read different ones do
    not. `()` and None stay distinct: an empty mapping is a caller that chose to
    skip the command comparison, not a caller that asked for the probe.
    """
    return None if declared is None else tuple(sorted(declared.items()))


def _derive_state(
    ws: Workspace,
    task_id: str,
    tasks: dict[str, dict],
    declared: dict[str, str] | None,
    handoff: Handoff | None,
    present: bool,
    head: str,
) -> str:
    """`task_state` without the memo: the derivation itself, one task deep.

    `handoff`, `present`, and `head` are what `task_state` already read to build
    its memo key, passed on rather than read twice. Dependencies recurse through
    `task_state`, so a chain is walked once per task rather than once per (task,
    ancestor) pair.
    """
    if not present:
        return "todo"
    if handoff is None:
        # Present but unreadable: a claim that cannot be judged is a refusal.
        return "revise"
    # Anything the claim check can judge is judged by the same code the gate
    # runs, including an unreadable review or a review that contradicts the
    # handoff.
    claim = check_claim(ws, task_id, handoff, declared)
    if not claim.ok:
        return "revise"
    for dep in tasks[task_id].get("depends_on", []):
        if task_state(ws, dep, tasks, declared) != "merged":
            return "revise"
    if boundary_problems(ws, task_id, declared):
        return "revise"

    if claim.missing_review:
        # At HEAD this is the `review` state: the work is waiting for a reviewer.
        # Behind HEAD it is a task whose unapproved work is already in history,
        # which is a revision, not a queue entry.
        return "review" if _at_head(ws, handoff, head) else "revise"
    if commit_exists(ws.root, handoff.commit_sha):
        if head == handoff.commit_sha or is_ancestor(ws.root, handoff.commit_sha, "HEAD"):
            return "merged"
    return "revise"


def _at_head(ws: Workspace, handoff: Handoff, head: str) -> bool:
    """Whether HEAD holds this handoff's commit, with only bookkeeping after it.

    `finish` records the handoff and commits it, so in the normal flow HEAD is a
    state-only commit on top of the commit the handoff names. Requiring strict
    equality would make `review` unreachable for exactly the claims that need it;
    counting bookkeeping as a move would make a task whose unapproved work is
    already in history read as a queue entry.

    Ancestry is required, not merely "nothing unrelated differs".
    `only_state_between` is a set difference (`git rev-list base..head`), so on a
    side branch that shares no work with the handoff it can be vacuously true:
    without this check a task whose commit is not in the branch at all would read
    `review` — "dispatch a reviewer" — while `gate` refuses `commit-not-merged`.
    `review` means the work is here and waiting for a verdict, so the work has to
    be here.
    """
    if head == handoff.commit_sha:
        return True
    if head == UNBORN or not handoff.commit_sha:
        return False
    if not commit_exists(ws.root, handoff.commit_sha):
        return False
    if not is_ancestor(ws.root, handoff.commit_sha, head):
        return False
    return only_state_between(ws.root, handoff.commit_sha, head)


def gate(
    ws: Workspace,
    task_id: str,
    strict: bool = True,
    declared: dict[str, str] | None = None,
) -> Report:
    """Gate for one task: claim, evidence, review, and git must agree.

    The artifact checks themselves live in `check_claim`, which dependency
    settlement also runs — one implementation of "is this claim trustworthy", so
    the boundary rule cannot drift from the verdict. What is added here is only
    what is about *this* task's place in the graph and the branch: its
    dependencies, its boundaries, and whether HEAD has moved past it.

    Two callers, two questions:

    * `strict` (the default, used by `gate` and `verify` right before merging):
      may the current HEAD be merged? HEAD must be exactly the reviewed commit,
      or work nobody reviewed would ride along with it.
    * relaxed (used by `status` and `workspace`): is this task's approved work in
      the branch? Then the reviewed commit only has to be an ancestor of HEAD,
      because later commits belong to later tasks.

    Strictness is a parameter rather than a stored flag: a stored "already
    merged" bit is a value an agent could write, which is what this design
    removed.

    `declared` is accepted for callers that already have the project's commands
    in hand; when omitted they are read here from the project's own configuration.
    It is a per-call argument, never workspace state: a mapping passed for one
    task must not be replayed for the next, and the comparison must always end up
    against what the project declared.
    """
    facts: dict[str, str] = {}
    problems: list[Problem] = []

    tasks = ws.tasks()
    if task_id not in tasks:
        problems.append(Problem("unknown-task", f"no task '{task_id}' in tasks.json"))
        return Report(task_id, problems, facts)
    if declared is None:
        declared = declared_commands(ws.root)

    state = task_state(ws, task_id, tasks, declared)
    merged = state == "merged"
    facts["state"] = state

    for dep in tasks[task_id].get("depends_on", []):
        dep_state = task_state(ws, dep, tasks, declared)
        facts[f"dep:{dep}"] = dep_state
        if dep_state != "merged":
            problems.append(
                Problem("dependency-open", f"dependency {dep} is {dep_state}, not merged")
            )

    try:
        handoff = ws.handoff(task_id)
    except SchemaError as exc:
        problems.append(Problem("handoff-missing", str(exc)))
        return Report(task_id, problems, facts)
    try:
        claim = check_claim(ws, task_id, handoff, declared)
    except SchemaError as exc:
        problems.append(Problem("boundary-unsettled", str(exc)))
        return Report(task_id, problems, facts)

    facts.update(claim.facts)
    problems.extend(claim.problems)
    if claim.missing_review:
        # Reported here rather than inside `check_claim`: a claim nobody has
        # reviewed yet is not a contradicted claim, but the gate still refuses
        # it. Keeping the two apart is what lets `task_state` say `review`
        # instead of `revise`.
        problems.append(Problem("review-missing", f"no review for task {task_id}"))

    # A dependency may bound this task's range only once it is settled, so a
    # dependency that cannot bound it is named here: the size was measured from
    # further back, and the reason belongs in the report rather than in the
    # difference between two numbers.
    try:
        problems.extend(boundary_problems(ws, task_id, declared))
    except SchemaError as exc:
        problems.append(Problem("boundary-unsettled", str(exc)))

    head = head_sha(ws.root)
    facts["head"] = head[:12] if head != UNBORN else "(unborn)"

    if commit_exists(ws.root, handoff.commit_sha) and not merged:
        if not is_ancestor(ws.root, handoff.commit_sha, "HEAD"):
            problems.append(
                Problem(
                    "commit-not-merged", f"{handoff.commit_sha[:12]} is not an ancestor of HEAD"
                )
            )

    dirty = status_lines(ws.root)
    facts["dirty"] = str(len(dirty))
    # `merged` now also covers a small change still sitting on HEAD, so it cannot
    # exempt a dirty tree by itself: what makes dirt harmless is that the work is
    # already behind HEAD, and later edits belong to a later task.
    behind_head = head != UNBORN and handoff.commit_sha and head != handoff.commit_sha
    if dirty and not (merged and behind_head):
        problems.append(
            Problem(
                "worktree-dirty",
                f"{len(dirty)} uncommitted change(s); commit or stash before gating",
            )
        )

    # Commits that only record state are bookkeeping, not work nobody reviewed:
    # recording a handoff moves HEAD past the commit the handoff names.
    if head == UNBORN or not handoff.commit_sha:
        head_moved = False
    else:
        head_moved = head != handoff.commit_sha and not only_state_between(
            ws.root, handoff.commit_sha, head
        )
    if head_moved and (strict or not merged):
        problems.append(
            Problem(
                "head-advanced",
                f"HEAD {head[:12]} is not the reviewed commit {handoff.commit_sha[:12]}",
            )
        )

    return Report(task_id, problems, facts)


def _load_evidence(
    ws: Workspace,
    handoff: Handoff,
    problems: list[Problem],
    declared: dict[str, str],
) -> list[Evidence]:
    loaded: list[Evidence] = []
    for rel in handoff.evidence:
        try:
            evidence = Evidence.load(ws._resolve(rel))
        except SchemaError as exc:
            problems.append(Problem("evidence-invalid", str(exc)))
            continue
        loaded.append(evidence)
        if evidence.task_id != handoff.task_id:
            problems.append(
                Problem(
                    "evidence-task",
                    f"{rel} records task {evidence.task_id}, handoff is {handoff.task_id}",
                )
            )
        if evidence.exit_code != 0:
            problems.append(Problem("evidence-failed", f"{rel} exited {evidence.exit_code}"))
        expected = declared.get(evidence.kind)
        if expected is not None and evidence.command != expected:
            problems.append(
                Problem(
                    "evidence-command",
                    f"{rel} records '{evidence.command}', but the project declares '{expected}'",
                )
            )
        if evidence.tree != handoff.tree:
            problems.append(
                Problem(
                    "evidence-stale",
                    f"{rel} ran against tree {evidence.tree[:12]}, "
                    f"handoff claims {handoff.tree[:12]}",
                )
            )
    return loaded


def _load_reviews(ws: Workspace, task_id: str, problems: list[Problem]) -> list[Review]:
    try:
        return ws.reviews(task_id)
    except SchemaError as exc:
        problems.append(Problem("review-invalid", str(exc)))
        return []
