# Changelog

All notable changes to the `ai-workflow-bootstrap` skill.
Format: Keep a Changelog; versioning: SemVer. Versions are tagged
`ai-workflow-bootstrap/vX.Y.Z`.

## 0.3.1 - 2026-10-22

- **A task's change size is measured from an earned boundary, not from its last
  commit.** The range now starts at the newest strict ancestor of the handoff
  among the task's **settled dependencies** and the workflow install; 0.3.0
  walked back over trailing state-only commits and started at the parent of the
  last commit that touched code, so a task spread over several commits was
  measured as its final commit alone.
- The defect, reproduced on a clean repository with `WF_REVIEW_MAX=400`: 1200
  lines delivered as four 300-line commits reported `300 lines, no review under
  400` and gated green with no reviewer; 500 + 5 lines reported `5`. The size was
  read from git, but which range was read was chosen by the author's commit
  layout, so the kit's own claim that size "cannot be declared" was false in
  practice. Both the printed `change_size` fact and the merge decision read the
  same derived range.
- **A boundary must be earned.** Only `depends_on` entries may bound a range, and
  only once that dependency is settled: evidence green against its own tree, plus
  an approved review of its own commit when its size required one. A dependency
  with a handoff that cannot be settled draws `boundary-unsettled`; one that has
  not started draws `dependency-open`. A handoff naming an interior commit of
  someone else's work therefore buys nothing until its author produces the
  evidence and the review that commit needs — the free "write one JSON, report
  300" becomes a full review round. Work from a sibling that is not a declared
  dependency is counted rather than assumed to be behind the range.
- An install is excluded only when it carried nothing else: a commit that added
  `.ai-workflow/` and touched only `.ai-workflow/`, `.omp/`, `AGENTS.md` and
  `.gitignore` is skipped past, because vendored tooling is not authored work. A
  commit that mixed real work into the install starts the range at its parent, so
  that work is counted rather than hidden. Root commits are classified with
  `diff-tree --root`, since an install is frequently the repository's first
  commit and a `rev^` diff cannot see one.
- **Overcounting is the safe direction.** An earlier base can demand a review that
  was not needed; a later base can merge code nobody read. Only the first is
  recoverable after the fact, so a range with no boundary at all measures from the
  empty tree, and a parallel task measures from further back instead of being cut
  short. Declaring the dependency is how a coordinator makes the range exact.
- A task whose handoff cannot be read no longer breaks another task's
  measurement: it is skipped as a boundary, and a declared dependency in that
  state refuses the dependent task with `boundary-unsettled` instead.
- **`review` is reachable again, and means what the docs say.** An over-limit
  claim with no review written yet reported `revise`, so a coordinator reading
  `status` re-dispatched a developer instead of a reviewer. The absent review is
  now carried separately from the claim's problems: a claim nobody has reviewed
  is not a contradicted claim. `gate` still refuses it with `review-missing` (and
  a dependency still cannot settle on it), while the state reads `review` when
  the work is sitting at HEAD and `revise` when unapproved work is already behind
  it or a review asked for changes. Nothing is stored; the distinction is derived
  from whether a review is the only outstanding requirement.
- `merged` is stated precisely: the claim agrees with git and its commit is HEAD
  or an ancestor of it. It is not a statement about the working tree — an
  unrelated uncommitted edit still fails `gate` with `worktree-dirty`, and that
  is recorded as deliberate rather than as a contradiction between the two.
- **A derived answer is memoized for the duration of one command, never across
  commands.** The memos that keep `status` linear are created at the top of an
  entry point, passed down, and discarded when the command returns; they are not
  stored on the workspace. Within one command nothing rewrites the artifacts
  (each entry point either reads or writes, never both), so a coarse key of
  (task, commit, tree) plus the declared command mapping is enough. Between
  commands nothing survives, so a handoff whose `author` was rewritten, an
  evidence record whose `exit_code` flipped, a review round that appeared, or an
  edited `tasks.json` is read fresh instead of replayed from a cache. Two
  earlier designs failed here — keying by task id, then keying by artifact
  digests and widening the key each time a review found an input the key had
  missed. A cache whose correctness rests on having enumerated every input is a
  bug waiting for the next reader, so the lifetime of the cache is now the
  invariant: no answer outlives the command that computed it.
- `review` requires the commit to be in the branch. The "at HEAD" test accepts
  trailing state-only commits (that is how `finish` records a handoff), but it
  also demands ancestry: on a side branch the state-only test was vacuously true,
  so unmerged work read as "dispatch a reviewer" while `gate` refused
  `commit-not-merged`. It now reads `revise` and the gate names the reason.
- Behavior change to expect on upgrade: previously-settled tasks may now read
  larger, a change that was measured as small because of its commit layout will
  ask for a reviewer, and a task whose declared dependency is not yet settled is
  refused until that dependency's own gate passes.
- Residual limit: whoever writes `tasks.json` can still declare a dependency chain
  that partitions work into small pieces. Each piece must then pass its own gate
  at its own measured size, and no local check can prove who wrote a file — the
  same limit recorded for `--author`.

## 0.3.0 - 2026-10-22

- **Who did the work is now part of the record.** A handoff requires `author` and
  `author_role`, a review requires `reviewer` and `reviewer_role`; both are
  role-checked (`developer` to hand off, `reviewer` to approve). The gate refuses
  a review whose reviewer is the handoff's author (`review-self`), and
  `wfcheck review` refuses at record time with both names in the message.
- Why: the gate could not previously distinguish a developer's work from the
  coordinator's. An agent that wrote the implementation itself — instead of
  delegating it — produced evidence and a passing gate, and no artifact said so.
  A local check still cannot prove who typed the code; recording the identity
  makes the claim explicit, attributable, and refusable when it contradicts
  itself.
- `finish` and `handoff` gained a required `--author`; `review` gained a required
  `--reviewer`. Existing handoffs and reviews without these keys are rejected on
  load, so a project upgrading to 0.3.0 must re-record them (or the tasks must be
  re-handled, which is the honest outcome: those claims never named anyone).
- The developer and reviewer role definitions now say so, and the developer must
  sign with the name it was spawned as rather than a role word.

## 0.2.0 - 2026-10-22

- **The loop is one command.** `wfcheck finish --task T` runs every declared
  command, records the real exit codes, writes the handoff, commits the state, then
  gates — including re-running the evidence. The previous five-step manual sequence
  (run, commit, handoff, commit, gate) was a place to get the order wrong, and the
  most common failure — recording evidence before the last edit — was a direct
  consequence of it being manual. `finish` refuses uncommitted work and refuses to
  write a handoff when a command failed, while keeping the failed record.
- **Everything the workflow owns now lives under `.ai-workflow/`**: `gate/`, `bin/`,
  `config.sh`, and the records. Previously it wrote `tools/` and `scripts/` at the
  project root, where a project's own `scripts/test.sh` was silently replaced while
  `scripts/config.sh` was protected. Nothing appears at the project root now.
- **The installer keeps the record directories alive through a clone** by writing
  `.gitkeep`. `evidence/`, `handoffs/`, and `reviews/` are empty until the first
  task, and git does not track empty directories, so a fresh checkout looked like a
  broken install.
- Review is required only over `WF_REVIEW_MAX` changed lines (default 400). Size is
  computed from git over the task's range, excluding `.ai-workflow/`, walking back
  over trailing state-only commits. A state-only handoff commit is bookkeeping,
  not unreviewed work. (Superseded in 0.3.1: that range was still chosen by how a
  task's commits were split, so it *was* hidden — see the 1200/300 reproduction
  above.)
- The gate no longer fails before reading evidence when a project has configured no
  command; the command comparison is the one check skipped in that case.

## 0.1.0 - 2026-10-22

- Initial release. Installs a repository-level gate into a new or existing project,
  language-agnostically: the gate, entry points, `AGENTS.md`, the `.ai-workflow/`
  skeleton, and three agent role definitions.
- The gate refuses agent self-reports by artifact, not by prose: missing evidence,
  evidence recorded before a later edit, a record naming a command the project does
  not declare, approval of one commit and gating of another, and any command that
  fails when re-run.
- Task state is derived from handoff, review, and git ancestry, so there is no
  stored status field to forge; `merge`, `state`, and merge records do not exist.
- Verification commands come only from `.ai-workflow/config.sh`: no `--command`
  flag, and `WF_*` environment variables are ignored.
- `install.sh` is idempotent and never overwrites an existing file.
