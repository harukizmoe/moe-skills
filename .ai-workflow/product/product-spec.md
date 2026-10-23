# Product spec

Status: approved
Approved by: harukizmoe, 2026-10-22 (install request: initialise the workflow in this repository)

## Problem

Skill validation in this repository exists only as inline Ruby inside
`.github/workflows/validate.yml`. It cannot be run locally without Ruby, which
this repository otherwise does not use and the maintainer's machine does not
have; it has no tests of its own; and it does not enforce conventions the README
already declares (per-skill `CHANGELOG.md`, `metadata.version`). A malformed
skill therefore reaches `main` unnoticed locally and is caught, at best, by CI
after the push — and a regression in the validator itself is caught by nothing.

## In scope

- A dependency-free `scripts/validate_skills.py` that enforces the repository's
  skill contract, replacing the inline Ruby.
- `.github/workflows/validate.yml` invoking that same script: one implementation,
  used by both CI and the local workflow.
- Tests for the validator, built on temporary fixture trees (T-002).
- Wiring the workflow's `WF_TEST` / `WF_CHECK` to those real commands.

## Out of scope

- Changing any skill's content, behavior, or version; publishing or tagging.
- Judging skill prose, prompt quality, or whether an installed skill works.
- Regenerating the README version table from `SKILL.md` metadata (a candidate
  later task, not this one).
- git hooks, pre-commit frameworks, or any second way to run the checks.

## Task T-002: the change-size range must not be chosen by commit layout

The gate measures how much review a change needs from git. Today it takes the
handoff commit, walks back over trailing commits that touched only
`.ai-workflow/`, and diffs **that commit's parent**. A task spread over several
commits is therefore measured as only its last one.

Reproduced on a clean repository with `WF_REVIEW_MAX=400`: 1200 lines split into
four 300-line commits reports `300 lines, no review under 400` and passes the
gate with no reviewer. 500+5 lines reports 5. Nothing was forged; the author
chose the commit layout, and that choice decided the review tier. This breaks the
kit's own invariant that size "cannot be declared".

In scope:

- `change_base` starts at a **task boundary** it derives, not at the parent of
  the last code commit: the newest strict ancestor of the handoff among other
  tasks' handoff commits, and the workflow install commit.
- The install commit is excluded from measurement when it carried nothing but
  installer output (`.ai-workflow/`, `.omp/`, `AGENTS.md`, `.gitignore`), so
  bootstrapping is not counted as authored work.
- A regression test that fails against 0.3.0 and passes after: one task, several
  code commits, size must be the whole change.
- `ai-workflow-bootstrap` bumped to 0.3.1 with a changelog entry; the installed
  gate in this repository re-synced.

Out of scope for T-002:

- Changing `WF_REVIEW_MAX` (D-005 stands).
- `head-advanced` / `review-stale` semantics; only the size range moves.
- Parallel-task accuracy beyond the safe direction (see D-006).

## Acceptance criteria

1. `python3 scripts/validate_skills.py` exits 0 on the repository as committed and
   prints one `ok: <name>` line per skill directory.
2. Each violation of the skill contract makes it exit non-zero and name the
   offending path: missing `SKILL.md`, `name` not matching the directory,
   duplicate `name`, missing/empty `description`, `metadata.version` not
   `X.Y.Z`, `CHANGELOG.md` absent, a local `references/`/`scripts/`/`tests/` link
   whose target is missing, a `scripts/*` file that is not executable, and a
   `scripts/*` file with a shell syntax error.
3. `.github/workflows/validate.yml` runs that script with `python3`; no Ruby setup
   step and no inline YAML-parsing code remain.
4. The validator imports the Python standard library only; `python3
   scripts/validate_skills.py` works with no `pip install`.
5. `.ai-workflow/config.sh` declares both commands, and `finish --task T-001`
   prints `gate T-001 PASS`.
6. `README.md`'s Development section names `python3 scripts/validate_skills.py`
   as the local check.

### T-002 acceptance criteria

7. With `WF_REVIEW_MAX=400`, 1200 lines delivered as four 300-line commits in one
   task report `1200 lines, review required` and the gate refuses with
   `review-missing`. Under 0.3.0 the same repository reports 300 and passes.
8. A task's size includes work that landed in earlier commits of the same task,
   and excludes a commit that only installed the workflow (`.ai-workflow/`,
   `.omp/`, `AGENTS.md`, `.gitignore`).
9. A repository whose install commit also carried real work gets that work
   counted: the base falls back to the install's parent, never to the install.
10. Existing kit tests pass unchanged where their intent still holds; the ones
    asserting the old parent-of-last-code-commit rule are updated with the reason.
11. `ai-workflow-bootstrap` is versioned 0.3.1 with a changelog entry stating the
    defect, the new rule, and the safe-direction argument; this repository's
    installed `.ai-workflow/gate/` is re-synced so gate and source agree.

### T-002 round 2 (review r1: REV-001 blocker, REV-002 major)

Review round 1 showed a task boundary cannot carry the whole guarantee on its
own: a sibling handoff is a file the same agent writes (REV-001), and an honest
parallel task's handoff landing mid-task still bounds the range to the tail
(REV-002). D-008 replaces D-007: a boundary must be an **earned** one.

12. Boundaries come only from the task's declared `depends_on` entries. Another
    task's handoff that is not a dependency is ignored, so it can neither shrink
    a range nor refuse a gate.
13. A dependency may bound the range only if it is settled: it has a handoff,
    every required evidence kind passed against that handoff's tree, and — when
    its own change needs review — the latest review is `approved` at that
    handoff commit. Otherwise the gate refuses the dependent task with
    `boundary-unsettled`, naming the dependency and what is missing.
14. REV-001's reproduction (a sibling handoff naming an interior commit of this
    task's own work) reads the whole 1200 lines with `review-missing`, not 300 or
    600; declaring the same commit as a dependency refuses the gate instead,
    because that dependency has no evidence.
15. REV-002's reproduction (an honest parallel task handing off mid-task) reads
    at least the whole 1200 lines and needs review — the safe overcount — rather
    than undercounting at 900/600/300.
16. A forged dependency that is nevertheless settled (evidence at its own tree
    plus an approved review) is accepted as a boundary; its own measured range
    plus the dependent's still totals 1200, so no work is exempt.
17. A sequential dependency chain of 300/200/100 measures each task at exactly its
    own size and each gate passes.
18. `INSTALL_PATHS` cannot drift from `install.sh` silently: a test installs the
    kit into a temporary repository with the real script and asserts the resulting
    commit is classified as installer output.
19. Every case in `tests/test_change_base.py` states whether it is a regression
    test (fails under 0.3.0) or a guard (passes under both), per the file's own
    docstring; REV-003's two unlabelled cases are labelled.
20. The changelog records the settled-dependency boundary rule, the safe
    overcount direction, and the residual limit D-008 states.

## Open questions

None before approval.
