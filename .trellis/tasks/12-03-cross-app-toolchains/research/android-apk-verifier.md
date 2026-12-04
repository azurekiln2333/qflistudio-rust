# Android toolchain APK static verifier

Date: 2026-12-05. Status: SOURCE REVIEW COMPLETE; executable verification UNRUN.

The reviewed source has no confirmed blocker within this static-verifier slice.
This report records the frozen implementation and its hosted acceptance work.
It does not claim an assembled APK, successful tool invocation or device result.

## 1. Ownership and frozen source

P4 owns the helper and tests. The reviewer owns only this report.
The reviewed files were read back without edits or local executable checks.

| Source | Bytes | SHA-256 |
| --- | ---: | --- |
| tool/ci/toolchain_apk.py | 56784 | 74769f62d5a95f9a601b91cd84efd43578a28e7d0ff655a26151a267a6c08dfa |
| tool/ci/test_toolchain_apk.py | 38485 | 8ebc8ada8ec0af6155b40fddc9be892d51d18b037a798602a693fe7bdff5c6d2 |

The report covers source behavior at these bytes. P5 producer integration
prerequisites remain separate from findings against this verifier.
No module, native, producer, workflow, probe or device source changed here.

## 2. Scope and callable handoff

The verifier audits an unsigned universal diagnostic APK for
com.azurekiln.qfli.rust.toolchain. It binds these immutable inputs:

- Contract: 67b384e0be946af43796852ceb920f15ee0b5c42.
- Core: 97cad7ed134f6f9f3f1dae00a1a4a51586b4a524.
- Generated module stage and final candidate APK.
- Caller-supplied expected-document and Android-tool-document SHA-256 values.

Exact callable at tool/ci/toolchain_apk.py:886:

    verify_apk(
        apk: Path, stage: Path, expected_file: Path, expected_sha256: str,
        android_tools_file: Path, android_tools_sha256: str,
        output_dir: Path, *, root=ROOT
    ) -> dict

Exact CLI shape at tool/ci/toolchain_apk.py:966:

    python tool/ci/toolchain_apk.py verify
      --apk ABS_CANDIDATE
      --stage ABS_ROOT/android/toolchain/build/generated/verified-toolchain
      --expected ABS_EXPECTED_JSON
      --expected-sha256 HEX64
      --android-tools ABS_ANDROID_TOOLS_JSON
      --android-tools-sha256 HEX64
      --output-dir FRESH_ABS_REPORTS_STATIC_AUDIT

The capitalized arguments are documentation placeholders. The standard producer
handoff uses a fresh candidate/reports/static-audit output directory. The
function enforces freshness, confinement and disjointness, not that basename.
It writes toolchain-apk-static-verification.json beneath the output directory.

The hosted-runner guard precedes callable input reads, directory creation and
subprocesses. Verification requires Linux. All paths are explicit and absolute.
The stage must be the final android/toolchain/build/generated/verified-toolchain
directory beneath the supplied source root. APK and input documents are beneath
RUNNER_TEMP. Output is fresh beneath RUNNER_TEMP, disjoint from source, stage,
input documents, candidate and prepared tools. Link traversal is rejected.

## 3. Expected document and trust boundary

The expected document has exactly these fields (toolchain_apk.py:50):

    schema, source, sourceObjects, contractSha, coreSha, packageName,
    version, versionCode, apk, manifestSha256, capabilitiesSha256,
    moduleVerification, driverBuildReceipt, nativeRuntimeSource,
    nativeProducer, assets, nativeFiles

Schema is 1. The apk, moduleVerification, driverBuildReceipt and
nativeRuntimeSource values each contain exactly {size, sha256}.
The nativeProducer value contains exactly {runId, runAttempt, sourceCommit}.
The source value contains exactly {repository, commit, ref, event, runId,
runAttempt} and is checked against the current hosted environment, HEAD and
clean source inputs. The sourceObjects map contains exactly these Git identities:

    native
    scripts
    .github/workflows/native-runtime.yml
    tool/ci
    android/toolchain
    toolchain
    pubspec.yaml

Assets are sorted {path, size, sha256} records beneath assets/qfli-toolchain/.
Native files are sorted {path, abi, kind, size, sha256} records at
lib/<abi>/<basename>. Both arm64-v8a and x86_64 are mandatory. Each ABI has
exactly one driver PIE named by the module's DRIVER constant and its closed
shared-runtime set.

The explicit expected-document digest is the caller's external input anchor.
The verifier consumes final module receipts and hash projections. It does not
rerun Core generation, runtime selection or driver compilation. These operations
belong to the producer. The static result does not independently authenticate
source-to-binary provenance or establish a promotion authority.

## 4. Generated module boundary

The implementation loads the actual android/toolchain/prepare_inputs.py and
reuses its manifest validation, pubspec version, regular-tree inventory,
metadata projections, ELF validation and shared-dependency policy
(toolchain_apk.py:258). It does not introduce a capability serializer.

The final module report has the exact key set:

    schema, status, packageName, manifestSha256, capabilitiesSha256,
    coreRevision, contractSha, nativeRuntimeSourceSha256, nativeDriverBuildSha256,
    runtimeExecuted, deviceExecuted, nativeProducer, abis, version, versionCode

The status must be package_inputs_verified_not_device_accepted. Both execution
flags must be false. Pins, producer identity and input digests must match.
The generated manifest and seven-string resource XML must equal the real module
projections. The stage has a closed file set: generated manifest, string resource,
verification.json, declared assets and declared JNI bytes. Native manifest rows
must equal the expected rows. ELF types and dependency closure are checked.
Asset layout, counts and byte bounds reject undeclared data and private ELF data.

This stage validation consumes the producer's final inputs. It does not create
placeholder drivers or turn empty capability profiles into availability.

## 5. Prepared Android tools

The diagnostic candidate recipe supplies Build Tools 36.0.0 explicitly:

    {schema: 1, buildToolsVersion: "36.0.0",
     aapt2: {path, size, sha256}, zipalign: {path, size, sha256}}

The verifier's generic schema accepts a numeric dotted buildToolsVersion;
it does not hardcode 36.0.0 (toolchain_apk.py:408). Each tool must be the exact
absolute, regular, executable, non-linked file under the actual ANDROID_SDK_ROOT
or ANDROID_HOME at build-tools/<version>/<tool-name>. Its size and hash must equal
the supplied identity. There is no tool download or latest-version discovery
fallback. The four invocations are:

    aapt2 dump badging APK
    aapt2 dump xmltree --file AndroidManifest.xml APK
    aapt2 dump resources APK
    zipalign -c -P 16 4 APK

## 6. Bounded tool capture and diagnostic separation

The capture_tool function returns original strict UTF-8 stdout. Stderr remains
separate from parser input (toolchain_apk.py:535). Real execution uses Linux
Popen, start_new_session=True, DEVNULL stdin, two pipes and a selector loop.
Each verifier invocation has a 120-second deadline and a 2-MiB bound per stream.
Success requires both EOFs, bounded process wait, exit code 0 and valid UTF-8.
Overflow, deadline, wait timeout, nonzero exit and invalid UTF-8 reject partial
output before parsing it as a successful tool dump.

On exceptional incomplete execution, cleanup kills the owned process group
with SIGKILL, closes pipes and waits at most five seconds. Cleanup timeout
rejects the operation. Normal success requires pipe EOF. Failed capture closes
pipes after killing; this source review does not claim complete descendant
drain evidence for those failure paths.

The _tool_log function writes only separately redacted diagnostics. It handles
complete and unclosed private-key blocks, bounds persisted UTF-8 log bytes to
2 MiB and creates logs exclusively. An overflowed partial stream is omitted.
Original tool output is not persisted. Shared ci_support.run behavior is unchanged.

## 7. Compiled manifest and resource checks

Typed AAPT parsing distinguishes the unnamespaced platformBuildVersionName,
which accepts numeric 16 or quoted exact "16", from Android
compileSdkVersionCodename, which must be string "16" (toolchain_apk.py:711).
SDK values are compile 36, minimum 29 and target 36. Strict root/application
attributes reject permissions, components and code.

All seven metadata entries must use android:value string references.
The android:resource attribute, scalar metadata and aliased resource IDs are
rejected. The resource table must contain exactly one seven-entry string type
with only the default configuration and exact projected values. This proves
the parsed compiled-string representation only. PackageManager raw Bundle.get
String verification remains a separate API29/API35 probe gate.

## 8. Unsigned archive and exact payload

Archive bounds are 4 GiB of APK bytes, 100,000 members, 8 GiB of expanded bytes
and 64 MiB for each bounded metadata input (toolchain_apk.py:438).
The closed archive permits declared assets/native files plus only:

    AndroidManifest.xml
    resources.arsc
    META-INF/com/android/build/gradle/app-metadata.properties
    META-INF/version-control-info.textproto

No broad META-INF allowance exists. DEX, JAR, class, Flutter, extra ABI and
signature entries are rejected. Duplicate names, case collisions, unsafe
paths and special file modes are rejected. Local/central flags, names, sizes
and CRC agree. Preamble, opaque gaps, trailing bytes, APK Signing Blocks and
ZIP64 local fields are rejected. Zero-filled ZIP alignment extra data is allowed.
Declared asset and native member hashes equal expected and generated bytes.
Compiled metadata and app-metadata.properties are bounded and read for CRC;
the properties file's content is not pinned to a fixed payload.

The VCS metadata must instead equal these exact 46 bytes, including LF:

    b"generate_error_reason: NO_SUPPORTED_VCS_FOUND\n"

SHA-256: 38d377afa76b6364e5bf551cf4ffec1a881a46102a0047f523fbf148e0df6928.
No alternate VCS record or broad generated-content exemption is accepted.

## 9. Source-derived external evidence

The coordinator supplied these immutable AGP tools/base identities:

- Commit: 33f80b8e257848d9769246ba06637565d1bf6b16.
- Task blob: 4b8046bc0748677a7fb852dbe63e26da5dd9424c.
- Test blob: 4aa3965008899d4ba0e78d5cf71ea2f2177cdb5f.

The exact upstream task/test paths were not supplied with this handoff.
They are not reconstructed here. P2 recovered the following immutable AAPT2
references and the coordinator relayed them for this report:

- Repository: platform/frameworks/base, tag android-16.0.0_r1.
- Commit: 99b01a65cc4c104933788b3143285ab6bae65827.
- Tree: 667eabe80eb4251d8a67da9bd694fd87afad322a.

| Path under tools/aapt2/ | Blob | Source evidence |
| --- | --- | --- |
| Debug.cpp | 9ef8b7dc99478897af38ea3771fc5e564d4ead32 | Lines 493–535: URI/quoted raw XML. Lines 764–803: unqualified resource rows. Lines 890–910: package header. |
| ResourceValues.cpp | 723cfc0e035bec8cdb7d7faddf51881232a5cfa4 | Lines 171–211: resource references. |
| link/ManifestFixer.cpp | 382b088e4bbad579c61a0f1fb3c98f2f438b9d86 | Lines 790–816: namespaced compile versus unnamespaced platform attributes. |
| link/XmlReferenceLinker.cpp | aec7ceb82c0fa95d39839f3c97c80621ebba623e | Lines 62–104: namespace lookup/default. |

These are upstream source identities, not an executed Build Tools 36 identity.
The authored printer/linker fixtures are source-derived examples. They are not
actual Build Tools 36 dump output or hosted tool execution evidence.

## 10. Result and final mutation fences

Success uses status=unsigned_candidate_static_verified_not_runtime_accepted
and signing=unsigned (toolchain_apk.py:920). These five fields remain false:

    runtimeExecuted
    deviceExecuted
    nextUidExecuted
    packageManagerStringTypesVerified
    availability

The report retains package/version, pins, APK identity, both input-document
digests, prepared-tool identities, source/sourceObjects, manifest/capability
hashes, native producer and module/driver/runtime receipt identities.
Success adds archive counts, metadata IDs/exact values,
compiledStringValuesVerified, native inventory,
zipAlignment={verified:true,pageSizeKiB:16,alignmentBytes:4} and
compiledManifestPurityVerified=true.

Before success, the verifier rechecks APK, input documents, the entire generated
stage, prepared tool bytes and current source identities. Errors after the report
scope begins retain failed status and a bounded redacted error in finally.
Preflight runs before output creation, so early failures do not all produce this
JSON report. Hosted workflow logs must retain those preflight diagnostics.

## 11. Authored regressions and required hosted evidence

The test source declares 31 tests: 6 AAPT source-form tests, 8 archive tests,
8 capture tests and 9 verifier tests (test_toolchain_apk.py:130). All are UNRUN.
The existing Cloud application-helper discovery selects tool/ci/test_*.py
on Ubuntu, Windows and macOS. This assignment does not change workflows.
The explicit focused hosted command is:

    python -m unittest discover -s tool/ci -p test_toolchain_apk.py -v

Coverage includes exact metadata types/default strings, closed ZIP inventory,
exact VCS LF bytes, source and document anchors, final generated-stage path,
native closure, byte drift, signing/gap/trailing rejection, original/redacted
stream separation, strict UTF-8, both stream limits, deadlines, wait failures,
nonzero exits, private-key redaction and final source/input/tool mutation.

Capture tests exercise actual capture logic using FixturePipe, FixtureSelector,
mocked Popen/os.read/process-group signals and Linux platform selection.
Verifier tests reuse actual module functions while mocking native verify_elf,
tool capture and Git. These fixtures check failure behavior and joins; they do
not establish real process, SDK, ELF or provenance execution.

Required evidence remains:

1. Hosted focused regressions and full application-helper discovery.
2. Actual pinned dual-ABI candidate assembly and real Build Tools 36 verification.
3. Hosted positive/negative archive, type and capture outcomes with exact inputs.
4. Source commit, run/attempt, job conclusions, artifacts and report hashes.
5. Separate API29/API35 PackageManager String and package/signature probes.
6. Separate runtime, real API29/x64-16KiB, Next UID and promotion gates.

Lint, type checking, builds, test execution, SDK installation and device
execution were not run locally. No current hosted PASS is asserted by this
report. Source review completion does not close the active task's acceptance gates.
