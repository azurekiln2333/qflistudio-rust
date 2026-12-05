# Android PackageManager metadata diagnostic — source handoff

Status: SOURCE READY for coordinator review. **Hosted build, installation and
instrumentation execution are UNRUN.** This is a diagnostic APK, not the Next
UID gate, an extension component, release evidence or an availability receipt.

## Assignment, source and ownership

P3 owns only new `android/toolchain-probe/**` and this report in
`E:/MyNewProjects/Temp/qflistudio-rust-cross-app-toolchains-20261203`.
Starting Rust HEAD: `46564f0e3a3b7190f8049227de9fd94cadbf950d`.
Session inspected directly: provider `newapi`, model `gpt-6.1-sol`, reasoning
`max`, session `01a23f91-3279-74d5-8512-6730f6f3f36b`, Herdr `w6C:p3`.

Read the cloud-only policy, both task context JSONL manifests, PRD, design,
implementation plan, scoped backend specs and reuse/cross-layer guides before
implementation. Read the exact frozen Next A5 objects from
`E:/MyNewProjects/Temp/ARecyclerBin/qflistudio-next-toolchain-contract-20261202`:

- Contract commit: `67b384e0be946af43796852ceb920f15ee0b5c42`.
- Design blob: `40c81bc0e2da3c9339ecaab8c0069627d92c637a`, verified by
  `git rev-parse <contract>:.trellis/tasks/12-02-cross-app-toolchains/design.md`.
- Design section 2, lines 67-102: pure extension, no Java/components/permissions,
  one universal arm64-v8a/x86_64 APK and extracted installed native directory.
- Section 4, lines 394-437: seven actual Android string values, per-value 16 KiB
  and aggregate 32 KiB, exact identity/version and installed-manifest agreement.
- Sections 2.1 / 5.1 / 13: real Next-UID execution, exact current signer sets,
  independently authenticated package/runtime/gate/promotion evidence.

The boundary was sent before coding. Its first coordinator Herdr prompt returned
`agent_blocked`; a later boundary/source-progress prompt was accepted. Adjacent
owners were informed: P2 device controller, P4 APK verifier, P5 packager. No
shared helper, workflow, extension/editor source, capability, UI, default,
release route, icon or another owner's report was changed. No Git write,
local build/test/syntax/lint/analysis/restore/install, artifact generation,
download, emulator control or CI control ran.

## Smallest behavior gap and delivered files

The extension helper already generates `<string>` resources and
`android:value="@string/..."`. Source XML and host APK inspection do not prove
that installed `ApplicationInfo.metaData` exposes Java `String` objects. The
new code asks Android's actual PackageManager from a separate app process.

| File | Purpose |
| --- | --- |
| `settings.gradle.kts` | One-project build; hosted guard before plugin resolution; exact AGP 8.11.1 and Gradle 8.14 |
| `build.gradle.kts` | Java-only unsigned diagnostic app, compile/target SDK 36, build tools 36.0.0, min SDK 29, Java 17; committed source/run identity in BuildConfig |
| `gradle.properties` | No AndroidX; disable Gradle build/configuration caches |
| `.gitignore` | Ignore only module-local generated Gradle/build/local-properties state |
| `src/main/AndroidManifest.xml` | Exact extension package visibility and self-targeted instrumentation; no permissions/activity/service/receiver/provider |
| `src/main/java/com/azurekiln/qfli/rust/toolchain/probe/MetadataProbeInstrumentation.java` | Framework `Instrumentation`, strict caller expectations, raw Bundle assertions, PM shape/signers, installed APK hashes/member inventory, bounded result |
| `src/main/java/com/azurekiln/qfli/rust/toolchain/probe/StrictExpectationJson.java` | Dependency-free strict syntax, decoded duplicate-key and Unicode fence before the framework decoder |
| `tests/java/com/azurekiln/qfli/rust/toolchain/probe/StrictExpectationJsonVectors.java` | Hosted-only regression main against the production fence; no Android dependency, mocked PM, test filter or packaged test component |

There is no dependency declaration, AndroidX, JUnit, network client, JNI/native
code, generated probe fixture, Gradle wrapper, runtime launcher or controller.
The probe application ID is `com.azurekiln.qfli.rust.toolchain.probe`. Its
instrumentation targets **itself**, not the extension, so Android never needs
extension Dex or an extension process. The manifest's `<queries>` admits only
`com.azurekiln.qfli.rust.toolchain`; no QUERY_ALL_PACKAGES permission is added.
All source APIs are available on API 29; the build uses modern API 36 APIs only
through their compatible API29 signatures. API29 and API35 execution remains
required evidence, not established compatibility.

## Caller API: one explicit expectations document

Component:

```text
com.azurekiln.qfli.rust.toolchain.probe/.MetadataProbeInstrumentation
```

The one required argument is `-e qfliExpectationB64 <value>`. Its value is
**unpadded canonical Base64URL** encoding of one strict UTF-8 JSON document,
maximum 65,536 decoded bytes. The production `StrictExpectationJson` fence runs
before constructing Android `JsonReader`: require real JSON commas/colons,
quoted keys, exact number/literal grammar, legal escapes, no raw string controls,
valid Unicode scalar pairs and no duplicate decoded keys at any object depth.
Only space, tab, LF and CR are whitespace. No BOM, NUL, unknown keys, type
coercion or trailing document is accepted. Nesting is bounded to 32; the existing
closed caller schema requires only two object levels. `JsonReader(false)` is
only the subsequent schema decoder, not the strictness authority. JSON member
order and the caller/result schemas are unchanged. The closed top-level key set is:

| Key | Required type / source |
| --- | --- |
| `schema` | Integer token `1`, not `1.0`, exponent or string |
| `contractSha` | String, exact A5 commit above |
| `sourceSha` | String, actual probe build checkout (`GITHUB_SHA`, including PR merge SHA) |
| `runId`, `runAttempt` | Strings, actual active hosted probe-build run and attempt |
| `caseId` | String matching `[A-Za-z0-9][A-Za-z0-9._-]{0,63}`, authored fixture/candidate identity |
| `packageName` | String, exactly `com.azurekiln.qfli.rust.toolchain` |
| `versionName` | String, exact expected installed toolchain version, printable ASCII 1..128 bytes |
| `longVersionCode` | Canonical positive decimal **string**, <=9223372036854775807 |
| `apkSha256` | Lowercase SHA-256 of the actual test-signed extension APK copy installed for this case |
| `probeApkSha256` | Lowercase SHA-256 of the explicitly test-signed diagnostic APK installed for this run |
| `manifestSha256` | Lowercase SHA-256 of the frozen installed `assets/qfli-toolchain/manifest.json` bytes |
| `reportSha256` | Lowercase SHA-256 of the frozen source-backed package/expectation report used by the caller |
| `testSignerSha256` | Lowercase SHA-256 of the single explicitly selected ephemeral test certificate's DER bytes |
| `metadata` | Object with exactly the seven **full** keys below; every expected value is a string |

Seven full keys:

```text
com.azurekiln.qfli.toolchain.protocol
com.azurekiln.qfli.toolchain.language
com.azurekiln.qfli.toolchain.version
com.azurekiln.qfli.toolchain.actions
com.azurekiln.qfli.toolchain.commands
com.azurekiln.qfli.toolchain.assetsVersion
com.azurekiln.qfli.toolchain.manifest
```

The caller must obtain the seven values from the frozen generated source
manifest/resource projection and its trusted package report **before** querying
PackageManager. Do not derive expected values from the PM Bundle, decoded
compiled output under test, a placeholder or the probe's result. The existing
module generator's actual seven-value projection is
`android/toolchain/prepare_inputs.py::android_metadata_values`; P4/P5 retain
ownership of generation/package inspection and any wrapper/report format.
The probe does not add a second capability serializer or regenerate canonical
JSON. It compares caller-supplied `actions` and `commands` text exactly, including
`[]` and `{}`. Its protocol/language/path/identity constants only reject a wrong
target; they do not supply any missing expectation.

The source/run/attempt strings must equal the values compiled from the hosted
build environment. The build also captures the immutable
`HEAD:android/toolchain-probe` tree. HEAD must equal GITHUB_SHA, the probe tree
must already be committed, and probe-path tracked/untracked edits fail build
configuration and pre-build/compile/package/assemble checks. Another owner's
unrelated path is not staged or reset by this module.

`reportSha256` is a caller binding, not authentication of a remotely retrieved
report: the diagnostic does not fetch or open it. The caller must retain the
original frozen report, expectation bytes/hash, test-signing identities and
observed result together. An invented expectation/report hash supplies no
source-to-binary provenance or promotion eligibility.

## What Android actually checks

1. Read `getPackageInfo` for the exact extension with GET_META_DATA, component,
   permission, disabled-component, instrumentation and current-signature flags.
2. Require exact package and versionName/longVersionCode, FLAG_HAS_CODE absent,
   native extraction enabled, no APK splits, no activities/services/receivers/
   providers/instrumentation and no declared/requested permissions.
3. Require both installed test copies' **current** `apkContentsSigners` sets to
   equal the explicitly supplied single temporary certificate digest. Never
   accept a historical signer, implicit job debug key or lineage membership.
   This is diagnostic-copy identity, not Next/central-release signer acceptance.
4. For each of the seven keys, call actual `Bundle.get(key)`. Require
   `value instanceof String` and exact `expected.equals(value)`. Do not use
   `getString`, `String.valueOf`, JSON coercion or resource-ID stringification.
   Collect all seven observations before returning ordinary type/value failure.
   Toolchain-prefixed extra keys also fail. Values remain under the contract
   per-value/aggregate bounds; no raw metadata is printed.
5. Hash actual installed extension and probe `ApplicationInfo.sourceDir` bytes
   and compare the explicit expected signed-copy hashes. Read the installed
   extension ZIP without loading its resources/code, require precisely the two
   native ABI directories and each `libqfli_toolchain.so`, reject root Dex, and
   hash the actual installed manifest asset against the explicit expectation.
   Require a compatible device ABI. PM exposes the selected installed ABI, not
   proof that both ABIs execute; the reported two-ABI proof is **APK inventory**.
6. Re-query package identity/shape/signers/update time/UID/native path and all
   seven metadata values, and rehash installed APK bytes. A detected package
   change fails instead of retargeting the diagnostic.

The Java reader bounds APKs to 8 GiB, ZIP inventory to 250,000 entries and the
manifest to 32 MiB. It streams hashes with 64 KiB buffers. A 120-second monotonic
budget is checked during APK/asset reads, inventory and before pass. A blocked
framework/file call is not preempted by those checks; the hosted controller
must impose its own total watchdog and confirm only its owned probe cleanup.
No extraction, chmod, filesystem write, extension Context, Dex/native load,
command execution or emulator operation occurs inside the instrumentation.
P4's separate APK/ELF/ZIP verification remains authoritative for package payload
acceptance; this diagnostic is not another native verifier or receipt schema.

## Result and failure contract

Result Bundle key: `qfliMetadataProbeResult`. The `stream` also includes one
`QFLI_METADATA_PROBE_RESULT=<JSON>` marker. JSON is capped at 16,384 UTF-8 bytes;
with the duplicate Bundle/stream representation total authored payload remains
bounded. No stack trace, exception message, path, raw metadata or caller secret
is emitted. Seven observations contain key, `isString`, a small fixed
`actualType`, `matches`, expected/actual SHA-256 and observed UTF-8 byte length.
On ordinary metadata mismatch all seven are included. Missing package/shape/
source/signature prerequisites can fail before metadata reads.

Pass requires all of:

- `INSTRUMENTATION_CODE: -1` (`finish(Activity.RESULT_OK, ...)`).
- Exactly one parsed result Bundle value with `schema=1`, `status=passed`,
  `stage=complete`, expected source/tree/run/attempt/case/expectation/report and
  signed APK/manifest identities.
- `metadataChecked=7`, seven correct keys with `isString=true` and `matches=true`.
- `packageRechecked=true`, exact two-ABI inventory and agreed package shape.
- `runtimeExecuted=false`, `nextUidExecuted=false`, `availabilityVerified=false`.

Failure calls `finish(Activity.RESULT_CANCELED, ...)`, instrumentation code 0,
with `status=failed` and bounded stage/code. `am instrument` itself can return
shell exit 0 even for failed instrumentation. The hosted caller **must fail** on
any unsuccessful instrumentation code, failed/missing/duplicate/malformed JSON,
wrong binding, watchdog timeout, crash or absent completion. Never equate adb
process exit 0, an install success or the stream marker alone with pass.

The result kind/scope is diagnostic-only:
`package_manager_metadata_diagnostic` /
`installed_package_manager_metadata_only`. It executes Java checks on device,
but executes no extension runtime and no Next UID work. It is not a normative
`gateReceipt`, `promotionReceipt`, `runtimeBuildReceipt` or release record.

## Explicit hosted-only build / signing / invocation procedures

The following commands/interfaces are instructions for a future GitHub-hosted
job. **None ran locally or on GitHub for this new source.** P2 owns future device
orchestration; P4/P5 own package/expectation production. Do not add an unreviewed
workflow, package preparer or device controller in this probe assignment.

### Build

Require the same GITHUB_SHA/HEAD and active run identity as the downstream
expectations, JDK 17, exact prepared Gradle 8.14, Android platform 36 and build
tools 36.0.0. AGP 8.11.1 is fixed in this module. Existing repository
`android/gradle/wrapper/gradle-wrapper.properties:5` pins Gradle 8.14, but no
`android/gradlew` or wrapper JAR is tracked. The caller must prepare/verify a
runner-owned Gradle 8.14 distribution; it must not assume a usable checked-in
wrapper or invoke the parent Flutter settings. No distribution is installed by
this module. For a caller-provided absolute verified Gradle executable:

```sh
# GitHub-hosted runner only; source must already include the committed probe.
"$GRADLE_8_14" --no-daemon --console=plain \
  --project-dir "$RUST/android/toolchain-probe" assembleRelease
```

The unsigned output is the single `*-release-unsigned.apk` under
`android/toolchain-probe/build/outputs/apk/release/`. The caller must verify the
actual output cardinality/name and manifest after the first real AGP build;
do not assume a basename or manufacture a pass when the output is absent.
The build creates no signing key and both debug/release signing configs are
explicitly null. No Maven/AndroidX test dependency or test runner is restored.

### Strict syntax regressions

On a GitHub-hosted JDK17 runner, compile the exact production fence with its
standalone vector main into a fresh RUNNER_TEMP directory. These commands are
**UNRUN**, not local verification. The vector main independently checks hosted
environment and rejects test filters. Its `tests/java` path is outside Gradle's
main source set and adds no test/runtime code to the extension or editor:

```sh
# GitHub-hosted runner only; retain checkout/run/attempt with the test log.
CLASSES="$(mktemp -d "$RUNNER_TEMP/qfli-metadata-json.XXXXXX")"
"$JAVA_HOME/bin/javac" --release 17 -encoding UTF-8 -d "$CLASSES" \
  "$RUST/android/toolchain-probe/src/main/java/com/azurekiln/qfli/rust/toolchain/probe/StrictExpectationJson.java" \
  "$RUST/android/toolchain-probe/tests/java/com/azurekiln/qfli/rust/toolchain/probe/StrictExpectationJsonVectors.java"
"$JAVA_HOME/bin/java" -cp "$CLASSES" \
  com.azurekiln.qfli.rust.toolchain.probe.StrictExpectationJsonVectors
```

Vectors directly call the same production fence used before `JsonReader`.
They reject root/nested/array semicolons, unknown value/key escapes, all raw
U+0000..U+001F characters in strings/keys and after a backslash, disallowed
control whitespace, escaped duplicate names (including supplementary names),
invalid Unicode pairs/hex/NUL/BOM, invalid numbers/comments/commas/truncation,
trailing documents, depth and byte-budget proxies. Positive syntax vectors
retain all legal JSON escapes, surrogate pairs, scalar punctuation, DEL/line
separators, whitespace and JSON numeric grammar. Syntax fixtures alone do not
satisfy the closed expectation schema or prove PackageManager behavior.

### Explicit test signing, copies only

Use a caller-owned ephemeral keystore below RUNNER_TEMP. Keep the original
unsigned extension candidate unchanged. The password is supplied through a
runner environment variable, never a committed value or logged command value.
The controller already owns device/SDK preparation; these are signing interfaces,
not permission to perform local installs/downloads:

```sh
"$ZIPALIGN" -P 16 -f 4 "$EXTENSION_UNSIGNED" "$EXTENSION_ALIGNED_COPY"
"$ZIPALIGN" -P 16 -f 4 "$PROBE_UNSIGNED" "$PROBE_ALIGNED_COPY"
"$APKSIGNER" sign --ks "$TEST_KEYSTORE" --ks-key-alias "$TEST_ALIAS" \
  --ks-pass env:QFLI_TEST_KEYSTORE_PASSWORD \
  --out "$EXTENSION_TEST_APK" "$EXTENSION_ALIGNED_COPY"
"$APKSIGNER" sign --ks "$TEST_KEYSTORE" --ks-key-alias "$TEST_ALIAS" \
  --ks-pass env:QFLI_TEST_KEYSTORE_PASSWORD \
  --out "$PROBE_TEST_APK" "$PROBE_ALIGNED_COPY"
"$APKSIGNER" verify --verbose --print-certs "$EXTENSION_TEST_APK"
"$APKSIGNER" verify --verbose --print-certs "$PROBE_TEST_APK"
"$ZIPALIGN" -c -P 16 4 "$EXTENSION_TEST_APK"
"$ZIPALIGN" -c -P 16 4 "$PROBE_TEST_APK"
```

Obtain `testSignerSha256` from the selected key's actual DER certificate and
verify that both printed current signer sets agree. Compute the two signed APK
hashes only after signing. Form/freeze the expectation/report before invocation.
JSON `metadata` must come from generated source projections, never from the
PackageManager result or self-asserted output. Preserve payload-equality checks
between original candidate and signed test copy in P4's owner verifier.

### Instrumentation invocation and result capture

On each separately owned hosted API29/API35 device, after the controller has
installed both explicit test copies and verified install outcomes (including
allowing the diagnostic's `android:testOnly=true` with the installer's `-t`
option):

```sh
# EXPECTATION_B64 is unpadded URL-safe base64 of the exact frozen UTF-8 document.
# No JSON/metadata shell interpolation: only its restricted Base64URL alphabet.
"$ADB" -s "$SERIAL" shell am instrument -w -r \
  -e qfliExpectationB64 "$EXPECTATION_B64" \
  com.azurekiln.qfli.rust.toolchain.probe/.MetadataProbeInstrumentation
```

The controller must retain bounded output and apply the complete pass criteria
above, not grep for `passed`. Source/report/expected/installed identity mismatches
must fail. Build and invoke in the same run/attempt; a diagnostic APK from a
previous attempt deliberately fails the source binding. No probe APK, test key,
installed extension or emulator has been created by this handoff.

## Required hosted matrix and negatives — all UNRUN

- Compile the independent project with AGP8.11.1/Gradle8.14/JDK17/SDK36, inspect
  the actual APK's instrumentation component and narrow package visibility,
  and prove no extension/editor project evaluation or dependency leakage.
- API29 and API35 installed-extension runs using frozen generated values.
  Include real `actions="[]"`, `commands="{}"` and assetsVersion cases `1`,
  `0`, `true`, `false`, `1.23`, `0x10`, `1e3`. Every value remains a String.
  The caller must create/review legitimate separately generated fixture copies;
  this source does not mutate production metadata or invent fixture payloads.
- Negative fixture APKs with an integer, boolean, float or resource-ID metadata
  value must fail `metadata_not_string`; absent/extra key and changed String
  must fail. A source XML regex or mocked Bundle is not the actual PM proof.
- Missing extension/visibility, wrong package/version/code, permissions,
  activity/service/receiver/provider/instrumentation, Dex/hasCode, split APK,
  missing either ABI driver, wrong manifest/APK hash and signer mismatch must fail.
- Wrong/missing/duplicate expectations, escaped duplicate keys, null/non-string
  metadata, malformed UTF-8/surrogates/NUL/BOM, oversized arguments/strings,
  malformed/overflow version and wrong source/run/attempt bindings fail.
  On **both API29 and API35**, begin with a complete frozen valid expectation
  and apply each independent mutation below before Base64URL encoding. Require
  `INSTRUMENTATION_CODE: 0`, `status=failed`, `stage=expectations`,
  `code=expectation_json_syntax`, `packageManagerQueried=false` and no pass:
  - Replace a real top-level comma after `"schema":1` with `;`.
  - Replace one real comma inside the metadata object with `;`.
  - Replace one character in a metadata JSON string with an unknown escape
    `\q` or `\x41`, preserving the surrounding complete object.
  - Put each actual control character U+0000..U+001F unescaped into a metadata
    value or object key, including actual tab/LF/CR rather than JSON escapes.
  - Add an escape-equivalent duplicate `sch\u0065ma` beside `schema`, or an
    escaped duplicate of a full metadata key. Do not canonicalize away duplicates.
  - Put an unpaired `\ud800` or `\udc00` escape in a string or key.
  Keep a successful unmodified baseline and legal escaped-control/Unicode
  syntax coverage separately. Host vectors exercise the production scanner;
  these full-baseline instrumentation mutations prove it actually fences the
  framework decoder on both APIs. No such hosted execution has run.
  The external report digest must match the caller's retained frozen report;
  Android cannot independently reject an invented but well-formed report hash.
- Package update/removal during the read and watchdog timeout must not return
  success. Failures need actual instrumentation result checks even if adb exits0.
- Retain exact checkout/ordered merge parents, probe tree, compiler/SDK/Gradle/
  AGP versions, run/job/attempt, fixture/report/expectation/probe/extension hashes,
  certificate digest, API/device identity and the bounded result on GitHub.

The report hash is not independently authenticated by Android. Falsified expected
inputs need the caller's source/provenance checks. The diagnostic cannot prove
absence of every manifest construct unavailable through PackageManager, native
machine/kind/alignment, both-ABI execution, Next foreign-native-directory UID,
SELinux/runtime behavior, advertised actions, supervisor cleanup, signatures
for distribution, unchanged-byte promotion or product availability. Those
remain separate hosted gates and missing Next implementation receipts.

## Independent review finding and strictness repair

The first frozen instrumentation Java SHA-256 was
`4ce9a0bdbb2ca6201a10dafd5b0f4c975f725dc3354639bdf81f509f1d23bdfe`.
The coordinator's independent reviewer found that Android
`JsonReader.setLenient(false)` still admits semicolon object separators,
unknown backslash escapes and raw control characters. The earlier source
self-review missed that platform behavior; the strict-input promise was not
established by setting that flag. Reviewer-supplied immutable API evidence:

- `android-10.0.0_r1` JsonReader blob
  `50f63f8db3046998eb9a896fd7573317e4655c19`, lines 625-650, 1014-1049,
  881-915.
- `android-15.0.0_r1` JsonReader blob
  `38439ca0b52f6387f0111c8254fd7ac6c455a67b`, analogous lines 626-651,
  1015-1050, 882-916.

The narrow repair adds a pure-Java strict grammar/Unicode/decoded-duplicate
fence before the existing decoder. The scanner accepts one complete JSON object
within the existing decoded input bound and adds a 32-level recursion ceiling;
then the unchanged closed schema/type/source checks still run. No external
input/result field, expectation source, PackageManager assertion, metadata
semantics, signing rule or extension/editor behavior changes. Syntax rejection
uses bounded diagnostic `expectation_json_syntax` before any PM query. The
fence and authored vectors are new files solely below the owned probe path.
The eight probe files now replace the prior six-file freeze for second review.

Root cause: framework API strictness was assumed instead of established from
its implementation. Prevention: own the small grammar fence and require both
production-fence vectors and full valid-document instrumentation mutations on
API29/API35. Neither source review nor host-only vectors replace those device
results. The independent finding is accepted; second review and all executable
checks remain pending. No local executable check or other-owner edit ran.

## Source-review checkpoint and file identities

Read-only self-review traced the strict fence before decoder construction,
unchanged closed schema, the two PackageManager reads, all seven raw value
assertions, current-signature sets, installed hashes, monotonic deadline checks
and every finish path. This is source review, not a Java/Gradle compilation or
instrumentation pass. No independent acceptance of the repair is claimed here.
The coordinator receives the revised source/report for second review.

Raw-byte SHA-256 inventory before coordinator capture:

| File under android/toolchain-probe | SHA-256 |
| --- | --- |
| .gitignore | dae669029eee7f497e8a201991a5292e994f03487c79f6f964d02779f25f2bba |
| settings.gradle.kts | 7315e9cd6d98d32f62f1c6e02aff6ae4ef55ed819c864f078aafe2d6c4e9fc9b |
| build.gradle.kts | ee9ec08e04060738f20dce929073d632b5dd0b6c488875977a98f77e546a7784 |
| gradle.properties | c6726544e590aeaf30297e56ea50584da90b57074a9de40897ca12785e738f86 |
| src/main/AndroidManifest.xml | f850a26630bb3bfa3c9c2873febb4c7230db077e48824da0e949d9444d50b4be |
| src/main/java/com/azurekiln/qfli/rust/toolchain/probe/MetadataProbeInstrumentation.java | 78534c49891eda67121f186e89aeb2b96a43446d9d909751fc97126252d69ab8 |
| src/main/java/com/azurekiln/qfli/rust/toolchain/probe/StrictExpectationJson.java | 5fe7cd6c2083e34ac3951bf3bebd3b45fe99f9a794ab7be62efbdb1c6a099620 |
| tests/java/com/azurekiln/qfli/rust/toolchain/probe/StrictExpectationJsonVectors.java | 9282d85aad9eb6a75aae1fa75fe8e18b73cf22aaa05657c467dfd2c5e0636fdd |

The report's own hash is handed off separately to avoid a self-reference.

## Coordinator handoff

Review and commit only the assigned probe/report after source review. Publish
through the coordinator's approved branch/PR path and collect actual hosted
results; do not claim that the old remote-head green jobs compiled this source.
P2's controller may consume the interface above after its own source review.
No shared edit is needed to deliver this source; workflow/fixtures/runner
provisioning/signing/installation/evidence persistence remain separate ownership.
