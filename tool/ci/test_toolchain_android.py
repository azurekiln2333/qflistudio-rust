"""Hosted-only candidate producer regressions; all external commands are mocked.

Real source capabilities/module APIs and actual disk inventories are exercised.
Structural fixture libraries/drivers never establish execution or provenance.
"""

from contextlib import contextmanager
import copy
import hashlib
import json
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

import toolchain_android as producer


def setUpModule():
    producer.require_hosted_runner()


def write(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(payload)
    return {"size": len(payload), "sha256": hashlib.sha256(payload).hexdigest()}


def write_json(path, value):
    write(path, (json.dumps(value) + "\n").encode("utf-8"))


def fixture_inputs(base, package):
    stage = base / "stage"
    stage.mkdir(parents=True)
    runtimes = {}
    for abi, key in package.ABIS.items():
        original = stage / "native-runtime" / key
        files = []
        for name, payload in (("sysroot/lib/common.rlib", b"common MIR\n"),
                              ("sysroot/lib/host.rlib", (abi + " MIR\n").encode()),
                              ("licenses/LICENSE", b"reviewed license\n"),
                              ("licenses/EMPTY", b"")):
            digest = hashlib.sha256(payload).hexdigest()
            asset = digest + ".bin"
            write(original / "assets/miri" / asset, payload)
            files.append({"path": name, "asset": asset, "size": len(payload), "sha256": digest})
        libraries = []
        for name, role in (("libqfli_miri.so", "adapter"), ("librustc_codegen_cranelift.so", "backend")):
            payload = ("fixture native bytes " + abi + " " + name).encode()
            row = {"path": name, "name": name, "role": role,
                   **write(original / "native/build/runtime" / key / name, payload)}
            libraries.append(row)
            write(original / "android/app/src/main/jniLibs" / abi / name, payload)
        runtimes[abi] = {"files": files, "nativeLibraries": libraries}
    capabilities = package.json_input(producer.ROOT / "toolchain/capabilities.json", 65536)
    write(stage / "assets/qfli-toolchain/capabilities.json", json.dumps(capabilities).encode())
    return stage, runtimes, capabilities


def module_report(stage, package, selection):
    return {"schema": 1, "status": "package_inputs_verified_not_device_accepted",
            "packageName": package.PACKAGE, "coreRevision": producer.CORE_SHA,
            "contractSha": producer.CONTRACT_SHA, "version": "1.2.3", "versionCode": 4,
            "manifestSha256": producer.sha256(stage / "assets/qfli-toolchain/manifest.json"),
            "capabilitiesSha256": producer.sha256(stage / "assets/qfli-toolchain/capabilities.json"),
            "nativeRuntimeSourceSha256": producer.sha256(stage / "native-runtime-source.json"),
            "nativeDriverBuildSha256": producer.sha256(stage / producer.driver.RECEIPT),
            "nativeProducer": {key: selection[key] for key in ("runId", "runAttempt", "sourceCommit")},
            "abis": list(package.ABIS), "runtimeExecuted": False, "deviceExecuted": False}


def static_audit_report(expected, expected_sha256, tools, tools_sha256):
    # This models the saved callable result only; it is not an APK audit.
    report = {key: copy.deepcopy(expected[key]) for key in
              ("schema", "contractSha", "coreSha", "packageName", "apk", "source",
               "sourceObjects", "manifestSha256", "capabilitiesSha256", "nativeProducer",
               "moduleVerification", "driverBuildReceipt", "nativeRuntimeSource", "version", "versionCode")}
    report.update(status="unsigned_candidate_static_verified_not_runtime_accepted",
                  expectedSha256=expected_sha256, androidToolsSha256=tools_sha256, androidTools=tools,
                  runtimeExecuted=False, deviceExecuted=False, nextUidExecuted=False,
                  packageManagerStringTypesVerified=False, availability=False, signing="unsigned",
                  archive={"fixtureOnly": True}, metadata={"fixtureOnly": True},
                  nativeInventory={"fixtureOnly": True},
                  zipAlignment={"verified": True, "pageSizeKiB": 16, "alignmentBytes": 4},
                  compiledManifestPurityVerified=True)
    return report


class PayloadInventoryTests(unittest.TestCase):
    def temporary(self):
        return tempfile.TemporaryDirectory(dir=Path(os.environ["RUNNER_TEMP"]).resolve())

    def test_actual_repository_capability_source_and_both_original_layouts_are_preserved(self):
        with self.temporary() as temporary, producer.module_api() as package:
            stage, runtimes, capabilities = fixture_inputs(Path(temporary), package)
            original = producer.snapshot(stage / "native-runtime", package)
            manifest = producer.initial_manifest(stage, runtimes, package, capabilities, "1.2.3")
            package.unavailable_capabilities(capabilities)
            self.assertEqual(manifest["actions"], [])
            self.assertEqual(manifest["commands"], {})
            self.assertEqual(manifest["limits"]["artifactFiles"], 0)
            self.assertEqual(manifest["limits"]["artifactBytes"], 0)
            self.assertEqual(manifest["limits"]["stdinBytes"], 1048576)
            self.assertEqual(manifest["limits"]["timeoutMs"], 120000)
            self.assertEqual(manifest["limits"]["assetFiles"], 4)
            self.assertEqual(len(manifest["nativeFiles"]), 4)
            self.assertRegex(manifest["assets"]["version"], r"^[0-9a-f]{64}$")
            for abi in package.ABIS:
                selected = [row for row in manifest["assets"]["files"] if row["abi"] in (abi, "common")]
                self.assertEqual({row["path"]: (row["size"], row["sha256"]) for row in selected},
                                 {row["path"]: (row["size"], row["sha256"]) for row in runtimes[abi]["files"]})
                self.assertLessEqual(sum(row["size"] for row in selected), manifest["limits"]["assetBytes"])
            self.assertEqual(sum(row["abi"] == "common" for row in manifest["assets"]["files"]), 3)
            self.assertEqual(sum(row["abi"] == "arm64-v8a" for row in manifest["assets"]["files"]), 1)
            package.verify_assets(stage, manifest, runtimes)
            producer.unchanged(stage / "native-runtime", original, package)
            self.assertEqual(manifest["limits"].keys(), package.LIMITS.keys())

    def test_content_version_is_deterministic_for_input_order_and_changes_with_bytes(self):
        with self.temporary() as temporary, producer.module_api() as package:
            base = Path(temporary)
            first, runtimes, capabilities = fixture_inputs(base / "first", package)
            reverse = copy.deepcopy(runtimes)
            for value in reverse.values():
                value["files"].reverse()
                value["nativeLibraries"].reverse()
            second = base / "second"
            second.mkdir()
            # Retain the actual roots while exercising deterministic projection.
            import shutil
            shutil.copytree(first / "native-runtime", second / "native-runtime")
            one = producer.initial_manifest(first, runtimes, package, capabilities, "1.2.3")
            two = producer.initial_manifest(second, reverse, package, capabilities, "1.2.3")
            self.assertEqual(one["assets"], two["assets"])
            changed = copy.deepcopy(runtimes)
            row = changed["x86_64"]["files"][0]
            original = second / "native-runtime/android-x64/assets/miri" / row["asset"]
            row.update(write(original, b"changed committed fixture MIR\n"))
            third = base / "third"
            third.mkdir()
            shutil.copytree(second / "native-runtime", third / "native-runtime")
            three = producer.initial_manifest(third, changed, package, capabilities, "1.2.3")
            self.assertNotEqual(one["assets"]["version"], three["assets"]["version"])

    def test_unsafe_duplicate_prefix_elf_and_oversized_data_fail_closed(self):
        for mutation in ("unsafe", "duplicate", "prefix", "elf", "oversize", "native-driver"):
            with self.subTest(mutation=mutation), self.temporary() as temporary, producer.module_api() as package:
                stage, runtimes, capabilities = fixture_inputs(Path(temporary), package)
                first = runtimes["arm64-v8a"]["files"][0]
                if mutation == "unsafe":
                    first["path"] = "../outside"
                elif mutation == "duplicate":
                    runtimes["arm64-v8a"]["files"].append(copy.deepcopy(first))
                elif mutation == "prefix":
                    first["path"] = "sysroot"
                elif mutation == "elf":
                    source = stage / "native-runtime/android-arm64/assets/miri" / first["asset"]
                    first.update(write(source, b"\x7fELFfixture not private data"))
                elif mutation == "oversize":
                    first["size"] = 2147483649
                else:
                    runtimes["arm64-v8a"]["nativeLibraries"][0]["path"] = package.DRIVER
                with self.assertRaises((RuntimeError, OSError)):
                    producer.initial_manifest(stage, runtimes, package, capabilities, "1.2.3")

    def test_manifest_finalization_requires_actual_both_abi_bytes_and_compiled_limits(self):
        with self.temporary() as temporary, producer.module_api() as package:
            stage, runtimes, capabilities = fixture_inputs(Path(temporary), package)
            manifest = producer.initial_manifest(stage, runtimes, package, capabilities, "1.2.3")
            receipt = {"contractSha": producer.CONTRACT_SHA,
                       "toolchain": {"compiledLimits": manifest["limits"]}, "abis": {}}
            for abi in package.ABIS:
                path = stage / "jniLibs" / abi / package.DRIVER
                receipt["abis"][abi] = {"driver": {"path": path.relative_to(stage).as_posix(),
                                                   **write(path, (abi + " not runnable").encode())}}
            final = producer.finalize_manifest(stage, manifest, receipt, package)
            self.assertEqual(final, producer.identity(stage / "assets/qfli-toolchain/manifest.json"))
            saved = package.json_input(stage / "assets/qfli-toolchain/manifest.json", 33554432)
            self.assertEqual(len([row for row in saved["nativeFiles"] if row["kind"] == "pie"]), 2)
            package.verify_driver_projection(saved, receipt)
            bad = copy.deepcopy(receipt)
            bad["toolchain"]["compiledLimits"]["artifactFiles"] = 1
            with self.assertRaisesRegex(RuntimeError, "contract/limits"):
                producer.finalize_manifest(stage, manifest, bad, package)
            (stage / "jniLibs/x86_64" / package.DRIVER).write_bytes(b"substituted")
            with self.assertRaisesRegex(RuntimeError, "output bytes"):
                producer.finalize_manifest(stage, manifest, receipt, package)

    def test_closed_snapshot_detects_added_or_changed_file(self):
        with self.temporary() as temporary, producer.module_api() as package:
            root = Path(temporary)
            write(root / "kept", b"raw bytes")
            before = producer.snapshot(root, package)
            write(root / "new", b"not admitted")
            with self.assertRaisesRegex(RuntimeError, "inventory or raw bytes"):
                producer.unchanged(root, before, package)


class RestoreRuntimeTests(PayloadInventoryTests):
    def test_sidecar_filename_hash_and_exact_archive_inventory_are_required(self):
        for mutation in ("none", "hash", "filename", "extra", "missing-abi"):
            with self.subTest(mutation=mutation), self.temporary() as temporary, producer.module_api() as package:
                base = Path(temporary)
                downloaded, stage = base / "downloads", base / "stage"
                downloaded.mkdir()
                stage.mkdir()
                selection = {"artifacts": [{"name": "native-runtime-" + key} for key in producer.REQUIRED]}
                for key in producer.REQUIRED:
                    path = downloaded / ("native-runtime-" + key + ".tar.gz")
                    write(path, (key + " fixture archive").encode())
                    write(path.with_suffix(".gz.sha256"), (producer.sha256(path) + "  " + path.name + "\n").encode())
                if mutation == "hash":
                    path.with_suffix(".gz.sha256").write_bytes(("0" * 64 + "  " + path.name + "\n").encode())
                elif mutation == "filename":
                    path.with_suffix(".gz.sha256").write_bytes((producer.sha256(path) + "  wrong.tar.gz\n").encode())
                elif mutation == "extra":
                    write(downloaded / "unselected", b"extra")
                elif mutation == "missing-abi":
                    selection["artifacts"].pop()
                with mock.patch.object(producer.app_build, "validate_runtime_selection_source"), \
                        mock.patch.object(producer.app_build, "extract_runtime") as extract, \
                        mock.patch.object(producer.app_build, "verify_runtime_payload", return_value={}) as verify:
                    if mutation == "none":
                        result = producer.restore_runtimes(stage, downloaded, selection, package)
                        self.assertEqual(set(result), set(package.ABIS))
                        self.assertEqual(extract.call_count, 2)
                        self.assertEqual(verify.call_count, 2)
                    else:
                        with self.assertRaises((RuntimeError, OSError)):
                            producer.restore_runtimes(stage, downloaded, selection, package)


class OrchestrationTests(PayloadInventoryTests):
    def run_build_case(self, failure=None):
        with self.temporary() as temporary, producer.module_api() as real_package:
            base = Path(temporary)
            root, core, toolchain, ndk = (base / name for name in ("checkout", "core", "rust", "ndk"))
            for path in (root, core, toolchain, ndk):
                path.mkdir()
            work, output, downloads = base / "work", base / "out", base / "downloads"
            downloads.mkdir()
            dart, gradle = base / "dart", base / "gradle"
            rustc, cargo = toolchain / "bin/rustc", toolchain / "bin/cargo"
            for path in (dart, gradle, rustc, cargo):
                write(path, b"prepared executable fixture")
                path.chmod(0o755)
            write(ndk / "source.properties", b"Pkg.Revision = 27.0.12077973\n")
            capabilities = real_package.json_input(producer.ROOT / "toolchain/capabilities.json", 65536)
            selection = {"runId": "17", "runAttempt": "2", "sourceCommit": "a" * 40,
                         "inputCompatibility": {"method": "exact_git_objects", "objects": {"native": "b" * 40}},
                         "artifacts": []}
            selection_file = base / "selection.json"
            write_json(selection_file, selection)
            tools_file = base / "android-tools.json"
            tools = {"schema": 1, "fixtureOnly": True}
            write_json(tools_file, tools)
            tools_hash = producer.sha256(tools_file)
            binding = {"source": {"repository": "owner/repo", "commit": "a" * 40,
                                  "ref": "refs/heads/main", "event": "push", "runId": "99", "runAttempt": "1"},
                       "runtimeObjects": {"native": "b" * 40}, "objects": {"native": "b" * 40}}
            receipt = {}
            commands = []
            audit_finished = False
            def source_capture(*args):
                if audit_finished and failure == "source":
                    changed = copy.deepcopy(binding)
                    changed["source"]["commit"] = "d" * 40
                    return changed
                return binding
            class Package:
                ROOT = root
                CONTRACT_SHA = real_package.CONTRACT_SHA
                PACKAGE = real_package.PACKAGE
                ABIS = real_package.ABIS
                DRIVER = real_package.DRIVER
                regular_tree = staticmethod(real_package.regular_tree)
                json_input = staticmethod(real_package.json_input)
                pubspec_version = staticmethod(lambda: ("1.2.3", 4))
                unavailable_capabilities = staticmethod(real_package.unavailable_capabilities)
                safe_path = staticmethod(real_package.safe_path)
                native_name = staticmethod(real_package.native_name)
                verify_core_capabilities = mock.Mock()
            @contextmanager
            def module(*args):
                yield Package
            def restore(stage, *args):
                scratch, runtimes, _ = fixture_inputs(base / "fixture", real_package)
                import shutil
                shutil.copytree(scratch / "native-runtime", stage / "native-runtime")
                return runtimes
            def command(arguments, log, **kwargs):
                text = [str(item) for item in arguments]
                commands.append((text, kwargs))
                if text == [str(gradle), "--version"]:
                    return "Gradle 8.14\n"
                if text == [str(dart), "--version"]:
                    return "Dart SDK version: fixture\n"
                stage = work / "stage"
                if str(core / producer.GENERATOR) in text:
                    # Fixture only: the production path calls actual Core CLI.
                    raw = json.dumps(capabilities).encode()
                    write(stage / "assets/qfli-toolchain/capabilities.json", raw)
                    write(stage / "capabilities.sha256", hashlib.sha256(raw).hexdigest().encode())
                elif str(root / "scripts/toolchain_driver_build.py") in text:
                    manifest = real_package.json_input(stage / "assets/qfli-toolchain/manifest.json", 33554432)
                    receipt.update(contractSha=producer.CONTRACT_SHA,
                                   toolchain={"compiledLimits": manifest["limits"]}, abis={})
                    for abi in real_package.ABIS:
                        path = stage / "jniLibs" / abi / real_package.DRIVER
                        receipt["abis"][abi] = {"driver": {"path": path.relative_to(stage).as_posix(),
                                                           **write(path, b"not an executable")}}
                    write_json(stage / producer.driver.RECEIPT, receipt)
                elif str(root / producer.MODULE / "prepare_inputs.py") in text:
                    verification = root / producer.MODULE / "build/generated/verified-toolchain/verification.json"
                    write_json(verification, module_report(stage, Package, selection))
                elif "assembleRelease" in text:
                    folder = root / producer.MODULE / "build/outputs/apk/release"
                    write(folder / "toolchain-release-unsigned.apk", b"fixture APK, not a build pass")
                    write_json(folder / "output-metadata.json", {"applicationId": real_package.PACKAGE,
                        "variantName": "release", "elements": [{"versionName": "1.2.3", "versionCode": 4,
                            "filters": [], "outputFile": "toolchain-release-unsigned.apk"}]})
                return "mocked hosted command\n"
            def audit(apk, generated, expected_file, expected_hash, android_tools, tools_digest, audit_output, **kwargs):
                nonlocal audit_finished
                self.assertEqual(generated, root / producer.MODULE / "build/generated/verified-toolchain")
                self.assertEqual(kwargs, {"root": root})
                self.assertEqual((android_tools, tools_digest), (tools_file, tools_hash))
                self.assertEqual(expected_hash, producer.sha256(expected_file))
                self.assertFalse(audit_output.exists())
                expected = producer.driver.json_input(expected_file, 33554432)
                report = static_audit_report(expected, expected_hash, tools, tools_digest)
                if failure == "audit":
                    report["status"] = "failed"
                    report["error"] = "actual verifier failure fixture"
                write_json(audit_output / producer.apk_audit.REPORT, report)
                if failure == "audit":
                    raise RuntimeError("actual verifier failure fixture")
                if failure == "stage":
                    write(work / "stage/unselected-after-audit", b"unselected bytes")
                audit_finished = True
                return report
            with module(), mock.patch.object(producer, "module_api", side_effect=module), \
                    mock.patch.object(producer, "committed_inputs", side_effect=source_capture), \
                    mock.patch.object(producer, "core_inputs", return_value={"commit": producer.CORE_SHA}), \
                    mock.patch.object(producer.driver, "pinned_toolchain", return_value=(rustc, cargo)), \
                    mock.patch.object(producer.driver, "verify_ndk"), \
                    mock.patch.object(producer.app_build, "validate_runtime_selection_source"), \
                    mock.patch.object(producer.app_build, "select_runtime_source", return_value=selection), \
                    mock.patch.object(producer, "restore_runtimes", side_effect=restore), \
                    mock.patch.object(producer.driver, "verify_driver_build", side_effect=lambda *a, **k: copy.deepcopy(receipt)), \
                    mock.patch.object(producer.apk_audit, "verify_apk", side_effect=audit) as audit_call, \
                    mock.patch.object(producer, "run", side_effect=command), \
                    mock.patch.object(producer.sys, "platform", "linux"):
                arguments = (selection_file, downloads, core, dart, toolchain, ndk, gradle,
                             tools_file, tools_hash, work, output)
                if failure:
                    message = {"audit": "actual verifier failure fixture",
                               "stage": "Diagnostic input inventory or raw bytes changed",
                               "source": "Candidate source changed during static audit"}[failure]
                    with self.assertRaisesRegex(RuntimeError, message):
                        producer.build(*arguments, root=root)
                    report = producer.driver.json_input(output / "reports" / producer.REPORT)
                    self.assertEqual(report["status"], "failed")
                    self.assertIs(report["apkAudited"], False)
                    for name in ("apk", "staticAudit", "staticAuditExpected"):
                        self.assertNotIn(name, report)
                    self.assertIn(message, report["error"])
                else:
                    report = producer.build(*arguments, root=root)
                audit_call.assert_called_once()
            for key in ("runtimeExecuted", "deviceExecuted", "available"):
                self.assertIs(report[key], False)
            if failure:
                return
            self.assertEqual(report["status"], "diagnostic_unsigned_candidate_static_verified_not_runtime_accepted")
            self.assertIs(report["apkAudited"], True)
            saved_audit = Path(report["staticAudit"]["path"])
            self.assertEqual({key: report["staticAudit"][key] for key in ("size", "sha256")},
                             producer.identity(saved_audit))
            self.assertEqual(report["versionCode"], 4)
            self.assertEqual(Package.verify_core_capabilities.call_count, 1)
            argv = [row[0] for row in commands]
            self.assertEqual(sum(str(root / "scripts/toolchain_driver_build.py") in row for row in argv), 1)
            gradle_call = next(row for row in argv if "assembleRelease" in row)
            self.assertEqual(gradle_call[gradle_call.index("--project-dir") + 1], str(root / producer.MODULE))
            self.assertNotIn("gradlew", " ".join(gradle_call))
            expected = real_package.json_input(Path(report["staticAuditExpected"]["path"]), 33554432)
            self.assertEqual(len(expected["nativeFiles"]), 6)
            self.assertTrue(all(row["path"].startswith("lib/") for row in expected["nativeFiles"]))
            self.assertEqual(expected["apk"]["sha256"], report["apk"]["sha256"])
            self.assertEqual(report, real_package.json_input(output / "reports" / producer.REPORT, 33554432))

    def test_real_core_driver_module_gradle_order_and_static_audit_output_handoff(self):
        self.run_build_case()

    def test_static_audit_failure_keeps_saved_candidate_failed_and_unaudited(self):
        self.run_build_case(failure="audit")

    def test_post_audit_stage_or_source_drift_keeps_candidate_failed(self):
        for failure in ("stage", "source"):
            with self.subTest(failure=failure):
                self.run_build_case(failure=failure)

    def test_unhosted_invocation_never_queries_sources_or_writes(self):
        with mock.patch.object(producer, "require_hosted_runner", side_effect=RuntimeError("hosted-only")), \
                mock.patch.object(producer, "committed_inputs") as capture:
            with self.assertRaisesRegex(RuntimeError, "hosted-only"):
                producer.build(*(Path("unused") for _ in range(11)))
            capture.assert_not_called()


class StaticAuditTests(unittest.TestCase):
    @contextmanager
    def fixture(self):
        with tempfile.TemporaryDirectory(dir=Path(os.environ["RUNNER_TEMP"]).resolve()) as temporary, \
                producer.module_api() as real_package:
            base = Path(temporary)
            root = base / "checkout"
            root.mkdir()
            package = SimpleNamespace(ROOT=root, PACKAGE=real_package.PACKAGE,
                                      json_input=real_package.json_input, regular_tree=real_package.regular_tree)
            stage, runtimes, capabilities = fixture_inputs(base / "work", real_package)
            manifest = producer.initial_manifest(stage, runtimes, real_package, capabilities, "1.2.3")
            receipt = {"contractSha": producer.CONTRACT_SHA,
                       "toolchain": {"compiledLimits": manifest["limits"]}, "abis": {}}
            for abi in real_package.ABIS:
                path = stage / "jniLibs" / abi / real_package.DRIVER
                receipt["abis"][abi] = {"driver": {"path": path.relative_to(stage).as_posix(),
                                                       **write(path, (abi + " not executable").encode())}}
            producer.finalize_manifest(stage, manifest, receipt, real_package)
            write_json(stage / producer.driver.RECEIPT, receipt)
            selection = {"runId": "17", "runAttempt": "2", "sourceCommit": "a" * 40}
            write_json(stage / "native-runtime-source.json", selection)
            generated = root / producer.MODULE / "build/generated/verified-toolchain"
            write_json(generated / "verification.json", module_report(stage, real_package, selection))
            apk = base / "output/packages/candidate-unsigned.apk"
            apk_identity = write(apk, b"fixture candidate bytes, not a valid APK")
            binding = {"source": {"repository": "owner/repo", "commit": "b" * 40,
                                  "ref": "refs/heads/main", "event": "push",
                                  "runId": "99", "runAttempt": "1"},
                       "objects": {name: "c" * 40 for name in producer.SOURCE_INPUTS},
                       "runtimeObjects": {name: "c" * 40 for name in producer.app_build.RUNTIME_INPUTS}}
            tools = {"schema": 1, "buildToolsVersion": "36.0.0"}
            for name in ("aapt2", "zipalign"):
                path = base / "sdk/build-tools/36.0.0" / name
                tools[name] = {"path": str(path), **write(path, (name + " not executable").encode())}
            tools_file = base / "android-tools.json"
            write_json(tools_file, tools)
            tools_hash = producer.sha256(tools_file)
            expected = producer.audit_expected(stage, package, binding, "1.2.3", 4, apk_identity)
            expected_file = base / "output/reports/apk-expected.json"
            write_json(expected_file, expected)
            expected_hash = producer.sha256(expected_file)
            audit_output = base / "output/reports/static-audit"
            report = static_audit_report(expected, expected_hash, tools, tools_hash)
            def invoke():
                return producer.verify_static_audit(apk, generated, expected_file, tools_file, tools_hash,
                                                    audit_output, binding, package, "1.2.3", 4,
                                                    stage=stage, root=root)
            yield SimpleNamespace(root=root, package=package, stage=stage, generated=generated, apk=apk,
                                  binding=binding, tools=tools, tools_file=tools_file, tools_hash=tools_hash,
                                  expected=expected, expected_file=expected_file, expected_hash=expected_hash,
                                  output=audit_output, report=report, invoke=invoke)

    def save(self, fixture, record=None):
        record = copy.deepcopy(fixture.report if record is None else record)
        write_json(fixture.output / producer.apk_audit.REPORT, record)
        return record

    def test_actual_boundary_binds_generated_directory_and_saved_report_bytes(self):
        with self.fixture() as fixture:
            self.assertFalse(fixture.output.exists())
            with mock.patch.object(producer.apk_audit, "verify_apk",
                                   side_effect=lambda *a, **k: self.save(fixture)) as audit:
                result = fixture.invoke()
            audit.assert_called_once_with(fixture.apk, fixture.generated, fixture.expected_file,
                                          fixture.expected_hash, fixture.tools_file, fixture.tools_hash,
                                          fixture.output, root=fixture.root)
            self.assertNotEqual(fixture.generated, fixture.stage)
            saved_path = fixture.output / producer.apk_audit.REPORT
            self.assertEqual(result, {"path": str(saved_path), **producer.identity(saved_path)})

    def test_returned_only_success_without_persisted_report_is_rejected(self):
        with self.fixture() as fixture, \
                mock.patch.object(producer.apk_audit, "verify_apk", return_value=fixture.report):
            with self.assertRaises(OSError):
                fixture.invoke()
            self.assertFalse(fixture.output.exists())

    def test_returned_and_persisted_results_must_match_recursively_and_by_type(self):
        for mutation in ("source", "schema-type", "flag-type"):
            with self.subTest(mutation=mutation), self.fixture() as fixture:
                def audit(*args, **kwargs):
                    result = self.save(fixture)
                    if mutation == "source":
                        result["source"]["commit"] = "d" * 40
                    elif mutation == "schema-type":
                        result["schema"] = True
                    else:
                        result["runtimeExecuted"] = 0
                    return result
                with mock.patch.object(producer.apk_audit, "verify_apk", side_effect=audit), \
                        self.assertRaises(RuntimeError):
                    fixture.invoke()

    def test_saved_report_cannot_self_attest_changed_identity_or_acceptance(self):
        mutations = [
            (("schema",), True), (("status",), "failed"), (("contractSha",), "d" * 40),
            (("coreSha",), "d" * 40), (("packageName",), "other.toolchain"),
            (("source", "runAttempt"), "2"), (("sourceObjects", "native"), "d" * 40),
            (("apk", "sha256"), "d" * 64), (("expectedSha256",), "d" * 64),
            (("androidToolsSha256",), "d" * 64), (("androidTools", "schema"), True),
            (("manifestSha256",), "d" * 64), (("capabilitiesSha256",), "d" * 64),
            (("nativeProducer", "runAttempt"), "1"),
            (("moduleVerification", "sha256"), "d" * 64),
            (("driverBuildReceipt", "sha256"), "d" * 64),
            (("nativeRuntimeSource", "sha256"), "d" * 64),
            (("version",), "1.2.4"), (("versionCode",), 5), (("versionCode",), True),
            (("signing",), "debug"), (("compiledManifestPurityVerified",), False),
            (("zipAlignment", "verified"), 1), (("zipAlignment", "pageSizeKiB"), 4),
            (("unreviewedField",), True),
        ]
        mutations.extend(((name,), value) for name in ("runtimeExecuted", "deviceExecuted", "nextUidExecuted",
                         "packageManagerStringTypesVerified", "availability") for value in (True, 0))
        for keys, value in mutations:
            with self.subTest(keys=keys, value=value), self.fixture() as fixture:
                wrong = copy.deepcopy(fixture.report)
                target = wrong
                for key in keys[:-1]:
                    target = target[key]
                target[keys[-1]] = value
                with mock.patch.object(producer.apk_audit, "verify_apk",
                                       side_effect=lambda *a, **k: self.save(fixture, wrong)), \
                        self.assertRaises(RuntimeError):
                    fixture.invoke()

    def test_wrong_expected_input_rejects_before_external_audit(self):
        mutations = [(("schema",), True), (("contractSha",), "d" * 40), (("coreSha",), "d" * 40),
                     (("packageName",), "other.package"), (("source", "commit"), "d" * 40),
                     (("sourceObjects", "native"), "d" * 40), (("version",), "1.2.4"),
                     (("versionCode",), True), (("apk", "sha256"), "d" * 64),
                     (("manifestSha256",), "d" * 64), (("capabilitiesSha256",), "d" * 64),
                     (("nativeProducer", "runAttempt"), "1")]
        mutations.extend(((name, "sha256"), "d" * 64) for name in
                         ("moduleVerification", "driverBuildReceipt", "nativeRuntimeSource"))
        for keys, value in mutations:
            with self.subTest(keys=keys), self.fixture() as fixture:
                wrong = copy.deepcopy(fixture.expected)
                target = wrong
                for key in keys[:-1]:
                    target = target[key]
                target[keys[-1]] = value
                write_json(fixture.expected_file, wrong)
                with mock.patch.object(producer.apk_audit, "verify_apk") as audit, \
                        self.assertRaises(RuntimeError):
                    fixture.invoke()
                audit.assert_not_called()

    def test_changed_receipt_files_reject_before_external_audit(self):
        for name in ("module", "driver", "native", "manifest", "capabilities"):
            with self.subTest(name=name), self.fixture() as fixture:
                paths = {"module": fixture.generated / "verification.json",
                         "driver": fixture.stage / producer.driver.RECEIPT,
                         "native": fixture.stage / "native-runtime-source.json",
                         "manifest": fixture.stage / "assets/qfli-toolchain/manifest.json",
                         "capabilities": fixture.stage / "assets/qfli-toolchain/capabilities.json"}
                # Preserve valid JSON while changing the independently frozen bytes.
                path = paths[name]
                path.write_bytes(path.read_bytes() + b" ")
                with mock.patch.object(producer.apk_audit, "verify_apk") as audit, \
                        self.assertRaises(RuntimeError):
                    fixture.invoke()
                audit.assert_not_called()

    def test_candidate_expected_and_tools_mutations_during_audit_reject(self):
        for name in ("apk", "expected_file", "tools_file"):
            with self.subTest(name=name), self.fixture() as fixture:
                def audit(*args, **kwargs):
                    report = self.save(fixture)
                    path = getattr(fixture, name)
                    path.write_bytes(path.read_bytes() + b" ")
                    return report
                with mock.patch.object(producer.apk_audit, "verify_apk", side_effect=audit), \
                        self.assertRaisesRegex(RuntimeError, "inputs changed after verification"):
                    fixture.invoke()

    def test_wrong_tools_digest_rejects_before_external_audit(self):
        with self.fixture() as fixture:
            fixture.tools_file.write_bytes(fixture.tools_file.read_bytes() + b" ")
            with mock.patch.object(producer.apk_audit, "verify_apk") as audit, \
                    self.assertRaisesRegex(RuntimeError, "tools digest differs before static audit"):
                fixture.invoke()
            audit.assert_not_called()

    def test_external_verifier_exception_propagates(self):
        with self.fixture() as fixture, \
                mock.patch.object(producer.apk_audit, "verify_apk", side_effect=RuntimeError("audit failed")), \
                self.assertRaisesRegex(RuntimeError, "audit failed"):
            fixture.invoke()


class CommandLineTests(unittest.TestCase):
    def test_build_cli_requires_explicit_android_tools_and_digest(self):
        path = str(Path(os.environ["RUNNER_TEMP"]).resolve() / "unused")
        options = ("selection-file", "runtime-dir", "core-dir", "dart", "rust-toolchain",
                   "ndk", "gradle", "android-tools", "work-root", "output-dir")
        argv = ["build", *(part for name in options for part in ("--" + name, path)),
                "--android-tools-sha256", "d" * 64]
        for omitted in ("--android-tools", "--android-tools-sha256"):
            missing = list(argv)
            index = missing.index(omitted)
            del missing[index:index + 2]
            with self.subTest(omitted=omitted), mock.patch.object(producer, "build") as build, \
                    mock.patch.object(producer.sys, "stderr"), self.assertRaises(SystemExit) as error:
                producer.main(missing)
            self.assertEqual(error.exception.code, 2)
            build.assert_not_called()
        with mock.patch.object(producer, "build", return_value={}) as build, mock.patch("builtins.print"):
            self.assertEqual(producer.main(argv), 0)
        build.assert_called_once_with(*(Path(path) for _ in range(8)), "d" * 64, Path(path), Path(path))


if __name__ == "__main__":
    unittest.main()
