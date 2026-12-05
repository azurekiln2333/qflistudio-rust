# Android identity acquisition collector — prepare-only source freeze

## Scope and ownership

This update is limited to the assigned acquisition-helper slice:

- `scripts/android_toolchain_identity_acquire.py`
- `scripts/test_android_toolchain_identity_acquire.py`
- `.trellis/tasks/12-03-cross-app-toolchains/research/android-identity-collector.md`

The frozen recipe `scripts/android_toolchain_identity_sources.json`, materializer report, identity probe, device controller/runner, workflows, shared helpers, and other workers' changes are unchanged. No local executable checks, tests, syntax checks, builds, installs, downloads, Git writes, or CI controls were run.

## Catalog host-architecture correction

The stable emulator catalog uses `<host-arch>x64</host-arch>` for
`emulator-linux_x64-16970787.zip`. The Linux machine architecture and profile
remain x86_64; the package catalog's host tag is `x64`. Do not substitute the
image archive convention `x86_64` for the emulator's exact catalog metadata.

`EXPECTED_HOST_ARCH`, `EXPECTED_HOST_BITS` and `EXPECTED_HOST_OS` record exact
per-package presence as well as spelling. `selected_archive` first requires
the selected package's frozen archive tuple: exact resolved URL, compressed
size and SHA-1. It then checks that package's exact host-field presence. A
matching host tag cannot select another URL, size or SHA-1. Unexpected fields
and missing required fields fail closed. See the recovered field map below;
Linux x86_64 is the runner requirement, not an invented catalog host tag.

The focused regression source covers:

- Acceptance of the stable emulator's `x64` catalog entry and exact frozen
  URL/size/SHA-1 projection.
- Rejection of `x86_64` as an emulator host-tag alias and rejection of a
  missing host-arch value.
- Rejection when URL, size, or SHA-1 differs despite an `x64` tag.
- Retention of the image package's x86_64 ABI without inventing archive host
  tags: both selected image archive entries omit all three host fields.

The selector applies the same exact URL/size/SHA-1-first rule to each frozen
package selection; the `x64` spelling is scoped to the emulator entry. The
recipe and materializer report remain unchanged.

These are authored source regressions only. They were not executed here.

## Pending hosted evidence

The helper is prepare-only. Its eventual GitHub-hosted invocation remains:

```text
python scripts/android_toolchain_identity_acquire.py prepare \
  --recipe "$GITHUB_WORKSPACE/scripts/android_toolchain_identity_sources.json" \
  --profile api29-x64 \
  --java-home "$JAVA_HOME" \
  --sdk-root "$RUNNER_TEMP/qfli-android-identity-sdk" \
  --work-root "$RUNNER_TEMP/qfli-android-identity-work" \
  --output-dir "$RUNNER_TEMP/qfli-android-identity-output"
```

The exact pinned recipe fixes the SDK root; the helper requires that path to
match and requires all SDK/work/output roots to be new and confined below the
actual `RUNNER_TEMP`. The future hosted run must still establish that the
selected catalogs and archives match the frozen inputs, that the official
manager installs the selected packages and generates its own metadata, and
that all installed payload bytes/modes and source identities match. No VM boot,
identity approval, native ABI suite, Next UID, or availability result is
established by this change.

## Current source hashes

Hashes are read-only source identities, not test or hosted-run results:

- `scripts/android_toolchain_identity_acquire.py` —
  `502fca746edd3b72c2de67bb9ee5bcb03e3207c14b05a4172fb781b8f8f218a9`
  (83,572 bytes).
- `scripts/test_android_toolchain_identity_acquire.py` —
  `4461b2623474665cdc773d2593d20e4a4cf153543bd678f062b60a23da715770`
  (72,416 bytes).
- This report — hash recorded after writing.
- Frozen `scripts/android_toolchain_identity_sources.json` —
  `932ee4002ff4fad56137a46a54f5472caa6af6b7af05dc052fbc6b2da7d62e3e`.
- Frozen `scripts/android_toolchain_device_runner.c` —
  `44840121549124fdb60a5a514dfaaab5c26303e07131affa3378bc6982aa9d1d`.

Coordinator review is requested for the exact three owned files. Preserve the
stated hosted-only validation boundary; no result here claims the helper or its
focused regressions passed execution.

## Recovery baseline and review disposition

This recovery preserved the saved helper (65,340 bytes, SHA-256
`c611cd48a57893a952bcc8973de75d70b13a9f8d305938635c3974bf46b79fd6`)
and test source (5,023 bytes, SHA-256
`3d6fbf177a9eebf5d0a9e193a1ac46974e2cd6d6e065175b34699faaca0eb206`).
The five original catalog tests remain. They now assert the actual absence
map rather than the superseded universal x86_64 assumption. No earlier WIP
section was silently dropped; this report extends the host-architecture note
into the full helper handoff.

P4's complete earlier-snapshot review was read through `herdr agent read
w6C:p4`. The recovery corrects its nine actionable source findings: catalog
host fields, rich archive record comparisons, doubled bootstrap path,
SDK/component path bases and missing return data, root closure, license input,
reference rebasing, descendant cleanup and persisted/redacted diagnostics.
This disposition is an implementation/source statement, not P4 approval of
these new hashes. Independent review of this exact freeze and hosted results
remain prerequisites.

Frozen inputs remain recipe SHA-256
`932ee4002ff4fad56137a46a54f5472caa6af6b7af05dc052fbc6b2da7d62e3e`
and materializer report SHA-256
`51eeb1607094fa651927e7ce345df3a1f953a134e7ed6b207362477973ddeb11`
(coordinator-identified commit `0be0b01`). Identity probe stays at the supplied
`e73fa01` freeze; gate fix `dae27c7` is not edited. Read-only current probe
source SHA-256 is
`3e4b39e114d972b10dab90626e9d2ef8fad912d4cb379bd0d20a70d6289e527a`.
The recipe, materializer report, probe, device runner/controller, workflows,
shared helpers, P2/P3/P4 sources and icon remain outside P5 ownership.

### Exact catalog field map

P4 supplied this retained-source confirmation without a new fetch. Its SDK
catalog response is dated December 4, 2026, 19:24:07 GMT, response SHA-256
`b0ccf11722c8c3bc558557462c6ce199ef3a02dc60df24762076b596b0f7e809`.
The response identity is historical reviewer evidence, not an archive hash or
proof of what a future hosted fetch will contain.

| Frozen package archive | host-os | host-arch | host-bits |
| --- | --- | --- | --- |
| Command-line tools build 17093898 | `linux` | absent | absent |
| Stable emulator build 16970787 | `linux` | `x64` | absent |
| Platform-tools 37.0.3 | `linux` | absent | absent |
| API 29 Google APIs x86_64 rev 13 | absent | absent | absent |
| API 35 Google APIs ps16k x86_64 rev 5 | absent | absent | absent |

`None` in each code map requires absence; it is not a wildcard. Image
`type-details/abi=x86_64` is not archive `host-arch`. No selected archive has
`host-bits=64`. The tuple-first selector still requires exactly one matching
archive. Final revision, channel 0, license ref/text, closed dependencies,
duplicate fields/packages and XML entity/doctype checks remain enforced.

## Final callable and command-line API

The public callable is unchanged:

```python
prepare(recipe, profile, java_home, sdk_root, work_root, output_dir, *, root=ROOT)
```

The only CLI subcommand is `prepare`, with exactly the existing required
flags `--recipe`, `--profile`, `--java-home`, `--sdk-root`, `--work-root` and
`--output-dir`. Profiles remain `api29-x64` and `x64-16k`. No execute, accept,
boot, ABI, promote or identity-generation flag exists. `main` returns zero
only when preparation returns; the script reports expected failures on stderr
and exits one. Existing invocation above remains the intended hosted entry.

`prepare` requires explicit absolute source/input/output paths, a GitHub-hosted
Linux x86_64 runner and a byte-identical recipe at `ROOT/scripts/...sources.json`.
SDK root must equal the recipe literal. SDK, work and output roots must be
new, unlinked, mutually disjoint, strictly below actual `RUNNER_TEMP` and
nonoverlapping with source or prepared Java in either ancestry direction.
Source capture requires HEAD equal to `GITHUB_SHA`, a valid repository/ref,
allowed event, positive run ID/attempt, job and workflow source ref, clean
committed scripts/CI/workflow trees, and exact Git blob/raw source identities.
Hard-linked explicit source files are rejected. Capture runs again before
success, and the complete source record must remain identical.

## Materialization and byte/mode bindings

1. Record prepared Java's complete unlinked runtime inventory, executable and
   version command. Require it unchanged after version capture and preparation.
   The external runtime is observed, not pinned or approved by this helper.
2. Fetch both primary catalogs and four selected archives independently on the
   runner. Exact HTTPS Google URLs, no proxies/redirects/content encoding,
   declared size, published SHA-1 and the one published emulator SHA-256 remain
   mandatory. Missing publisher SHA-256 is labeled hosted-derived, never
   manufactured as a publisher digest. The richer download record is retained;
   equality rechecks explicitly project only its captured size and SHA-256.
3. Validate ZIP original spelling before normalization. Require
   `orig_filename == filename` and no NUL or even a single backslash. Reject
   absolute/drive/traversal names, wrong roots, duplicate/case-colliding or
   implicit-directory collisions, file-prefix collisions, links/special modes,
   encryption, unsupported compression and archive bomb/count/byte bounds.
   Require Unix creator/type and explicit nonzero ordinary POSIX modes.
4. Extract with exclusive regular-file writes into fresh reference storage.
   Archive identities are rechecked before/after extraction. Preserve payload
   bytes and explicit file/directory modes. Capture original complete reference
   inventories (including root/directory modes) before invoking any SDK tool.
5. Materialize the complete command-line-tools distribution at
   `WORK/bootstrap/cmdline-tools`; its executable is exactly
   `WORK/bootstrap/cmdline-tools/bin/sdkmanager`. Check the full original
   distribution before and after version capture, before and after install,
   during final checks, and record its unchanged status at finalization. Do
   not copy only a launcher, invent a cache, or rebaseline modified references.
6. Invoke that official manager with recipe arguments in order followed by
   exactly the selected four-package list. Environment uses explicit Java,
   SDK and work-private home/Android/AVD locations. Shared `command_environment`
   is reused read-only; ambient tokens, proxies, loaders and JVM overrides are
   not forwarded. There is no alternate manager or legacy metadata writer.
7. Parse actual manager-installed component `package.xml`: one exact path,
   final revision, license and dependencies. Permit the official explicit
   `obsolete="false"` attribute, not arbitrary attributes or obsolete packages.
   Verify exact `source.properties` revision text. Retain both original files.
8. Compare every installed archive payload to its original reference by one
   explicit component-relative path basis, size, SHA-256 and mode. Explicit
   archive directory modes also match. Rechecking a mutated reference against
   its original captured inventory happens before comparison; changing both
   reference and installed payload cannot establish a new baseline. Only
   manager-generated `package.xml` may be added when absent from the archive.
   Missing/extra payload and directories fail, never repair themselves.
9. Require root closure against all four already-verified closed component
   inventories. Check each subtree is still identical before pruning it from
   root bookkeeping traversal. Account for all ancestors and one licenses
   directory; reject every extra package, alias, root file, license or special
   entry. Root `packages.xml` is optional because official evidence does not
   establish universal emission. If present, parse its exact selected package
   closure/revisions and retain its identity. Optional `repositories.cfg` is
   inventoried. Neither file is generated by the collector. Per-component
   real `package.xml` and generated license records remain mandatory.
10. Run only `emulator -version` and `adb version`, twice each, with absolute
    selected executables. Compare original raw text between repeats; redact
    only publication. Check the complete installed SDK against the same
    pre-command baseline before/after every call. Recheck SDK, Java, source,
    archives and original reference inventories before returning success.

No VM, adb server, ABI test, compiler/native producer, device command or probe
executes in this preparation. No SDK/package mismatch is normalized away.
Official SDK manager uses live repositories; installed-payload equality does
not prove that its own fetched compressed ZIP stream equals the separately
observed comparison ZIP. A repository race fails preparation.

## Bounded command, license and cleanup contract

`run_bounded` keeps its raw stream bytes in memory for strict UTF-8 decoding,
license matching and exact repeat checks. It persists only redacted bounded
stdout/stderr plus `command-NNN.json` on success or failure. Spawn failure also
gets an explicit failed command record. Records distinguish original stream
size/hash from saved redacted diagnostic size/hash, underlying command status,
supervisor status, timeout, overflow, reap, pipe EOF and descendant cleanup.
Install/version report streams are redacted too; raw stdout is not published.

License input requires SHA-256-bound catalog terms before the child starts.
Cumulative prompt occurrence counts act as consumed state: an unchanged prompt
never queues a second response. Permit at most one known review prompt and one
known acceptance prompt. Require the normalized complete pinned terms before
acceptance, handle split prompts, flush the bounded `y\\n` response before
closing stdin, and reject genuine repeated/unrecognized prompts. No blanket
`--licenses` or fabricated acceptance file is used. License authorization for
the hosted invocation remains the coordinator's prerequisite.

A separate non-execing Python supervisor is the owned Linux session/group
leader and `PR_SET_CHILD_SUBREAPER`. It forks/execs the official launcher but
retains its own stable PID/start/executable identity for guarded signals. It
reaps the command and all adopted descendants, including descendants that
close stdout/stderr or create a new session. Direct unreaped children cannot
have their PIDs reused before supervisor reaping; cleanup signals only those
children. Survivors after launcher exit are terminated with bounded escalation
and make the command fail even if cleanup succeeds. Timeout/overflow and
unexpected exceptions request supervisor cleanup, then wait. Forced supervisor
termination, absent/malformed status, unknown descendant state, missing EOF or
unconfirmed reap cannot become a pass. This is process supervision, not a
sandbox against a hostile same-UID process or arbitrary external host mutation.

Bounds remain explicit: 16 MiB catalog/XML, 2 GiB compressed archive, 12 GiB
expanded archive, 8 GiB member, 10,000 members per ZIP, 2 MiB per command stream,
32 commands, 16 MiB aggregate command-log admission budget, 512 MiB auxiliary
evidence budget and Java 20,000 entries/4 GiB. Downloads and commands have wall
clock bounds. Failure retains existing and partially generated owned trees for
inspection; there is no recursive cleanup/deletion of SDK/work/output/source.

## Observation report and failure boundaries

`OUTPUT/android-sdk-preparation.json` is schema 1, purpose
`prepare_only_sdk_observation_not_accepted_identity`. Success is only
`prepared_observation_only`, completed stage `sdk-materialized-and-verified`.
It includes source/run identities, Java, catalogs and selected elements,
license source evidence, independent archive/plan/original reference records,
bootstrap/install commands, generated manager metadata, complete component and
SDK inventories, repeat version observations and bounded log filenames.

All acceptance fields remain false: `runtimeExecuted`, `abiSuiteExecuted`,
`identityAccepted`, `deviceExecuted`, `diagnosticExecution`, `nextUidExecuted`
and `availability`. There is no expected-identity output or promotion receipt.

Bootstrap finalization is part of success, not informational-only evidence.
Reference drift or an inventory/manifest read error sets `status=incomplete`,
removes `completedStage`, records `bootstrapUnchangedAtFinalization=false`,
`failedStage=bootstrap-finalization` and a redacted `error`, writes the report,
and raises `RuntimeError`. A normal report is returned only after finalization.
If preparation already failed, preserve its original exception, `failedStage`
and `error`; add the secondary `bootstrapFinalizationError` without replacing
the original failure or marking success.

Invalid guards/source/fresh-path inputs fail before output creation. Once the
fresh output root is owned, initialization and later failures finalize an
`incomplete` report with `failedStage`, redacted error and retained logs. The
output must not be reused. Failed commands retain their own diagnostics even
when preparation cannot proceed. Filesystem failure while writing evidence is
a failure, not an accepted observation. No report claims deletion-based cleanup
of an SDK. Process cleanup is separately recorded by command supervision.

## Hosted regression source and remaining prerequisites

The test module calls the hosted guard at import before fixtures/mocks/processes.
There are 50 authored test methods with additional subtest matrices. None ran
in this recovery. They cover:

- Exact catalog tuple and actual per-package host-field presence, missing and
  invented fields, final revision/channel/dependency/license drift and duplicate
  package/archive/revision records.
- Frozen recipe source location/bytes, fresh/disjoint/source/Java confinement,
  symlink/hardlink/special-file inventory, traversal and origin refusal.
- ZIP `orig_filename` NUL truncation using actual patched ZIP bytes, one/two
  backslashes, strict roots/types/modes, case/prefix/implicit-directory clashes,
  encrypted/unsupported-compression/creator cases and byte/count bounds.
- Rich archive identity projection, changed archive before extraction,
  component-relative mapping, generated-versus-archived metadata, payload/mode/
  directory drift, extra/missing files and simultaneous reference/install
  mutation.
- Official metadata path/revision/license/obsolete checks without repair, root
  subtree closure, optional root packages metadata, extra file/package and
  post-verification component mutation.
- Real hosted Python subprocesses for launcher exec, split/once-only license
  responses, wrong/repeated terms, timeout/output overflow/nonzero/invalid
  UTF-8, redaction, inherited/closed-pipe session-escaped descendants and
  explicitly unconfirmed cleanup. These are fixture process tests, not SDK
  executions.
- Both full prepare profiles using real tiny ZIP/XML/filesystem inventories
  and mocks only at network, prepared Java, workflow source and SDK tool
  boundaries. The manager fixture creates synthetic metadata only in runner
  temporary test storage. Tests assert exact install argv/bootstrap path,
  four selected packages, six fetches, repeated version calls, false acceptance
  flags and failure reports for download/install/metadata/payload/bootstrap/
  extra-package/version/source/Java mutation. Initialization refusal preserves
  pre-existing sentinel input and performs no tool operation.

Coordinator-hosted discovery can run `python -m unittest discover -s scripts
-p test_android_toolchain_identity_acquire.py` on a GitHub-hosted Linux runner
with the normal hosted environment. This is a pending procedure, not a run
record; P5 has no CI-control authority. No local imports, syntax/format checks,
tests, analyses, installs, downloads, build/artifact generation or Git writes
were performed. No task pointer changed. Model/provider was not changed or
fallen back; read-only environment showed `newapi/gpt-6.1-sol`.

Actual prerequisites still open:

1. Review these exact helper/test/report bytes independently; coordinator owns
   committing/integration and hosted invocation at an immutable source SHA.
2. Execute the full regression source on the hosted Linux runner. No pass
   count, run ID or job conclusion exists for this freeze yet.
3. Supply and explicitly record an approved prepared JDK/runtime/setup receipt,
   license acceptance authorization and enough disk/time for four downloads,
   independent references and the manager's own fresh installation.
4. Confirm actual official catalog/archive roots, modes, executable/JAR closure,
   sdkmanager/Java compatibility, license prompts and generated metadata. Root
   bookkeeping not covered by the closed policy requires reviewed source
   evidence, not an invented file or generic exclusion list.
5. Perform two independent clean hosted observations for both profiles and
   compare raw-derived archive identities, full installed bytes/modes/metadata,
   original version text and source/run/attempt identities. Review publisher
   SHA-256 absence separately from derived checksums.
6. Obtain device fingerprint/page size, special-file feasibility/mount evidence,
   private device/process cleanup and expected-identity review through the
   separately owned frozen probe/controller path. Then obtain ABI, Next UID,
   PackageManager/signer, gate/promotion and availability evidence. None is
   supplied or enabled by preparation, mocks, source review or this report.

SOURCE READY means the three owned sources are ready for exact-snapshot
review/hosted validation. It does not mean tests passed, the SDK was acquired,
identity was accepted, a device ran, or product availability changed.

## Two-fix review follow-up — encoding and finalization

This follow-up changes only the same three owned paths. It preserves the nine
repairs, exact prepare callable/CLI and all false runtime/device/acceptance/
availability fields. No shared workflows, native/device sources, other helpers
or other reports changed. No watchdog interaction occurred.

The prior coherent freeze remains historical evidence, not the current source:
helper SHA-256
`766faa6a07949f21ede6737bde1175906464a4b502e453c4f3e80a9ac9fec34c`
(76,209 bytes), tests
`3b87484400087bfb22ffd529b097b06ea220094383443a7c928e47be7da6afa7`
(50,543 bytes), report
`a497187988b68e3474d54fc5cab785a95c71f8e3d13e920a3bfbc63bcf620b35`
(21,380 bytes). Current helper/test hashes are in the source-hash section;
the final report's own hash is provided separately after saving it.

### Encoding-aware declaration refusal

`parse_xml` now performs an Expat preflight over the original bounded bytes.
Its `StartDoctypeDeclHandler`, `EntityDeclHandler` and
`ExternalEntityRefHandler` refuse DTD/entity processing before
`ET.fromstring`. The XML decoder, not an ASCII substring search, determines
encoding. Malformed XML and unsupported declared encodings fail closed in the
preflight. Valid supported encodings still reach the unchanged tree parser.
Catalog reads, component `package.xml` and optional root `packages.xml` all use
this one local guard. Source bytes, hashes and evidence remain unchanged.

Three new hosted-only regression methods cover internal DTD/entity and
external DTD vectors encoded as UTF-8, UTF-16 with BOM, UTF-16 LE/BE without
BOM, UTF-32 LE/BE, ISO-8859-1 and Windows-1252. Every XML entry point must
raise before its mocked `ET.fromstring` is called. Additional vectors cover
standalone malformed entity declarations and an unsupported encoding. Safe
UTF-8/UTF-16/ISO-8859-1 package metadata remains a positive parsing vector.
An unsupported encoding may be rejected as unsupported; it is never accepted
merely because the raw bytes do not contain ASCII declaration markers.

### Finalization is a mandatory success gate

The old finalizer only set `bootstrapUnchangedAtFinalization=false` while an
already prepared report could still return successfully. It now rejects drift
and ordinary manifest/inventory read exceptions with the existing diagnostic
failure shape described above. There is no success return inside the main
try block; the sole success return follows finalization and report writing.
The official-manager and original-reference checks earlier in preparation
remain in place. A secondary finalizer error does not mask a pending original
preparation exception.

Two new hosted-only regression methods extend the existing full prepare
fixture. They inject drift or `OSError`/`RuntimeError`/`ValueError` only after
the final normal image-reference check has returned, immediately before the
finalizer reads the bootstrap. Both profiles must raise and persist an
incomplete report without `completedStage`. The fixture verifies that the
finalization injection was reached, checks its stage/diagnostics and retains
all false acceptance flags. Combined install-failure/finalization-failure
vectors verify that the exact original install exception and stage survive.
Existing success cases also require a true finalization result and no failed
stage. These fixtures are test source, not executed acquisition evidence.

### UNRUN hosted commands and review status

All commands below are **UNRUN**. Execute only on a GitHub-hosted Linux x86_64
runner with normal hosted environment fields. P5 did not import, parse, check,
compile or execute this Python source locally and did not invoke CI controls.

Focused encoding regression source:

```text
python -m unittest discover -s scripts -p test_android_toolchain_identity_acquire.py -k XmlDeclarationRefusalTests
```

Focused finalization regression source:

```text
python -m unittest discover -s scripts -p test_android_toolchain_identity_acquire.py -k finalization
```

Complete collector regression source, including the preserved earlier repairs:

```text
python -m unittest discover -s scripts -p test_android_toolchain_identity_acquire.py
```

No hosted run/job result exists for these new hashes. Independent exact-hash
review, real hosted regression results and the materializer/device prerequisites
above remain pending. At the two-fix checkpoint the four further findings below
were still open. The next section records their saved implementation and authored
regression disposition. Source readiness does not approve SDK acquisition or
accepted identity.

## Four-repair regression completion — 2026-12-05

The coordinator transferred sole write ownership of these three paths after
P5 preserved its draft. The production helper stayed byte-identical to that
handoff: SHA-256 `502fca746edd3b72c2de67bb9ee5bcb03e3207c14b05a4172fb781b8f8f218a9`.
This completion edits only the test source and this report. All earlier DTD,
encoding, finalization and original-error preservation vectors remain present.
No local executable validation, Git write, CI control, download or watchdog
interaction occurred.

### Diagnostics before truncation

`redact` handles unfinished PEM private-key blocks and short GitHub token
prefixes. `diagnostic_bytes` applies redaction before its publication bound.
If either command stream overflowed its capture bound, both saved streams
contain only the bounded omission marker. This avoids publishing an unsafe
prefix whose credential terminator was outside the retained bytes.

Two portable test methods cover complete and incomplete PEM input, short token
prefixes, ordinary text preservation and bounds of 1, 8 and 96 bytes. A new
Linux subprocess fixture emits an incomplete private block beyond the capture
limit and a token prefix on the other stream. It asserts both omission files,
the overflow marker and raw-prefix provenance. This is authored fixture source,
not an observed execution result.

### Complete license presentation

`presented_license` requires one exact `android-sdk-license` header, matching
delimiter lines, complete authorized terms after whitespace normalization, and
one acceptance prompt on the same captured stream. A substring of a longer
agreement is insufficient. `run_bounded` refuses affirmative input on overflow,
unknown prompts and repeated reviews or acceptances.

Two portable test methods cover both permitted header forms, LF/CRLF and
whitespace normalization, partial/prefixed/suffixed/repeated terms, another
license, `1/2` header, duplicate presentations/prompts, bare terms, missing or
mismatched delimiters, and a prompt before its presentation. The existing real
Linux prompt fixture now supplies the required complete envelope, emits the
acceptance colon separately, and asserts one review and acceptance plus the
normalized terms hash. The failure fixture now uses framed wrong terms and a
framed duplicate prompt so those specific branches are reachable.

### Verified SDK baseline and repeated source fences

`bind_sdk_snapshot` reconciles the complete pre-version snapshot with the
already verified component inventories and manager metadata. It checks hashes,
sizes, file modes, component and child-directory modes, exact file/directory
closure and manager-bookkeeping hashes. The later version commands compare
against that same snapshot; they cannot establish a replacement baseline.

One portable method exercises eleven snapshot mutations against unchanged
verified records. A full prepare fixture injects six installed-file/directory
mutations after component verification and before the first full SDK snapshot.
Each must fail at `sdk-root-closure` before an emulator or adb command runs.

The full-prepare source fixture now contains exactly eleven independent source
captures: the initial capture, the initial version fence, both sides of each
of four version commands, and the final source fence. A successful fixture
asserts eleven calls. A separate matrix changes each later capture in turn and
asserts failure at that capture, with incomplete output and all acceptance flags
false. The previous two-value iterator could fail with `StopIteration` before
these branches or the finalizer; it is no longer used.

### Controller environment and exact version observations

`controller_version_environment` uses the existing gate/controller environment
plus explicit `ANDROID_HOME` and `ANDROID_SDK_ROOT`. It does not prepend the
Java/bootstrap-manager path or retain ambient Java/AVD/loader/token settings.
The observed emulator and adb executables remain absolute, with exact version
arguments. Each tool's two observations must match stdout and stderr separately.
A value requiring redaction is rejected as an exact identity observation.

The portable environment method asserts equality to the shared environment and
absence of ambient overrides. The existing manager-environment test now derives
path expectations from its explicit `Path` objects, preserving the Windows
spelling instead of assuming POSIX separators. Both successful profile fixtures
assert absolute argv, cwd, timeout and exact command environment, plus repeated
raw output files, their sizes/hashes and equal pre/final SDK snapshots. Three
negative fixtures change version text, move identical combined text to the other
stream, or emit a value that requires redaction. Each must fail during version
observation.

### Freeze and hosted follow-up

The source-hash section above identifies this coherent helper/test snapshot.
The report's final raw SHA-256 is sent separately after saving, avoiding a
self-referential hash. `50` is a source inventory count of authored test methods,
not discovery or execution output. Linux-only process/path cases remain marked
with their existing platform guards.

Run the complete collector suite through the existing GitHub-hosted Cloud
discovery after committing these sources. No workflow invokes real acquisition
in this slice. Independent exact-byte review, hosted regression results,
prepared Java/license authorization, actual official-installer observations,
two-run identity comparison and all device/Next acceptance gates remain pending.
