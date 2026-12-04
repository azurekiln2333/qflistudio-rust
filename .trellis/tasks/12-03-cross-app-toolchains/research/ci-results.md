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
