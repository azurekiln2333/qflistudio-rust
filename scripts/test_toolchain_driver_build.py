"""Hosted-only source and receipt-boundary regressions for the Rust driver.

These tests intentionally do not build, restore, download, execute an Android
binary, or manufacture a driver receipt. The native driver, committed lockfile,
ABI header and selected runtime inputs are separate hosted prerequisites.
"""

import copy
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest import mock

import toolchain_driver_build as driver


VALID_LIMITS = {
    "assetBytes": 2_147_483_648, "assetFiles": 100_000,
    "stdinBytes": 1_048_576, "argvCount": 64, "argvBytes": 16_384,
    "timeoutMs": 120_000, "eventLineBytes": 65_536,
    "retainedOutputBytes": 131_072, "artifactBytes": 33_554_432, "artifactFiles": 64,
}


def write_manifest_inputs(root, *, limits=None):
    assets = root / "assets/qfli-toolchain"
    assets.mkdir(parents=True)
    capabilities = {
        "schema": 1, "protocol": "qfli-toolchain/1", "revision": 1,
        "language": "rust", "languages": ["rust"],
        "platforms": {
            "android": {"actions": [], "commands": {}, "delivery": "none",
                        "presentation": "caller", "nestedPath": False},
            "ohos": {"actions": [], "commands": {}, "delivery": "none",
                     "presentation": "receiver", "nestedPath": False},
        },
    }
    manifest = {
        "schema": 1, "platform": "android",
        "packageName": "com.azurekiln.qfli.rust.toolchain",
        "capabilities": capabilities, "actions": [], "commands": {},
        "limits": dict(VALID_LIMITS if limits is None else limits),
    }
    (assets / "capabilities.json").write_text(json.dumps(capabilities), encoding="utf-8")
    (assets / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return assets / "manifest.json", manifest


def setUpModule():
    driver.require_hosted_runner()


class ReceiptInputTests(unittest.TestCase):
    def temp_root(self):
        return tempfile.TemporaryDirectory(dir=os.environ["RUNNER_TEMP"])

    def test_amendment_four_contract_is_the_only_receipt_contract(self):
        self.assertEqual(driver.CONTRACT_SHA, "bd9a9e5fd29ed2fbdaef3309efb719ea43fcbfcd")
        self.assertEqual(driver.RECEIPT, "native-driver-build.json")
        self.assertEqual(set(driver.ABIS), {"arm64-v8a", "x86_64"})
        self.assertEqual(driver.EXTENSION_SYMBOLS, (
            "qfli_miri_create_analysis_with_project",
            "qfli_miri_create_snapshot_run",
            "qfli_miri_toolchain_output_status",
        ))

    def test_receipt_json_rejects_duplicate_bom_float_and_constants(self):
        with self.temp_root() as temporary:
            path = Path(temporary) / "record.json"
            cases = (
                b'{"schema":1,"schema":1}',
                b'\xef\xbb\xbf{}',
                b'{"schema":1.0}',
                b'{"schema":NaN}',
                b'{"schema":Infinity}',
            )
            for payload in cases:
                with self.subTest(payload=payload):
                    path.write_bytes(payload)
                    with self.assertRaises(RuntimeError):
                        driver.json_input(path)

    def test_receipt_json_is_bounded_before_decoding(self):
        with self.temp_root() as temporary:
            path = Path(temporary) / "record.json"
            path.write_bytes(b"{" + b"a" * driver.MAX_RECEIPT_BYTES + b"}")
            with self.assertRaises(RuntimeError):
                driver.json_input(path)

    def test_nested_receipt_comparison_rejects_bool_integer_coercion(self):
        with self.assertRaises(RuntimeError):
            driver.require_same_record({"value": True}, {"value": 1})
        driver.require_same_record(
            {"items": [{"value": False}], "value": 1},
            {"items": [{"value": False}], "value": 1},
        )

    def test_verify_requires_receipt_before_any_runtime_acceptance(self):
        with self.temp_root() as temporary:
            stage = Path(temporary) / "stage"
            stage.mkdir()
            (stage / "native-driver-build.json").write_text("{}\n", encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "receipt"):
                driver.verify_driver_build(stage, {})

    def test_empty_profiles_are_the_only_source_projection(self):
        with self.temp_root() as temporary:
            stage = Path(temporary) / "stage"
            path, manifest = write_manifest_inputs(stage)
            accepted, limits = driver.verify_manifest_inputs(stage)
            self.assertEqual(accepted["actions"], [])
            self.assertEqual(limits, VALID_LIMITS)
            self.assertTrue(all(type(value) is int for value in limits.values()))
            path.write_text(json.dumps(dict(manifest, actions=[{"action": "run"}])), encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "Nonempty driver profiles"):
                driver.verify_manifest_inputs(stage)

    def test_compiled_limits_reject_invalid_types_and_out_of_range_values(self):
        with self.temp_root() as temporary:
            stage = Path(temporary) / "stage"
            path, manifest = write_manifest_inputs(stage)
            for name, (minimum, maximum) in driver.LIMIT_RANGES.items():
                # True must not pass Python's bool-is-an-int equality rule.
                for value in (True, False, None, str(minimum), [minimum, maximum],
                              minimum - 1, maximum + 1):
                    with self.subTest(limit=name, value=value):
                        changed = dict(manifest, limits=dict(VALID_LIMITS, **{name: value}))
                        path.write_text(json.dumps(changed), encoding="utf-8")
                        with self.assertRaisesRegex(RuntimeError, "Invalid driver limit: " + name):
                            driver.verify_manifest_inputs(stage)
            path.write_text(json.dumps(dict(manifest, limits=dict(VALID_LIMITS, timeoutMs=1000.0))),
                            encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "Noninteger JSON number"):
                driver.verify_manifest_inputs(stage)

    def test_compiled_limits_require_the_complete_closed_inventory(self):
        with self.temp_root() as temporary:
            stage = Path(temporary) / "stage"
            path, manifest = write_manifest_inputs(stage)
            incomplete = dict(VALID_LIMITS)
            del incomplete["stdinBytes"]
            for limits in (incomplete, dict(VALID_LIMITS, unexpected=1)):
                with self.subTest(limits=limits):
                    path.write_text(json.dumps(dict(manifest, limits=limits)), encoding="utf-8")
                    with self.assertRaisesRegex(RuntimeError, "compiled limits"):
                        driver.verify_manifest_inputs(stage)


class HostedLockPreparationTests(unittest.TestCase):
    def temp_root(self):
        return tempfile.TemporaryDirectory(dir=os.environ["RUNNER_TEMP"])

    def inputs(self, temporary):
        base = Path(temporary)
        root, toolchain, work = base / "checkout", base / "toolchain", base / "lock-work"
        adapter = root / "native/miri_adapter"
        adapter.mkdir(parents=True)
        (adapter / "Cargo.toml").write_bytes((driver.ROOT / "native/miri_adapter/Cargo.toml").read_bytes())
        (adapter / "Cargo.lock").write_bytes((driver.ROOT / "native/miri_adapter/Cargo.lock").read_bytes())
        toolchain.mkdir()
        return root, toolchain, work

    @staticmethod
    def scratch_source(root, work):
        source = work / "source"
        source.mkdir()
        (source / "Cargo.toml").write_bytes((driver.ROOT / driver.DRIVER_SOURCE / "Cargo.toml").read_bytes())
        return source

    def test_prepare_lock_resolves_standalone_source_then_fetches_only_verified_pins(self):
        with self.temp_root() as temporary:
            root, toolchain, work = self.inputs(temporary)
            baseline = root / "native/miri_adapter/Cargo.lock"
            original = baseline.read_bytes()
            cargo = toolchain / "bin/cargo"
            source = work / "source"
            steps = []
            def record_command(command, **kwargs):
                steps.append(command[1])
                return subprocess.CompletedProcess(command, 0)
            def record_verification(lock, reference):
                steps.append("verify-lock")
                self.assertEqual(lock, source / "Cargo.lock")
                self.assertEqual(reference, baseline)
                self.assertEqual(lock.read_bytes(), original)
            with mock.patch.object(driver, "pinned_toolchain", return_value=(toolchain / "bin/rustc", cargo)) as pin, \
                    mock.patch.object(driver, "stage_source", side_effect=self.scratch_source) as stage, \
                    mock.patch.object(driver, "verify_lock", side_effect=record_verification) as verify, \
                    mock.patch.object(driver.subprocess, "run", side_effect=record_command) as run:
                lock = driver.prepare_lock(toolchain, work, root=root)
            environment = driver.command_environment(work, toolchain)
            metadata = [str(cargo), "metadata", "--manifest-path", str(source / "Cargo.toml"), "--format-version=1"]
            self.assertEqual(run.call_args_list, [
                mock.call(metadata + ["--no-deps"], env=environment, cwd=source, check=True,
                          stdout=subprocess.DEVNULL, timeout=300),
                mock.call([str(cargo), "fetch", "--locked", "--manifest-path", str(source / "Cargo.toml")],
                          env=environment, cwd=source, check=True, timeout=600),
                mock.call(metadata + ["--locked", "--offline"], env=environment, cwd=source, check=True,
                          stdout=subprocess.DEVNULL, timeout=300),
            ])
            self.assertEqual(steps, ["metadata", "verify-lock", "fetch", "metadata"])
            pin.assert_called_once_with(toolchain.resolve())
            stage.assert_called_once_with(root, work)
            verify.assert_called_once_with(source / "Cargo.lock", baseline)
            self.assertEqual(lock, source / "Cargo.lock")
            self.assertEqual(baseline.read_bytes(), original)
            self.assertFalse((root / driver.DRIVER_SOURCE / "Cargo.lock").exists())
            self.assertFalse((work / driver.RECEIPT).exists())

    def test_resolution_failure_never_reaches_lock_acceptance_or_receipt(self):
        with self.temp_root() as temporary:
            root, toolchain, work = self.inputs(temporary)
            original = (root / "native/miri_adapter/Cargo.lock").read_bytes()
            failure = subprocess.CalledProcessError(1, ["cargo", "metadata"])
            with mock.patch.object(driver, "pinned_toolchain", return_value=(toolchain / "bin/rustc", toolchain / "bin/cargo")), \
                    mock.patch.object(driver, "stage_source", side_effect=self.scratch_source), \
                    mock.patch.object(driver, "verify_lock") as verify, \
                    mock.patch.object(driver.subprocess, "run", side_effect=failure) as run:
                with self.assertRaises(subprocess.CalledProcessError):
                    driver.prepare_lock(toolchain, work, root=root)
            self.assertEqual(run.call_count, 1)
            verify.assert_not_called()
            self.assertEqual((root / "native/miri_adapter/Cargo.lock").read_bytes(), original)
            self.assertFalse((root / driver.DRIVER_SOURCE / "Cargo.lock").exists())
            self.assertFalse((work / driver.RECEIPT).exists())

    def test_unreviewed_resolution_is_rejected_before_dependency_fetch(self):
        with self.temp_root() as temporary:
            root, toolchain, work = self.inputs(temporary)
            with mock.patch.object(driver, "pinned_toolchain", return_value=(toolchain / "bin/rustc", toolchain / "bin/cargo")), \
                    mock.patch.object(driver, "stage_source", side_effect=self.scratch_source), \
                    mock.patch.object(driver, "verify_lock", side_effect=RuntimeError("unreviewed lock")), \
                    mock.patch.object(driver.subprocess, "run", return_value=subprocess.CompletedProcess([], 0)) as run:
                with self.assertRaisesRegex(RuntimeError, "unreviewed lock"):
                    driver.prepare_lock(toolchain, work, root=root)
            self.assertEqual(run.call_count, 1)
            self.assertEqual(run.call_args.args[0][1], "metadata")
            self.assertFalse((root / driver.DRIVER_SOURCE / "Cargo.lock").exists())
            self.assertFalse((work / driver.RECEIPT).exists())

    def test_environment_uses_scratch_cache_and_excludes_tokens_and_rust_overrides(self):
        excluded = ("GH_TOKEN", "GITHUB_TOKEN", "RUSTFLAGS", "CARGO_ENCODED_RUSTFLAGS",
                    "RUSTC", "RUSTC_WRAPPER", "RUSTC_WORKSPACE_WRAPPER")
        with mock.patch.dict(os.environ, {name: "not-forwarded" for name in excluded}):
            environment = driver.command_environment(Path("work"), Path("toolchain"))
        self.assertTrue(set(excluded).isdisjoint(environment))
        self.assertEqual(environment["CARGO_HOME"], str(Path("work/cargo-home")))
        self.assertEqual(environment["CARGO_TARGET_DIR"], str(Path("work/target")))
        self.assertEqual(environment["PATH"].split(os.pathsep)[0], str(Path("toolchain/bin")))
        self.assertEqual(environment["PYTHONDONTWRITEBYTECODE"], "1")

    def test_unhosted_lock_preparation_stops_before_subprocess_or_source_copy(self):
        with mock.patch.object(driver, "require_hosted_runner", side_effect=RuntimeError("hosted-only")), \
                mock.patch.object(driver, "stage_source") as stage, \
                mock.patch.object(driver.subprocess, "run") as run:
            with self.assertRaisesRegex(RuntimeError, "hosted-only"):
                driver.prepare_lock(Path("unused-toolchain"), Path("unused-work"))
        stage.assert_not_called()
        run.assert_not_called()

    def test_existing_lock_work_root_is_rejected_before_tool_execution(self):
        with self.temp_root() as temporary:
            root, toolchain, work = self.inputs(temporary)
            work.mkdir()
            with mock.patch.object(driver, "pinned_toolchain") as pin, \
                    mock.patch.object(driver.subprocess, "run") as run:
                with self.assertRaisesRegex(RuntimeError, "must be fresh"):
                    driver.prepare_lock(toolchain, work, root=root)
            pin.assert_not_called()
            run.assert_not_called()


class BuildToolchainSelectionTests(unittest.TestCase):
    def test_relative_toolchain_cannot_select_rustc_from_scratch_or_inherited_path(self):
        with tempfile.TemporaryDirectory(dir=os.environ["RUNNER_TEMP"]) as temporary:
            base = Path(temporary)
            root, stage, work = base / "checkout", base / "stage", base / "work"
            toolchain, ndk = base / "checked-toolchain", base / "ndk"
            for path in (root, stage, toolchain, ndk):
                path.mkdir()
            relative = Path(os.path.relpath(toolchain, Path.cwd()))
            self.assertFalse(relative.is_absolute())
            rustc, cargo = toolchain / "bin/rustc", toolchain / "bin/cargo"
            stop = RuntimeError("stop before mocked cargo execution")
            with mock.patch.object(driver.sys, "platform", "linux"), \
                    mock.patch.object(driver, "source_context", return_value=({}, {})), \
                    mock.patch.object(driver, "driver_source_record"), \
                    mock.patch.object(driver, "pinned_toolchain", return_value=(rustc, cargo)) as pin, \
                    mock.patch.object(driver, "verify_ndk", return_value=ndk), \
                    mock.patch.object(driver, "json_input", return_value={}), \
                    mock.patch.object(driver, "verify_runtime_inputs", return_value={}), \
                    mock.patch.object(driver, "verify_manifest_inputs", return_value=({}, VALID_LIMITS)), \
                    mock.patch.object(driver, "verify_ndk_flags"), \
                    mock.patch.object(driver, "stage_source", return_value=work / "source"), \
                    mock.patch.object(driver, "command_environment", wraps=driver.command_environment) as environment, \
                    mock.patch.object(driver.subprocess, "run", side_effect=stop) as run, \
                    mock.patch.dict(os.environ, {"RUSTC": "inherited-unchecked-rustc", "PATH": "inherited-bin"}):
                with self.assertRaisesRegex(RuntimeError, "stop before mocked cargo execution"):
                    driver.build_drivers(stage, relative, ndk, work, root=root)
            pin.assert_called_once_with(toolchain.resolve())
            environment.assert_called_once_with(work, toolchain.resolve())
            run.assert_called_once()
            self.assertEqual(run.call_args.args[0][0], str(cargo))
            self.assertEqual(run.call_args.kwargs["cwd"], work / "source")
            self.assertEqual(run.call_args.kwargs["env"]["RUSTC"], str(rustc))
            self.assertEqual(run.call_args.kwargs["env"]["PATH"].split(os.pathsep)[0], str(toolchain / "bin"))
            self.assertFalse((stage / driver.RECEIPT).exists())


class ModuleManifestAnchorTests(unittest.TestCase):
    def test_recomputed_driver_hash_cannot_replace_the_external_manifest_anchor(self):
        def load(relative, name):
            spec = importlib.util.spec_from_file_location(name, driver.ROOT / relative)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            return module

        package = load("android/toolchain/prepare_inputs.py", "_driver_anchor_package")
        # Reuse the module owner's bounded structural ELF fixture. This tests
        # digest/projection rejection, not executable semantics or provenance.
        with mock.patch.dict(driver.sys.modules, {"prepare_inputs": package}):
            fixtures = load("android/toolchain/test_prepare_inputs.py", "_driver_anchor_fixtures")
        with tempfile.TemporaryDirectory(dir=os.environ["RUNNER_TEMP"]) as temporary:
            root = Path(temporary)
            stage = root / "stage"
            assets = stage / "assets/qfli-toolchain"
            assets.mkdir(parents=True)
            (root / "toolchain").mkdir()
            capabilities = fixtures.unavailable()
            raw_capabilities = json.dumps(capabilities).encode("utf-8")
            (root / "toolchain/capabilities.json").write_bytes(raw_capabilities)
            (assets / "capabilities.json").write_bytes(raw_capabilities)
            (root / "pubspec.yaml").write_text("version: 1.2.3+1\n", encoding="utf-8")
            manifest = fixtures.installed_manifest()
            receipt = {"contractSha": driver.CONTRACT_SHA, "toolchain": {"compiledLimits": dict(VALID_LIMITS)},
                       "abis": {}}
            for abi in driver.ABIS:
                path = stage / "jniLibs" / abi / driver.DRIVER
                path.parent.mkdir(parents=True)
                path.write_bytes(fixtures.elf_fixture(abi))
                identity = driver.file_identity(path)
                manifest["nativeFiles"].append({"file": driver.DRIVER, "abi": abi, "kind": "pie", **identity})
                receipt["abis"][abi] = {"driver": {"path": f"jniLibs/{abi}/{driver.DRIVER}", **identity}}
            manifest_path = assets / "manifest.json"
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            # These caller inputs stay fixed throughout both substitutions.
            manifest_hash = driver.sha256(manifest_path)
            capabilities_hash = driver.sha256(assets / "capabilities.json")
            with mock.patch.object(package, "ROOT", root):
                anchored, _ = package.verify_manifest(stage, manifest_hash, capabilities_hash)
                package.verify_driver_projection(anchored, receipt)
                changed = stage / "jniLibs/x86_64" / driver.DRIVER
                payload = bytearray(changed.read_bytes())
                payload[-1] ^= 1
                changed.write_bytes(payload)
                driver.inspect_driver_elf(changed, "x86_64")
                receipt["abis"]["x86_64"]["driver"].update(driver.file_identity(changed))
                # Even if a consistency verifier returns the freshly rehashed
                # record, a frozen manifest driver row rejects the new hash.
                with self.assertRaisesRegex(RuntimeError, "bytes differ from the installed manifest"):
                    package.verify_driver_projection(anchored, receipt)
                for row in manifest["nativeFiles"]:
                    if row["abi"] == "x86_64":
                        row.update(driver.file_identity(changed))
                manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
                # Recomputing the stage manifest does not change the trusted
                # external input. Caller-controlled replacement of that input
                # is a separate pending producer/gate/promotion boundary.
                with self.assertRaisesRegex(RuntimeError, "explicit expected digest"):
                    package.verify_manifest(stage, manifest_hash, capabilities_hash)


class LockProvenanceTests(unittest.TestCase):
    def inputs(self):
        # In-memory parser records exercise verifier rejection. They are not a
        # resolved lockfile, never leave this test and cannot authorize a build.
        baseline = driver.tomllib.loads((driver.ROOT / "native/miri_adapter/Cargo.lock").read_text(encoding="utf-8"))
        registry = [copy.deepcopy(row) for row in baseline["package"] if row["name"] in driver.DEPENDENCIES]
        candidate = {"version": 4, "package": [
            {"name": "qfli_toolchain_driver", "version": "0.1.0"}, *registry,
        ]}
        return candidate, baseline

    def verify_record(self, candidate, baseline):
        with mock.patch.object(driver, "read_bytes", return_value=b"# in-memory verifier fixture\n"), \
                mock.patch.object(driver.tomllib, "loads", side_effect=[candidate, baseline]):
            return driver.verify_lock(Path("candidate"), Path("reference"))

    def test_exact_existing_registry_pins_are_accepted(self):
        candidate, baseline = self.inputs()
        self.assertIs(self.verify_record(candidate, baseline), candidate)

    def test_dependency_source_version_checksum_and_missing_pin_are_rejected(self):
        for field, value in (("source", "registry+https://unreviewed.invalid/index"),
                             ("version", "999.0.0"), ("checksum", "0" * 64)):
            with self.subTest(field=field):
                candidate, baseline = self.inputs()
                candidate["package"][1][field] = value
                with self.assertRaisesRegex(RuntimeError, "exact pinned adapter-lock input"):
                    self.verify_record(candidate, baseline)
        candidate, baseline = self.inputs()
        del candidate["package"][1]
        with self.assertRaisesRegex(RuntimeError, "dependency pin differs"):
            self.verify_record(candidate, baseline)

    def test_duplicate_and_unexpected_path_packages_are_rejected(self):
        candidate, baseline = self.inputs()
        candidate["package"].append(copy.deepcopy(candidate["package"][1]))
        with self.assertRaisesRegex(RuntimeError, "Duplicate driver lock package"):
            self.verify_record(candidate, baseline)
        candidate, baseline = self.inputs()
        candidate["package"].append({"name": "unreviewed_path", "version": "0.1.0"})
        with self.assertRaisesRegex(RuntimeError, "unexpected path package"):
            self.verify_record(candidate, baseline)

    def test_committed_source_blob_must_equal_checkout_bytes(self):
        with tempfile.TemporaryDirectory(dir=os.environ["RUNNER_TEMP"]) as temporary:
            root = Path(temporary)
            path = root / "input.rs"
            path.write_bytes(b"reviewed source\n")
            with mock.patch.object(driver, "git_value", return_value="a" * 40), \
                    mock.patch.object(driver.subprocess, "check_output", return_value=b"reviewed source\n") as show:
                record = driver.git_blob(root, "input.rs")
                self.assertEqual(record, {"path": "input.rs", "blob": "a" * 40,
                                         "sha256": driver.hashlib.sha256(b"reviewed source\n").hexdigest()})
                show.assert_called_once_with(["git", "show", "HEAD:input.rs"], cwd=root)
                path.write_bytes(b"changed after commit\n")
                with self.assertRaisesRegex(RuntimeError, "differs from committed bytes"):
                    driver.git_blob(root, "input.rs")


if __name__ == "__main__":
    unittest.main()
