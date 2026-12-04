# Android identity materializer source recipe

## Decision and ownership

Freeze `scripts/android_toolchain_identity_sources.json` as acquisition source
selection, not as an accepted installed SDK or device identity. The assigned
prepare-only collector uses the official pinned `sdkmanager` to install packages
and generate their real `package.xml`. No custom Java/XML writer, legacy-scan
fallback, VM boot, native producer, ABI suite or expected-identity approval is
part of this slice.

This worker owns only that JSON and this report in
`E:/MyNewProjects/Temp/qflistudio-rust-cross-app-toolchains-20261203`.
The native implementer owns `scripts/android_toolchain_identity_acquire.py`, its
test and `research/android-identity-collector.md`. The coordinator owns review,
Git writes, publication and hosted controls. Other files and the primary icon
remain untouched. Provider/model remain `newapi/gpt-6.1-sol`, thinking max.

Recipe raw SHA-256: `932ee4002ff4fad56137a46a54f5472caa6af6b7af05dc052fbc6b2da7d62e3e`.
Recipe raw Git blob identity: `b19918cbd11f3a2cd11a8c50303073b7164b735f`.
These are source-file hashes for coordinator review, not downloaded-tool hashes
or proof that this file is committed. No executable validation was run here.

## Closed schema 1 handoff

All objects have exactly the keys below. Reject unknown, missing or duplicate
decoded keys, noninteger numeric fields, booleans used as integers, invalid
UTF-8, NUL, noncanonical paths and malformed digests. This is a compact source
schema, not the frozen controller's expected-identity schema.

| Object | Exact keys and meaning |
| --- | --- |
| Top level | `schema`, `purpose`, `sdkRoot`, `repositories`, `licenses`, `materializer`, `packages`, `profiles` |
| `schema` / `purpose` | Integer `1` / exact `acquisition_sources_not_accepted_identity` |
| `sdkRoot` | Exact absolute `/home/runner/work/_temp/qfli-android-identity-sdk`; the CLI value must match and remain strictly below the actual unlinked `RUNNER_TEMP` |
| `repositories` | Exactly `sdk`, `images`, each the primary HTTPS catalog URL |
| `licenses` | Exactly `android-sdk-license`, whose object has `repositories`, `textSha256` |
| License object | `repositories` is exactly `["sdk", "images"]`; `textSha256` binds the observed XML-decoded license text encoded as UTF-8 without trimming |
| `materializer` | `package`, `bootstrapExecutable`, `installedExecutable`, `arguments`, `generatedComponentFiles`, `missingSha256`, `archiveRootEvidence`, `archiveModeEvidence`, `javaProvenance` |
| Materializer executables | Bootstrap is work-root-relative `bootstrap/cmdline-tools/bin/sdkmanager`; installed executable is SDK-root-relative `cmdline-tools/24.0/bin/sdkmanager` |
| Materializer arguments | Exactly the three ordered strings in JSON: explicit `--sdk_root=...`, `--channel=0`, `--install`; append exactly the selected profile's `install` array |
| Materializer policy markers | All are exact literals in JSON; `generatedComponentFiles=["package.xml"]` is the only permitted newly generated component file |
| `packages` | Exactly the five SDK package-path keys in JSON |
| Package object | `repository`, `revision`, `channel`, `directory`, `license`, `dependencies`, `archive` |
| Package fields | Repository/license reference keys above; final numeric revision string; integer channel `0`; canonical SDK-root-relative directory |
| Dependency object | Exactly `package`, `minRevision`; arrays are closed to the declared dependencies, not an open resolver input |
| Archive object | Exactly `url`, `size`, `sha1`, `publishedSha256`, `root` |
| Archive fields | Exact HTTPS URL, positive integer compressed byte size, published lowercase 40-hex SHA-1; `publishedSha256` is lowercase 64-hex or JSON `null`; `root` is the single expected ZIP top-level directory |
| `profiles` | Exactly `api29-x64`, `x64-16k` |
| Profile object | Exactly `image`, `install`; image references its package key; install is the ordered unique package-path array in JSON |

The collector must compare its supported recipe to these exact selections. It
must not accept arbitrary added repositories, packages, roots or policy tokens
merely because their types are valid. Profile selection downloads four archives,
not both images: command-line tools, emulator, platform-tools and that profile's
image. The recipe contains five archives total across the two profiles.

`missingSha256=hosted_derived_later_not_publisher_digest` means all `null`
SHA-256 values remain absent publisher evidence. Compute those digests separately
on each hosted run and label them hosted-derived. Never insert zeroes, infer a
`.sha256` URL or relabel a computed value as Google-published. Keep derived
observations in collector evidence, not in `publishedSha256`.

## Primary source and license evidence

Source base inspected locally: `40a491e5ac7571cceeaef668d45d947637d1d70b`.
The original acquisition report is
`.trellis/tasks/12-03-cross-app-toolchains/research/android-device-identity-acquisition.md`,
blob `de42fee32cefbbe2b30319aece2791ba73d022e8`. Its sections 3, 4 and 6
retain the four original archives, published emulator SHA-256, full expected
inventory contract and two-run review requirement.

Primary URLs preserved in JSON:

- SDK catalog: <https://dl.google.com/android/repository/repository2-3.xml>.
- Both image packages, including ps16k:
  <https://dl.google.com/android/repository/sys-img/google_apis/sys-img2-3.xml>.

Additional primary evidence:

- SDK-manager package-path, explicit SDK root and stable-channel semantics:
  <https://developer.android.com/tools/sdkmanager?hl=en>.
- Published emulator SHA-256:
  <https://developer.android.com/studio/emulator_archive?hl=en>, inspected frame
  <https://developer.android.com/frame/studio/emulator_archive_63b0395fa319eef265ad04d18a964240203068853f29f906079644ae79afc47f.frame>.
- Published frame archive href:
  <https://redirector.gvt1.com/edgedl/android/repository/emulator-linux_x64-16970787.zip>.
  The recipe selects the catalog's exact `dl.google.com` URL for separate fetches;
  this documentation href is not a permitted fallback download source.

The catalog's exact `cmdline-tools;24.0` element has revision 24.0, stable
channel 0, Linux archive build 17093898, 172115615 bytes and published SHA-1
`004febf4fc1c08a429c3a8bb9811ce5b48c69652`. The user explicitly authorized the
build-numbered `commandlinetools-linux-17093898_latest.zip` selection. Its
`_latest.zip` suffix does not make it the floating
`commandlinetools-linux_latest.zip` alias. The alias and the installed
`cmdline-tools/latest` path remain forbidden.

All five inspected package elements use license ref `android-sdk-license`.
A fresh text-only read of both catalogs found the same XML-decoded license
text: 16962 UTF-8 bytes, SHA-256
`1f8729233617b193fd619213792ae16a41b95d2bbbf525dfe66998252ba68b16`.
This is this review's computed text identity, not a publisher-published license
checksum or a license grant. The collector must retain raw catalog responses,
selected package elements, complete license text, fetched URLs and hashes.
Require the frozen license ref/text before any bounded affirmative input to
SDK manager under coordinator-authorized license acceptance. Do not run a
blanket `--licenses`, fabricate license acceptance files or accept another
license prompt. Preserve SDK manager's actual generated license records.

## Profile dependency assessment

| Profile | Exact image revision | Declared image dependency | Fixed shared selection |
| --- | --- | --- | --- |
| `api29-x64` | `system-images;android-29;google_apis;x86_64`, revision `13` | `emulator >= 30.8.2` | `emulator=37.3.10`, `platform-tools=37.0.3`, `cmdline-tools;24.0=24.0` |
| `x64-16k` | `system-images;android-35;google_apis_ps16k;x86_64`, revision `5` | `emulator >= 33.1.24` | Same shared selections |

The inspected stable emulator, platform-tools and command-line-tools elements
have no declared SDK-package dependencies. Emulator 37.3.10 satisfies both
image minima. The observed package dependency closure is therefore exactly
four packages per profile. No platform SDK, build-tools, NDK, CMake, other
image, optional tool or cmdline-tools alias belongs to this prepare step.

These catalog facts support the official install route at the observed
revisions. They do not establish that build 17093898 executes with a particular
prepared JDK, understands current catalog schemas or successfully installs the
packages. SDK manager selects the currently offered revision for the unversioned
`emulator` and `platform-tools` package paths. `--channel=0` does not pin those
revisions. The collector must fail if current selection differs, even when the
manager command succeeds. There is no historical-version, preview, older-tool,
custom-metadata or alternate-manager fallback.

## Prepare-only materialization sequence

The agreed future hosted interface is:

```text
prepare --recipe COMMITTED --profile api29-x64|x64-16k
  --java-home PREPARED --sdk-root FRESH_FIXED
  --work-root FRESH --output-dir FRESH
```

1. Require a committed, byte-identical regular recipe source and record its
   commit/blob/raw digest. Require a GitHub-hosted Linux runner. All three
   output/work/SDK roots must be fresh, disjoint and confined below the actual
   `RUNNER_TEMP`; SDK root must equal the recipe's fixed path. Do not reuse the
   runner's preinstalled Android SDK, installer caches or earlier observations.
2. Select the four recipe packages and verify both fresh primary catalogs
   before invoking the manager. Each selected Linux-compatible stable archive,
   exact final revision, URL, compressed size, SHA-1, dependency list and
   license ref/text must agree with the recipe. Additional required packages
   or any selected metadata drift stop preparation. Retain source metadata;
   a listing alone cannot prove selected archive bytes.
3. Independently fetch the four exact archive URLs into owned work storage.
   Verify complete compressed size and published SHA-1 before extraction. Also
   verify the emulator's published SHA-256. Compute and retain raw SHA-256 for
   every archive with publisher-versus-derived provenance. Retain requested
   and resolved URLs; reject non-HTTPS or unreviewed origin substitutions.
4. Inventory ZIP entries safely before extraction. Require the expected single
   root. Reject traversal, absolute/backslash/drive paths, duplicate or
   case-colliding names, encrypted entries, links and special files. Enforce
   explicit compressed/expanded byte and entry bounds. Materialize reference
   payload trees separately without modifying bytes or inventing modes.
5. Extract only the verified command-line-tools archive as the bootstrap under
   `WORK/bootstrap/cmdline-tools`. Use its absolute official `bin/sdkmanager`
   with explicit prepared `JAVA_HOME`, private work-root home/Android user
   directories and clean environment. No ambient Java, SDK tools, read tokens,
   loader/JVM overrides, proxy inheritance or fallback executable is allowed.
   Capture the prepared runtime and full bootstrap distribution provenance
   before execution; a launcher-script hash alone is insufficient.
6. Invoke that bootstrap with the recipe's ordered arguments followed by
   exactly `profiles[profile].install`. Explicit `--sdk_root` targets the empty
   fixed SDK directory. Including `cmdline-tools;24.0` installs a real manager
   package alongside the other three components. The official installation
   generates `package.xml` and license metadata. Bound runtime, output and
   affirmative license input; retain exit status and original stdout/stderr.
7. Require exactly the selected installed package paths, numeric revisions and
   component directories. Compare every separately extracted archive regular
   file to its installed counterpart by relative path, size and SHA-256;
   require identical decoded bytes and supported mode mapping. Every archive
   payload file is mandatory, including archive-supplied metadata. The only
   permitted extra file inside a component is an actually manager-generated
   `package.xml` absent from that archive. Do not rewrite any mismatch.
8. Parse the actual installed `package.xml` with the frozen final-revision
   rules. Require exact package path, numeric revision, source.properties text
   and all license refs. Inventory every component file, including generated
   metadata, as sorted `{path,size,sha256,mode}` rows. Preserve root-level
   `licenses` and manager bookkeeping separately as manager-generated evidence;
   account for every SDK-root entry and reject unexplained files or any extra
   package. A root bookkeeping file is not another SDK component, but must not
   be silently ignored. Do not make a generic metadata-exclusion allowlist.
9. Compare installed `cmdline-tools/24.0` against the independently fetched
   distribution before executing it. Recheck all payloads and complete
   inventories after any version/metadata command. Persist bounded prepare
   observations and exact source/run/attempt/job identities. No VM, adb server,
   device command, native suite or accepted expected-identity file is produced.

Manager installation uses its own live repository access. The independently
fetched verified archives are comparison references, not a forged manager cache.
Fresh storage, selected catalog capture, manager output and exact postinstall
payload equality are all required. Postinstall equality proves installed payload
bytes; it does not by itself prove the manager downloaded the identical ZIP
compression stream. Do not claim that stronger fact without download evidence.
A live repository race or new extra dependency must fail without rollback to
another tool or package selection. Preserve failure evidence and stop.

## Archive root and mode evidence limits

| Package | Expected ZIP root | Installed SDK-relative mapping |
| --- | --- | --- |
| command-line tools | `cmdline-tools/` | Strip that one root to `cmdline-tools/24.0/`; same payload supplies work bootstrap |
| emulator | `emulator/` | Strip that one root to `emulator/` |
| platform-tools | `platform-tools/` | Strip that one root to `platform-tools/` |
| either selected image | `x86_64/` | Strip that one root to its exact profile image directory |

These roots are explicit expected layouts, not observed ZIP central-directory
facts. The catalogs publish compressed identities, not member inventories or
POSIX mode proof. No archive was downloaded or opened in this work. The
collector must confirm roots and all file types on the runner and fail a
conflict, not auto-detect another root, flatten nested layouts or dereference
links. In particular, no assumption that a selected emulator ZIP contains no
symlinks is established here.

Modes require a reviewed archive-attribute/extractor policy. Record raw ZIP
creator/external attributes, reference extraction modes, installed modes and
any documented official-installer transformation. Require exact comparison
where modes are specified. Missing/ambiguous attributes or an unexplained mode
change block the result; do not chmod payloads until they pass, discard
executable bits or substitute a regular file for a link. Use the frozen
controller's unlinked-regular-file and mode-inventory constraints. Two clean
hosted observations must agree on installed modes and all generated metadata.

## Provenance limitations and review gates

- The JSON pins published size/SHA-1 for five archive selections. Only the
  emulator has established publisher-published SHA-256. TLS/catalog SHA-1 plus
  two hosted-derived SHA-256 observations are not a detached publisher
  signature. The coordinator must review that trust boundary explicitly.
- No command-line-tools archive SHA-256, JAR inventory or emitted version text
  was acquired here. AOSP source at commit
  `bec3de487ca5be856ce856a30f5e430477558194` explains the official metadata route:
  `repository/.../impl/installer/AbstractInstaller.java:62-70` calls
  `InstallerUtil.writePackageXml`, and
  `repository/.../util/InstallerUtil.java:293-339` marshals the real
  `RemotePackage` into `localPackage`. That source is not a verified
  source-to-build receipt for archive build 17093898.
- `--java-home PREPARED` supplies an external runtime. Capture its actual
  executable, release/version text, library/runtime closure and setup
  provenance; this recipe supplies no accepted JDK pin or compatibility result.
  Runner OS, extraction implementation, native libraries, SDK-manager
  dependencies, mode behavior and resource budgets need explicit collector
  evidence. Do not infer them from an existing Java-major setup action.
- Existing `.github/workflows/app-installers.yml:399-431` records ambient
  `cmdline-tools/latest` launcher identity, not this isolated distribution.
  `tool/ci/app_build.py:973-981` locks Flutter pub dependencies, not SDK manager.
  Neither is an independent provenance receipt for this materializer.
- Future source/schema checks and positive/negative collector tests run only
  on GitHub-hosted runners. Cover changed catalog revision/size/checksum,
  dependency/license drift, extra package, bad root/type/mode, one changed or
  missing payload, forged/generated metadata, missing runtime and dirty recipe.
  Hosted results are pending; this report is a source freeze, not a pass.
- The original acquisition report section 6 still requires two independent
  clean hosted runs, comparison and a separate committed immutable review
  before accepted expected JSON. Prepare-only success supplies no fingerprint,
  actual page-size, special-file feasibility, device cleanup, ABI, Next UID,
  PackageManager or availability evidence.

The narrow ownership prohibits workflow/helper/spec/task-pointer changes.
Coordinator review of these exact source hashes precedes collector integration.
