#!/usr/bin/env python3
"""Compile the complete Android C ABI suite; never execute or package it.

The two existing native-runtime matrix legs call ``compile`` independently.
Probe binaries and NDK flag objects stay in fresh RUNNER_TEMP scratch. Only
bounded diagnostics and a compile-only identity report enter --output-dir.
Runtime payloads, runtime availability and device evidence are not modified.
"""

import argparse
import hashlib
import os
from pathlib import Path
import re
import struct
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tool/ci"))
sys.path.insert(0, str(ROOT / "scripts"))
from ci_support import LOG_LIMIT, redact, require_hosted_runner, run as _run, write_json
from build_rustc_host import executable
from miri_build_support import ensure_disjoint_build_root
from package_miri_runtime import is_system_library
from app_build import RUNTIME_INPUTS, git_value
from toolchain_driver_build import (
    ABIS, ANDROID_API, NDK_HEADERS, NDK_VERSION, file_identity, git_blob,
    inspect_driver_elf, no_links, read_bytes, require, scratch,
    verify_ndk,
)

TARGETS = {host: (abi, machine) for abi, (host, _, machine) in ABIS.items()}
PAGE_SIZE = 16384
MAX_PROBE_BYTES = 16 * 1024**2
REPORT = "android-toolchain-compile.json"
PROBE_SOURCE = "native/miri_adapter/toolchain_abi_test.c"
SOURCE_FILES = (
    PROBE_SOURCE, "native/miri_adapter/qfli_toolchain.h",
    "native/miri_adapter/qfli_miri.h", "scripts/android_toolchain_gate.py",
    "scripts/toolchain_driver_build.py", "scripts/package_miri_runtime.py",
    "scripts/build_rustc_host.py", "scripts/miri_build_support.py",
    "tool/ci/ci_support.py", "tool/ci/app_build.py",
)
# Execute the actual owner helper in a child only to capture its compiler output
# through the existing bounded/redacted CI logger. No substitute flag constants.
FLAGS_SCRIPT = (
    "import sys\nfrom pathlib import Path\n"
    "from toolchain_driver_build import ABIS, ANDROID_API, verify_ndk_flags\n"
    "from ci_support import require_hosted_runner\n"
    "require_hosted_runner()\n"
    "print('Real NDK header assertions at Android API', ANDROID_API, flush=True)\n"
    "for target, _, _ in ABIS.values():\n"
    "    print('Header target:', target, flush=True)\n"
    "verify_ndk_flags(Path(sys.argv[1]), Path(sys.argv[2]))\n"
    "print('Both target header assertion compilations completed', flush=True)\n"
)


def run(command, log, *, cwd=ROOT, env=None, timeout=3600):
    """Keep shared redaction/status, but serialize gate logs as UTF-8/LF bytes."""
    require_hosted_runner()
    log = Path(log)
    try:
        return _run(command, log, cwd=cwd, env=env, timeout=timeout)
    finally:
        if log.is_file():
            # The shared text writer can expand every LF to CRLF on Windows.
            # Only read headroom doubles; the accepted byte ceiling is unchanged.
            payload = read_bytes(log, 2 * (LOG_LIMIT + 65536)).replace(b"\r\n", b"\n")
            require(len(payload) <= LOG_LIMIT + 65536,
                    "Android gate diagnostic exceeds its byte bound")
            log.write_bytes(payload)


def identity(path, maximum=MAX_PROBE_BYTES):
    payload = read_bytes(path, maximum)
    require(payload, "Android gate input/output is empty: " + Path(path).name)
    return {"size": len(payload), "sha256": hashlib.sha256(payload).hexdigest()}


def capture_source(root):
    """Bind the native producer checkout, including ordinary fork PR merges.

    native-runtime.yml verifies HEAD == GITHUB_SHA; ci_native_runtime.py binds
    that workflow checkout/run, not the PR head. Application runtime selection
    separately rejects forks. Do not apply its consumer policy to compilation.
    """
    source = {key: os.environ.get(variable) for key, variable in (
        ("repository", "GITHUB_REPOSITORY"), ("commit", "GITHUB_SHA"),
        ("ref", "GITHUB_REF"), ("event", "GITHUB_EVENT_NAME"),
        ("runId", "GITHUB_RUN_ID"), ("runAttempt", "GITHUB_RUN_ATTEMPT"))}
    require(all(isinstance(value, str) and value
                and not any(ord(character) < 32 or ord(character) == 127 for character in value)
                for value in source.values())
            and re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", source["repository"])
            and re.fullmatch(r"[0-9a-f]{40}", source["commit"])
            and source["ref"].startswith("refs/")
            and source["event"] in ("pull_request", "push", "workflow_dispatch")
            and re.fullmatch(r"[1-9][0-9]*", source["runId"])
            and re.fullmatch(r"[1-9][0-9]*", source["runAttempt"]),
            "Android gate producer source/run identity is absent or malformed")
    require(git_value(root, "rev-parse", "HEAD") == source["commit"],
            "Android gate checkout differs from the workflow source")
    objects = {path: git_value(root, "rev-parse", "HEAD:" + path) for path in RUNTIME_INPUTS}
    require(all(re.fullmatch(r"[0-9a-f]{40}", value) for value in objects.values()),
            "Android gate producer input Git object is malformed")
    require(not git_value(root, "status", "--porcelain=v1", "--untracked-files=all", "--", *RUNTIME_INPUTS),
            "Android gate source, headers or builder differ from committed inputs")
    return {"workflow": source, "objects": objects,
            "files": [git_blob(root, name) for name in SOURCE_FILES]}


def prepare_directories(root, ndk, work_root, output_dir):
    """Reject aliases, prior outputs and input overlaps before writing anything."""
    root = no_links(Path(root).absolute()).resolve()
    ndk = no_links(Path(ndk).absolute()).resolve()
    work = scratch(work_root).resolve()
    output = no_links(Path(output_dir).absolute()).resolve()
    temporary = no_links(Path(os.environ["RUNNER_TEMP"]).absolute()).resolve()
    logs = root / "build/native-ci/logs"
    if output.is_relative_to(root):
        require(output.is_relative_to(logs) and output != logs,
                "Android gate checkout diagnostics must stay below build/native-ci/logs")
    else:
        require(output.is_relative_to(temporary) and output != temporary,
                "Android gate diagnostics must stay below RUNNER_TEMP or build/native-ci/logs")
        ensure_disjoint_build_root(output, root)
    ensure_disjoint_build_root(work, root, ndk, output)
    ensure_disjoint_build_root(output, ndk, root / "native", root / "scripts")
    require(not work.exists() and not output.exists(),
            "Android gate requires fresh work and diagnostic directories")
    output.mkdir(parents=True, mode=0o700)
    work.mkdir(parents=True, mode=0o700)
    return work, output


def tool_record(tools, selected):
    """Retain LLVM argv[0] aliases while binding their confined actual bytes."""
    tools = Path(tools)
    selected = executable(no_links(Path(selected).parent) / Path(selected).name)
    resolved = selected.resolve(strict=True)
    require(selected.is_relative_to(tools) and resolved.is_relative_to(tools),
            "Android gate tool escapes the verified NDK")
    return {"selectedPath": selected.relative_to(tools).as_posix(),
            "resolvedPath": resolved.relative_to(tools).as_posix(),
            **file_identity(resolved)}


def ndk_record(ndk, tools, compiler, readelf):
    properties = read_bytes(Path(ndk) / "source.properties", 65536)
    headers = []
    for name, digest in NDK_HEADERS.items():
        row = {"path": "sysroot/usr/include/" + name,
               **identity(tools / "sysroot/usr/include" / name)}
        require(row["sha256"] == digest, "Pinned Android userspace header differs: " + name)
        headers.append(row)
    return {"version": NDK_VERSION, "androidApi": ANDROID_API,
            "sourceProperties": {**identity(Path(ndk) / "source.properties", 65536),
                                 "text": properties.decode("utf-8")},
            "headers": headers, "compiler": tool_record(tools, compiler),
            "readelf": tool_record(tools, readelf)}


def inspect_probe_elf(path, native_host):
    """Extend the sole existing PIE reader with C dependency and RELRO checks.

    A RELRO end must be 16-KiB aligned, or cover an isolated writable LOAD.
    Rounding protection to 16 KiB must not cover another LOAD or writable tail.
    This is static layout evidence, not a page-size or execution observation.
    """
    require(native_host in TARGETS, "Unsupported Android gate native host")
    data = read_bytes(path, MAX_PROBE_BYTES)
    abi, machine = TARGETS[native_host]
    observed = inspect_driver_elf(path, abi)
    header = struct.unpack_from("<16sHHIQQQIHHHHHH", data)
    segments = [struct.unpack_from("<IIQQQQQQ", data, header[5] + index * 56)
                for index in range(header[10])]
    loads = [row for row in segments if row[0] == 1]
    dynamic = next(row for row in segments if row[0] == 2)
    entries = []
    for cursor in range(dynamic[2], dynamic[2] + dynamic[5], 16):
        tag, value = struct.unpack_from("<qQ", data, cursor)
        if tag == 0:
            break
        entries.append((tag, value))
    require(any(tag == 24 or tag == 30 and value & 8 or tag == 0x6FFFFFFB and value & 1
                for tag, value in entries), "Android C probe RELRO requires eager binding")
    require(all(row[3] + row[6] < 2**64 and row[1] & 3 != 3 for row in loads),
            "Android C probe has an overflowing or writable executable LOAD")
    ordered = sorted(loads, key=lambda row: row[3])
    require(all(left[3] + left[6] <= right[3]
                and (left[3] + left[6] + PAGE_SIZE - 1) // PAGE_SIZE * PAGE_SIZE
                    <= right[3] // PAGE_SIZE * PAGE_SIZE
                for left, right in zip(ordered, ordered[1:])),
            "Android C probe LOAD ranges share a 16 KiB mapping page")
    stacks = [row for row in segments if row[0] == 0x6474E551]
    require(len(stacks) == 1 and not stacks[0][1] & 1,
            "Android C probe requires a nonexecutable GNU_STACK")
    relros = [row for row in segments if row[0] == 0x6474E552]
    require(len(relros) == 1 and relros[0][5] > 0 and relros[0][6] > 0,
            "Android C probe requires one nonempty GNU_RELRO")
    relro = relros[0]
    start, end = relro[3], relro[3] + relro[6]
    require(end < 2**64, "Android C probe RELRO address overflows")
    containers = [row for row in loads
                  if row[1] & 2 and not row[1] & 1 and row[2] <= relro[2]
                  and relro[2] - row[2] + relro[5] <= row[5]
                  and row[3] + relro[2] - row[2] == start]
    require(len(containers) == 1, "Android C probe RELRO is not mapped in one writable LOAD")
    owner = containers[0]
    rounded_start = start // PAGE_SIZE * PAGE_SIZE
    rounded_end = (end + PAGE_SIZE - 1) // PAGE_SIZE * PAGE_SIZE
    owner_end = owner[3] + owner[6]
    require(start == owner[3] or start % PAGE_SIZE == 0,
            "Android C probe RELRO shares its first 16 KiB page with writable data")
    require(end <= (owner_end + PAGE_SIZE - 1) // PAGE_SIZE * PAGE_SIZE,
            "Android C probe RELRO escapes its LOAD mapping")
    isolated = start == owner[3] and end >= owner_end
    require(end % PAGE_SIZE == 0 or isolated,
            "Android C probe RELRO end is not 16 KiB safe or isolated")
    require(owner_end <= end or end == rounded_end,
            "Android C probe RELRO rounding covers writable data")
    require(all(row is owner or row[6] == 0
                or row[3] + row[6] <= rounded_start or row[3] >= rounded_end for row in loads),
            "Android C probe RELRO rounding covers another LOAD")
    dependencies = observed["dependencies"]
    require(len(dependencies) == len(set(dependencies))
            and {"libc.so", "libdl.so"}.issubset(dependencies)
            and all(is_system_library(name, "android") for name in dependencies),
            "Android C probe requires only resolved public Android system dependencies")
    require(observed["soname"] is None, "Android C probe must not declare a library SONAME")
    require(observed["rpaths"] and all(value in ("$ORIGIN", "${ORIGIN}") for value in observed["rpaths"]),
            "Android C probe must retain only its confined ORIGIN search path")
    return {"class": 64, "machine": machine, "entry": header[4], "pie": True,
            "interpreter": "/system/bin/linker64", "dependencies": dependencies,
            "rpaths": observed["rpaths"],
            "loadSegments": [{"offset": row[2], "virtualAddress": row[3], "flags": row[1],
                              "fileSize": row[5], "memorySize": row[6], "alignment": row[7]}
                             for row in loads],
            "relro": {"start": start, "end": end, "endAligned16KiB": end % PAGE_SIZE == 0,
                      "isolatedLoad": isolated}}


def command_environment(work, root):
    # Do not pass read tokens, compiler overrides, loader paths or ambient flags
    # into clang or the header helper. All executables are selected absolutely.
    return {"PATH": os.defpath, "HOME": str(work), "TMPDIR": str(work),
            "TMP": str(work), "TEMP": str(work), "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8",
            "PYTHONDONTWRITEBYTECODE": "1", "PYTHONPATH": str(Path(root) / "scripts"),
            **{key: os.environ[key] for key in ("GITHUB_ACTIONS", "RUNNER_ENVIRONMENT", "RUNNER_TEMP")}}


def flag_records(work):
    records = {"source": identity(work / "ndk-flags.c"), "objects": []}
    for host, (_, machine) in TARGETS.items():
        path = work / (host + "-flags.o")
        data = read_bytes(path, MAX_PROBE_BYTES)
        require(len(data) >= 64 and data[:7] == b"\x7fELF\x02\x01\x01"
                and struct.unpack_from("<HHI", data, 16) == (1, machine, 1),
                "Missing or wrong-ABI NDK header assertion object: " + host)
        records["objects"].append({"nativeHost": host, "path": path.name, **identity(path)})
    require(len(records["objects"]) == 2, "Both Android header targets are required")
    return records


def dependency_records(tools, native_host, dependencies):
    """Resolve every DT_NEEDED to the selected target's actual API29 NDK stub."""
    records = []
    for name in dependencies:
        path = tools / "sysroot/usr/lib" / native_host / str(ANDROID_API) / name
        data = read_bytes(path, MAX_PROBE_BYTES)
        require(len(data) >= 64 and data[:7] == b"\x7fELF\x02\x01\x01"
                and struct.unpack_from("<HHI", data, 16) == (3, TARGETS[native_host][1], 1),
                "Android dependency has no matching API29 NDK ELF stub: " + name)
        records.append({"name": name, "path": path.relative_to(tools).as_posix(), **identity(path)})
    return records


def compile_probe(native_host, ndk, work_root, output_dir, *, root=ROOT):
    require_hosted_runner()
    require(sys.platform == "linux", "Android C compilation requires a GitHub-hosted Linux runner")
    require(native_host in TARGETS, "Unsupported Android gate native host")
    root = no_links(Path(root).absolute()).resolve()
    ndk = no_links(Path(ndk).absolute()).resolve()
    source = capture_source(root)
    work, output = prepare_directories(root, ndk, work_root, output_dir)
    record = {"schema": 1, "artifactKind": "android-toolchain-c-compile-diagnostic",
              "status": "failed", "nativeHost": native_host, "abi": TARGETS[native_host][0],
              "source": source, "runtimeExecuted": False, "deviceExecuted": False,
              "probeExecuted": False, "runtimePayloadModified": False, "logs": []}
    stage = "ndk-validation"
    environment = command_environment(work, root)

    def command(name, arguments, timeout):
        arguments = [str(value) for value in arguments]
        row = {"path": name + ".log", "command": arguments, "status": "failed"}
        record["logs"].append(row)
        try:
            text = run(arguments, output / row["path"], cwd=root, env=environment, timeout=timeout)
        except BaseException:
            if (output / row["path"]).is_file():
                row.update(identity(output / row["path"], LOG_LIMIT + 65536))
            raise
        row.update(identity(output / row["path"], LOG_LIMIT + 65536), status="success")
        return text

    try:
        # Reuse the actual pinned owner check, including all five raw hashes.
        # A failed pin/header check cannot reach clang or report compilation.
        tools = verify_ndk(ndk)
        stage = "ndk-identity"
        compiler = executable(tools / "bin" / (native_host + str(ANDROID_API) + "-clang"))
        readelf = executable(tools / "bin/llvm-readelf")
        record["ndk"] = ndk_record(ndk, tools, compiler, readelf)
        stage = "clang-version"
        version = command("clang-version", [compiler, "--version"], 60)
        require(version.strip(), "Selected NDK clang did not report its actual version")
        record["ndk"]["clangVersion"] = redact(version)[:16384]
        stage = "ndk-header-assertions"
        command("ndk-header-assertions", [sys.executable, "-c", FLAGS_SCRIPT, tools, work], 180)
        record["headerAssertions"] = flag_records(work)
        stage = "compile-full-c-suite"
        probe = work / ("toolchain_abi_test-" + TARGETS[native_host][0])
        arguments = [compiler, "-std=c11", "-Wall", "-Wextra", "-Werror", "-fPIE", "-pie", "-pthread",
                     "-I", root / "native/miri_adapter", root / PROBE_SOURCE,
                     "-ldl", "-Wl,-z,max-page-size=16384", "-Wl,-z,common-page-size=16384",
                     "-Wl,-z,relro", "-Wl,-z,now", "-Wl,-z,noexecstack", "-Wl,-rpath,$ORIGIN",
                     "-o", probe]
        command("compile-full-c-suite", arguments, 180)
        stage = "elf-layout"
        record["probe"] = {"path": str(probe), **identity(probe),
                           "elf": inspect_probe_elf(probe, native_host)}
        record["ndk"]["dependencyStubs"] = dependency_records(
            tools, native_host, record["probe"]["elf"]["dependencies"])
        stage = "readelf"
        text = command("readelf", [readelf, "-h", "-l", "-d", probe], 60)
        require(text.strip(), "Selected NDK readelf produced no diagnostics")
        stage = "input-stability"
        require(capture_source(root) == source, "Android gate committed source changed during compilation")
        unchanged = ndk_record(ndk, verify_ndk(ndk), compiler, readelf)
        require(all(record["ndk"][key] == value for key, value in unchanged.items()),
                "Android gate NDK inputs changed during compilation")
        require(flag_records(work) == record["headerAssertions"],
                "Android gate header assertion inputs/objects changed")
        require(dependency_records(tools, native_host, record["probe"]["elf"]["dependencies"])
                == record["ndk"]["dependencyStubs"], "Android gate dependency stubs changed")
        require(identity(probe) == {key: record["probe"][key] for key in ("size", "sha256")},
                "Android gate probe changed after inspection")
        record["status"] = "compiled"
        record["completedStage"] = "compile-only"
    except BaseException as error:
        record["failedStage"] = stage
        record["error"] = redact(str(error))[-4096:]
        raise
    finally:
        # No C binary, object or native library is copied into diagnostic uploads.
        write_json(output / REPORT, record)
    return record


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    stages = parser.add_subparsers(dest="stage", required=True)
    compile_parser = stages.add_parser("compile", help="compile only; never execute the C ABI suite")
    compile_parser.add_argument("--native-host", required=True, choices=tuple(TARGETS))
    compile_parser.add_argument("--ndk", required=True, type=Path)
    compile_parser.add_argument("--work-root", required=True, type=Path)
    compile_parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args(argv)
    compile_probe(args.native_host, args.ndk, args.work_root, args.output_dir)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (RuntimeError, ValueError, OSError) as failure:
        print("Android C compile gate failed: " + redact(str(failure))[-4096:], file=sys.stderr)
        raise SystemExit(1)
