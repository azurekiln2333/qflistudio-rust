# Rust cross-app toolchain contracts

## Authority and execution

The adopted Next contract is commit
`bd9a9e5fd29ed2fbdaef3309efb719ea43fcbfcd`, design blob
`9ea3fe76c25afe3e007d338c06b15d4dd84892fc`. Read exact Git objects when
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

## Hosted regression requirements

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
