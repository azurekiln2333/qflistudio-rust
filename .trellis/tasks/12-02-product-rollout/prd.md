# Rust product rollout

## Authorization and goal

User approved execution on 2026-12-02. Apply sections 0, 1 and 2 of
`E:/MyNewProjects/QFLIProjects/qflistudio-next/.trellis/tasks/12-02-product-rollout/prd.md`,
including revisions 2000f8b, f40393c and b0cd70c. The user explicitly approved
creating this task, implementation, commits, pushes, PRs and branch closeout.
Deliver reproducible unsigned application artifacts for central signing and
portable collaboration rules for this Rust repository.

## Requirements

- Append the exact current section 1.1 collaboration block to AGENTS.md.
  Include Git Bash MSYS_NO_PATHCONV, branch/PR CI, main-only closeout and
  Temp/ARecyclerBin preservation rules. Keep existing project rules.
- Audit existing Trellis 0.6.17 authored/generated portable files against Git
  tracking. Commit only reviewed portable missing changes. Preserve identity,
  runtime state, credentials and the user's untracked icon source.
- Review Rust-owned UI/l10n for defensive coverage wording. Replace it with
  factual status or coverage in both languages. Preserve technical teaching facts.
- Produce one unsigned OHOS HAP and one unsigned APP with hvigor assembleApp.
  Keep signingConfigs empty and bundleName com.azurekiln.qfli.rust unchanged.
- Keep Android release APK artifacts unsigned or debug-signed. Discover the
  actual applicationId from source rather than deriving it from the OHOS id.
- Add .github/release-artifacts.json using the approved schema 1, main branch,
  actual workflow/artifact identifiers, Android APK pattern and OHOS HAP/APP
  patterns. Central release repository owns production signing.
- Build/test workflows run on pull_request. Code/workflow changes go through
  a branch and PR; merge only after every PR workflow succeeds. Docs and Trellis
  records may publish directly on main. Commit each completed logical change
  with English imperative Conventional Commits and no AI attribution.
- Close out local/remote branches, worktrees and open PRs. Preserve obsolete
  unique work with archive/<branch> tags before deleting branch references.
  Approved temporary worktrees are detached and moved with git worktree move
  into E:/MyNewProjects/Temp/ARecyclerBin; never delete files. Worktrees outside
  the Temp root are reported and preserved.

## Acceptance

- Exact collaboration block committed; Trellis and UI audit dispositions recorded.
- Hosted OHOS job uploads both unsigned package types and verifies their content.
- Hosted Android job uploads release APKs matching the release manifest.
- PR workflows all success before merge; final main SHA workflows all success.
- Final git branch -a contains only main/origin/main (origin/HEAD alias allowed),
  gh pr list is empty, and worktree/archive dispositions are recorded.
- Report final SHA, run IDs, job conclusions and artifact names in this task
  and the current pane. Executable validation runs only on GitHub-hosted runners.

## Boundaries

Do not change sibling repositories, core pins, SDK recipes, native ABI policy,
production signing or device acceptance. Preserve icon/QFLIRustCore.png.
The prior migration and retirement evidence remain historical records.
