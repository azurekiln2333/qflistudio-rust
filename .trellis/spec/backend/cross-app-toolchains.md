# Rust cross-app toolchain contracts

## Authority and execution

The adopted Next contract is commit
`67b384e0be946af43796852ceb920f15ee0b5c42`, design blob
`40c81bc0e2da3c9339ecaab8c0069627d92c637a`. Read exact Git objects when
comparing behavior. Proposed amendments do not change this authority.
The source-level ABI/root ACK is recorded in the cross-app task's
`research/native-root-review.md`; it is not execution evidence.

All builds, tests, analyzers, dependency preparation and package inspection run
on GitHub-hosted runners. Source review does not close the hosted or Next-UID
acceptance gates. Keep the approved Core pin until its authorized green wave;
preparation-only Core source receipts are not consumer pins.

Amendment 4 requires decoded `engine`, `Archive.id` and delivered artifact
`id` values to match `[\x21-\x7e]{1,64}` completely. Count decoded characters,
preserve exact case/punctuation and compare opaque identities. Never derive
paths, URIs or shell expressions from these IDs. Separate path, command,
session, version and digest grammars remain unchanged. Implemented owner
boundaries require the hosted A45 vectors; empty profiles do not exercise an
engine or artifact-producing capability.

## Android lease package boundary (amendment 5)

### Scope and signature

Apply this rule to the existing request `lease.packageName` and its echoed
`accepted.lease.packageName`. No fields, event types, versions or error codes
change. The parser returns a correlatable envelope only after lexical checks.

### Contract

After JSON decoding, require a complete match of
`[A-Za-z][A-Za-z0-9_]*(?:\.[A-Za-z][A-Za-z0-9_]*)+` and 3..223 UTF-8 bytes.
Preserve decoded case and spelling. Do not trim, normalize, percent-decode,
truncate, impose per-segment limits or add a keyword blacklist. Amendment 4's
opaque-ID grammar does not apply to package names.

### Validation and error matrix

| Condition | Required outcome |
| --- | --- |
| Missing, wrong-type, malformed or oversized name | Preaccept rejection: no stdout/JSONL, fixed raw stderr <=4096 bytes including LF, exit 2, no action |
| Valid name differs from Next selection | Parser accepts syntax and echoes the exact lease; Next owns identity rejection before launch |
| First accepted lease differs from host expectation | Host/Core correlation failure with cleanup and no success |
| Later action/owner semantic failure | Correlated structured error after accepted |

### Good, base and bad cases

`a.b`, `A.B0_`, `a.class` and a valid 223-byte name are accepted syntax.
An escaped `\u0061\u002eb` has the same decoded identity as `a.b`.
`android`, `a..b`, `a._b`, a trailing LF, non-ASCII or a 224-byte name reject.
The separate 200-character release `testApk.applicationId` limit is unchanged.

### Required assertions

Run A46 vectors on GitHub-hosted runners: 222/223/224-byte boundaries, escaped
equivalents, segment starts, punctuation/control/Unicode refusal, wrong types,
decoded duplicate keys, case distinction and valid different lease echo.
Keep portable syntax tests separate from Next catalog/identity/correlation and
real driver preaccept side-effect checks. No boundary-name APK is required.

### Wrong and correct patterns

Wrong: use a prefix match, Unicode `\w`, count JSON escape spelling, or reject
a syntactically valid name because it differs from a compiled package identity.
Correct: validate the complete decoded ASCII value, count its UTF-8 bytes and
preserve the envelope for the existing separate identity/correlation stages.

## Module and generated inputs

`android/toolchain/` is an independent one-project Android application build.
It must never evaluate the parent Flutter settings. Its application ID is
`com.azurekiln.qfli.rust.toolchain`; the editor IDs stay unchanged. The release
candidate is unsigned, has no Android code/components/permissions and contains
both arm64-v8a and x86_64 in one APK. Native extraction and retained native
symbols preserve the verified input bytes. Actual APK inventory, native hashes,
alignment and metadata types still require hosted verification.

`toolchain/capabilities.json` is the sole human-maintained capability source.
The initial profiles are empty and unavailable. The actual Core generator at
the authorized immutable pin produces and checks canonical bytes. Do not add
a local serializer, a fallback source, placeholder driver or generated digest.
Missing source, generator, receipt or native input fails preparation.

`prepare_inputs.py` consumes a complete confined staging directory below
`RUNNER_TEMP`. It verifies both original selected runtime payload roots through
the existing exact-source selector and payload verifier. Original shared
libraries must retain their selected hashes. A separately built genuine PIE
driver is verified through the single owner function
`scripts/toolchain_driver_build.py::verify_driver_build(stage, selection,
root=ROOT)`. The module must not duplicate that receipt schema or install a
permissive substitute while the implementation is absent.

Explicit manifest/capability digests anchor the staged documents. Both ABI
driver hashes and all ten compiled limits must agree with the installed
manifest. Closed bounded inventories reject undeclared or missing data and
libraries, linked/special paths and unsafe ELF inputs. Data layout must equal
the original selected producer layout. Copy verified bytes into a fresh
generated tree, recheck destination hashes, and publish only a complete tree.

The seven Android metadata values must be actual strings. Emit generated
`<string>` resources and reference them through `android:value="@string/..."`.
`android:resource` returns integer resource IDs and is not equivalent. Literal
scalar-looking values such as `1`, `true`, or `1.23` cannot establish string
typing. Preserve exact metadata text, including the empty JSON strings `[]`
and `{}`. A future expansion of admitted strings must also handle Android
resource quoting/escaping. XML fixture assertions do not replace a compiled
APK and PackageManager string-type check.

### Installed Android metadata diagnostic

For the installed check, build the separate `android/toolchain-probe` project
from the same committed checkout, run and attempt as the diagnostic candidate.
Test-sign copies of the extension and probe with the explicit ephemeral
certificate. Retain the original unsigned APK digest separately.

Invoke the self-targeted component
`com.azurekiln.qfli.rust.toolchain.probe/.MetadataProbeInstrumentation`
with `-e qfliExpectationB64 VALUE`. Encode the frozen expectation as unpadded
Base64URL over strict UTF-8 JSON, up to 65,536 decoded bytes. Bind the seven
expected strings to the module's generated projection before installation.
The full input fields and result bindings are in the task's
[`android-metadata-probe.md`](../../tasks/12-03-cross-app-toolchains/research/android-metadata-probe.md).

| Input or observation | Required result |
| --- | --- |
| A semicolon separator, unknown escape, raw string control, unpaired surrogate, or duplicate decoded key | Reject before constructing the framework decoder. Return `expectation_json_syntax` with `packageManagerQueried=false`. |
| Installed metadata such as `1`, `true`, `[]` or `{}` | Read each value using `Bundle.get`. Require a Java `String` and exact text equality. A coerced value or resource ID fails. |
| Package, signer, installed file or source identity differs from the expectation | Fail the diagnostic. Preserve the bounded result and the original expectation digest. |
| Both PackageManager reads and all checks succeed | Require instrumentation code `-1`, a single bound `qfliMetadataProbeResult` with status `passed`, seven matching strings and `packageRechecked=true`. |

Run the production grammar vectors with JDK 17 on a GitHub-hosted runner.
On both API 29 and API 35, start from a complete valid installed baseline and
mutate one field or separator at a time. Require the specified failure stage.
An adb exit code of zero also occurs when instrumentation returns failure.
The controller must parse the instrumentation result and enforce its watchdog.
Extension runtime, Next UID and availability each require separate execution
evidence.

## Unsigned Android APK static audit

### Scope and signature

Apply the audit after isolated module assembly and before publishing a diagnostic
candidate. The caller supplies explicit expected-document and Android-tool
document digests. The callable is:

```python
verify_apk(apk, stage, expected_file, expected_sha256,
           android_tools_file, android_tools_sha256, output_dir, *, root=ROOT)
```

`stage` is exactly `root/android/toolchain/build/generated/verified-toolchain`.
It is the generated module tree, distinct from the original native-input stage.
The output directory must be fresh below `RUNNER_TEMP`; the report basename is
`toolchain-apk-static-verification.json`. Run only on a GitHub-hosted Linux runner.

### Inputs and result contract

Bind the current source identity and closed source-object inventory to the
expected document. Bind the module, driver and native-selection receipts,
manifest/capability digests, version, both ABI inventories and selected producer.
Reuse the real module projections and native-byte verifier. Verify the prepared
`aapt2` and `zipalign` paths, executable modes, sizes and hashes against the
explicit Android-tool document. The candidate recipe selects Build Tools 36.0.0.

Success is `unsigned_candidate_static_verified_not_runtime_accepted`, with
`signing="unsigned"`. These fields must remain false: `runtimeExecuted`,
`deviceExecuted`, `nextUidExecuted`, `packageManagerStringTypesVerified` and
`availability`. Compiled metadata string checks are distinct from installed
`PackageManager` checks. Final byte inventories must still match after the tools
finish. The caller must bind the actual saved report as well as the returned
object before marking its candidate audited.

### Validation and error matrix

| Condition | Required result |
| --- | --- |
| Wrong generated root, document digest, source object or receipt | Reject before acceptance |
| Missing ABI, changed native/asset bytes, DEX, components or permissions | Reject the APK |
| Scalar metadata, `android:resource`, alias or nondefault string configuration | Reject compiled metadata |
| Signing block, signature member, undeclared entry, opaque ZIP gap or trailing bytes | Reject the archive |
| Tool timeout, stream overflow, invalid UTF-8, nonzero exit or unconfirmed process cleanup | Reject tool evidence |
| Source, APK, stage, input document or prepared tool changes during audit | Reject final result |

Tool parsers consume original strict UTF-8 stdout. Keep stderr separate. Persist
only independently redacted diagnostics, bounded to 2 MiB per stream. Each tool
has a 120-second deadline. Do not feed redacted or partial output to the parser.

### Good, base and bad cases

Good: a complete unsigned dual-ABI APK matches the generated module and all
external digests, then passes actual manifest/resource and 16-KiB alignment
inspection. Base: seven default string resources retain exact `[]` and `{}`
text. Bad: the raw extraction stage is passed as generated output, an extra
archive entry is ignored, or a successful returned dict replaces a missing file.

The only permitted VCS metadata is
`META-INF/version-control-info.textproto` containing exactly
`generate_error_reason: NO_SUPPORTED_VCS_FOUND` plus LF. Keep the 46-byte
payload pinned; do not broaden the `META-INF` allowlist.

### Required hosted assertions

Run `python -m unittest discover -s tool/ci -p test_toolchain_apk.py -v` and
the existing full helper discovery. Cover source-derived typed AAPT output,
closed unsigned ZIP inventories, input mutation and bounded original/redacted
stream separation. Then assemble the real candidate and invoke the prepared
Build Tools. Authored fixtures and source review do not establish tool execution,
device execution, Next UID acceptance or promotion.

### Wrong and correct patterns

Wrong: equate compiled string references with installed raw `Bundle.get` String
values, or mark availability from static audit. Correct: retain static audit
identity and run the separate installed metadata, native and Next-UID gates.

## Native ownership and acceptance

The standalone driver dynamically consumes the same selected Miri session ABI
as the product. It supports only the separately proved Miri run and real
nonexecuting analysis actions. A shared library renamed to the driver filename
does not satisfy PIE execution. No rustc/cargo command or artifact-compilation
capability is introduced.

The reviewed additive constructors retain ABI-1 layouts and old behavior.
Explicit staged project/sysroot descriptors constrain compiler reads; the
isolated snapshot-run path must not create guest temporary files in the input
snapshot. Android uses its verified per-ABI descriptor flags and no-follow
regular-file reads. Existing OHOS behavior and compiler limits stay intact.
Next owns the complete bounded snapshot and the supervisor's confirmed process
and output-stream cleanup. An adapter return does not release a Next lease.

Candidate build, driver receipt, native runtime, hosted action execution,
Next-UID gate, promotion and signing are separate proofs. Missing gate/uploader/
verifier pins cannot be replaced by an empty profile or source-review ACK.

## Android shell-UID native diagnostic

### 1. Scope and trigger

Use `scripts/android_toolchain_device.py` for hosted execution of the unchanged
native C suite on the two reviewed Android x64 profiles. This diagnostic checks
the native ABI under shell UID 2000. Installed PackageManager and Next UID
acceptance remain separate gates.

### 2. Signatures

```text
android_toolchain_device.py resolve --output-dir FRESH [--run-id ID]
android_toolchain_device.py run --profile api29-x64|x64-16k \
  --sdk-root SDK --ndk NDK --expected-identity COMMITTED_JSON \
  --selection SELECTION --downloads DOWNLOADS --work-root FRESH \
  --output-dir FRESH --serial EXPLICIT_SERIAL
android_toolchain_device.py cleanup --work-root WORK --output-dir OUTPUT
```

### 3. Contracts

All executable modes require GitHub-hosted runner identity and `RUNNER_TEMP`.
Actual run and cleanup require Linux. The committed expected identity binds a
separate immutable review object, complete image/emulator/platform-tools file
inventories, exact property/version text and the observed device fingerprint.
The controller cannot turn its own newly observed bytes into approved pins.

Reuse the selected producer's original hashes for every native/sysroot leaf.
Use the inspected compiled wrapper hash for that one new executable. Verify
closed local and remote inventories before and after the suite. The including
wrapper checks UID/page/SELinux/fixtures and invokes the original C suite in
the same process. Require actual 4096-byte pages on API 29 and 16384-byte pages
on the API 35 profile. Accept one terminal NUL in the SELinux context read;
reject embedded/repeated NUL or whitespace instead of trimming it.

Bind the private adb server, VM and remote process to recorded PID/start/group
identities. Confirm remote reap/drain, native completion and owned VM/server
cleanup before setting diagnostic execution flags. Cleanup recovery cannot
upgrade an earlier failed run or invent the original wait/EOF acknowledgements.
`nextUidExecuted` and `availability` remain false.

### 4. Validation and error matrix

| Condition | Required outcome |
| --- | --- |
| Missing reviewed identity, changed SDK/tool bytes or source/run drift | Reject before native execution |
| Missing, extra, linked, wrong-mode/owner or changed deployed leaf | Reject against the original frozen inventory |
| Covering fixture mount has `nodev`, wrong-owner file is unreadable, or actual device node cannot be opened | Fail the complete diagnostic; no skipped fixture pass |
| Lost adb, timeout, output overflow, reused process identity or uncertain cleanup | Retain failure diagnostics and stop only confirmed owned processes |
| Suite and all identity/fixture/cleanup checks pass | Record shell-UID diagnostic evidence only |

### 5. Good, base and bad cases

Good: a reviewed installed image and exact producer complete the real suite
with pre/post inventory equality and confirmed cleanup. Base: portable helper
tests exercise the source contracts without claiming native execution. Bad:
accept matching freshly computed hashes of substituted files, remount a
`nodev` fixture mount or label a cleanup-only retry as successful execution.

### 6. Tests required

Run `python -m unittest discover -s scripts -p test_android_toolchain_device.py -v`
on the hosted helper matrix. Keep only explicit per-case platform skips.
Assert postcapture byte drift, exact adb argv, terminal-NUL transport, closed
remote inventory, real mount-option parsing and lost-transport cleanup.
Cleanup fixtures must supply the actual `Device` constructor's `tools.adb.path`
so tests reach the intended transport seam. The real two-profile Android runs,
readable wrong-owner file, openable character device and cleanup evidence are
additional acceptance requirements.

### 7. Wrong and correct patterns

Wrong: successful helper tests, mknod metadata or a surviving PID are sufficient
device proof. Correct: execute the unchanged native suite with usable real
fixtures, match the original inputs and require both process and stream cleanup.

## Driver lifecycle and producer boundary

### 1. Scope and trigger

Apply this contract to `native/toolchain_driver/src/{driver,events,process,runtime}.rs`,
the native header collector and the module's selected-runtime consumer.
It preserves exact producer bytes and cancellation results across output draining.

### 2. Signatures

The driver loads `qfli_miri_create_analysis_with_project`,
`qfli_miri_create_snapshot_run` and `qfli_miri_toolchain_output_status`
from the selected adapter. `qfli_toolchain.h` defines these optional symbols;
the ABI version, legacy headers and old layouts remain unchanged.
The sole receipt verifier is `verify_driver_build(stage, selection, root=ROOT)`.

### 3. Contracts

The producer stages `qfli_toolchain.h` only when its source is a regular file.
Reject a link or non-file at that path. When the selected producer's native
tree matches the current source, require the additive header and compare its
raw bytes. Historical producer acceptance retains the two legacy headers;
the consumer inventory contains exactly the headers required for that producer.

After cancellation or deadline, drain and discard text and latch output
truncation. If a JSON frame has started, finish it within the original deadline
before writing a terminal event. Do not grant a new timeout grace period.
Expected stop-related Interrupted/TimedOut writes do not replace cancelled/130
or timeout/124 with protocol_error. Join the worker and finish active poll/cancel
calls before final queries and session destruction. Continue draining during
destruction, close the capture writers, then flush the bounded decoders.

A driver receipt validates source/input consistency. Rehashing a substituted
binary and rewriting its receipt does not independently prove its provenance.
The external manifest digest must be trusted by the same-run producer/gate;
manifest projection binds both driver hashes and compiled limits. Promotion
still requires the independent candidate and gate receipt.

### 4. Validation and error matrix

| Condition | Required result |
| --- | --- |
| Current-native producer lacks or changes the additive header | Reject selected payload |
| Header source is a link or non-file | Reject producer staging |
| Cancellation with pending partial UTF-8 output | Drain/drop, retain cancelled/130 |
| Original deadline expires while writing | No grace period or new text frames |
| Driver and receipt change but manifest digest stays fixed | Reject manifest projection |
| Manifest changes too but externally supplied digest stays fixed | Reject manifest digest |
| Hosted library tests pass | Record library evidence; runtime/device flags stay false |

### 5. Good, base and bad cases

Good: an exact current producer delivers all three headers and unchanged native
bytes. Base: a compatible historical producer retains its original two-header
inventory. Bad: admit a changed PIE through a self-recomputed receipt alone.

### 6. Required assertions

Hosted header regressions cover missing/matching/drifted current headers and
historical compatibility. Driver tests include cancellation through all five
partial UTF-8 decoders, deadline expiry and an already-started frame with a
real 4096-byte pipe. Keep the complete `--lib --locked --offline` suite, including
all A46 parser cases. Real Android C/PIE, API29, 16-KiB and Next-UID execution
remain separate required gates.

### 7. Wrong and correct patterns

Wrong: treat a cancellation write error as protocol_error or start a fresh
terminal timeout. Correct: discard stopped text, preserve the cancellation
outcome, and finish any started frame only within the original deadline.
Wrong: call a self-rehashed receipt independent binary authentication.
Correct: retain the trusted external digest and same-run candidate/gate proof.

## Hosted regression requirements

### Committed driver source and lock

#### 1. Scope and trigger

Apply this boundary to standalone driver builds and hosted library tests.
Candidate lock generation remains an explicit preparation operation. Normal PR
checks test the delivered `native/toolchain_driver/Cargo.lock` directly.

#### 2. Signatures

`capture_driver_source(root)` returns a frozen `DriverSourceIdentity` containing
the checkout root, commit, crate tree, runtime input objects and sorted file
records. Each record retains its Git mode/blob, size, SHA-256 and raw bytes.
`stage_source(root, work, expected=expected)` returns `work/source` after copying
and verification. `verify_staged_source(root, source, expected)` returns only
after the checkout and staged tree match that same captured identity.

#### 3. Contracts

Capture once before tool preparation or Cargo execution. Require hosted guards,
HEAD equal to GITHUB_SHA, exact input objects, a clean source inventory and a
committed standalone lock whose packages match the reviewed adapter lock.
Preserve raw bytes and executable modes. Reject extra files and directories,
including ignored Cargo configuration, links and hardlinks. Scratch must be
fresh, confined below RUNNER_TEMP and separate from source and build inputs.

Check the same identity before and in `finally` after fetch, test discovery,
library tests and each ABI build, then again before receipt creation. Never
replace the expected identity with a new scan of changed inputs. Keep generated
configuration, Cargo cache and build outputs outside the copied source tree.
Release builds retain their existing consumer `source_context`, source-record
and receipt checks. Ordinary fork PR tests retain the separate producer policy.

#### 4. Validation and errors

| Condition | Required result |
| --- | --- |
| Missing, uncommitted or changed lock/source | Reject before Cargo |
| Extra, missing, linked or changed copied input | Reject the stage |
| HEAD, input objects or GITHUB_SHA change | Reject captured identity |
| Cargo succeeds or fails after changing source | Reject; create no successful receipt |
| Committed-lock library tests pass | Library evidence only; runtime/device flags remain false |

#### 5. Cases

Good: one committed crate and lock are copied, checked and tested with isolated
cache/output directories. Base: unchanged source is still verified after a
failed Cargo command. Bad: regenerate a candidate lock during normal PR tests,
or rehash modified scratch bytes and treat them as the original baseline.

#### 6. Required assertions

Hosted helper regressions cover exact inventory and bytes, ignored Cargo config,
links, modes, copy substitution, source/lock drift and changed Git identities.
Mock mutations during successful and failed fetch or either ABI build must
prevent receipt creation and preserve the original expected identity.
The workflow runs `cargo fetch --locked`, then discovery and the complete
`cargo test --lib --locked --offline` suite with ignored tests included. Require
nonempty parser discovery and record both parser and complete library counts,
committed lock blob/size/hash, source tree and input objects. Actual Android PIE,
ABI execution, PackageManager and Next-UID acceptance remain separate gates.

#### 7. Wrong and correct patterns

Wrong: copy a crate without checking its destination, or validate only the
checkout after compiling altered scratch sources. Correct: compare both trees
to immutable committed bytes before and after every command using one identity.

### Android C compile gate

#### 1. Scope and trigger

Run the compile-only gate in the existing native-runtime Android matrix after
NDK installation. Retain ordinary fork PR producer support. Consumer selection
still rejects fork payloads independently.

#### 2. Signature

The existing native-runtime Android matrix invokes
`python scripts/android_toolchain_gate.py compile --native-host <target>
--ndk <pinned-ndk> --work-root <fresh-runner-temp> --output-dir <diagnostics>`
after NDK installation. Each leg compiles the complete committed
`toolchain_abi_test.c` with its target's API29 clang. Both arm64 and x64 must
pass; a fixture or a skipped leg does not establish native compilation.

#### 3. Contracts

Reuse the pinned NDK verification and both-target header assertions. Bind
source/run/attempt, input Git objects, header/compiler hashes and probe bytes.
Reject non-PIE output, wrong machine/interpreter, unsafe 16-KiB LOAD or RELRO
layout, executable stack, and dependencies lacking matching API29 NDK stubs.
Keep the compiler argv explicit and preserve the verified NDK tool aliases.

Use fresh disjoint scratch and diagnostic directories. Checkout diagnostics
stay below `build/native-ci/logs`; never admit a runtime payload directory,
even when the checkout itself is under `RUNNER_TEMP`. Only bounded redacted
logs and the identity report enter diagnostic uploads. Probe binaries and
header assertion objects stay in runner scratch. Existing native archives
and product targets retain their original inventory.

Success means `compiled` / `compile-only`. Reports keep `runtimeExecuted`,
`deviceExecuted` and `probeExecuted` false. Failures after report creation
retain their stage and bounded diagnostics, and fail the native job. Earlier
checkout, identity or directory preflight failures retain the bounded console
diagnostic from the failed command. Runtime-library layout and actual Android
execution require separate evidence.

#### 4. Validation and errors

| Condition | Required result |
| --- | --- |
| Fork PR with exact producer checkout and input identities | Compile; retain separate consumer rejection |
| Checkout drift, dirty source or invalid source/run identity | Fail preflight with retained diagnostic |
| Wrong NDK/header, unsafe ELF or compiler failure | Fail with stage report and bounded logs |
| Both target compiles pass | Compile evidence only; execution flags stay false |

#### 5. Cases

Good: both target legs compile the same committed C suite using verified NDK
inputs. Base: each target uses fresh scratch. Bad: bypass source identity to
admit a fork, substitute a fixture for real clang, or upload the probe as runtime.

#### 6. Required assertions

Cloud checks explicitly require both helper files and run
`python -m unittest discover -s scripts -p test_android_toolchain_gate.py -v`
on all three helper operating systems. Preserve pipeline failure and logs.
Mocked orchestration tests do not replace either real target compilation.

#### 7. Wrong and correct patterns

Wrong: reuse application consumer authorization to reject a native fork build.
Correct: bind producer checkout and source objects, then let the unchanged
consumer enforce its own policy. Wrong: claim all preflight failures create a
helper report. Correct: retain bounded command diagnostics before that report.

### Module input regressions

Cloud checks must explicitly discover the module suite on its Ubuntu, Windows
and macOS helper matrix:

```text
python -m unittest discover -s android/toolchain -p test_prepare_inputs.py
```

Require the suite file before discovery and preserve command failure through
log piping. Include module Python sources in the hosted syntax inventory.
Cover repository capability-source delivery independently of temporary mock
fixtures, scalar-looking metadata strings, exact byte copies, source/run/attempt
and driver projection rejection, unsafe paths/ELF/inventories, and missing
prerequisites. The actual Core CLI, native ABI/descriptor probes, compiled APK
and two-APK execution gates remain additional hosted obligations.

## Module preparation boundary

### Scope and trigger

Apply this boundary whenever the independent module consumes staged generated
assets and native payloads. It prevents packaging unbound local bytes or
publishing a partial verification output.

### Signatures

The hosted CLI is `python android/toolchain/prepare_inputs.py --input-dir
<stage> --output-dir <generated> --manifest-sha256 <digest>
--capabilities-sha256 <digest> --core-dir <checkout> --dart <executable>`.
Gradle requires the corresponding explicit properties
`qfliToolchainInputDir`, `qfliToolchainPython`, `qfliToolchainCoreDir`,
`qfliToolchainDart`, `qfliToolchainManifestSha256` and
`qfliToolchainCapabilitiesSha256` before preparing inputs.

### Input and output contract

Require `GITHUB_ACTIONS=true`, `RUNNER_ENVIRONMENT=github-hosted`, an existing
`RUNNER_TEMP`, and equal approved `CORE_REF`/`APPROVED_CORE_SHA` inputs.
The stage contains `assets/qfli-toolchain/{manifest.json,capabilities.json,data/}`,
`jniLibs/{arm64-v8a,x86_64}/`, `native-runtime-source.json`,
`native-runtime/{android-arm64,android-x64}/` and `native-driver-build.json`.
The source capability document remains at repository `toolchain/capabilities.json`.
Generated output includes verified copied inputs, a manifest, seven typed string
resources and `verification.json`. Its status is
`package_inputs_verified_not_device_accepted`; both runtime/device flags are false.

### Validation and error matrix

| Input condition | Required outcome |
| --- | --- |
| Missing capability source, Core CLI or driver verifier | Fail before output publication |
| Wrong digest, producer source/run/attempt or native inventory | Reject staged inputs |
| Symlink, special file, unsafe path or non-PIE driver | Reject staged inputs |
| Manifest driver hashes or compiled limits differ from receipt | Reject projection |
| Core canonical bytes differ | Fail the real Core `--check` |
| Every input agrees | Atomically publish copied bytes and verification report |

### Good, base and bad cases

A good preparation uses real generated inputs and the exact selected runtime
plus driver receipt. The base source declares both profiles unavailable and
requires the same packaging evidence. A bad preparation substitutes mocked
receipt data or invents a driver to make the empty profile buildable.

### Required assertions

The hosted suite reads the actual repository capability source, checks closed
types and both empty profiles, and proves failed preparation publishes no new
output. Compare copied bytes, all seven typed metadata values, both driver hashes
and compiled limits. Actual Core/ELF/Gradle/device execution needs its own evidence.

### Wrong and correct patterns

Wrong: use `android:resource` for metadata or treat fixture-generated capability
bytes as the repository source. Correct: reference generated typed strings with
`android:value` and check the versioned human-maintained source with the actual
approved Core canonicalizer.

## Android SDK preparation observations

### Scope and trigger

Apply this contract to `scripts/android_toolchain_identity_acquire.py`. It
materializes the committed SDK selection on hosted Linux x86_64 and records
observations. It does not boot a VM or produce an accepted device identity.

### Signatures

The callable is `prepare(recipe, profile, java_home, sdk_root, work_root,
output_dir, *, root=ROOT)`. The CLI takes `prepare --recipe <file> --profile
<api29-x64|x64-16k> --java-home <directory> --sdk-root <directory> --work-root
<directory> --output-dir <directory>`. All paths are explicit absolute paths.

### Contracts

Require the committed recipe digest and source objects, clean acquisition
source trees (`scripts/`, `tool/ci/`, `.github/workflows/`),
`HEAD == GITHUB_SHA`, complete workflow/run/attempt identity and the hosted
runner environment. SDK/work/output directories must be new, disjoint and
under `RUNNER_TEMP`; the SDK path must also match the recipe. Record the
external prepared Java runtime's bytes and version without treating that
observation as an approved Java pin.

Verify selected catalog/archive tuples and preserve reference inventories.
The official SDK manager must generate installed metadata. Reconcile the
complete SDK snapshot with verified component inventories and manager metadata
before invoking either version command. Keep this baseline fixed. Use absolute
emulator/adb executables and the controller's pre-AVD environment, then require
two equal stdout/stderr observations per tool. Recheck source and SDK around
each observation.

Write `android-sdk-preparation.json`. Success has
`status=prepared_observation_only`; `runtimeExecuted`, `abiSuiteExecuted`,
`identityAccepted`, `deviceExecuted`, `diagnosticExecution`, `nextUidExecuted`
and `availability` remain false. Bootstrap finalization is a mandatory success
gate, including when its inventory cannot be read.

### Validation and error matrix

| Condition | Required outcome |
| --- | --- |
| Encoded DTD/entity declaration or unsupported XML encoding | Reject before tree parsing |
| Missing/repeated license frame or changed complete terms | Refuse affirmative acceptance input |
| Baseline differs from verified component or manager bytes | Reject before version execution |
| Source/SDK drift or unequal repeated stdout/stderr | Fail observation |
| Bootstrap drift or final inventory read failure | Persist incomplete status, remove completion marker and raise |
| Existing failure plus finalization failure | Preserve original failure and record secondary diagnostic |
| Command overflow or incomplete credential text | Omit overflow prefixes; redact before bounding saved diagnostics |

### Good, base and bad cases

A good preparation compares the complete framed license to the authorized
catalog terms using the declared whitespace normalization. The base case
records SDK observations with every acceptance flag false. A bad case accepts
an authorized substring inside additional terms or adopts a changed SDK tree
as the new baseline.

### Required assertions

The existing Cloud `scripts/test_*.py` discovery runs the collector regression
suite. Preserve both-profile complete preparation fixtures, encoding-aware XML
negatives, license envelope and split-prompt cases, baseline drift, exact tool
environment/argv, unequal repeated streams, finalization failures and bounded
redaction tests. Linux supervisor tests remain Linux-only. These tests do not
establish real acquisition, two-run identity agreement or device execution.

### Wrong and correct patterns

Wrong: truncate raw output before redacting it, or return success before the
bootstrap finalizer. Correct: redact complete retained diagnostics, omit unsafe
overflow prefixes, and return only after mandatory finalization succeeds.
