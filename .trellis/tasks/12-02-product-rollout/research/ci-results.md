# Rollout CI results

## Watcher contract — 2026-12-02

P2 is the sole rollout CI watcher. Packaging source is frozen. The coordinator
owns Git writes, publication and fix assignments. P2 reads GitHub metadata and
job logs only, never artifacts. P2 does not rerun/cancel workflows or edit
helpers/workflows without a new explicit fix assignment. Evidence is appended
here by exact source SHA. Pending or older-source results never establish a
passing current-source gate.

For each coordinator-announced SHA, record all four workflows, actual first
failing job/step/root error, downstream cascades, native queue state, seven
installer outcomes and real OHOS HAP/APP metadata from hosted logs. Record
specific failing helper tests and log lines when present. Keep signing/device
acceptance separate from build/package validation.

## SHA 6497a479794204562b55b063e6d60aa9f7414d52

### Initial metadata-only checkpoint

Before the coordinator's next exact-SHA publication notice, read-only metadata
shows PR #1 OPEN, branch `feat/product-rollout-20261202`, base `main`, and API
head `6497a479794204562b55b063e6d60aa9f7414d52`. This checkpoint is not validation
of the pending packaging/resolver source. No logs were read at this stage.
The API PR head is not the merge checkout stamped inside producer payloads.

Metadata commands:

```text
gh pr view 1 --repo azurekiln2333/qflistudio-rust --json number,state,url,headRefName,headRefOid,baseRefName,statusCheckRollup
gh run list --repo azurekiln2333/qflistudio-rust --branch feat/product-rollout-20261202 --limit 30 --json databaseId,workflowName,headSha,event,status,conclusion,createdAt,updatedAt
```

All four runs below were created at `2026-12-02T02:30:02Z` with event
`pull_request` and API headSha equal to this section's full SHA.

| Workflow | Run ID | Run metadata status | Conclusion / job detail |
| --- | --- | --- | --- |
| Cloud checks | 46795502007 | queued | No overall conclusion; Ubuntu and Windows Python jobs success, macOS and source policy queued |
| Application quality | 46795501931 | queued | No overall conclusion; core-bound job failure, helper job queued |
| App installers | 46795501818 | queued | No overall conclusion; three orchestration helper jobs success, target jobs unfinished |
| Native runtime | 46795502131 | pending | No job success established; older-source native run still active |

Run-level status and job rollup can differ while jobs complete or remain queued.
A failed job already prevents treating this SHA as green, even before the
workflow reports its final overall conclusion. Root cause is not inferred from
the job name; log triage awaits the coordinator's exact-SHA notice.

### Seven installer targets — metadata only

| Target | Job ID | Status | Conclusion |
| --- | --- | --- | --- |
| android/arm64-x64 | 143172636531 | queued | Not concluded |
| ios/arm64 | 143172636613 | queued | Not concluded |
| ohos/arm64 | 143172636579 | queued | Not concluded |
| linux/x64 | 143172636650 | queued | Not concluded |
| windows/x64 | 143172636671 | in_progress | Not concluded |
| macos/arm64 | 143172636530 | queued | Not concluded |
| macos/x64 | 143172636591 | queued | Not concluded |

OHOS actual generated HAP/APP paths, pack.info, product sizes/hashes, nested
HAP identity and package upload are not established at this checkpoint.

### Helper and quality job metadata

- App installers orchestration: Ubuntu job `143168507006`, Windows
  `143168507518`, macOS `143168507342` all report success. These results do not
  execute the uncommitted P2 paired-product regressions.
- Cloud checks Python contracts: Ubuntu `143168507679` and Windows
  `143168508005` report success; macOS `143168507913` queued.
- Quality helper contracts `143168507764` queued.
- Core-bound format, analysis and full root tests `143168507326` reports
  failure. First failing step/root error is uninspected, not classified yet.

### Older-source runs observed, not substituted

At API head `374cf8fc03c853e0b178e7727167d1f44df4aabe`, Native runtime run
`46787218982` remained `in_progress`. Its active state explains why a newer
ref-concurrency run may be pending; this metadata alone is not proof of a
particular runner-queue cause. Older Cloud checks run `46787219218` succeeded;
Application quality `46787218952` and App installers `46787218965` failed.
None is a result for the new packaging/resolver source.

## SHA 2f1a200290f25a5fc265931caf1084ea2d402fdf — watcher checkpoint

PR #1 remains OPEN on `feat/product-rollout-20261202`, targeting `main`. The
current exact branch head is `2f1a200290f25a5fc265931caf1084ea2d402fdf`.
All four latest PR runs were created at `2026-12-02T02:52:35Z` for this SHA.
The three earlier runs at `12747aa3b6cef1ba013529991e77eaf937828922` were
cancelled by the subsequent branch push. They are not acceptance evidence.

| Workflow | Run ID | Run status / conclusion at 02:58 UTC | Job evidence |
| --- | --- | --- | --- |
| Cloud checks | 46798338562 | queued / none | Windows Python contracts job `143177985469` success; Ubuntu `143177985385`, macOS `143177985419` and source policy `143177984854` queued |
| Application quality | 46798338632 | queued / none | Core-bound job `143177984809` and helper contracts `143177985242` queued |
| App installers | 46798338544 | queued / none | Ubuntu `143177985997`, Windows `143177985987` and macOS `143177985573` orchestration jobs queued; seven target jobs not yet scheduled |
| Native runtime | 46798338627 | pending / none | No jobs reported; no native build evidence |

`gh run view ... --log-failed` initially hit transient GitHub API EOF/connection
resets. Retried metadata queries succeeded. The three latest running/queued
workflow log requests returned “still in progress; logs will be available when
it is complete.” No failure or root cause is established for this SHA yet.

The older Native runtime run `46797429444` at source
`12747aa3b6cef1ba013529991e77eaf937828922` is still in progress. Its shared
Linux x64 MIR job `143177120402` is building pinned guest data; upload and
consumer jobs remain pending. This is not evidence for the latest SHA.

The latest failed job log is now available for Application quality run
`46798338632`, job `143177984809`. Its first failure is step 11,
`Select exact-input OHOS assets for packaged-manifest tests`, at
`2026-12-02T03:06:19Z`:

```text
RuntimeError: No unexpired exact-input OHOS asset archives for both root-test targets
```

The failed source lacks the pending P5 PR producer selector, so this source
cannot find exact-input assets from its own PR-native producer and retains the
known main-only selection. Steps 15–18 (`format`, `analyze`, `test` and
`finalize`) then fail closed with `Quality prepare did not complete; no check
may pass` and `Quality job did not complete all required stages`. These are
cascades. Flutter format, analysis and root tests did not execute. The separate
quality helper contracts job `143177985242` succeeded at `03:09:14Z`.

Cloud checks source-policy job `143177984854` succeeded at `03:06:51Z`.
Windows Python contracts `143177985469` succeeded at `02:55:22Z`; Ubuntu
`143177985385` and macOS `143177985419` remain queued. Cloud run overall remains
queued.

App installer orchestration jobs succeeded: macOS `143177985573` at `03:05:03Z`,
Windows `143177985987` at `03:06:21Z`, and Ubuntu `143177985997` at `03:08:22Z`.
The seven target jobs were then created. At the last observation, Windows
`143184816209` was in progress at pinned Flutter setup/build, with no package
result yet. Android `143184816091`, iOS `143184816131`, OHOS `143184816025`,
Linux `143184816141`, macOS ARM64 `143184816039`, and macOS x64 `143184816049`
were queued. No matrix root failure or HAP/APP result is available yet.

Latest Native runtime run `46798338627` remains pending with no jobs. Older
Native run `46797429444` at `12747aa3b6cef1ba013529991e77eaf937828922` has
finished its guest data job `143177120402` successfully. OHOS x64
`143181634138`, Android x64 `143181634237`, and Android arm64 `143181634274`
are building; iOS arm64 `143181634288` and OHOS arm64 `143181634291` remain
queued. This older run supplies no acceptance evidence for the latest SHA.

## SHA dc555bf7d70c122280d59e1db81d05c6552150c0 — docs-only superseding push

PR #1 remains OPEN and points to this exact branch SHA. Four new runs were
created at `2026-12-02T03:16:05Z`: Cloud checks `46801302660` queued, App
installers `46801302641` queued, Application quality `46801302736` queued, and
Native runtime `46801302657` pending. The quality metadata query at
`03:17 UTC` showed helper job `143188113152` and core-bound job
`143188113709` both queued, with no failure recorded. The previous source's
Cloud `46798338562`, installers `46798338544` and Native `46798338627` runs
were cancelled after this push. Its quality run `46798338632` had already
completed with the selector failure documented above.

This docs-only SHA does not include the pending stable selector. Keep this
entry to metadata and the first failure only. Defer repeated expected selector
failures, detailed installer matrix and package evidence review to the stable
selector+docs SHA. No artifacts, reruns, cancellations, local checks or Git
writes were performed by the watcher.

## SHA 39e4051159965a2c03bbf993279013ff20c2c2d3 — published resolver and docs

### Exact source and workflow checkpoint — 2026-12-02 04:11 UTC

All four PR runs were created at `2026-12-02T03:55:02Z`. Each run's API
`headSha` is exactly `39e4051159965a2c03bbf993279013ff20c2c2d3`.
The quality helper checkout log identifies the tested PR merge commit as
`2ed2ab2b8b45e405e12199f2c90398284c1a0e76`: this head merged into base main
`87179759f7ec9c0dfd958d5d318499d31d5f6f1f`. Keep branch-head and tested-merge
identities distinct when selecting native producer payloads.

| Workflow | Run ID | Status / conclusion | Current evidence |
| --- | --- | --- | --- |
| Cloud checks | 46806055708 | completed / failure | All three Python jobs fail at application helper imports; source-policy job fails at operational Python parsing |
| Application quality | 46806055761 | completed / failure | Quality helper import fails; core-bound bootstrap initialization fails on the same syntax error |
| App installers | 46806055630 | queued / none | Ubuntu and Windows orchestration jobs failed; macOS orchestration queued; seven target jobs not created |
| Native runtime | 46806055813 | pending / none | Zero jobs; no native result for this source |

### First root failure — source syntax, not a runner disconnect

The earliest observed failing step is Application quality run `46806055761`,
job `143204247527`, `Quality helper contracts (no core required)`, step 5
`Hermetic quality helper regressions`. The hosted log at
`2026-12-02T03:59:12.8706235Z` reports:

```text
File "tool/ci/app_build.py", line 531
    if not matched:
    ^^
IndentationError: expected an indented block after 'if' statement on line 530
```

The import chain is `test_app_quality.py:11` → `app_quality.py:26` →
`app_build.py:531`. The suite cannot import `test_app_quality`:
`Ran 1 test in 0.000s`, `FAILED (errors=1)`, exit code 1. This is a
source-level Python indentation failure. It is not the previous agent socket
disconnect and supplies no evidence of API rate limiting.

Initial `gh run view --job ... --log-failed` requests refused logs while the
parent workflows were still queued. Direct read-only job-log API requests
succeeded before workflow completion:

```text
gh api repos/azurekiln2333/qflistudio-rust/actions/jobs/143204247527/logs
gh api repos/azurekiln2333/qflistudio-rust/actions/jobs/143204247112/logs
```

Only hosted log text and metadata were read. No build artifacts were retrieved.
The first step failure was sent promptly to `w6C:p1` through Herdr, followed by
the confirmed root log and exact merge identity. Both sends returned
`type: agent_prompted`. Source repair remains with the source owner.

### Cloud checks — actual pass boundaries and blocked docs checks

| Job | Job ID | First failure | Evidence |
| --- | --- | --- | --- |
| Python contracts (macos-15-intel) | 143204247112 | Step 7, Application helper suites when committed | Same indentation error at 04:01:16Z; preceding native/helper step ran 291 tests, OK, skipped=3 |
| Python contracts (windows-2022) | 143204247183 | Step 7, Application helper suites when committed | Same indentation error at 04:03:53Z; preceding native/helper step ran 291 tests, OK, skipped=1 |
| Python contracts (ubuntu-24.04) | 143204246861 | Step 7, Application helper suites when committed | Same indentation error at 04:07:39Z; preceding native/helper step ran 291 tests, OK, skipped=3 |
| Source, workflow and portability policy | 143204247209 | Step 5, Parse committed operational Python without generating bytecode | `ast.parse` reaches app_build.py:531 and fails at 04:07:21.8922825Z |

The application helper discovery reports four import errors:
`test_app_build`, `test_app_quality`, `test_package_installer` and
`test_runtime_source`. These are imports blocked by one syntax defect, not
four independently executed regression failures. The macOS log reports
`Ran 8 tests`, `FAILED (errors=4)`.

Source-policy step 11, `Check controlled Chinese tooling, README parity, and
native-build guidance`, is **skipped** after step 5 fails. The published lint
and parity workflow therefore has no passing Chinese README/parity execution
at this SHA. Policy steps 6–10 are also skipped. Native helper passes do not
establish application, installer or documentation-policy acceptance.

### Core-bound quality failure and cascades

Job `143204247788` first fails at step 6,
`Initialize source-bound bootstrap report`, while running
`python tool/ci/app_build.py init --platform linux --arch x64 ...`.
The error at `2026-12-02T04:04:55.7097480Z` is the same indentation defect.
The resolver/exact-input selection and quality preparation are not reached.

Steps 15–18 (format, analyze, full root tests and finalize) also fail while
importing `app_build`, before the underlying Dart/Flutter checks execute.
They are cascades, not formatting/analyzer/root-test findings. Step 19,
`Upload quality reports, not application packages`, fails because no files
exist at `qflistudio-rust/build/app-quality/linux-x64/`. No successful quality
report, root-suite execution or exact-input resolver validation is established.

### Installer orchestration and all seven target outcomes

| Orchestration job | Job ID | Status / conclusion | First failing step |
| --- | --- | --- | --- |
| ubuntu-24.04 | 143204246728 | completed / failure | Step 4, Check helper syntax and regression contracts; at 04:02:59.5251555Z compilation reports app_build.py:531 / missing indented block after line 530 |
| windows-2022 | 143204247054 | completed / failure | Step 4, Check helper syntax and regression contracts; failed at 04:05:46Z; Windows root log not yet separately inspected |
| macos-15-intel | 143204247074 | queued / none | Not started |

The exact-SHA workflow defines the `application` matrix with
`needs: helper-checks`. At this checkpoint the API contains only the three
orchestration jobs. Do not invent target job IDs or describe unscheduled jobs
as successful or failed builds.

| Installer target | Actual target job ID | Outcome at checkpoint |
| --- | --- | --- |
| android/arm64-x64 | Not created | No APK build/package result |
| ios/arm64 | Not created | No IPA build/package result |
| ohos/arm64 | Not created | No HAP or APP build/package result |
| linux/x64 | Not created | No installer build/package result |
| windows/x64 | Not created | No installer build/package result |
| macos/arm64 | Not created | No installer build/package result |
| macos/x64 | Not created | No installer build/package result |

OHOS `assembleApp`, generated HAP/APP paths, `pack.info`, nested HAP identity,
sizes, hashes, package validation and upload have not run. No unsigned-package
or device/signing pass is claimed. Android release APK is likewise unexecuted.

### Native progress — current source versus older producer

Current-source Native runtime `46806055813` remains pending with zero jobs.
The older active Native run is `46797429444`, API head
`12747aa3b6cef1ba013529991e77eaf937828922`. Its progress is separate evidence,
not an accepted producer for the published merge:

| Older native job | Job ID | Status / conclusion |
| --- | --- | --- |
| Shared Linux x64 MIR data | 143177120402 | completed / success at 03:01:00Z |
| ohos-x64 | 143181634138 | completed / success at 03:17:52Z |
| android-x64 | 143181634237 | completed / success at 03:20:20Z |
| android-arm64 | 143181634274 | completed / success at 03:28:45Z |
| ohos-arm64 | 143181634291 | completed / success at 03:35:35Z |
| ios-arm64 | 143181634288 | in_progress at step 8, Build compiler, adapter and runtime package |

The intervening native runs at `8924a03`, `f00c1ad`, `dc555bf` and `2f1a200`
are cancelled. Older-source success is not substituted for the pending exact
source. This watcher made no source/Git writes, local checks, installations,
artifact downloads, workflow reruns or cancellations. Other edits and icon
sources remain outside watcher ownership.

### Updated checkpoint — 2026-12-02 04:15 UTC

App installers run `46806055630` has now completed **failure**, updated at
`2026-12-02T04:14:49Z`. All three orchestration jobs failed step 4 on the same
syntax error. The Windows root log confirms it at `04:05:46.1420609Z`;
the macOS root log confirms it at `04:14:45.4540560Z`.

GitHub reports one skipped application placeholder, job `143212344117`, named
literally `${{ matrix.platform }}/${{ matrix.arch }}`. The matrix never
expanded: all seven configured installers (Android, iOS, OHOS, Linux, Windows,
macOS ARM64 and macOS x64) are **not run** because `helper-checks` failed.
That single skipped placeholder is not seven executed installer jobs.
OHOS HAP and APP remain unbuilt, unvalidated and unuploaded.

Final observed four-run rollup for this exact SHA:

| Workflow | Run ID | Status / conclusion |
| --- | --- | --- |
| Cloud checks | 46806055708 | completed / failure |
| Application quality | 46806055761 | completed / failure |
| App installers | 46806055630 | completed / failure |
| Native runtime | 46806055813 | pending / none, zero jobs |

Older native `46797429444` still has only iOS ARM64 running at step 8; its
other five jobs remain successful. No current-source native acceptance is
established. Read-only `git status --short` also shows an in-progress
`tool/ci/app_build.py` change outside watcher ownership. It and the existing
runtime-source record and icon directory were preserved. The watcher edited
only this results file and performed no Git writes.

## SHA ef70033ff156c165a02e963eaf084b84ecab4e06 — indentation repair

### Initial checkpoint — 2026-12-02 04:29 UTC

All four PR runs were created at `2026-12-02T04:18:43Z` and identify exact
API head `ef70033ff156c165a02e963eaf084b84ecab4e06`.
The Windows and macOS checkout logs show PR merge `3455358` merging this
head into base main `87179759f7ec9c0dfd958d5d318499d31d5f6f1f`.
No result from the preceding SHA is substituted for this source.

| Workflow | Run ID | Status / conclusion | Evidence |
| --- | --- | --- | --- |
| Cloud checks | 46808938085 | queued / none | Windows and macOS Python contracts success; Ubuntu and policy queued |
| Application quality | 46808938145 | queued / none | Core-bound job active at exact-input selection; quality helper queued |
| App installers | 46808938162 | queued / none | Three orchestration jobs queued; seven target jobs not yet created |
| Native runtime | 46808938151 | pending / none | Zero jobs |

### Helper suites and README lint tracked separately

| Cloud job | Job ID | Hosted native/helper suite | Hosted application helper suite | Job outcome |
| --- | --- | --- | --- | --- |
| windows-2022 | 143213944280 | 291 tests, OK, skipped=1 | 209 tests, OK, skipped=1 | success at 04:23:53Z |
| macos-15-intel | 143213944666 | 291 tests, OK, skipped=3 | 209 tests, OK | success at 04:25:12Z |
| ubuntu-24.04 | 143213944684 | Not run yet | Not run yet | queued |

The Windows and macOS step 7 application helper suites, including
`test_runtime_source` regressions, now execute successfully. This confirms
the previous import blocker is absent in those hosted runs; it does not yet
establish a full workflow or installer pass.

Source-policy job `143213944937` is queued. Its Chinese README lint/parity
step has **no result yet**, separate from the two green helper jobs.
Quality helper job `143213945103` is also queued.

### Quality producer wait, installer targets and native state

Core-bound job `143213944961` passed bootstrap initialization, core identity,
core checkout and exact pinned Flutter-OH preparation (steps 1–10). Step 11,
`Select exact-input OHOS assets for packaged-manifest tests`, is in progress.
No source-selection failure or actual producer-consumption pass is established.
Dart format, Flutter analysis and the root test suite have not run yet.

Installer orchestration jobs `143213944690` (macOS), `143213945021` (Ubuntu)
and `143213945088` (Windows) are queued. All seven configured targets remain
uncreated: android/arm64-x64, ios/arm64, ohos/arm64, linux/x64, windows/x64,
macos/arm64 and macos/x64. No OHOS HAP/APP build, validation or upload has
executed at this checkpoint.

Exact-source Native runtime `46808938151` is pending with zero jobs.
The preceding exact-source native run `46806055813` is now cancelled.
Older native `46797429444` at head
`12747aa3b6cef1ba013529991e77eaf937828922` still has iOS ARM64 job
`143181634288` building at step 8, with the guest data and other four platform
jobs successful. These older-source results are not acceptance for this SHA.

The initial green helper evidence and four-run identities were delivered to
`w6C:p1` through Herdr (`type: agent_prompted`). Watcher scope remains CI
metadata/log reads and this file only: no local validation, build-artifact
retrieval, workflow rerun/cancel or Git writes.

### Next root failure — README lint, 2026-12-02 04:37 UTC

Cloud checks `46808938085` completed **failure**. Source-policy job
`143213944937` failed step 11, `Check controlled Chinese tooling, README
parity, and native-build guidance`, at `2026-12-02T04:37:15.9417447Z`.
The first root failure at this source is one hard Chinese prose violation:

```text
docs/README.zh-CN.md:32:4 synonym-rotation: 同义轮换：创建×1、新建×1 混用。定一个名字全篇用它，建议「创建」。 [新建]
→ docs/README.zh-CN.md: 1 处硬违规（baseline 0）
```

The log also reports `docs/README.zh-CN.md:46:4 vague-word` for `相关`.
That finding is advisory, not a second hard failure. Linter self-tests pass.
`docs/native-github-build.zh-CN.md` and `docs/README.zh-TW.md` each report
zero hard violations. The combined lint exits 1 after two findings, one hard.

The following README parity probe is printed in the shell command block,
but it **does not execute**: the preceding lint fails under Bash `-e`.
There is no parity pass at this SHA. Policy steps 5–10 now pass, including
Python parsing, shell/PowerShell syntax, workflow/action/runtime checks,
central release routing, actionlint and source visibility. Step 11 is the
new blocker, not the prior Python indentation defect.

Read-only root-log evidence:

```text
gh run view 46808938085 --repo azurekiln2333/qflistudio-rust --job 143213944937 --log-failed
```

The root location, hard/advisory distinction, skipped parity probe, all seven
new target IDs and native state were sent promptly to `w6C:p1` through Herdr.
The send returned `type: agent_prompted`; README repair remains with its owner.

### Helper green boundaries and four-run rollup — 2026-12-02 04:45 UTC

All three Cloud Python jobs are **success**, including both native/helper
and application helper suites. Ubuntu job `143213944684` completed at
`04:36:06Z`: native suite ran 291 tests, OK (skipped=3); application suite ran
209 tests, OK. Windows/macOS results are recorded above. Quality helper job
`143213945103` completed **success** at `04:34:42Z`.

Two attempts to read that separate quality-helper job's detailed log hit
`unexpected EOF` and a TLS handshake timeout. Its success is confirmed by
job metadata; no detailed test count is inferred. A native metadata request
also hit a TLS handshake timeout; its retry succeeded. These transport
failures do not establish API rate limiting or a failing CI job.

| Workflow | Run ID | Status / conclusion | Active boundary |
| --- | --- | --- | --- |
| Cloud checks | 46808938085 | completed / failure | README.zh-CN.md hard lint violation; three OS helper jobs success |
| Application quality | 46808938145 | in_progress / none | Core-bound 143213944961 still at exact-input selection step 11; helper success |
| App installers | 46808938162 | queued / none | All orchestration jobs success; all seven target jobs queued |
| Native runtime | 46808938151 | pending / none | Zero jobs, reconfirmed by successful retry |

### All seven installer targets — actual job identities

The three orchestration jobs are now **success**:
Ubuntu `143213945021` at `04:33:46Z`, macOS `143213944690` at `04:34:52Z`,
and Windows `143213945088` at `04:36:49Z`. Their success allowed the matrix
to expand. The latest target metadata was read at approximately `04:42 UTC`.

| Installer target | Job ID | Status / conclusion |
| --- | --- | --- |
| android/arm64-x64 | 143221291636 | queued / none |
| ios/arm64 | 143221291610 | queued / none |
| ohos/arm64 | 143221291589 | queued / none |
| linux/x64 | 143221291619 | queued / none |
| windows/x64 | 143221291670 | queued / none |
| macos/arm64 | 143221291638 | queued / none |
| macos/x64 | 143221291654 | queued / none |

No target installer build/package result exists yet. OHOS HAP/APP paths,
`assembleApp`, `pack.info`, nested HAP identity, sizes/hashes, package validation
and uploads are unexecuted. No signed or device-installation pass is claimed.

Exact-source native `46808938151` remains pending with zero jobs. Older native
`46797429444` still has iOS ARM64 `143181634288` building at step 8; its other
five jobs remain successful. That older-source progress does not satisfy the
current merge's producer selection or native acceptance. The watcher edited
only this record and performed no local validation, artifact retrieval,
workflow reruns/cancellations or Git writes.

## SHA 95ff532a17924d41f208eb340526cc9b6a5f2ef0 — stable resolver candidate

### Immutable source and producer identities

All four `pull_request` runs were created at `2026-12-02T04:57:01Z` for
API head `95ff532a17924d41f208eb340526cc9b6a5f2ef0`, PR #1, base main
`87179759f7ec9c0dfd958d5d318499d31d5f6f1f`.
Actual hosted Windows and policy checkout logs report full tested merge
`29cc070162f52b9fcc0b6afa70cff3f97428a0aa`. The PR API merge projection
independently agrees. The candidate head is not the payload's merge SHA.

| Workflow | Exact-source run ID |
| --- | --- |
| Cloud checks | 46813518815 |
| Application quality | 46813518790 |
| App installers | 46813518824 |
| Native runtime / current producer | 46813518795, attempt 1 |

The producer API confirms `event: pull_request`, workflow path
`.github/workflows/native-runtime.yml`, exact candidate head and exact base
above. It was pending with zero jobs at the latest read. Producer checkout,
package content and actual consumer selection are not inferred from metadata.
Only this stable candidate is monitored from this point forward.

### Milestone — README lint and parity pass, 2026-12-02 05:07 UTC

Cloud source-policy job `143229367673` completed **success**. Step 11,
`Check controlled Chinese tooling, README parity, and native-build guidance`,
actually executed all three commands successfully at `05:07:55Z`:

- Linter self-test: `selftest OK`.
- Native build guide and both Chinese READMEs: **zero hard violations**,
  baseline zero. The Simplified Chinese README retains only the advisory
  `docs/README.zh-CN.md:46:4 vague-word` finding for `相关`.
- README parity probe: seven sections in all three editions, all local link
  inventories `missing=[]`, matching numeric inventories, and
  **`drift findings: 0`**. Unlike the previous failed source, parity executed.

The hosted checkout in this same policy log confirms full merge
`29cc070162f52b9fcc0b6afa70cff3f97428a0aa`. This milestone was sent to
`w6C:p1` through Herdr; delivery returned `type: agent_prompted`.
No new root failure is established at this checkpoint.

### Helper milestone and remaining acceptance boundaries

Windows Cloud job `143229367328` completed **success**. Its hosted log reports
291 native/helper tests, OK (skipped=1), and 210 application helper tests,
OK (skipped=1). The application count is 210 at this candidate, not 209 from
its predecessor. Ubuntu Cloud job `143229367877` also reports **success** in
metadata; macOS `143229367597` remains queued at the latest read.

Separate quality-helper job `143229475747` completed **success**:
`Ran 101 tests in 1.677s`, `OK`, at `05:05:31Z`.
Core-bound quality `143229476019` is in progress, last observed at step 10,
`Prepare the exact pinned Flutter-OH tag and revision`. Exact-input producer
consumption, Dart formatting, Flutter analysis and the full root test suite
have not established a result yet.

Installer orchestration Windows `143229366048` completed **success** and
reports 210 tests, OK (skipped=1). Ubuntu `143229366468` also completed
**success**; macOS `143229366460` remains queued. The seven application targets
(Android, iOS, OHOS, Linux, Windows, macOS ARM64, macOS x64) have not yet been
created for this candidate. No installer package upload/content-validation,
OHOS HAP/APP or Android APK result is established.

Current native producer `46813518795` remains pending with zero jobs. The
three other workflows retain no overall conclusion while unfinished jobs
wait or run. README/helper passes are not an all-green PR gate, package
acceptance, signing pass or device pass.

Read-only commands used include exact-SHA `gh run list`, `gh run view`,
`gh api .../actions/runs/{id}`, `gh api .../actions/jobs/{id}/logs` and PR
identity metadata. One Cloud metadata read hit a TLS handshake timeout;
retry succeeded. Only CI metadata/logs and this evidence file are in scope.
No local checks, artifacts, reruns/cancels or Git writes were performed.

### Milestone — Cloud green and coordinator-released producer queue

Cloud checks `46813518815` is now **completed / success**. All three OS
Python jobs and source-policy job succeeded at this exact candidate.
README lint/parity and helper success are now backed by the overall Cloud
conclusion, not just intermediate job states.

The coordinator explicitly decided to cancel **only** superseded Native run
`46812724118` at docs-only head
`315a281c10952fcd8026e9021ee0197f4b50d0b9`. The coordinator identified it as
the same-ref concurrency holder while current producer `46813518795` waited,
and required releasing it before the consumers' 120-minute deadline. This
was a coordinator action, not a watcher cancellation or permission to rerun.

Read-only API evidence confirms the stale run completed **cancelled**, with
`updated_at: 2026-12-02T05:21:05Z`. Its shared MIR job had succeeded and all
five platform jobs were cancelled. Current exact-source producer
`46813518795`, attempt 1, then started. Shared guest job `143239210009`
completed **success**, and its actual hosted checkout log independently
confirms full merge `29cc070162f52b9fcc0b6afa70cff3f97428a0aa`.
This confirms the producer's executed merge, not just a mutable PR projection.

The current producer uploaded `native-guest-sysroot`, artifact ID
`15572164590`, at `05:24:04Z`: uploaded archive size `67,433,055` bytes,
archive SHA-256
`362b9e07a1785292e00328e14484dacf4b40aab1b7712b939ea7a2057f5f21b5`.
The guest upload does not establish completion of the five platform packages
or their consumer validation.

| Current native job | Job ID | State at approximately 05:29 UTC |
| --- | --- | --- |
| Shared Linux x64 MIR data | 143239210009 | success |
| android-x64 | 143240643912 | in_progress, step 8 Build compiler, adapter and runtime package |
| android-arm64 | 143240643858 | queued |
| ohos-arm64 | 143240643896 | queued |
| ohos-x64 | 143240643963 | queued |
| ios-arm64 | 143240643920 | queued |

The queue-release outcome and current producer/consumer boundaries were
reported to `w6C:p1` through Herdr; delivery returned `type: agent_prompted`.
The watcher performed metadata/log reads only and did not cancel or rerun.

### Milestone — four desktop installers verified and uploaded

App installers `46813518824` remains unfinished, but all four desktop targets
have completed **success**. The actual native-dependent mobile targets
continue waiting for the current exact-source producer.

| Installer target | Job ID | Outcome / last observed boundary |
| --- | --- | --- |
| linux/x64 | 143235721981 | success at 05:17:19Z |
| windows/x64 | 143235721896 | success at 05:19:04Z |
| macos/x64 | 143235721910 | success at 05:26:11Z |
| macos/arm64 | 143235721953 | success at 05:27:58Z |
| android/arm64-x64 | 143235721971 | in_progress, step 15 Resolve compatible native runtime |
| ohos/arm64 | 143235721846 | in_progress, step 15 Resolve compatible native runtime |
| ios/arm64 | 143235721900 | in_progress, step 15 Resolve compatible native runtime |

For every successful desktop job, step 20 `Package and verify installer`,
step 22 `Upload reports and verified packages`, and step 23 `Upload bounded
Flutter packaging inputs and provenance` report **success**. This is real
hosted package validation/upload, not merely Flutter compilation.

| Verified package-upload archive | Artifact ID | Uploaded archive bytes | Uploaded archive SHA-256 |
| --- | --- | --- | --- |
| app-installer-linux-x64 | 15573062576 | 24,082,346 | 789699fb3bd4c63f949eb42d02ef6b04087dcc4c82dc632cf7c4ab719a687bb5 |
| app-installer-windows-x64 | 15572188768 | 18,843,466 | 750ad298640f1e511aa4c0e15cffbda2b871d6fa6619c50073dad7274db1f4f3 |
| app-installer-macos-x64 | 15572898045 | 19,224,007 | 6c830cea547df910ef43cf01b75adb375d31bbf50b18b63f914f6906411c6b78 |
| app-installer-macos-arm64 | 15574200976 | 17,836,193 | a705f7103ac5db96bb9b5024da5aa9e7f402f3e608f280da362d45bdbd803151 |

These hashes and sizes describe the uploaded GitHub artifact archives,
not individual package-file checksums. They were read from hosted upload
logs; no artifact was downloaded.

Linux logs show `QFLIRustCore-linux-x64.deb`, package-field inspection and
runner-side installation. macOS x64 logs show DMG checksum verification,
read-only mounting and deep/strict codesign verification. macOS ARM64 logs
show a valid DMG checksum and `Signature=adhoc`; this is not production
signing or notarization. Desktop package passes are not target-device or
UI acceptance. OHOS HAP/APP generation, paired-package validation and
upload remain unexecuted, as does Android APK validation/upload.

Quality helper `143229475747` remains successful. Core-bound quality
`143229476019` is still at step 11, `Select exact-input OHOS assets for
packaged-manifest tests`. No Dart formatting, Flutter analysis or entire
root-suite outcome is established. Latest workflow jobs must all run and
succeed before the candidate is green. No new source failure is observed.

### Milestone — first current-source native platform uploaded

Current producer `46813518795`, Android x64 job `143240643912`, completed
**success** at `2026-12-02T05:40:02Z`. Its source-checkout verification,
compiler/adapter/runtime package build (step 8), native runtime upload
(step 9), and diagnostics upload all succeeded. The hosted checkout log
again records full actual merge `29cc070162f52b9fcc0b6afa70cff3f97428a0aa`.

The hosted package path is
`build/native-ci/native-runtime-android-x64.tar.gz`. GitHub artifact
`native-runtime-android-x64`, ID `15575070363`, was uploaded at `05:39:51Z`:
archive size `128,565,193` bytes and uploaded archive SHA-256
`7519f1fcbd003723a29b918c6d07f908c2fc5de37a272be3d15c828d764d7060`.
The job consumed the current shared guest artifact with the same logged
archive hash recorded above. These are producer build/upload facts, not
proof of subsequent app-consumer verification or an Android APK pass.

At the milestone read, Android ARM64, OHOS ARM64/x64 and iOS ARM64 native
jobs were still queued. The mobile installer consumers and core-bound
quality remained in producer selection; the entire root suite had not run.
The native milestone was sent to `w6C:p1` through Herdr and delivery returned
`type: agent_prompted`. No new failure or watcher control action occurred.

### Milestone — both Android and OHOS producer ABIs uploaded

Producer `46813518795` now reports success for shared guest data, Android
ARM64/x64 and OHOS ARM64/x64. Only iOS ARM64 job `143240643920` remains in
progress at `Build compiler, adapter and runtime package`. The successful
platform logs retain original executed merge
`29cc070162f52b9fcc0b6afa70cff3f97428a0aa`.

| Additional producer artifact | Job ID | Artifact ID | Uploaded archive bytes | Uploaded archive SHA-256 |
| --- | --- | --- | --- | --- |
| native-runtime-android-arm64 | 143240643858 | 15575072946 | 128,545,404 | b763c8ed5863d942558c107049b6461da43a398ef38aa9285caf7651a6ef21c7 |
| native-runtime-ohos-x64 | 143240643963 | 15575749827 | 86,137,125 | 5237c0955c09dc4873b059c4ad936e75f6d40fd06a3397b242a6e794be110b24 |
| native-runtime-ohos-arm64 | 143240643896 | 15576340417 | 86,389,069 | 3007ff6e9e9be8c6f27aea3586f79f99c557b5f5836a9cedba190375a02c4c49 |

The uploads finalized at `05:57:56Z`, `06:04:31Z` and `06:06:31Z`,
respectively. The hashes describe GitHub upload archives, not individual
native libraries or final application installers.

The coordinator separately published docs-only main commit
`bed352954271d43ae7121e5a5dd9a71fb4f77ff7` for `CLAUDE.md`. This does not
replace original PR event/base/checkout evidence. Read-only producer API
checks after that publication still show original head
`95ff532a17924d41f208eb340526cc9b6a5f2ef0` and original
`pull_requests[0].base.sha` of
`87179759f7ec9c0dfd958d5d318499d31d5f6f1f`. No producer projection drift
or exact consumer rejection has been observed.

Original PR consumers are still waiting: quality job `143229476019` at
exact-input step 11, and Android/OHOS/iOS installer jobs at resolver step 15.
A completed ABI upload does not equal whole-producer success or a consumer
validation pass. No consumer timeout has occurred at the latest read.
If a consumer times out while iOS is building, record its original job ID,
first failed step/root log and original merge above so the coordinator can
consider rerunning only failed jobs after producer success. The watcher
will not independently rerun or cancel.

## Docs-only main SHA bed352954271d43ae7121e5a5dd9a71fb4f77ff7

### Milestone — core-bound quality and entire root suite success

The following runs are separate `push` events for docs-only main, not the
original PR event and not acceptance for its still-waiting consumers:

| Workflow | Run ID | Latest observed boundary |
| --- | --- | --- |
| Cloud checks | 46819905691 | source-policy job 143250757248 success; three OS helper jobs queued |
| Application quality | 46819905628 | core-bound job 143250757284 success; helper job 143250757642 queued |

Core-bound main quality job `143250757284` completed **success** at
`2026-12-02T06:01:55Z`. Exact job/step metadata confirms all required stages
succeeded: exact-input selection (11), selected archive acquisition on the
hosted runner (12), full producer payload verification (13), dependency and
provenance preparation (14), Dart formatting (15), Flutter analysis (16),
**the entire root test directory** (17), finalization (18), and quality
report upload (19).

The whole quality workflow is not green until its separate helper completes.
Detailed core-bound log reads hit transport errors, so no root-test count,
selected historical producer identity or report archive hash is inferred.
Stage success is supported by job metadata. This main-only root-suite pass
is not substituted for the original PR root suite, which has not yet run.

These milestones, both docs-main run IDs, the unchanged producer base
projection and remaining original-consumer waits were delivered to `w6C:p1`
through Herdr (`type: agent_prompted`). Only CI metadata/logs and this file
were accessed for evidence; no local checks, artifact downloads, Git writes,
workflow reruns or watcher cancellations were performed.

### Milestone — docs-main whole quality workflow green

By `06:21 UTC`, docs-main Application quality `46819905628` completed
**success**, including both core-bound `143250757284` and quality-helper
`143250757642`. A later log read succeeded and supplies direct stage evidence:

```text
2026-12-02T06:00:46.8696603Z Formatted 46 files (0 changed) in 0.21 seconds.
2026-12-02T06:01:04.1667239Z No issues found! (ran in 15.3s)
2026-12-02T06:01:47.9481433Z {"success":true,"type":"done","time":41058}
```

The final JSON line is the actual whole-root-directory Flutter test process
completion, not a helper-test result. Docs-main Cloud `46819905691` remained
queued, with source policy successful and OS helper jobs queued at this
milestone. The main-quality green was sent to `w6C:p1` through Herdr and
delivery was confirmed.

Original PR producer `46813518795` still had only iOS ARM64 building.
Its API base projection still matched original
`87179759f7ec9c0dfd958d5d318499d31d5f6f1f`; original PR quality and mobile
installers continued waiting for full producer success. No original-consumer
timeout, base-projection rejection or root-suite pass was established.

## Original PR 95ff532a17924d41f208eb340526cc9b6a5f2ef0 — consumer failure

### First root — Android resolver metadata request exhausted retries

App installers run `46813518824`, attempt 1, Android target job
`143235721971` (`android/arm64-x64`) failed step 15,
`Resolve compatible native runtime`, at `2026-12-02T06:24:32Z`.
The job completed failure at `06:24:38Z`.

Original hosted checkout is still full merge
`29cc070162f52b9fcc0b6afa70cff3f97428a0aa`, merging exact head
`95ff532a17924d41f208eb340526cc9b6a5f2ef0` into original base
`87179759f7ec9c0dfd958d5d318499d31d5f6f1f`.
The resolver log previously identifies current producer `46813518795` and
waits as it moves from pending to queued to in progress. The first root log
is:

```text
2026-12-02T06:24:32.2145277Z ##[error]Stage resolve-runtime failed; see resolve-runtime-failure.txt
GitHub metadata request failed after retries
File "tool/ci/app_build.py", line 477, in select_runtime_source
    data = api_json(...)
File "tool/ci/app_build.py", line 219, in api_json
    raise RuntimeError("GitHub metadata request failed after retries") from None
RuntimeError: GitHub metadata request failed after retries
```

The hosted traceback call chain is `resolve_runtime:536` →
`select_runtime_source:477` → `api_json:219`. It is a GitHub metadata request
failure after retries, **not** a proven rate limit, 120-minute producer-wait
timeout, source mismatch or changed-base rejection. The resolver step ran
from `05:15:08Z` to `06:24:32Z`, approximately 69 minutes 24 seconds.

Steps 16–20 (native archive acquisition, payload verification, Flutter setup,
application build and installer packaging) were skipped. Always-run status
finalization and upload steps succeeded, but they cannot establish an APK
or verified package: the actual build/package steps did not execute.

The producer was still building iOS ARM64 when this consumer failed; its
shared data and Android/OHOS ARM64/x64 jobs had succeeded. Original PR quality,
OHOS installer and iOS installer remained in producer selection at the latest
read. Original Cloud and all four desktop installer jobs remain successful.
Producer API base projection remains original
`87179759f7ec9c0dfd958d5d318499d31d5f6f1f`; no base-projection drift observed.

The failed job ID, first root text, original checkout and skipped-package
boundary were sent promptly to `w6C:p1`. An initially mistyped traceback line
in the message was corrected through Herdr to the verified `api_json:219`.
Delivery was confirmed. After producer success, only the coordinator may
consider a failed-job-only retry; no retry is performed or requested by the
watcher.

At this milestone docs-main Cloud `46819905691` has Windows, Ubuntu and
source-policy success with macOS in progress. Docs-main quality
`46819905628` is already successful, including its entire root suite. Those
main-only results remain separate from the original PR failure.

## Final checkpoint — 95ff532 attempt 2 and docs-main Cloud — 2026-12-02

This appendix records the results that were still missing when the section
above was written. Earlier attempts stay in place unchanged. Nothing here is
inferred from an earlier SHA, and no artifact was downloaded.

### Exact source identities

Original PR #1 head remains `95ff532a17924d41f208eb340526cc9b6a5f2ef0`, base
`87179759f7ec9c0dfd958d5d318499d31d5f6f1f`. Hosted checkout logs inside both
attempt-2 installer jobs independently confirm the tested merge commit
`29cc070162f52b9fcc0b6afa70cff3f97428a0aa` (`Merge 95ff532... into
8717975...` at `11:20:40Z`/`11:20:41Z`).

```text
2026-12-02T11:20:41.1838617Z  * [new ref]      29cc070162f52b9fcc0b6afa70cff3f97428a0aa -> pull/1/merge
2026-12-02T11:20:41.2718459Z HEAD is now at 29cc070 Merge 95ff532a17924d41f208eb340526cc9b6a5f2ef0 into 87179759f7ec9c0dfd958d5d318499d31d5f6f1f
```

| Workflow | Run ID | Attempt | Conclusion |
| --- | --- | --- | --- |
| Cloud checks | 46813518815 | 1 | success |
| Native runtime | 46813518795 | 1 | success |
| Application quality | 46813518790 | 2 | success |
| App installers | 46813518824 | 2 | failure, six of seven targets |

### Native producer 46813518795 — all jobs success

All six jobs completed **success**; the workflow conclusion is success.
Job completion is the API `completed_at` field, which is later than the last
build/upload log line of each job. Keep the two apart:

| Native job | Job ID | Last upload log line | API `completed_at` |
| --- | --- | --- | --- |
| Shared Linux x64 MIR data | 143239210009 | 05:24:05Z | 05:24:33Z |
| android x64 | 143240643912 | 05:39:52Z | 05:40:02Z |
| android ARM64 | 143240643858 | 05:57:58Z | 05:58:09Z |
| ohos x64 | 143240643963 | 06:04:32Z | 06:05:01Z |
| ohos ARM64 | 143240643896 | 06:06:32Z | 06:07:01Z |
| ios ARM64 | 143240643920 | 07:13:50Z | 07:15:59Z |

The `05:39:52Z`-style values quoted in earlier milestone notes in this file
are last upload log times, not whole-job completion. Producer-wide success,
as read from metadata, is the final job finishing at `07:15:59Z`, not the
`07:13:50Z` diagnostics upload.

Each platform job passed steps 8 `Build compiler, adapter and runtime
package`, 9 `Upload native runtime` and 10 `Upload native diagnostics`. The
late iOS artifact was uploaded at `07:13:49Z`: `native-runtime-ios-arm64`,
ID `15578569976`, 76,129,389 bytes, archive SHA-256
`42432d4442652496701e25706df62c8c5c0cc0b62cd649e16d50ed4003b967d2`. All
archive hashes below describe GitHub upload archives, not the contained
libraries:

| Producer artifact | Job ID | Artifact ID | Bytes | Archive SHA-256 |
| --- | --- | --- | --- | --- |
| native-guest-sysroot | 143239210009 | 15572164590 | 67,433,055 | 362b9e07a1785292e00328e14484dacf4b40aab1b7712b939ea7a2057f5f21b5 |
| native-runtime-android-x64 | 143240643912 | 15575070363 | 128,565,193 | 7519f1fcbd003723a29b918c6d07f908c2fc5de37a272be3d15c828d764d7060 |
| native-runtime-android-arm64 | 143240643858 | 15575072946 | 128,545,404 | b763c8ed5863d942558c107049b6461da43a398ef38aa9285caf7651a6ef21c7 |
| native-runtime-ohos-x64 | 143240643963 | 15575749827 | 86,137,125 | 5237c0955c09dc4873b059c4ad936e75f6d40fd06a3397b242a6e794be110b24 |
| native-runtime-ohos-arm64 | 143240643896 | 15576340417 | 86,389,069 | 3007ff6e9e9be8c6f27aea3586f79f99c557b5f5836a9cedba190375a02c4c49 |
| native-runtime-ios-arm64 | 143240643920 | 15578569976 | 76,129,389 | 42432d4442652496701e25706df62c8c5c0cc0b62cd649e16d50ed4003b967d2 |

### Application quality 46813518790 attempt 2 — whole workflow success

Attempt 1 core-bound job `143229476019` failed at `07:12:02Z` with
`Timed out after 120 minutes waiting for matching runtime producer`
(`runId: null`, `status: timeout`), followed by the fail-closed cascades
`Quality prepare did not complete; no check may pass` and `Quality job did not
complete all required stages`. That timeout is superseded by attempt 2, not
erased: attempt 2 ran because the original producer's iOS job only reached
`completed_at` `07:15:59Z`, after the attempt-1 120-minute window expired at
`07:12:02Z`. The `07:13:50Z` diagnostics upload alone did not end that wait.

Attempt 2 completed at `07:28:10Z`. Quality helper `143291069083` stayed
success (`Ran 101 tests in 1.677s`, `OK`). Core-bound
`143291065292` passed every stage, and its hosted log supplies direct
consumer-selection and content evidence:

```text
2026-12-02T07:26:42.4356315Z - native-runtime-ohos-arm64 (ID: 15576340417, Size: 86389069, Expected Digest: sha256:3007ff6e...)
2026-12-02T07:26:42.4357183Z - native-runtime-ohos-x64 (ID: 15575749827, Size: 86137125, Expected Digest: sha256:5237c095...)
2026-12-02T07:26:47.1948186Z SHA256 digest of downloaded artifact is 5237c095...
2026-12-02T07:26:47.9700185Z SHA256 digest of downloaded artifact is 3007ff6e...
2026-12-02T07:27:02.6552447Z Formatted 46 files (0 changed) in 0.20 seconds.
2026-12-02T07:27:17.5975825Z No issues found! (ran in 14.1s)
2026-12-02T07:28:03.5124996Z {"success":true,"type":"done","time":44332}
```

The two `OHOS` downloads verify their producer payloads byte-for-byte against
the expected digests above. Step 17 ran the entire root test directory, and
its machine stream ends `{"success":true,...}`; report upload succeeded with
`application-quality-linux-x64`, ID `15581265395`, 332,897 bytes, archive
SHA-256 `7cf42313e9cc278184440ac266d4358bd8b7f5793de6c470a9ac3d8f4b94a8be`.
This is the original PR event's own quality pass at the tested merge commit.
It is still not installer, device or signing acceptance.

### App installers 46813518824 attempt 2 — six targets pass

Attempt 2 started at `11:20:12Z`. The attempt-scoped jobs API returns a
different job ID for every matrix target than attempt 1 returned, including
the five targets that had already finished successfully. Those five are
carried with `started_at`/`completed_at` byte-identical to attempt 1, so the
IDs are projection-scoped and are **not** evidence of a re-execution. Only
android/arm64-x64 and ohos/arm64 carry attempt-2 timestamps and actually ran
again. Execution evidence below is therefore attributed by timestamp and
log content, never by the projected ID alone. Orchestration jobs are success:
Windows `143422004080`, macOS `143422002931`, Ubuntu `143422076178`.

| Target | Attempt-2 projection job ID | Execution evidence | Conclusion | Measured build/package evidence |
| --- | --- | --- | --- | --- |
| android/arm64-x64 | 143422002602 | attempt 2 (`11:20:36Z`–`11:28:39Z`) | success | Two release APKs built, aligned, signature-verified, packaged and uploaded |
| ios/arm64 | 143422005045 | attempt 1 execution, attempt-1 job `143235721900`, timestamps retained (`05:18:29Z`–`07:31:13Z`) | success | `Runner.app` 308.9 MB built, arm64 lipo verified, unsigned IPA packaged and uploaded |
| ohos/arm64 | 143422002650 | attempt 2 (`11:20:35Z`–`11:28:16Z`) | failure | HAP 359.3 MB and `assembleApp` succeeded; package verification failed |
| linux/x64 | 143422006530 | attempt 1 execution, attempt-1 job `143235721981`, timestamps retained (`05:14:25Z`–`05:17:19Z`) | success | DEB packaged, field-inspected and installed on the runner |
| windows/x64 | 143422004344 | attempt 1 execution, attempt-1 job `143235721896`, timestamps retained (`05:14:27Z`–`05:19:04Z`) | success | Setup EXE packaged and verified |
| macos/arm64 | 143422004977 | attempt 1 execution, attempt-1 job `143235721953`, timestamps retained (`05:19:04Z`–`05:27:58Z`) | success | DMG checksum valid, `Signature=adhoc` (not notarized) |
| macos/x64 | 143422005417 | attempt 1 execution, attempt-1 job `143235721910`, timestamps retained (`05:18:30Z`–`05:26:11Z`) | success | DMG checksum valid, read-only mount, deep/strict codesign verified |

The five retained targets keep the artifact IDs recorded earlier in this file
for their attempt-1 execution. Their appearance under new IDs in the
attempt-2 projection does not create new package bytes, a new upload or a new
verification result.

Android `143422002602` real package evidence. Step 19 built
`app-arm64-v8a-release.apk` (97.7 MB) and `app-x86_64-release.apk` (98.0 MB).
Step 20 `Package and verify installer` ran `zipalign -c -P 16 4`,
`apksigner verify`, `aapt2 dump badging` on both outputs. Observed identity is
`package: name='com.azurekiln.qfli.rustcore' versionCode='2001'`
(arm64-v8a) and `versionCode='4001'` (x86_64), `versionName='1.0.0'`,
`minSdkVersion:'24'`, `targetSdkVersion:'36'`. Signature scheme v2 true, v1
false, and certificate DN `C=US, O=Android, CN=Android Debug`, which is the
contract's `debug_key_for_testing_not_store_release` state. Step 22 uploaded
`app-installer-android-arm64-x64`, ID `15596964947`, 196,971,606 bytes,
SHA-256 `e0b17c34c41a144e7364db8b7d83fd1de52c9cf46157a357c4eab5899e92f3dd`.

iOS `143235721900` / attempt-2 projection `143422005045` real package evidence,
executed in attempt 1. Step 15 selected producer `46813518795`, waited from
`05:18:43Z` to `07:16:03Z` — after the producer's `07:15:59Z` job completion —
and downloaded
`native-runtime-ios-arm64` ID `15578569976` and verified digest
`42432d44...`. Step 19 built `build/ios/iphoneos/Runner.app` (308.9 MB). Step
20 ran `xcrun lipo ... -verify_arch arm64`, `codesign --verify --strict` on
the three runtime frameworks, then `codesign --remove-signature` on all three
input/output pairs before building the unsigned IPA. Steps 21–23 finalized
and uploaded `app-installer-ios-arm64`, ID `15580737577`, 92,739,639 bytes,
SHA-256 `99ef451ea273a85d63f7c4af7ca27100e6b655a6670779eeb24b46c7f5279abc`.
The IPA stays unsigned by design; device installation still needs signing.

OHOS `143422002650` — real build pass, package verification failure. Step 19
`flutter build hap` reported `✓ Built build/ohos/hap/entry-default-unsigned.hap
(359.3MB)`, then `hvigorw --mode project -p product=default -p
buildMode=release assembleApp --no-daemon` logged
`Finished ::PackageApp`, `Finished ::assembleApp`,
`BUILD SUCCESSFUL in 1 min 53 s 100 ms`, with `WARN: No signingConfig found
for product default` for both HAP and APP. Step 20 then failed at
`2026-12-02T11:28:04.2265761Z`:

```text
##[error]Stage package failed; see package-failure.txt
error: HAP application identity/version differs from ohos/AppScope/app.json5
```

Cause boundary. `tool/ci/package_installer.py` in the tested merge reads
`ohos/AppScope/app.json5` (`bundleName com.azurekiln.qfli.rust`, `versionCode
1000000`, `versionName 1.0.0`) and requires the packaged HAP `module.json`
application fields to match exactly. The failing check is the HAP identity
assertion, and the APP `pack.info` check never ran. The log carries no
observed-vs-expected value because the tested source prints only the fixed
message. Whether Hvigor stamped a different `versionCode` is the unresolved
question; confirming it needs the generated `module.json` value, which is not
in the log. The APP file may exist on the runner, but no verification,
packaging or upload of either unsigned package exists. Consistent with that,
`app-installer-ohos-arm64` ID `15598800560` is only 784,320 bytes and the
attempt-1 OHOS upload was 9,341 bytes.

Steps 21 `Finalize status, provenance and checksums` and 22 `Upload reports
and verified packages` report success on the OHOS job. For this target they
record failure metadata and the small report archive, not a package. No
unsigned HAP/APP acceptance, no signing pass and no device pass follows.

### Docs-only main bed352954 — both workflows success

`bed352954271d43ae7121e5a5dd9a71fb4f77ff7` is the current `refs/heads/main`
tip and a `push` event, so it is separate from the PR. Cloud checks
`46819905691` is **success**: source policy `143250757248` at `05:58:20Z`,
Ubuntu `143250757628` at `06:23:28Z`, Windows `143250757490` at `06:24:12Z`,
macOS `143250757510` at `06:33:36Z`. Application quality `46819905628` is
**success** at attempt 1, updated `06:14:00Z`, with core-bound
`143250757284` and helper `143250757642`. The whole main quality workflow is
green, not only its core-bound job.

### Remaining boundaries

- PR #1 is still OPEN, unmerged, head `95ff532...`. No branch, worktree or
tag action was taken here.
- `icon/`, `.trellis/spec/backend/github-app-builds.md` and the in-progress
  `tool/ci/package_installer.py` / `test_package_installer.py` edits belong to
  other owners and were not touched. Only this results file was edited.
- All evidence above is GitHub metadata and hosted log stdout. No artifact
  was downloaded, no local check, build, lint, syntax or install ran, no
  workflow was rerun or cancelled, and no Git write occurred.

## SHA 3970a86e7f820348864d6418f01cf55c8338beda — OHOS effective-version repair

### Exact event identity and the first root failure

Exact head `3970a86e7f820348864d6418f01cf55c8338beda` on PR #1,
`feat/product-rollout-20261202`, event `pull_request`. All four runs were
created at `2026-12-03T02:52:46Z`. Checkout logs prove the executed merge
`1865261c07bdf454e23c106570ec31955976ad2a`
(`Merge 3970a86... into bed35295...`). Its immutable parents are
`[bed352954271d43ae7121e5a5dd9a71fb4f77ff7,
3970a86e7f820348864d6418f01cf55c8338beda]`.

The PR event did **not** re-base. GitHub's REST `pull_requests[0].base.sha`
still reports `87179759f7ec9c0dfd958d5d318499d31d5f6f1f`, while the merge
GitHub actually built uses `bed35295...`, which is the current main tip and
contains the two docs commits published after PR #1 opened. Base main
`87179759` is an ancestor of `bed35295`, so the merge parents and the stale
projection disagree.

| Workflow | Run ID | State at 02:57Z |
| --- | --- | --- |
| Cloud checks | 47023231284 | queued; macOS 143969834568 success, Ubuntu in progress, Windows and policy queued |
| Application quality | 47023231222 | completed / failure |
| App installers | 47023231254 | in progress; macOS and Ubuntu orchestration success, Windows orchestration in progress |
| Native runtime | 47023231282 | queued; one job `Shared Linux x64 MIR data` 143971062874 |

First root failure is quality core-bound job `143969833416`, step 11
`Select exact-input OHOS assets for packaged-manifest tests`, at
`2026-12-03T02:54:31.6482360Z`:

```text
Runtime source: {"reason": "Runtime merge commit parents differ from current event base/head", "runId": null, "status": "rejected"}
##[error]Stage quality-resolve-assets failed; see quality-resolve-assets-failure.txt
RuntimeError: Runtime merge commit parents differ from current event base/head
```

The rejecting source is `tool/ci/app_build.py` in the tested merge, which
compares the immutable merge parents against `[event base sha, event head
sha]` taken from `GITHUB_EVENT_PATH`. The selector contract is correct and is
not weakened by this record. Steps 12–14 were skipped; steps 15–18
(`quality-format`, `quality-analyze`, `quality-test`, `quality-finalize`)
failed closed with `Quality prepare did not complete; no check may pass` and
`Quality job did not complete all required stages`. Dart formatting, Flutter
analysis and the entire root suite therefore have **no** result at this
source, and this is not a formatting or analyzer finding.

The same root already occurred at superseded source
`6ebe5e7c224324aba2bab8ee1e7c558212bd5dc1`, quality run `47020725043`,
core-bound job `143961441061`, at `02:38:52.4297261Z`. It is the same one-line
reason and the same fail-closed cascade, so it is a repeated condition rather
than a new random failure. Old installers `47020724867` completed `cancelled`
with its mobile targets cancelled or failed; old native `47020724794` was
cancelled by the coordinator to release the queue. Neither supplies
acceptance.

### Source change and its new helper evidence

`3970a86` touches three files: `.trellis/spec/backend/github-app-builds.md`,
`tool/ci/package_installer.py` (+35/−17 region) and
`tool/ci/test_package_installer.py` (+74). The helper change makes OHOS
identity read the effective Flutter package version instead of requiring the
literal `AppScope` `versionCode` `1000000`, and makes the HAP mismatch
diagnostic print expected and observed values.

Hosted macOS Cloud job `143969834568` passes and its log shows the new
regressions executing green:

```text
test_hap_and_real_app_use_source_identity_and_exact_nested_runtime_bytes ... ok
test_hap_identity_mismatches_report_expected_and_observed ... ok
test_ohos_version_code_uses_flutter_numeric_minimum ... ok
test_pack_info_empty_and_semantic_mismatches_fail ... ok
Ran 212 tests in 10.288s
OK
```

The native/helper stage in the same job ran `Ran 291 tests in 55.212s`. This
proves the repair and its regressions execute on a hosted runner. It does
**not** prove a fixed OHOS package: the installer target never reached
packaging at this source, so true HAP+APP validation, `pack.info` identity,
the unsigned package uploads and all seven installer targets remain
unestablished.

### Boundaries

PR #1 is still OPEN and its mutable base projection still disagrees with the
built merge. Acceptance from `95ff532` is not carried over. The remaining
required result is a fresh PR event whose `pull_requests[0].base.sha` equals
the base parent of the merge GitHub actually builds, followed by green Cloud,
quality, native and all seven installers at that event. No selector, workflow,
source or Git change, no workflow rerun or cancellation, no artifact download
and no local check was performed by this watcher; only this file was edited
and the user's untracked `icon/` was preserved.

## PR #2 — same head 3970a86, fresh event base bed35295

### Two distinct events on one head, kept separate

PR #1 was closed without merge at `2026-12-03T03:02:42Z` (`mergedAt: null`).
PR #2 was opened from the same branch and the same head
`3970a86e7f820348864d6418f01cf55c8338beda` against `main`. Both PRs execute
the same head but **different merges**, so this record must not be collapsed
by head SHA:

| Event | PR | Merge commit | Ordered merge parents | `pull_requests[0].base.sha` | Consistent |
| --- | --- | --- | --- | --- | --- |
| first | #1 (closed, unmerged) | 1865261c07bdf454e23c106570ec31955976ad2a | bed352954271d43ae7121e5a5dd9a71fb4f77ff7, 3970a86e7f820348864d6418f01cf55c8338beda | 87179759f7ec9c0dfd958d5d318499d31d5f6f1f | no |
| second | #2 (open) | 89efffdc6dd6b64efeb45a6ebe4057de65f8f849 | bed352954271d43ae7121e5a5dd9a71fb4f77ff7, 3970a86e7f820348864d6418f01cf55c8338beda | bed352954271d43ae7121e5a5dd9a71fb4f77ff7 | yes |

This is the exact defect the selector rejected: at the first event the REST
base projection was the pre-docs ancestor `87179759`, while GitHub built the
merge against the newer main tip `bed35295`. The selector compared the
immutable merge parents with that stale projection and rejected, correctly.
At PR #2 the projection equals the first parent, so the same strict contract
now accepts. No selector code changed between the events; only the PR
event identity did.

### PR #2 runs at 03:02:51Z

All four are `pull_request`, attempt 1, head `3970a86...`, and API
`pull_requests[0]` bound to `#2: bed35295 -> 3970a86`:

| Workflow | Run ID | State at 03:07Z |
| --- | --- | --- |
| Cloud checks | 47024576445 | queued; Windows job 143974216155 success, macOS 143974216244 in progress, Ubuntu 143974216110 and policy 143974215888 queued |
| Application quality | 47024576441 | queued; core-bound 143974215775 and helper 143974216629 both queued |
| App installers | 47024576977 | queued; all three orchestration jobs success and all seven targets created |
| Native runtime | 47024576727 | queued; single job `Shared Linux x64 MIR data` 143974216310 |

Native PR concurrency is keyed by the PR ref, so `47024576727` is the only
permitted producer for PR #2 consumers. Terminal results for PR #1 runs
cannot be substituted. PR #1 runs at this point: Cloud `47023231284`
completed **success**, but its event is inconsistent and it is not acceptance;
Installers `47023231254` completed **cancelled**; Native `47023231282`
completed **cancelled**; Quality `47023231222` already completed **failure**
with the parent-mismatch root recorded above.

### Installer targets actually created for PR #2

| Target | Job ID | State at 03:07Z |
| --- | --- | --- |
| ohos/arm64 | 143976095600 | queued |
| windows/x64 | 143976095607 | in progress |
| macos/arm64 | 143976095617 | queued |
| android/arm64-x64 | 143976095630 | queued |
| macos/x64 | 143976095663 | queued |
| linux/x64 | 143976095669 | queued |
| ios/arm64 | 143976095760 | queued |

No target has produced a package yet. True OHOS HAP+APP validation,
`pack.info` identity, unsigned package upload and Android/iOS package results
remain unestablished for this event. The installer and Cloud 212-test helper
suites already passed with the OHOS version-code regressions, but those are
helper evidence and do not establish the packaged products.

### Milestone — selector accepts PR #2 and three desktop packages verify

Quality helper job `143974216629` completed **success** on this event. Its
discovery pattern is narrower than the other stages: `app-quality.yml` runs
`python -m unittest discover -s tool/ci -p 'test_app_quality.py'`, so this job
executes only the quality suite and its hosted log reports `Ran 101 tests in
1.130s`. The 212-test figure belongs to the installer and Cloud helper stages
(`-p 'test_*.py'`), not to this job. The quality helper log also confirms the
PR #2 merge checkout:

```text
2026-12-03T03:06:57.0884079Z HEAD is now at 89efffd Merge 3970a86e7f820348864d6418f01cf55c8338beda into bed352954271d43ae7121e5a5dd9a71fb4f77ff7
```

The 212-test suite and its OHOS version-code regressions belong to installer
orchestration jobs `143974217161` (Ubuntu, `Ran 212 tests in 1.548s`),
`143974217496` (macOS, `15.510s`) and `143974217612` (Windows, `14.449s`).
Those three jobs are where `test_package_installer.py` and
`test_runtime_source.py` actually execute, and all three are success.

The `Runtime source: ... rejected` lines in that log belong to the negative
regressions (`test_mutable_pr_projection_is_only_a_consistency_check`,
`test_pending_matching_producer_waits_then_returns_successful_exact_run`,
fork/repository rejections), not to this event's own selection.

Core-bound job `143974215775` changed behaviour measurably. At the first event
step 11 rejected in about 90 seconds; here it stayed `in_progress` past 03:22Z
without any rejection line, which is the expected wait behaviour when a
matching producer exists but is unfinished. It then had no completed
log blob yet, so no selection line is quoted. The ordered-parents check that
failed at `1865261` therefore no longer fails at `89efffd`; the remaining
blocker is the unfinished PR #2 producer, not the event identity.

Windows job `143976095607` completed **success** at `03:12:09Z`; Linux
`143976095669` success at `03:15:32Z`; macOS x64 `143976095663` success at
`03:17:56Z`. All three passed steps 20 `Package and verify installer`
and 22 `Upload reports and verified packages`. Uploaded archives:

| Installer | Job ID | Artifact | Artifact ID | Bytes | Created |
| --- | --- | --- | --- | --- | --- |
| windows/x64 | 143976095607 | app-installer-windows-x64 | 15681760855 | 18,847,629 | 03:11:56Z |
| linux/x64 | 143976095669 | app-installer-linux-x64 | 15680319176 | 24,082,297 | 03:15:25Z |
| macos/x64 | 143976095663 | app-installer-macos-x64 | 15680294584 | 19,226,111 | 03:17:38Z |

These are this event's own desktop package passes. macOS ARM64, Android,
iOS and OHOS remain queued, and the OHOS target is at step 15 producer
selection. No HAP/APP package exists yet for PR #2.

Native producer `47024576727` now has its shared MIR job `143974216310`
**success** and all five platform jobs created: `ios-arm64` 143978061842 in
progress, with `ohos-x64` 143978061821, `android-x64` 143978061847,
`ohos-arm64` 143978061849 and `android-arm64` 143978061892 queued. This run
is the only permitted producer for PR #2 consumers.

### Continuation ledger — PR #2 identity and run map

Resume state for a restarted watcher. Identity: PR #2, head
`3970a86e7f820348864d6418f01cf55c8338beda`, event base
`bed352954271d43ae7121e5a5dd9a71fb4f77ff7`, merge
`89efffdc6dd6b64efeb45a6ebe4057de65f8f849` with ordered parents
`[bed35295, 3970a86]`. PR #1 is closed unmerged with merge `1865261...` and
must stay a separate record.

| Role | Run ID | Job IDs | State at last check |
| --- | --- | --- | --- |
| Cloud | 47024576445 | policy 143974215888, Ubuntu 143974216110, Windows 143974216155, macOS 143974216244 | Windows and macOS success; Ubuntu and policy queued |
| Quality | 47024576441 | core-bound 143974215775, helper 143974216629 | helper success (`Ran 101 tests`); core-bound at step 11, no rejection |
| Installers | 47024576977 | orchestration 143974217161/143974217496/143974217612; windows 143976095607, linux 143976095669, macos x64 143976095663, macos arm64 143976095617, android 143976095630, ios 143976095760, ohos 143976095600 | Windows, Linux, macOS x64 success; android and OHOS in progress; macOS ARM64 and iOS queued |
| Native producer | 47024576727 | guest 143974216310, ohos-x64 143978061821, android-x64 143978061847, ios 143978061842, ohos-arm64 143978061849, android-arm64 143978061892 | guest success, ohos-x64 success, android-x64 success; iOS, OHOS ARM64 and Android ARM64 in progress |

### Final producer and quality milestone — 2026-12-03 04:26 UTC

All four PR #2 runs are bound to head
`3970a86e7f820348864d6418f01cf55c8338beda`, event base
`bed352954271d43ae7121e5a5dd9a71fb4f77ff7`, and exact tested merge
`89efffdc6dd6b64efeb45a6ebe4057de65f8f849` with ordered parents
`[bed352954271d43ae7121e5a5dd9a71fb4f77ff7,
3970a86e7f820348864d6418f01cf55c8338beda]`. PR #1 merge
`1865261c07bdf454e23c106570ec31955976ad2a` remains excluded.

Cloud checks `47024576445` completed **success**. All three Python contracts
jobs (`143974216110`, `143974216155`, `143974216244`) and source/workflow
policy job `143974215888` passed.

Quality `47024576441` completed **success**. Helper contracts job
`143974216629` passed 101 tests. Core-bound job `143974215775` selected both
exact-input OHOS runtime archives from the sole permitted PR #2 native producer
`47024576727`; downloaded producer artifact IDs `15684276684` and
`15683261417`, verified their payloads, then installed the inputs for packaged
manifest tests. The hosted job passed formatting (46 files, 0 changed), Flutter
analysis (no issues), and the full root test suite (334 passed, 20 skipped, 0
failed; 354 completed; no errors or unfinished tests). Quality report artifact
`application-quality-linux-x64` ID `15684663012` uploaded successfully.

Native runtime `47024576727` completed **success** with all six jobs successful:
shared MIR `143974216310`, OHOS x64 `143978061821`, iOS ARM64 `143978061842`,
Android x64 `143978061847`, OHOS ARM64 `143978061849`, Android ARM64
`143978061892`. It is the only producer identity consumed for PR #2 quality and
installer jobs.

### Installer matrix complete — one OHOS packaging verification failure

App installers `47024576977` completed **failure** because one matrix job failed.
All three orchestration contracts passed: Ubuntu `143974217161`, macOS
`143974217496`, Windows `143974217612`. Six of seven platform jobs passed and
uploaded their verified installer artifacts:

| Target | Job ID | Conclusion | Installer artifact | Artifact ID | Bytes |
| --- | --- | --- | --- | --- | --- |
| windows/x64 | 143976095607 | success | app-installer-windows-x64 | 15681760855 | 18,847,629 |
| linux/x64 | 143976095669 | success | app-installer-linux-x64 | 15680319176 | 24,082,297 |
| macos/x64 | 143976095663 | success | app-installer-macos-x64 | 15680294584 | 19,226,111 |
| macos/arm64 | 143976095617 | success | app-installer-macos-arm64 | 15685607766 | 17,836,792 |
| android/arm64-x64 | 143976095630 | success | app-installer-android-arm64-x64 | 15685334979 | 196,973,094 |
| ios/arm64 | 143976095760 | success | app-installer-ios-arm64 | 15686260719 | 92,740,015 |
| ohos/arm64 | 143976095600 | failure | app-installer-ohos-arm64 diagnostics/report only | 15685882446 | 786,270 |

The OHOS job checked out exact PR #2 merge `89efffdc6dd6b64efeb45a6ebe4057de65f8f849`.
It selected and installed native runtime run `47024576727` and built
`build/ohos/hap/entry-default-unsigned.hap` at 359.3 MB. Hvigor `assembleApp`
completed `BUILD SUCCESSFUL` at `04:30:16.260Z`. The first root failure occurred
in step 20, `Package and verify installer`, when `package_installer.py` reported
at `04:30:30.623Z`:

```text
OHOS APP nested HAP size differs from the separately recorded HAP
```

The failure is at the package-content consistency check between the HAP nested
inside the assembled APP and the separately recorded HAP. HAP build and APP
assembly succeeded; package verification did not. The uploaded 786,270-byte
artifact is the failed job's diagnostic/report output, not a verified HAP/APP
installer. No OHOS package acceptance, signing or device-installation pass is
claimed. Other six targets remain successful. No artifact was downloaded and
no rerun, cancellation, control operation or Git write was performed.

### Final PR #2 continuation ledger

| Role | Run ID | Final state | Evidence |
| --- | --- | --- | --- |
| Cloud | 47024576445 | completed / success | Ubuntu 143974216110, Windows 143974216155, macOS 143974216244, policy 143974215888 all success |
| Quality | 47024576441 | completed / success | Core-bound 143974215775 and helper 143974216629 success; full root suite passed |
| Installers | 47024576977 | completed / failure | Three orchestration jobs success; six targets success; OHOS 143976095600 failed package verification |
| Native producer | 47024576727 | completed / success | Shared MIR plus all five target jobs success |

Only `ci-results.md` was edited by this watcher. The source remained frozen at
head `3970a86e7f820348864d6418f01cf55c8338beda`; main publication, repair
assignment and any rerun remain with the coordinator.

## New main and PR #3 events — SHA 5042d4c and native checkout fix

### Event identity checkpoint — 2026-12-03 06:18 UTC

The coordinator published README-only commits on `main`; the new main tip is
`5042d4c7cdcf5aa81be73c54d3cd585cdd4dc169`, parent
`9ab2ead3d8bfd37e7b5d193fa4e1d2a1cc933a4e`. Main push runs are Cloud checks
`47047357083` and Application quality `47047357035`, both event `push`, created
`2026-12-03T06:05:16Z`, API head exactly `5042d4c...`. They are separate from
PR #2 and its OHOS package verification failure.

The separate native-only branch `ci/native-pr-checkout-20261203` is PR #3, open,
head `6bc7676fafe07956e9d126972c25d0c72ef0d35b`, base `main` at
`5042d4c7cdcf5aa81be73c54d3cd585cdd4dc169`. The actual PR merge checkout is
`dc992a126aebf31d073f73df5edf9a38ba2d8c0c`, ordered parents
`[5042d4c7cdcf5aa81be73c54d3cd585cdd4dc169,
6bc7676fafe07956e9d126972c25d0c72ef0d35b]`. PR REST metadata and all PR run
records bind #3 to this base/head pair. PR #3 runs, event `pull_request`,
created `2026-12-03T06:07:57Z`: Cloud `47047695396`, Application quality
`47047695429`, Native runtime `47047695413`. No installer workflow run was
created for these events at the time of this checkpoint.

### Hosted job checkpoint

| Event / workflow | Run ID | Job ID | State at 06:18 UTC | Evidence |
| --- | --- | --- | --- | --- |
| main push / Cloud checks | 47047357083 | policy 144050333386 | success | Source, workflow and portability policy completed |
| main push / Cloud checks | 47047357083 | Windows 144050333573 | success | Python contracts completed; 291 native/helper tests OK (skipped=1), 183 application-helper tests OK (skipped=1) |
| main push / Cloud checks | 47047357083 | Ubuntu 144050333631; macOS 144050333801 | queued | No result yet |
| main push / Application quality | 47047357035 | core 144050332809; helper 144050333224 | queued | No quality result yet |
| PR #3 / Cloud checks | 47047695396 | Ubuntu 144051464159 | success | Python contracts completed; 291 native/helper tests OK (skipped=3), 183 application-helper tests OK (skipped=3); checkout log identifies merge `dc992a1` |
| PR #3 / Cloud checks | 47047695396 | Windows 144051464184 | success | Python contracts completed; 291 native/helper tests OK (skipped=1), 183 application-helper tests OK (skipped=1); checkout log identifies merge `dc992a1` |
| PR #3 / Cloud checks | 47047695396 | macOS 144051463882 | queued | No result yet |
| PR #3 / Cloud checks | 47047695396 | policy 144051464298 | completed / success | Checkout log confirms merge `dc992a126aebf31d073f73df5edf9a38ba2d8c0c` |
| PR #3 / Application quality | 47047695429 | core 144051463758; helper 144051464069 | queued | No quality result yet |
| PR #3 / Native runtime | 47047695413 | shared guest 144051464016 | success | Five platform jobs now scheduled and queued: Android ARM64 144056817150, OHOS ARM64 144056817154, OHOS x64 144056817196, iOS ARM64 144056817209, Android x64 144056817217 |

The successful helper contracts are not full quality or application validation.
No PR #3 native platform result or final workflow conclusion is established at
this checkpoint. No workflow control, rerun, cancellation, artifact download,
local check or Git write was performed. Only this report file is within watcher
ownership; implementation and tests remain with P5 and the coordinator.

### Updated hosted checkpoint — 2026-12-03 06:23 UTC

Main push Cloud Ubuntu `144050333631` completed **success** at `06:22:27Z`;
its log reports 291 native/helper tests (`OK`, skipped=3) and 183 application
helper tests (`OK`, skipped=3). Main Windows `144050333573` and source policy
`144050333386` remain success. Main Cloud macOS `144050333801` remains queued.
Main quality core job `144050332809` is active at step 13, `Verify full producer
payloads and install asset bytes only`; quality helper `144050333224` remains
queued. No conclusion or producer selection is inferred from the active step.

PR #3 Cloud source-policy job `144051464298` completed **success** at
`06:19:39Z`; its checkout log confirms merge `dc992a126aebf31d073f73df5edf9a38ba2d8c0c`.
Ubuntu `144051464159` and Windows `144051464184` remain success. Their native
and application helper suites passed (291 / 183 tests; Ubuntu skipped=3,
Windows skipped=1). PR Cloud macOS `144051463882` remains queued.

PR #3 Native `47047695413` has completed shared Linux x64 MIR job
`144051464016` successfully. Five native platform jobs are scheduled:
`144056817150` Android ARM64, `144056817154` OHOS ARM64,
`144056817196` OHOS x64, `144056817209` iOS ARM64, and `144056817217` Android
x64. All were queued at the latest metadata read. PR #3 Quality core
`144051463758` and helper `144051464069` remain queued. All runs continue to
report exact PR #3 head/base identities; PR #2 OHOS failure remains historical
and separate.

| Run | Latest state | Active/queued jobs |
| --- | --- | --- |
| Main Cloud `47047357083` | queued; policy, Windows and Ubuntu success | macOS `144050333801` queued |
| Main Quality `47047357035` | in progress | core `144050332809` step 13; helper `144050333224` queued |
| PR #3 Cloud `47047695396` | queued; policy, Ubuntu and Windows success | macOS `144051463882` queued |
| PR #3 Quality `47047695429` | queued | core `144051463758`, helper `144051464069` queued |
| PR #3 Native `47047695413` | in progress | shared guest success; five platform jobs queued |

These remain intermediate results, not workflow-wide acceptance. No artifacts
were downloaded and no workflow controls or local validation were performed.

### Finalized main quality and refreshed PR #3 checkpoint — 2026-12-03 06:43 UTC

Main quality run `47047357035` is completed **success**. Core-bound job
`144050332809` selected producer run `45894657258`, whose push-event head was
`a07511394cfc8a8079e226e37468c571b9d0ed1e`; it consumed exact OHOS asset
archives `15155258958` and `15155143780`. The hosted quality stages passed:
Dart format checked 46 files with 0 changed, Flutter analysis reported no
issues, and the full root test protocol completed 354 tests (334 passed,
20 skipped, 0 failed; no missing suites or unfinished tests). Quality report
artifact `application-quality-linux-x64` ID `15692172049` uploaded. Quality
helper job `144050333224` passed 101 tests. This establishes the configured
main quality result for head `5042d4c...`; the producer itself is a distinct,
older push run and is recorded as such, not relabeled as the current main head.

Main Cloud run `47047357083` remains queued overall. Source policy
`144050333386`, Windows `144050333573`, and Ubuntu `144050333631` passed;
Ubuntu ran 291 native/helper tests (skipped=3) and 183 application helper
tests (skipped=3). macOS job `144050333801` is still queued, so Cloud checks do
not yet have a workflow-wide conclusion.

PR #3 Cloud run `47047695396` completed **success**. Ubuntu `144051464159`,
Windows `144051464184`, macOS `144051463882`, and source policy `144051464298`
all passed. The Ubuntu/macOS helper suites each ran 291 native/helper tests
(skipped=3) and 183 application helper tests (skipped=3); Windows ran 291 and
183 (skipped=1 each). Hosted checkout and policy logs identify exact merge
`dc992a126aebf31d073f73df5edf9a38ba2d8c0c` for PR #3 head
`6bc7676fafe07956e9d126972c25d0c72ef0d35b`, base
`5042d4c7cdcf5aa81be73c54d3cd585cdd4dc169`.

PR #3 quality run `47047695429` completed **failure**. Helper job
`144051464069` passed 101 tests. Core job `144051463758` checked out the exact
PR #3 merge, then first failed at step 11 (`Select exact-input OHOS assets for
packaged-manifest tests`) at `06:27:28Z`:

```text
No unexpired exact-input OHOS asset archives for both root-test targets
```

Steps 15–18 (format, analysis, root tests, and finalize) then failed closed
because quality preparation did not complete. Formatting, analysis and root
tests did not execute. This is a missing matching PR #3 native producer-input
result at selection time, not an observed application format/analyzer/test
failure. The earlier PR #2 OHOS installer package-verification failure remains
a separate historical result.

PR #3 native run `47047695413` remains **in progress**. Shared guest job
`144051464016` succeeded. Latest observed platform job states:

| Target | Job ID | State | Active step |
| --- | --- | --- | --- |
| Android ARM64 | 144056817150 | in progress | 8, Build compiler, adapter and runtime package |
| OHOS ARM64 | 144056817154 | in progress | 6, Install verified OpenHarmony SDK |
| OHOS x64 | 144056817196 | in progress | 8, Build compiler, adapter and runtime package |
| iOS ARM64 | 144056817209 | in progress | 8, Build compiler, adapter and runtime package |
| Android x64 | 144056817217 | in progress | 8, Build compiler, adapter and runtime package |

The PR #3 native producer remains the only run eligible for same-event native
consumers. No platform has a terminal result at this checkpoint. No reruns,
cancellations, workflow controls, artifact downloads, local checks or Git writes
were performed. `ci-results.md` remains the watcher's only edited file.

### Live update — 2026-12-03 06:47 UTC

Main Cloud macOS job `144050333801` is now active at step 7, `Application
helper suites when committed`; the main Cloud run remains in progress. PR #3
Native Android ARM64 job `144056817150` completed success at `06:46:18Z`,
including build and runtime upload. OHOS ARM64 `144056817154`, OHOS x64
`144056817196`, iOS ARM64 `144056817209`, and Android x64 `144056817217` remain
in progress at their respective SDK/build steps. No PR #3 native workflow
conclusion yet.



### PR #3 updated-head recovery checkpoint — 2026-12-03 07:46 UTC

PR #3 is open at head `df5eed3282eb2db73fe14144a22c46e5c25e0bed`, based on
main `5042d4c7cdcf5aa81be73c54d3cd585cdd4dc169`. GitHub advertises merge
`87afd16b82e42810a4357fdabd7aa8002b9a4d3f`; its ordered parents are base then
updated head. New `pull_request` event runs report that exact head: Native
`47057652851`, Cloud `47057652665`, and Application quality `47057652634`.
The previous head `6bc7676fafe07956e9d126972c25d0c72ef0d35b` is superseded;
its producer run is not acceptance evidence for this updated head.

Cloud run `47057652665` completed **success**. Source-policy job
`144084958289`, Ubuntu contracts `144084958734`, Windows contracts
`144084958700`, and macOS contracts `144084958829` all passed. Quality helper
job `144084957967` passed. Quality core job `144084957683` remains in progress
at step 11, `Select exact-input OHOS assets for packaged-manifest tests`; no
selection outcome or quality workflow conclusion is established yet.

Native run `47057652851` has completed shared guest job `144090030902`
successfully. Five platform jobs are queued: OHOS x64 `144094943270`, Android
ARM64 `144094943296`, iOS ARM64 `144094943317`, Android x64 `144094943359`, and
OHOS ARM64 `144094943447`. No platform build result or native workflow
conclusion is established yet.

After confirming old Native run `47047695413` belonged to superseded head
`6bc7676fafe07956e9d126972c25d0c72ef0d35b`, the coordinator requested its
cancellation to release capacity for the new event. GitHub reports the old
run cancelled at `07:35:29Z`; old iOS ARM64 job `144056817209` was cancelled
during its build step. This is superseded-head recovery, not a source failure
or a result for `df5eed3`. The watcher issued no workflow controls. No
artifacts were downloaded and no local checks or Git writes were performed;
this report remains the watcher's only edited file.
### PR #3 final hosted acceptance — 2026-12-03 10:06 UTC

PR #3 head `df5eed3282eb2db73fe14144a22c46e5c25e0bed` was tested on base
`5042d4c7cdcf5aa81be73c54d3cd585cdd4dc169`. GitHub's advertised test merge
`87afd16b82e42810a4357fdabd7aa8002b9a4d3f` has the ordered parents
`5042d4c7cdcf5aa81be73c54d3cd585cdd4dc169`, then
`df5eed3282eb2db73fe14144a22c46e5c25e0bed`. The Cloud policy checkout, quality
core checkout, and both OHOS native job checkouts independently logged this
same merge SHA. The three `pull_request` runs all bind the exact head and base:

| Workflow | Run | Conclusion | Completion |
| --- | ---: | --- | --- |
| Cloud checks | `47057652665` | success | `07:44:06Z` |
| Native runtime | `47057652851` | success | `09:27:41Z` |
| Application quality | `47057652634` | success | `09:29:29Z` |

Cloud jobs all passed: source/policy `144084958289`, Ubuntu contracts
`144084958734`, Windows contracts `144084958700`, and macOS contracts
`144084958829`. Quality helper contracts `144084957967` passed all 101 tests.
Quality core job `144084957683` selected the same-event Native run
`47057652851` (`QUALITY_ASSET_RUN_ID`), downloaded and verified exact OHOS
archives `15699492878` (ARM64, SHA-256
`8683d3d72784db1f7abd521a50a2f8c88c236ba0d5a269a565d7e28e1b8e8766`) and
`15698289354` (x64, SHA-256
`e67564038326ff7034f7071e0aa5a1fb3186b2f07f4e5848d1ce07f441d39107`). The
hosted quality stages passed: Dart format checked 46 files with 0 changes,
Flutter analysis reported no issues, and the complete root test protocol
reported 334 passed, 20 skipped, 0 failed, no missing suites, and no unfinished
IDs. Quality report artifact `application-quality-linux-x64` ID
`15704645890`, SHA-256
`6712b22fe1028f2cd4c6447faa1ce29675b00685f6f3221537b942aa5512701b`.

All six Native jobs succeeded: shared guest `144090030902`, OHOS x64
`144094943270`, Android ARM64 `144094943296`, iOS ARM64 `144094943317`,
Android x64 `144094943359`, and OHOS ARM64 `144094943447`. The OHOS runtime
archives are the exact artifacts consumed above. This establishes PR #3's
hosted CI acceptance for the tested merge and head. The earlier PR #2 OHOS
installer package-verification failure remains a separate historical event;
it is not attributed to this PR #3 head.

After these green results, GitHub reports PR #3 closed and main at merge commit
`0d3c6f9bbaf87825feda8e1ba3f38fc833d63a20`. The merge commit has ordered
parents `5042d4c7cdcf5aa81be73c54d3cd585cdd4dc169` and
`df5eed3282eb2db73fe14144a22c46e5c25e0bed`. This entry is the final PR #3
watcher update. No workflow controls, artifact downloads, local checks or Git
writes were performed by the watcher.
### PR #4 first Windows helper failures — 2026-12-03 11:32 UTC

PR #4 event identity is confirmed: head
`795b569f9f2e7a7e42170f62ac0b824c85b7a208`, base
`0d3c6f9bbaf87825feda8e1ba3f38fc833d63a20`, advertised test merge
`05a908ada6cf91b8ee33c70088b77a5e13c66d66`. The merge parents are ordered
base then head. New event runs bind to the exact PR head/base: Cloud
`47091960853`, App installers `47091960724`, Application quality
`47091960676`, and Native runtime `47091961104`.

The first failures are isolated to Windows helper contracts. Cloud Windows job
`144202947971` failed at `11:12:41Z` in `Application helper suites when
committed`; its preceding native/bootstrap/provenance/package regressions
passed. Installer Windows orchestration job `144202947326` failed at
`11:11:41Z` in `Check helper syntax and regression contracts`; its Ubuntu
orchestration job `144202946633` passed. P2's triage identifies both Windows
failures as the same test-fixture issue: `zipfile.writestr` normalizes the
backslash traversal test member to a safe slash path on Windows. The expected
`RuntimeError` is therefore not raised, followed by seven canonical-exists
assertion cascades. This is a Windows helper-fixture failure, not evidence of
an OHOS production provenance/package regression. P2 owns the repair. At this
checkpoint the Cloud macOS helper job `144202947923` and Installer macOS
orchestration job `144202947332` are still queued; the parent workflow APIs
still show queued and complete logs are not available yet.

Other PR #4 checks remain in progress: quality helper job `144202947342`
succeeded, while quality core job `144202948178` is at exact-input OHOS asset
selection. Native shared guest `144202948886` succeeded; Android ARM64
`144206874618`, Android x64 `144206874500`, and OHOS x64 `144206874548` have
succeeded. OHOS ARM64 `144206874542` is active and iOS ARM64 `144206874526` is
queued. These are intermediate job results, not full workflow conclusions.

Separately, main `0d3c6f9bbaf87825feda8e1ba3f38fc833d63a20` Native run
`47082502379` is now success; main Cloud `47082502279` is success. Main
quality `47082502464` remains active in the full root test step, and main
App installers `47082502559` remains active with iOS, Android, and OHOS ARM64
jobs unfinished. Main results remain separate from PR #4 event evidence.

No workflow controls, artifact downloads, local checks or Git writes were
performed. The watcher edited only this ledger entry; source remains frozen.
### PR #4 and merged-main hosted progress — 2026-12-03 11:39 UTC

PR #4 identity remains unchanged: head
`795b569f9f2e7a7e42170f62ac0b824c85b7a208`, base
`0d3c6f9bbaf87825feda8e1ba3f38fc833d63a20`, and advertised test merge
`05a908ada6cf91b8ee33c70088b77a5e13c66d66` with ordered parents base then
head. Cloud `47091960853` and App installers `47091960724` remain queued at the
workflow level because their macOS helper jobs `144202947923` and
`144202947332` are queued. The previously completed Windows failures remain
at Cloud job `144202947971` and installer job `144202947326`; Ubuntu helper
jobs passed. No new Windows failure or source issue is observed.

PR #4 Native run `47091961104` has four successful jobs: shared guest
`144202948886`, Android x64 `144206874500`, OHOS ARM64 `144206874542`, and
OHOS x64 `144206874548`. Android ARM64 `144206874618` is also success. iOS
ARM64 `144206874526` remains queued, so no native workflow conclusion exists.
PR #4 Quality helper `144202947342` is success; core `144202948178` remains
active at step 11, exact-input OHOS asset selection. No quality conclusion is
established.

On merged main `0d3c6f9bbaf87825feda8e1ba3f38fc833d63a20`, Application quality
`47082502464` completed success at `11:32:25Z`, and Native runtime
`47082502379` completed success at `11:30:10Z`. Main App installers
`47082502559` remains in progress: six target jobs succeeded, including OHOS
ARM64 `144175147616`; iOS ARM64 `144175147290` remains active at package
verification. Main Cloud `47082502279` remains success. These main results are
separate from PR #4's pull-request event checks.

No workflow controls, artifact downloads, local checks or Git writes were
performed. The watcher edited only this ledger entry; source remains frozen.
### PR #4 failure boundary and merged-main completion — 2026-12-03 12:01 UTC

PR #4 identity remains fixed at head
`795b569f9f2e7a7e42170f62ac0b824c85b7a208`, base
`0d3c6f9bbaf87825feda8e1ba3f38fc833d63a20`, and advertised merge
`05a908ada6cf91b8ee33c70088b77a5e13c66d66` with ordered parents base then
head. The four exact PR runs still bind that head and base.

PR #4 App installers run `47091960724` is now **failure** at `11:42:40Z`.
Ubuntu orchestration `144202946633` and macOS orchestration
`144202947332` passed. Windows orchestration `144202947326` failed at
`11:11:41Z`, and matrix expansion job `144225874275` was skipped. The final
workflow failure is the same P2-owned Windows helper fixture defect already
recorded, not an OHOS production package or provenance failure. Cloud run
`47091960853` remains queued because macOS helper `144202947923` is queued,
while its Windows helper `144202947971` remains failed and Ubuntu/policy jobs
passed.

PR #4 Native `47091961104` remains in progress. Shared guest
`144202948886`, Android ARM64 `144206874618`, Android x64 `144206874500`,
OHOS ARM64 `144206874542`, and OHOS x64 `144206874548` passed. iOS ARM64
`144206874526` is active at step 8, `Build compiler, adapter and runtime
package`; no native workflow conclusion exists. Quality `47091960676` remains
in progress: helper `144202947342` passed, while core `144202948178` remains
at step 11 exact-input OHOS asset selection.

Merged main `0d3c6f9bbaf87825feda8e1ba3f38fc833d63a20` is now green for all
four push workflows. Cloud `47082502279`, Quality `47082502464`, Native
`47082502379`, and App installers `47082502559` all completed **success**.
The seven installer target jobs passed: Linux `144175147418`, Windows
`144175147752`, Android `144175147506`, iOS `144175147290`, OHOS ARM64
`144175147616`, macOS x64 `144175147585`, and macOS ARM64 `144175148008`.
Final package artifacts include `app-installer-linux-x64` `15707869214`,
`app-installer-windows-x64` `15708735171`, `app-installer-android-arm64-x64`
`15714356129`, `app-installer-ios-arm64` `15714356519`,
`app-installer-ohos-arm64` `15714850104`, `app-installer-macos-x64`
`15708148389`, and `app-installer-macos-arm64` `15709213864`.
The merged-main quality report artifact is `application-quality-linux-x64`
`15713427912`.

No workflow controls, artifact downloads, local checks or Git writes were
performed. The watcher edited only this ledger entry; source remains frozen.

### Superseded PR #4 quality timeout — head 795b569, verified 2026-12-03 14:46 UTC

Old Quality run `47091960676` completed **failure** at `13:15:21Z` for head
`795b569f9f2e7a7e42170f62ac0b824c85b7a208`. Its core job `144202948178`
checked out test merge `05a908ada6cf91b8ee33c70088b77a5e13c66d66`. The first
failure was step 11, exact-input OHOS asset selection, at `13:15:12Z`:

```text
Runtime source: {"reason": "Timed out after 120 minutes waiting for matching runtime producer", "runId": null, "status": "timeout"}
```

The selector logged producer `47091961104` as queued at `11:15:12Z` and
in progress at `11:51:46Z`. That producer eventually completed success at
`13:42:18Z`, after the consumer's bounded wait expired. Format, analysis, and
root-test steps subsequently failed closed with
`Quality prepare did not complete; no check may pass`; their actual checks
never executed. The finalizer failed too. This is a producer-wait timeout,
not an observed formatter, analyzer, root-test, or OHOS payload failure.
Helper job `144202947342` passed. This old-head result is separate from the
Windows ZIP fixture failures and from the new `49ac14d` event. The successful
old producer cannot satisfy acceptance for the changed PR head.

### PR #4 changed-head helper recovery — 2026-12-03 14:46 UTC

Current PR #4 head is `49ac14d994bf0f3b8ad0fdb5d10cda86dabe3b42`, base
`0d3c6f9bbaf87825feda8e1ba3f38fc833d63a20`. The advertised test merge is
`2560e697994ead4863337bf31c2edf5fffd867a5`; the immutable commit API confirms
ordered parents base then head. Cloud policy checkout job `144323762944`
logged that exact merge. All four new runs are attempt 1 `pull_request`
events for PR #4 with this exact head/base:

| Workflow | New run | State at checkpoint |
| --- | --- | --- |
| Cloud checks | `47126366997` | success at `14:26:09Z` |
| Native runtime | `47126367146` | in progress |
| Application quality | `47126366970` | in progress |
| App installers | `47126367016` | in progress |

Cloud policy `144323762944` and Windows/Ubuntu/macOS contracts
`144323763306`, `144323763380`, `144323763612` all passed. The Windows log
confirms 291 native/helper tests and 228 application helper tests, each
`OK (skipped=1)`; `test_ohos_zip_safety_is_checked_at_each_archive_layer`
passed. All three installer orchestration jobs also passed: macOS
`144323762787`, Windows `144323763144`, Ubuntu `144323763636`. P2 independently
read all six OS helper logs and reported 228 tests and the ZIP-safety
regression passing in each. This establishes recovery of the earlier Windows
fixture failure at the new head, not final installer acceptance.

Quality helper `144323763166` passed. Core job `144323762621` remains at
step 11, exact-input OHOS asset selection. Native shared guest `144323762795`,
Android x64 `144326132141`, Android ARM64 `144326132286`, and OHOS x64
`144326132091` passed. OHOS ARM64 `144326132312` is still finishing and iOS
ARM64 `144326132077` is building at step 8. No new-head job failure is observed.

| Installer target | Job ID | State at checkpoint |
| --- | --- | --- |
| Linux x64 | `144324240494` | success |
| Windows x64 | `144324240451` | success |
| macOS x64 | `144324240524` | success |
| macOS ARM64 | `144324240546` | success |
| Android ARM64/x64 | `144324240488` | active at native-runtime selection, step 15 |
| iOS ARM64 | `144324240367` | active at native-runtime selection, step 15 |
| OHOS ARM64 | `144324240619` | active at native-runtime selection, step 15 |

P2 owns the OHOS installer job's detailed log review. P3 retains overall
workflow and seven-target observation. The cross-app task and its Temp
worktree are outside this rollout watcher's scope. Observed watcher identity
is `newapi/gpt-6.1-sol`, reasoning `max`. No source edits, Git writes, CI
controls, local executable checks, or artifact downloads were performed.

### PR #4 final changed-head evidence — verified 2026-12-03 16:51 UTC — FROZEN

P3 recovery assignment from coordinator `w6C:p1` supersedes the previous
checkpoint's log-review split for this final entry. P3 owns only this ledger.
The recovered session environment confirms `PI_PROVIDER=newapi`,
`PI_MODEL=gpt-6.1-sol`, `PI_REASONING_LEVEL=max` and pane `w6C:p3`.
Read-only local Git inventory confirms the assigned branch and HEAD below.
The existing ledger edits and untracked `icon/` remain preserved.

#### Immutable source and final workflow conclusions

PR #4 remains **OPEN** at head
`49ac14d994bf0f3b8ad0fdb5d10cda86dabe3b42`, base
`0d3c6f9bbaf87825feda8e1ba3f38fc833d63a20`. The tested merge is
`2560e697994ead4863337bf31c2edf5fffd867a5`; the immutable Git commit API
confirms ordered parents `[base, head]`. The failed OHOS job's own checkout
log independently records the full merge at `14:25:37.7568819Z` and identifies
`Merge 49ac14d... into 0d3c6f9...`. Quality core checkout logs agree.
All four runs below are attempt 1 `pull_request` events created at
`2026-12-03T14:24:48Z` for this exact head.

| Workflow | Run ID | Final conclusion | Run `updated_at` |
| --- | --- | --- | --- |
| Cloud checks | `47126366997` | success | `2026-12-03T14:26:09Z` |
| Native runtime | `47126367146` | success | `2026-12-03T15:19:50Z` |
| Application quality | `47126366970` | success | `2026-12-03T15:21:26Z` |
| App installers | `47126367016` | **failure** | `2026-12-03T15:32:18Z` |

The six OS application-helper passes (228 tests each, with platform skips)
remain recorded in the preceding checkpoint. All three installer
orchestration jobs passed. The earlier Windows ZIP fixture failures and
quality timeout at head `795b569` remain historical, separate results.
Main `0d3c6f9` retains its separately recorded four successful push workflows;
those passes do not establish acceptance for this PR head.

#### First OHOS failure — original versus nested HAP payload

The sole failed installer target is `ohos/arm64`, job `144324240619`.
Its first failed step is **19, Build release application**, at
`2026-12-03T15:25:39Z`. The exact first error and traceback conclusion are:

```text
2026-12-03T15:25:39.3648006Z ##[error]Stage build failed; see build-failure.txt
OHOS nested HAP payload differs from the frozen original: resources/rawfile/flutter_assets/fonts/MaterialIcons-Regular.otf
2026-12-03T15:25:39.3680733Z Traceback (most recent call last):
2026-12-03T15:25:39.3747896Z RuntimeError: OHOS nested HAP payload differs from the frozen original: resources/rawfile/flutter_assets/fonts/MaterialIcons-Regular.otf
2026-12-03T15:25:39.3905297Z ##[error]Process completed with exit code 1.
```

The hosted stack binds the failure to:

```text
app_build.py:1607 <module> -> :1594 main -> :1241 build
  -> :1276 build_release -> :1123 record_ohos_products
package_installer.py:276 reconcile_ohos_hap
  -> :674 verify_ohos_pair -> :199 compare_ohos_hap_payloads
  -> :49 require / RuntimeError
```

This is the build-stage pair verification of the frozen original HAP against
the APP's nested HAP. The failing predicate compares uncompressed member size
and content identity. The hosted console does not print the two font sizes or
checksums, so the reason for the font change is unestablished.

Both package-build commands had already succeeded:

```text
2026-12-03T15:23:47.0869323Z ✓ Built build/ohos/hap/entry-default-unsigned.hap (359.3MB).
2026-12-03T15:23:48.7391873Z + .../command-line-tools/bin/hvigorw --mode project -p product=default -p buildMode=release assembleApp --no-daemon
2026-12-03T15:25:35.6539113Z > hvigor [32mFinished ::assembleApp... after 1 ms [39m
2026-12-03T15:25:35.6539553Z > hvigor [32mBUILD SUCCESSFUL in 1 min 46 s 69 ms [39m
```

The APP assembly log also records `No signingConfig found for product default`.
Successful APP assembly is established; pair payload verification failed
approximately four seconds later. The first rejected member is the font
above, rather than the permitted root `pack.info` replacement.

#### Verified stage and publication boundaries

| OHOS step | Final result | Evidence boundary |
| --- | --- | --- |
| 15, Resolve compatible native runtime | success | Finished `15:19:58Z` |
| 16, Download selected native runtime archives | success | Hosted runner acquisition finished `15:20:01Z` |
| 17, Verify and install native payload | success | Finished `15:20:03Z`; separate from application pair verification |
| 18, Prepare pinned Flutter SDK | success | Finished `15:21:53Z` |
| 19, Build release application | **failure** | HAP and APP assembly completed; original/nested payload check rejected the font |
| 20, Package and verify installer | **skipped** | No staged installer verification executed |
| 21, Finalize status, provenance and checksums | success | Ran with logged `JOB_STATUS: failure` |
| 22, Upload reports and verified packages | success | Uploaded failed diagnostics under the usual artifact name |
| 23, Upload bounded Flutter packaging inputs and provenance | success, no upload | Log says no files found in `build/app-intermediates/ohos-arm64/` |

Source review at the assigned HEAD explains these boundaries.
`package_installer.py:276` verifies the temporary nested HAP before canonical
promotion at line 278. The reported exception occurs before that promotion.
`app_build.py:1123` must return before it writes the verified build-product
record. `app_build.py:1276` records the pair before retaining intermediates.
The failed call therefore establishes neither a verified canonical HAP nor
an accepted HAP/APP pair or retained packaging-input archive.

`app_build.py:1477` defines the finalizer. With `JOB_STATUS=failure`, its
required-stage guard rejects publication, invalidates package candidates,
sets failed status and writes failure reports/checksums. It raises a new
finalization error only when the incoming job status was `success`. Thus the
successful finalizer step here records the existing failure; it does not
convert the failed job or diagnostics into an accepted installer.

#### Seven final installer outcomes and artifact metadata

Each of the six successful targets passed steps 19–23, including package
verification, finalization and upload. Job `completed_at` values below are
API job completion times, separate from upload log timestamps.

| Target | Job ID | Conclusion | Job `completed_at` |
| --- | --- | --- | --- |
| Linux x64 | `144324240494` | success | `2026-12-03T14:29:47Z` |
| Windows x64 | `144324240451` | success | `2026-12-03T14:30:59Z` |
| macOS x64 | `144324240524` | success | `2026-12-03T14:38:49Z` |
| macOS ARM64 | `144324240546` | success | `2026-12-03T14:38:41Z` |
| Android ARM64/x64 | `144324240488` | success | `2026-12-03T15:26:39Z` |
| iOS ARM64 | `144324240367` | success | `2026-12-03T15:32:17Z` |
| OHOS ARM64 | `144324240619` | **failure** | `2026-12-03T15:25:50Z` |

The installer artifacts API reports 13 unexpired artifacts: seven archives
with the `app-installer-` prefix and six selected-input archives. The OHOS
prefix names a failure report, so it does not count as a seventh accepted
installer. All hashes below are uploaded GitHub archive digests, not the
checksums of individual package files.

| Artifact name | ID | Archive bytes | Archive SHA-256 | Disposition |
| --- | --- | --- | --- | --- |
| `app-installer-linux-x64` | `15732074409` | 24,082,297 | `11485c02fe3d8a29a2b6c21b0aee932ada9126168506b0a1aa0a444b0ae162f4` | Successful hosted package verification/upload |
| `app-installer-windows-x64` | `15733026499` | 18,847,906 | `c7335cc335a11006c663be8d5d69df6e63e4de0a9448b3d40f608b5680de3c47` | Successful hosted package verification/upload |
| `app-installer-macos-x64` | `15732637837` | 19,226,172 | `56be99b53b68d26646cd2d066f9245730a6f73ca7fb298c12d62e115301f66d3` | Successful hosted package verification/upload |
| `app-installer-macos-arm64` | `15733462901` | 17,836,548 | `70134513585d5f96aaa4d4598ae9dc6002b76eea3b3e86a9ed958871ace14ea7` | Successful hosted package verification/upload |
| `app-installer-android-arm64-x64` | `15740821764` | 196,972,446 | `07c7b19b9d1a01c57f347ea3f4ed09bcd7f9d0037d9754c88560821822aaf60e` | Successful hosted package verification/upload |
| `app-installer-ios-arm64` | `15744125934` | 92,740,052 | `37ae98e2a7f816aa396a7bdc8dd31959f997d4213e4c7cc9c1cb04fcbd338705` | Successful hosted package verification/upload |
| `app-installer-ohos-arm64` | `15740272462` | 779,757 | `7294210033ed709d04986341f5617f4befab3a0b03a7dc74bde6840901e01933` | **Failed diagnostics; no accepted HAP/APP installer** |

All seven archives expire on `2026-12-17`. The six one-day packaging-input
archives expire on `2026-12-04`: Linux `15732039436`, Windows `15733001549`,
macOS x64 `15732728012`, macOS ARM64 `15734492401`, Android `15740512185`,
iOS `15745340380`. No OHOS intermediate artifact exists in this run's API
inventory, consistent with its explicit no-files upload log.

#### Native and quality success remain separate acceptance evidence

All six Native jobs succeeded: shared guest `144323762795`, iOS ARM64
`144326132077`, OHOS x64 `144326132091`, Android x64 `144326132141`, Android
ARM64 `144326132286`, and OHOS ARM64 `144326132312`. Native workflow success
establishes runtime production and does not establish the failed application
HAP/APP payload acceptance.

Quality helper `144323763166` and core-bound job `144323762621` both succeeded.
The core job explicitly consumed same-event producer `47126367146` through
`QUALITY_ASSET_RUN_ID`. Hosted logs confirm matching expected and downloaded
archive digests for OHOS ARM64 artifact `15734262953` (86,389,749 bytes,
SHA-256 `c008cbb35057c9c2ce72ab10d60bafc1f7f8f2b73ae4c9370398103fb161ec23`)
and OHOS x64 artifact `15733214250` (86,139,273 bytes, SHA-256
`9fb9ece0e167122e97923f68936a1d8570b1d37f8a814b9d257ca33f18b77df6`).
Both runtime artifacts remain unexpired until `2026-12-17`.
Actual quality-stage evidence is:

```text
2026-12-03T15:20:16.0495121Z Formatted 46 files (0 changed) in 0.21 seconds.
2026-12-03T15:20:32.9906272Z No issues found! (ran in 15.0s)
2026-12-03T15:21:21.1075611Z {"success":true,"type":"done","time":45401}
```

Quality report `application-quality-linux-x64`, artifact `15739228960`, is
333,521 bytes, SHA-256
`8f67f6a2a6631d09e2a16f0cc3436c8504ac2d2f4ff1faeb96bd1abd86e24017`,
unexpired until `2026-12-17T15:21:22Z`. Formatting, analysis and the full root
suite passed at the current merge; installer, production-signing and device/UI
acceptance retain their own boundaries.

#### Evidence access, coordinator handoff and freeze

Read-only evidence commands include:

```text
gh run list --repo azurekiln2333/qflistudio-rust --branch feat/product-rollout-20261202 --commit 49ac14d994bf0f3b8ad0fdb5d10cda86dabe3b42 --limit 10 --json databaseId,workflowName,headSha,event,status,conclusion,createdAt,updatedAt
gh api repos/azurekiln2333/qflistudio-rust/git/commits/2560e697994ead4863337bf31c2edf5fffd867a5
gh api repos/azurekiln2333/qflistudio-rust/actions/runs/47126367016
gh api repos/azurekiln2333/qflistudio-rust/actions/runs/47126367016/jobs?per_page=100
gh api repos/azurekiln2333/qflistudio-rust/actions/jobs/144324240619
gh api repos/azurekiln2333/qflistudio-rust/actions/jobs/144324240619/logs
gh run view 47126367016 --repo azurekiln2333/qflistudio-rust --job 144324240619 --log-failed
gh api repos/azurekiln2333/qflistudio-rust/actions/runs/47126367016/artifacts?per_page=100
gh api repos/azurekiln2333/qflistudio-rust/actions/jobs/144323762621/logs
gh pr view 4 --repo azurekiln2333/qflistudio-rust --json number,state,headRefOid,baseRefOid,mergeCommit,url
```

An initial job-metadata read reached its command timeout. Additional direct
metadata reads hit TLS handshake timeouts. Bounded subsequent read-only
requests recovered the required job, log, exact-head workflow rollup, commit
parents, artifact inventory and current PR state. No persistent evidence
blocker remains, and no capacity/model fallback occurred.

The first failure, exact source tuple, complete traceback chain and finalizer/
diagnostics boundary were sent to coordinator `w6C:p1` through Herdr;
delivery returned `type: agent_prompted`. This completes the assigned final
evidence append. **Ledger FROZEN after this entry. PR #4 is not ready to
merge because App installers failed.** Source repair and any CI controls
remain with the coordinator. P3 performed no local executable checks, source
changes, package-artifact downloads or Git/CI writes. Production signing and
device/UI acceptance are not established by these runs.

