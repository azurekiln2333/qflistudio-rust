"""Hosted-only portable fixtures for the Android compile diagnostic gate.

No fixture is a runtime, a producer receipt or Android execution evidence.
Real NDK compilation belongs to the existing Android native-runtime matrix.
All subprocesses in these regressions are mocked, including Git and clang.
"""

from contextlib import ExitStack
import copy
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import android_toolchain_gate as gate


def setUpModule():
    gate.require_hosted_runner()


def elf_fixture(machine=62, *, dependencies=("libc.so", "libdl.so"), rpath="$ORIGIN", soname=None):
    """A small file-backed PIE with real ELF tables, not mocked ELF acceptance."""
    data = bytearray(0x4800)
    strings = bytearray(b"\0")

    def string(value):
        offset = len(strings)
        strings.extend(value.encode("utf-8") + b"\0")
        return offset

    entries = [(1, string(value)) for value in dependencies]
    if rpath is not None:
        entries.append((29, string(rpath)))
    if soname is not None:
        entries.append((14, string(soname)))
    entries += [(5, 0x500), (10, len(strings)), (0x6FFFFFFB, 0x08000001), (0, 0)]
    data[0x500:0x500 + len(strings)] = strings
    interpreter = b"/system/bin/linker64\0"
    data[0x300:0x300 + len(interpreter)] = interpreter
    dynamic_size = len(entries) * 16
    segments = [
        (1, 5, 0, 0, 0, 0x1000, 0x1000, 0x4000),
        (1, 6, 0x4000, 0x4000, 0, 0x400, 0x400, 0x4000),
        (3, 4, 0x300, 0x300, 0, len(interpreter), len(interpreter), 1),
        (2, 6, 0x4000, 0x4000, 0, dynamic_size, dynamic_size, 8),
        (0x6474E551, 6, 0, 0, 0, 0, 0, 16),
        (0x6474E552, 4, 0x4000, 0x4000, 0, 0x200, 0x4000, 1),
    ]
    struct.pack_into("<16sHHIQQQIHHHHHH", data, 0,
                     b"\x7fELF\x02\x01\x01" + b"\0" * 9,
                     3, machine, 1, 0x200, 64, 0, 0, 64, 56, len(segments), 0, 0, 0)
    for index, segment in enumerate(segments):
        struct.pack_into("<IIQQQQQQ", data, 64 + index * 56, *segment)
    for index, entry in enumerate(entries):
        struct.pack_into("<qQ", data, 0x4000 + index * 16, *entry)
    return data


def segment(data, index, **changes):
    keys = ("kind", "flags", "offset", "address", "physical", "file_size", "memory_size", "alignment")
    values = dict(zip(keys, struct.unpack_from("<IIQQQQQQ", data, 64 + index * 56)))
    values.update(changes)
    struct.pack_into("<IIQQQQQQ", data, 64 + index * 56, *(values[key] for key in keys))
    return data


def flag_object(machine):
    data = bytearray(64)
    data[:7] = b"\x7fELF\x02\x01\x01"
    struct.pack_into("<HHI", data, 16, 1, machine, 1)
    return data


class HostedFixtureCase(unittest.TestCase):
    def temporary(self):
        # Resolve macOS's /var alias before testing the no-link boundary.
        return tempfile.TemporaryDirectory(dir=Path(os.environ["RUNNER_TEMP"]).resolve())


class ProbeElfTests(HostedFixtureCase):
    def inspect(self, data, host="x86_64-linux-android"):
        with self.temporary() as temporary:
            path = Path(temporary) / "probe"
            path.write_bytes(data)
            return gate.inspect_probe_elf(path, host)

    def test_actual_tables_accept_both_abis_without_executing_a_binary(self):
        for host, (abi, machine) in gate.TARGETS.items():
            with self.subTest(host=host), mock.patch.object(subprocess, "run") as run:
                result = self.inspect(elf_fixture(machine), host)
                self.assertEqual(result["machine"], machine)
                self.assertEqual(result["class"], 64)
                self.assertEqual(result["entry"], 0x200)
                self.assertEqual(result["interpreter"], "/system/bin/linker64")
                self.assertTrue(result["pie"])
                self.assertTrue(result["relro"]["endAligned16KiB"])
                self.assertTrue(result["relro"]["isolatedLoad"])
                self.assertEqual(result["dependencies"], ["libc.so", "libdl.so"])
                self.assertEqual(result["rpaths"], ["$ORIGIN"])
                self.assertTrue(all(row["alignment"] == 16384 for row in result["loadSegments"]))
                run.assert_not_called()

    def test_isolated_relro_load_allows_non_aligned_end_without_writable_tail(self):
        data = segment(elf_fixture(), 5, memory_size=0x400)
        result = self.inspect(data)
        self.assertTrue(result["relro"]["isolatedLoad"])
        self.assertFalse(result["relro"]["endAligned16KiB"])

    def test_valid_pie_is_not_evidence_of_the_wrong_abi(self):
        with self.assertRaisesRegex(RuntimeError, "machine"):
            self.inspect(elf_fixture(183))

    def test_truncated_and_oversized_elfs_fail_closed(self):
        for data in (b"", b"\x7fELF", elf_fixture()[:80]):
            with self.subTest(size=len(data)), self.assertRaises((RuntimeError, OSError)):
                self.inspect(data)
        with self.temporary() as temporary:
            path = Path(temporary) / "oversized"
            with path.open("wb") as stream:
                stream.truncate(gate.MAX_PROBE_BYTES + 1)
            with self.assertRaisesRegex(RuntimeError, "byte bound"):
                gate.inspect_probe_elf(path, "x86_64-linux-android")

    def test_shared_object_without_executable_entry_or_pie_flag_is_rejected(self):
        zero = elf_fixture()
        struct.pack_into("<Q", zero, 24, 0)
        pie = elf_fixture()
        # DT_FLAGS_1 value is the penultimate dynamic entry.
        struct.pack_into("<Q", pie, 0x4000 + 5 * 16 + 8, 0)
        for data in (zero, pie, segment(elf_fixture(), 0, flags=4)):
            with self.subTest(data=data[:32]), self.assertRaises(RuntimeError):
                self.inspect(data)

    def test_wrong_or_multiple_interpreters_are_rejected(self):
        wrong = elf_fixture()
        wrong[0x301] = ord("X")
        duplicate = segment(elf_fixture(), 4, kind=3, flags=4, offset=0x300,
                            address=0x300, file_size=21, memory_size=21, alignment=1)
        for data in (wrong, duplicate):
            with self.assertRaisesRegex(RuntimeError, "interpreter"):
                self.inspect(data)

    def test_every_load_needs_power_of_two_16k_alignment_and_congruence(self):
        for index in (0, 1):
            for alignment in (0, 4096, 24576):
                with self.subTest(index=index, alignment=alignment), self.assertRaisesRegex(RuntimeError, "alignment"):
                    self.inspect(segment(elf_fixture(), index, alignment=alignment))
        with self.assertRaisesRegex(RuntimeError, "alignment"):
            self.inspect(segment(elf_fixture(), 1, address=0x5000))

    def test_writable_executable_overflowing_or_shared_mapping_loads_reject(self):
        cases = (
            segment(elf_fixture(), 0, flags=7),
            segment(elf_fixture(), 1, address=2**64 - 0x4000, memory_size=0x5000),
            segment(elf_fixture(), 1, address=0, offset=0),
        )
        for data in cases:
            with self.assertRaises(RuntimeError):
                self.inspect(data)

    def test_nonexecutable_stack_and_nonempty_relro_are_mandatory(self):
        cases = (
            segment(elf_fixture(), 4, flags=7),
            segment(elf_fixture(), 4, kind=0),
            segment(elf_fixture(), 5, kind=0),
            segment(elf_fixture(), 5, file_size=0),
            segment(elf_fixture(), 5, memory_size=0, file_size=0),
        )
        for data in cases:
            with self.assertRaisesRegex(RuntimeError, "GNU_STACK|GNU_RELRO"):
                self.inspect(data)

    def test_relro_requires_eager_binding_not_just_a_segment(self):
        data = elf_fixture()
        struct.pack_into("<Q", data, 0x4000 + 5 * 16 + 8, 0x08000000)
        with self.assertRaisesRegex(RuntimeError, "eager binding"):
            self.inspect(data)

    def test_relro_rejects_unmapped_start_unaligned_tail_and_unsafe_rounding(self):
        cases = (
            segment(elf_fixture(), 5, address=0x8000),
            segment(elf_fixture(), 5, memory_size=0x200),
            segment(elf_fixture(), 5, offset=0x4080, address=0x4080,
                    file_size=0x100, memory_size=0x3F80),
            segment(elf_fixture(), 5, memory_size=0x8000),
        )
        for data in cases:
            with self.assertRaisesRegex(RuntimeError, "RELRO"):
                self.inspect(data)

    def test_dependencies_are_closed_basename_system_set_with_libc_and_libdl(self):
        cases = (
            ("libc.so",), ("libdl.so",), (),
            ("libc.so", "libdl.so", "libc.so.6"),
            ("libc.so", "libdl.so", "libqfli_miri.so"),
            ("libc.so", "libdl.so", "../libm.so"),
            ("libc.so", "libdl.so", "libc.so"),
        )
        for dependencies in cases:
            with self.subTest(dependencies=dependencies), self.assertRaises(RuntimeError):
                self.inspect(elf_fixture(dependencies=dependencies))

    def test_soname_and_search_path_cannot_turn_probe_into_library_or_escape(self):
        for rpath in (None, "", "/system/lib64", "$ORIGIN:.", "${ORIGIN}/.."):
            with self.subTest(rpath=rpath), self.assertRaises(RuntimeError):
                self.inspect(elf_fixture(rpath=rpath))
        with self.assertRaisesRegex(RuntimeError, "SONAME"):
            self.inspect(elf_fixture(soname="libqfli_toolchain.so"))

    def test_dynamic_table_bounds_and_terminator_are_required(self):
        no_null = elf_fixture()
        struct.pack_into("<qQ", no_null, 0x4000 + 6 * 16, 21, 0)
        for data in (no_null,
                     segment(elf_fixture(), 3, file_size=1, memory_size=1),
                     segment(elf_fixture(), 3, offset=0x47F0, file_size=0x200, memory_size=0x200)):
            with self.assertRaises(RuntimeError):
                self.inspect(data)


class CliTests(unittest.TestCase):
    def test_exact_compile_interface_routes_each_native_host(self):
        for host in gate.TARGETS:
            with mock.patch.object(gate, "compile_probe") as compile_probe:
                result = gate.main(["compile", "--native-host", host, "--ndk", "ndk",
                                    "--work-root", "fresh", "--output-dir", "logs"])
                self.assertEqual(result, 0)
                compile_probe.assert_called_once_with(host, Path("ndk"), Path("fresh"), Path("logs"))

    def test_missing_stage_unknown_host_or_missing_required_path_cannot_compile(self):
        cases = ([], ["execute"], ["compile"],
                 ["compile", "--native-host", "arm64-v8a", "--ndk", "ndk",
                  "--work-root", "fresh", "--output-dir", "logs"])
        for arguments in cases:
            with self.subTest(arguments=arguments), mock.patch.object(gate, "compile_probe") as compile_probe:
                with mock.patch("sys.stderr"), self.assertRaises(SystemExit):
                    gate.main(arguments)
                compile_probe.assert_not_called()


class CompileFixture:
    """Disk fixtures plus a command recorder; no compiler, Git or binary runs."""
    def __init__(self, base):
        self.root = base / "checkout"
        self.ndk = base / "ndk"
        self.tools = self.ndk / "toolchains/llvm/prebuilt/linux-x86_64"
        self.work = base / "fresh-work"
        self.output = self.root / "build/native-ci/logs/android-toolchain-compile"
        (self.root / "native/miri_adapter").mkdir(parents=True)
        (self.root / gate.PROBE_SOURCE).write_bytes(b"/* full source path fixture; not a compiled C suite */\n")
        (self.tools / "bin").mkdir(parents=True)
        (self.ndk / "source.properties").write_bytes(
            ("Pkg.Desc = Android NDK\nPkg.Revision = " + gate.NDK_VERSION + "\n").encode("utf-8"))
        self.headers = {}
        for name in gate.NDK_HEADERS:
            path = self.tools / "sysroot/usr/include" / name
            path.parent.mkdir(parents=True, exist_ok=True)
            payload = ("/* hosted NDK byte fixture: " + name + " */\n").encode("utf-8")
            path.write_bytes(payload)
            self.headers[name] = hashlib.sha256(payload).hexdigest()
        for host, (_, machine) in gate.TARGETS.items():
            (self.tools / "bin" / (host + "29-clang")).write_bytes(b"fixture compiler, never executable\n")
            for name in ("libc.so", "libdl.so"):
                path = self.tools / "sysroot/usr/lib" / host / "29" / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(elf_fixture(machine))
        (self.tools / "bin/llvm-readelf").write_bytes(b"fixture reader, never executable\n")
        self.commands = []
        self.fail = None
        self.missing_flag = None
        self.probe_bytes = None
        self.on_readelf = None
        self.source = {
            "workflow": {"repository": "owner/repo", "commit": "a" * 40,
                         "ref": "refs/pull/7/merge", "event": "pull_request", "runId": "17", "runAttempt": "2"},
            "objects": {"native": "b" * 40, "scripts": "c" * 40,
                        ".github/workflows/native-runtime.yml": "d" * 40},
            "files": [{"path": name, "blob": "e" * 40, "sha256": "f" * 64}
                      for name in gate.SOURCE_FILES],
        }

    def fake_run(self, arguments, log, *, cwd, env, timeout):
        arguments = [str(part) for part in arguments]
        name = Path(log).stem
        self.commands.append((name, arguments, Path(cwd), dict(env), timeout))
        text = "fixture output for " + name + "\n"
        if name == "clang-version":
            text = "Android clang version 18.0.3 (fixture)\n"
        Path(log).write_bytes(text.encode("utf-8"))
        if name == self.fail:
            raise RuntimeError("fixture command failed: " + name)
        if name == "ndk-header-assertions":
            (self.work / "ndk-flags.c").write_bytes(b"/* mocked assertion-helper output */\n")
            for host, (_, machine) in gate.TARGETS.items():
                if host != self.missing_flag:
                    (self.work / (host + "-flags.o")).write_bytes(flag_object(machine))
        if name == "compile-full-c-suite":
            host = next(host for host in gate.TARGETS if Path(arguments[0]).name == host + "29-clang")
            Path(arguments[arguments.index("-o") + 1]).write_bytes(
                self.probe_bytes if self.probe_bytes is not None else elf_fixture(gate.TARGETS[host][1]))
        if name == "readelf" and self.on_readelf:
            self.on_readelf()
        return text

    def patches(self):
        stack = ExitStack()
        # The actual owner verify_ndk runs against pinned-byte fixtures. Both
        # imports share this dictionary; no alternative NDK verifier is used.
        stack.enter_context(mock.patch.dict(gate.NDK_HEADERS, self.headers, clear=True))
        self.ndk_check = stack.enter_context(mock.patch.object(gate, "verify_ndk", wraps=gate.verify_ndk))
        self.source_check = stack.enter_context(mock.patch.object(gate, "capture_source", return_value=self.source))
        stack.enter_context(mock.patch.object(gate, "run", side_effect=self.fake_run))
        stack.enter_context(mock.patch.object(gate.sys, "platform", "linux"))
        stack.enter_context(mock.patch.dict(os.environ, {
            "GH_TOKEN": "must-not-reach-compiler", "GITHUB_TOKEN": "must-not-reach-compiler",
            "CC": "untrusted-cc", "CFLAGS": "untrusted-flags", "CPATH": "untrusted-headers",
            "LD_PRELOAD": "untrusted-loader", "PYTHONPATH": "untrusted-module-path",
        }))
        return stack

    def compile(self, host="x86_64-linux-android"):
        return gate.compile_probe(host, self.ndk, self.work, self.output, root=self.root)

    def report(self):
        return json.loads((self.output / gate.REPORT).read_bytes())


class CompilationTests(HostedFixtureCase):
    def test_full_suite_compile_and_complete_diagnostic_identity_for_each_abi(self):
        for host, (abi, machine) in gate.TARGETS.items():
            with self.subTest(host=host), self.temporary() as temporary:
                fixture = CompileFixture(Path(temporary))
                with fixture.patches():
                    result = fixture.compile(host)
                self.assertEqual(result, fixture.report())
                self.assertEqual(result["status"], "compiled")
                self.assertEqual(result["completedStage"], "compile-only")
                self.assertEqual((result["nativeHost"], result["abi"]), (host, abi))
                self.assertEqual(result["source"], fixture.source)
                self.assertEqual(result["ndk"]["version"], "27.0.12077973")
                self.assertEqual(result["ndk"]["androidApi"], 29)
                self.assertEqual(len(result["ndk"]["headers"]), 5)
                self.assertIn("Pkg.Revision = 27.0.12077973", result["ndk"]["sourceProperties"]["text"])
                self.assertIn("Android clang version", result["ndk"]["clangVersion"])
                self.assertEqual(len(result["headerAssertions"]["objects"]), 2)
                self.assertEqual({row["nativeHost"] for row in result["headerAssertions"]["objects"]}, set(gate.TARGETS))
                self.assertEqual(result["probe"]["elf"]["machine"], machine)
                self.assertEqual(gate.identity(Path(result["probe"]["path"])),
                                 {key: result["probe"][key] for key in ("size", "sha256")})
                self.assertTrue(all(row["path"].startswith("sysroot/usr/lib/" + host + "/29/")
                                    for row in result["ndk"]["dependencyStubs"]))
                self.assertEqual({row["name"] for row in result["ndk"]["dependencyStubs"]}, {"libc.so", "libdl.so"})
                for key in ("runtimeExecuted", "deviceExecuted", "probeExecuted", "runtimePayloadModified"):
                    self.assertIs(result[key], False)
                fixture.ndk_check.assert_has_calls([mock.call(fixture.ndk), mock.call(fixture.ndk)])
                self.assertEqual([name for name, *_ in fixture.commands],
                                 ["clang-version", "ndk-header-assertions", "compile-full-c-suite", "readelf"])
                _, arguments, cwd, environment, timeout = fixture.commands[2]
                self.assertEqual(arguments[0], str(fixture.tools / "bin" / (host + "29-clang")))
                self.assertIn(str(fixture.root / gate.PROBE_SOURCE), arguments)
                self.assertIn("-std=c11", arguments)
                for flag in ("-Wall", "-Wextra", "-Werror", "-fPIE", "-pie", "-pthread", "-ldl",
                             "-Wl,-z,max-page-size=16384", "-Wl,-z,common-page-size=16384",
                             "-Wl,-z,relro", "-Wl,-z,now", "-Wl,-z,noexecstack", "-Wl,-rpath,$ORIGIN"):
                    self.assertIn(flag, arguments)
                self.assertNotIn("-DNDEBUG", arguments)
                self.assertEqual(cwd, fixture.root)
                self.assertEqual(timeout, 180)
                for key in ("GH_TOKEN", "GITHUB_TOKEN", "CC", "CFLAGS", "CPATH", "LD_PRELOAD"):
                    self.assertNotIn(key, environment)
                self.assertEqual(environment["PYTHONPATH"], str(fixture.root / "scripts"))
                self.assertEqual(environment["PYTHONDONTWRITEBYTECODE"], "1")
                self.assertEqual(Path(arguments[arguments.index("-o") + 1]).parent, fixture.work)
                self.assertEqual(fixture.commands[1][1],
                                 [sys.executable, "-c", gate.FLAGS_SCRIPT, str(fixture.tools), str(fixture.work)])
                self.assertEqual(fixture.commands[3][1][1:4], ["-h", "-l", "-d"])
                self.assertEqual({path.name for path in fixture.output.iterdir()},
                                 {gate.REPORT, "clang-version.log", "ndk-header-assertions.log",
                                  "compile-full-c-suite.log", "readelf.log"})
                self.assertFalse(any(path.suffix in (".so", ".o", ".c") for path in fixture.output.rglob("*")))

    def test_every_command_failure_is_diagnostic_failure_not_compile_or_execution_pass(self):
        for stage in ("clang-version", "ndk-header-assertions", "compile-full-c-suite", "readelf"):
            with self.subTest(stage=stage), self.temporary() as temporary:
                fixture = CompileFixture(Path(temporary))
                fixture.fail = stage
                with fixture.patches(), self.assertRaisesRegex(RuntimeError, "fixture command failed"):
                    fixture.compile()
                report = fixture.report()
                self.assertEqual(report["status"], "failed")
                self.assertEqual(report["failedStage"], stage)
                self.assertEqual(report["logs"][-1]["status"], "failed")
                self.assertEqual(report["logs"][-1]["path"], stage + ".log")
                self.assertIs(report["runtimeExecuted"], False)
                self.assertIs(report["deviceExecuted"], False)
                self.assertNotIn("completedStage", report)

    def test_wrong_ndk_or_header_bytes_fail_before_any_compiler_command(self):
        for changed in ("version", "header"):
            with self.subTest(changed=changed), self.temporary() as temporary:
                fixture = CompileFixture(Path(temporary))
                if changed == "version":
                    (fixture.ndk / "source.properties").write_bytes(b"Pkg.Revision = 28.0.0\n")
                else:
                    (fixture.tools / "sysroot/usr/include/fcntl.h").write_bytes(b"not pinned header bytes")
                with fixture.patches(), self.assertRaisesRegex(RuntimeError, "pinned NDK|header differs"):
                    fixture.compile()
                self.assertEqual(fixture.commands, [])
                self.assertEqual(fixture.report()["failedStage"], "ndk-validation")
                self.assertEqual(fixture.report()["status"], "failed")

    def test_zero_or_missing_header_probe_objects_fail_the_gate(self):
        for host in gate.TARGETS:
            with self.subTest(host=host), self.temporary() as temporary:
                fixture = CompileFixture(Path(temporary))
                fixture.missing_flag = host
                with fixture.patches(), self.assertRaises((RuntimeError, OSError)):
                    fixture.compile()
                self.assertEqual(fixture.report()["failedStage"], "ndk-header-assertions")
                self.assertNotIn("compile-full-c-suite", [name for name, *_ in fixture.commands])

    def test_malformed_binary_or_missing_api29_dependency_fails_after_real_compile_stage(self):
        for changed in ("probe", "dependency"):
            with self.subTest(changed=changed), self.temporary() as temporary:
                fixture = CompileFixture(Path(temporary))
                if changed == "probe":
                    fixture.probe_bytes = b"not a PIE"
                else:
                    (fixture.tools / "sysroot/usr/lib/x86_64-linux-android/29/libdl.so").write_bytes(b"not a stub")
                with fixture.patches(), self.assertRaises((RuntimeError, OSError)):
                    fixture.compile()
                self.assertEqual(fixture.report()["failedStage"], "elf-layout")
                self.assertEqual(fixture.report()["status"], "failed")
                self.assertNotIn("readelf", [name for name, *_ in fixture.commands])

    def test_source_ndk_probe_or_object_drift_cannot_create_success(self):
        for changed in ("source", "ndk", "probe", "object", "dependency"):
            with self.subTest(changed=changed), self.temporary() as temporary:
                fixture = CompileFixture(Path(temporary))
                changed_source = copy.deepcopy(fixture.source)
                changed_source["objects"]["native"] = "0" * 40
                def mutate():
                    if changed == "source":
                        fixture.source_check.return_value = changed_source
                    elif changed == "ndk":
                        (fixture.tools / "sysroot/usr/include/fcntl.h").write_bytes(b"changed while compiling")
                    elif changed == "probe":
                        (fixture.work / "toolchain_abi_test-x86_64").write_bytes(b"changed after readelf")
                    elif changed == "object":
                        (fixture.work / "x86_64-linux-android-flags.o").write_bytes(flag_object(183))
                    else:
                        path = fixture.tools / "sysroot/usr/lib/x86_64-linux-android/29/libdl.so"
                        path.write_bytes(elf_fixture(183))
                fixture.on_readelf = mutate
                with fixture.patches(), self.assertRaises(RuntimeError):
                    fixture.compile()
                self.assertEqual(fixture.report()["failedStage"], "input-stability")
                self.assertEqual(fixture.report()["status"], "failed")

    def test_local_or_nonlinux_invocation_stops_before_input_queries_or_writes(self):
        with self.temporary() as temporary:
            fixture = CompileFixture(Path(temporary))
            with mock.patch.object(gate, "capture_source") as source, mock.patch.object(gate, "verify_ndk") as ndk:
                with mock.patch.dict(os.environ, {"GITHUB_ACTIONS": "false"}), self.assertRaisesRegex(RuntimeError, "hosted"):
                    fixture.compile()
                with mock.patch.object(gate.sys, "platform", "win32"), self.assertRaisesRegex(RuntimeError, "Linux"):
                    fixture.compile()
                source.assert_not_called()
                ndk.assert_not_called()
            self.assertFalse(fixture.work.exists())
            self.assertFalse(fixture.output.exists())

    def test_fresh_directory_guard_preserves_previous_output(self):
        for directory in ("work", "output"):
            with self.subTest(directory=directory), self.temporary() as temporary:
                fixture = CompileFixture(Path(temporary))
                existing = getattr(fixture, directory)
                existing.mkdir(parents=True)
                sentinel = existing / "preserve.bin"
                sentinel.write_bytes(b"another run's authored bytes")
                with fixture.patches(), self.assertRaisesRegex(RuntimeError, "fresh"):
                    fixture.compile()
                self.assertEqual(sentinel.read_bytes(), b"another run's authored bytes")
                self.assertEqual(fixture.commands, [])
                self.assertFalse((fixture.output / gate.REPORT).exists())


class PathAndInputBoundaryTests(HostedFixtureCase):
    def test_work_must_be_fresh_confined_and_disjoint_from_all_inputs_and_logs(self):
        for invalid in ("temp-root", "checkout", "ndk", "output", "output-parent", "checkout-child"):
            with self.subTest(invalid=invalid), self.temporary() as temporary:
                fixture = CompileFixture(Path(temporary))
                paths = {"temp-root": Path(os.environ["RUNNER_TEMP"]).resolve(),
                         "checkout": fixture.root, "ndk": fixture.ndk, "output": fixture.output,
                         "output-parent": fixture.output.parent,
                         "checkout-child": fixture.root / "fresh-work"}
                with self.assertRaises((RuntimeError, ValueError)):
                    gate.prepare_directories(fixture.root, fixture.ndk, paths[invalid], fixture.output)
                self.assertFalse(fixture.output.exists())

    def test_diagnostic_payload_may_only_use_fresh_dedicated_log_or_temp_directory(self):
        for invalid in ("checkout", "runtime-payload", "source", "logs-root", "temp-root"):
            with self.subTest(invalid=invalid), self.temporary() as temporary:
                fixture = CompileFixture(Path(temporary))
                paths = {"checkout": fixture.root,
                         "runtime-payload": fixture.root / "build/native-ci/runtime/android-x64",
                         "source": fixture.root / "native/diagnostics",
                         "logs-root": fixture.root / "build/native-ci/logs",
                         "temp-root": Path(os.environ["RUNNER_TEMP"]).resolve()}
                with self.assertRaises((RuntimeError, ValueError)):
                    gate.prepare_directories(fixture.root, fixture.ndk, fixture.work, paths[invalid])
                self.assertFalse(fixture.work.exists())

    def test_dedicated_runner_temp_diagnostics_are_supported(self):
        with self.temporary() as temporary:
            fixture = CompileFixture(Path(temporary))
            output = Path(temporary) / "diagnostics"
            work, actual_output = gate.prepare_directories(fixture.root, fixture.ndk, fixture.work, output)
            self.assertEqual(work, fixture.work)
            self.assertEqual(actual_output, output)
            self.assertEqual(list(work.iterdir()), [])
            self.assertEqual(list(output.iterdir()), [])

    def test_junction_or_symlink_components_reject_without_following_them(self):
        with self.temporary() as temporary:
            base = Path(temporary)
            fixture = CompileFixture(base)
            alias = base / "alias"
            try:
                alias.symlink_to(fixture.ndk, target_is_directory=True)
            except (OSError, NotImplementedError):
                self.skipTest("Runner does not permit directory symlink creation")
            with self.assertRaisesRegex(RuntimeError, "link"):
                gate.prepare_directories(fixture.root, alias, fixture.work, fixture.output)
            with self.assertRaisesRegex(RuntimeError, "link"):
                gate.prepare_directories(fixture.root, fixture.ndk, alias / "scratch", fixture.output)
            with self.assertRaisesRegex(RuntimeError, "link"):
                gate.prepare_directories(fixture.root, fixture.ndk, fixture.work, alias / "logs")
            self.assertFalse(fixture.work.exists())
            self.assertFalse(fixture.output.exists())

    def test_tool_argv_zero_alias_is_retained_but_resolved_bytes_are_bound(self):
        with self.temporary() as temporary:
            tools = Path(temporary) / "tools"
            (tools / "bin").mkdir(parents=True)
            target = tools / "bin/clang-18"
            target.write_bytes(b"fixture LLVM executable bytes")
            alias = tools / "bin/aarch64-linux-android29-clang"
            try:
                alias.symlink_to(target.name)
            except (OSError, NotImplementedError):
                self.skipTest("Runner does not permit file symlink creation")
            record = gate.tool_record(tools, alias)
            self.assertEqual(record["selectedPath"], "bin/aarch64-linux-android29-clang")
            self.assertEqual(record["resolvedPath"], "bin/clang-18")
            self.assertEqual(record["sha256"], hashlib.sha256(target.read_bytes()).hexdigest())

    def test_tool_alias_cannot_escape_ndk_or_point_to_directory(self):
        with self.temporary() as temporary:
            base = Path(temporary)
            tools = base / "tools"
            (tools / "bin").mkdir(parents=True)
            outside = base / "outside-clang"
            outside.write_bytes(b"outside tool bytes")
            alias = tools / "bin/clang"
            try:
                alias.symlink_to(outside)
            except (OSError, NotImplementedError):
                self.skipTest("Runner does not permit file symlink creation")
            with self.assertRaisesRegex(RuntimeError, "escapes"):
                gate.tool_record(tools, alias)
            with self.assertRaises(ValueError):
                gate.tool_record(tools, tools / "bin")

    def test_source_report_uses_each_real_owner_git_blob_and_exact_input_objects(self):
        root = Path("checkout")
        source = {"repository": "owner/repo", "commit": "a" * 40, "ref": "refs/heads/main",
                  "event": "push", "runId": "17", "runAttempt": "2"}
        objects = dict(zip(gate.RUNTIME_INPUTS, ("b" * 40, "c" * 40, "d" * 40)))
        environment = dict(zip(("GITHUB_REPOSITORY", "GITHUB_SHA", "GITHUB_REF", "GITHUB_EVENT_NAME",
                                "GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT"), source.values()))
        with mock.patch.dict(os.environ, environment):
            with mock.patch.object(gate, "git_value", side_effect=[source["commit"], *objects.values(), ""]) as git:
                with mock.patch.object(gate, "git_blob", side_effect=lambda root, name: {"path": name}) as blob:
                    result = gate.capture_source(root)
        self.assertEqual(result["workflow"], source)
        self.assertEqual(result["objects"], objects)
        self.assertEqual(result["files"], [{"path": name} for name in gate.SOURCE_FILES])
        self.assertEqual(git.call_args_list, [mock.call(root, "rev-parse", "HEAD"),
                         *[mock.call(root, "rev-parse", "HEAD:" + path) for path in gate.RUNTIME_INPUTS],
                         mock.call(root, "status", "--porcelain=v1", "--untracked-files=all", "--", *gate.RUNTIME_INPUTS)])
        blob.assert_has_calls([mock.call(root, name) for name in gate.SOURCE_FILES])
        self.assertIn(gate.PROBE_SOURCE, gate.SOURCE_FILES)
        self.assertIn("native/miri_adapter/qfli_toolchain.h", gate.SOURCE_FILES)
        self.assertIn("native/miri_adapter/qfli_miri.h", gate.SOURCE_FILES)

    def test_fork_pr_producer_identity_uses_merge_checkout_without_consumer_policy(self):
        import app_build
        import toolchain_driver_build as driver
        root = Path("fork-pr-checkout")
        repository = "owner/repo"
        merge, base, head = "a" * 40, "b" * 40, "c" * 40
        source = {"repository": repository, "commit": merge, "ref": "refs/pull/7/merge",
                  "event": "pull_request", "runId": "17", "runAttempt": "2"}
        objects = dict(zip(gate.RUNTIME_INPUTS, ("d" * 40, "e" * 40, "f" * 40)))
        event = {"number": 7, "repository": {"full_name": repository},
                 "pull_request": {"number": 7,
                     "base": {"repo": {"full_name": repository}, "ref": "main", "sha": base},
                     "head": {"repo": {"full_name": "contributor/fork"}, "ref": "fork-fix", "sha": head}}}
        environment = {"GITHUB_REPOSITORY": repository, "GITHUB_SHA": merge,
                       "GITHUB_REF": source["ref"], "GITHUB_EVENT_NAME": "pull_request",
                       "GITHUB_RUN_ID": "17", "GITHUB_RUN_ATTEMPT": "2",
                       "GITHUB_BASE_REF": "main", "GITHUB_HEAD_REF": "fork-fix"}
        with mock.patch.dict(os.environ, environment):
            with mock.patch.object(app_build, "runtime_event", return_value=event):
                # Consumer acceptance must remain narrower than producer builds.
                with self.assertRaisesRegex(RuntimeError, "same-repository"):
                    app_build.runtime_source_context(repository)
                with mock.patch.object(app_build, "runtime_source_context", side_effect=AssertionError("consumer called")) as consumer:
                    with mock.patch.object(driver, "source_context", side_effect=AssertionError("driver policy called")) as driver_context:
                        with mock.patch.object(gate, "git_value", side_effect=[merge, *objects.values(), ""]) as git:
                            with mock.patch.object(gate, "git_blob", side_effect=lambda root, name: {"path": name}):
                                result = gate.capture_source(root)
                consumer.assert_not_called()
                driver_context.assert_not_called()
        self.assertEqual(result["workflow"], source)
        self.assertEqual(result["workflow"]["commit"], merge)
        self.assertNotEqual(result["workflow"]["commit"], head)
        self.assertEqual(result["objects"], objects)
        self.assertEqual(result["files"], [{"path": name} for name in gate.SOURCE_FILES])
        self.assertEqual(git.call_args_list, [mock.call(root, "rev-parse", "HEAD"),
                         *[mock.call(root, "rev-parse", "HEAD:" + path) for path in gate.RUNTIME_INPUTS],
                         mock.call(root, "status", "--porcelain=v1", "--untracked-files=all", "--", *gate.RUNTIME_INPUTS)])

    def test_producer_identity_still_rejects_checkout_drift_dirty_inputs_and_missing_metadata(self):
        root = Path("checkout")
        environment = {"GITHUB_REPOSITORY": "owner/repo", "GITHUB_SHA": "a" * 40,
                       "GITHUB_REF": "refs/pull/7/merge", "GITHUB_EVENT_NAME": "pull_request",
                       "GITHUB_RUN_ID": "17", "GITHUB_RUN_ATTEMPT": "2"}
        cases = (({}, ["b" * 40], "checkout differs"),
                 ({}, ["a" * 40, "d" * 40, "e" * 40, "f" * 40, " M native/source.rs"], "committed inputs"),
                 ({}, ["a" * 40, "missing-object", "e" * 40, "f" * 40], "Git object"),
                 ({"GITHUB_RUN_ATTEMPT": ""}, [], "identity"),
                 ({"GITHUB_SHA": "not-a-commit"}, [], "identity"))
        for changed, values, message in cases:
            with self.subTest(changed=changed, message=message), mock.patch.dict(os.environ, dict(environment, **changed)):
                with mock.patch.object(gate, "git_value", side_effect=values):
                    with mock.patch.object(gate, "git_blob") as blob, self.assertRaisesRegex(RuntimeError, message):
                        gate.capture_source(root)
                    blob.assert_not_called()


class BoundedDiagnosticsTests(HostedFixtureCase):
    def logger_patches(self):
        stack = ExitStack()
        stack.enter_context(mock.patch.dict(gate._run.__globals__, {
            "print_untrusted": mock.Mock(), "annotate": mock.Mock(),
            "annotate_command_failure": mock.Mock(),
        }))
        write_text = Path.write_text
        def windows_write(path, text, **kwargs):
            kwargs["newline"] = "\r\n"
            return write_text(path, text, **kwargs)
        # Exercise Windows final serialization on every hosted helper OS.
        stack.enter_context(mock.patch.object(Path, "write_text", windows_write))
        return stack

    def test_real_logger_redacts_and_bounds_mocked_compiler_output(self):
        # Use the actual existing logger with a mocked command, not a mock of
        # the logger. No local/target process runs in this test on hosted CI.
        with self.temporary() as temporary:
            log = Path(temporary) / "bounded.log"
            token = "ghp_" + "X" * 36
            def output(arguments, **kwargs):
                kwargs["stdout"].write(("ordinary compiler diagnostic\n" * 100000)
                                       + "token=" + token + "\n")
                return subprocess.CompletedProcess(arguments, 0)
            with mock.patch.object(subprocess, "run", side_effect=output), self.logger_patches():
                text = gate.run(["fixture-clang"], log, cwd=Path(temporary), timeout=60)
            self.assertLessEqual(len(text.encode("utf-8")), gate.LOG_LIMIT)
            self.assertLessEqual(log.stat().st_size, gate.LOG_LIMIT + 65536)
            payload = log.read_bytes()
            self.assertEqual(payload, ("Command: ['fixture-clang']\n\n" + text).encode("utf-8"))
            self.assertNotIn(b"\r", payload)
            self.assertNotIn(token.encode("utf-8"), payload)
            self.assertIn("redacted", text)
            self.assertEqual(gate.identity(log, gate.LOG_LIMIT + 65536), {
                "size": len(payload), "sha256": hashlib.sha256(payload).hexdigest(),
            })

    def test_real_logger_preserves_timeout_and_nonzero_status_with_redacted_log(self):
        for mode in ("timeout", "nonzero"):
            with self.subTest(mode=mode), self.temporary() as temporary:
                log = Path(temporary) / "failed.log"
                token = "ghp_" + "X" * 36
                def output(arguments, **kwargs):
                    kwargs["stdout"].write(("ordinary compiler diagnostic\n" * 100000)
                                           + "actual fixture compiler diagnostic\n"
                                           + "token=" + token + "\n")
                    if mode == "timeout":
                        raise subprocess.TimeoutExpired(arguments, 60)
                    return subprocess.CompletedProcess(arguments, 7)
                with mock.patch.object(subprocess, "run", side_effect=output), self.logger_patches():
                    with self.assertRaisesRegex(RuntimeError, "timed out|failed") as failure:
                        gate.run(["fixture-clang"], log, cwd=Path(temporary), timeout=60)
                expected = ("Command timed out after 60 s; see failed.log" if mode == "timeout"
                            else "Command failed (7); see failed.log")
                self.assertEqual(str(failure.exception), expected)
                payload = log.read_bytes()
                self.assertLessEqual(len(payload), gate.LOG_LIMIT + 65536)
                self.assertNotIn(b"\r", payload)
                self.assertNotIn(token.encode("utf-8"), payload)
                self.assertIn(b"actual fixture compiler diagnostic", payload)
                self.assertIn(b"redacted", payload)

    def test_real_logger_bounds_short_and_multibyte_lines_after_crlf_serialization(self):
        for line in ("\n", "\u2603\n"):
            with self.subTest(line=line), self.temporary() as temporary:
                log = Path(temporary) / "unicode.log"
                def output(arguments, **kwargs):
                    kwargs["stdout"].write(line * (gate.LOG_LIMIT // len(line.encode("utf-8")) + 1))
                    return subprocess.CompletedProcess(arguments, 0)
                with mock.patch.object(subprocess, "run", side_effect=output), self.logger_patches():
                    text = gate.run(["fixture-clang"], log, cwd=Path(temporary), timeout=60)
                payload = log.read_bytes()
                self.assertLessEqual(len(text.encode("utf-8")), gate.LOG_LIMIT)
                self.assertLessEqual(len(payload), gate.LOG_LIMIT + 65536)
                self.assertEqual(payload, ("Command: ['fixture-clang']\n\n" + text).encode("utf-8"))
                self.assertNotIn(b"\r", payload)

    def test_gate_logger_hosted_guard_preserves_existing_log_before_delegation(self):
        with self.temporary() as temporary:
            log = Path(temporary) / "existing.log"
            payload = b"existing redacted diagnostic\r\n"
            log.write_bytes(payload)
            with mock.patch.dict(os.environ, {"GITHUB_ACTIONS": "false"}):
                with mock.patch.object(gate, "_run") as delegated:
                    with self.assertRaisesRegex(RuntimeError, "hosted"):
                        gate.run(["fixture-clang"], log, cwd=Path(temporary), timeout=60)
            delegated.assert_not_called()
            self.assertEqual(log.read_bytes(), payload)

    def test_gate_logger_rejects_genuinely_oversized_bytes_without_truncation(self):
        for mode in ("canonical", "transport"):
            with self.subTest(mode=mode), self.temporary() as temporary:
                log = Path(temporary) / "oversized.log"
                limit = gate.LOG_LIMIT + 65536
                payload = b"x" * (limit + 1) if mode == "canonical" else b"\r\n" * (limit + 1)
                def saved_output(_arguments, target, **_kwargs):
                    Path(target).write_bytes(payload)
                    return "fixture output"
                with mock.patch.object(gate, "_run", side_effect=saved_output):
                    with self.assertRaisesRegex(RuntimeError, "byte bound"):
                        gate.run(["fixture-clang"], log, cwd=Path(temporary), timeout=60)
                self.assertEqual(log.read_bytes(), payload)

    def test_owner_header_helper_is_executed_not_reimplemented_in_gate(self):
        # Execute only the short Python orchestration string, with the actual
        # compiler helper mocked. This also catches malformed embedded Python.
        tools, work = Path("ndk-tools"), Path("fresh-work")
        import toolchain_driver_build as driver
        with mock.patch.object(driver, "verify_ndk_flags") as flags:
            with mock.patch.object(sys, "argv", ["-c", str(tools), str(work)]):
                with mock.patch("builtins.print"):
                    exec(gate.FLAGS_SCRIPT, {"__name__": "__main__"})
        flags.assert_called_once_with(tools, work)


if __name__ == "__main__":
    unittest.main()
