"""Hosted-only source and receipt-boundary regressions for the Rust driver.

These tests intentionally do not build, restore, download, execute an Android
binary, or manufacture an accepted driver receipt. The committed lockfile,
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

    def test_amendment_five_contract_is_the_only_receipt_contract(self):
        self.assertEqual(driver.CONTRACT_SHA, "67b384e0be946af43796852ceb920f15ee0b5c42")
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
                    mock.patch.object(driver, "_stage_candidate_source", side_effect=self.scratch_source) as stage, \
                    mock.patch.object(driver, "verify_lock", side_effect=record_verification) as verify, \
                    mock.patch.object(driver.subprocess, "run", side_effect=record_command) as run:
                lock = driver.prepare_lock(toolchain, work, root=root)
            environment = driver.command_environment(work, toolchain)
            metadata = [str(cargo), "metadata", "--manifest-path", str(source / "Cargo.toml"), "--format-version=1"]
            self.assertEqual(run.call_args_list, [
                mock.call(metadata, env=environment, cwd=source, check=True,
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
                    mock.patch.object(driver, "_stage_candidate_source", side_effect=self.scratch_source), \
                    mock.patch.object(driver, "verify_lock") as verify, \
                    mock.patch.object(driver.subprocess, "run", side_effect=failure) as run:
                with self.assertRaises(subprocess.CalledProcessError):
                    driver.prepare_lock(toolchain, work, root=root)
            self.assertEqual(run.call_count, 1)
            verify.assert_not_called()
            self.assertEqual((root / "native/miri_adapter/Cargo.lock").read_bytes(), original)
            self.assertFalse((root / driver.DRIVER_SOURCE / "Cargo.lock").exists())
            self.assertFalse((work / driver.RECEIPT).exists())

    def test_unreviewed_resolution_is_rejected_before_locked_acceptance(self):
        with self.temp_root() as temporary:
            root, toolchain, work = self.inputs(temporary)
            with mock.patch.object(driver, "pinned_toolchain", return_value=(toolchain / "bin/rustc", toolchain / "bin/cargo")), \
                    mock.patch.object(driver, "_stage_candidate_source", side_effect=self.scratch_source), \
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
                mock.patch.object(driver, "_stage_candidate_source") as stage, \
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
            expected = object()
            with mock.patch.object(driver.sys, "platform", "linux"), \
                    mock.patch.object(driver, "source_context", return_value=({}, {})), \
                    mock.patch.object(driver, "driver_source_record"), \
                    mock.patch.object(driver, "capture_driver_source", return_value=expected), \
                    mock.patch.object(driver, "verify_staged_source") as verify_stage, \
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
            self.assertEqual(verify_stage.call_args_list, [
                mock.call(root, work / "source", expected), mock.call(root, work / "source", expected)])
            self.assertFalse((stage / driver.RECEIPT).exists())


class CommittedStageFixture:
    """Real scratch files with mocked Git reads; never invokes Git or Cargo."""
    def __init__(self, base):
        self.root = base / "checkout"
        self.work = base / "work"
        self.source = self.root / driver.DRIVER_SOURCE
        self.source.mkdir(parents=True)
        self.work.mkdir()
        self.commit = "a" * 40
        self.tree = "b" * 40
        self.objects = tuple(zip(driver.RUNTIME_INPUTS, ("c" * 40, "d" * 40, "e" * 40)))
        self.files = {
            "Cargo.toml": (driver.ROOT / driver.DRIVER_SOURCE / "Cargo.toml").read_bytes(),
            "Cargo.lock": (driver.ROOT / driver.DRIVER_SOURCE / "Cargo.lock").read_bytes(),
            "src/lib.rs": b"pub mod request;\n",
            "src/main.rs": b"fn main() {}\n",
            "src/request.rs": b"// exact committed UTF-8: \xe9\x9b\xaa\n",
        }
        self.blobs = {name: f"{index + 1:040x}" for index, name in enumerate(self.files)}
        self.dirty = ""
        self.listing = b"".join(b"100644 blob " + self.blobs[name].encode("ascii") + b"\t"
                                + name.encode("utf-8") + b"\0" for name in self.files)
        for name, payload in self.files.items():
            path = self.source / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(payload)
        adapter = self.root / "native/miri_adapter"
        adapter.mkdir()
        (adapter / "Cargo.lock").write_bytes((driver.ROOT / "native/miri_adapter/Cargo.lock").read_bytes())

    def git_value(self, root, *arguments):
        if arguments == ("rev-parse", "HEAD"):
            return self.commit
        if arguments == ("rev-parse", "HEAD:" + driver.DRIVER_SOURCE):
            return self.tree
        for path, value in self.objects:
            if arguments == ("rev-parse", "HEAD:" + path):
                return value
        for name, blob in self.blobs.items():
            if arguments == ("rev-parse", "HEAD:" + driver.DRIVER_SOURCE + "/" + name):
                return blob
        if arguments == ("status", "--porcelain=v1", "--untracked-files=all", "--", *driver.RUNTIME_INPUTS):
            return self.dirty
        raise AssertionError("Unexpected Git fixture query: " + repr(arguments))

    def check_output(self, arguments, *, cwd):
        if arguments[:3] == ["git", "ls-tree", "-r"]:
            if arguments != ["git", "ls-tree", "-r", "-z", "--full-tree", self.tree]:
                raise AssertionError("Git inventory must use the captured tree")
            return self.listing
        for name, payload in self.files.items():
            if arguments == ["git", "show", "HEAD:" + driver.DRIVER_SOURCE + "/" + name]:
                return payload
        raise AssertionError("Unexpected source-read fixture command: " + repr(arguments))

    def patches(self):
        from contextlib import ExitStack
        stack = ExitStack()
        stack.enter_context(mock.patch.dict(os.environ, {"GITHUB_SHA": self.commit,
                            "GITHUB_EVENT_NAME": "pull_request", "GITHUB_REF": "refs/pull/7/merge"}))
        stack.enter_context(mock.patch.object(driver, "git_value", side_effect=self.git_value))
        stack.enter_context(mock.patch.object(driver.subprocess, "check_output", side_effect=self.check_output))
        return stack


class CommittedSourceStagingTests(unittest.TestCase):
    def temporary(self):
        return tempfile.TemporaryDirectory(dir=Path(os.environ["RUNNER_TEMP"]).resolve())

    def test_closed_committed_stage_copies_exact_lock_and_reuses_one_immutable_identity(self):
        with self.temporary() as temporary:
            fixture = CommittedStageFixture(Path(temporary))
            with fixture.patches(), mock.patch.object(driver, "source_context", side_effect=AssertionError("release policy")), \
                    mock.patch.object(driver, "runtime_source_context", side_effect=AssertionError("consumer policy")):
                expected = driver.capture_driver_source(fixture.root)
                source = driver.stage_source(fixture.root, fixture.work, expected=expected)
                self.assertEqual(source, fixture.work / "source")
                self.assertEqual((expected.commit, expected.tree), (fixture.commit, fixture.tree))
                self.assertEqual(expected.objects, fixture.objects)
                self.assertIsInstance(expected.files, tuple)
                lock = next(row for row in expected.files if row.path == "Cargo.lock")
                self.assertEqual(lock.raw_bytes, fixture.files["Cargo.lock"])
                self.assertEqual(lock.blob, fixture.blobs["Cargo.lock"])
                self.assertEqual(lock.size, len(lock.raw_bytes))
                self.assertEqual(lock.sha256, driver.hashlib.sha256(lock.raw_bytes).hexdigest())
                with self.assertRaises(AttributeError):
                    expected.tree = "f" * 40
                with self.assertRaises(AttributeError):
                    lock.raw_bytes = b"new baseline"
                # Ordinary Cargo outputs remain outside the sealed source.
                (fixture.work / "target").mkdir()
                (fixture.work / "target/output").write_bytes(b"not a source input")
                (fixture.work / "cargo-home").mkdir()
                driver.verify_staged_source(fixture.root, source, expected)
                self.assertFalse((fixture.work / driver.RECEIPT).exists())

    def test_source_stage_default_signature_captures_then_returns_a_path(self):
        with self.temporary() as temporary:
            fixture = CommittedStageFixture(Path(temporary))
            with fixture.patches():
                source = driver.stage_source(fixture.root, fixture.work)
                self.assertIsInstance(source, Path)
                self.assertEqual((source / "Cargo.lock").read_bytes(), fixture.files["Cargo.lock"])

    def test_ignored_config_extra_empty_directory_and_changed_checkout_bytes_reject_before_copy(self):
        for mutation in ("config", "extra", "empty-directory", "missing", "bytes", "line-endings"):
            with self.subTest(mutation=mutation), self.temporary() as temporary:
                fixture = CommittedStageFixture(Path(temporary))
                if mutation == "config":
                    path = fixture.source / ".cargo/config.toml"
                    path.parent.mkdir()
                    path.write_bytes(b"[build]\nrustc-wrapper = 'unreviewed'\n")
                elif mutation == "extra":
                    (fixture.source / "ignored.txt").write_bytes(b"extra")
                elif mutation == "empty-directory":
                    (fixture.source / "ignored-empty").mkdir()
                elif mutation == "missing":
                    (fixture.source / "src/request.rs").unlink()
                elif mutation == "bytes":
                    (fixture.source / "src/request.rs").write_bytes(b"changed raw source\n")
                else:
                    (fixture.source / "Cargo.lock").write_bytes(fixture.files["Cargo.lock"].replace(b"\n", b"\r\n"))
                with fixture.patches(), self.assertRaises((RuntimeError, OSError)):
                    driver.stage_source(fixture.root, fixture.work)
                self.assertFalse((fixture.work / "source").exists())

    def test_mutating_scratch_tree_never_rebaselines_source_or_lock(self):
        for mutation in ("config", "extra", "empty-directory", "missing", "bytes", "lock"):
            with self.subTest(mutation=mutation), self.temporary() as temporary:
                fixture = CommittedStageFixture(Path(temporary))
                with fixture.patches():
                    expected = driver.capture_driver_source(fixture.root)
                    source = driver.stage_source(fixture.root, fixture.work, expected=expected)
                    if mutation == "config":
                        path = source / ".cargo/config.toml"
                        path.parent.mkdir()
                        path.write_bytes(b"[net]\noffline = false\n")
                    elif mutation == "extra":
                        (source / "ignored.txt").write_bytes(b"extra")
                    elif mutation == "empty-directory":
                        (source / "new-directory").mkdir()
                    elif mutation == "missing":
                        (source / "src/main.rs").unlink()
                    elif mutation == "bytes":
                        (source / "src/lib.rs").write_bytes(b"changed source\n")
                    else:
                        (source / "Cargo.lock").write_bytes(b"changed lock\n")
                    with mock.patch.object(driver, "capture_driver_source", side_effect=AssertionError("rebaseline")), \
                            self.assertRaisesRegex(RuntimeError, "inventory|bytes differ"):
                        driver.verify_staged_source(fixture.root, source, expected)

    def test_changed_checkout_head_objects_and_environment_cannot_replace_captured_identity(self):
        for mutation in ("head", "objects", "environment", "dirty", "source", "source-and-baseline"):
            with self.subTest(mutation=mutation), self.temporary() as temporary:
                fixture = CommittedStageFixture(Path(temporary))
                with fixture.patches():
                    expected = driver.capture_driver_source(fixture.root)
                    source = driver.stage_source(fixture.root, fixture.work, expected=expected)
                    if mutation == "head":
                        fixture.commit = "f" * 40
                    elif mutation == "objects":
                        fixture.objects = tuple((path, "f" * 40) for path, _ in fixture.objects)
                    elif mutation == "environment":
                        os.environ["GITHUB_SHA"] = "f" * 40
                    elif mutation == "dirty":
                        fixture.dirty = " M native/toolchain_driver/src/lib.rs"
                    else:
                        (fixture.source / "src/lib.rs").write_bytes(b"changed checkout\n")
                        if mutation == "source-and-baseline":
                            (source / "src/lib.rs").write_bytes(b"changed checkout\n")
                    with self.assertRaisesRegex(RuntimeError, "captured|committed inputs"):
                        driver.verify_staged_source(fixture.root, source, expected)

    def test_initial_checkout_or_git_object_failure_cannot_create_stage(self):
        for mutation in ("commit", "object", "dirty"):
            with self.subTest(mutation=mutation), self.temporary() as temporary:
                fixture = CommittedStageFixture(Path(temporary))
                with fixture.patches():
                    if mutation == "commit":
                        os.environ["GITHUB_SHA"] = "f" * 40
                    elif mutation == "object":
                        fixture.objects = tuple((path, "malformed") for path, _ in fixture.objects)
                    else:
                        fixture.dirty = "?? scripts/unreviewed.py"
                    with self.assertRaisesRegex(RuntimeError, "workflow source|Git object|committed inputs"):
                        driver.stage_source(fixture.root, fixture.work)
                    self.assertFalse((fixture.work / "source").exists())

    def test_invalid_committed_paths_modes_and_missing_required_inputs_reject_before_copy(self):
        entries = (b"120000 blob " + b"1" * 40 + b"\tlinked.rs\0",
                   b"160000 commit " + b"1" * 40 + b"\tsubmodule\0",
                   b"100644 blob " + b"1" * 40 + b"\t../escape\0",
                   b"100644 blob " + b"1" * 40 + b"\t.cargo//config.toml\0",
                   b"100644 blob invalid\tfile.rs\0", b"", b"not-nul-terminated")
        for listing in entries:
            with self.subTest(listing=listing), self.temporary() as temporary:
                fixture = CommittedStageFixture(Path(temporary))
                fixture.listing = listing
                with fixture.patches(), self.assertRaises(RuntimeError):
                    driver.stage_source(fixture.root, fixture.work)
                self.assertFalse((fixture.work / "source").exists())
        with self.temporary() as temporary:
            fixture = CommittedStageFixture(Path(temporary))
            fixture.listing = b"".join(entry + b"\0" for entry in fixture.listing.split(b"\0")
                                       if entry and b"\tCargo.lock" not in entry)
            with fixture.patches(), self.assertRaisesRegex(RuntimeError, "lock or executable"):
                driver.capture_driver_source(fixture.root)

    def test_linked_source_components_and_hardlinked_files_reject(self):
        for where in ("checkout", "scratch"):
            for link_kind in ("file", "directory", "hardlink"):
                with self.subTest(where=where, link_kind=link_kind), self.temporary() as temporary:
                    fixture = CommittedStageFixture(Path(temporary))
                    with fixture.patches():
                        expected = driver.capture_driver_source(fixture.root)
                        source = driver.stage_source(fixture.root, fixture.work, expected=expected)
                        target = fixture.source if where == "checkout" else source
                        original = target / "src/request.rs"
                        outside = Path(temporary) / "outside.rs"
                        outside.write_bytes(original.read_bytes())
                        original.unlink()
                        try:
                            if link_kind == "file":
                                original.symlink_to(outside)
                            elif link_kind == "hardlink":
                                os.link(outside, original)
                            else:
                                folder = Path(temporary) / "outside-directory"
                                folder.mkdir()
                                (folder / "config.toml").write_bytes(b"ignored config")
                                (target / ".cargo").symlink_to(folder, target_is_directory=True)
                                original.write_bytes(fixture.files["src/request.rs"])
                        except (OSError, NotImplementedError):
                            self.skipTest("Hosted runner cannot create this link fixture")
                        with self.assertRaisesRegex(RuntimeError, "link|Linked"):
                            driver.verify_staged_source(fixture.root, source, expected)

    def test_existing_destination_and_wrong_work_roots_are_never_overwritten(self):
        with self.temporary() as temporary:
            fixture = CommittedStageFixture(Path(temporary))
            destination = fixture.work / "source"
            destination.mkdir()
            sentinel = destination / "preserve.txt"
            sentinel.write_bytes(b"another owner")
            with fixture.patches(), self.assertRaisesRegex(RuntimeError, "fresh"):
                driver.stage_source(fixture.root, fixture.work)
            self.assertEqual(sentinel.read_bytes(), b"another owner")
            for work in (fixture.root / "scratch", fixture.root.parent, fixture.work / "missing"):
                with self.subTest(work=work), fixture.patches(), self.assertRaises((RuntimeError, ValueError)):
                    driver.stage_source(fixture.root, work)

    def test_copy_mutation_is_detected_before_stage_is_returned(self):
        with self.temporary() as temporary:
            fixture = CommittedStageFixture(Path(temporary))
            real_copy = driver.shutil.copytree
            def substitute(source, destination, *arguments, **options):
                result = real_copy(source, destination, *arguments, **options)
                if Path(destination) == fixture.work / "source":
                    (Path(destination) / "src/lib.rs").write_bytes(b"changed during copy\n")
                return result
            with fixture.patches():
                expected = driver.capture_driver_source(fixture.root)
                with mock.patch.object(driver.shutil, "copytree", side_effect=substitute), \
                        self.assertRaisesRegex(RuntimeError, "bytes differ"):
                    driver.stage_source(fixture.root, fixture.work, expected=expected)

    def test_duplicate_git_entries_and_nonregular_source_files_fail_closed(self):
        with self.temporary() as temporary:
            fixture = CommittedStageFixture(Path(temporary))
            fixture.listing += fixture.listing.split(b"\0")[0] + b"\0"
            with fixture.patches(), self.assertRaisesRegex(RuntimeError, "duplicated"):
                driver.capture_driver_source(fixture.root)
        with self.temporary() as temporary:
            fixture = CommittedStageFixture(Path(temporary))
            with fixture.patches():
                expected = driver.capture_driver_source(fixture.root)
                source = driver.stage_source(fixture.root, fixture.work, expected=expected)
                path = source / "src/lib.rs"
                path.unlink()
                path.mkdir()
                with self.assertRaisesRegex(RuntimeError, "inventory"):
                    driver.verify_staged_source(fixture.root, source, expected)

    def test_source_mode_and_complete_inventory_errors_cannot_pass(self):
        if os.name == "nt":
            self.skipTest("Executable Git modes are checked on POSIX hosts")
        with self.temporary() as temporary:
            fixture = CommittedStageFixture(Path(temporary))
            with fixture.patches():
                expected = driver.capture_driver_source(fixture.root)
                source = driver.stage_source(fixture.root, fixture.work, expected=expected)
                (source / "src/lib.rs").chmod(0o755)
                with self.assertRaisesRegex(RuntimeError, "executable mode"):
                    driver.verify_staged_source(fixture.root, source, expected)
        with self.temporary() as temporary:
            fixture = CommittedStageFixture(Path(temporary))
            with fixture.patches():
                expected = driver.capture_driver_source(fixture.root)
                source = driver.stage_source(fixture.root, fixture.work, expected=expected)
                def unreadable(*args, **kwargs):
                    kwargs["onerror"](PermissionError("fixture directory denied"))
                    return iter(())
                with mock.patch.object(driver.os, "walk", side_effect=unreadable), \
                        self.assertRaisesRegex(RuntimeError, "complete driver source"):
                    driver.verify_staged_source(fixture.root, source, expected)

    def test_unhosted_stage_and_verifier_stop_before_git_or_copy(self):
        with mock.patch.object(driver, "require_hosted_runner", side_effect=RuntimeError("hosted-only")), \
                mock.patch.object(driver, "git_value") as git, \
                mock.patch.object(driver.shutil, "copytree") as copytree:
            for call in (lambda: driver.capture_driver_source(Path("root")),
                         lambda: driver.stage_source(Path("root"), Path("work")),
                         lambda: driver.verify_staged_source(Path("root"), Path("work/source"), object())):
                with self.assertRaisesRegex(RuntimeError, "hosted-only"):
                    call()
            git.assert_not_called()
            copytree.assert_not_called()


class BuildSourceFenceTests(unittest.TestCase):
    def run_fixture(self, base, mutation=None, failure=False, pure_failure=None):
        fixture = CommittedStageFixture(base)
        stage, toolchain, ndk = base / "runtime-stage", base / "toolchain", base / "ndk"
        for path in (stage, toolchain, ndk):
            path.mkdir()
        work = base / "build-work"
        events = []
        rustc, cargo = toolchain / "bin/rustc", toolchain / "bin/cargo"
        tools = base / "ndk-tools"
        (tools / "bin").mkdir(parents=True)
        for target, _, _ in driver.ABIS.values():
            (tools / "bin" / (target + str(driver.ANDROID_API) + "-clang")).write_bytes(b"never run")
        record = {"schema": 1, "fixture": True}
        real_verify = driver.verify_staged_source
        expected_seen = []
        def verify(root, source, expected):
            expected_seen.append(expected)
            events.append("verify")
            real_verify(root, source, expected)
        calls = []
        def command(arguments, **kwargs):
            label = "fetch" if arguments[1] == "fetch" else "build-" + arguments[arguments.index("--target") + 1]
            events.append(label)
            calls.append(label)
            self.assertIn("--locked", arguments)
            if label != "fetch":
                self.assertIn("--offline", arguments)
                output = work / "target" / arguments[arguments.index("--target") + 1] / "release/qfli_toolchain_driver"
                output.parent.mkdir(parents=True)
                output.write_bytes(b"mocked Android bytes; not execution evidence")
            if mutation == label:
                (work / "source/Cargo.lock").write_bytes(b"mutation by mocked Cargo\n")
            if (failure and mutation == label) or pure_failure == label:
                raise subprocess.CalledProcessError(9, arguments)
            return subprocess.CompletedProcess(arguments, 0)
        def receipt(*args, **kwargs):
            events.append("receipt")
            return record
        with fixture.patches(), mock.patch.object(driver.sys, "platform", "linux"), \
                mock.patch.object(driver, "source_context", return_value=({}, {})) as policy, \
                mock.patch.object(driver, "driver_source_record") as record_policy, \
                mock.patch.object(driver, "pinned_toolchain", return_value=(rustc, cargo)), \
                mock.patch.object(driver, "verify_ndk", return_value=tools), \
                mock.patch.object(driver, "json_input", return_value={}), \
                mock.patch.object(driver, "verify_runtime_inputs", return_value={abi: {} for abi in driver.ABIS}), \
                mock.patch.object(driver, "verify_manifest_inputs", return_value=({}, VALID_LIMITS)), \
                mock.patch.object(driver, "verify_ndk_flags"), \
                mock.patch.object(driver, "generated_config", return_value=({}, b"{}\n")), \
                mock.patch.object(driver, "inspect_driver_elf"), \
                mock.patch.object(driver, "verify_staged_source", side_effect=verify), \
                mock.patch.object(driver, "expected_receipt", side_effect=receipt) as receipt_call, \
                mock.patch.object(driver, "verify_driver_build") as final_verify, \
                mock.patch.object(driver.subprocess, "run", side_effect=command):
            if mutation or pure_failure:
                if mutation:
                    with self.assertRaisesRegex(RuntimeError, "bytes differ"):
                        driver.build_drivers(stage, toolchain, ndk, work, root=fixture.root)
                else:
                    with self.assertRaises(subprocess.CalledProcessError):
                        driver.build_drivers(stage, toolchain, ndk, work, root=fixture.root)
                receipt_call.assert_not_called()
                final_verify.assert_not_called()
                self.assertFalse((stage / driver.RECEIPT).exists())
                self.assertFalse(any((stage / "jniLibs").rglob(driver.DRIVER)))
            else:
                self.assertEqual(driver.build_drivers(stage, toolchain, ndk, work, root=fixture.root), record)
                final_verify.assert_called_once_with(stage, {}, root=fixture.root)
                receipt_call.assert_called_once_with(stage, {}, root=fixture.root)
            self.assertEqual(policy.call_count, 2)
            record_policy.assert_called_once_with(fixture.root)
        self.assertTrue(expected_seen)
        self.assertTrue(all(expected is expected_seen[0] for expected in expected_seen))
        for index, event in enumerate(events):
            if event == "fetch" or event.startswith("build-"):
                self.assertEqual(events[index - 1], "verify")
                self.assertEqual(events[index + 1], "verify")
        if not mutation and not pure_failure:
            self.assertEqual(events[-2:], ["verify", "receipt"])
        return calls

    def test_real_build_api_verifies_same_snapshot_around_fetch_and_each_abi_before_receipt(self):
        with tempfile.TemporaryDirectory(dir=Path(os.environ["RUNNER_TEMP"]).resolve()) as temporary:
            calls = self.run_fixture(Path(temporary))
        self.assertEqual(calls, ["fetch", *["build-" + target for target, _, _ in driver.ABIS.values()]])

    def test_unmodified_source_still_verifies_when_cargo_fails(self):
        for command in ("fetch", *["build-" + target for target, _, _ in driver.ABIS.values()]):
            with self.subTest(command=command), \
                    tempfile.TemporaryDirectory(dir=Path(os.environ["RUNNER_TEMP"]).resolve()) as temporary:
                self.run_fixture(Path(temporary), pure_failure=command)

    def test_successful_or_failed_cargo_mutation_cannot_reach_receipt_or_leave_driver_outputs(self):
        commands = ["fetch", *["build-" + target for target, _, _ in driver.ABIS.values()]]
        for command in commands:
            for failure in (False, True):
                with self.subTest(command=command, failure=failure), \
                        tempfile.TemporaryDirectory(dir=Path(os.environ["RUNNER_TEMP"]).resolve()) as temporary:
                    self.run_fixture(Path(temporary), mutation=command, failure=failure)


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
