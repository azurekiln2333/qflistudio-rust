"""Hosted-only source/fixture tests; no emulator or native-runtime acceptance.

All tool/process/Git calls are mocked. File fixtures exercise the actual
inventory/materialization/ELF/state readers on hosted Windows/macOS/Linux.
Only Linux /proc, process-group and pipe/state cases are host-specific. No
fixture supplies Android execution evidence; the original-suite gate is separate.
"""

from contextlib import ExitStack
import copy
import hashlib
import json
import os
from pathlib import Path
import signal
import stat
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import android_toolchain_device as device
from test_android_toolchain_gate import elf_fixture, segment


def setUpModule():
    device.require_hosted_runner()


LINUX_ONLY = unittest.skipUnless(sys.platform == "linux", "Requires hosted Linux process/pipe/state semantics")
SYMLINKS = unittest.skipIf(sys.platform == "win32", "Symlink fixture requires hosted POSIX link permissions")


class HostedCase(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(dir=Path(os.environ["RUNNER_TEMP"]).resolve())
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.commands = mock.Mock(spec=device.HostCommands)
        self.commands.execute.return_value = (0, "", "")
        # These tests never dispatch processes, dependencies or SDK commands.
        self.processes = mock.patch.object(subprocess, "Popen", side_effect=AssertionError("unexpected process dispatch"))
        self.processes.start()
        self.addCleanup(self.processes.stop)

    def file(self, relative, payload=b"fixture", mode=0o600):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(payload)
        path.chmod(mode)
        return path

    def deployment_fixture(self):
        """Producer/compile captures are independent of later mutable staging."""
        def row(path, payload, **extra):
            self.file("tree/" + path, payload)
            return {"path": path, "size": len(payload), "sha256": hashlib.sha256(payload).hexdigest(), **extra}
        manifest = {"files": [row("sysroot/lib/guest.rlib", b"guest"), row("licenses/runtime.txt", b"license")],
                    "nativeLibraries": []}
        for name, role, payload in (("libqfli_miri.so", "adapter", b"adapter"),
                                    ("librustc_codegen.so", "backend", b"backend")):
            captured = row("native/" + name, payload, role=role)
            manifest["nativeLibraries"].append({**captured, "path": name})
        wrapper = self.file("tree/native/qfli-device-runner", b"compiled wrapper")
        compiled = {"binary": device.identity(wrapper)}
        runtime = {"libraries": copy.deepcopy(manifest["nativeLibraries"])}
        return self.root / "tree", manifest, runtime, compiled


class BoundaryTests(HostedCase):
    def test_all_executable_modes_retain_hosted_guard(self):
        with mock.patch.dict(os.environ, {"GITHUB_ACTIONS": "false"}):
            for command in (["resolve", "--output-dir", str(self.root / "out")],
                            ["cleanup", "--work-root", str(self.root / "work"), "--output-dir", str(self.root / "out")]):
                with self.subTest(command=command), self.assertRaisesRegex(RuntimeError, "GitHub-hosted"):
                    device.main(command)
        self.assertFalse((self.root / "out").exists())

    def test_run_cli_requires_explicit_serial_and_reviewed_identity(self):
        with mock.patch.object(device, "run_device") as run:
            with self.assertRaises(SystemExit):
                device.main(["run", "--profile", "api29-x64", "--sdk-root", str(self.root), "--ndk", str(self.root),
                             "--selection", str(self.root / "selection"), "--downloads", str(self.root),
                             "--work-root", str(self.root / "work"), "--output-dir", str(self.root / "out")])
            run.assert_not_called()

    def test_hosted_discovery_runs_portable_cases_on_each_host(self):
        for host in ("win32", "darwin", "linux"):
            with self.subTest(host=host), mock.patch.object(sys, "platform", host):
                setUpModule()
        for host in ("win32", "darwin"):
            with self.subTest(host=host), mock.patch.object(sys, "platform", host):
                with self.assertRaisesRegex(RuntimeError, "hosted Linux"):
                    device.run_device(mock.Mock())

    def test_fresh_paths_reject_existing_overlap_and_checkout(self):
        with self.assertRaisesRegex(RuntimeError, "Fresh directory"):
            device.fresh(self.root)
        parent = self.root / "input"
        parent.mkdir()
        with self.assertRaisesRegex(ValueError, "overlaps protected input"):
            device.fresh(parent / "output", parent)
        with self.assertRaises((RuntimeError, ValueError)):
            device.fresh(device.ROOT / "new-output")

    @SYMLINKS
    def test_fresh_paths_reject_linked_ancestors(self):
        parent = self.root / "input"
        parent.mkdir()
        alias = self.root / "alias"
        alias.symlink_to(parent, target_is_directory=True)
        with self.assertRaisesRegex(RuntimeError, "link"):
            device.confined(alias / "output")

    def test_inventory_and_manifest_paths_reject_normalization_and_traversal(self):
        for text in ("", ".", "..", "/absolute", "../escape", "x/../y", "x//y", "x/./y", "x/", "x\\y", "C:/x", "x\ny", "x y"):
            with self.subTest(text=text), self.assertRaises(RuntimeError):
                device.strict_path(text)
        self.assertEqual(device.strict_path("sysroot/lib/guest.rlib").as_posix(), "sysroot/lib/guest.rlib")

    def test_closed_review_inventory_types_duplicates_and_order(self):
        row = {"path": "source.properties", "size": 0, "sha256": "0" * 64, "mode": 0o644}
        device.check_inventory([row])
        for value in ([], [row, row], [{**row, "size": True}], [{**row, "mode": True}],
                      [{**row, "extra": 1}], [{**row, "path": "../x"}], [{**row, "sha256": "A" * 64}]):
            with self.subTest(value=value), self.assertRaises(RuntimeError):
                device.check_inventory(value)

    def test_zero_byte_stderr_log_identity_is_valid_but_not_execution(self):
        path = self.file("empty.log", b"")
        self.assertEqual(device.log_identity(path), {"size": 0, "sha256": hashlib.sha256(b"").hexdigest()})


class SelectorTests(HostedCase):
    def test_resolve_returns_existing_selector_unchanged_and_outputs_exact_ids(self):
        output = self.root / "resolve"
        selection = {"runId": "84", "runAttempt": "2", "sourceCommit": "a" * 40,
                     "sourceBinding": {"method": "fixture-do-not-rewrite"},
                     "artifacts": [{"id": 9001, "name": "native-runtime-android-x64"}]}
        source = {"repository": "owner/repo", "commit": "b" * 40, "runId": "85", "runAttempt": "1"}
        with mock.patch.object(device, "workflow_identity", return_value=source), \
                mock.patch.object(device, "git_value", return_value="c" * 40), \
                mock.patch.object(device, "select_runtime_source", return_value=selection) as selector, \
                mock.patch.object(device, "output_value") as outputs:
            self.assertIs(device.resolve(output, "84"), selection)
        saved = json.loads((output / "selection.json").read_text(encoding="utf-8"))
        self.assertEqual(saved, selection)
        selector.assert_called_once_with("owner/repo", {key: "c" * 40 for key in device.RUNTIME_INPUTS},
                                         ("android-x64",), "84", output / "rejections.json", source)
        self.assertEqual(outputs.call_args_list, [mock.call("run_id", "84"), mock.call("artifact_ids", "9001")])

    def test_selection_requires_source_binding_exact_inputs_and_one_numeric_id(self):
        path = self.file("selection.json")
        selection = {"runId": "84", "runAttempt": "2", "inputCompatibility": {
            "method": "exact_git_objects", "objects": {name: "c" * 40 for name in device.RUNTIME_INPUTS}},
            "artifacts": [{"id": 9001, "name": "native-runtime-android-x64"}]}
        with mock.patch.object(device, "validate_runtime_selection_source") as source, \
                mock.patch.object(device, "git_value", return_value="c" * 40):
            device.write_json(path, selection)
            self.assertEqual(device.read_selection(path), selection)
            source.assert_called_once_with(selection)
            for changed in ({**selection, "runAttempt": "0"}, {**selection, "artifacts": []},
                            {**selection, "artifacts": [{"id": True, "name": "native-runtime-android-x64"}]},
                            {**selection, "artifacts": [{"id": 9001, "name": "native-runtime-android-arm64"}]},
                            {**selection, "inputCompatibility": {"method": "latest"}}):
                device.write_json(path, changed)
                with self.subTest(changed=changed), self.assertRaises(RuntimeError):
                    device.read_selection(path)
        with mock.patch.object(device, "validate_runtime_selection_source", side_effect=RuntimeError("PR source differs")):
            with self.assertRaisesRegex(RuntimeError, "PR source"):
                device.read_selection(path)


class ReviewedSdkTests(HostedCase):
    def package(self, directory, package, revision, tool=None, version=""):
        path = self.root / "sdk" / directory
        path.mkdir(parents=True)
        properties = "Pkg.Revision = " + revision + "\n"
        (path / "source.properties").write_bytes(properties.encode("utf-8"))
        parts = revision.split(".")
        xml = '<sdk><localPackage path="' + package + '"><revision>'
        xml += "".join("<" + name + ">" + value + "</" + name + ">" for name, value in zip(("major", "minor", "micro"), parts))
        xml += "</revision></localPackage></sdk>"
        (path / "package.xml").write_bytes(xml.encode("utf-8"))
        if tool:
            (path / tool).write_bytes(b"not executable fixture")
            (path / tool).chmod(0o700)
        else:
            for name in ("system.img", "userdata.img", "ramdisk.img", "kernel-ranchu"):
                (path / name).write_bytes(b"image fixture not executable")
        row = {"package": package, "revision": revision, "sourcePropertiesText": properties,
               "files": device.tree_inventory(path)}
        if tool:
            row["versionText"] = version
        return row

    def expected(self, profile="api29-x64"):
        fixed = device.PROFILES[profile]
        expected = {"schema": 1, "profile": profile,
                    "review": {"repository": "owner/repo", "commit": "a" * 40,
                               "path": "docs/review.md", "blob": "b" * 40},
                    "image": self.package(fixed["directory"], fixed["package"], fixed["revision"]),
                    "emulator": self.package("emulator", "emulator", "36.1.9", "emulator", "reviewed emulator fixture\n"),
                    "platformTools": self.package("platform-tools", "platform-tools", "36.0.2", "adb", "reviewed adb fixture\n"),
                    "device": {"fingerprint": "fixture/fingerprint", "abi": "x86_64", "context": "u:r:shell:s0",
                               "enforcing": True, "uid": 2000}}
        raw = self.file("unreviewed-identity.json", json.dumps(expected).encode())
        self.commands.execute.side_effect = [(0, expected["emulator"]["versionText"], ""),
                                             (0, expected["platformTools"]["versionText"], "")]
        return raw, expected

    def verified(self, path, profile="api29-x64"):
        with mock.patch.object(device, "ROOT", self.root), \
                mock.patch.object(device, "git_blob", return_value={"blob": "c" * 40}), \
                mock.patch.object(device, "git_value", return_value="b" * 40), \
                mock.patch.dict(os.environ, {"GITHUB_REPOSITORY": "owner/repo"}):
            return device.verify_expected(path, self.root / "sdk", profile, self.commands)

    def test_full_fixed_profile_and_external_tool_inventories_are_compared(self):
        path, expected = self.expected()
        actual, observed = self.verified(path)
        self.assertEqual(actual, expected)
        self.assertEqual(observed["image"]["revision"], "13")
        self.assertEqual(self.commands.execute.call_count, 2)
        self.assertEqual(device.PROFILES["x64-16k"]["package"], "system-images;android-35;google_apis_ps16k;x86_64")
        self.assertEqual(device.PROFILES["x64-16k"]["revision"], "5")

    def test_missing_tool_pin_unreviewed_source_and_latest_text_are_refused(self):
        path, expected = self.expected()
        for mutation in (lambda value: value.pop("emulator"),
                         lambda value: value["platformTools"].pop("versionText"),
                         lambda value: value["emulator"].update(versionText="latest"),
                         lambda value: value["image"].update(revision="14")):
            changed = copy.deepcopy(expected)
            mutation(changed)
            device.write_json(path, changed)
            with self.subTest(changed=changed), self.assertRaises(RuntimeError):
                self.verified(path)
        device.write_json(path, expected)
        with mock.patch.object(device, "ROOT", self.root), \
                mock.patch.object(device, "git_blob", side_effect=RuntimeError("uncommitted identity")):
            with self.assertRaisesRegex(RuntimeError, "uncommitted"):
                device.verify_expected(path, self.root / "sdk", "api29-x64", self.commands)

    def test_inventory_drift_and_wrong_actual_tool_version_fail_before_boot(self):
        path, expected = self.expected()
        self.file("sdk/" + device.PROFILES["api29-x64"]["directory"] + "/extra.img")
        with self.assertRaisesRegex(RuntimeError, "inventory"):
            self.verified(path)
        # A new isolated fixture checks actual emitted version text separately.
        expected["image"]["files"] = device.tree_inventory(self.root / "sdk" / device.PROFILES["api29-x64"]["directory"])
        device.write_json(path, expected)
        self.commands.execute.side_effect = [(0, "different revision text\n", "")]
        with self.assertRaisesRegex(RuntimeError, "version text"):
            self.verified(path)

    def test_sdk_xml_rejects_path_revision_preview_and_entity_drift(self):
        path = self.file("package.xml", b'<sdk><localPackage path="emulator"><revision><major>36</major><minor>1</minor><micro>9</micro></revision></localPackage></sdk>')
        self.assertEqual(device.xml_revision(path, "emulator"), "36.1.9")
        for text in (b'<!DOCTYPE sdk><sdk/>', b'<sdk><localPackage path="other"/></sdk>',
                     b'<sdk><localPackage path="emulator"><revision><major>36</major><preview>1</preview></revision></localPackage></sdk>'):
            path.write_bytes(text)
            with self.assertRaises(RuntimeError):
                device.xml_revision(path, "emulator")


class MaterializationTests(HostedCase):
    def inputs(self):
        downloads = self.root / "downloads"
        name = "native-runtime-android-x64.tar.gz"
        archive = self.file("downloads/9001/" + name, b"archive-fixture")
        self.file("downloads/9001/" + name + ".sha256", (device.sha256(archive) + "  " + name + "\n").encode())
        work = self.root / "work"
        work.mkdir()
        def row(path, asset, payload):
            return {"path": path, "asset": asset, "size": len(payload), "sha256": hashlib.sha256(payload).hexdigest()}
        manifest = {"id": "fixture", "files": [row("sysroot/lib/rustlib/guest/lib/libstd.rlib", "hash.bin", b"guest")],
                    "nativeLibraries": [{"path": "libqfli_miri.so", "name": "libqfli_miri.so", "role": "adapter", "size": 7,
                                         "sha256": hashlib.sha256(b"adapter").hexdigest()},
                                        {"path": "librustc_codegen.so", "name": "librustc_codegen.so", "role": "backend", "size": 7,
                                         "sha256": hashlib.sha256(b"backend").hexdigest()}]}
        selection = {"runId": "84", "runAttempt": "2", "artifacts": [{"id": 9001}]}
        def extract(_archive, payload):
            for relative, data in (("assets/miri/hash.bin", b"guest"),
                                   ("native/build/runtime/android-x64/libqfli_miri.so", b"adapter"),
                                   ("native/build/runtime/android-x64/librustc_codegen.so", b"backend")):
                path = payload / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
        return downloads, work, selection, manifest, extract

    def call_materialize(self, downloads, work, selection, manifest, extract):
        with mock.patch.object(device, "extract_runtime", side_effect=extract) as safe_extract, \
                mock.patch.object(device, "validate_runtime_selection_source") as binding, \
                mock.patch.object(device, "verify_runtime_payload", return_value=manifest) as verify:
            result = device.materialize(selection, downloads, work)
            safe_extract.assert_called_once()
            binding.assert_called_once_with(selection)
            verify.assert_called_once_with(work / "original-payload", "android-x64", selection)
            return result

    def test_exact_id_download_reuses_verifier_and_materializes_logical_paths(self):
        downloads, work, selection, manifest, extract = self.inputs()
        _, target, producer = self.call_materialize(downloads, work, selection, manifest, extract)
        self.assertEqual((target / "sysroot/lib/rustlib/guest/lib/libstd.rlib").read_bytes(), b"guest")
        self.assertFalse((target / "sysroot/hash.bin").exists())
        self.assertEqual((work / "original-payload/assets/miri/hash.bin").read_bytes(), b"guest")
        self.assertEqual(producer["artifactId"], 9001)
        self.assertEqual(producer["backend"], "librustc_codegen.so")

    def test_another_artifact_id_and_extra_download_directory_fail(self):
        downloads, work, selection, manifest, extract = self.inputs()
        (downloads / "9002").mkdir()
        with self.assertRaisesRegex(RuntimeError, "artifact ID"):
            self.call_materialize(downloads, work, selection, manifest, extract)
        changed = {**selection, "artifacts": [{"id": 9002}]}
        with self.assertRaisesRegex(RuntimeError, "artifact ID"):
            self.call_materialize(downloads, work, changed, manifest, extract)

    def test_unsafe_manifest_target_fails_before_writing_escaped_path(self):
        downloads, work, selection, manifest, extract = self.inputs()
        manifest["files"][0]["path"] = "sysroot/../escape"
        with self.assertRaisesRegex(RuntimeError, "path"):
            self.call_materialize(downloads, work, selection, manifest, extract)
        self.assertFalse((work / "escape").exists())

    def test_duplicate_manifest_target_fails(self):
        downloads, work, selection, manifest, extract = self.inputs()
        manifest["files"].append(copy.deepcopy(manifest["files"][0]))
        with self.assertRaisesRegex(RuntimeError, "duplicate"):
            self.call_materialize(downloads, work, selection, manifest, extract)

    def test_download_extra_member_is_not_accepted(self):
        downloads, work, selection, manifest, extract = self.inputs()
        extra = self.file("downloads/9001/extra.txt")
        with self.assertRaisesRegex(RuntimeError, "members differ"):
            self.call_materialize(downloads, work, selection, manifest, extract)
        # Keep extra fixture; link rejection is tested in its own path fixture.
        self.assertTrue(extra.exists())

    def test_payload_verifier_failure_cannot_materialize_runtime(self):
        downloads, work, selection, manifest, extract = self.inputs()
        with mock.patch.object(device, "extract_runtime", side_effect=extract), \
                mock.patch.object(device, "validate_runtime_selection_source"), \
                mock.patch.object(device, "verify_runtime_payload", side_effect=RuntimeError("producer chain differs")):
            with self.assertRaisesRegex(RuntimeError, "producer chain"):
                device.materialize(selection, downloads, work)
        self.assertFalse((work / "device-tree").exists())

    @SYMLINKS
    def test_archive_download_symlink_is_refused_before_extraction(self):
        downloads, work, selection, manifest, extract = self.inputs()
        alias_root = self.root / "linked-downloads"
        alias_root.mkdir()
        (alias_root / "9001").symlink_to(downloads / "9001", target_is_directory=True)
        with mock.patch.object(device, "extract_runtime") as extractor:
            with self.assertRaisesRegex(RuntimeError, "link"):
                device.materialize(selection, alias_root, work)
            extractor.assert_not_called()

    def test_changed_flat_asset_fails_even_after_mocked_payload_verifier(self):
        downloads, work, selection, manifest, extract = self.inputs()
        manifest["files"][0]["sha256"] = "0" * 64
        with self.assertRaisesRegex(RuntimeError, "hash"):
            self.call_materialize(downloads, work, selection, manifest, extract)

    def test_archive_sidecar_is_required_before_safe_extractor(self):
        downloads, work, selection, manifest, extract = self.inputs()
        sidecar = downloads / "9001/native-runtime-android-x64.tar.gz.sha256"
        sidecar.write_text("0" * 64 + "  native-runtime-android-x64.tar.gz\n", encoding="ascii")
        with mock.patch.object(device, "extract_runtime") as extractor:
            with self.assertRaisesRegex(RuntimeError, "sidecar"):
                device.materialize(selection, downloads, work)
            extractor.assert_not_called()


class DeploymentTests(HostedCase):
    def remote_fixture(self, inventory, *, initial=False):
        directory = "/data/local/tmp/qfd-" + "a" * 16
        directories = device.deployment_directories(inventory)
        paths = {directory + "/" + path for path in directories | {row["path"] for row in inventory}}
        if initial:
            paths.update({directory, directory + "/identity", directory + "/base",
                          directory + "/base/special-fixtures", directory + "/control"})
        remote = mock.Mock()
        remote.shell.return_value = (0, "\0".join(sorted(paths)) + "\0", "")
        wanted = {row["path"]: row for row in inventory}
        def value(arguments):
            relative = arguments[-1][len(directory) + 1:]
            if arguments[:3] == ["stat", "-c", "%f:%u:%g"]:
                self.assertIn(relative, directories)
                return "%x:2000:2000" % (stat.S_IFDIR | 0o700)
            row = wanted[relative]
            if arguments[:3] == ["stat", "-c", "%f:%u:%g:%s:%h"]:
                return "%x:2000:2000:%d:1" % (stat.S_IFREG | row["mode"], row["size"])
            self.assertEqual(arguments[0], "sha256sum")
            return row["sha256"] + "  " + arguments[-1]
        remote.value.side_effect = value
        return remote, directory, value

    def test_closed_inventory_uses_original_producer_and_compiled_wrapper_capture(self):
        target, manifest, runtime, compiled = self.deployment_fixture()
        inventory = device.deployment_inventory(manifest, runtime, compiled)
        expected = {row["path"]: row for row in inventory}
        self.assertEqual(set(expected), {"sysroot/lib/guest.rlib", "licenses/runtime.txt", "native/libqfli_miri.so",
                                         "native/librustc_codegen.so", "native/qfli-device-runner"})
        self.assertEqual(expected["native/qfli-device-runner"]["sha256"], compiled["binary"]["sha256"])
        self.assertEqual(expected["sysroot/lib/guest.rlib"]["sha256"], manifest["files"][0]["sha256"])
        compiled["binary"]["sha256"] = "0" * 64
        manifest["files"][0]["sha256"] = "0" * 64
        self.assertNotEqual(expected["native/qfli-device-runner"]["sha256"], compiled["binary"]["sha256"])
        self.assertNotEqual(expected["sysroot/lib/guest.rlib"]["sha256"], manifest["files"][0]["sha256"])
        device.verify_staged_deployment(target, inventory)

    def test_captured_inventory_rejects_inspection_mismatch_duplicates_and_conflicts(self):
        _, manifest, runtime, compiled = self.deployment_fixture()
        def duplicate_guest(m, _r, _c):
            m["files"].append(copy.deepcopy(m["files"][0]))
        def directory_conflict(m, _r, _c):
            m["files"].append({**m["files"][0], "path": "sysroot/lib"})
        for mutation in (duplicate_guest, directory_conflict,
                         lambda m, r, c: r["libraries"].pop(),
                         lambda m, r, c: r["libraries"][0].update(sha256="0" * 64),
                         lambda m, r, c: r["libraries"][0].update(role="backend"),
                         lambda m, r, c: r["libraries"][1].update(path=r["libraries"][0]["path"]),
                         lambda m, r, c: m["files"][0].update(path="../escape"),
                         lambda m, r, c: c["binary"].update(size=True)):
            inputs = copy.deepcopy((manifest, runtime, compiled))
            mutation(*inputs)
            with self.subTest(mutation=mutation), self.assertRaises(RuntimeError):
                device.deployment_inventory(*inputs)

    def test_postcapture_stage_drift_fails_before_any_device_mutation(self):
        target, manifest, runtime, compiled = self.deployment_fixture()
        inventory = device.deployment_inventory(manifest, runtime, compiled)
        for relative in ("sysroot/lib/guest.rlib", "licenses/runtime.txt", "native/libqfli_miri.so",
                         "native/librustc_codegen.so", "native/qfli-device-runner"):
            path = target / relative
            original = path.read_bytes()
            changed = b"X" * len(original)
            path.write_bytes(changed)
            # A fresh staging hash would accept this drift; captured expected
            # identities must not change, including the wrapper's compile hash.
            self.assertNotEqual(device.sha256(path), next(row["sha256"] for row in inventory if row["path"] == relative))
            remote = mock.Mock()
            with self.subTest(relative=relative), mock.patch.object(device, "save_state") as save:
                with self.assertRaisesRegex(RuntimeError, "hash differs"):
                    device.provision(remote, target, inventory, {"nonce": "a" * 32}, self.root)
                save.assert_not_called()
            self.assertEqual(remote.mock_calls, [])
            path.write_bytes(original)
        device.verify_staged_deployment(target, inventory)

    def test_local_closed_inventory_refuses_missing_extra_file_and_empty_directory(self):
        target, manifest, runtime, compiled = self.deployment_fixture()
        inventory = device.deployment_inventory(manifest, runtime, compiled)
        guest = target / "sysroot/lib/guest.rlib"
        held = self.root / "held-guest.rlib"
        guest.rename(held)
        with self.assertRaisesRegex(RuntimeError, "set differs"):
            device.verify_staged_deployment(target, inventory)
        held.rename(guest)
        extra = self.file("tree/native/extra.so", b"undeclared")
        with self.assertRaisesRegex(RuntimeError, "undeclared file"):
            device.verify_staged_deployment(target, inventory)
        # Move the fixture out, rather than hiding an empty-directory omission
        # behind the undeclared-file check.
        extra.rename(self.root / "held-extra.so")
        (target / "empty").mkdir()
        with self.assertRaisesRegex(RuntimeError, "set differs"):
            device.verify_staged_deployment(target, inventory)

    def test_remote_closed_inventory_and_metadata_are_bound_to_original_hashes(self):
        _, manifest, runtime, compiled = self.deployment_fixture()
        inventory = device.deployment_inventory(manifest, runtime, compiled)
        for initial in (False, True):
            remote, directory, _ = self.remote_fixture(inventory, initial=initial)
            with self.subTest(initial=initial):
                result = device.verify_remote_deployment(remote, directory, inventory, initial=initial)
                self.assertEqual(result["files"], inventory)
                self.assertTrue(result["closedRemoteSet"])
                self.assertEqual(result["directories"], sorted(device.deployment_directories(inventory)))
        for row in inventory:
            remote, directory, value = self.remote_fixture(inventory)
            changed = row["path"]
            def drift(arguments):
                if arguments[0] == "sha256sum" and arguments[-1] == directory + "/" + changed:
                    return "0" * 64 + "  " + arguments[-1]
                return value(arguments)
            remote.value.side_effect = drift
            with self.subTest(changed=changed), self.assertRaisesRegex(RuntimeError, "captured producer/compile identity"):
                device.verify_remote_deployment(remote, directory, inventory)

    def test_remote_inventory_transport_missing_extra_duplicate_and_wrong_type_fail(self):
        _, manifest, runtime, compiled = self.deployment_fixture()
        inventory = device.deployment_inventory(manifest, runtime, compiled)
        remote, directory, value = self.remote_fixture(inventory)
        valid = remote.shell.return_value[1]
        paths = valid.split("\0")[:-1]
        for text, error in ((valid.rstrip("\0"), ""), ("\0".join(paths[:-1]) + "\0", ""),
                            (valid + directory + "/extra\0", ""), (valid + paths[0] + "\0", ""),
                            (valid, "transport error")):
            remote.shell.return_value = (0, text, error)
            with self.subTest(text=text, error=error), self.assertRaises(RuntimeError):
                device.verify_remote_deployment(remote, directory, inventory)
        remote.shell.return_value = (0, valid, "")
        for suffix in ("0:2000", "2000:0"):
            remote.value.side_effect = lambda arguments, suffix=suffix: value(arguments).replace("2000:2000", suffix)
            with self.subTest(suffix=suffix), self.assertRaisesRegex(RuntimeError, "directory ownership"):
                device.verify_remote_deployment(remote, directory, inventory)
        for mode, links in ((stat.S_IFLNK | 0o600, "1"), (stat.S_IFREG | 0o666, "1"), (stat.S_IFREG | 0o600, "2")):
            def wrong_type(arguments):
                if arguments[:3] == ["stat", "-c", "%f:%u:%g:%s:%h"]:
                    fields = value(arguments).split(":")
                    fields[0], fields[-1] = "%x" % mode, links
                    return ":".join(fields)
                return value(arguments)
            remote.value.side_effect = wrong_type
            with self.subTest(mode=mode, links=links), self.assertRaisesRegex(RuntimeError, "leaf ownership"):
                device.verify_remote_deployment(remote, directory, inventory)

    def test_drift_during_push_keeps_captured_hash_and_prevents_root_provisioning(self):
        target, manifest, runtime, compiled = self.deployment_fixture()
        inventory = device.deployment_inventory(manifest, runtime, compiled)
        remote = mock.Mock()
        def push(*arguments, **_kwargs):
            if arguments[0] == "push":
                (target / "native/qfli-device-runner").write_bytes(b"X" * compiled["binary"]["size"])
        remote.command.side_effect = push
        state = {"nonce": "a" * 32}
        with mock.patch.object(device, "save_state"), mock.patch.object(device, "verify_remote_deployment") as verify:
            with self.assertRaisesRegex(RuntimeError, "hash differs"):
                device.provision(remote, target, inventory, state, self.root)
            verify.assert_not_called()
        self.assertFalse(any(call.args[0] in ("root", "unroot") for call in remote.command.call_args_list))
        self.assertNotIn("staged", state)


class NativeLayoutAndAcceptanceTests(HostedCase):
    def test_real_elf_reader_checks_runtime_relro_and_mapping(self):
        path = self.file("runtime.so", bytes(elf_fixture()))
        observed = device.library_layout(path)
        self.assertEqual(observed["architecture"], "x64")
        self.assertTrue(observed["relro"]["isolatedLoad"])
        for changed in (segment(elf_fixture(), 0, alignment=4096),
                        segment(elf_fixture(), 1, flags=7), segment(elf_fixture(), 5, memory_size=0x200),
                        elf_fixture(183), elf_fixture()[:128]):
            path.write_bytes(changed)
            with self.subTest(length=len(changed)), self.assertRaises((RuntimeError, ValueError)):
                device.library_layout(path)

    def evidence(self):
        nonce = "a" * 32
        state = {"nonce": nonce, "profile": "x64-16k", "remoteIdentity": {"childPid": 1234}}
        result = {"exitCode": 0, "timedOut": False, "cancelled": False, "overflow": False, "drained": True, "reaped": True}
        lines = ["QFLI_NATIVE_PRECHECK nonce=%s pid=1234 uid=2000 gid=2000 sdk=35 pages=16384 enforcing=1 context=u:r:shell:s0" % nonce,
                 "QFLI_NATIVE_FIXTURES owned-char=1:3 raw-open=ok root-regular-read=ok",
                 device.NATIVE_MARKER,
                 "QFLI_NATIVE_POSTCHECK nonce=%s pid=1234 uid=2000 gid=2000 sdk=35 pages=16384 enforcing=1 context=u:r:shell:s0" % nonce,
                 "QFLI_NATIVE_SUITE_OK nonce=%s pid=1234 suiteExit=0" % nonce]
        return state, result, "\n".join(lines) + "\n"

    def test_missing_baseline_or_additive_adapter_exports_fail(self):
        target = self.root / "tree"
        row = {"path": "libqfli_miri.so", "role": "adapter", "size": 7,
               "sha256": hashlib.sha256(b"adapter").hexdigest()}
        self.file("tree/native/libqfli_miri.so", b"adapter")
        manifest = {"nativeLibraries": [row]}
        with mock.patch.object(device, "library_layout", return_value={"dependencies": ["libc.so"]}), \
                mock.patch.object(device, "read_elf_exports", return_value={}):
            with self.assertRaisesRegex(RuntimeError, "baseline27/additive"):
                device.inspect_runtime(target, manifest, {"adapter": row["path"]})

    def test_marker_parser_fixture_is_not_runtime_acceptance(self):
        state, result, text = self.evidence()
        device.validate_native_success(state, result, text, "")
        self.assertNotIn("diagnosticExecution", state)
        self.assertNotIn("availability", state)

    def test_nonzero_timeout_cancel_overflow_missing_reap_or_drain_fail(self):
        state, result, text = self.evidence()
        for key, value in (("exitCode", 1), ("timedOut", True), ("cancelled", True), ("overflow", True),
                           ("reaped", False), ("drained", False)):
            with self.subTest(key=key), self.assertRaisesRegex(RuntimeError, "suite/timeout"):
                device.validate_native_success(state, {**result, key: value}, text, "")

    def test_missing_mocked_other_uid_page_context_pid_or_nonce_markers_fail(self):
        state, result, text = self.evidence()
        for changed in ("", text.replace(device.NATIVE_MARKER, "mock PASS"), text.replace("pid=1234", "pid=99", 1),
                        text.replace("pages=16384", "pages=4096", 1), text.replace("uid=2000", "uid=0", 1),
                        text.replace("enforcing=1", "enforcing=0", 1), text + device.NATIVE_MARKER + "\n",
                        text.replace("a" * 32, "b" * 32, 1)):
            with self.subTest(changed=changed[:100]), self.assertRaises(RuntimeError):
                device.validate_native_success(state, result, changed, "")
        with self.assertRaisesRegex(RuntimeError, "reported a failure"):
            device.validate_native_success(state, result, text, "QFLI_DEVICE_FAILURE")

    def test_native_wrapper_includes_original_argc5_entry_and_no_permissive_switch(self):
        text = (device.ROOT / device.WRAPPER).read_text(encoding="utf-8")
        for required in ('#define main qdev_original_suite_main', '#include "../native/miri_adapter/toolchain_abi_test.c"',
                         'qdev_original_suite_main(5, original)', 'getresuid', 'sysconf(_SC_PAGESIZE)',
                         'qdev_text("/proc/self/attr/current", context, sizeof(context), 1)',
                         "if (kernel_context && used && buffer[used - 1] == '\\0') --used;",
                         "memchr(buffer, '\\0', used)", '(unsigned char)buffer[index] > 126',
                         'S_ISCHR(info.st_mode)', 'major(info.st_rdev) != 1', 'minor(info.st_rdev) != 3',
                         'qdev_matches(&child)', 'waitpid(child_pid', 'qdev_write_result', 'eof[0] && eof[1]'):
            self.assertIn(required, text)
        self.assertNotIn('setenforce', text)
        suite = (device.ROOT / 'native/miri_adapter/toolchain_abi_test.c').read_bytes()
        self.assertEqual(hashlib.sha256(suite).hexdigest(), '092872d13bd7c4c1542ea4dcae958cea7d9f6c9d5e46eca035844a56f639dfbc')


class DeviceOrchestrationTests(HostedCase):
    def test_all_adb_calls_bind_explicit_serial_and_private_server(self):
        state = {"tools": {"adb": {"path": "/reviewed/adb"}}, "adbPort": 45678,
                 "serial": "emulator-5554", "adbProcess": {"pid": 333}}
        remote = device.Device(state, self.commands)
        with mock.patch.object(device, "host_identity_matches", return_value=True):
            remote.shell(["printf", "arg;not-shell-code"])
        args = self.commands.execute.call_args.args[0]
        self.assertEqual(args[:7], ["/reviewed/adb", "-H", "127.0.0.1", "-P", "45678", "-s", "emulator-5554"])
        self.assertEqual(args[7:], ["shell", "printf 'arg;not-shell-code'"])

    def test_missing_private_adb_identity_refuses_command_or_auto_start(self):
        state = {"tools": {"adb": {"path": "/reviewed/adb"}}, "adbPort": 45678,
                 "serial": "emulator-5554", "adbProcess": {"pid": 333}}
        remote = device.Device(state, self.commands)
        with mock.patch.object(device, "host_identity_matches", return_value=False):
            with self.assertRaisesRegex(RuntimeError, "refusing auto-start"):
                remote.command("shell", "id")
        self.commands.execute.assert_not_called()

    def test_adb_server_listener_uses_supported_localhost_not_numeric_host(self):
        state = {"tools": {"adb": {"path": "/reviewed/adb"}}, "adbPort": 45678}
        self.assertEqual(device.adb_server_arguments(state),
                         ["/reviewed/adb", "-L", "tcp:localhost:45678", "server", "nodaemon"])

    def test_selinux_context_terminal_nul_through_actual_adb_transport(self):
        state = {"tools": {"adb": {"path": "/reviewed/adb"}}, "adbPort": 45678,
                 "serial": "emulator-5554", "adbProcess": {"pid": 333}}
        expected = {"device": {"context": "u:r:shell:s0", "fingerprint": "reviewed/fingerprint"}}
        remote = device.Device(state, self.commands)
        for context in ("u:r:shell:s0", "u:r:shell:s0\0"):
            values = ["2000\n", context, "Enforcing\n", "35\n", "x86_64\n", "16384\n", "reviewed/fingerprint\n"]
            self.commands.execute.reset_mock(side_effect=True)
            self.commands.execute.side_effect = [(0, value, "") for value in values]
            with self.subTest(context=repr(context)), mock.patch.object(device, "host_identity_matches", return_value=True):
                observed = device.assert_device(remote, expected, "x64-16k")
                self.assertEqual(observed["context"], "u:r:shell:s0")
            self.assertEqual(self.commands.execute.call_args_list[1].args[0][-2:],
                             ["shell", "cat /proc/self/attr/current"])
        for context in ("", "\0", "u:r:shell:s0\0\0", "u:r:\0shell:s0", "u:r:shell:s0\0junk",
                        "u:r:shell:s0\n", "u:r:shell:s0\0\n", "u:r:shell:s0\n\0",
                        " u:r:shell:s0", "u:r:shell:s0 ", "u:r:shell:s0\t", "u:r:shell:s0\x7f", "u:r:shell:s0é"):
            self.commands.execute.side_effect = [(0, "2000\n", ""), (0, context, "")]
            with self.subTest(context=repr(context)), mock.patch.object(device, "host_identity_matches", return_value=True):
                with self.assertRaisesRegex(RuntimeError, "Malformed SELinux context"):
                    device.assert_device(remote, expected, "x64-16k")
        self.commands.execute.side_effect = [(0, "u:r:shell:s0\0", "transport error")]
        with mock.patch.object(device, "host_identity_matches", return_value=True):
            with self.assertRaisesRegex(RuntimeError, "context transport stderr"):
                remote.selinux_context()

    def test_device_observations_reject_root_wrong_page_and_fingerprint(self):
        remote = mock.Mock()
        remote.selinux_context.return_value = "u:r:shell:s0"
        expected = {"device": {"context": "u:r:shell:s0", "fingerprint": "reviewed/fingerprint"}}
        values = ["2000", "Enforcing", "35", "x86_64", "16384", "reviewed/fingerprint"]
        remote.value.side_effect = values
        self.assertEqual(device.assert_device(remote, expected, "x64-16k")["pages"], "16384")
        for index, wrong in ((0, "0"), (1, "Permissive"), (2, "29"), (3, "arm64-v8a"), (4, "4096"), (5, "other/fingerprint")):
            changed = values[:]
            changed[index] = wrong
            remote.value.side_effect = changed
            with self.subTest(index=index), self.assertRaisesRegex(RuntimeError, "identity differs"):
                device.assert_device(remote, expected, "x64-16k")
        remote.value.side_effect = values
        remote.selinux_context.return_value = "u:r:su:s0"
        with self.assertRaisesRegex(RuntimeError, "identity differs"):
            device.assert_device(remote, expected, "x64-16k")

    def test_fixture_denial_stops_instead_of_skipping_or_counting_execution(self):
        target, manifest, runtime, compiled = self.deployment_fixture()
        inventory = device.deployment_inventory(manifest, runtime, compiled)
        state = {"nonce": "a" * 32}
        remote = mock.Mock()
        remote.value.return_value = "Enforcing"
        def denied(script):
            if "mknod" in script:
                raise RuntimeError("mknod denied")
        remote.script.side_effect = denied
        with mock.patch.object(device, "save_state"), \
                mock.patch.object(device, "verify_remote_deployment"), \
                mock.patch.object(device, "fixture_mount_evidence", return_value={"nodev": False}):
            with self.assertRaisesRegex(RuntimeError, "mknod denied"):
                device.provision(remote, target, inventory, state, self.root)
        scripts = "\n".join(call.args[0] for call in remote.script.call_args_list)
        self.assertIn("mknod", scripts)
        self.assertIn("chcon u:object_r:null_device:s0", scripts)
        self.assertNotIn("setenforce", scripts)
        self.assertNotIn("suiteVerified", state)
        self.assertEqual(remote.command.call_args_list[-1], mock.call("unroot", timeout=30))
        self.assertEqual(remote.wait.call_args_list[-1], mock.call(root=False))

    def test_nodev_fixture_mount_blocks_before_root_or_native_execution(self):
        target, manifest, runtime, compiled = self.deployment_fixture()
        inventory = device.deployment_inventory(manifest, runtime, compiled)
        state = {"nonce": "a" * 32}
        remote = mock.Mock()
        mount = {"mountPoint": "/data", "mountOptions": ["rw", "nosuid", "nodev"], "nodev": True}
        with mock.patch.object(device, "save_state"), \
                mock.patch.object(device, "verify_remote_deployment"), \
                mock.patch.object(device, "fixture_mount_evidence", return_value=mount):
            with self.assertRaisesRegex(RuntimeError, "covering fixture mount has nodev"):
                device.provision(remote, target, inventory, state, self.root)
        self.assertEqual(state["fixtureMount"], mount)
        self.assertNotIn("staged", state)
        self.assertNotIn("suiteVerified", state)
        self.assertFalse(any(call.args[0] in ("root", "unroot") for call in remote.command.call_args_list))
        scripts = "\n".join(call.args[0] for call in remote.script.call_args_list)
        self.assertNotIn("mknod", scripts)
        self.assertNotIn("remount", scripts)
        self.assertNotIn("setenforce", scripts)

    def test_mountinfo_records_longest_covering_mount_and_nodev(self):
        path = "/data/local/tmp/qfd-" + "a" * 16 + "/base/special-fixtures/device.bin"
        remote = mock.Mock()
        root = "1 0 8:0 / / rw - ext4 /dev/root rw\n"
        data = "2 1 8:1 / /data rw,nosuid,nodev - ext4 /dev/data rw\n"
        remote.shell.return_value = (0, root + data, "")
        observed = device.fixture_mount_evidence(remote, path)
        self.assertEqual(observed["mountPoint"], "/data")
        self.assertEqual(observed["rawMountinfoLine"], data.rstrip("\n"))
        self.assertTrue(observed["nodev"])
        for mount in ("3 2 0:3 / /data/local/tmp rw,nosuid - tmpfs tmpfs rw\n",
                      "3 2 0:3 / /data/local/tmp rw - tmpfs tmpfs rw,nodev\n"):
            remote.shell.return_value = (0, root + data + mount, "")
            observed = device.fixture_mount_evidence(remote, path)
            self.assertEqual(observed["mountPoint"], "/data/local/tmp")
            self.assertEqual(observed["nodev"], "nodev" in mount)
        for text, error in (("", ""), (root + data + data, ""), ("malformed\n", ""),
                            (root + "\0", ""), (root, "transport error")):
            remote.shell.return_value = (0, text, error)
            with self.subTest(text=text, error=error), self.assertRaises(RuntimeError):
                device.fixture_mount_evidence(remote, path)

    def test_remote_result_rejects_duplicate_keys_wrong_nonce_and_process_identity(self):
        remote = mock.Mock()
        state = {"nonce": "a" * 32, "deviceControl": "/data/local/tmp/fixture/control", "remoteIdentity": {
            "parentPid": 10, "parentStart": 11, "parentGroup": 10, "parentSession": 10,
            "childPid": 12, "childStart": 13, "childGroup": 12, "childSession": 10}}
        result = {"nonce": state["nonce"], "exitCode": 0, "timedOut": False, "cancelled": False,
                  "overflow": False, "drained": True, "reaped": True, **state["remoteIdentity"]}
        remote.shell.return_value = (0, json.dumps(result), "")
        self.assertEqual(device.remote_result(remote, state), result)
        for text in ('{"nonce":"a","nonce":"b"}', json.dumps({**result, "nonce": "b" * 32}),
                     json.dumps({**result, "childStart": 99}), json.dumps({**result, "reaped": 1})):
            remote.shell.return_value = (0, text, "")
            with self.subTest(text=text), self.assertRaises(RuntimeError):
                device.remote_result(remote, state)
        remote.shell.return_value = (1, "", "adb lost")
        remote.value.side_effect = RuntimeError("adb lost")
        with self.assertRaisesRegex(RuntimeError, "adb lost"):
            device.remote_result(remote, state)


@LINUX_ONLY
class HostWatchdogTests(HostedCase):
    def fake_process(self, payload=b""):
        process = mock.Mock(pid=1234, returncode=None, stdin=None)
        streams = []
        for data in (payload, b""):
            reader, writer = os.pipe()
            if data:
                os.write(writer, data)
            os.close(writer)
            streams.append(os.fdopen(reader, "rb", buffering=0))
        process.stdout, process.stderr = streams
        process.poll.side_effect = lambda: process.returncode
        process.wait.side_effect = lambda timeout: process.returncode
        return process

    def test_host_deadline_terminates_then_kills_then_joins_and_drains(self):
        process = self.fake_process()
        expected = {"pid": 1234, "start": 5678, "group": 1234, "session": 1234, "executable": "/fixture"}
        ticks = iter(range(100))
        def stop(_expected, number):
            self.assertEqual(_expected, expected)
            if number == signal.SIGKILL:
                process.returncode = -9
        commands = device.HostCommands(self.root, {})
        with mock.patch.object(subprocess, "Popen", return_value=process), \
                mock.patch.object(device, "process_identity", return_value=expected), \
                mock.patch.object(device, "signal_owned", side_effect=stop) as kill, \
                mock.patch.object(device.time, "monotonic", side_effect=lambda: next(ticks)):
            with self.assertRaisesRegex(RuntimeError, "deadline/output"):
                commands.execute(["/fixture/command"], timeout=1)
        self.assertEqual(kill.call_args_list[:2], [mock.call(expected, signal.SIGTERM), mock.call(expected, signal.SIGKILL)])
        self.assertTrue(commands.records[0]["timedOut"])
        self.assertTrue(commands.records[0]["reaped"])
        self.assertTrue(commands.records[0]["drained"])

    def test_host_output_overflow_fails_and_never_satisfies_native_acceptance(self):
        process = self.fake_process(b"X" * 128)
        expected = {"pid": 1234, "start": 5678, "group": 1234, "session": 1234, "executable": "/fixture"}
        def stop(_expected, _number):
            process.returncode = -15
        commands = device.HostCommands(self.root, {})
        with mock.patch.object(subprocess, "Popen", return_value=process), \
                mock.patch.object(device, "process_identity", return_value=expected), \
                mock.patch.object(device, "signal_owned", side_effect=stop):
            with self.assertRaisesRegex(RuntimeError, "deadline/output"):
                commands.execute(["/fixture/command"], maximum=16)
        self.assertTrue(commands.records[0]["overflow"])
        self.assertTrue(commands.records[0]["reaped"])
        self.assertNotIn("diagnosticExecution", commands.records[0])


class RunFailureTests(HostedCase):
    def test_reviewed_identity_failure_writes_failure_with_no_vm_or_execution(self):
        sdk = self.root / "sdk"
        ndk = self.root / "ndk"
        downloads = self.root / "downloads"
        for path in (sdk, ndk, downloads):
            path.mkdir()
        args = mock.Mock(profile="api29-x64", serial="emulator-5554", sdk_root=sdk, ndk=ndk,
                         downloads=downloads, selection=self.root / "selection.json",
                         expected_identity=self.root / "expected.json", work_root=self.root / "work",
                         output_dir=self.root / "output")
        with mock.patch.object(device.sys, "platform", "linux"), \
                mock.patch.object(device, "capture_source", return_value={}), \
                mock.patch.object(device, "git_blob", return_value={}), \
                mock.patch.object(device, "workflow_identity", return_value={}), \
                mock.patch.object(device, "verify_expected", side_effect=RuntimeError("emulator pin missing")), \
                mock.patch.object(device, "OwnedChild") as vm:
            with self.assertRaisesRegex(RuntimeError, "emulator pin missing"):
                device.run_device(args)
            vm.assert_not_called()
        report = json.loads((args.output_dir / device.REPORT).read_text(encoding="utf-8"))
        self.assertEqual(report["status"], "failed")
        self.assertFalse(report["diagnosticExecution"])
        self.assertFalse(report["deviceExecuted"])
        self.assertFalse(report["nextUidExecuted"])
        self.assertFalse(report["availability"])
        self.assertEqual(report["cleanup"]["status"], "not-started")


class CleanupTests(HostedCase):
    @LINUX_ONLY
    def test_pid_start_group_session_identity_mismatch_never_signals(self):
        expected = {"pid": 1234, "group": 1234, "session": 1234, "start": 5678, "executable": "/python"}
        with mock.patch.object(device, "same_process", return_value=False), mock.patch.object(os, "killpg") as kill:
            with self.assertRaisesRegex(RuntimeError, "Refusing signal"):
                device.signal_owned(expected, signal.SIGKILL)
            kill.assert_not_called()
        with mock.patch.object(device, "same_process", return_value=True), mock.patch.object(os, "killpg") as kill:
            device.signal_owned(expected, signal.SIGTERM)
            kill.assert_called_once_with(1234, signal.SIGTERM)

    @LINUX_ONLY
    def test_state_is_bound_to_exact_run_attempt_paths_owner_and_tools(self):
        work, output = self.root / "work", self.root / "out"
        work.mkdir(); output.mkdir()
        adb = self.file("sdk/adb", b"adb")
        emulator = self.file("sdk/emulator", b"emulator")
        source = {"commit": "a" * 40, "runId": "1", "runAttempt": "2"}
        state = {"schema": 1, "source": source, "workRoot": str(work), "outputDir": str(output),
                 "nonce": "b" * 32, "profile": "api29-x64", "serial": "emulator-5554", "consolePort": 5554,
                 "tools": {name: {"path": str(path), "identity": device.identity(path)}
                           for name, path in (("adb", adb), ("emulator", emulator))}}
        device.save_state(work, state)
        with mock.patch.object(device, "workflow_identity", return_value=source):
            self.assertEqual(device.load_state(work, output), state)
        with mock.patch.object(device, "workflow_identity", return_value={**source, "runAttempt": "3"}):
            with self.assertRaisesRegex(RuntimeError, "does not belong"):
                device.load_state(work, output)
        adb.write_bytes(b"changed")
        with mock.patch.object(device, "workflow_identity", return_value=source):
            with self.assertRaisesRegex(RuntimeError, "tool bytes"):
                device.load_state(work, output)

    def test_lost_adb_still_stops_only_owned_vm_and_server_and_fails(self):
        state = {"emulatorProcess": {"pid": 10}, "adbProcess": {"pid": 20},
                 "tools": {"adb": {"path": "/reviewed/adb"}}}
        with mock.patch.object(device, "confirm_remote_cleanup", side_effect=RuntimeError("adb lost")), \
                mock.patch.object(device, "stop_host_child", return_value={"reaped": True, "drained": True, "targetReaped": True}) as stop, \
                mock.patch.object(device, "confirm_vm_absent", return_value={"remainingNonceProcesses": 0}), \
                mock.patch.object(device, "save_state"):
            result = device.cleanup_resources(state, self.root, self.commands)
        self.assertEqual(result["status"], "failed")
        self.assertIn("adb lost", result["errors"][0])
        self.assertEqual(stop.call_args_list, [mock.call({"pid": 10}, None), mock.call({"pid": 20}, None)])

    def test_recovered_vm_exit_without_original_reap_drain_is_not_confirmed(self):
        state = {"remoteCleaned": True, "emulatorProcess": {"pid": 10}}
        with mock.patch.object(device, "stop_host_child", return_value={"reaped": False, "drained": False, "exitConfirmed": True}), \
                mock.patch.object(device, "confirm_vm_absent", return_value={"remainingNonceProcesses": 0}), \
                mock.patch.object(device, "save_state"):
            result = device.cleanup_resources(state, self.root, self.commands)
        self.assertEqual(result["status"], "failed")
        self.assertIn("join/reap/drain", result["errors"][0])

    def test_successful_cleanup_requires_remote_host_target_and_vm_absence(self):
        state = {"remoteCleaned": True, "emulatorProcess": {"pid": 10}, "adbProcess": {"pid": 20}}
        with mock.patch.object(device, "stop_host_child", return_value={"reaped": True, "drained": True, "targetReaped": True}), \
                mock.patch.object(device, "confirm_vm_absent", return_value={"remainingNonceProcesses": 0}), \
                mock.patch.object(device, "save_state"):
            result = device.cleanup_resources(state, self.root, self.commands)
        self.assertEqual(result["status"], "confirmed")
        self.assertNotIn("diagnosticExecution", state)
        self.assertNotIn("availability", state)

    def test_remote_reap_or_drain_uncertainty_prevents_fixture_removal(self):
        nonce = "a" * 32
        state = {"nonce": nonce, "deviceCreated": True, "deviceRoot": "/data/local/tmp/qfd-" + nonce[:16],
                 "adbProcess": {"pid": 20}, "remoteLaunchIntent": True, "remoteIdentity": {"childPid": 10}}
        remote = mock.Mock()
        remote.value.side_effect = ["2000", "Enforcing", nonce]
        with mock.patch.object(device, "host_identity_matches", return_value=True), \
                mock.patch.object(device, "remote_result", return_value={"reaped": True, "drained": False, "overflow": False}):
            with self.assertRaisesRegex(RuntimeError, "join/reap/drain"):
                device.confirm_remote_cleanup(remote, state, self.root, allow_cancel=True)
        remote.script.assert_not_called()

    def test_cleanup_does_not_upgrade_previous_failed_diagnostic(self):
        text = (device.ROOT / "scripts/android_toolchain_device.py").read_text(encoding="utf-8")
        self.assertIn('"diagnosticExecution": False, "nextUidExecuted": False', text)
        self.assertIn('"availability": False', text)
        self.assertIn('failed is None and state and state.get("suiteVerified")', text)
        self.assertIn('record["cleanup"]["status"] == "confirmed"', text)


if __name__ == "__main__":
    device.require_hosted_runner()
    unittest.main()
