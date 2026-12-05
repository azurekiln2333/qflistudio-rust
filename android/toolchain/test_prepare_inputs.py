"""Toolchain packaging regressions. Execute only on GitHub-hosted runners.

The ELF and JSON fixtures below are parser inputs, never runnable drivers or
capability-generation replacements. Mocked dependency tests are not execution,
Core acceptance, provenance authentication, APK, or Next-UID gate evidence.
"""

import copy
import hashlib
import json
import mmap
import os
from pathlib import Path
import struct
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch
import xml.etree.ElementTree as ET

import prepare_inputs as package
from package_miri_runtime import cstring


def setUpModule():
    package.require_hosted_runner()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return {"size": len(data), "sha256": digest(data)}


def write_json(path, value):
    # Fixture serialization is not the Core canonical capability codec.
    return write(path, json.dumps(value, ensure_ascii=False).encode("utf-8"))


def unavailable():
    return {
        "schema": 1, "protocol": package.PROTOCOL, "revision": 1,
        "language": "rust", "languages": ["rust"],
        "platforms": {
            "android": {"actions": [], "commands": {}, "delivery": "none",
                        "presentation": "caller", "nestedPath": False},
            "ohos": {"actions": [], "commands": {}, "delivery": "none",
                     "presentation": "receiver", "nestedPath": False},
        },
    }


def installed_manifest():
    return {
        "schema": 1, "platform": "android", "packageName": package.PACKAGE,
        "languages": ["rust"], "toolchainVersion": "1.2.3",
        "capabilities": unavailable(), "actions": [], "commands": {},
        "driver": {"file": package.DRIVER, "kind": "pie"}, "nativeFiles": [],
        "assets": {"version": "miri-1", "archives": [], "files": [], "links": []},
        "limits": {key: maximum for key, (_, maximum) in package.LIMITS.items()},
    }


def elf_fixture(abi="x86_64", *, pie=True, alignment=16384, entry=None,
                interpreter=b"/system/bin/linker64\0", dependencies=(), soname=None,
                rpath=None, textrel=False):
    """A bounded structural ELF fixture, with no real executable instructions."""
    data = bytearray(4096)
    strings = bytearray(b"\0")
    dynamic = [(5, 1024)]

    def add_string(tag, value):
        dynamic.append((tag, len(strings)))
        strings.extend(value.encode("utf-8") + b"\0")

    for value in dependencies:
        add_string(1, value)
    if soname is not None:
        add_string(14, soname)
    if rpath is not None:
        add_string(29, rpath)
    if pie:
        dynamic.append((0x6FFFFFFB, 0x08000000))
    if textrel:
        dynamic.append((22, 0))
    dynamic.extend(((10, len(strings)), (0, 0)))
    segments = [
        (1, 5, 0, 0, 0, len(data), len(data), alignment),
        (2, 4, 512, 512, 0, len(dynamic) * 16, len(dynamic) * 16, 8),
    ]
    if pie:
        segments.append((3, 4, 800, 800, 0, len(interpreter), len(interpreter), 1))
        data[800:800 + len(interpreter)] = interpreter
    ident = b"\x7fELF\x02\x01\x01" + bytes(9)
    struct.pack_into("<16sHHIQQQIHHHHHH", data, 0, ident, 3,
                     {"x86_64": 62, "arm64-v8a": 183}[abi], 1,
                     (1536 if pie else 0) if entry is None else entry,
                     64, 0, 0, 64, 56, len(segments), 0, 0, 0)
    for index, row in enumerate(segments):
        struct.pack_into("<IIQQQQQQ", data, 64 + index * 56, *row)
    for index, row in enumerate(dynamic):
        struct.pack_into("<qQ", data, 512 + index * 16, *row)
    data[1024:1024 + len(strings)] = strings
    return bytes(data)


class StrictInputTests(unittest.TestCase):
    def test_json_rejects_duplicate_decoded_keys_and_invalid_values(self):
        cases = (
            b'{"x":1,"\\u0078":2}', b'{"x":1.0}', b'{"x":1e0}',
            b'{"x":NaN}', b'{"x":Infinity}', b'{"x":"\\u0000"}',
            b'{"x":"\\ud800"}', b'{"x":"\\udfff"}', b'{"x":"\xff"}',
            b'\xef\xbb\xbf{}', b'{} {}',
        )
        with tempfile.TemporaryDirectory(dir=os.environ["RUNNER_TEMP"]) as folder:
            path = Path(folder) / "input.json"
            for raw in cases:
                with self.subTest(raw=raw):
                    path.write_bytes(raw)
                    with self.assertRaises(RuntimeError):
                        package.json_input(path, 1024)
            path.write_bytes(b'{"x":"\\ud83d\\ude00","n":1}')
            self.assertEqual(package.json_input(path, 1024), {"x": "\U0001f600", "n": 1})
            with self.assertRaises(RuntimeError):
                package.json_input(path, 2)

    def test_paths_use_canonical_utf8_byte_limits(self):
        self.assertEqual(package.safe_path("sysroot/模块.rlib"), "sysroot/模块.rlib")
        self.assertEqual(package.safe_path("é" * 120), "é" * 120)
        for value in ("", "/x", "C:/x", "x:y", "x\\y", "x//y", "x/./y",
                      "x/../y", "x/", "../x", "a\0b", "a\x7fb", "é" * 121):
            with self.subTest(value=value), self.assertRaises(RuntimeError):
                package.safe_path(value)
        for value in ("libqfli_toolchain.so", "libc++_shared.so"):
            self.assertEqual(package.native_name(value), value)
        for value in ("../libx.so", "libx.so/child", "x.so", "libx.so\0"):
            with self.subTest(value=value), self.assertRaises(RuntimeError):
                package.native_name(value)

    def test_inventory_rejects_links_and_special_files(self):
        with tempfile.TemporaryDirectory(dir=os.environ["RUNNER_TEMP"]) as folder:
            root = Path(folder)
            write(root / "regular", b"data")
            self.assertEqual(set(package.regular_tree(root)), {"regular"})
            if os.name != "nt":
                (root / "link").symlink_to(root / "regular")
                with self.assertRaisesRegex(RuntimeError, "links or junctions"):
                    package.regular_tree(root)
        if os.name != "nt":
            with tempfile.TemporaryDirectory(dir=os.environ["RUNNER_TEMP"]) as folder:
                root = Path(folder)
                os.mkfifo(root / "fifo")
                with self.assertRaisesRegex(RuntimeError, "regular file/directory"):
                    package.regular_tree(root)

    def test_inventory_propagates_unreadable_subtree(self):
        with tempfile.TemporaryDirectory(dir=os.environ["RUNNER_TEMP"]) as folder:
            def unreadable(*args, **kwargs):
                kwargs["onerror"](PermissionError("fixture unreadable directory"))
                return iter(())

            with patch.object(package.os, "walk", side_effect=unreadable):
                with self.assertRaisesRegex(RuntimeError, "complete staged input tree"):
                    package.regular_tree(Path(folder))

    def test_internal_inventory_prefix_does_not_shorten_contract_asset_paths(self):
        with tempfile.TemporaryDirectory(dir=os.environ["RUNNER_TEMP"]) as folder:
            root = Path(folder)
            relative = "qfli-toolchain/data/" + "é" * 110
            self.assertLessEqual(len(relative.encode("utf-8")), 240)
            write(root / "assets" / relative, b"data")
            self.assertIn("assets/" + relative, package.regular_tree(root))

    def test_version_separates_semver_and_positive_build_code(self):
        with tempfile.TemporaryDirectory(dir=os.environ["RUNNER_TEMP"]) as folder:
            root = Path(folder)
            with patch.object(package, "ROOT", root):
                for text, expected in (
                    ("version: 1.2.3+41\n", ("1.2.3", 41)),
                    ("version: 0.0.0-rc.1+2100000000\r\n", ("0.0.0-rc.1", 2100000000)),
                ):
                    (root / "pubspec.yaml").write_bytes(text.encode("ascii"))
                    self.assertEqual(package.pubspec_version(), expected)
                for value in ("1.2.3", "1.2.3+0", "1.2.3+01", "1.2.3+2100000001",
                              "01.2.3+1", "1.2.3-01+1", "1.2.3-..+1", "1.2.3-rc..1+1"):
                    (root / "pubspec.yaml").write_text("version: " + value + "\n", encoding="utf-8")
                    with self.subTest(value=value), self.assertRaises(RuntimeError):
                        package.pubspec_version()
                (root / "pubspec.yaml").write_text("version: 1.2.3+1\nversion: 1.2.4+2\n", encoding="utf-8")
                with self.assertRaises(RuntimeError):
                    package.pubspec_version()


class ProjectionTests(unittest.TestCase):
    def test_repository_delivers_closed_unavailable_capability_source(self):
        # Resolve the repository from this suite, never a patched temporary ROOT.
        # This is the human-maintained source, not generated canonical bytes.
        repository = Path(__file__).resolve().parents[2]
        source = repository / "toolchain/capabilities.json"
        self.assertTrue(source.is_file(), "The sole capability source must ship with the repository")
        self.assertFalse(source.is_symlink())
        document = package.json_input(source, 16384)
        expected = {
            "schema": 1, "protocol": "qfli-toolchain/1", "revision": 1,
            "language": "rust", "languages": ["rust"],
            "platforms": {
                "android": {"actions": [], "commands": {}, "delivery": "none",
                            "presentation": "caller", "nestedPath": False},
                "ohos": {"actions": [], "commands": {}, "delivery": "none",
                         "presentation": "receiver", "nestedPath": False},
            },
        }
        self.assertEqual(document, expected)
        self.assertIs(type(document["schema"]), int)
        self.assertIs(type(document["revision"]), int)
        for profile in document["platforms"].values():
            self.assertIs(profile["nestedPath"], False)
        package.unavailable_capabilities(document)
        # Schema 1 has no version field. Installed package/metadata versions
        # follow the actual pubspec instead of duplicating a capability version.
        with patch.object(package, "ROOT", repository):
            version, code = package.pubspec_version()
        manifest = installed_manifest()
        manifest["toolchainVersion"] = version
        self.assertEqual(package.android_metadata_values(manifest)["version"], version)
        self.assertNotIn("+", version)
        self.assertGreater(code, 0)

    def test_empty_profiles_only_and_no_self_asserted_support(self):
        package.unavailable_capabilities(unavailable())
        for field, value in (("actions", [{"action": "run"}]), ("commands", {"cargo": {}}),
                             ("delivery", "jsonl"), ("nestedPath", True), ("verified", True)):
            document = unavailable()
            document["platforms"]["android"][field] = value
            with self.subTest(field=field), self.assertRaises(RuntimeError):
                package.unavailable_capabilities(document)
        document = unavailable()
        document["schema"] = True
        with self.assertRaises(RuntimeError):
            package.unavailable_capabilities(document)

    def test_manifest_requires_exact_generated_identity_and_limits(self):
        with tempfile.TemporaryDirectory(dir=os.environ["RUNNER_TEMP"]) as folder:
            root = Path(folder)
            stage = root / "stage"
            capabilities = unavailable()
            write_json(root / "toolchain/capabilities.json", capabilities)
            capability_identity = write_json(stage / "assets/qfli-toolchain/capabilities.json", capabilities)
            manifest_path = stage / "assets/qfli-toolchain/manifest.json"
            baseline = installed_manifest()
            with patch.object(package, "ROOT", root), patch.object(package, "pubspec_version", return_value=("1.2.3", 1)):
                def verify(document):
                    identity = write_json(manifest_path, document)
                    return package.verify_manifest(stage, identity["sha256"], capability_identity["sha256"])

                self.assertEqual(verify(baseline)[0], baseline)
                invalid = []
                for field, value in (("packageName", "com.azurekiln.qfli.rustcore"),
                                     ("schema", True), ("toolchainVersion", "1.2.3+1"),
                                     ("driver", {"file": "libqfli_miri.so", "kind": "pie"})):
                    changed = copy.deepcopy(baseline)
                    changed[field] = value
                    invalid.append(changed)
                for field, (_, maximum) in package.LIMITS.items():
                    changed = copy.deepcopy(baseline)
                    changed["limits"][field] = maximum + 1
                    invalid.append(changed)
                changed = copy.deepcopy(baseline)
                changed["capabilities"]["schema"] = True
                invalid.append(changed)
                changed = copy.deepcopy(baseline)
                changed["assets"]["links"] = [{"path": "x"}]
                invalid.append(changed)
                for index, changed in enumerate(invalid):
                    with self.subTest(index=index), self.assertRaises(RuntimeError):
                        verify(changed)
                verify(baseline)
                with self.assertRaisesRegex(RuntimeError, "explicit expected digest"):
                    package.verify_manifest(stage, "0" * 64, capability_identity["sha256"])

    def test_metadata_is_pure_seven_string_projection(self):
        manifest = installed_manifest()
        root = ET.fromstring(package.android_manifest(manifest))
        app = root.find("application")
        android = "{" + package.ANDROID + "}"
        self.assertEqual(app.get(android + "hasCode"), "false")
        self.assertEqual(app.get(android + "extractNativeLibs"), "true")
        self.assertEqual([child.tag for child in app], ["meta-data"] * 7)
        references = {child.get(android + "name"): child.get(android + "value") for child in app}
        self.assertEqual(references, {package.PREFIX + key: "@string/" + name
                                     for key, name in package.METADATA_STRINGS.items()})
        self.assertTrue(all(android + "resource" not in child.attrib for child in app))
        resources = ET.fromstring(package.android_metadata_strings(manifest))
        self.assertEqual(resources.tag, "resources")
        self.assertEqual(len(resources), 7)
        self.assertTrue(all(child.tag == "string" and child.get("translatable") == "false"
                            and child.get("formatted") == "false" for child in resources))
        strings = {"@string/" + child.get("name"): child.text for child in resources}
        values = {name: strings[reference] for name, reference in references.items()}
        self.assertEqual(values, {
            package.PREFIX + "protocol": package.PROTOCOL,
            package.PREFIX + "language": "rust",
            package.PREFIX + "version": "1.2.3",
            package.PREFIX + "actions": "[]",
            package.PREFIX + "commands": "{}",
            package.PREFIX + "assetsVersion": "miri-1",
            package.PREFIX + "manifest": "qfli-toolchain/manifest.json",
        })
        self.assertEqual(values[package.PREFIX + "actions"], "[]")
        self.assertEqual(values[package.PREFIX + "commands"], "{}")
        self.assertEqual(values[package.PREFIX + "version"], "1.2.3")
        self.assertEqual(values[package.PREFIX + "manifest"], "qfli-toolchain/manifest.json")
        manifest["actions"] = ["run"]
        with self.assertRaises(RuntimeError):
            package.android_manifest(manifest)
        with self.assertRaises(RuntimeError):
            package.android_metadata_strings(manifest)

    def test_scalar_looking_asset_versions_are_typed_string_resources(self):
        android = "{" + package.ANDROID + "}"
        for version in ("1", "0", "true", "false", "1.23", "0x10", "1e3"):
            with self.subTest(assetsVersion=version):
                manifest = installed_manifest()
                manifest["assets"]["version"] = version
                resources = ET.fromstring(package.android_metadata_strings(manifest))
                strings = {child.get("name"): child for child in resources}
                resource = strings[package.METADATA_STRINGS["assetsVersion"]]
                self.assertEqual(resource.tag, "string")
                self.assertEqual(resource.text, version)
                self.assertEqual(resource.get("formatted"), "false")
                root = ET.fromstring(package.android_manifest(manifest))
                metadata = {child.get(android + "name"): child for child in root.find("application")}
                item = metadata[package.PREFIX + "assetsVersion"]
                self.assertEqual(item.get(android + "value"),
                                 "@string/" + package.METADATA_STRINGS["assetsVersion"])
                self.assertNotIn(android + "resource", item.attrib)
                self.assertEqual(strings[package.METADATA_STRINGS["actions"]].text, "[]")
                self.assertEqual(strings[package.METADATA_STRINGS["commands"]].text, "{}")


class NativeAndAssetTests(unittest.TestCase):
    def test_native_cstring_bytes_and_mmap_use_identical_search_bounds(self):
        raw = b"prefix\0libexample.so\0unterminated"
        with tempfile.TemporaryDirectory(dir=os.environ["RUNNER_TEMP"]) as folder:
            path = Path(folder) / "native-strings.bin"
            path.write_bytes(raw)
            with path.open("rb") as stream, mmap.mmap(stream.fileno(), 0, access=mmap.ACCESS_READ) as mapped:
                for label, data in (("bytes", raw), ("mmap", mapped)):
                    with self.subTest(storage=label):
                        self.assertEqual(cstring(data, 7), "libexample.so")
                        self.assertEqual(cstring(data, 7, 21), "libexample.so")
                        with self.assertRaisesRegex(ValueError, "Unterminated native binary string"):
                            cstring(data, 7, 20)
                        with self.assertRaisesRegex(ValueError, "Unterminated native binary string"):
                            cstring(data, 21)
                        for offset in (-1, len(raw)):
                            with self.subTest(offset=offset), self.assertRaisesRegex(
                                    ValueError, "Invalid native binary string offset"):
                                cstring(data, offset)

    def test_elf_distinguishes_real_pie_properties_from_shared_objects(self):
        with tempfile.TemporaryDirectory(dir=os.environ["RUNNER_TEMP"]) as folder:
            path = Path(folder) / package.DRIVER
            for abi in package.ABIS:
                path.write_bytes(elf_fixture(abi))
                observed = package.verify_elf(path, abi, "pie")
                self.assertEqual(observed["loadAlignments"], [16384])
                with self.assertRaises(RuntimeError):
                    package.verify_elf(path, abi, "shared")
                path.write_bytes(elf_fixture(abi, pie=False))
                package.verify_elf(path, abi, "shared")
                with self.assertRaisesRegex(RuntimeError, "real executable entry"):
                    package.verify_elf(path, abi, "pie")

    def test_elf_rejects_wrong_machine_alignment_interpreter_and_dynamic_paths(self):
        cases = (
            (elf_fixture("arm64-v8a"), "header/machine"),
            (elf_fixture(alignment=4096), "16 KiB"),
            (elf_fixture(entry=0), "real executable entry"),
            (elf_fixture(interpreter=b"/lib/ld-linux-x86-64.so.2\0"), "Android interpreter"),
            (elf_fixture(textrel=True), "text relocations"),
            (elf_fixture(rpath="/data/local/tmp"), "search paths"),
            (elf_fixture(dependencies=("../libc.so",)), "relocatable basename"),
            (elf_fixture(soname="libdifferent.so"), "SONAME"),
            (elf_fixture()[:300], "segment extends"),
        )
        with tempfile.TemporaryDirectory(dir=os.environ["RUNNER_TEMP"]) as folder:
            path = Path(folder) / package.DRIVER
            for raw, reason in cases:
                path.write_bytes(raw)
                with self.subTest(reason=reason), self.assertRaisesRegex(RuntimeError, reason):
                    package.verify_elf(path, "x86_64", "pie")
            path.write_bytes(elf_fixture(rpath="$ORIGIN", dependencies=("libc.so",)))
            self.assertEqual(package.verify_elf(path, "x86_64", "pie")["dependencies"], ["libc.so"])

    def test_elf_soname_diagnostic_preserves_absent_matching_and_mismatched_acceptance(self):
        prefix = "ELF SONAME differs from its installed basename: "
        with tempfile.TemporaryDirectory(dir=os.environ["RUNNER_TEMP"]) as folder:
            for abi in package.ABIS:
                for kind in ("pie", "shared"):
                    name = package.DRIVER if kind == "pie" else "librustc_codegen_cranelift-1.98.1.so"
                    path = Path(folder) / name
                    with self.subTest(abi=abi, kind=kind):
                        for soname in (None, name):
                            raw = elf_fixture(abi, pie=kind == "pie", soname=soname)
                            path.write_bytes(raw)
                            self.assertEqual(package.verify_elf(path, abi, kind)["soname"], soname)
                            self.assertEqual(path.read_bytes(), raw)
                        raw = elf_fixture(abi, pie=kind == "pie", soname="libdifferent.so")
                        path.write_bytes(raw)
                        with self.assertRaisesRegex(RuntimeError, "SONAME") as failure:
                            package.verify_elf(path, abi, kind)
                        message = str(failure.exception)
                        self.assertTrue(message.startswith(prefix))
                        self.assertEqual(json.loads(message[len(prefix):]), {
                            "abi": abi, "kind": kind, "installedBasename": name,
                            "observedSoname": "libdifferent.so",
                        })
                        self.assertNotIn(str(Path(folder)), message)
                        self.assertEqual(path.read_bytes(), raw)

    def test_elf_soname_diagnostic_redacts_before_bounding_and_escapes_untrusted_text(self):
        prefix = "ELF SONAME differs from its installed basename: "
        token = "ghp_" + "X" * 36
        cases = (
            ("libdifferent.so\r\n::error::fixture\t\x1b[31m\u2028\u202e\"\\", False),
            ("x" * 120 + " " + token + " " + "x" * 2000, True),
            ("\U0001f642" * 700, True),
            ("password=fixture-sensitive-value", False),
        )
        with tempfile.TemporaryDirectory(dir=os.environ["RUNNER_TEMP"]) as folder:
            path = Path(folder) / ("libfixture-" + token + ".so")
            for abi in package.ABIS:
                for index, (soname, truncated) in enumerate(cases):
                    with self.subTest(abi=abi, case=index):
                        raw = elf_fixture(abi, pie=False, soname=soname)
                        path.write_bytes(raw)
                        with self.assertRaisesRegex(RuntimeError, "SONAME") as failure:
                            package.verify_elf(path, abi, "shared")
                        message = str(failure.exception)
                        self.assertTrue(message.startswith(prefix))
                        self.assertTrue(message.isascii())
                        self.assertLessEqual(len(message.encode("utf-8")), 4096)
                        self.assertFalse(any(ord(value) < 32 or ord(value) == 127 for value in message))
                        self.assertNotIn("ghp_", message)
                        self.assertNotIn("fixture-sensitive-value", message)
                        self.assertNotIn(str(Path(folder)), message)
                        details = json.loads(message[len(prefix):])
                        self.assertEqual(set(details), {"abi", "kind", "installedBasename", "observedSoname"})
                        self.assertEqual((details["abi"], details["kind"]), (abi, "shared"))
                        self.assertEqual(details["installedBasename"], "libfixture-[token redacted].so")
                        self.assertTrue(all(len(value) <= 131 for value in details.values()))
                        if truncated:
                            self.assertEqual(len(details["observedSoname"]), 131)
                            self.assertTrue(details["observedSoname"].endswith("..."))
                        if index == 0:
                            self.assertIn("\r\n::error::fixture\t", details["observedSoname"])
                            self.assertIn("\\u202e", message)
                        if index == 1:
                            self.assertIn("[token ", details["observedSoname"])
                        if index == 3:
                            self.assertEqual(details["observedSoname"], "[sensitive diagnostic line redacted]")
                        self.assertEqual(path.read_bytes(), raw)

    def test_native_inventory_requires_both_abis_and_exact_runtime_bytes(self):
        with tempfile.TemporaryDirectory(dir=os.environ["RUNNER_TEMP"]) as folder:
            stage = Path(folder)
            manifest = installed_manifest()
            runtimes = {}
            for abi in package.ABIS:
                original = []
                for name, kind, dependencies in ((package.DRIVER, "pie", ("libqfli_miri.so",)),
                                                  ("libqfli_miri.so", "shared", ("libc.so",))):
                    identity = write(stage / "jniLibs" / abi / name,
                                     elf_fixture(abi, pie=kind == "pie", dependencies=dependencies))
                    manifest["nativeFiles"].append({"file": name, "abi": abi, "kind": kind, **identity})
                    if kind == "shared":
                        original.append({"path": name, "role": "adapter", **identity})
                runtimes[abi] = {"nativeLibraries": original}
            expected = package.verify_native(stage, manifest, runtimes)
            self.assertEqual(len(expected), 4)
            changed = copy.deepcopy(manifest)
            changed["nativeFiles"] = [row for row in changed["nativeFiles"] if row["abi"] == "arm64-v8a"]
            with self.assertRaises(RuntimeError):
                package.verify_native(stage, changed, runtimes)
            changed = copy.deepcopy(runtimes)
            changed["x86_64"]["nativeLibraries"][0]["sha256"] = "0" * 64
            with self.assertRaisesRegex(RuntimeError, "Runtime bytes differ"):
                package.verify_native(stage, manifest, changed)
            write(stage / "jniLibs/arm64-v8a/libextra.so", elf_fixture("arm64-v8a", pie=False))
            with self.assertRaisesRegex(RuntimeError, "Undeclared or absent"):
                package.verify_native(stage, manifest, runtimes)

    def test_native_dependency_must_be_installed_or_public_android_system_library(self):
        with tempfile.TemporaryDirectory(dir=os.environ["RUNNER_TEMP"]) as folder:
            stage = Path(folder)
            manifest = installed_manifest()
            runtimes = {}
            for abi in package.ABIS:
                identity = write(stage / "jniLibs" / abi / package.DRIVER,
                                 elf_fixture(abi, dependencies=("libprivate-platform.so",)))
                manifest["nativeFiles"].append({"file": package.DRIVER, "abi": abi, "kind": "pie", **identity})
                runtimes[abi] = {"nativeLibraries": []}
            with self.assertRaisesRegex(RuntimeError, "Unresolved installed native dependency"):
                package.verify_native(stage, manifest, runtimes)

    def test_data_layout_matches_both_producer_inventories(self):
        with tempfile.TemporaryDirectory(dir=os.environ["RUNNER_TEMP"]) as folder:
            stage = Path(folder)
            manifest = installed_manifest()
            write(stage / "assets/qfli-toolchain/manifest.json", b"{}")
            write(stage / "assets/qfli-toolchain/capabilities.json", b"{}")
            identity = write(stage / "assets/qfli-toolchain/data/guest.bin", b"MIR fixture\n")
            row = {"path": "sysroot/lib/guest.rlib", "abi": "common",
                   "source": {"assetPath": "qfli-toolchain/data/guest.bin"}, **identity}
            manifest["assets"]["files"] = [row]
            runtimes = {abi: {"files": [{"path": row["path"], **identity}]} for abi in package.ABIS}
            self.assertEqual(len(package.verify_assets(stage, manifest, runtimes)), 3)
            for mutation in ("duplicate", "quota", "outside", "elf", "prefix"):
                changed = copy.deepcopy(manifest)
                if mutation == "duplicate":
                    changed["assets"]["files"].append(copy.deepcopy(row))
                elif mutation == "quota":
                    changed["limits"]["assetBytes"] = 0
                elif mutation == "outside":
                    changed["assets"]["files"][0]["source"]["assetPath"] = "other/guest.bin"
                elif mutation == "elf":
                    binary_identity = write(stage / "assets/qfli-toolchain/data/guest.bin", b"\x7fELFfixture")
                    changed["assets"]["files"][0].update(binary_identity)
                else:
                    changed["assets"]["files"].append({**row, "path": "sysroot/lib"})
                with self.subTest(mutation=mutation), self.assertRaises(RuntimeError):
                    package.verify_assets(stage, changed, runtimes)
                write(stage / "assets/qfli-toolchain/data/guest.bin", b"MIR fixture\n")
            write(stage / "assets/undeclared.txt", b"extra")
            with self.assertRaisesRegex(RuntimeError, "Undeclared or absent APK asset"):
                package.verify_assets(stage, manifest, runtimes)


    def test_mutually_exclusive_abi_layouts_can_share_destination_but_common_cannot(self):
        with tempfile.TemporaryDirectory(dir=os.environ["RUNNER_TEMP"]) as folder:
            stage = Path(folder)
            manifest = installed_manifest()
            write(stage / "assets/qfli-toolchain/manifest.json", b"{}")
            write(stage / "assets/qfli-toolchain/capabilities.json", b"{}")
            runtimes = {}
            for abi in package.ABIS:
                asset = f"qfli-toolchain/data/{abi}.bin"
                identity = write(stage / "assets" / asset, abi.encode("ascii"))
                row = {"path": "sysroot/lib/guest.rlib", "abi": abi, "source": {"assetPath": asset}, **identity}
                manifest["assets"]["files"].append(row)
                runtimes[abi] = {"files": [{"path": row["path"], **identity}]}
            package.verify_assets(stage, manifest, runtimes)
            manifest["assets"]["files"].append({**manifest["assets"]["files"][0], "abi": "common"})
            with self.assertRaisesRegex(RuntimeError, "Duplicate selected-layout destination"):
                package.verify_assets(stage, manifest, runtimes)


class IntegrationBoundaryTests(unittest.TestCase):
    def test_runtime_payload_verifier_is_reused_for_both_exact_selected_targets(self):
        with tempfile.TemporaryDirectory(dir=os.environ["RUNNER_TEMP"]) as folder:
            stage = Path(folder)
            selection = {"inputCompatibility": {"method": "exact_git_objects",
                         "objects": {name: "a" * 40 for name in package.RUNTIME_INPUTS}},
                         "artifacts": [{"name": "native-runtime-" + key} for key in package.ABIS.values()]}
            write_json(stage / "native-runtime-source.json", selection)
            for key in package.ABIS.values():
                write(stage / "native-runtime" / key / "fixture.txt", b"verified elsewhere")
            with patch.object(package, "git_value", return_value="a" * 40), \
                    patch.object(package, "validate_runtime_selection_source") as binding, \
                    patch.object(package, "verify_runtime_payload", return_value={"fixture": True}) as verifier:
                observed, manifests = package.verify_runtime_inputs(stage)
                self.assertEqual(observed, selection)
                binding.assert_called_once_with(selection)
                self.assertEqual(list(manifests), list(package.ABIS))
                self.assertEqual([call.args[1] for call in verifier.call_args_list], list(package.ABIS.values()))
                write(stage / "native-runtime/undeclared.txt", b"extra")
                with self.assertRaisesRegex(RuntimeError, "Undeclared native runtime payload root"):
                    package.verify_runtime_inputs(stage)

    def test_core_check_calls_delivered_cli_without_regenerating_or_tokens(self):
        with tempfile.TemporaryDirectory(dir=os.environ["RUNNER_TEMP"]) as folder:
            root = Path(folder)
            core, stage, dart = root / "core", root / "stage", root / "dart"
            write(core / "tool/interop/canonicalize_capabilities.dart", b"// fixture, not executed\n")
            write_json(core / ".dart_tool/package_config.json", {
                "configVersion": 2, "packages": [{"name": "qfli_studio_core", "rootUri": "../", "packageUri": "lib/"}],
            })
            write(dart, b"fixture executable, not invoked")
            write(stage / "capabilities.sha256", b"a" * 64)
            with patch.dict(os.environ, {"APPROVED_CORE_SHA": "b" * 40, "CORE_REF": "b" * 40,
                                        "GH_TOKEN": "fixture", "GITHUB_TOKEN": "fixture"}), \
                    patch.object(package, "git_value", side_effect=["b" * 40, ""]), \
                    patch.object(package.subprocess, "run") as run:
                package.verify_core_capabilities(stage, core, dart, "a" * 64)
                command = run.call_args.args[0]
                self.assertEqual(command[:3], [str(dart), "--packages=" + str(core / ".dart_tool/package_config.json"),
                                               str(core / "tool/interop/canonicalize_capabilities.dart")])
                self.assertIn("--check", command)
                self.assertEqual(command[command.index("--input") + 1], str(package.ROOT / "toolchain/capabilities.json"))
                self.assertEqual(command[command.index("--digest-output") + 1], str(stage / "capabilities.sha256"))
                self.assertNotIn("GH_TOKEN", run.call_args.kwargs["env"])
                self.assertNotIn("GITHUB_TOKEN", run.call_args.kwargs["env"])
                self.assertTrue(run.call_args.kwargs["check"])

    def test_core_missing_generator_and_digest_drift_never_call_dart(self):
        with tempfile.TemporaryDirectory(dir=os.environ["RUNNER_TEMP"]) as folder:
            root = Path(folder)
            core, stage, dart = root / "core", root / "stage", root / "dart"
            core.mkdir()
            write(dart, b"fixture")
            with patch.dict(os.environ, {"APPROVED_CORE_SHA": "b" * 40, "CORE_REF": "b" * 40}), \
                    patch.object(package, "git_value", return_value="b" * 40), \
                    patch.object(package.subprocess, "run") as run:
                with self.assertRaisesRegex(RuntimeError, "does not provide the capability generator"):
                    package.verify_core_capabilities(stage, core, dart, "a" * 64)
                run.assert_not_called()
            write(core / "tool/interop/canonicalize_capabilities.dart", b"fixture")
            write_json(core / ".dart_tool/package_config.json", {
                "configVersion": 2, "packages": [{"name": "qfli_studio_core", "rootUri": "../", "packageUri": "lib/"}],
            })
            write(stage / "capabilities.sha256", b"a" * 64 + b"\n")
            with patch.dict(os.environ, {"APPROVED_CORE_SHA": "b" * 40, "CORE_REF": "b" * 40}), \
                    patch.object(package, "git_value", side_effect=["b" * 40, ""]), \
                    patch.object(package.subprocess, "run") as run:
                with self.assertRaisesRegex(RuntimeError, "without LF"):
                    package.verify_core_capabilities(stage, core, dart, "a" * 64)
                run.assert_not_called()

    def test_undelivered_native_verifier_is_not_replaced_by_a_stub(self):
        with tempfile.TemporaryDirectory(dir=os.environ["RUNNER_TEMP"]) as folder:
            root = Path(folder)
            stage = root / "stage"
            write_json(stage / "native-driver-build.json", {"fixture": "not a valid receipt"})
            with patch.object(package, "ROOT", root):
                with self.assertRaisesRegex(RuntimeError, "verifier has not been delivered"):
                    package.verify_driver_receipt(stage, {})

    def test_native_receipt_uses_one_owner_callable_and_propagates_failures(self):
        with tempfile.TemporaryDirectory(dir=os.environ["RUNNER_TEMP"]) as folder:
            root = Path(folder)
            stage = root / "stage"
            # This test only checks the import/call seam. It never accepts a real
            # driver through a mocked verifier and never calls prepare/Gradle.
            receipt = {"fixture": "opaque return-value identity, not the owner schema"}
            write_json(stage / "native-driver-build.json", receipt)
            write(root / "scripts/toolchain_driver_build.py", b"# not executed by this mock\n")
            selection = {"fixture": "selection"}
            module = SimpleNamespace(verify_driver_build=lambda *args, **kwargs: receipt)
            spec = SimpleNamespace(name="_qfli_toolchain_driver_build", loader=SimpleNamespace(exec_module=lambda value: None))
            with patch.object(package, "ROOT", root), \
                    patch.object(package.importlib.util, "spec_from_file_location", return_value=spec), \
                    patch.object(package.importlib.util, "module_from_spec", return_value=module):
                self.assertEqual(package.verify_driver_receipt(stage, selection), receipt)
                with patch.object(module, "verify_driver_build", side_effect=RuntimeError("owner rejected bytes")) as verify:
                    with self.assertRaisesRegex(RuntimeError, "owner rejected bytes"):
                        package.verify_driver_receipt(stage, selection)
                    verify.assert_called_once_with(stage, selection, root=root)

    def test_native_build_projection_binds_compiled_limits_and_both_driver_rows(self):
        manifest = installed_manifest()
        receipt = {"contractSha": package.CONTRACT_SHA,
                   "toolchain": {"compiledLimits": copy.deepcopy(manifest["limits"])}, "abis": {}}
        for abi in package.ABIS:
            manifest["nativeFiles"].append({"file": package.DRIVER, "abi": abi, "kind": "pie",
                                            "size": 42, "sha256": "a" * 64})
            receipt["abis"][abi] = {"driver": {"path": f"jniLibs/{abi}/{package.DRIVER}",
                                                       "size": 42, "sha256": "a" * 64}}
        package.verify_driver_projection(manifest, receipt)
        for mutation in ("contract", "limits", "driver"):
            changed = copy.deepcopy(receipt)
            if mutation == "contract":
                changed["contractSha"] = "0" * 40
            elif mutation == "limits":
                changed["toolchain"]["compiledLimits"]["stdinBytes"] -= 1
            else:
                changed["abis"]["x86_64"]["driver"]["sha256"] = "0" * 64
            with self.subTest(mutation=mutation), self.assertRaises(RuntimeError):
                package.verify_driver_projection(manifest, changed)

    def test_prepare_rejects_missing_verifier_before_output_and_preserves_existing_output(self):
        with tempfile.TemporaryDirectory(dir=os.environ["RUNNER_TEMP"]) as folder:
            root = Path(folder).resolve()
            stage = root / "stage"
            output = root / "android/toolchain/build/generated/verified-toolchain"
            baseline = installed_manifest()
            manifest_identity = write_json(stage / "assets/qfli-toolchain/manifest.json", baseline)
            capabilities_identity = write_json(stage / "assets/qfli-toolchain/capabilities.json", unavailable())
            write_json(stage / "native-runtime-source.json", {"fixture": "selection"})
            write_json(stage / "native-driver-build.json", {"fixture": "not yet validated"})
            write(stage / "capabilities.sha256", capabilities_identity["sha256"].encode("ascii"))
            write(stage / "jniLibs/arm64-v8a/fixture.so", b"not used")
            write(stage / "native-runtime/android-arm64/fixture.txt", b"not used")
            write(output / "preserved.txt", b"previous complete generation")
            with patch.object(package, "ROOT", root), \
                    patch.object(package, "verify_manifest", return_value=(baseline, unavailable())), \
                    patch.object(package, "verify_core_capabilities"), \
                    patch.object(package, "verify_runtime_inputs", return_value=({}, {})), \
                    patch.object(package, "verify_native") as native:
                with self.assertRaisesRegex(RuntimeError, "verifier has not been delivered"):
                    package.prepare(stage, output, manifest_identity["sha256"], capabilities_identity["sha256"],
                                    root / "core", root / "dart")
                native.assert_not_called()
            self.assertEqual((output / "preserved.txt").read_bytes(), b"previous complete generation")
            self.assertEqual(set(output.parent.iterdir()), {output})

    def test_prepare_copies_exact_bytes_and_replaces_only_complete_owned_generation(self):
        with tempfile.TemporaryDirectory(dir=os.environ["RUNNER_TEMP"]) as folder:
            root = Path(folder).resolve()
            stage = root / "stage"
            output = root / "android/toolchain/build/generated/verified-toolchain"
            manifest = installed_manifest()
            identities = {
                "assets/qfli-toolchain/manifest.json": write_json(stage / "assets/qfli-toolchain/manifest.json", manifest),
                "assets/qfli-toolchain/capabilities.json": write_json(stage / "assets/qfli-toolchain/capabilities.json", unavailable()),
                "assets/qfli-toolchain/data/mir.bin": write(stage / "assets/qfli-toolchain/data/mir.bin", b"\x00\xffMIR\r\n"),
                "jniLibs/arm64-v8a/fixture.so": write(stage / "jniLibs/arm64-v8a/fixture.so", b"raw fixture only"),
            }
            selection = {"runId": "7", "runAttempt": "2", "sourceCommit": "c" * 40}
            write_json(stage / "native-runtime-source.json", selection)
            write_json(stage / "native-driver-build.json", {"fixture": "opaque to this boundary test"})
            write(stage / "capabilities.sha256", identities["assets/qfli-toolchain/capabilities.json"]["sha256"].encode("ascii"))
            write(stage / "native-runtime/android-arm64/fixture.txt", b"original inputs remain in stage")
            write(output / "stale.bin", b"previous generation")
            copies = {name: (row["size"], row["sha256"]) for name, row in identities.items()}
            # Dependencies are mocked only to exercise exact copy/atomic publish.
            # This fixture is not an APK, a driver receipt or runtime acceptance.
            with patch.object(package, "ROOT", root), patch.dict(os.environ, {"CORE_REF": "b" * 40}), \
                    patch.object(package, "verify_manifest", return_value=(manifest, unavailable())), \
                    patch.object(package, "verify_core_capabilities"), \
                    patch.object(package, "verify_runtime_inputs", return_value=(selection, {})), \
                    patch.object(package, "verify_driver_receipt", return_value={}), \
                    patch.object(package, "verify_driver_projection"), \
                    patch.object(package, "verify_native", return_value=copies), \
                    patch.object(package, "verify_assets", return_value={}), \
                    patch.object(package, "pubspec_version", return_value=("1.2.3", 1)):
                report = package.prepare(stage, output, identities["assets/qfli-toolchain/manifest.json"]["sha256"],
                                         identities["assets/qfli-toolchain/capabilities.json"]["sha256"],
                                         root / "core", root / "dart")
            for relative in identities:
                self.assertEqual((output / relative).read_bytes(), (stage / relative).read_bytes())
            resources = ET.parse(output / "res/values/qfli_toolchain_metadata.xml").getroot()
            strings = {"@string/" + child.get("name"): child.text for child in resources}
            android = "{" + package.ANDROID + "}"
            app = ET.parse(output / "AndroidManifest.xml").getroot().find("application")
            values = {child.get(android + "name"): strings[child.get(android + "value")] for child in app}
            self.assertEqual(values[package.PREFIX + "assetsVersion"], manifest["assets"]["version"])
            self.assertEqual(values[package.PREFIX + "actions"], "[]")
            self.assertEqual(values[package.PREFIX + "commands"], "{}")
            self.assertFalse((output / "stale.bin").exists())
            self.assertEqual(len(list(output.parent.glob("toolchain-previous-*/verified-toolchain/stale.bin"))), 1)
            self.assertFalse(report["runtimeExecuted"])
            self.assertFalse(report["deviceExecuted"])
            self.assertEqual(report["status"], "package_inputs_verified_not_device_accepted")
            self.assertEqual(report["nativeProducer"], selection)
            self.assertEqual(report["nativeRuntimeSourceSha256"], package.sha256(stage / "native-runtime-source.json"))
            self.assertEqual(report["nativeDriverBuildSha256"], package.sha256(stage / "native-driver-build.json"))

    def test_local_prepare_refuses_before_io_or_subprocess(self):
        with patch.dict(os.environ, {}, clear=True), \
                patch.object(package, "regular_tree") as inventory, \
                patch.object(package.subprocess, "run") as run:
            with self.assertRaisesRegex(RuntimeError, "GitHub-hosted runner"):
                package.prepare(Path("relative"), Path("relative"), "a" * 64, "b" * 64, Path("core"), Path("dart"))
            inventory.assert_not_called()
            run.assert_not_called()

    def test_gradle_is_independent_pinned_dual_abi_and_passes_all_helper_inputs(self):
        module = Path(package.__file__).parent
        settings = (module / "settings.gradle.kts").read_text(encoding="utf-8")
        gradle = (module / "build.gradle.kts").read_text(encoding="utf-8")
        self.assertIn('id("com.android.application") version "8.11.1"', settings)
        self.assertLess(settings.index('System.getenv("GITHUB_ACTIONS")'), settings.index("repositories {"))
        self.assertNotIn("includeBuild", settings)
        self.assertNotIn('include(":app")', settings)
        self.assertNotIn("dev.flutter", settings + gradle)
        for expected in ('applicationId = "' + package.PACKAGE + '"', 'minSdk = 29',
                         'ndkVersion = "27.0.12077973"', 'listOf("arm64-v8a", "x86_64")',
                         'useLegacyPackaging = true', 'keepDebugSymbols += "**/*.so"',
                         'signingConfig = null', 'outputs.upToDateWhen { false }', 'outputs.doNotCacheIf',
                         'res.setSrcDirs(listOf(verifiedDirectory.map { it.dir("res") }))'):
            self.assertIn(expected, gradle)
        for name in ("input-dir", "output-dir", "manifest-sha256", "capabilities-sha256", "core-dir", "dart"):
            self.assertIn('"--' + name + '"', gradle)


if __name__ == "__main__":
    package.require_hosted_runner()
    unittest.main()
