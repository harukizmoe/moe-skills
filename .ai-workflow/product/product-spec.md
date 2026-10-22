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

## Open questions

None before approval.
