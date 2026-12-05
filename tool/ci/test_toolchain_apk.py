"""Portable static-verifier regressions; execute only on GitHub-hosted runners.

Dump fixtures follow the immutable AOSP Android 16 printer/linker source forms,
not a captured Build Tools 36.0.0 run. ZIP/native/AXML bytes are structural test
inputs, never real candidate, signing, device, provenance or availability proof.
All subprocesses/selectors/Git queries are mocked on every host, including Linux.
"""

from contextlib import ExitStack, contextmanager
import copy
import hashlib
import inspect
import io
import json
import os
from pathlib import Path
import stat
import struct
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock
import warnings
import zipfile

import toolchain_apk as audit


# android-16.0.0_r1: Debug.cpp/ResourceValues.cpp/ManifestFixer.cpp/
# XmlReferenceLinker.cpp. These are source-derived typed AAPT2 forms; they are
# intentionally not the old aapt '(type 0x12)0xffffffff' dump syntax.
XMLTREE = '''N: android=http://schemas.android.com/apk/res/android
  E: manifest (line=2)
    A: http://schemas.android.com/apk/res/android:versionCode(0x0101021b)=41
    A: http://schemas.android.com/apk/res/android:versionName(0x0101021c)="1.2.3"
    A: http://schemas.android.com/apk/res/android:compileSdkVersion(0x01010572)=36
    A: http://schemas.android.com/apk/res/android:compileSdkVersionCodename(0x01010573)="16"
    A: package="com.azurekiln.qfli.rust.toolchain"
    A: platformBuildVersionCode=36
    A: platformBuildVersionName=16
      E: uses-sdk (line=0)
        A: http://schemas.android.com/apk/res/android:minSdkVersion(0x0101020c)=29
        A: http://schemas.android.com/apk/res/android:targetSdkVersion(0x01010270)=36
      E: application (line=3)
        A: http://schemas.android.com/apk/res/android:label(0x01010001)="QFLI Rust Toolchain"
        A: http://schemas.android.com/apk/res/android:hasCode(0x0101000c)=false
        A: http://schemas.android.com/apk/res/android:allowBackup(0x01010280)=false
        A: http://schemas.android.com/apk/res/android:extractNativeLibs(0x010104ea)=true
          E: meta-data (line=4)
            A: http://schemas.android.com/apk/res/android:name(0x01010003)="com.azurekiln.qfli.toolchain.protocol"
            A: http://schemas.android.com/apk/res/android:value(0x01010024)=@0x7f010005
          E: meta-data (line=5)
            A: http://schemas.android.com/apk/res/android:name(0x01010003)="com.azurekiln.qfli.toolchain.language"
            A: http://schemas.android.com/apk/res/android:value(0x01010024)=@0x7f010003
          E: meta-data (line=6)
            A: http://schemas.android.com/apk/res/android:name(0x01010003)="com.azurekiln.qfli.toolchain.version"
            A: http://schemas.android.com/apk/res/android:value(0x01010024)=@0x7f010006
          E: meta-data (line=7)
            A: http://schemas.android.com/apk/res/android:name(0x01010003)="com.azurekiln.qfli.toolchain.actions"
            A: http://schemas.android.com/apk/res/android:value(0x01010024)=@0x7f010000
          E: meta-data (line=8)
            A: http://schemas.android.com/apk/res/android:name(0x01010003)="com.azurekiln.qfli.toolchain.commands"
            A: http://schemas.android.com/apk/res/android:value(0x01010024)=@0x7f010002
          E: meta-data (line=9)
            A: http://schemas.android.com/apk/res/android:name(0x01010003)="com.azurekiln.qfli.toolchain.assetsVersion"
            A: http://schemas.android.com/apk/res/android:value(0x01010024)=@0x7f010001
          E: meta-data (line=10)
            A: http://schemas.android.com/apk/res/android:name(0x01010003)="com.azurekiln.qfli.toolchain.manifest"
            A: http://schemas.android.com/apk/res/android:value(0x01010024)=@0x7f010004
'''
RESOURCES = '''Binary APK
Package name=com.azurekiln.qfli.rust.toolchain id=7f
  type string id=01 entryCount=7
    resource 0x7f010000 string/qfli_toolchain_metadata_actions
      () "[]"
    resource 0x7f010001 string/qfli_toolchain_metadata_assets_version
      () "miri-1"
    resource 0x7f010002 string/qfli_toolchain_metadata_commands
      () "{}"
    resource 0x7f010003 string/qfli_toolchain_metadata_language
      () "rust"
    resource 0x7f010004 string/qfli_toolchain_metadata_manifest
      () "qfli-toolchain/manifest.json"
    resource 0x7f010005 string/qfli_toolchain_metadata_protocol
      () "qfli-toolchain/1"
    resource 0x7f010006 string/qfli_toolchain_metadata_version
      () "1.2.3"
'''
BADGING = '''package: name='com.azurekiln.qfli.rust.toolchain' versionCode='41' versionName='1.2.3' platformBuildVersionName='16' platformBuildVersionCode='36' compileSdkVersion='36' compileSdkVersionCodename='16'
sdkVersion:'29'
targetSdkVersion:'36'
application-label:'QFLI Rust Toolchain'
native-code: 'arm64-v8a' 'x86_64'
'''
PROJECTION = {"protocol": "qfli-toolchain/1", "language": "rust", "version": "1.2.3",
              "actions": "[]", "commands": "{}", "assetsVersion": "miri-1",
              "manifest": "qfli-toolchain/manifest.json"}
MODULE = SimpleNamespace(PREFIX="com.azurekiln.qfli.toolchain.")
VERSION = {"version": "1.2.3", "versionCode": 41}
FLAGS = ("runtimeExecuted", "deviceExecuted", "nextUidExecuted",
         "packageManagerStringTypesVerified", "availability")


def setUpModule():
    audit.require_hosted_runner()


def byte_identity(payload):
    return {"size": len(payload), "sha256": hashlib.sha256(payload).hexdigest()}


def write(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(payload)
    return byte_identity(payload)


def write_json(path, document):
    return write(path, (json.dumps(document, ensure_ascii=False) + "\n").encode("utf-8"))


class HostedFixture(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(dir=os.environ["RUNNER_TEMP"])
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name).resolve()


class AaptSourceFormTests(unittest.TestCase):
    def references(self, text=XMLTREE):
        return audit.validate_manifest_xmltree(text, VERSION, {}, MODULE)

    def test_numeric_platform_name_and_string_android_codename_are_distinct(self):
        refs = self.references()
        self.assertEqual(len(refs), 7)
        result = audit.validate_resource_table(RESOURCES, refs, PROJECTION)
        self.assertEqual(result["stringResourceTableEntries"], 7)
        self.assertIs(result["compiledStringValuesVerified"], True)
        self.assertEqual(result["values"], PROJECTION)
        audit.validate_badging(BADGING, VERSION)

    def test_platform_name_accepts_only_exact_numeric_or_quoted_16(self):
        for value in ('16', '16 (Raw: "16")', '"16"', '"16" (Raw: "16")'):
            with self.subTest(value=value):
                self.references(XMLTREE.replace('platformBuildVersionName=16', 'platformBuildVersionName=' + value))
        for value in ('15', '"15"', 'true', '@0x7f010000', '16garbage'):
            with self.subTest(value=value), self.assertRaises(audit.ApkVerificationError):
                self.references(XMLTREE.replace('platformBuildVersionName=16', 'platformBuildVersionName=' + value))

    def test_android_codename_and_booleans_cannot_be_scalar_or_string_coercions(self):
        cases = (
            ('compileSdkVersionCodename(0x01010573)="16"', 'compileSdkVersionCodename(0x01010573)=16'),
            ('allowBackup(0x01010280)=false', 'allowBackup(0x01010280)="false"'),
            ('hasCode(0x0101000c)=false', 'hasCode(0x0101000c)=true'),
            ('extractNativeLibs(0x010104ea)=true', 'extractNativeLibs(0x010104ea)=false'),
            ('extractNativeLibs(0x010104ea)=true', 'extractNativeLibs(0x010104ea)=(type 0x12)0xffffffff'),
            ('versionCode(0x0101021b)=41', 'versionCode(0x0101021b)="41"'),
        )
        for before, after in cases:
            with self.subTest(after=after), self.assertRaises(audit.ApkVerificationError):
                self.references(XMLTREE.replace(before, after))

    def test_permissions_components_extra_attributes_and_metadata_aliases_reject(self):
        cases = (
            XMLTREE + '      E: uses-permission (line=11)\n',
            XMLTREE + '          E: activity (line=11)\n',
            XMLTREE.replace('    A: package=', '    A: unknown=1\n    A: package='),
            XMLTREE.replace(':value(0x01010024)=', ':resource(0x01010025)='),
            XMLTREE.replace('=@0x7f010005', '="1"'),
            XMLTREE.replace('=@0x7f010005', '=@0x7f010003'),
            XMLTREE.replace('toolchain.protocol"', 'toolchain.language"'),
            XMLTREE + '  E: manifest (line=12)\n',
            XMLTREE + 'unparsed text\n',
        )
        for text in cases:
            with self.subTest(text=text[-150:]), self.assertRaises(audit.ApkVerificationError):
                self.references(text)

    def test_resource_table_requires_exact_default_strings_not_primitives_or_aliases(self):
        refs = self.references()
        for replacement in ('1', 'true', '1.23', '@0x7f010003', '(string) "[]"', '"wrong"'):
            with self.subTest(replacement=replacement), self.assertRaises(audit.ApkVerificationError):
                audit.validate_resource_table(RESOURCES.replace('() "[]"', '() ' + replacement), refs, PROJECTION)
        cases = (RESOURCES.replace('() "[]"', '(en) "[]"'),
                 RESOURCES.replace('() "[]"', '() "[]"\n      (en) "[]"'),
                 RESOURCES.replace('string/qfli_toolchain_metadata_actions', 'integer/qfli_toolchain_metadata_actions'),
                 RESOURCES.replace('entryCount=7', 'entryCount=8'),
                 RESOURCES.replace('resource 0x7f010005', 'resource 0x7f010003'),
                 RESOURCES.replace('Package name=' + audit.PACKAGE, 'Package name=other.package'),
                 RESOURCES + '  type integer id=02 entryCount=1\n')
        for text in cases:
            with self.subTest(text=text[-100:]), self.assertRaises(audit.ApkVerificationError):
                audit.validate_resource_table(text, refs, PROJECTION)

    def test_badging_binds_package_version_sdk_and_both_abis(self):
        for before, after in ((audit.PACKAGE, 'other.package'), ("versionCode='41'", "versionCode='42'"),
                              ("sdkVersion:'29'", "sdkVersion:'28'"), ("targetSdkVersion:'36'", "targetSdkVersion:'35'"),
                              (" 'x86_64'", ""), (" 'x86_64'", " 'x86_64' 'x86'")):
            with self.subTest(after=after), self.assertRaises(audit.ApkVerificationError):
                audit.validate_badging(BADGING.replace(before, after), VERSION)
        with self.assertRaises(audit.ApkVerificationError):
            audit.validate_badging(BADGING + BADGING, VERSION)


def archive_inputs():
    payloads = {"assets/qfli-toolchain/manifest.json": b"fixture manifest\n",
                "assets/qfli-toolchain/capabilities.json": b"fixture unavailable profile\n"}
    native = []
    for abi in ("arm64-v8a", "x86_64"):
        for name, kind in (("libqfli_toolchain.so", "pie"), ("libqfli_miri.so", "shared")):
            path = "lib/" + abi + "/" + name
            payloads[path] = ("structural fixture, not executable: " + abi + kind).encode("ascii")
            native.append({"path": path, "abi": abi, "kind": kind, **byte_identity(payloads[path])})
    expected = {"assets": [{"path": name, **byte_identity(value)} for name, value in sorted(payloads.items())
                           if name.startswith("assets/")], "nativeFiles": sorted(native, key=lambda row: row["path"])}
    payloads.update({"AndroidManifest.xml": b"AXML structural fixture", "resources.arsc": b"ARSC structural fixture",
                     "META-INF/com/android/build/gradle/app-metadata.properties": b"androidGradlePluginVersion=8.11.1\n",
                     audit.AGP_VCS_PATH: b"generate_error_reason: NO_SUPPORTED_VCS_FOUND\n"})
    return payloads, expected


def write_archive(path, payloads):
    rows = payloads.items() if isinstance(payloads, dict) else payloads
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)  # Deliberate duplicate-member negative fixture.
        with zipfile.ZipFile(path, "w") as bundle:
            for name, payload in rows:
                info = zipfile.ZipInfo(name)
                info.create_system = 3
                info.external_attr = (stat.S_IFREG | 0o644) << 16
                bundle.writestr(info, payload)


class ArchiveTests(HostedFixture):
    def test_exact_standalone_agp_metadata_and_closed_inventory(self):
        payloads, expected = archive_inputs()
        self.assertEqual(byte_identity(payloads[audit.AGP_VCS_PATH]), {
            "size": 46, "sha256": "38d377afa76b6364e5bf551cf4ffec1a881a46102a0047f523fbf148e0df6928"})
        path = self.base / "candidate.apk"
        write_archive(path, payloads)
        result = audit.validate_archive(path, self.base, expected, MODULE)
        self.assertEqual(result, {"archiveFiles": len(payloads), "assetFiles": 2,
                                  "nativeFiles": 4, "abis": ["arm64-v8a", "x86_64"]})

    def test_vcs_metadata_is_required_and_only_exact_lf_bytes_are_allowed(self):
        payloads, expected = archive_inputs()
        original = payloads[audit.AGP_VCS_PATH]
        for value in (None, b"", original.rstrip(b"\n"), original.replace(b"\n", b"\r\n"),
                      original + b"# extra\n", original.replace(b"NO_SUPPORTED", b"NO_VALID_GIT"), b"\xef\xbb\xbf" + original):
            with self.subTest(value=value):
                changed = dict(payloads)
                if value is None:
                    changed.pop(audit.AGP_VCS_PATH)
                else:
                    changed[audit.AGP_VCS_PATH] = value
                path = self.base / "candidate.apk"
                write_archive(path, changed)
                with self.assertRaises(RuntimeError):
                    audit.validate_archive(path, self.base, expected, MODULE)

    def test_no_broad_meta_inf_dex_flutter_or_additional_abi_allowlist(self):
        payloads, expected = archive_inputs()
        for name in ("META-INF/other.textproto", "META-INF/CERT.RSA", "META-INF/MANIFEST.MF", "classes.dex",
                     "assets/flutter_assets/data", "lib/x86/libqfli_toolchain.so", "res/extra.bin"):
            with self.subTest(name=name):
                path = self.base / "candidate.apk"
                write_archive(path, {**payloads, name: b"undeclared"})
                with self.assertRaisesRegex(RuntimeError, "inventory"):
                    audit.validate_archive(path, self.base, expected, MODULE)

    def test_assets_and_native_members_must_match_original_byte_hashes(self):
        payloads, expected = archive_inputs()
        for name in (expected["assets"][0]["path"], expected["nativeFiles"][0]["path"]):
            with self.subTest(name=name):
                changed = dict(payloads)
                changed[name] = b"X" * len(changed[name])
                path = self.base / "candidate.apk"
                write_archive(path, changed)
                with self.assertRaisesRegex(RuntimeError, "bytes differ|member differs"):
                    audit.validate_archive(path, self.base, expected, MODULE)

    def test_archive_duplicate_case_collision_and_unsafe_names_reject(self):
        payloads, expected = archive_inputs()
        for name in ("../escape", "/absolute", "a\\b", "a//b", "AndroidManifest.xml", "androidmanifest.xml"):
            with self.subTest(name=name):
                path = self.base / "candidate.apk"
                write_archive(path, [*payloads.items(), (name, b"extra")])
                with self.assertRaises(RuntimeError):
                    audit.validate_archive(path, self.base, expected, MODULE)

    def test_trailing_preamble_and_local_central_disagreement_reject(self):
        payloads, expected = archive_inputs()
        path = self.base / "candidate.apk"
        write_archive(path, payloads)
        original = path.read_bytes()
        bad_local = bytearray(original)
        bad_local[30] ^= 1
        for changed in (original + b"trailing", b"preamble" + original, bytes(bad_local)):
            with self.subTest(size=len(changed)):
                path.write_bytes(changed)
                with self.assertRaises(RuntimeError):
                    audit.validate_archive(path, self.base, expected, MODULE)

    def test_signing_block_and_unsigned_opaque_gap_reject(self):
        payloads, expected = archive_inputs()
        path = self.base / "candidate.apk"
        write_archive(path, payloads)
        original = path.read_bytes()
        eocd = original.rfind(b"PK\x05\x06")
        central = struct.unpack_from("<I", original, eocd + 16)[0]
        for gap in (b"opaque", struct.pack("<QQ", 24, 24) + b"APK Sig Block 42"):
            with self.subTest(gap=gap):
                changed = bytearray(original[:central] + gap + original[central:])
                struct.pack_into("<I", changed, eocd + len(gap) + 16, central + len(gap))
                path.write_bytes(changed)
                with self.assertRaisesRegex(RuntimeError, "opaque|Signing Block"):
                    audit.validate_archive(path, self.base, expected, MODULE)

    def test_member_and_expanded_bounds_are_enforced_without_large_fixtures(self):
        payloads, expected = archive_inputs()
        path = self.base / "candidate.apk"
        write_archive(path, payloads)
        for name in ("MAX_APK_MEMBERS", "MAX_APK_EXPANDED_BYTES", "MAX_APK_METADATA_BYTES"):
            with self.subTest(name=name), mock.patch.object(audit, name, 1), self.assertRaises(RuntimeError):
                audit.validate_archive(path, self.base, expected, MODULE)


class FixturePipe:
    def __init__(self, fd, payload):
        self.fd = fd
        self.bytes = io.BytesIO(payload)
        self.closed = False

    def close(self):
        self.closed = True


class FixtureSelector:
    """A deterministic two-stream fixture; no real descriptors or processes."""
    def __init__(self):
        self.active = {}

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def register(self, pipe, events, data):
        self.active[pipe.fd] = SimpleNamespace(fileobj=pipe, fd=pipe.fd, data=data)

    def unregister(self, pipe):
        self.active.pop(pipe.fd)

    def get_map(self):
        return self.active

    def select(self, timeout):
        return [(key, 1) for key in list(self.active.values())]


class CaptureTests(HostedFixture):
    @contextmanager
    def process(self, stdout=b"", stderr=b"", *, returncode=0):
        pipes = {101: FixturePipe(101, stdout), 102: FixturePipe(102, stderr)}
        process = SimpleNamespace(stdout=pipes[101], stderr=pipes[102], pid=12345,
                                  wait=mock.Mock(return_value=returncode))
        with ExitStack() as stack:
            stack.enter_context(mock.patch.object(audit.sys, "platform", "linux"))
            spawn = stack.enter_context(mock.patch.object(audit.subprocess, "Popen", return_value=process))
            stack.enter_context(mock.patch.object(audit.selectors, "DefaultSelector", FixtureSelector))
            stack.enter_context(mock.patch.object(audit.os, "read", side_effect=lambda fd, size: pipes[fd].bytes.read(size)))
            kill = stack.enter_context(mock.patch.object(audit.os, "killpg", create=True))
            stack.enter_context(mock.patch.object(audit.signal, "SIGKILL", 9, create=True))
            yield SimpleNamespace(process=process, spawn=spawn, kill=kill, pipes=pipes)

    def capture(self, name="capture.log", timeout=120):
        return audit.capture_tool(["/prepared/aapt2", "dump", "resources", "/candidate.apk"],
                                  self.base / name, cwd=self.base, timeout=timeout)

    def test_original_strict_utf8_stdout_is_not_redacted_or_merged_with_stderr(self):
        raw = b'A: token="original-secret"\nhttps://example.test/?raw=unchanged\n'
        with self.process(raw, b"Authorization: Bearer stderr-secret\n") as fake:
            self.assertEqual(self.capture(), raw.decode("utf-8"))
            fake.kill.assert_not_called()
            self.assertTrue(all(pipe.closed for pipe in fake.pipes.values()))
            _, options = fake.spawn.call_args
            self.assertEqual(options["stdin"], subprocess.DEVNULL)
            self.assertEqual(options["env"]["LC_ALL"], "C")
            self.assertEqual(options["env"]["LANG"], "C")
            self.assertIs(options["start_new_session"], True)
            self.assertNotIn("shell", options)
        log = (self.base / "capture.log").read_text(encoding="utf-8")
        self.assertNotIn("original-secret", log)
        self.assertNotIn("stderr-secret", log)
        self.assertNotIn("raw=unchanged", log)
        self.assertIn("redacted", log)

    def test_invalid_original_utf8_rejects_instead_of_decoding_replacement_text(self):
        with self.process(b"\xff"), self.assertRaisesRegex(audit.ApkVerificationError, "strict UTF-8"):
            self.capture()
        self.assertTrue((self.base / "capture.log").is_file())

    def test_exact_bound_is_complete_but_overflow_in_either_stream_rejects(self):
        with mock.patch.object(audit, "MAX_TOOL_STREAM_BYTES", 64):
            with self.process(b"x" * 64):
                self.assertEqual(self.capture("exact.log"), "x" * 64)
            for name in ("stdout", "stderr"):
                values = {name: b"x" * 65}
                with self.subTest(name=name), self.process(**values) as fake:
                    with self.assertRaisesRegex(audit.ApkVerificationError, "capture limit"):
                        self.capture(name + ".log")
                    fake.kill.assert_called_once_with(12345, 9)
                    self.assertTrue(all(pipe.closed for pipe in fake.pipes.values()))
                self.assertIn("partial diagnostic omitted", (self.base / (name + ".log")).read_text(encoding="utf-8"))

    def test_nonzero_exit_cannot_return_parseable_stdout(self):
        with self.process(RESOURCES.encode("utf-8"), b"token=hidden\n", returncode=2):
            with self.assertRaisesRegex(audit.ApkVerificationError, "failed \\(2\\)"):
                self.capture()
        self.assertNotIn("hidden", (self.base / "capture.log").read_text(encoding="utf-8"))

    def test_complete_and_unclosed_private_key_diagnostics_are_redacted(self):
        for index, suffix in enumerate((b"\n-----END PRIVATE KEY-----\n", b"")):
            with self.subTest(suffix=suffix), self.process(b"valid stdout\n", b"-----BEGIN PRIVATE KEY-----\nsecret-key-bytes" + suffix):
                self.assertEqual(self.capture(str(index) + ".log"), "valid stdout\n")
            log = (self.base / (str(index) + ".log")).read_text(encoding="utf-8")
            self.assertNotIn("secret-key-bytes", log)
            self.assertIn("private key redacted", log)

    def test_deadline_or_wait_timeout_kills_group_and_rejects_partial_dump(self):
        with self.process(RESOURCES.encode("utf-8")) as fake:
            with mock.patch.object(audit.time, "monotonic", side_effect=[0, 3]):
                with self.assertRaisesRegex(audit.ApkVerificationError, "timed out"):
                    self.capture("deadline.log", timeout=2)
            fake.kill.assert_called_once_with(12345, 9)
        with self.process() as fake:
            fake.process.wait.side_effect = [subprocess.TimeoutExpired("fixture", 1), 0]
            with self.assertRaisesRegex(audit.ApkVerificationError, "timed out"):
                self.capture("wait.log")
            fake.kill.assert_called_once_with(12345, 9)

    def test_log_truncation_never_truncates_parser_input_and_private_key_tail_is_redacted(self):
        raw = ("é" * 200 + "\n").encode("utf-8")
        stderr = b"-----BEGIN PRIVATE KEY-----\nunclosed-secret"
        with mock.patch.object(audit, "MAX_TOOL_LOG_BYTES", 160), self.process(raw, stderr):
            self.assertEqual(self.capture(), raw.decode("utf-8"))
        log = (self.base / "capture.log").read_bytes()
        self.assertLessEqual(len(log), 160)
        self.assertIn("diagnostic truncated", log.decode("utf-8", errors="strict"))
        self.assertNotIn(b"unclosed-secret", log)

    def test_hosted_guard_precedes_spawn_and_log_creation(self):
        with mock.patch.dict(os.environ, {}, clear=True), mock.patch.object(audit.subprocess, "Popen") as spawn:
            with self.assertRaisesRegex(RuntimeError, "GitHub-hosted"):
                self.capture()
            spawn.assert_not_called()
        self.assertFalse((self.base / "capture.log").exists())


class VerifierTests(HostedFixture):
    def setUp(self):
        super().setUp()
        self.root = self.base / "source"
        self.stage = self.root / audit.MODULE / "build/generated/verified-toolchain"
        self.output = self.base / "candidate/reports/static-audit"
        self.apk = self.base / "candidate/packages/fixture.apk"
        self.expected_file = self.base / "candidate/reports/apk-expected.json"
        self.tools_file = self.base / "android-tools.json"
        self.module = audit.module_verifier(audit.ROOT)
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.stack.enter_context(mock.patch.object(self.module, "ROOT", self.root))
        # ELF parsing has its own real module suite. These fixtures exercise the
        # verifier's inventory/hash/dependency joins, not executable provenance.
        self.elf = self.stack.enter_context(mock.patch.object(self.module, "verify_elf", return_value={"dependencies": ["libc.so"]}))
        self.stack.enter_context(mock.patch.object(audit, "module_verifier", return_value=self.module))
        self.stack.enter_context(mock.patch.object(audit.sys, "platform", "linux"))
        self.source = {"repository": "owner/repo", "commit": "a" * 40, "ref": "refs/heads/main",
                       "event": "push", "runId": "99", "runAttempt": "2"}
        self.objects = {name: "b" * 40 for name in audit.EXPECTED_SOURCE_OBJECTS}
        environment = {"GITHUB_REPOSITORY": self.source["repository"], "GITHUB_SHA": self.source["commit"],
                       "GITHUB_REF": self.source["ref"], "GITHUB_EVENT_NAME": self.source["event"],
                       "GITHUB_RUN_ID": self.source["runId"], "GITHUB_RUN_ATTEMPT": self.source["runAttempt"],
                       "ANDROID_SDK_ROOT": str(self.base / "sdk")}
        self.stack.enter_context(mock.patch.dict(os.environ, environment))
        self.git = self.stack.enter_context(mock.patch.object(audit.package_installer.subprocess, "check_output", side_effect=self.git_value))
        self.capture = self.stack.enter_context(mock.patch.object(audit, "capture_tool", side_effect=self.tool_value))
        self.expected = self.inputs()
        self.tools = {"schema": 1, "buildToolsVersion": "36.0.0"}
        for name in ("aapt2", "zipalign"):
            path = self.base / "sdk/build-tools/36.0.0" / name
            row = write(path, (name + " prepared tool fixture; never executed\n").encode("ascii"))
            path.chmod(0o755)
            self.tools[name] = {"path": str(path), **row}
        self.tools_digest = write_json(self.tools_file, self.tools)["sha256"]
        self.expected_digest = write_json(self.expected_file, self.expected)["sha256"]

    def git_value(self, command, **kwargs):
        if command[1] == "status":
            return ""
        if command[-1].startswith("HEAD:"):
            return self.objects[command[-1][5:]] + "\n"
        return self.source["commit"] + "\n"

    def tool_value(self, command, log, **kwargs):
        write(log, b"mocked hosted tool, not an actual SDK capture\n")
        if command[1:3] == ["dump", "badging"]:
            return BADGING
        if command[1:3] == ["dump", "xmltree"]:
            return XMLTREE
        if command[1:3] == ["dump", "resources"]:
            return RESOURCES
        return ""

    def inputs(self):
        payloads, inventory = archive_inputs()
        capability_source = audit.ROOT / "toolchain/capabilities.json"
        capabilities = json.loads(capability_source.read_text(encoding="utf-8"))
        write(self.root / "toolchain/capabilities.json", capability_source.read_bytes())
        write(self.root / "pubspec.yaml", b"version: 1.2.3+41\n")
        manifest = {"schema": 1, "platform": "android", "packageName": audit.PACKAGE,
                    "languages": ["rust"], "toolchainVersion": "1.2.3", "capabilities": capabilities,
                    "actions": [], "commands": {}, "driver": {"file": self.module.DRIVER, "kind": "pie"},
                    "assets": {"version": "miri-1", "archives": [], "files": [], "links": []},
                    "limits": {key: maximum for key, (_, maximum) in self.module.LIMITS.items()},
                    "nativeFiles": [{"file": row["path"].split("/", 2)[2],
                                     **{key: row[key] for key in ("abi", "kind", "size", "sha256")}}
                                    for row in inventory["nativeFiles"]]}
        payloads["assets/qfli-toolchain/manifest.json"] = (json.dumps(manifest) + "\n").encode("utf-8")
        payloads["assets/qfli-toolchain/capabilities.json"] = capability_source.read_bytes()
        assets = []
        for name, value in payloads.items():
            if name.startswith("assets/"):
                assets.append({"path": name, **write(self.stage / name, value)})
            elif name.startswith("lib/"):
                write(self.stage / ("jniLibs/" + name[4:]), value)
        write(self.stage / "AndroidManifest.xml", self.module.android_manifest(manifest))
        write(self.stage / "res/values/qfli_toolchain_metadata.xml", self.module.android_metadata_strings(manifest))
        producer = {"runId": "17", "runAttempt": "1", "sourceCommit": "c" * 40}
        driver, selector = byte_identity(b"driver receipt"), byte_identity(b"original selector")
        report = {"schema": 1, "status": "package_inputs_verified_not_device_accepted", "packageName": audit.PACKAGE,
                  "manifestSha256": byte_identity(payloads["assets/qfli-toolchain/manifest.json"])["sha256"],
                  "capabilitiesSha256": byte_identity(capability_source.read_bytes())["sha256"],
                  "coreRevision": audit.CORE_SHA, "contractSha": audit.CONTRACT_SHA,
                  "nativeRuntimeSourceSha256": selector["sha256"], "nativeDriverBuildSha256": driver["sha256"],
                  "runtimeExecuted": False, "deviceExecuted": False, "nativeProducer": producer,
                  "abis": ["arm64-v8a", "x86_64"], **VERSION}
        module_identity = write_json(self.stage / audit.MODULE_REPORT, report)
        self.apk.parent.mkdir(parents=True)
        write_archive(self.apk, payloads)
        return {"schema": 1, "source": self.source, "sourceObjects": self.objects, "contractSha": audit.CONTRACT_SHA,
                "coreSha": audit.CORE_SHA, "packageName": audit.PACKAGE, **VERSION, "apk": audit.identity(self.apk),
                "manifestSha256": report["manifestSha256"], "capabilitiesSha256": report["capabilitiesSha256"],
                "moduleVerification": module_identity, "driverBuildReceipt": driver, "nativeRuntimeSource": selector,
                "nativeProducer": producer, "assets": sorted(assets, key=lambda row: row["path"]),
                "nativeFiles": inventory["nativeFiles"]}

    def verify(self, **changes):
        arguments = {"apk": self.apk, "stage": self.stage, "expected_file": self.expected_file,
                     "expected_sha256": self.expected_digest, "android_tools_file": self.tools_file,
                     "android_tools_sha256": self.tools_digest, "output_dir": self.output, "root": self.root}
        arguments.update(changes)
        return audit.verify_apk(**arguments)

    def test_exact_callable_and_static_only_report_contract_are_preserved(self):
        parameters = inspect.signature(audit.verify_apk).parameters
        self.assertEqual(list(parameters), ["apk", "stage", "expected_file", "expected_sha256", "android_tools_file",
                                            "android_tools_sha256", "output_dir", "root"])
        self.assertEqual(parameters["root"].kind, inspect.Parameter.KEYWORD_ONLY)
        result = self.verify()
        self.assertEqual(result["status"], "unsigned_candidate_static_verified_not_runtime_accepted")
        self.assertEqual(result["signing"], "unsigned")
        for name in FLAGS:
            self.assertIs(result[name], False)
        self.assertEqual(json.loads((self.output / "toolchain-apk-static-verification.json").read_bytes()), result)
        self.assertEqual(self.capture.call_count, 4)
        self.assertEqual(result["apk"], self.expected["apk"])
        self.assertEqual(result["source"], self.source)

    def test_hosted_guard_precedes_input_reads_output_and_tool_execution(self):
        with mock.patch.dict(os.environ, {}, clear=True), mock.patch.object(audit, "identity") as read_identity:
            with self.assertRaisesRegex(RuntimeError, "GitHub-hosted"):
                self.verify()
            read_identity.assert_not_called()
        self.capture.assert_not_called()
        self.assertFalse(self.output.exists())

    def test_fresh_output_and_final_generated_stage_are_mandatory(self):
        self.output.mkdir(parents=True)
        with self.assertRaisesRegex(RuntimeError, "fresh directory"):
            self.verify()
        self.capture.assert_not_called()
        alternate = self.stage.parent / "prebuild-copy"
        alternate.mkdir()
        with self.assertRaisesRegex(RuntimeError, "final generated"):
            audit.validate_module_stage(alternate, self.expected, self.module, root=self.root)
        with self.assertRaisesRegex(RuntimeError, "owned root"):
            self.verify(stage=self.base)

    def test_explicit_document_and_tool_hashes_fail_closed_before_tool_execution(self):
        with self.assertRaisesRegex(RuntimeError, "expected SHA-256"):
            self.verify(expected_sha256="0" * 64)
        with self.assertRaisesRegex(RuntimeError, "expected SHA-256"):
            self.verify(android_tools_sha256="0" * 64)
        write(Path(self.tools["aapt2"]["path"]), b"changed tool bytes")
        with self.assertRaisesRegex(RuntimeError, "bytes/mode"):
            self.verify()
        self.capture.assert_not_called()
        self.assertFalse(self.output.exists())

    def test_tool_failure_writes_only_failed_static_report_with_false_execution_flags(self):
        self.capture.side_effect = audit.ApkVerificationError("raw capture rejected")
        with self.assertRaisesRegex(RuntimeError, "raw capture rejected"):
            self.verify()
        report = json.loads((self.output / audit.REPORT).read_bytes())
        self.assertEqual(report["status"], "failed")
        self.assertEqual(report["signing"], "unsigned")
        for name in FLAGS:
            self.assertIs(report[name], False)
        self.assertNotIn("compiledManifestPurityVerified", report)

    def test_final_candidate_generated_tree_tools_and_source_are_rechecked(self):
        cases = ("apk", "stage", "expected", "tools-document", "tool-binary", "source")
        messages = ("APK changed", "generated stage changed", "documents changed", "documents changed",
                    "bytes/mode", "source object differs")
        for target, message in zip(cases, messages):
            with self.subTest(target=target):
                originals = {path: path.read_bytes() for path in (self.apk, self.expected_file, self.tools_file,
                    self.stage / "AndroidManifest.xml", Path(self.tools["aapt2"]["path"]))}

                def mutate(command, log, **kwargs):
                    result = self.tool_value(command, log, **kwargs)
                    if command[0] == Path(self.tools["zipalign"]["path"]):
                        path = {"apk": self.apk, "stage": self.stage / "AndroidManifest.xml",
                                "expected": self.expected_file, "tools-document": self.tools_file,
                                "tool-binary": Path(self.tools["aapt2"]["path"])}.get(target)
                        if path is None:
                            self.objects["tool/ci"] = "d" * 40
                        else:
                            path.write_bytes(path.read_bytes() + b"changed")
                    return result

                self.capture.side_effect = mutate
                output = self.output.parent / ("audit-" + target)
                try:
                    with self.assertRaisesRegex(RuntimeError, message):
                        self.verify(output_dir=output)
                    self.assertEqual(json.loads((output / audit.REPORT).read_bytes())["status"], "failed")
                finally:
                    for path, value in originals.items():
                        path.write_bytes(value)
                    self.objects["tool/ci"] = "b" * 40

    def test_generated_stage_rejects_missing_extra_and_changed_native_bytes(self):
        expected = copy.deepcopy(self.expected)
        expected["nativeFiles"][0]["sha256"] = "0" * 64
        with self.assertRaisesRegex(RuntimeError, "native bytes differ"):
            audit.validate_module_stage(self.stage, expected, self.module, root=self.root)
        write(self.stage / "undeclared", b"extra")
        with self.assertRaisesRegex(RuntimeError, "extra or missing roots"):
            audit.validate_module_stage(self.stage, self.expected, self.module, root=self.root)

    def test_selected_native_closure_cannot_add_external_dependencies(self):
        self.elf.return_value = {"dependencies": ["libundeclared.so"]}
        with self.assertRaisesRegex(RuntimeError, "closed selected ABI closure"):
            self.verify()
        self.capture.assert_not_called()

    def test_wrong_source_object_or_run_attempt_rejects_before_tools(self):
        expected = copy.deepcopy(self.expected)
        expected["source"]["runAttempt"] = "3"
        with self.assertRaisesRegex(RuntimeError, "source/run identity"):
            audit.validate_source(expected, self.root)
        self.git.side_effect = lambda command, **kwargs: "d" * 40 if command[-1].startswith("HEAD:") else self.git_value(command, **kwargs)
        with self.assertRaisesRegex(RuntimeError, "source object differs"):
            self.verify()
        self.capture.assert_not_called()


if __name__ == "__main__":
    unittest.main()
