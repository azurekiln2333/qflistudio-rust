# Branch, worktree and PR audit — 2026-12-02

## Conclusion

Only the current rollout branch and main exist locally and on GitHub.
There is one open PR and one primary worktree. No obsolete unique branch or
extra worktree needs archival, detachment, relocation or deletion at this
snapshot. The active rollout branch is not merged and must remain until its
PR checks succeed and the coordinator completes the approved merge.

The sole worktree is outside `E:/MyNewProjects/Temp`. Preserve it in place.
The untracked user icon is not branch-cleanup material.

## Snapshot and method

- Worker: Herdr `w6C:p5`; coordinator: `w6C:p1`.
- Snapshot time: `2026-12-02T03:39:09+08:00`.
- Repository: `E:/MyNewProjects/QFLIProjects/qflistudio-rust`.
- Current HEAD: `18d92ac9bacbbced2cdc5ffd81f7021c1298a21f`.
- Main: `87179759f7ec9c0dfd958d5d318499d31d5f6f1f`.

Used only read-only `git status`, `branch`, `for-each-ref`, `worktree list`,
`ls-remote`, ancestry/cherry queries and GitHub metadata. Did not run fetch/prune,
checkout, tag, branch deletion, push, worktree movement, merge or cleanup.
`ls-remote` measured actual advertised GitHub refs without changing local refs.

## Remote and ref inventory

Both fetch and push use the sole remote:

```text
origin https://github.com/azurekiln2333/qflistudio-rust.git (fetch)
origin https://github.com/azurekiln2333/qflistudio-rust.git (push)
```

No explicit push URL overrides the GitHub fetch URL. GitHub's default branch
is `main`.

| Local or advertised ref | Object / disposition |
| --- | --- |
| `refs/heads/main` | `87179759f7ec9c0dfd958d5d318499d31d5f6f1f` |
| `refs/heads/feat/product-rollout-20261202` | `18d92ac9bacbbced2cdc5ffd81f7021c1298a21f`; active rollout |
| `refs/remotes/origin/main` | Same main SHA |
| `refs/remotes/origin/feat/product-rollout-20261202` | Same rollout SHA |
| `refs/remotes/origin/HEAD` | Alias to `origin/main` |
| GitHub `refs/heads/main` | Same main SHA |
| GitHub `refs/heads/feat/product-rollout-20261202` | Same rollout SHA |
| GitHub `refs/pull/1/head` | Same rollout SHA; GitHub-managed PR ref |
| GitHub `refs/pull/1/merge` | `f1c74ef9c64ba9d42668737cfdeba401ebecaf94`; synthetic PR merge at inspection |
| Local / advertised `refs/tags/*` | None |

Synthetic PR refs are not user branches to delete. A PR run's source checkout
and the REST run head field must be interpreted according to their own event
contracts; this inventory does not equate a PR merge SHA with a branch tip.

Read-only ancestry evidence:

```text
git merge-base --is-ancestor main HEAD: exit 0
git merge-base --is-ancestor HEAD origin/main: exit 1
git rev-list --left-right --count main...HEAD: 0 3
```

All three rollout commits appear as unique `+` rows in
`git cherry origin/main HEAD`:

- `c76c1e9d488e1b0969889a9baab88249cc31c575`
  `docs(agents): adopt workspace collaboration rules`.
- `9dce25b2108afd898008b3c2d9ee4d332d278a57`
  `docs(trellis): plan Rust product rollout`.
- `18d92ac9bacbbced2cdc5ffd81f7021c1298a21f`
  `docs(agents): define user-facing README scope`.

## Worktree inventory

`git worktree list --porcelain` reports exactly:

```text
worktree E:/MyNewProjects/QFLIProjects/qflistudio-rust
HEAD 18d92ac9bacbbced2cdc5ffd81f7021c1298a21f
branch refs/heads/feat/product-rollout-20261202
```

There are no linked worktrees and no registered Temp worktrees to move.
Because this primary worktree is outside the approved Temp root, only report
its path. Do not move it into ARecyclerBin. No file was removed or relocated.

At the initial status snapshot, the only visible untracked path was `icon/`.
Audit reports and concurrent worker edits created later are outside that
snapshot and must be preserved independently.

## PR and hosted status snapshot

`gh pr list --state all` reports exactly one PR:

- [PR 1](https://github.com/azurekiln2333/qflistudio-rust/pull/1), OPEN.
- Title: `feat(release): prepare unsigned Android and OHOS artifacts`.
- Head: `feat/product-rollout-20261202`, source SHA above.
- Base: `main`, source SHA above.
- `mergedAt` and `closedAt`: null.
- `mergeStateStatus`: `UNSTABLE` at the inspection; do not merge from this state.

At `18d92ac`, Cloud checks run `46727753979` had the source/workflow/portability
policy job successful and Python jobs queued. Application quality run
`46727753963` was in progress. Earlier PR runs `46724835514` and
`46724835518` succeeded at `9dce25b`, not at the current head. These are dated
metadata observations, not final task or installer success.

## Coordinator closeout requirements

Reinventory after the final approved source publication; this report does not
authorize deleting the still-active branch. After every required PR workflow
succeeds, the coordinator can merge PR 1 and close the active branch through
the approved workflow. Recheck ancestry or squash/cherry equivalence before
removing refs. If new obsolete unique refs appear, preserve them with reviewed
`archive/<branch>` tags and record their exact source SHAs before deletion.

Only approved temporary linked worktrees under the Temp root may be detached
and moved with `git worktree move`. Preserve outside-Temp worktrees in place.
Do not delete files. Record final `main` SHA, absence of open PRs, main-only
local/remote branches and each final-main workflow run/job conclusion.

Final closeout and final-main CI remain pending. No archive tag or branch
cleanup was performed by this worker.
