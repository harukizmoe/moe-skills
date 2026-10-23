# Decisions

One entry per decision that constrains implementation. Record the reason, not
just the choice: a later agent must be able to tell whether the reason still
holds.

## D-001 One validator, in Python, standard library only

- Date: 2026-10-22
- Decision: skill validation lives in `scripts/validate_skills.py`; CI and the
  local workflow both call it. No Ruby, no PyYAML, no installed packages.
- Why: the check must be runnable before a push on a machine that has only git,
  Python, and a shell — the same floor the workflow itself declares. Ruby existed
  in CI solely for that inline parser, and the maintainer's machine has no Ruby,
  so the local half of the check did not exist. A single implementation also
  removes the drift between "what CI checks" and "what I can check".
- Alternatives rejected: keeping Ruby and adding a Python copy (two sources of
  truth, guaranteed to drift); `pip install pyyaml` (a network dependency for a
  structure check); a shell-only parser (frontmatter is YAML, and hand-rolled
  shell parsing of YAML is how the escaping bugs happen).

## D-002 Frontmatter parsing is a deliberate subset, not a YAML engine

- Date: 2026-10-22
- Decision: the validator parses the block between the first two `---` lines for
  `name`, `description`, and `metadata.version`, supporting plain scalars,
  double/single-quoted scalars, and nested `key: value` under `metadata`. Anything
  it cannot parse is reported as an error naming the file and line.
- Why: every field the contract depends on is a scalar; a YAML engine would add a
  dependency to check data this repository writes itself. Reporting unparseable
  constructs rather than guessing keeps the check honest: a skill that needs full
  YAML is a signal to revisit the decision, not to silently pass.
- Alternatives rejected: `json`-style parsing only (breaks existing quoted
  descriptions); regex over the whole file (matches prose, and the fence rules in
  `SKILL.md` bodies make it wrong).

## D-003 Tests use temporary trees, not checked-in fixture skills

- Date: 2026-10-22
- Decision: validator tests live in `tests/test_validate_skills.py`, build each
  case in a `tempfile.TemporaryDirectory()`, and invoke the validator as a
  subprocess plus in-process for the parser. No fixture skills are committed under
  `skills/` or elsewhere.
- Why: fixtures that look like skills are a trap — the real validator would walk
  them, and a reader would eventually mistake one for a published skill. Temporary
  trees also make each case's violation explicit at the point it is asserted.
- Alternatives rejected: fixtures in `tests/fixtures/` (invisible coupling to the
  directory layout); mocking the filesystem (tests the mock, not the contract).

## D-004 The contract enforced is the one the README already states

- Date: 2026-10-22
- Decision: the validator enforces `name` == directory and unique, non-empty
  `name`/`description`, `metadata.version` as `X.Y.Z`, a per-skill `CHANGELOG.md`,
  resolvable local links to `references/`, `scripts/`, `tests/`, and executable,
  syntactically valid `scripts/*.sh`.
- Why: those are the repository's stated rules; a check that enforces less than the
  README claims is worse than none, because it certifies what it never looked at.
- Alternatives rejected: enforcing only what CI enforced before (the version and
  changelog rules would stay prose).

## D-005 `WF_REVIEW_MAX` stays at the kit default (400)

- Date: 2026-10-22
- Decision: this repository keeps `WF_REVIEW_MAX="400"`; a change over it needs a
  reviewer's verdict naming the commit.
- Why: the repository's risk is concentrated in skill instructions that agents
  follow verbatim; a large rewrite of one deserves a second reader, a two-line
  fix does not.
- Alternatives rejected: `0` (a review round for every typo); disabling the limit
  (deletes the only role separation the kit offers).

## D-006 The change-size range starts at a derived task boundary

- Date: 2026-10-22
- Decision: `change_base` returns the newest strict ancestor of the handoff
  among (a) other tasks' handoff commits and (b) the commit that installed the
  workflow — never the handoff's own commit, never the parent of "the last commit
  that touched code".
- Why: 0.3.0 measured only the last commit of a task. Reproduced: 1200 lines as
  four 300-line commits measured `300 lines, no review under 400` and gated green
  with no reviewer. The size was read from git, but *which range* was chosen by
  the author's commit layout, so "size cannot be declared" was false in practice.
  Task boundaries are artifacts (recorded handoff claims, install history) rather
  than an authorial choice, so they restore the invariant.
- Why the install commit is skipped, not its parent: installer output is vendored
  tooling, and counting it makes bootstrapping look like authored work. It is
  skipped only when the commit carried nothing else; a commit that mixed real
  work into the install falls back to its parent, so the work is counted.
- Why overcount is acceptable: an earlier base can demand a review that was not
  needed. A later base can merge code nobody read. Only one of those is
  recoverable after the fact.
- Alternatives rejected: recording `base` in the handoff (`finish` would write
  it, so it becomes a declared value an agent can shrink); requiring one commit
  per task (unenforceable — `finish` cannot know how many commits were the
  author's); measuring every commit authored after the last handoff (breaks when
  a project's history has no handoffs yet, and turns unrelated work into size).

## D-007 Boundaries are trusted because the task graph is; coverage is what the gate checks

- Date: 2026-10-22
- Status: **withdrawn by D-008.** It was measured wrong: every range runs from a
  boundary to a handoff, so the ranges tile the history and the union is always
  complete (`uncovered: {}` on both review reproductions). Kept as history.
- Decision: keep D-006's task-boundary rule, and add a **coverage check**: every
  commit between the install anchor and the gated handoff that touches anything
  outside `.ai-workflow/` must fall inside some task's measured range. Uncovered
  commits refuse the gate as `uncovered-commits`, naming the shas.
- Why: review round 1 found D-006 insufficient in two ways that are the same
  defect. (a) A sibling handoff is a file the same agent can write, so a forged
  `T-9` naming an interior commit becomes the base — 300 lines reported for 1200.
  (b) Even with honest artifacts, a genuinely parallel task's handoff landing
  mid-task bounds this task's range to its tail — three of four legal interleavings
  undercount. D-006 chose boundaries because they are "artifacts rather than an
  authorial choice", which was wrong on the facts: a handoff is exactly as
  writable as the `base` field D-006 rejected.
  A per-task size rule cannot fix this, because "where did this task start" is not
  recoverable from one task's artifacts. What *is* checkable is the global
  invariant: no commit may be exempt from measurement. Under it, a boundary that
  cuts off work leaves that work uncovered and the gate refuses.
- What it costs a forger: to shrink a task, the work must be claimed by another
  task, which must then itself have evidence, a handoff naming a commit, and pass
  its own gate at its own measured size. The free lunch (write one JSON, report
  300) becomes a fabricated task per commit, each measured and each refusable.
- Residual limit, stated rather than hidden: an agent that may write
  `tasks/tasks.json` can partition work into many small tasks and never trigger
  review. The task graph is the coordinator's artifact, and no local check can
  prove who wrote a file — the same limit recorded for `--author` in 0.3.0. The
  gate's job is to make the cheap trick expensive and the claim attributable, not
  to be a security boundary against the operator.
- Alternatives rejected: validating that a sibling boundary is "the tip of that
  task's work" (true even for a forged handoff, so it catches nothing); refusing
  barriers from tasks that are not `merged` (an ordering dependency between
  unrelated tasks, and a forged task can reach `merged`); measuring from the
  install for every task (punishes every task after the first with the whole
  history, so nobody would leave it on).

## D-008 Boundaries come only from a settled dependency; D-007 is withdrawn

- Date: 2026-10-22
- Status: supersedes D-007. D-006's rule (a derived boundary rather than the
  handoff's parent) still stands; only *which* commits may be boundaries changes.
- Decision: `task_boundaries` returns the handoff commits of the task's declared
  `depends_on` entries and nothing else. A dependency may serve as a boundary
  only if it is settled — it has a handoff, every required evidence kind ran
  green against that handoff's tree, and if its own change needs review, that
  review is approved at its handoff commit. A dependency with a handoff that
  cannot be settled refuses the dependent task as `boundary-unsettled`; a
  dependency that has not started at all refuses it as `dependency-open`, since
  there is no boundary claim to judge, only missing work. A task with no
  dependencies measures from the install anchor.
- Why D-007 was wrong: "no commit may be exempt from measurement" sounds like the
  right invariant but has no teeth. Every range runs from a boundary to a
  handoff, and those ranges tile the history, so the union covers everything —
  measured: `uncovered: {}` on both review reproductions. Coverage that always
  passes is not a check.
- Why this does close the two findings, measured on throwaway repositories:

  | case | D-006 | D-008 |
  | --- | --- | --- |
  | forged sibling handoff naming an interior commit | 600 | 1200 |
  | honest parallel task, not a declared dependency | 0 | 1201 |
  | chain T-1→T-2→T-3 of 300/200/100 | — | 300/200/100 exact |
  | forged dependency with no evidence | 600 | refused |

- Why a forgery is now expensive rather than free: to shrink a task, the work must
  be claimed by a declared dependency, and that dependency must then be settled —
  evidence against its own tree, a handoff, and, because the stolen change is
  large, an approved review by an agent that is not its author. One hand-written
  JSON no longer buys 900 hidden lines; it buys a review round that examines
  them.
- Parallel work now overcounts (each task measures from the install unless it
  declares a dependency). That is D-006's accepted direction: a review that was
  not needed, never code nobody read.
- Residual limit, unchanged and stated: the coordinator owns `tasks.json`, so it
  can declare a dependency chain that partitions work into small pieces. Each
  piece must still pass its own gate at its own size, and no local check can
  prove who wrote a file. The gate makes the cheap trick expensive and the claim
  attributable; it is not a security boundary against the operator.
- Alternatives rejected: trust every handoff as a boundary (REV-001: a sibling
  JSON the same agent writes); validate that a boundary is "the tip of that
  task's work" (a forged handoff satisfies it); require every dependency to be
  `merged` by recursive gate (recursion, and `merged` is itself derived — the
  shallow settled check is the same guarantee without the cycle); coverage union
  (D-007, no teeth).
