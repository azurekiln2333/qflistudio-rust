#!/usr/bin/env python3
"""Build the Rust Android PIE and verify its one module-local build receipt.

All executable modes require GitHub-hosted runners. prepare-lock resolves only
in fresh runner scratch; it never changes the checkout. build requires committed
source/lock/header inputs and actual matching native producer bytes. This module
contains no runtime or receipt fallback for an undelivered ABI or executable.
"""

import argparse
from dataclasses import dataclass, field
import hashlib
import json
import mmap
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import struct
import subprocess
import sys
import tomllib

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(ROOT / "tool/ci"))
sys.path.insert(0, str(SCRIPTS))
from ci_support import require_hosted_runner, sha256, write_json
from app_build import (
    RUNTIME_INPUTS, git_value, runtime_source_context,
    validate_runtime_selection_source, verify_runtime_payload,
)
from inspect_rust_catalog_hap import declared_symbols, verify_exported_symbols
from miri_build_support import RUST_COMMIT, RUST_VERSION, ensure_disjoint_build_root
from package_miri_runtime import inspect_elf, is_system_library

CONTRACT_SHA = "67b384e0be946af43796852ceb920f15ee0b5c42"
DRIVER_SOURCE = "native/toolchain_driver"
DRIVER = "libqfli_toolchain.so"
RECEIPT = "native-driver-build.json"
NDK_VERSION = "27.0.12077973"
ANDROID_API = 29
MAX_RECEIPT_BYTES = 1024 * 1024
MAX_NATIVE_BYTES = 2 * 1024**3
ABIS = {"arm64-v8a": ("aarch64-linux-android", "android-arm64", 183),
        "x86_64": ("x86_64-linux-android", "android-x64", 62)}
HEADERS = ("native/miri_adapter/qfli_miri.h", "native/miri_adapter/qfli_toolchain.h")
EXTENSION_SYMBOLS = ("qfli_miri_create_analysis_with_project", "qfli_miri_create_snapshot_run",
                     "qfli_miri_toolchain_output_status")
# Raw pinned NDK r27 header bytes inspected in the task's native-driver-plan.md.
NDK_HEADERS = {
    "aarch64-linux-android/asm/fcntl.h": "033e0650290b368ffa97c2f72c1fa670b17462a29cda067bc8cc95423d1e117d",
    "asm-generic/fcntl.h": "0344cc9d595fd81deb2c0bdce745c189448f7955ffc0618ffc7be20bbfd4b509",
    "fcntl.h": "3e0e891735353f47be85b14f8ee549b42cef4b4c3282395ecc0cbccf2a8f993c",
    "linux/fcntl.h": "21ce1e24e5774fcd09e74be221d7c4409dbaef727f1f5c38b898a29aca4859ee",
    "x86_64-linux-android/asm/fcntl.h": "6c9355fe91c426182946518feb76bd73ea6264a6969deb1bfd66222bfa2b436d",
}
DEPENDENCIES = {"serde": ("1.0.228", "9a8e94ea7f378bd32cbbd37198a4a91436180c5bb472411e48b5ec2e2124ae9e"),
                "serde_json": ("1.0.149", "83fc039473c5595ace860d8c4fafa220ff474b3fc6bfdb4293327f1a37e94d86"),
                "libc": ("0.2.186", "68ab91017fe16c622486840e4c83c9a37afeff978bd239b5293d61ece587de66")}
LIMIT_RANGES = {
    "assetBytes": (0, 2147483648), "assetFiles": (0, 100000),
    "stdinBytes": (0, 1048576), "argvCount": (0, 64), "argvBytes": (0, 16384),
    "timeoutMs": (1000, 120000), "eventLineBytes": (1024, 65536),
    "retainedOutputBytes": (1024, 131072), "artifactBytes": (0, 33554432), "artifactFiles": (0, 64),
}
RECEIPT_KEYS = {"schema", "artifactKind", "status", "contractSha", "source", "sourceObjects",
                "driverSource", "nativeRuntimeSourceSha256", "nativeProducer", "toolchain", "abis",
                "runtimeExecuted", "deviceExecuted"}


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def linked(path):
    return path.is_symlink() or getattr(path, "is_junction", lambda: False)()


def no_links(path):
    path = Path(path)
    for cursor in (path, *path.parents):
        require(not linked(cursor), "Driver input/output traverses a link")
    return path


def regular(path, maximum=None):
    path = no_links(path)
    info = path.stat()
    require(stat.S_ISREG(info.st_mode), "Driver input must be a regular file: " + path.name)
    if maximum is not None:
        require(info.st_size <= maximum, "Driver input exceeds its byte bound: " + path.name)
    return info


def read_bytes(path, maximum):
    regular(path, maximum)
    with Path(path).open("rb") as stream:
        before = os.fstat(stream.fileno())
        require(stat.S_ISREG(before.st_mode), "Driver input changed type while reading")
        payload = stream.read(maximum + 1)
        after = os.fstat(stream.fileno())
    require(len(payload) <= maximum and len(payload) == before.st_size == after.st_size
            and (before.st_dev, before.st_ino, before.st_mtime_ns)
                == (after.st_dev, after.st_ino, after.st_mtime_ns), "Driver input changed while reading")
    return payload


def json_input(path, maximum=MAX_RECEIPT_BYTES):
    def pairs(rows):
        result = {}
        for key, value in rows:
            require(key not in result, "Duplicate decoded driver record key")
            result[key] = value
        return result

    def reject_number(_):
        raise RuntimeError("Noninteger JSON number in driver build input")

    try:
        payload = read_bytes(path, maximum)
        require(not payload.startswith(b"\xef\xbb\xbf"), "Driver record BOM is forbidden")
        value = json.loads(payload.decode("utf-8"), object_pairs_hook=pairs,
                           parse_float=reject_number, parse_constant=reject_number)
    except (UnicodeError, ValueError, RecursionError) as error:
        raise RuntimeError("Driver build JSON is invalid") from error
    require(isinstance(value, dict), "Driver build input must be a JSON object")
    return value


def exact_keys(value, expected, label):
    require(isinstance(value, dict) and set(value) == set(expected), "Driver record fields differ: " + label)


def require_same_record(actual, expected):
    """JSON equality must not treat true as integer 1, including nested fields."""
    if type(actual) is not type(expected):
        raise RuntimeError("Driver receipt JSON value type differs")
    if isinstance(expected, dict):
        exact_keys(actual, expected, "nested receipt")
        for key in expected:
            require_same_record(actual[key], expected[key])
    elif isinstance(expected, list):
        require(len(actual) == len(expected), "Driver receipt inventory length differs")
        for left, right in zip(actual, expected):
            require_same_record(left, right)
    else:
        require(actual == expected, "Driver build receipt differs from source/runtime/ABI/byte identity")


def scratch(path):
    require_hosted_runner()
    path = no_links(Path(path).absolute())
    runner_temp = no_links(Path(os.environ["RUNNER_TEMP"]).absolute()).resolve()
    require(path.resolve().is_relative_to(runner_temp) and path.resolve() != runner_temp,
            "Driver stage/work directory must stay below RUNNER_TEMP")
    return path


def file_identity(path):
    info = regular(path, MAX_NATIVE_BYTES)
    require(info.st_size > 0, "Native driver/runtime file is empty")
    return {"size": info.st_size, "sha256": sha256(path)}


def git_blob(root, relative):
    regular(Path(root) / relative, 16 * 1024**2)
    blob = git_value(root, "rev-parse", "HEAD:" + relative)
    require(re.fullmatch(r"[0-9a-f]{40}", blob), "Missing committed driver input")
    committed = subprocess.check_output(["git", "show", "HEAD:" + relative], cwd=root)
    # Hash-bound source may not be changed by checkout line endings or an edit.
    require((Path(root) / relative).read_bytes() == committed, "Driver source differs from committed bytes: " + relative)
    return {"path": relative, "blob": blob, "sha256": hashlib.sha256(committed).hexdigest()}


def source_context(root):
    require(git_value(root, "rev-parse", "HEAD") == os.environ.get("GITHUB_SHA"),
            "Driver checkout differs from the workflow source")
    context = runtime_source_context(os.environ.get("GITHUB_REPOSITORY"))
    source = {name: context[name] for name in ("repository", "commit", "ref", "event", "runId", "runAttempt")}
    objects = {path: git_value(root, "rev-parse", "HEAD:" + path) for path in RUNTIME_INPUTS}
    require(not git_value(root, "status", "--porcelain=v1", "--untracked-files=all", "--",
                          *RUNTIME_INPUTS),
            "Driver source, headers or builder differ from committed inputs")
    return source, objects


def driver_source_record(root):
    root = Path(root)
    require((root / DRIVER_SOURCE / "src/main.rs").is_file(),
            "Real native driver executable entry has not been delivered")
    tree = git_value(root, "rev-parse", "HEAD:" + DRIVER_SOURCE)
    require(re.fullmatch(r"[0-9a-f]{40}", tree), "Driver source tree is not committed")
    lock = root / DRIVER_SOURCE / "Cargo.lock"
    verify_lock(lock, root / "native/miri_adapter/Cargo.lock")
    header_records = [git_blob(root, name) for name in HEADERS]
    extension_text = read_bytes(root / HEADERS[1], 65536).decode("utf-8")
    require(set(EXTENSION_SYMBOLS).issubset(declared_symbols(extension_text)),
            "Approved additive toolchain ABI header has not been delivered")
    return {"path": DRIVER_SOURCE, "tree": tree,
            "cargoLock": git_blob(root, DRIVER_SOURCE + "/Cargo.lock"),
            "headers": header_records,
            "buildScript": git_blob(root, "scripts/toolchain_driver_build.py")}


def verify_lock(path, reference):
    """Every registry package must reuse an exact existing reviewed lock input."""
    candidate = tomllib.loads(read_bytes(path, 1024**2).decode("utf-8"))
    baseline = tomllib.loads(read_bytes(reference, 1024**2).decode("utf-8"))
    allowed = {(row["name"], row["version"], row.get("source"), row.get("checksum"))
               for row in baseline.get("package", []) if "source" in row}
    rows = candidate.get("package", [])
    require(isinstance(rows, list) and rows, "Driver Cargo lockfile is empty")
    identities = [(row.get("name"), row.get("version")) for row in rows]
    require(len(identities) == len(set(identities)), "Duplicate driver lock package")
    roots = [row for row in rows if "source" not in row]
    require(len(roots) == 1 and roots[0].get("name") == "qfli_toolchain_driver",
            "Driver lockfile contains an unexpected path package")
    for row in rows:
        if "source" in row:
            require((row.get("name"), row.get("version"), row.get("source"), row.get("checksum")) in allowed,
                    "Driver dependency is not an exact pinned adapter-lock input")
    for name, (version, checksum) in DEPENDENCIES.items():
        selected = [row for row in rows if row.get("name") == name]
        require(len(selected) == 1 and selected[0].get("version") == version
                and selected[0].get("checksum") == checksum, "Driver dependency pin differs: " + name)
    return candidate


def verify_manifest_inputs(stage):
    """Read generated metadata without replacing Core's canonical generator."""
    manifest = json_input(stage / "assets/qfli-toolchain/manifest.json", 32 * 1024**2)
    capabilities = json_input(stage / "assets/qfli-toolchain/capabilities.json", 16384)
    require(manifest.get("schema") == 1 and manifest.get("packageName") == "com.azurekiln.qfli.rust.toolchain"
            and manifest.get("platform") == "android" and manifest.get("capabilities") == capabilities,
            "Driver manifest/capability input differs")
    limits = manifest.get("limits")
    exact_keys(limits, LIMIT_RANGES, "compiled limits")
    for name, (minimum, maximum) in LIMIT_RANGES.items():
        require(type(limits[name]) is int and minimum <= limits[name] <= maximum, "Invalid driver limit: " + name)
    # Nonempty profiles need a later accepted Core/Next integration receipt.
    # This build stage cannot authorize them from self-asserted stage metadata.
    require(manifest.get("actions") == [] and manifest.get("commands") == {},
            "Nonempty driver profiles require the Core/Next integration gate")
    profiles = capabilities.get("platforms")
    exact_keys(profiles, ("android", "ohos"), "capability profiles")
    require(capabilities.get("language") == "rust" and capabilities.get("languages") == ["rust"],
            "Driver capability language differs")
    for profile in profiles.values():
        require(isinstance(profile, dict) and profile.get("actions") == [] and profile.get("commands") == {}
                and profile.get("delivery") == "none" and profile.get("nestedPath") is False,
                "Nonempty driver profiles require the Core/Next integration gate")
    return manifest, limits


def verify_runtime_inputs(stage, selection, objects):
    saved = json_input(stage / "native-runtime-source.json")
    require(saved == selection, "Driver runtime selector differs from the module input")
    validate_runtime_selection_source(selection)
    require(selection.get("inputCompatibility") == {"method": "exact_git_objects", "objects": objects},
            "Driver runtime native/scripts/workflow objects differ")
    manifests = {}
    def unreadable(error):
        raise RuntimeError("Cannot inventory complete native producer payload") from error
    roots = no_links(stage / "native-runtime")
    require(roots.is_dir() and {path.name for path in roots.iterdir()} == {row[1] for row in ABIS.values()},
            "Driver runtime root must contain exactly both selected ABI payloads")
    for abi, (_, key, _) in ABIS.items():
        payload = no_links(stage / "native-runtime" / key)
        require(payload.is_dir(), "Driver original native producer root is missing")
        count, total = 0, 0
        for folder, directories, files in os.walk(payload, followlinks=False, onerror=unreadable):
            for name in directories:
                require(not linked(Path(folder) / name), "Driver runtime tree contains linked directory")
            for name in files:
                info = regular(Path(folder) / name)
                count += 1
                total += info.st_size
                require(count <= 50000 and total <= 4 * 1024**3, "Driver runtime payload exceeds its bound")
        manifests[abi] = verify_runtime_payload(payload, key, selection)
    return manifests


def generated_config(abi, manifest, limits, runtime):
    backends = [row for row in runtime["nativeLibraries"] if row.get("role") == "backend"]
    require(len(backends) == 1, "Driver requires one exact native backend")
    backend = backends[0]["path"]
    require(re.fullmatch(r"lib[A-Za-z0-9][A-Za-z0-9+._-]{0,119}\.so", backend),
            "Driver backend must be an installed native basename")
    config = {"abi": abi, "backendFile": backend, "sysrootRelativePath": "sysroot",
              "limits": limits, "actions": manifest["actions"]}
    # This is internal compiled configuration, never capability canonical bytes.
    payload = (json.dumps(config, sort_keys=True, separators=(",", ":"), ensure_ascii=True) + "\n").encode("ascii")
    return config, payload


def inspect_driver_elf(path, abi):
    """Use the existing ELF reader after validating bounded PIE-specific tables."""
    info = regular(path, MAX_NATIVE_BYTES)
    require(info.st_size >= 64, "Truncated native driver ELF")
    with Path(path).open("rb") as stream, mmap.mmap(stream.fileno(), 0, access=mmap.ACCESS_READ) as data:
        require(data[:7] == b"\x7fELF\x02\x01\x01", "Driver must be ELF64 little endian")
        header = struct.unpack_from("<16sHHIQQQIHHHHHH", data)
        require(header[1] == 3 and header[2] == ABIS[abi][2] and header[3] == 1
                and header[8] == 64 and header[9] == 56 and 1 <= header[10] <= 4096
                and header[5] >= 64 and header[5] + header[10] * 56 <= len(data), "Driver ELF header/machine differs")
        segments = [struct.unpack_from("<IIQQQQQQ", data, header[5] + index * 56) for index in range(header[10])]
        for row in segments:
            require(row[2] <= len(data) and row[5] <= len(data) - row[2] and row[5] <= row[6],
                    "Driver ELF segment escapes file")
        loads = [row for row in segments if row[0] == 1]
        require(loads and all(row[7] >= 16384 and row[7] & (row[7] - 1) == 0
                             and row[2] % row[7] == row[3] % row[7] for row in loads), "Driver lacks 16 KiB PT_LOAD alignment")
        require(header[4] != 0 and any(row[1] & 1 and row[3] <= header[4] < row[3] + row[5] for row in loads),
                "Driver has no file-backed executable entry")
        require([bytes(data[row[2]:row[2] + row[5]]) for row in segments if row[0] == 3]
                == [b"/system/bin/linker64\0"], "Driver Android interpreter differs")
        dynamics = [row for row in segments if row[0] == 2]
        require(len(dynamics) == 1 and 16 <= dynamics[0][5] <= 1024**2 and dynamics[0][5] % 16 == 0,
                "Driver dynamic section is invalid")
        dynamic = dynamics[0]
        require(any(row[2] <= dynamic[2] and dynamic[2] - row[2] + dynamic[5] <= row[5]
                    and row[3] + dynamic[2] - row[2] == dynamic[3] for row in loads), "Driver dynamic section is unmapped")
        entries = []
        for cursor in range(dynamic[2], dynamic[2] + dynamic[5], 16):
            tag, value = struct.unpack_from("<qQ", data, cursor)
            if tag == 0:
                break
            entries.append((tag, value))
        else:
            raise RuntimeError("Driver dynamic section lacks DT_NULL")
        require(any(tag == 0x6FFFFFFB and value & 0x08000000 for tag, value in entries), "Driver lacks DF_1_PIE")
        require(not any(tag == 22 or tag == 30 and value & 4 for tag, value in entries), "Driver has text relocations")
        pointers = [value for tag, value in entries if tag == 5]
        sizes = [value for tag, value in entries if tag == 10]
        require(len(pointers) == len(sizes) == 1 and sizes[0] > 0, "Driver dynamic strings invalid")
        containers = [row for row in loads if row[3] <= pointers[0] and pointers[0] - row[3] + sizes[0] <= row[5]]
        require(containers, "Driver strings are not file-backed")
        start = containers[0][2] + pointers[0] - containers[0][3]
        for tag, value in entries:
            if tag in (1, 14, 15, 29):
                require(value < sizes[0] and data.find(b"\0", start + value, start + sizes[0]) >= 0,
                        "Driver ELF dynamic string is invalid")
        observed = inspect_elf(data)
    require(observed["soname"] in (None, DRIVER), "Driver SONAME differs")
    require(all(value in ("$ORIGIN", "${ORIGIN}") for value in observed["rpaths"]), "Driver linker path escapes native directory")
    require(all("/" not in name and "\\" not in name for name in observed["dependencies"]), "Driver dependency is not a basename")
    return observed


def abi_record(stage, abi, manifest, limits, runtime, *, root=ROOT):
    _, key, _ = ABIS[abi]
    payload = stage / "native-runtime" / key
    config, config_bytes = generated_config(abi, manifest, limits, runtime)
    native = sorted(({"file": row["path"], "size": row["size"], "sha256": row["sha256"], "role": row["role"]}
                     for row in runtime["nativeLibraries"]), key=lambda row: row["file"])
    require(len({row["file"] for row in native}) == len(native), "Duplicate native runtime basename")
    driver_path = stage / "jniLibs" / abi / DRIVER
    observed = inspect_driver_elf(driver_path, abi)
    require(all(is_system_library(name, "android") or name in {row["file"] for row in native}
                for name in observed["dependencies"]), "Driver native dependency is not selected by the producer")
    adapter_rows = [row for row in native if row["role"] == "adapter"]
    require(len(adapter_rows) == 1 and adapter_rows[0]["file"] == "libqfli_miri.so", "Driver adapter identity differs")
    adapter = payload / "native/build/runtime" / key / adapter_rows[0]["file"]
    regular(adapter, MAX_NATIVE_BYTES)
    with adapter.open("rb") as stream, mmap.mmap(stream.fileno(), 0, access=mmap.ACCESS_READ) as data:
        verify_exported_symbols(data, adapter.name, tuple(dict.fromkeys(
            (*declared_symbols(read_bytes(Path(root) / HEADERS[0], 65536).decode("utf-8")), *EXTENSION_SYMBOLS))))
    marker = b"QFLI_TOOLCHAIN_CONFIG_V1\0" + config_bytes + b"\0QFLI_TOOLCHAIN_CONFIG_END"
    with driver_path.open("rb") as stream, mmap.mmap(stream.fileno(), 0, access=mmap.ACCESS_READ) as data:
        offset = data.find(marker)
        require(offset >= 0 and data.find(marker, offset + 1) < 0,
                "Driver lacks its unique compiled configuration binding")
    return {"target": ABIS[abi][0], "driver": {"path": f"jniLibs/{abi}/{DRIVER}", **file_identity(driver_path)},
            "generatedConfigSha256": hashlib.sha256(config_bytes).hexdigest(), "backendFile": config["backendFile"],
            "runtimeManifestSha256": sha256(payload / "assets/miri" / f"manifest.{key}.json"),
            "compilerBuildSha256": sha256(payload / "build-info/compiler-build.json"),
            "adapterBuildSha256": sha256(payload / "build-info/adapter-build.json"),
            "guestBuildSha256": sha256(payload / "build-info/miri-sysroot.json"), "nativeLibraries": native}


def expected_receipt(stage, selection, *, root=ROOT):
    source, objects = source_context(root)
    sources = driver_source_record(root)
    manifest, limits = verify_manifest_inputs(stage)
    runtimes = verify_runtime_inputs(stage, selection, objects)
    return {"schema": 1, "artifactKind": "rust_android_native_driver_build", "status": "built_not_executed",
            "contractSha": CONTRACT_SHA, "source": source, "sourceObjects": objects, "driverSource": sources,
            "nativeRuntimeSourceSha256": sha256(stage / "native-runtime-source.json"),
            "nativeProducer": {name: selection[name] for name in ("runId", "runAttempt", "sourceCommit")},
            "toolchain": {"rustVersion": RUST_VERSION, "rustCommit": RUST_COMMIT, "ndkVersion": NDK_VERSION,
                          "androidApi": ANDROID_API, "ndkHeaders": [{"path": path, "sha256": digest}
                          for path, digest in sorted(NDK_HEADERS.items())], "compiledLimits": limits},
            "abis": {abi: abi_record(stage, abi, manifest, limits, runtimes[abi], root=root) for abi in ABIS},
            "runtimeExecuted": False, "deviceExecuted": False}


def verify_driver_build(stage, selection, *, root=ROOT):
    """Return the complete validated single receipt; never repair it or copy inputs."""
    require_hosted_runner()
    stage = scratch(stage)
    require(stage.is_dir(), "Driver stage is missing")
    record = json_input(stage / RECEIPT)
    exact_keys(record, RECEIPT_KEYS, "receipt")
    require(type(record["schema"]) is int and record["schema"] == 1
            and record["runtimeExecuted"] is False and record["deviceExecuted"] is False,
            "Driver receipt cannot claim unexecuted acceptance")
    expected = expected_receipt(stage, selection, root=root)
    require_same_record(record, expected)
    return record


def pinned_toolchain(toolchain):
    require_hosted_runner()
    toolchain = no_links(Path(toolchain).absolute())
    rustc, cargo = toolchain / "bin/rustc", toolchain / "bin/cargo"
    for path in (rustc, cargo):
        require(path.is_file() and os.access(path, os.X_OK), "Prepared executable Rust toolchain is missing")
    result = subprocess.run([str(rustc), "-vV"], check=True, capture_output=True, text=True, timeout=30)
    fields = dict(line.split(": ", 1) for line in result.stdout.splitlines() if ": " in line)
    require(fields.get("release") == RUST_VERSION and fields.get("commit-hash") == RUST_COMMIT,
            "Driver requires the pinned Rust compiler")
    return rustc, cargo


def command_environment(work, toolchain):
    env = {key: value for key, value in os.environ.items() if key not in
           ("GH_TOKEN", "GITHUB_TOKEN", "RUSTFLAGS", "CARGO_ENCODED_RUSTFLAGS", "RUSTC", "RUSTC_WRAPPER", "RUSTC_WORKSPACE_WRAPPER")}
    env.update(CARGO_HOME=str(work / "cargo-home"), CARGO_TARGET_DIR=str(work / "target"),
               PATH=str(Path(toolchain) / "bin") + os.pathsep + env.get("PATH", ""), PYTHONDONTWRITEBYTECODE="1")
    return env


@dataclass(frozen=True)
class DriverSourceFile:
    path: str
    mode: str
    blob: str
    size: int
    sha256: str
    raw_bytes: bytes = field(repr=False)


@dataclass(frozen=True)
class DriverSourceIdentity:
    """In-memory committed input fence, not a receipt or a scratch baseline."""
    root: Path
    commit: str
    tree: str
    objects: tuple
    files: tuple


def _verify_source_tree(source, expected):
    source = no_links(Path(source).absolute())
    require(source.is_dir(), "Driver source tree is missing")
    files, directories = set(), set()

    def unreadable(error):
        raise RuntimeError("Cannot inventory complete driver source tree") from error

    for folder, children, leaves in os.walk(source, followlinks=False, onerror=unreadable):
        for name in children:
            path = no_links(Path(folder) / name)
            require(path.is_dir(), "Driver source directory changed type")
            directories.add(path.relative_to(source).as_posix())
        for name in leaves:
            path = no_links(Path(folder) / name)
            info = regular(path, 16 * 1024**2)
            require(info.st_nlink == 1, "Linked driver source file is forbidden")
            files.add(path.relative_to(source).as_posix())
    expected_files = {row.path for row in expected.files}
    expected_directories = {parent.as_posix() for row in expected.files
                            for parent in PurePosixPath(row.path).parents if parent != PurePosixPath(".")}
    require(files == expected_files and directories == expected_directories,
            "Driver source inventory differs from committed inputs")
    for row in expected.files:
        path = source / row.path
        require(read_bytes(path, 16 * 1024**2) == row.raw_bytes,
                "Driver source bytes differ from committed inputs: " + row.path)
        if os.name != "nt":
            require(bool(path.stat().st_mode & 0o111) == (row.mode == "100755"),
                    "Driver source executable mode differs from committed inputs: " + row.path)


def _verify_driver_checkout(root, expected):
    require(isinstance(expected, DriverSourceIdentity), "Captured driver source identity is required")
    root = no_links(Path(root).absolute()).resolve()
    require(root == expected.root and git_value(root, "rev-parse", "HEAD") == expected.commit
            and os.environ.get("GITHUB_SHA") == expected.commit,
            "Driver checkout differs from captured workflow source")
    require(git_value(root, "rev-parse", "HEAD:" + DRIVER_SOURCE) == expected.tree
            and tuple((path, git_value(root, "rev-parse", "HEAD:" + path)) for path in RUNTIME_INPUTS)
                == expected.objects, "Driver input Git objects differ from captured source")
    require(not git_value(root, "status", "--porcelain=v1", "--untracked-files=all", "--", *RUNTIME_INPUTS),
            "Driver source, headers or builder differ from committed inputs")
    _verify_source_tree(root / DRIVER_SOURCE, expected)


def capture_driver_source(root):
    """Capture exact committed crate bytes for producer tests or the real build.

    This raw checkout fence admits ordinary fork PR producers. Release callers
    must still apply their existing source_context/driver_source_record policy.
    Capture once before commands; never replace it with a later scratch scan.
    """
    require_hosted_runner()
    root = no_links(Path(root).absolute()).resolve()
    commit = git_value(root, "rev-parse", "HEAD")
    require(re.fullmatch(r"[0-9a-f]{40}", commit) and commit == os.environ.get("GITHUB_SHA"),
            "Driver checkout differs from the workflow source")
    objects = tuple((path, git_value(root, "rev-parse", "HEAD:" + path)) for path in RUNTIME_INPUTS)
    tree = git_value(root, "rev-parse", "HEAD:" + DRIVER_SOURCE)
    require(re.fullmatch(r"[0-9a-f]{40}", tree)
            and all(re.fullmatch(r"[0-9a-f]{40}", value) for _, value in objects),
            "Driver source Git object is malformed")
    listing = subprocess.check_output(["git", "ls-tree", "-r", "-z", "--full-tree", tree], cwd=root)
    require(listing and listing.endswith(b"\0"), "Committed driver source inventory is empty or malformed")
    files = []
    seen = set()
    for entry in listing[:-1].split(b"\0"):
        metadata, separator, name = entry.partition(b"\t")
        fields = metadata.split()
        require(separator and len(fields) == 3, "Committed driver source entry is malformed")
        mode, kind, blob = (value.decode("ascii") for value in fields)
        name = name.decode("utf-8")
        path = PurePosixPath(name)
        require(mode in ("100644", "100755") and kind == "blob"
                and re.fullmatch(r"[0-9a-f]{40}", blob), "Committed driver source contains a link or non-file")
        require(name and not path.is_absolute() and name == path.as_posix()
                and not any(part in (".", "..") for part in path.parts)
                and "\\" not in name and ":" not in name
                and not any(ord(character) < 32 or ord(character) == 127 for character in name)
                and name not in seen, "Committed driver source path is unsafe or duplicated")
        seen.add(name)
        record = git_blob(root, DRIVER_SOURCE + "/" + name)
        payload = read_bytes(root / DRIVER_SOURCE / name, 16 * 1024**2)
        require(record["blob"] == blob and hashlib.sha256(payload).hexdigest() == record["sha256"],
                "Driver source changed during committed capture: " + name)
        files.append(DriverSourceFile(name, mode, blob, len(payload), record["sha256"], payload))
    require({"Cargo.toml", "Cargo.lock", "src/lib.rs", "src/main.rs"}.issubset(seen),
            "Committed driver crate, lock or executable source is missing")
    expected = DriverSourceIdentity(root, commit, tree, objects, tuple(sorted(files, key=lambda row: row.path)))
    _verify_driver_checkout(root, expected)
    verify_lock(root / DRIVER_SOURCE / "Cargo.lock", root / "native/miri_adapter/Cargo.lock")
    return expected


def verify_staged_source(root, source, expected):
    """Verify checkout and the closed scratch tree against one captured identity."""
    require_hosted_runner()
    source = scratch(source)
    ensure_disjoint_build_root(source, root)
    _verify_driver_checkout(root, expected)
    _verify_source_tree(source, expected)


def stage_source(root, work, *, expected=None):
    """Copy only an exact committed crate into a fresh work/source directory.

    The existing work directory may contain external cache/target/NDK outputs.
    The source child must be absent and its complete inventory stays closed.
    """
    require_hosted_runner()
    work = scratch(work)
    ensure_disjoint_build_root(work, root)
    require(work.is_dir(), "Driver staging work directory is missing")
    destination = no_links(work / "source")
    require(not destination.exists(), "Driver staged source must be fresh")
    if expected is None:
        expected = capture_driver_source(root)
    _verify_driver_checkout(root, expected)
    shutil.copytree(Path(root) / DRIVER_SOURCE, destination)
    verify_staged_source(root, destination, expected)
    return destination


def _stage_candidate_source(root, work):
    """Legacy candidate-lock copy; never an accepted committed-source fence."""
    source = Path(root) / DRIVER_SOURCE
    require(source.is_dir() and not linked(source), "Driver crate source is missing")
    for folder, directories, files in os.walk(source, followlinks=False):
        require(all(not linked(Path(folder) / name) for name in directories + files), "Linked driver source is forbidden")
    destination = work / "source"
    shutil.copytree(source, destination)
    return destination


def prepare_lock(toolchain, work_root, *, root=ROOT):
    """Create and validate a candidate lock on a hosted runner, in scratch.

    The parser-test workflow can run Cargo against the returned scratch source
    with `--locked --offline`, then publish the lock text from its logs for
    coordinator review. This function never edits the checkout or receipt.
    """
    require_hosted_runner()
    work = scratch(work_root)
    toolchain = Path(toolchain).resolve()
    require(toolchain.is_absolute() and toolchain.is_dir(), "Prepared pinned Rust toolchain is required")
    ensure_disjoint_build_root(work, root, toolchain)
    require(not work.exists(), "Driver lock work root must be fresh")
    _, cargo = pinned_toolchain(toolchain)
    work.mkdir(parents=True)
    source = _stage_candidate_source(root, work)
    baseline = Path(root) / "native/miri_adapter/Cargo.lock"
    environment = command_environment(work, toolchain)
    # Seed Cargo with the reviewed graph, but resolve ONLY this standalone
    # crate. The adapter manifest requires a separately staged ../miri source
    # tree and is deliberately not used by this lightweight parser procedure.
    shutil.copyfile(baseline, source / "Cargo.lock")
    # Full metadata performs ordinary lock-preserving resolution for the
    # standalone crate. --no-deps does not rewrite the seeded adapter graph
    # (hosted run 47201917950). Resolution may populate this isolated cache,
    # but builds nothing; every selected identity is checked before acceptance.
    # No lock bytes are synthesized by this helper.
    subprocess.run([str(cargo), "metadata", "--manifest-path", str(source / "Cargo.toml"),
                    "--format-version=1"],
                   env=environment, cwd=source, check=True, stdout=subprocess.DEVNULL, timeout=300)
    lock = source / "Cargo.lock"
    verify_lock(lock, baseline)
    subprocess.run([str(cargo), "fetch", "--locked", "--manifest-path", str(source / "Cargo.toml")],
                   env=environment, cwd=source, check=True, timeout=600)
    subprocess.run([str(cargo), "metadata", "--manifest-path", str(source / "Cargo.toml"),
                    "--format-version=1", "--locked", "--offline"],
                   env=environment, cwd=source, check=True, stdout=subprocess.DEVNULL, timeout=300)
    return lock


def verify_ndk(ndk):
    ndk = no_links(Path(ndk).absolute())
    properties = read_bytes(ndk / "source.properties", 65536).decode("utf-8")
    require(re.search(r"(?m)^Pkg.Revision\s*=\s*" + re.escape(NDK_VERSION) + r"\s*$", properties),
            "Driver requires pinned NDK " + NDK_VERSION)
    tools = ndk / "toolchains/llvm/prebuilt/linux-x86_64"
    include = tools / "sysroot/usr/include"
    for name, digest in NDK_HEADERS.items():
        require(sha256(no_links(include / name)) == digest, "Pinned Android userspace header differs: " + name)
    require((tools / "bin/llvm-readelf").is_file(), "Prepared Linux NDK tools are missing")
    return tools


def verify_ndk_flags(tools, work):
    """Compile assertions with each real target's headers; never run a probe binary."""
    source = work / "ndk-flags.c"
    source.write_text(
        "#define _GNU_SOURCE\n#include <fcntl.h>\n"
        "#if defined(__aarch64__)\n"
        "_Static_assert(O_DIRECTORY == 040000, \"arm64 O_DIRECTORY\");\n"
        "_Static_assert(O_NOFOLLOW == 0100000, \"arm64 O_NOFOLLOW\");\n"
        "#elif defined(__x86_64__)\n"
        "_Static_assert(O_DIRECTORY == 0200000, \"x64 O_DIRECTORY\");\n"
        "_Static_assert(O_NOFOLLOW == 0400000, \"x64 O_NOFOLLOW\");\n"
        "#else\n#error Unsupported Android driver architecture\n#endif\n"
        "_Static_assert(O_PATH == 010000000, \"O_PATH\");\n"
        "_Static_assert(O_NONBLOCK == 04000, \"O_NONBLOCK\");\n"
        "_Static_assert(O_CLOEXEC == 02000000, \"O_CLOEXEC\");\n", encoding="ascii")
    for target, _, _ in ABIS.values():
        compiler = tools / "bin" / (target + str(ANDROID_API) + "-clang")
        regular(compiler)
        subprocess.run([str(compiler), "-std=c11", "-c", str(source), "-o", str(work / (target + "-flags.o"))],
                       check=True, timeout=60)


def build_drivers(stage, toolchain, ndk, work_root, *, root=ROOT):
    require_hosted_runner()
    require(sys.platform == "linux", "Native driver builds use a GitHub-hosted Linux runner")
    toolchain = no_links(Path(toolchain).absolute()).resolve()
    stage, work = scratch(stage), scratch(work_root)
    ensure_disjoint_build_root(work, root, stage, toolchain, ndk)
    require(not work.exists() and not (stage / RECEIPT).exists(), "Refusing to reuse native driver build outputs")
    source_context(root)
    driver_source_record(root)  # Refuse absent main/committed lock/approved header before work.
    expected_source = capture_driver_source(root)
    rustc, cargo = pinned_toolchain(toolchain)
    tools = verify_ndk(ndk)
    selection = json_input(stage / "native-runtime-source.json")
    _, objects = source_context(root)
    runtimes = verify_runtime_inputs(stage, selection, objects)
    manifest, limits = verify_manifest_inputs(stage)
    require(all(not (stage / "jniLibs" / abi / DRIVER).exists() for abi in ABIS), "Refusing to overwrite installed driver inputs")
    work.mkdir(parents=True)
    verify_ndk_flags(tools, work)
    source = stage_source(root, work, expected=expected_source)
    # Cargo runs from scratch/source: never let a relative PATH entry or an
    # inherited rustc select a different compiler from the one just checked.
    environment = dict(command_environment(work, toolchain), RUSTC=str(rustc))
    verify_staged_source(root, source, expected_source)
    try:
        subprocess.run([str(cargo), "fetch", "--locked", "--manifest-path", str(source / "Cargo.toml")],
                       cwd=source, env=environment, check=True, timeout=300)
    finally:
        verify_staged_source(root, source, expected_source)
    created = []
    try:
        for abi, (target, _, _) in ABIS.items():
            _, config = generated_config(abi, manifest, limits, runtimes[abi])
            config_path = work / (abi + "-config.rs")
            # Future executable includes this exact generated source through
            # env!(QFLI_TOOLCHAIN_CONFIG_RS); it is not a capability serializer.
            marker = b"QFLI_TOOLCHAIN_CONFIG_V1\0" + config + b"\0QFLI_TOOLCHAIN_CONFIG_END"
            # Decimal byte literals avoid JSON-vs-Rust Unicode escape differences.
            # Runtime must consume BUILD_CONFIG_JSON; the used marker binds the
            # same inputs in final ELF bytes for packaging revalidation.
            config_path.write_text(
                "pub const BUILD_CONFIG_JSON: &str = " + json.dumps(config.decode("ascii")) + ";\n"
                + "#[used]\nstatic QFLI_BUILD_CONFIG: [u8; " + str(len(marker)) + "] = ["
                + ",".join(map(str, marker)) + "];\n", encoding="utf-8")
            linker = tools / "bin" / (target + str(ANDROID_API) + "-clang")
            require(linker.is_file(), "Pinned NDK target linker is missing")
            env = dict(environment, QFLI_TOOLCHAIN_CONFIG_RS=str(config_path),
                       CARGO_ENCODED_RUSTFLAGS="\x1f".join(("-Clinker=" + str(linker), "-Crelocation-model=pic",
                           "-Clink-arg=-pie", "-Clink-arg=-Wl,-z,max-page-size=16384", "-Clink-arg=-Wl,-rpath,$ORIGIN")))
            verify_staged_source(root, source, expected_source)
            try:
                subprocess.run([str(cargo), "build", "--release", "--locked", "--offline", "--target", target,
                                "--bin", "qfli_toolchain_driver", "--manifest-path", str(source / "Cargo.toml")],
                               cwd=source, env=env, check=True, timeout=1200)
            finally:
                verify_staged_source(root, source, expected_source)
            output = work / "target" / target / "release/qfli_toolchain_driver"
            inspect_driver_elf(output, abi)
            destination = stage / "jniLibs" / abi / DRIVER
            destination.parent.mkdir(parents=True, exist_ok=True)
            with output.open("rb") as incoming, destination.open("xb") as outgoing:
                created.append(destination)
                shutil.copyfileobj(incoming, outgoing, 1024 * 1024)
            require(file_identity(output) == file_identity(destination), "Driver bytes changed during staging")
        verify_staged_source(root, source, expected_source)
        record = expected_receipt(stage, selection, root=root)
        write_json(stage / RECEIPT, record)
        verify_driver_build(stage, selection, root=root)
        return record
    except BaseException:
        (stage / RECEIPT).unlink(missing_ok=True)
        for path in created:
            path.unlink(missing_ok=True)
        raise


def main():
    require_hosted_runner()
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    verify = modes.add_parser("verify")
    verify.add_argument("--stage", type=Path, required=True)
    lock = modes.add_parser("prepare-lock")
    lock.add_argument("--toolchain", type=Path, required=True)
    lock.add_argument("--work-root", type=Path, required=True)
    build = modes.add_parser("build")
    for option in ("stage", "toolchain", "ndk", "work-root"):
        build.add_argument("--" + option, type=Path, required=True)
    args = parser.parse_args()
    if args.mode == "verify":
        selection = json_input(scratch(args.stage) / "native-runtime-source.json")
        verify_driver_build(args.stage, selection)
    elif args.mode == "prepare-lock":
        lock = prepare_lock(args.toolchain, args.work_root)
        print("BEGIN REVIEWABLE native/toolchain_driver/Cargo.lock")
        sys.stdout.write(read_bytes(lock, 1024**2).decode("utf-8"))
        print("END REVIEWABLE native/toolchain_driver/Cargo.lock")
    else:
        build_drivers(args.stage, args.toolchain, args.ndk, args.work_root)


if __name__ == "__main__":
    main()
