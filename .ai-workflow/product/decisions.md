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
