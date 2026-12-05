# Cross-app toolchain CI evidence ledger

Append-only evidence. Coordinator owns publication and workflow controls.
Owned file:
`.trellis/tasks/12-03-cross-app-toolchains/research/ci-results.md` in
`E:/MyNewProjects/Temp/qflistudio-rust-cross-app-toolchains-20261203`.

## 2026-12-04T07:05Z bounded checkpoint: PR5 queue and source identity

### Conclusion

The workflow-specific REST inventory returned 13 PR5 Native runtime runs.
Only `47279098611` is nonterminal. Its API run status is `queued`, attempt 1,
head `a532dd1270b4982a1d04653705774dfd5f5ed15c`, and last run update
`2026-12-04T06:39:14Z`. Job metadata already contains five successful jobs;
only `ios-arm64` remains queued. A run-level `queued` value does not mean
none of its jobs have executed.

There are **no active or queued older-head PR5 native runs** in the returned
13-run inventory. The formerly active `47270463182` completed successfully
at `2026-12-04T06:34:10Z`. No queue-cleanup candidate remains among those
older-head runs. This worker did not cancel or rerun anything.

An older-head run cannot satisfy the current PR event under the committed
selector, even if its three runtime input objects are identical. In particular,
`47278942547` has the same native/scripts/workflow objects as the current
head but a different run `head_sha` and a cancelled conclusion. It is not a
fallback producer for the current event. Completed old successes are also
unusable for this current event, not failed historical validations.

### Inspection identity and limits

- Environment: `PI_PROVIDER=newapi`, `PI_MODEL=gpt-6.1-sol`,
  `PI_REASONING_LEVEL=max`, inspected directly this turn.
- Source inspected at worktree HEAD
  `a532dd1270b4982a1d04653705774dfd5f5ed15c`.
- Selector blob `tool/ci/app_build.py`:
  `d7b556f3dc1fc038ab9a003fe02660e905dccadd`.
  Read-only `git diff HEAD -- tool/ci/app_build.py` returned no delta.
- Another owner has uncommitted workflow/spec work. That work was not changed,
  staged, committed, reset, or treated as the running workflow definition.
- The worker used GitHub API/log reads and read-only Git/text inventories.
  No local build, test, syntax check, formatter, analyzer, dependency restore,
  installation, artifact download, CI control, or Git write ran.
- GitHub transport repeatedly returned EOF/TLS handshake failures. Successful
  responses below establish the recorded statuses; failed reads establish no
  new conclusion. This ledger is a bounded checkpoint, not final acceptance.

### Native run inventory

Query: `GET /repos/azurekiln2333/qflistudio-rust/actions/workflows/native-runtime.yml/runs?branch=feat%2Fcross-app-toolchains-20261203&event=pull_request&per_page=100`.
The response reported `total_count: 13`; no second page is needed for this
observed inventory. All rows below are attempt 1 and event `pull_request`.
Readbacks through approximately `07:03Z` returned the same run inventory.

| Run ID | Exact run head SHA | API status / conclusion | Last API run update (UTC) | Use for current event |
| --- | --- | --- | --- | --- |
| 47279098611 | a532dd1270b4982a1d04653705774dfd5f5ed15c | queued / null | 06:39:14Z | Current candidate; not yet selectable as successful |
| 47278942547 | 7cdd09d5eefec36697648acc0dafa91063ea0fc3 | completed / cancelled | 06:09:12Z | Reject: wrong run head; also cancelled |
| 47276231308 | a4b97dd2a2568d3a7f760fecdda251144be3cc59 | completed / cancelled | 06:07:58Z | Reject: wrong run head; also cancelled |
| 47270625270 | 79b5e994fe78c0c172b5ff467ca31022b3f7041a | completed / cancelled | 05:45:40Z | Reject: wrong run head; also cancelled |
| 47270463182 | 496ed15b9fb32ad2bd5fdbb7e2dd4455ed069b17 | completed / success | 06:34:10Z | Reject: wrong run head |
| 47233790260 | 8e7e2889990e8e504003d349590b05543b82d862 | completed / success | 03:40:47Z | Reject: wrong run head |
| 47226664838 | 0c7b29bda931b886b8101d8e3d85cfd56d14b199 | completed / cancelled | 00:09:16Z | Reject: wrong run head; also cancelled |
| 47222846641 | 1a7d6e8dc84821308234b79af36a489554fc2daa | completed / cancelled | 2026-12-03T23:22:10Z | Reject: wrong run head; also cancelled |
| 47213875722 | 577e349220fe07f27e0a34f94e8b47956eefad8a | completed / success | 00:58:17Z | Reject: wrong run head |
| 47212859723 | 37084953bb6e85aa23a454a6348ab811194fb418 | completed / cancelled | 2026-12-03T22:06:42Z | Reject: wrong run head; also cancelled |
| 47201918184 | 4ffe8eb17fe7a7f5aa51164f42198713637c6b52 | completed / cancelled | 2026-12-03T22:01:08Z | Reject: wrong run head; also cancelled |
| 47201679888 | eec56a05be7f3fdad9a98e890ea3f649d8b6c198 | completed / cancelled | 2026-12-03T21:00:08Z | Reject: wrong run head; also cancelled |
| 47192445401 | effef3a6d8762a8cc0df51b6a3ece126b242d27b | completed / success | 2026-12-03T22:38:48Z | Reject: wrong run head |

Run links use
`https://github.com/azurekiln2333/qflistudio-rust/actions/runs/<run ID>`.

Current native job readback completed at `2026-12-04T07:05:36.8222917Z`:

| Job ID | Job | Status / conclusion | Completed (UTC) |
| --- | --- | --- | --- |
| 144870694201 | Shared Linux x64 MIR data | completed / success | 06:39:14Z |
| 144872843013 | ios-arm64 | queued / null | Not completed |
| 144872843014 | android-x64 | completed / success | 07:03:22Z |
| 144872843030 | android-arm64 | completed / success | 06:56:03Z |
| 144872843063 | ohos-arm64 | completed / success | 06:56:59Z |
| 144872843064 | ohos-x64 | completed / success | 06:59:54Z |

### Why older-head producers cannot be accepted

The following line references are to committed `tool/ci/app_build.py` at the
exact inspected source above:

1. Lines 250-308 bind the consumer source to `GITHUB_SHA`, event, run and
   attempt; a PR must use `refs/pull/<number>/merge`, same-repository head/base,
   base ref `main`, and exactly two ordered merge parents `[event base, event
   head]`. A PR projection alone is not proof of an old run's checkout.
2. Lines 336-352 obtain immutable Git object identities for `native`, `scripts`
   and `.github/workflows/native-runtime.yml`.
3. Lines 367-385 require producer repository/workflow identity and, for PRs,
   `event == pull_request`, the current head branch, and **run `head_sha` equal
   to the current event head SHA**. Thus every older-head row above fails
   before successful status or equivalent source inputs could authorize it.
4. Lines 386-404 also check the one PR projection's number, repositories,
   refs and head/base SHAs. The source comment explicitly states GitHub can
   update these projections; they cannot prove an old checkout or parents.
5. Lines 407-438 require completed/success, exact input objects, bounded live
   target artifacts, and the current source binding. Artifact bytes are
   separately checked against source/run/attempt during installation.
6. Lines 463-469 first verify merge parents and consumer input objects.
   Lines 478-480 query native runs with `event=pull_request` and the exact
   current event `head_sha`, not merely the branch. Lines 490-498 repeat the
   source/input guards, including for an explicit run ID. Pending states wait
   within the existing 120-minute bound; they are not successful selections.

Git object inventory from read-only `git ls-tree <exact SHA> native scripts
.github/workflows/native-runtime.yml`:

All rows share workflow blob
`fd600da271c6d6a4df5fc624c67ab040d43b3251`.

| Source head SHA | native tree | scripts tree |
| --- | --- | --- |
| a532dd1270b4982a1d04653705774dfd5f5ed15c | 09d63399beda1f30e0273c5cf0669479e53d83be | 82bf642580b44ab477efc74f75c49d0af7052986 |
| 7cdd09d5eefec36697648acc0dafa91063ea0fc3 | 09d63399beda1f30e0273c5cf0669479e53d83be | 82bf642580b44ab477efc74f75c49d0af7052986 |
| a4b97dd2a2568d3a7f760fecdda251144be3cc59 | de6675aba483522d456c00d54c42a34cd4e74c86 | 82bf642580b44ab477efc74f75c49d0af7052986 |
| 79b5e994fe78c0c172b5ff467ca31022b3f7041a | de6675aba483522d456c00d54c42a34cd4e74c86 | 82bf642580b44ab477efc74f75c49d0af7052986 |
| 496ed15b9fb32ad2bd5fdbb7e2dd4455ed069b17 | 893dd85cf19a059e362016f0242c051453c65847 | 82bf642580b44ab477efc74f75c49d0af7052986 |
| 8e7e2889990e8e504003d349590b05543b82d862 | 893dd85cf19a059e362016f0242c051453c65847 | aa4ac0669744b1dff841004ce22c6e7287f38e9d |
| 577e349220fe07f27e0a34f94e8b47956eefad8a | 27d8d6de41a709ab96368376b575405f5e88ba93 | aa4ac0669744b1dff841004ce22c6e7287f38e9d |
| effef3a6d8762a8cc0df51b6a3ece126b242d27b | 1d110a450f2145a41a10d78744b63758a74176ea | 42c9ee7a3c51ef884a168ad2f6bd8e7abf3f0de6 |

These are Git object identities, not generated byte hashes or native execution
evidence. The current head and verified merge have the same root tree, so the
current merge has the listed current-head runtime input objects too.

### Current PR identity and checkout evidence

Remote ref inventory returned:

- `refs/heads/main` = `a3540e61dbeae1032a50574fffcca47fcb857cf6`.
- `refs/heads/feat/cross-app-toolchains-20261203` =
  `a532dd1270b4982a1d04653705774dfd5f5ed15c`.
- `refs/pull/5/merge` = `c687480451613d393d5ee1d985258f07516226db`.

The GitHub Git commit API independently returned for this merge:

- Ordered parent 1: `a3540e61dbeae1032a50574fffcca47fcb857cf6`.
- Ordered parent 2: `a532dd1270b4982a1d04653705774dfd5f5ed15c`.
- Root tree: `fdb8fbfddf897e33707411019ebe5b0df4da225f`.

Read-only `git cat-file -p` of the current head returned the same root tree.
All five current run API records returned the current head and PR projection
base/head above. Those REST projections are mutable metadata, not a saved
`GITHUB_EVENT_PATH` payload.

Actual checkout log evidence obtained without fetching source/artifacts:

- Toolchain driver checks `47279098618`, job `144860019420`:
  checkout `HEAD is now at c687480` at `06:09:17.3840788Z`, followed by the
  full merge SHA. Parser summary records `sourceCommit` equal to that merge.
- Cloud checks `47279098623`: all four jobs' checkout logs report the same
  full merge SHA. Policy checkout is logged at `06:09:20.2149135Z`, Linux
  Python at `06:09:19.8930127Z`, macOS Python at `06:12:39.2354570Z`, Windows
  Python at `06:09:24.5048030Z`.
- App installers `47279098644`, macOS x64 job `144861681453`:
  checkout `HEAD is now at c687480` at `06:26:55.7418370Z`, followed by the
  full merge SHA at `06:26:55.7736820Z`.
- Native current guest/mobile metadata reports successful `Verify workflow
  source checkout` steps for jobs that have started. The committed workflow
  tests checked-out HEAD against `GITHUB_SHA`. Full current native checkout
  log lines were not obtained in this bounded inspection.
- Quality checkout steps succeeded and its selector progressed to waiting for
  the current native producer. Full quality checkout log lines and every
  installer checkout log were not obtained in this bounded inspection.

Therefore the merge object's ordered parents match the current PR metadata,
and the retrieved checkout logs match that merge. This is not a claim that
all jobs' original event payloads and checkout log lines have been collected.

### Current five-workflow checkpoint

All are attempt 1, event `pull_request`, head
`a532dd1270b4982a1d04653705774dfd5f5ed15c`, created `06:09:11Z`.
Last successful rollup read was approximately `07:03-07:04Z`.

| Workflow | Run | API status / conclusion | Last run update (UTC) |
| --- | --- | --- | --- |
| Toolchain driver checks | 47279098618 | completed / success | 06:09:34Z |
| Cloud checks | 47279098623 | completed / success | 06:13:47Z |
| Application quality | 47279098608 | in_progress / null | 06:09:37Z |
| Native runtime | 47279098611 | queued / null | 06:39:14Z |
| App installers | 47279098644 | in_progress / null | 06:32:18Z |

Cloud job successes: policy `144860038228`, Linux Python `144860038675`,
macOS Python `144860038690`, Windows Python `144860038851`.
Parser bootstrap job `144860019420` succeeded. These workflow successes do
not close native ABI, full driver, cross-app APK, signing or device gates.

Quality helper job `144860137564` succeeded. Core-bound job `144860137382`
was still executing step 11, `Select exact-input OHOS assets for
packaged-manifest tests`; formatting, analysis and full root tests were not
executed at that observed checkpoint.

Installer platform jobs at the last successful job readback:

| Job ID | Platform | Status / conclusion | Completed (UTC) |
| --- | --- | --- | --- |
| 144861681453 | macos/x64 | completed / failure | 06:27:47Z |
| 144861681495 | windows/x64 | completed / success | 06:20:42Z |
| 144861681579 | linux/x64 | completed / success | 06:26:09Z |
| 144861681668 | macos/arm64 | completed / success | 06:40:33Z |
| 144861681483 | ohos/arm64 | in_progress / null | Not completed |
| 144861681522 | android/arm64-x64 | in_progress / null | Not completed |
| 144861681594 | ios/arm64 | in_progress / null | Not completed |

All three installer orchestration jobs succeeded: `144860095948` (Linux),
`144860096482` (macOS), `144860096527` (Windows).

**Concrete first current failure:** installer macOS x64 job `144861681453`,
step 18 `Prepare pinned Flutter SDK`. The log at `06:27:35.5392560Z` says
`curl: (6) Could not resolve host: flutter-ohos.obs.cn-south-1.myhuaweicloud.com`.
Flutter failed to retrieve the engine
`3fb08d34b6f96a15fbb219b903c9d0ab37b6c2e0` Darwin x64 Dart SDK.
At `06:27:35.5904840Z` the helper raised
`RuntimeError: Command failed (1); see flutter-config.log`.
At `06:27:35.6431190Z` it recorded `Stage setup-flutter failed`.
Release application build and installer verification were skipped.
This is a hosted DNS/download-stage failure, not a merge-parent rejection or
an application compile/test failure. Coordinator owns any infrastructure retry.

### Exact main push checkpoint

For main `a3540e61dbeae1032a50574fffcca47fcb857cf6`, all three observed push
runs completed successfully, attempt 1:

| Workflow | Run | Completed / last run update (UTC) |
| --- | --- | --- |
| Application quality | 47270398858 | 05:01:46Z |
| Cloud checks | 47270398732 | 05:06:51Z |
| App installers | 47270398748 | 06:01:12Z |

No native push run at that exact SHA appeared in the queried main inventory.
The native push trigger is path-filtered; no absent run is counted as success.
These results do not establish cross-app extension or signed device acceptance.

### Preserved old-head identity failure

Recovery handoff supplied concrete failure evidence for head
`79b5e994fe78c0c172b5ff467ca31022b3f7041a`: quality run `47270625159`, job
`144832207459`, at `2026-12-04T05:04:35.5167765Z`:
`Runtime merge commit parents differ from current event base/head`.
The reported actual checkout was
`9cbdd83a2a0d6ca9150848978690ebb9ab9275e9`.
The worker independently read the Git commit API for that exact checkout:

- Ordered parent 1: `a3540e61dbeae1032a50574fffcca47fcb857cf6`.
- Ordered parent 2: `79b5e994fe78c0c172b5ff467ca31022b3f7041a`.
- Root tree: `8916bd290f0f2e02e24d915f0778ed400771e876`.

The original failed job's event payload was not recovered. Earlier PR API
reads returned base `0d3c6f9bbaf87825feda8e1ba3f38fc833d63a20`, but that is
not a substitute for the saved event payload. Later old-run REST projections
already show newer heads. The exact original event comparison remains
unrecorded; do not infer it from those mutable projections.

Old-head five-workflow outcomes obtained from run metadata:

| Workflow | Run | Status / conclusion |
| --- | --- | --- |
| Application quality | 47270625159 | completed / failure |
| Toolchain driver checks | 47270625178 | completed / success |
| Cloud checks | 47270625554 | completed / success |
| Native runtime | 47270625270 | completed / cancelled |
| App installers | 47270625196 | completed / cancelled |

The old quality helper job `144832207399` succeeded. Do not transfer old-head
successes to the current head. Do not weaken event selectors to reuse them.

## 2026-12-04T07:10:17Z final bounded readback

The workflow-specific 13-run inventory again returned exactly one nonterminal
run: `47279098611`, head
`a532dd1270b4982a1d04653705774dfd5f5ed15c`, attempt 1, status `queued`,
conclusion null, updated `06:39:14Z`. The explicit older-head nonterminal
filter returned `[]`. No older PR5 native run is an active queue-cleanup
candidate at this checkpoint. Latest successful native job read remains
`07:05:36Z`: guest, both Android and both OHOS jobs successful; iOS queued.

Precision on the quality observation above: the job API proves that
`Select exact-input OHOS assets for packaged-manifest tests` is in progress.
It does not independently expose that step's producer-wait log, original event
payload, or selected producer binding. The phrase "waiting for the current
native producer" above describes the stage under inspection, not recovered
log proof of a successful selector decision. No all-workflow checkout/event
identity pass is asserted.

The shared local worktree advanced during this read-only inspection to
`888851e10deca46327a60bb646703f61c8bb2180`, observed at approximately
`07:10Z`. The selector file still had no delta. The inventory and compatibility
conclusions in this ledger remain explicitly scoped to the requested
`a532dd1270b4982a1d04653705774dfd5f5ed15c` event. The new local source is not
attributed to these old runs or claimed as published/validated by this worker.
Only this ledger was created/appended by the worker; coordinator changes to
workflow/spec source were preserved.

## Coordinator continuation: rollout closeout and parser evidence

The coordinator independently read main `a3540e61dbeae1032a50574fffcca47fcb857cf6`
push successes for Quality `47270398858`, Cloud `47270398732` and installers
`47270398748`. Primary checkout now tracks local main at that exact commit.
Its only remaining untracked path is the user's `icon/`, preserved unchanged.

After measured ancestry and zero tracked/untracked/ignored entries, the docs
worktree was detached at `5807c57f6428cc298ac206d400c066839bd8b7b9` and moved
with `git worktree move` to
`E:/MyNewProjects/Temp/ARecyclerBin/qflistudio-rust-readme-20261202`.
Both source and destination were resolved inside the approved Temp roots;
the destination did not exist and neither directory was a reparse link.
Local and remote `docs/readme-20261202` and `feat/product-rollout-20261202`
branch references were deleted after merge. Files and Git history remain.
The remaining active feature branch/PR is cross-app toolchains / PR5, so the
repository's final main-only and empty-PR acceptance remains open.

P2 independently read exact-head driver run `47279098618`, attempt 1, job
`144860019420`: checkout `c687480451613d393d5ee1d985258f07516226db`, with
ordered parents main `a3540e61` and head `a532dd1`. Its log records 20 helper
tests and 32 Rust library tests passing, zero failures or ignored tests:
18 parser tests (including all eight A46 tests), 2 driver, 6 events, 4 paths,
1 process and 1 runtime-layout test. Compiler is Rust 1.98.1,
`48a229ceaefd4985c50990b14116b6d856af0985`. Candidate lock SHA-256 is
`4a44fc41c89f4d3eeaf23e8d64571724e628f88a9ddec21c9bf532b4ff09c711`.
The log retains `runtimeExecuted=false` and `deviceExecuted=false`.
This does not establish Android C/PIE execution or Next-UID acceptance.

Correction to a coordinator progress message: `a4b97dd` predates the A46
parser delta and therefore does not establish 18 parser passes. The actual
18-parser evidence above is bound to `a532dd1` and its verified merge.
The A46 handoff report's unchanged-header statement describes its `79b5e994`
snapshot; the subsequent `a4b97dd` merge added the already-reviewed OHOS fixes
to app_build.py and its tests, without worker scope expansion.

Local accounting: one coordinator `git diff --check` command ran during a
source inventory and returned no output. It is a local whitespace check,
not hosted validation. No local product build, test, syntax check, dependency
installation or artifact download ran in this continuation. Further executable
validation remains on GitHub-hosted runners.

## 2026-12-04T08:03:40Z frozen exact-head checkpoint: 5b19352

Scope: only the five assigned PR5 runs for head
`5b19352cfdbf40656e617a0cd7e5fe498fa4474d`, expected base
`a3540e61dbeae1032a50574fffcca47fcb857cf6`. Reads ran from `07:57:10Z`
through `08:03:40Z`. No newer-head run or unrelated run was inspected.

**No concrete failure was observed in the retrieved jobs for this head.**
Cloud and driver workflows succeeded. Native is pending with no jobs.
Quality and mobile installers have not completed their native-dependent
stages. This checkpoint is frozen pending the coordinator's next SHA.

Environment readback: `PI_PROVIDER=newapi`, `PI_MODEL=gpt-6.1-sol`,
`PI_REASONING_LEVEL=max`. Initial worktree HEAD matched the requested head.
Both origin URLs were `https://github.com/azurekiln2333/qflistudio-rust.git`.
The pre-append ledger SHA-256 was
`d09134153d3f0c14df8bd6aa838a337ca8d934f81601ee565ace6dbb1b312365`.
Other owners' modified workflows and untracked compile helper sources were
preserved. This worker appended only this ledger and made no Git writes,
CI controls, artifact downloads, or local executable validation runs.

### Immutable checkout identity

Cloud policy checkout log, job `144892871179`, reports the full checkout
`dfa8f7db44bfc1b4ae44d79d9bc9066a45e664b4` at `07:25:48.0021228Z`.
The GitHub Git commit API independently returned:

- Merge SHA: `dfa8f7db44bfc1b4ae44d79d9bc9066a45e664b4`.
- Ordered parent 1: `a3540e61dbeae1032a50574fffcca47fcb857cf6`.
- Ordered parent 2: `5b19352cfdbf40656e617a0cd7e5fe498fa4474d`.
- Root tree: `0c3294548549653688685a8da938aed8a261edd3`.

These parents equal the assigned base/head in the required order. Read-only
`git cat-file -p` of the exact head returned the same root tree. Its runtime
input objects, inventoried with `git ls-tree <exact head>`, are:

| Input | Immutable Git object |
| --- | --- |
| native tree | 09d63399beda1f30e0273c5cf0669479e53d83be |
| scripts tree | 82bf642580b44ab477efc74f75c49d0af7052986 |
| .github/workflows/native-runtime.yml blob | fd600da271c6d6a4df5fc624c67ab040d43b3251 |

All retrieved source checkout log lines below report that same full merge SHA:

| Workflow / job | Job ID | Full SHA log timestamp (UTC) |
| --- | --- | --- |
| Cloud policy | 144892871179 | 07:25:48.0021228Z |
| Cloud Linux Python | 144892871484 | 07:25:47.5366072Z |
| Cloud macOS Python | 144892871396 | 07:34:16.8346630Z |
| Cloud Windows Python | 144892871612 | 07:25:47.6963167Z |
| Driver bootstrap | 144892866779 | 07:25:47.5056505Z |
| Installer Linux orchestration | 144892872161 | 07:25:47.5331440Z |
| Installer Linux application | 144906656510 | 07:56:55.8787768Z |

Native has no checkout yet. Quality checkout log reads and remaining
installer checkout log reads were not obtained in this bounded window.
REST run records bind all five runs to the requested head. Cloud, driver,
native and installer records also returned the assigned base/head PR
projection. REST projections are mutable metadata, not the original event
payload. This is verified merge-object and retrieved-checkout evidence,
not an all-job original-event-payload claim.

### Five assigned workflow states

All five runs are attempt 1, event `pull_request`, created
`2026-12-04T07:25:36Z`, and report head
`5b19352cfdbf40656e617a0cd7e5fe498fa4474d`.

| Workflow | Run ID | Last retrieved run status / conclusion | API updated_at (UTC) |
| --- | --- | --- | --- |
| Cloud checks | 47289096889 | completed / success | 07:35:25Z |
| Toolchain driver checks | 47289096917 | completed / success | 07:26:06Z |
| Native runtime | 47289096974 | pending / null | 07:25:37Z |
| Application quality | 47289096891 | in_progress / null | 07:25:59Z |
| App installers | 47289097020 | queued / null | 07:56:43Z |

Run links are
`https://github.com/azurekiln2333/qflistudio-rust/actions/runs/<run ID>`.
A queued workflow can already have completed/running jobs; use the job
readbacks below rather than treating run-level queued as no execution.

Cloud's four jobs all completed successfully: policy `144892871179`, macOS
Python `144892871396`, Linux Python `144892871484`, Windows Python
`144892871612`. Driver bootstrap `144892866779` completed successfully.
Its log records 20 helper tests and a full Rust library result of 32 passed,
0 failed, 0 ignored, 0 filtered out, bound to `sourceCommit`
`dfa8f7db44bfc1b4ae44d79d9bc9066a45e664b4`. The emitted result explicitly
retains `runtimeExecuted=false` and `deviceExecuted=false`.

Native job API returned `total_count: 0`, `jobs: []` again at the final
`08:03Z` readback. No native build/check success or failure is asserted.

Quality helper job `144893006666` succeeded at `07:26:12Z`.
Core-bound job `144893007043` remained in progress at step 11,
`Select exact-input OHOS assets for packaged-manifest tests`, started
`07:27:33Z`. Formatting, analysis and the full root suite are not recorded
as completed at this checkpoint. Step metadata alone is not a producer
selection or event-payload log receipt.

Latest successful installer job inventory was obtained at approximately
`08:01:02Z`; later failed transport reads do not change its conclusions:

| Job ID | Platform / check | Status / conclusion | Completed (UTC) |
| --- | --- | --- | --- |
| 144892871639 | Windows orchestration | completed / success | 07:26:10Z |
| 144892872133 | macOS orchestration | completed / success | 07:56:43Z |
| 144892872161 | Linux orchestration | completed / success | 07:26:00Z |
| 144906656510 | linux/x64 | completed / success | 08:00:24Z |
| 144906656636 | windows/x64 | completed / success | 08:00:48Z |
| 144906656614 | macos/arm64 | queued / null | Not completed |
| 144906656623 | macos/x64 | queued / null | Not completed |
| 144906656638 | ios/arm64 | queued / null | Not completed |
| 144906656624 | android/arm64-x64 | in_progress / null | Not completed |
| 144906656685 | ohos/arm64 | in_progress / null | Not completed |

Android and OHOS installer jobs were executing `Resolve compatible native
runtime`, started `07:57:21Z` and `07:58:11Z` respectively. No retrieved
job/step has a failure conclusion at this checkpoint. No old-head failure
was transferred to this head. Native, complete application quality, remaining
installers, compile-helper and device acceptance are not closed by these
partial successes. Repeated GitHub EOF responses are read failures, not
workflow failures. No monitoring continues after this frozen checkpoint.

## 2026-12-04T17:49Z bounded exact-head checkpoint: PR5 40a491e

### Scope and identity

Read-only GitHub metadata and job logs were inspected for the five PR5 Actions
runs whose `head_sha` is exactly
`40a491e5ac7571cceeaef668d45d947637d1d70b`. All five records are event
`pull_request`, attempt 1. PR API reports base `main` at
`a3540e61dbeae1032a50574fffcca47fcb857cf6`; PR #5 remains open and
`merged=false`. It reports merge SHA
`2be08ec814cace3638eec835a5e771b3f4571608`. The Git commit API confirms
ordered parents `[a3540e61dbeae1032a50574fffcca47fcb857cf6,
40a491e5ac7571cceeaef668d45d947637d1d70b]`. The driver checkout log says
`HEAD is now at 2be08ec Merge 40a491e5... into a3540e61...` at
`2026-12-04T17:12:03.4923964Z`; its result binds `sourceCommit` and
`driverSourceCommit` to that merge SHA.

The PR API lists 40 commits, first `4820cc9b50b466d8ab66759c8b1c4c1f97763d8d`
and last `40a491e5ac7571cceeaef668d45d947637d1d70b`. The caller authorized
those exact 20 commits through `40a491e5...`; the coordinator reported their
push to the existing PR5 branch. This note records the caller/coordinator
provided authorization and push fact, not an independent verification of the
push transport. This checkpoint used GitHub API/log reads only. No rerun,
cancellation, CI control, artifact download, local check, or Git write occurred.

### Five run/job states at final readback

| Workflow | Run (attempt) | Run status / conclusion | Retrieved job results |
| --- | --- | --- | --- |
| Toolchain driver checks | `47384245757` (1) | completed / success | Hosted parser bootstrap `145220224218` success |
| Cloud checks | `47384245795` (1) | API still `queued` / conclusion null | Policy `145220251073` success; Ubuntu `145220251687` success; Windows `145220251813` failure; macOS `145220251918` queued |
| Application quality | `47384245996` (1) | in progress / null | Helper contracts `145220224977` success; core-bound job `145220225671` in progress |
| App installers | `47384245937` (1) | API still `queued` / null | Windows orchestration `145220224834` success; Ubuntu orchestration `145220225253` success; macOS orchestration `145220225275` queued |
| Native runtime | `47384245700` (1) | API still `queued` / null | Shared Linux x64 MIR data `145220224382` success; Android arm64 `145222815690`, OHOS x64 `145222815753`, OHOS arm64 `145222815759`, Android x64 `145222815865` completed successfully; iOS arm64 `145222815868` queued |

A queued run can already have completed jobs, so the table preserves run-level
and job-level states separately. The available exact-head Cloud Windows failure
is concrete and reproduced by a second step in that same job; no other failure
was established in the retrieved five-run job inventory. Other runs/checks are
still pending or executing. No merge, release availability, or product/device
acceptance is claimed.

### First concrete failure and log evidence

Cloud run `47384245795`, Windows job `145220251813` (`Python contracts
(windows-2022)`) failed at `2026-12-04T17:28:12Z` in step 6, `Native helper,
bootstrap, provenance and package regressions`. The first failing test is
`test_android_toolchain_gate.BoundedDiagnosticsTests.test_real_logger_redacts_and_bounds_mocked_compiler_output`.
Log lines timestamped `17:28:12.2229590Z` through `17:28:12.2241238Z` show
`test_android_toolchain_gate.py:674`, assertion
`self.assertLessEqual(log.stat().st_size, gate.LOG_LIMIT + 65536)`, observed
`AssertionError: 2169488 not less than or equal to 2162688`, and
`Ran 419 tests ... FAILED (failures=1, skipped=8)`. Step 7, `Android
toolchain gate helper regressions`, independently reran that suite and showed
the same sole assertion failure: 36 tests, one failure. No cause is inferred.
The subsequent Android input step passed 28 tests; application helper discovery
passed 295 tests with one skip. The Python suite also discovered the new device
test. On Windows, its visible platform-specific skips include the POSIX
symlink fixture and Linux process/pipe/state fixtures; these are skips, not
executed cases. Its remaining discovered cases ran as part of the 419-test
suite, which failed overall. Windows JDK preparation and the Java vector step
were skipped by the workflow's Ubuntu-only condition, so Windows provides no
Java-vector execution evidence.

Cloud Ubuntu job `145220251687` completed successfully: the 419-test suite
reported `OK (skipped=3)`, then the Android gate suite and Android input suite
reported 36 and 28 tests. Its Java strict-fence vector step actually ran and
logged `Strict expectation JSON vectors: 10 accepted, 185 rejected; production
fence only, PackageManager execution unrun` at `17:17:54.0320984Z`. This is
production syntax-fence evidence only, not PackageManager behavior. The Cloud
policy job also succeeded. Windows test logs and the Ubuntu results are not a
substitute for the still-queued macOS Python job.

### Driver and committed-lock evidence

Successful driver run `47384245757`, job `145220224218`, checked out merge
`2be08ec814cace3638eec835a5e771b3f4571608`. Its Python driver-helper suite
reported 36 tests. The committed Rust lock report emitted
`status=committed_lock_tests_passed_not_release_gate`, `sourceCommit` and
`driverSourceCommit` equal to the merge SHA, `runId=47384245757`,
`runAttempt=1`, `committedCargoLockSha256=4a44fc41c89f4d3eeaf23e8d64571724e628f88a9ddec21c9bf532b4ff09c711`,
`committedCargoLockGitBlob=5e4ae9401105fb3d2f1756c70db34b3594202d29`,
and `committedCargoLockBytes=2862`. It reports 18 parser tests and 32 Rust
library tests; the Rust library log says 32 passed, zero failed or ignored.
`runtimeExecuted=false` and `deviceExecuted=false`. This does not establish
native runtime or device acceptance.

### Exact source identities

GitHub tree/blob and contents APIs identified the exact merge-tree inputs. SHA-256
values below were computed over bytes returned by the Contents API; Git blob
IDs are included where inspected. The unpublished C probe and identity source
files introduced after this PR head are not in this merge tree and are not
attributed to these runs.

| Source | Git blob / tree | SHA-256 | Bytes |
| --- | --- | --- | ---: |
| `.github/workflows/cloud-checks.yml` | `db05d63a62c230f214384f52f07248c68597d485` | `38d160ff35accf4d69ba70d7268a5e4580041455522d527d75f3e96de9bc31f7` | 23127 |
| `.github/workflows/toolchain-driver-checks.yml` | `fdcbbe2595ed1229c432d7d2409b1b8adcbb248e` | `90407a3fd095be301016c738cf27b09dcf9fffa31d00a319f9a917b0d3ce2d74` | 8524 |
| `scripts/android_toolchain_gate.py` | `d57b05ba4418bb6b7a29e5c7fe7008bd6c0c21e4` | `19a8258761f9f08b3963bc7af9214e633f1c44b66bc72fc78487b077161655f2` | 19582 |
| `scripts/test_android_toolchain_gate.py` | `8b0692fa6cb843bbf07f00e4a70e9681d04971b2` | `7709e766658560a7dc701a3aecee86f2b91310d4c8379bbcc8b0552162268972` | 40553 |
| `scripts/test_android_toolchain_device.py` | `e142745e1bedc070a807350b55f4a606e508fdb6` | `63b799840ee274f4bb77a87224eac245a807c3f0c3fba17030dc11e05538cdc9` | 57801 |
| `android/toolchain-probe/src/main/java/com/azurekiln/qfli/rust/toolchain/probe/StrictExpectationJson.java` | `7c673ff1a4eb92073a40b9e9cc3bab681e5d056e` | `5fe7cd6c2083e34ac3951bf3bebd3b45fe99f9a794ab7be62efbdb1c6a099620` | 6845 |
| `android/toolchain-probe/tests/java/com/azurekiln/qfli/rust/toolchain/probe/StrictExpectationJsonVectors.java` | `b7b4108fb588fb0604aa3ca227a76b6bd5923f25` | `9282d85aad9eb6a75aae1fa75fe8e18b73cf22aaa05657c467dfd2c5e0636fdd` | 6257 |
| `native/toolchain_driver/Cargo.lock` | `5e4ae9401105fb3d2f1756c70db34b3594202d29` | `4a44fc41c89f4d3eeaf23e8d64571724e628f88a9ddec21c9bf532b4ff09c711` | 2862 |

### Frozen checkpoint boundary

At the final metadata read, the Cloud run API remained queued despite its
completed Windows failure job; the macOS Cloud job remained queued. Quality's
core-bound job remained in progress. Installer macOS orchestration remained
queued. Native iOS remained queued while the other four listed jobs had
succeeded. These statuses are only this checkpoint's readback and must not be
projected as final run conclusions. Stop inspection here; coordinator owns any
later checkpoint, diagnosis, retry, or CI decision. Preserve this file as an
append-only evidence ledger.

### Run-state update before freeze (2026-12-04T18:21Z)

A final read-only job metadata refresh showed progress after the preceding
snapshot; earlier statuses above are retained as historical checkpoint values.
All five run IDs remain attempt 1 at the same exact head and PR base/head.
Driver remains completed/success (`47384245757`). Cloud run
`47384245795` is in progress: Windows failure `145220251813` persists and
macOS Python `145220251918` is now in progress. Quality run `47384245996`
remains in progress, with core-bound job `145220225671` running. Installer run
`47384245937` remains queued at run level; macOS orchestration
`145220225275` has now succeeded. Its platform matrix now includes diagnostic
candidate `145254805871` in progress, linux/x64 `145254806035` and
windows/x64 `145254806064` successful, Android `145254806120` and OHOS
`145254806262` in progress, and macOS/arm64 `145254806099`, iOS
`145254806163`, and macOS/x64 `145254806202` queued. Native run
`47384245700` is in progress: four platform jobs remain successful and iOS
`145222815868` is in progress. This refresh found no additional completed
failure; it does not establish final conclusions for pending jobs. PR API still
reports `merged=false`. Freeze here; coordinator owns any further inspection
or action.

### Cloud completion readback (2026-12-04T18:22Z)

A final run/job API read after the preceding snapshot shows Cloud run
`47384245795` completed with conclusion `failure` at `2026-12-04T18:22:30Z`.
All three Python contract jobs and policy job have finished: Ubuntu and macOS
succeeded, while Windows job `145220251813` failed as detailed above. The
Windows failure is the run's observed failing job; the successful macOS job
replaces its previously queued/in-progress state. Other four exact-head run
IDs and their pending job states remain as in the preceding metadata refresh.
No additional failure, merge, or product acceptance is inferred.

## 2026-12-04T19:12Z bounded exact-head refresh: PR5 40a491e

This is an append-only read-only refresh of the same five run IDs; every run
still reports attempt 1, `pull_request`, and exact head
`40a491e5ac7571cceeaef668d45d947637d1d70b`. PR #5 remains open and
unmerged. The merge object remains `2be08ec814cace3638eec835a5e771b3f4571608`
with ordered parents `[a3540e61dbeae1032a50574fffcca47fcb857cf6,
40a491e5ac7571cceeaef668d45d947637d1d70b]`.

| Workflow / run | Run status / conclusion | Current relevant jobs |
| --- | --- | --- |
| Toolchain driver checks `47384245757` | completed / success | `145220224218` success; this is same-head evidence only |
| Cloud checks `47384245795` | completed / failure | Policy `145220251073` success; Ubuntu `145220251687` success; Windows `145220251813` failure; macOS `145220251918` success |
| Native runtime `47384245700` | in progress / null | Shared job and four platform jobs succeeded; iOS `145222815868` in progress at step 9, `Build compiler, adapter and runtime package` |
| Application quality `47384245996` | in progress / null | Helper contracts `145220224977` success; core-bound `145220225671` in progress at step 11, `Select exact-input OHOS assets for packaged-manifest tests` |
| App installers `47384245937` | queued / null | Three orchestration jobs succeeded; diagnostic candidate `145254805871` in progress at step 10, `Resolve exact dual-ABI native producer`; Android `145254806120` and OHOS `145254806262` are in progress at step 15, `Resolve compatible native runtime`; Linux, Windows and macOS/x64 jobs succeeded; macOS/arm64 and iOS remain queued |

The candidate, quality, iOS, Android and OHOS jobs are still running. GitHub's
job-log endpoint returned “job ... is still in progress; logs will be available
when it is complete” for the candidate, quality and iOS job reads. No new
failure or failing stage/log line was available in this bounded refresh. The
previous exact-head Windows Cloud failure remains the only observed failure
and is already recorded above; no diagnosis or attribution to later source was
made. Historical success rows are not transferred to another head. No rerun,
cancellation, download, Git write, or CI control occurred. No merge or product
availability is claimed. Freeze this checkpoint; coordinator owns any later
read or action.

## 2026-12-04T20:01:34Z frozen recovery checkpoint: PR5 40a491e

### Conclusion and inspection boundary

Native run `47384245700`, attempt 1, is now **completed/success with all six
jobs successful**. Application quality run `47384245996` preserves its
attempt-1 failure and now has a separate **completed/success attempt 2**.
The retry actually executed formatting, analysis and the full root suite:
334 passed, 20 skipped, zero failed. This is not an all-tests-executed or
native/device acceptance claim.

Cloud run `47384245795`, attempt 1, remains **completed/failure** at the
published head. Installer run `47384245937`, attempt 1, is now
**completed/failure**: the separate toolchain diagnostic candidate failed
module SONAME validation, and ordinary macOS/arm64 packaging was cancelled
without acquiring a hosted runner. The candidate diagnostic artifact is
**FAILED DIAGNOSTICS ONLY**, not an accepted toolchain APK. No merge, release
availability, signer-set, Next-UID or target-device acceptance is established.

Reads in this recovery ran from `2026-12-04T19:56:01Z` through
`20:01:34Z`. Environment readback is `PI_PROVIDER=newapi`,
`PI_MODEL=gpt-6.1-sol`, `PI_REASONING_LEVEL=max`. The existing task record
is `in_progress`; no task or session pointer was changed. The worker used
read-only Git/text inventories and GitHub metadata/log endpoints only, and
appended only this owned ledger. No local check, dependency operation,
artifact download/extraction, Git write, CI control or watchdog interaction
occurred. Other owners' edits and the user's `icon/` were left untouched.
Transient EOF responses were retried as reads; they are not CI conclusions.

The ledger was already modified before this recovery. Its pre-append file
length was 38,930 bytes and SHA-256 was
`ebf8176e67b22c46385f11fbf82ec10928c9664310bfc03b36a9e1343f6559b3`.
All earlier checkpoints above remain historical evidence, not rewritten final
states. Freeze this bounded checkpoint; further inspection/publication and
workflow decisions belong to the coordinator.

### Exact published source and input identity

PR #5 API still reports `state=open`, `merged=false`, head
`40a491e5ac7571cceeaef668d45d947637d1d70b`, and base
`a3540e61dbeae1032a50574fffcca47fcb857cf6`. Read-only remote inventory at
`19:59:36Z` returned those same branch tips and merge ref
`2be08ec814cace3638eec835a5e771b3f4571608`. The Git commit API confirms
that merge's ordered parents are `[a3540e61dbeae1032a50574fffcca47fcb857cf6,
40a491e5ac7571cceeaef668d45d947637d1d70b]` and root tree is
`0ac771b7ffbd96179f842427f633ef5371e91bdd`. Read-only local Git object
inventory gives the exact head the same root tree.

Retrieved checkout logs independently bind the following jobs to that merge:

| Job / attempt | Full merge SHA log timestamp (UTC) |
| --- | --- |
| Quality `145220225671` / 1 | `2026-12-04T17:25:54.8990111Z` |
| Diagnostic candidate `145254805871` / 1 | `2026-12-04T18:06:41.4042627Z` |
| Quality retry `145322689792` / 2 | `2026-12-04T19:56:16.9861146Z` |

The candidate's runtime selector also emitted the verified ordered merge
parents, consumer run `47384245937` / attempt `1`, and producer
`47384245700` / attempt `1` at `19:28:10.0303419Z`. Its exact runtime
input objects match the following read-only head inventory:

| Input | Git object at published head |
| --- | --- |
| `native` tree | `09d63399beda1f30e0273c5cf0669479e53d83be` |
| `scripts` tree | `684703a9cf8dc85b11ac251e471cee65f64d589b` |
| `.github/workflows/native-runtime.yml` blob | `a04f7cbe600c30e48a94fbeedcecc150d748ea57` |
| `.github/workflows/app-installers.yml` blob | `0c260c483b44d4c63c0932d5c0a58c9868307836` |
| `.github/workflows/app-quality.yml` blob | `c112553e51eb6f546c531e500bdcdcbb102bc623` |
| `tool/ci/app_build.py` blob | `d7b556f3dc1fc038ab9a003fe02660e905dccadd` |
| `tool/ci/app_quality.py` blob | `8176505770a183d20c3355e7b7fe42aa81d93c1b` |
| `tool/ci/toolchain_android.py` blob | `a353c8ab845b181b92144147f63140c7f26b9537` |
| `android/toolchain/prepare_inputs.py` blob | `40bf4e42b2c78823cf52bcf60e1ac95d104b9ffc` |
| `scripts/toolchain_driver_build.py` blob | `a05cc0c41735d8f525db8c8b143dd95bb18c9faa` |

Both quality attempts and the candidate log bind Core to
`97cad7ed134f6f9f3f1dae00a1a4a51586b4a524` and SDK contract to
`flutter-oh-3.41.10-ohos-1.0.1@adaf911c35c9136a7d18fc424d714c9ec7724e60`.
The Windows fix `dae27c74178a3acc9a85bff415fd0dd35c3b5b4c`
(`fix(android): Canonicalize gate diagnostics`) is local and is not the
published run head. The shared local worktree advanced during these reads
from that commit to `0be0b0194d866c18200c35116ba2749e82af3532`.
Neither local revision receives validation credit from the published runs.
Both origin fetch and push URLs remain GitHub-only:
`https://github.com/azurekiln2333/qflistudio-rust.git`.

### Run-level outcomes, with quality attempts kept separate

All rows below are event `pull_request`, exact head `40a491e5...`, and use
`https://github.com/azurekiln2333/qflistudio-rust/actions/runs/<run ID>`.
Dates in the timestamp columns are `2026-12-04` UTC.

| Workflow | Run | Attempt | Final status / conclusion | API updated_at |
| --- | --- | ---: | --- | --- |
| Toolchain driver checks | `47384245757` | 1 | completed / success | `17:12:20Z` |
| Cloud checks | `47384245795` | 1 | completed / failure | `18:22:30Z` |
| Native runtime | `47384245700` | 1 | completed / success | `19:27:55Z` |
| Application quality, original | `47384245996` | 1 | completed / failure | `19:27:27Z` |
| App installers | `47384245937` | 1 | completed / failure | `19:54:28Z` |
| Application quality, failed-job retry | `47384245996` | 2 | completed / success | `19:59:36Z` |

The attempt-specific quality endpoints, not only the latest run record,
establish the separate original failure and retry success. Driver job
`145220224218` remains successful at `17:12:20Z`; its previously recorded
committed-lock/parser evidence is unchanged and does not establish device
execution.

### Native producer completion and selected archive identities

Native job API returned exactly six jobs, all attempt 1, all
`completed/success`:

| Job ID | Job | Completed (UTC) |
| --- | --- | --- |
| `145220224382` | Shared Linux x64 MIR data | `17:15:18Z` |
| `145222815690` | android-arm64 | `17:44:34Z` |
| `145222815753` | ohos-x64 | `17:46:38Z` |
| `145222815759` | ohos-arm64 | `17:48:51Z` |
| `145222815865` | android-x64 | `17:48:00Z` |
| `145222815868` | ios-arm64 | `19:27:54Z` |

The candidate selected the two Android archive IDs below from producer
`47384245700` / attempt 1. Quality retry download logs name that same
producer and the two OHOS archive IDs at `19:57:47.7224391Z` through
`19:57:47.7226384Z`; both downloaded digest log lines match the API values.
All four artifact API records report this exact head and `expired=false`.
These are archive metadata/checksum receipts, not locally downloaded bytes.

| Producer artifact | ID | Archive bytes | SHA-256 |
| --- | --- | ---: | --- |
| `native-runtime-android-arm64` | `15868994324` | 128597947 | `7bffdbfa4759247f14a8ce2d8d6fbcc3eccc5d9dadad7b7c0ad9072202c021ec` |
| `native-runtime-android-x64` | `15869621637` | 128616417 | `fd074734eb96a40262c6e3f554760503e1d6a6770d339babbe155c2f2cdde024` |
| `native-runtime-ohos-arm64` | `15869034771` | 86394343 | `18d2202e429f045b3aeacdefcb425070b8c7b1802d9d182821cb8d6657d238d9` |
| `native-runtime-ohos-x64` | `15870276011` | 86147185 | `788d252d3874f1462307c3845460e3af6b8528440be4d1b76abd326466e07f43` |

### Quality attempt 1: producer timeout, not executed Dart checks

Original core-bound job `145220225671` ran from `17:25:47Z` to
`19:27:26Z` and failed. Step 11 selected no producer before its 120-minute
bound: `19:27:19.7758562Z` logs `Timed out after 120 minutes waiting for
matching runtime producer`, followed by `Stage quality-resolve-assets
failed` and `RuntimeError: Timed out waiting for matching exact-input native
runtime producer`. The producer's eventual successful run update is
`19:27:55Z`, after this timeout. The original job was not retroactively
successful when that producer completed.

Steps 12-14 (download, asset installation, dependency/provenance preparation)
were skipped. The format/analyze/test wrapper steps did execute and have
failure conclusions, but each stopped at the preparation guard:
`Quality prepare did not complete; no check may pass`. Concrete guard log
errors are at `19:27:19.9156971Z` (format), `19:27:20.0447774Z`
(analyze), and `19:27:20.1729781Z` (test). Actual Dart formatting, Flutter
analysis and Flutter root tests did **not** run in attempt 1. Finalization
also failed because required stages had not completed. Original helper job
`145220224977` had already succeeded at `17:20:16Z`.

### Quality attempt 2: actual formatting, analysis and full root suite

The coordinator-owned failed-job retry became run attempt 2 at
`19:56:07Z`. Core-bound job `145322689792` started at `19:56:13Z`
and completed successfully at `19:59:35Z`; the run completed successfully at
`19:59:36Z`. The attempt-2 jobs API also exposes helper job `145322692438`
as successful with the original helper timestamps `17:20:09Z` through
`17:20:16Z`. Those retained timestamps are not evidence of a second helper
execution.

| Retry stage | Actual result | Completed (UTC) |
| --- | --- | --- |
| Select exact-input OHOS assets | success | `19:57:47Z` |
| Download both selected OHOS archives | success | `19:57:50Z` |
| Verify full producer payloads and install asset bytes | success | `19:57:54Z` |
| Restore dependencies and bind quality input provenance | success | `19:58:05Z` |
| Dart formatting | success; 46 files, 0 changed | `19:58:06Z` |
| Flutter analysis | success; no issues found | `19:58:24Z` |
| Entire root test directory | success; 334 passed, 20 skipped, 0 failed | `19:59:28Z` |
| Finalize quality outcomes | success | `19:59:29Z` |
| Upload quality reports | success | `19:59:30Z` |

Actual command/output log receipts are:

- `19:58:05.6913875Z`: `dart format --output=none --set-exit-if-changed lib
  test integration_test`; `19:58:05.9571596Z` reports `Formatted 46 files
  (0 changed)`.
- `19:58:06.7494477Z`: `flutter analyze --no-pub`;
  `19:58:24.6175884Z` reports `No issues found!`.
- `19:58:25.4276877Z`: `flutter test --no-pub --machine test`;
  `19:59:28.3997952Z` reports `{"success":true,"type":"done"}`.
- The structured root summary at `19:59:28.4028833Z` records
  `completed=354`, `passed=334`, `skipped=20`, `failed=0`, `errors=[]`,
  `frameworkExceptions=[]`, `missingSuiteFiles=[]`, `protocolDone=true`,
  and `scope=full_root_test_directory`. Skipped cases remain skipped; the
  visible eight real native rustc/Miri-session cases explicitly state that a
  matching native library/sysroot is unavailable. This quality success is
  not Android/OHOS runtime or device execution evidence.

Quality report artifacts have the same name `application-quality-linux-x64`
but different immutable IDs and byte identities. Both remain on GitHub and
report `expired=false`; upload logs bind each one to its own job/attempt:

| Quality attempt | Artifact ID | Archive bytes | SHA-256 | Meaning |
| --- | --- | ---: | --- | --- |
| 1 | `15879159707` | 78302 | `80589b8ceac4f9288c3755b3df55f3fdfabbc7dbd6d5a73ffb2b47b9a799b2f3` | Failed preparation/guard reports only |
| 2 | `15883580934` | 332982 | `69afb779f002db0f4aaa858339d7c8f0aa7fdb9fd9e2f43772330aed1689dae9` | Successful hosted quality reports, not app packages |

### Candidate failure and diagnostics-only artifact

Installer diagnostic candidate job `145254805871`, attempt 1, completed
with failure at `19:31:03Z`. It selected the exact producer above, then ran
the Android driver build with NDK `27.0.12077973` and Rust toolchain
`1.98.1-x86_64-unknown-linux-gnu`. Its log shows two driver release builds
finishing successfully, in `3.90s` and `3.68s`, at
`19:30:59.9390346Z` and `19:30:59.9393057Z`. These compile receipts do not
establish execution of either PIE on Android.

Step 17, `Build and statically audit unsigned diagnostic candidate`, then
failed at `19:30:59Z`. The concrete module-preparation traceback is:
`prepare_inputs.py:592 prepare` -> `:441 verify_native` -> `:267 verify_elf`,
where `require(observed["soname"] in (None, path.name), "ELF SONAME differs
from its installed basename")` raised at `19:30:59.9414859Z`.
`module-prepare.log` and then `candidate-build.log` are named as the failed
stage logs. The successful-producer/static-audit APK binding step 19 was
skipped. The retrieved traceback does not name the offending binary or its
observed SONAME; that identity requires the owner's hosted input/report
inspection. No accepted toolchain APK or completed APK audit is recorded.

The always-run diagnostics collection/upload succeeded after this build
failure. API metadata and upload logs independently agree:

- Name: `qfli-toolchain-rust-android-diagnostic`.
- Artifact ID: `15882290149`, run `47384245937`, attempt 1, exact head
  `40a491e5ac7571cceeaef668d45d947637d1d70b`.
- Archive bytes: `194336`.
- SHA-256: `82cceea61c6fdbdad2f16e584827cd336f76c01ae7351a3cf5dd752a151ac9c7`.
- Created/updated `2026-12-04T19:31:00Z`; expires
  `2026-12-18T19:31:00Z`; `expired=false`.
- Upload log at `19:31:00.5305327Z` reports that digest and at
  `19:31:00.8657777Z` reports that ID and size. The prior collection
  environment records `CANDIDATE_JOB_STATUS=failure`.

**FAILED DIAGNOSTICS ONLY**: artifact upload success is not candidate build
success, accepted APK bytes, release promotion, signing, PackageManager,
Next-UID or device acceptance. The run's 13-artifact inventory includes this
diagnostic artifact but no artifact named `qfli-toolchain-rust-android`.
The ordinary editor Android installer artifact is a different product and
cannot satisfy that missing toolchain acceptance.

### Remaining original-head Cloud and installer outcomes

Cloud job inventory is unchanged: policy `145220251073`, Ubuntu
`145220251687`, and macOS `145220251918` succeeded; Windows
`145220251813` failed. Its original log was re-read and still records
`test_real_logger_redacts_and_bounds_mocked_compiler_output`, assertion
`2169488 not less than or equal to 2162688` at
`17:28:12.2240237Z`, 419 tests with one failure/eight skips, and the
separate 36-test gate suite with the same failure. The unpublished
`dae27c7...` correction does not change that exact-head result.

Installer attempt 1 returned all 11 jobs terminal:

| Job ID | Job | Conclusion | Completed (UTC) |
| --- | --- | --- | --- |
| `145220224834` | Windows orchestration | success | `17:18:51Z` |
| `145220225253` | Ubuntu orchestration | success | `17:28:30Z` |
| `145220225275` | macOS orchestration | success | `18:05:59Z` |
| `145254805871` | Android toolchain diagnostic candidate | failure | `19:31:03Z` |
| `145254806035` | linux/x64 | success | `18:09:54Z` |
| `145254806064` | windows/x64 | success | `18:10:46Z` |
| `145254806099` | macos/arm64 | cancelled | `19:54:27Z` |
| `145254806120` | android/arm64-x64 | success | `19:35:32Z` |
| `145254806163` | ios/arm64 | success | `19:40:05Z` |
| `145254806202` | macos/x64 | success | `19:06:52Z` |
| `145254806262` | ohos/arm64 | success | `19:32:44Z` |

The macOS/arm64 job metadata has `labels=[macos-26]`, `runner_id=0`,
empty `runner_name`, and `steps=[]`. Its check annotation says:
`The job was not acquired by Runner of type hosted even after multiple
attempts`, with notices about macOS arm64 capacity constraints. Its job-log
read returned HTTP 404 `BlobNotFound`. This is a runner-acquisition failure,
not an observed source compilation failure or a successful packaging check.
No cancellation actor is inferred. Successful ordinary platform packaging
jobs do not establish production signing or device installation and do not
repair the separate toolchain candidate failure.

All results above remain scoped to published head `40a491e5...` and verified
merge `2be08ec8...`. The coordinator's quality retry is the only new attempt
recorded here. No other retry, cleanup, CI action, Git operation that writes
state, task-pointer change or watchdog interaction was performed by this
worker. Inspection stops at this checkpoint.

## 2026-12-05T05:44:42Z exact-head outcomes: PR5 0be0b01 and quality retry

### Current conclusion and correction to earlier recommendation

At exact published head `0be0b0194d866c18200c35116ba2749e82af3532`, Driver,
Cloud and Native runs succeeded. Native has all six jobs successful. Quality
run `47430347944` retains a failed attempt 1 and now has a successful
failed-job rerun, attempt 2. Actual formatting, analysis and the complete root
suite ran in attempt 2: 46 formatted files with zero changes, no analysis
issues, and 334 tests passed / 20 skipped / zero failed.

**The earlier P2 recommendation to rerun the failed quality job once is now
superseded by the observed coordinator-owned attempt-2 success. No further
quality rerun is recommended for this head.** Attempt 1 remains failed
producer-wait history; it is not relabeled as executed or passing Dart checks.
This worker did not request, initiate or control either attempt.

**Installer remains blocked by the selected producer's native SONAME/basename
mismatch.** Installer run `47430347923`, candidate job `145408529600`, failed
module input verification after both Android driver release builds succeeded.
Native workflow success and quality retry success do not repair that producer
payload mismatch. This is a separate source/payload blocker, not another
quality producer-order timeout. No accepted toolchain APK, signing, Next-UID,
device execution, promotion, availability or merge acceptance is established.

### Scope and immutable source binding

This append used GitHub run/job/attempt/artifact metadata and plain-text job
logs only. Reads ran from `2026-12-05T05:43:00Z` through `05:44:42Z`.
No artifact archive was downloaded, no local build/test/analyzer/formatter or
other executable validation ran, and no Git write, CI control, task-pointer
change, other-file edit or watchdog `w6C:p6/t2` interaction occurred.

The existing ledger was 55,153 bytes / 933 lines, SHA-256
`7c9f36e1108256cf0133ea2dd79e9dc5361190f304940c8845910b6ec0c523c9`.
Earlier sections remain unchanged and scoped to their recorded heads/attempts.

All five run records are event `pull_request` and exact head
`0be0b0194d866c18200c35116ba2749e82af3532`. Their initial runs were created
`2026-12-04T21:37:01Z`. The actual merge checkout is
`740fd684594753947c517caf0e05ee2bcb5453dd`. GitHub's Git commit API confirms
ordered parents `[a3540e61dbeae1032a50574fffcca47fcb857cf6,
0be0b0194d866c18200c35116ba2749e82af3532]` and tree
`cb8932895ed6d5b14c5e2abdc98bc0f1e15b587b`.

Retrieved checkout logs bind Driver job `145381668494`, Cloud Windows job
`145381669051`, candidate job `145408529600`, both Android native jobs,
and both quality attempts to that merge. Candidate's emitted selection at
`2026-12-05T00:02:46.3854154Z` binds producer `47430347913` / attempt 1
to consumer `47430347923` / attempt 1 and verifies the same ordered merge
parents. It records exact runtime input objects: native tree
`09d63399beda1f30e0273c5cf0669479e53d83be`, scripts tree
`cab2117ac442a6a61bdcb552be6de54e46ecdb70`, and native workflow blob
`a04f7cbe600c30e48a94fbeedcecc150d748ea57`. These are input identities,
not evidence for uncommitted or later source.

### Run outcomes, including both quality attempts

Run links use
`https://github.com/azurekiln2333/qflistudio-rust/actions/runs/<run ID>`.
The timestamp column is API `updated_at`, not an inferred test finish time.

| Workflow | Run | Attempt | Status / conclusion | API updated_at (UTC) |
| --- | --- | ---: | --- | --- |
| Toolchain driver checks | `47430347921` | 1 | completed / success | `2026-12-04T21:39:15Z` |
| Cloud checks | `47430347991` | 1 | completed / success | `2026-12-04T22:46:17Z` |
| Native runtime | `47430347913` | 1 | completed / success | `2026-12-05T00:02:41Z` |
| Application quality, original | `47430347944` | 1 | completed / failure | `2026-12-04T23:38:54Z` |
| App installers | `47430347923` | 1 | completed / failure | `2026-12-05T00:13:57Z` |
| Application quality, failed-job rerun | `47430347944` | 2 | completed / success | `2026-12-05T05:38:26Z` |

Attempt-specific endpoints independently preserve quality's two conclusions;
the latest run record alone no longer describes attempt 1. Final job completion
and run update can differ by a second: retry job `145563152736` completed
`05:38:25Z`, while the attempt-specific run endpoint reports `05:38:26Z`.

### Driver and Cloud successes at this head

Driver job `145381668494` succeeded at `2026-12-04T21:39:14Z`. Its log
reports 36 Python driver-helper tests, 18 discovered parser tests and a full
Rust library result of 32 passed, zero failed/ignored/filtered out. The emitted
receipt is `committed_lock_tests_passed_not_release_gate`, source and driver
source both equal merge `740fd684...`, run `47430347921`, attempt 1.
Committed lock SHA-256 remains
`4a44fc41c89f4d3eeaf23e8d64571724e628f88a9ddec21c9bf532b4ff09c711`.
The receipt explicitly retains `runtimeExecuted=false` and
`deviceExecuted=false`.

Cloud returned four successful jobs:

| Job ID | Job | Completed (UTC) |
| --- | --- | --- |
| `145381668678` | Python contracts (ubuntu-24.04) | `2026-12-04T21:38:32Z` |
| `145381669051` | Python contracts (windows-2022) | `2026-12-04T21:38:53Z` |
| `145381669094` | Source, workflow and portability policy | `2026-12-04T21:38:01Z` |
| `145381669166` | Python contracts (macos-15-intel) | `2026-12-04T22:46:17Z` |

Windows logs specifically show
`test_real_logger_redacts_and_bounds_mocked_compiler_output ... ok` in both
full discovery and the focused gate suite. Full discovery reports 422 tests,
`OK (skipped=8)`; focused gate/input suites report 39 and 28 tests. This
head includes the committed gate-log fix; the prior `40a491e...` Windows
failure remains historical and is not overwritten by this head's success.
Cloud helper success is not SDK acquisition or target-device acceptance.

### Native producer: all six jobs successful

All rows are run `47430347913`, attempt 1, conclusion `success`:

| Job ID | Job | Completed (UTC) |
| --- | --- | --- |
| `145381668840` | Shared Linux x64 MIR data | `2026-12-04T21:41:26Z` |
| `145384117797` | android-arm64 | `2026-12-04T21:58:21Z` |
| `145384117834` | android-x64 | `2026-12-04T22:00:52Z` |
| `145384117905` | ohos-arm64 | `2026-12-04T22:01:53Z` |
| `145384117795` | ohos-x64 | `2026-12-04T22:04:10Z` |
| `145384117702` | ios-arm64 | `2026-12-05T00:02:40Z` |

The final iOS job was created `2026-12-04T21:41:26Z` and did not start
until `22:52:23Z`; its compiler/adapter/package build finished `23:59:55Z`.
The run became successful at `2026-12-05T00:02:41Z`, approximately
23 minutes 55 seconds after quality's original asset-selection timeout.
This establishes producer ordering/scheduling, not a specific runner outage.

Selected artifact metadata, all from this producer/head and `expired=false`:

| Artifact | ID | Archive bytes | SHA-256 |
| --- | --- | ---: | --- |
| `native-runtime-android-arm64` | `15894725493` | 128600341 | `8a1e792ac40b9093e34d4f405ec4478ade87340f4bc66b80574962f01678a445` |
| `native-runtime-android-x64` | `15894357209` | 128616695 | `e0170b472fce0ef59d8b91539f0c0cd6aab259a3d1da174fcc9fe51f045d9faa` |
| `native-runtime-ohos-arm64` | `15895030889` | 86394943 | `242f5e76a5170c5561b47f22352e479e2da2c3ba276115a2957192f4ff8d44b5` |
| `native-runtime-ohos-x64` | `15894242946` | 86149674 | `32009786688bf23a54cba7b8fdf9c63b9fe2012003d15c6095ced4b46dbe4f93` |

### Quality attempt 1: timeout and preparation guards

Original core-bound job `145381668767` ran from
`2026-12-04T21:37:20Z` to `23:38:53Z`, failure. Its first ten steps
succeeded. At `21:38:46.4585657Z`, the selector logged matching producer
`47430347913` queued; at `21:39:16.7723894Z`, that same producer was
in progress. At `23:38:46.4207301Z`, it logged `Timed out after 120
minutes waiting for matching runtime producer`, followed by
`RuntimeError: Timed out waiting for matching exact-input native runtime
producer`. No source-parent, input-object or artifact mismatch is shown as
the cause of this quality failure.

Steps 12-14 were skipped. Format/analyze/test wrappers subsequently failed
the guard `Quality prepare did not complete; no check may pass`, at
`23:38:46.5659984Z`, `23:38:46.7042910Z`, and `23:38:46.8373377Z`.
Actual Dart format, Flutter analysis and full-root Flutter tests did not run
in attempt 1. Finalization failed because required stages were incomplete.
Helper job `145381669128` independently succeeded at `21:38:11Z`.

The original recommendation was a single failed-job retry after the matching
producer completed, not changing exact-input rules or declaring these guards
passing checks. That retry has now occurred successfully as recorded below;
it is no longer an outstanding coordinator action.

### Quality attempt 2: actual formatting, analysis and full-root results

Attempt 2 started `2026-12-05T05:35:09Z`. Core-bound job
`145563152736` started `05:35:14Z` and completed successfully at
`05:38:25Z`. Its full checkout SHA is logged at `05:35:23.2627194Z`
as `740fd684594753947c517caf0e05ee2bcb5453dd`.

The attempt-2 jobs API also exposes helper `145563154100` as successful,
with retained original start/completion timestamps
`2026-12-04T21:37:55Z` / `21:38:11Z`. Those timestamps do not establish
another execution of the already-successful helper.

| Retry stage | Conclusion / actual result | Completed (2026-12-05 UTC) |
| --- | --- | --- |
| Select exact-input OHOS assets | success | `05:36:53Z` |
| Download selected OHOS archives | success | `05:36:59Z` |
| Verify full producer payloads and install asset bytes | success | `05:37:04Z` |
| Restore dependencies and bind quality input provenance | success | `05:37:12Z` |
| Dart formatting | success; 46 files, zero changes | `05:37:13Z` |
| Flutter analysis | success; no issues found | `05:37:29Z` |
| Entire root test directory | success; 334 passed, 20 skipped, zero failed | `05:38:19Z` |
| Finalize quality outcomes | success | `05:38:19Z` |
| Upload quality reports | success | `05:38:21Z` |

Download logs explicitly name producer `47430347913` and OHOS artifact IDs
`15895030889,15894242946` at `05:36:53.6982088Z` through
`05:36:53.6984247Z`. Both runner-side downloaded digests match the metadata
table above. No artifact was downloaded by this worker.

Actual command and output receipts:

- `05:37:13.0785897Z`: `dart format --output=none --set-exit-if-changed lib
  test integration_test`; `05:37:13.3438492Z`: `Formatted 46 files
  (0 changed) in 0.21 seconds`.
- `05:37:13.7435166Z`: `flutter analyze --no-pub`;
  `05:37:29.2993996Z`: `No issues found! (ran in 15.3s)`.
- `05:37:29.7026737Z`: `flutter test --no-pub --machine test`;
  `05:38:18.9640185Z`: `{"success":true,"type":"done"}`.
- Structured summary at `05:38:18.9661739Z`: `completed=354`, `passed=334`,
  `skipped=20`, `failed=0`, `errors=[]`, `frameworkExceptions=[]`,
  `missingSuiteFiles=[]`, `unfinishedTestIds=[]`, `protocolDone=true`,
  `scope=full_root_test_directory`, `success=true`. Twenty skipped cases
  remain skipped; this is not an all-cases-executed or target-device result.

The two quality report artifacts share the name `application-quality-linux-x64`
but retain distinct IDs/digests and their own upload-job/attempt provenance:

| Attempt | Artifact ID | Archive bytes | SHA-256 | Meaning |
| --- | --- | ---: | --- | --- |
| 1 | `15901557595` | 78223 | `23c5216c5fe7c89965827268de29457ac493bb7070bb11188555ec89d599cd23` | Failed preparation/guard diagnostics |
| 2 | `15917991256` | 333133 | `e250ce04f1000c2b683875c1ce10e0e086edbe8c773af9c868d8bdb0bcae0756` | Successful hosted quality reports, not installer packages |

### Installer: exact candidate failure, producer SONAME still blocked

The exact failed job is **`145408529600`**, not a guessed `145381...` ID.
It started `2026-12-04T22:26:29Z`, completed `2026-12-05T00:05:44Z`,
run `47430347923`, attempt 1, failure. Its source checkout is the verified
merge above. Producer selection succeeded at `00:02:46Z`, and it downloaded
the two selected original Android archives by `00:02:56Z`. SDK/Core/Android
packages/Gradle/Rust preparation steps all succeeded.

Step 17, `Build and statically audit unsigned diagnostic candidate`, failed
at `2026-12-05T00:05:38Z`. Before failure, the real driver build using
NDK `27.0.12077973` and Rust `1.98.1-x86_64-unknown-linux-gnu` logged two
successful release builds: `3.93s` at `00:05:38.7549126Z` and `3.70s`
at `00:05:38.7552094Z`. These are compile receipts, not Android execution.

The traceback then reaches `android/toolchain/prepare_inputs.py:592 prepare`
-> `:441 verify_native` -> `:267 verify_elf`, with the unchanged predicate
`observed["soname"] in (None, path.name)`. The concrete exception at
`00:05:38.7573755Z` is `RuntimeError: ELF SONAME differs from its
installed basename`. `module-prepare.log` and `candidate-build.log` identify
the failed stages. APK binding step 19 was skipped. No accepted toolchain APK
or completed APK audit is recorded.

The two Android producer job logs separately report versioned Cranelift
backend destinations: android-arm64 job `145384117797` at
`2026-12-04T21:57:16.8129195Z` reports
`runtime/lib/rustlib/aarch64-linux-android/codegen-backends/librustc_codegen_cranelift-1.98.1.so`;
android-x64 job `145384117834` at `21:59:44.1391441Z` reports the same
basename below `runtime/lib/rustlib/x86_64-linux-android/codegen-backends/`.
The candidate traceback does not print the offending relative file, ABI or
actual SONAME. The renamed backend is a source-diagnosis candidate, not an
observed filename/SONAME tuple in this log. Preserve the exact rejection and
resolve producer naming/SONAME through the owner's reviewed diagnostic/repair
work; do not weaken the predicate, patch selected bytes or blindly rerun this
unchanged candidate as an infrastructure retry.

Post-failure diagnostic upload succeeded, but remains **FAILED DIAGNOSTICS
ONLY**:

- Artifact `15902673546`, name `qfli-toolchain-rust-android-diagnostic`.
- Run `47430347923`, attempt 1, head `0be0b019...`.
- 194100 archive bytes; SHA-256
  `8182be9c5f1a218231384552dd781d14a802bccd678d08d324a1de0e3f8b736d`.
- Upload digest logged at `2026-12-05T00:05:40.1818350Z`; ID and size
  at `00:05:40.7128819Z`. Collection environment records
  `CANDIDATE_JOB_STATUS=failure`.
- API reports `expired=false`, created `2026-12-05T00:05:40Z`, expires
  `2026-12-19T00:05:39Z`. The 15-artifact run inventory contains this
  diagnostic artifact and no artifact named `qfli-toolchain-rust-android`.

All other ten installer jobs succeeded, including all seven ordinary editor
platform packages. They remain separate from the failed toolchain candidate:

| Job ID | Job | Conclusion | Completed (UTC) |
| --- | --- | --- | --- |
| `145381668162` | Ubuntu orchestration | success | `2026-12-04T21:37:24Z` |
| `145381668536` | macOS orchestration | success | `2026-12-04T22:26:25Z` |
| `145381668569` | Windows orchestration | success | `2026-12-04T21:37:53Z` |
| `145408529671` | linux/x64 | success | `2026-12-04T22:30:31Z` |
| `145408529694` | windows/x64 | success | `2026-12-04T22:30:00Z` |
| `145408529760` | macos/arm64 | success | `2026-12-04T22:50:29Z` |
| `145408529803` | macos/x64 | success | `2026-12-04T22:52:19Z` |
| `145408529745` | android/arm64-x64 | success | `2026-12-05T00:09:24Z` |
| `145408529773` | ios/arm64 | success | `2026-12-05T00:13:56Z` |
| `145408529890` | ohos/arm64 | success | `2026-12-05T00:08:01Z` |

**Current coordinator action:** retain successful quality attempt 2 and failed
attempt 1 as separate immutable evidence; no further quality rerun for this
head. Resolve the separate producer SONAME blocker before a new immutable
producer/candidate validation. Ordinary packaging, Driver, Cloud, Native and
Quality successes do not authorize signed/device/Next-UID availability claims.
This append records outcomes only and performs none of those actions.

