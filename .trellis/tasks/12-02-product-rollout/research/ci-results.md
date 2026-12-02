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
