# Rust Android toolchain packaging integration map

## Source pins and scope

- Rust source reviewed at `3970a86e7f820348864d6418f01cf55c8338beda` (`fix(ohos): verify the effective Flutter package version`).
- Cross-app contract reviewed from Next design commit `9e74ae678acf87573700161c38bc83e4aa09334f`, especially §13.1–13.3 and implement plan S5–S7.
- This is source-backed preparation only. Rust has no implemented extension module, extension producer, extension artifact route, or Android cross-app execution result at these pins.

## Contract-owned package and publication boundary

Next design §13.1 names the Android producer `app-installers.yml`, final artifact `qfli-toolchain-rust-android`, exactly one APK glob `packages/qfli-toolchain-rust-*-android-arm64-x64.apk`, and application ID `com.azurekiln.qfli.rust.toolchain` (Next design lines 1365–1402, 1394). The APK is one universal `arm64-v8a` + `x86_64` package, not either product APK (lines 1372–1382, 1436–1442).

The extension is a pure Android application module. The merged manifest must not declare Flutter, activities/launcher, receivers, providers, or permissions. It contains ABI native payloads plus `assets/qfli-toolchain/manifest.json`, data and capabilities (design §2 / §4). Keep it separate from the Flutter editor APK and preserve the root schema-1/main manifest and current Android/OHOS routes.

**Module path requires coordinator confirmation.** Frozen implement S5 assigns each language repository `android/toolchain/`, `toolchain/capabilities.json`, and related producer files. Do not silently adopt the earlier research suggestion `toolchain/android`. One possible isolated Gradle invocation rooted at the contract-owned `android/toolchain/` could avoid Flutter project evaluation, but it is only a proposal. The parent `android/settings.gradle.kts` currently loads Flutter tooling and includes only `:app` (lines 1–24); `android/build.gradle.kts:14–20` evaluates subprojects against `:app`. The coordinator must approve the exact path and build boundary before implementation.

## Existing Rust integration seams

- `android/app/build.gradle.kts:15–23` maps `android-arm64` and `android-x64` to `arm64-v8a` and `x86_64`; its default ABI set includes both. Lines 39–46 enable `jniLibs.useLegacyPackaging`. Lines 49–64 derive the product ID `com.azurekiln.qfli.rustcore` (plus an integration-test suffix), set Flutter version fields and apply ABI filters. This is the editor product configuration, not the extension identity or pure module.
- `android/app/build.gradle.kts:84–120` checks each selected runtime manifest and native/guest file presence and size before `preBuild`. It currently checks the native runtime identity and required adapter/backend roles, not a toolchain driver manifest.
- `.github/workflows/app-installers.yml:98–124` has the Android `arm64-x64` product job. Lines 226–243 install selected native runtime bytes, build the Flutter app, package the product, then finalize. Lines 244–261 upload `app-installer-android-arm64-x64` and bounded app intermediates. Keep these product outputs distinct; the universal extension needs its own package step/output and the §13.2.1 candidate/gate/promotion jobs.
- `.github/release-artifacts.json:1–17` currently has only `schema`, `branch`, `android`, and `ohos`, with the existing `com.azurekiln.qfli.rustcore` product ID. `.github/workflows/cloud-checks.yml:217–273` requires exactly those keys and checks product routes against `ci_support.TARGETS` / `PACKAGE_NAMES`. The toolchain route needs a separate `androidToolchain` check for its exact four keys, producer, application ID, APK path pattern and one-file cardinality. Do not widen the ordinary product APK glob or add the extension to `PACKAGE_NAMES` as though it were a product installer.

## Same-byte runtime and provenance seam

`scripts/ci_native_runtime.py:160–215` `collect_package` copies each Android ABI's native output and `android/app/src/main/jniLibs/<abi>` into the same native producer archive. It verifies each copied runtime library against the manifest and records native producer `runId`, `runAttempt`, and `sourceCommit` in `build-info/ci-build.json`. `.github/workflows/native-runtime.yml:120–127` uploads `native-runtime-${matrix.package}`.

The Android installer consumer at `tool/ci/app_build.py:830–858` checks the selected archive checksum and source/run identity, verifies the payload, then merges `android/app/src/main/jniLibs`, runtime assets, and native outputs without replacing differing files. The extension should package those exact installed runtime bytes for both ABIs and bind their manifest/source hashes in its provenance. Keep this **native-input producer** run/attempt separate from the **app-installers candidate producer** run/attempt; the candidate records the latter. Do not rebuild, substitute, or infer runtime identity from an artifact name.

The native compiler build matrix includes Android arm64 and x86_64 (`scripts/ci_native_runtime.py:23–31`). `scripts/build_rustc_host.py:82–92` configures Android NDK target/link flags with 16-KiB max page size; `scripts/package_miri_runtime.py:158–164` rejects Android runtime libraries whose ELF `PT_LOAD` alignment is below 16384 bytes. These are build/package source checks, not Android extension execution proof.

## Existing APK checks and remaining acceptance

`tool/ci/package_installer.py:255–276` verifies a single-ABI product APK's ABI set, Android manifest, Flutter payload and runtime hashes, `zipalign -c -P 16 4`, `apksigner verify --verbose --print-certs`, and product application ID. It accepts the expected testing debug-key output by checking for `Android Debug` (lines 267–272). `package_android` at lines 279–291 requires the two ABI-split app APKs. These routines do **not** establish the extension's two-ABI inventory, PIE-versus-shared/data classification, signer-set equality with Next, candidate/gate/promotion receipts, or actual two-APK execution. Retain the existing product checks; add extension-specific inventory/provenance validation rather than weakening or conflating them.

Next §13.2 requires `toolchain-provenance.json` and `SHA256SUMS` to bind repository/workflow/source SHA, branch, app producer run ID/attempt, version/application ID/longVersionCode, both ABIs, APK path/size/hash, manifest/capabilities/runtime input digests and signing state (design lines 1444–1455). §13.2.1 requires same-run/attempt `toolchain_candidate` → `toolchain_gate` → `toolchain_promote`, with candidate/API IDs, digests, subject hashes, writer job and attempt passed through direct job outputs, no fallback or old-attempt reuse; final artifact members must byte-match the original candidate (lines 1538–1597). The gate tests signed **copies** with a common temporary debug key and never promotes those copies (lines 1599–1607). The artifact API alone does not identify the upload attempt; the adopted receipt must bind workflow/job outputs and exact artifact IDs/digests (lines 1609–1619).

## Explicitly pending; no success claim

- No extension Gradle module, driver, capability/asset manifest, candidate artifact or `androidToolchain` release entry exists in the reviewed Rust source.
- No green implementation receipt pins the Next/Core reusable gate, verifier, or test plan. Frozen design examples and source review are not gate evidence.
- No Android cross-app execution has been proven. In particular, the current Miri adapter is a shared-library session interface, not a PIE CLI driver (`native/miri_adapter/Cargo.toml:9`; `native/miri_adapter/README.md:43–55`). The compiler boundary is OHOS-only: `host_supported` requires Linux with the OHOS target environment and a listed architecture (`native/miri_adapter/src/compiler_boundary.rs:72–78`); unsupported hosts fail closed (`:317–320`), and non-OHOS `FileLoader` reads are denied (`:410–412`). This source establishes an Android execution gap, not Android compiler execution support.
- Hosted acceptance remains required: pure merged manifest, both ABI inventories and correct ELF kinds/dependencies, 16-KiB `PT_LOAD` and APK ZIP alignment before/after central signing, signer-set match and mismatch cases, API 29 and actual 16-KiB x86_64 emulator coverage, and a two-APK Next-UID execution test. No Core/Next green gate, Android emulator result, official signing result, or release readiness is claimed.

No source, workflow, schema, or other task file was changed for this report. No local checks, CI queries, installs, artifact downloads, or Git writes were performed.
