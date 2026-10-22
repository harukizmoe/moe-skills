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

## Open questions

None before approval.
