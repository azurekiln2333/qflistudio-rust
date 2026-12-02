# OHOS HAP and APP packaging — frozen P2 source

## Status and ownership

READY / FROZEN for coordinator review on 2026-12-02. This is authored source
and regression coverage, not an executed helper or OHOS build result. P2 ran
no local build, test, syntax check, analyzer, lint, install or artifact download.
P2 performed no staging, commit, checkout or push. The coordinator publishes
and records the hosted results. User icon sources and concurrent work remain
untouched.

P2 changed only the build/package/finalize portions of
`tool/ci/app_build.py`, `tool/ci/package_installer.py`, their two existing test
files, and this report. P5 owns the runtime selector block and
`test_runtime_source.py`. P3 owns workflows. The existing installer guard calls
`validate_runtime_selection_source(selection, manifest.get("source"))`
immediately after the selection/run-ID precondition. P2 preserves that call
and the unchanged payload source/run/attempt verification. No provisional
payload binder or changed-head PR reuse was restored.

## Exact build and output contract

`build()` keeps both Flutter HAP and Hvigor APP generation inside the same
`unsigned_ohos_profile()` context. The temporary profile keeps
`app.signingConfigs=[]`, removes per-product signingConfig/compileSdkVersion,
and sets the Boolean `properties.enableSignTask=false`. Both original config
files are restored byte-for-byte in `finally`, including command failure.
Checked-in bundleName remains `com.azurekiln.qfli.rust`.

After Flutter's existing unsigned arm64 release HAP command,
`build_release()` invokes exactly:

```text
<absolute work_root>/harmonyos-sdk/command-line-tools/bin/hvigorw --mode project -p product=default -p buildMode=release assembleApp --no-daemon
```

The working directory is `<checkout>/ohos`. HOS_SDK_HOME must equal the pinned
work-root SDK path. The wrapper must be a regular file there. No PATH-selected
wrapper, renamed HAP, synthetic APP ZIP or alternate SDK recipe is used.

Build-time discovery requires one `*-unsigned.hap` directly in
`ohos/entry/build/default/outputs/default/` and one `*-unsigned.app` below
`ohos/build/outputs/`. These are discovery contracts, not a claim that the
hosted SDK has produced a particular basename yet. The real emitted paths,
sizes and SHA-256 values are written to `reports/ohos-build-products.json` and
`manifest.ohosBuildProducts` after dependency/lock revalidation succeeds.

The shared product-record verifier binds both recorded products to app source
commit, core commit, pinned Flutter commit, the full checksummed OHOS SDK
identity, verified installed native-runtime run/attempt and exact
native/scripts/workflow Git objects. It requires canonical confined paths,
unsigned extensions, nonlinked files and ancestors, positive sizes and exact
hashes. The pair fits the existing 4 GiB selected-input bound. Packaging reads
the record, never re-globs or self-hashes a replacement pair into provenance.
Staged bytes must still match the build-recorded size/hash.

Final package names remain the coordinator-owned `ci_support.PACKAGE_NAMES`:

- `packages/QFLIRustCore-ohos-arm64-v8a-unsigned.hap`
- `packages/QFLIRustCore-ohos-arm64-v8a-unsigned.app`

Both actual build outputs are archived into the existing one-day
`flutter-packaging-inputs.tar.gz`. Archive inventory hashes must equal the
build record. Intermediate provenance includes OHOS SDK and product records.
The existing 4 GiB/30,000-member bounds and failure cleanup remain intact.
Packages/reports retain the existing 14-day workflow policy.

## pack.info schema evidence and semantic checks

Public source inspected read-only through GitHub API:

- Repository: `openharmony/developtools_packing_tool`
- Immutable revision: `b2aa3f6abcdb0f2d3a63f5220019465e412fe22a`
- Schema example:
  `packing_tool/frameworks/test/unittest/app_packager_test/app_packager_file/pack.info`
- Supporting model/parser: `adapter/ohos/PackInfo.java`,
  `adapter/ohos/JsonUtil.java`, and
  `packing_tool/frameworks/src/json/pack_info_utils.cpp`

The upstream example uses `summary.app.bundleName`,
`summary.app.version.{code,name}`, `summary.modules[].distro` with
`moduleType`/`moduleName`, and `packages[]` with `name`/`moduleType`.
Package names omit the `.hap` extension. This is upstream schema evidence,
not observed output from this project's pinned Huawei SDK mirror. The real
hosted OHOS job must establish its actual APP member names and pack.info
values before acceptance.

The verifier rejects `{}` and missing/malformed metadata. It requires one
entry module and one package. Bundle/version match AppScope and the actual
HAP module.json. Distro name/type match HAP `entry`/`entry`. Package name/type
match the nested HAP basename (removing `.hap` and an optional terminal
`-unsigned` build marker) and entry type. The nested HAP must be a root-level
basename, be the only HAP in APP, and have exactly the standalone HAP size
and streamed SHA-256. Byte identity gives the nested HAP the same verified
arm64 Flutter/runtime/guest inventory without a second extracted copy.

ZIP paths, duplicate/case-colliding members, links and encryption retain the
existing rejection. OHOS adds explicit 30,000-member, 4 GiB expanded-byte and
1 MiB JSON-member limits. Reports retain a bounded schema-source identity,
actual checked app/module/package fields, nested filename, size and digest.
No signature verification or device-installability is inferred from ZIP
content verification. Signing text now names both HAP and APP.

## Independent review blockers addressed

1. `packaging_inputs(args, manifest)` receives the manifest explicitly. Its
   caller and existing non-OHOS test call are updated.
2. Finalizer expected formats derive from each declared filename, so the APP
   row must be `app` and the HAP row must be `hap`.
3. The absolute pinned Hvigor command includes approved `--no-daemon` inside
   the typed unsigned context.
4. pack.info app/version, module distro, package type and filename are checked
   semantically instead of accepting any JSON object.
5. Archival, packaging and finalization share build-recorded source/core/SDK/
   native identities and exact product bytes. A substituted internally valid
   pair or changed staging copy is rejected.
6. `validate_ohos_packages` uses a deferred explicit
   `package_installer.verify_ohos_pair(...)` call, not a bare undefined symbol
   or an app_build self-import. Finalization rechecks the real pair and stored
   verification evidence before candidate success.

## Authored regressions — UNRUN

`test_app_build.py` adds command-level real build_release orchestration with
mocked external tools: exact absolute Hvigor argv, cwd, no-daemon, typed no-sign
state at both commands, byte-exact restoration on HAP and APP command failures,
actual paired intermediate archive bytes and provenance. Additional cases
reject wrong SDK/wrapper, missing/duplicate/linked APP outputs, altered record
source/core/Flutter/SDK/native identities, unsafe path/name, missing sizes,
wrong hashes, changed product bytes and report/manifest disagreement.

`test_package_installer.py` uses real HAP/APP ZIP fixtures with schema-1 runtime
and guest bytes. Cases cover semantic pack.info mismatches and empty object,
missing pack.info, extra/renamed/nested/traversing HAP, equal-size wrong nested
HAP bytes, substituted valid pair, corrupt staged copy and all new bounds.
The full publication/finalization regression packages both fixtures, reaches
and wraps the real cross-module pair verifier, asserts both extensions and
final checksums, and rejects wrong format, missing/extra/changed outputs.
A second-product failure revokes both outputs and stale package reports.

Hosted execution remains required:

```text
python -m unittest discover -s tool/ci -p 'test_*.py' -v
```

The coordinator must record the immutable published SHA, helper run/job
conclusions, actual OHOS assembleApp log and product-record paths, generated
APP pack.info evidence, paired final hashes and artifact upload results.
No new hosted result is claimed by this source freeze. Production signing,
provisioning, target-device execution and UI acceptance remain separate gates.
