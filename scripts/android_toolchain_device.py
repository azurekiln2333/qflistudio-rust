#!/usr/bin/env python3
"""Hosted-only real Android ABI diagnostic; never Next-UID/release acceptance.

resolve writes the existing selector unchanged. run consumes a reviewed SDK
identity, exact-ID action downloads, and starts its own fresh disposable VM.
cleanup resumes only this run/attempt/work-directory identity and never removes
host source, SDKs, downloads or payloads. All bytes remain on the hosted runner.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import secrets
import selectors
import shlex
import signal
import socket
import stat
import struct
import subprocess
import sys
import threading
import time
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tool/ci"))
sys.path.insert(0, str(ROOT / "scripts"))
from ci_support import LOG_LIMIT, redact, require_hosted_runner, sha256, write_json
from app_build import (MAX_RUNTIME_BYTES, RUNTIME_INPUTS, extract_runtime, git_value,
                      output_value, runtime_source_context, select_runtime_source,
                      validate_runtime_selection_source, verify_file, verify_runtime_payload)
from android_toolchain_gate import (capture_source, command_environment, compile_probe,
                                    identity, inspect_probe_elf, tool_record)
from build_rustc_host import executable
from inspect_rust_catalog_hap import REQUIRED_RUNTIME_SYMBOLS, read_elf_exports
from package_miri_runtime import inspect_elf, is_system_library
from toolchain_driver_build import (NDK_VERSION, ensure_disjoint_build_root, git_blob,
                                    json_input, no_links, read_bytes, require, scratch,
                                    verify_ndk)

PROFILES = {
    "api29-x64": {"package": "system-images;android-29;google_apis;x86_64", "revision": "13",
                  "sdk": 29, "pages": 4096, "directory": "system-images/android-29/google_apis/x86_64"},
    "x64-16k": {"package": "system-images;android-35;google_apis_ps16k;x86_64", "revision": "5",
                "sdk": 35, "pages": 16384, "directory": "system-images/android-35/google_apis_ps16k/x86_64"},
}
WRAPPER = "scripts/android_toolchain_device_runner.c"
REPORT = "android-toolchain-device.json"
STATE = "android-toolchain-device-state.json"
MAX_INVENTORY = 10000
MAX_DEVICE_FILES = 4096
MAX_COMMANDS = 12000
MAX_TOTAL_LOG_BYTES = 32 * 1024**2
SUITE_SECONDS = 2400
EXTRA_SYMBOLS = ("qfli_miri_create_snapshot_run", "qfli_miri_create_analysis_with_project",
                 "qfli_miri_toolchain_output_status")
NATIVE_MARKER = "toolchain ABI: real Android source/root/argv/output/lifecycle probes passed"
# A stable session/group leader survives emulator/adb launchers execing or
# forking. It ignores TERM itself, lets the selected child receive group TERM,
# reaps that child, and remains alive while its group has other live members.
# Host cleanup then has a live PID/start/session identity for any group kill.
CHILD_GUARD = r'''
import os, pathlib, signal, subprocess, sys, time
signal.signal(signal.SIGTERM, lambda *_: None)
signal.signal(signal.SIGINT, lambda *_: None)
fd = int(sys.argv[1])
go = os.read(fd, 1)
os.close(fd)
if go != b'G':
    sys.exit(120)
child = subprocess.Popen(sys.argv[2:], stdin=subprocess.DEVNULL, close_fds=True)
status = child.wait()
while True:
    remaining = False
    for path in pathlib.Path('/proc').glob('[0-9]*/stat'):
        try:
            text = path.read_text()
            fields = text[text.rfind(') ') + 2:].split()
            if int(path.parent.name) != os.getpid() and int(fields[2]) == os.getpgrp():
                remaining = True
                break
        except (OSError, ValueError, IndexError):
            continue
    if not remaining:
        break
    time.sleep(0.05)
print('\nQFLI_HOST_CHILD_REAPED exit=' + str(status), flush=True)
sys.exit(status if status >= 0 else 128 - status)
'''


def log_identity(path, maximum=LOG_LIMIT):
    payload = read_bytes(path, maximum)
    return {"size": len(payload), "sha256": hashlib.sha256(payload).hexdigest()}


def strict_path(value):
    require(isinstance(value, str) and value and value not in (".", "..")
            and not any(ord(c) < 33 or ord(c) == 127 for c in value)
            and "\\" not in value and ":" not in value, "Unsafe inventory/materialization path")
    path = PurePosixPath(value)
    require(not path.is_absolute() and path.as_posix() == value
            and all(part not in (".", "..") for part in path.parts), "Noncanonical relative path")
    return path


def confined(path, *, exists=False):
    selected = scratch(path).absolute()
    require(selected == selected.resolve(), "Scratch path is not canonical")
    if exists:
        require(selected.is_dir(), "Scratch input directory is absent")
    return selected


def fresh(path, *inputs):
    path = confined(path)
    for item in (ROOT, *inputs):
        ensure_disjoint_build_root(path, Path(item))
    require(not path.exists(), "Fresh directory already exists: " + str(path))
    path.mkdir(parents=True, mode=0o700)
    return path


def workflow_identity():
    context = runtime_source_context(os.environ.get("GITHUB_REPOSITORY"))
    require(git_value(ROOT, "rev-parse", "HEAD") == context["commit"], "Workflow checkout differs")
    return {key: context[key] for key in ("repository", "commit", "ref", "event", "runId", "runAttempt")}


def resolve(output_dir, run_id=None):
    require_hosted_runner()
    output = fresh(output_dir)
    source = workflow_identity()
    expected = {path: git_value(ROOT, "rev-parse", "HEAD:" + path) for path in RUNTIME_INPUTS}
    selection = select_runtime_source(source["repository"], expected, ("android-x64",), run_id,
                                      output / "rejections.json", source)
    # No rewritten binding, extra fields, older-success fallback or name lookup.
    write_json(output / "selection.json", selection)
    output_value("run_id", selection["runId"])
    output_value("artifact_ids", ",".join(str(row["id"]) for row in selection["artifacts"]))
    return selection


def process_identity(pid):
    text = Path("/proc", str(pid), "stat").read_text(encoding="ascii")
    end = text.rfind(") ")
    require(end > 0, "Host process stat is malformed")
    fields = text[end + 2:].split()
    require(len(fields) >= 20, "Host process stat is truncated")
    executable_path = str(Path("/proc", str(pid), "exe").resolve(strict=True))
    return {"pid": pid, "group": int(fields[2]), "session": int(fields[3]),
            "start": int(fields[19]), "executable": executable_path}


def same_process(expected):
    try:
        return process_identity(expected["pid"]) == expected
    except (OSError, RuntimeError, ValueError):
        return False


def signal_owned(expected, number):
    require(expected["pid"] > 1 and expected["group"] == expected["pid"]
            and expected["session"] == expected["pid"] and same_process(expected),
            "Refusing signal: host PID/start/group/session/executable differs")
    os.killpg(expected["group"], number)


class HostCommands:
    """Bounded subprocess capture, group identity before signals, wait and EOF.

    No shell/PATH tool selection and no token in the child environment. The
    byte ceilings fail rather than turn a truncated success log into evidence.
    """
    def __init__(self, output, environment):
        self.output = Path(output)
        self.environment = environment
        self.counter = 0
        self.records = []

    def execute(self, args, *, timeout=45, check=True, maximum=LOG_LIMIT):
        args = [str(arg) for arg in args]
        require(timeout > 0 and 0 < maximum <= 8 * LOG_LIMIT, "Invalid command bounds")
        require(self.counter < MAX_COMMANDS and sum(row.get("size", 0) for row in self.records) < MAX_TOTAL_LOG_BYTES,
                "Command count/aggregate diagnostic log budget exceeded")
        self.counter += 1
        tool_env = dict(self.environment)
        if Path(args[0]).name == "adb" and args[-1] != "version":
            # Pin ADB_SERVER_SOCKET to the already owned private server. adb's
            # selected bytes/revision/version must match, so no mismatch kill
            # or shared :5037 server is an admissible recovery path.
            require("-P" in args and "-H" in args, "Explicit private adb host/port is required")
        log = self.output / ("command-%03d.log" % self.counter)
        require(not log.exists() and not log.is_symlink(), "Refusing to overwrite existing command diagnostic")
        process = subprocess.Popen(args, cwd=ROOT, env=tool_env, start_new_session=True,
                                   stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        expected = None
        selector = selectors.DefaultSelector()
        result = [bytearray(), bytearray()]
        timed_out = overflow = False
        drained = reaped = False
        failure = None
        deadline = time.monotonic() + timeout
        terminate_at = exit_at = None
        killed = False
        try:
            try:
                expected = process_identity(process.pid)
            except FileNotFoundError:
                require(process.poll() is not None, "Started process identity is unavailable")
            for index, stream in enumerate((process.stdout, process.stderr)):
                os.set_blocking(stream.fileno(), False)
                selector.register(stream, selectors.EVENT_READ, index)
            while selector.get_map() or process.poll() is None:
                now = time.monotonic()
                if process.poll() is not None and exit_at is None:
                    exit_at = now
                timed_out |= now >= deadline
                if (timed_out or overflow) and process.poll() is None:
                    require(expected is not None, "No process identity for termination")
                    if terminate_at is None:
                        signal_owned(expected, signal.SIGTERM)
                        terminate_at = now
                    elif not killed and now - terminate_at >= 2:
                        signal_owned(expected, signal.SIGKILL)
                        killed = True
                    elif now - terminate_at > 7:
                        raise RuntimeError("Host command termination/reap deadline exceeded")
                require(exit_at is None or now - exit_at <= 3, "Host command descendant output EOF is unconfirmed")
                for key, _ in selector.select(0.05):
                    data = os.read(key.fileobj.fileno(), 65536)
                    if not data:
                        selector.unregister(key.fileobj)
                        continue
                    remaining = maximum - len(result[key.data])
                    result[key.data].extend(data[:remaining])
                    overflow |= len(data) > remaining
            process.wait(timeout=5)
            reaped, drained = True, not selector.get_map()
        except BaseException as error:
            failure = error
        finally:
            # Interrupts and identity races never escape without attempting the
            # same identity-checked termination and a bounded wait. Uncertain
            # reap/EOF stays a failure rather than a fabricated cleanup result.
            try:
                if process.poll() is None:
                    require(expected is not None, "Missing process identity during final join")
                    signal_owned(expected, signal.SIGKILL)
                process.wait(timeout=5)
                reaped = True
                if not drained and failure is None:
                    failure = RuntimeError("Host command stream drain is unconfirmed")
            except BaseException as error:
                failure = failure or error
            selector.close()
            for stream in (process.stdout, process.stderr):
                stream.close()
            text = [bytes(value).decode("utf-8", errors="replace") for value in result]
            log.write_text(redact("stdout:\n" + text[0] + "\nstderr:\n" + text[1]), encoding="utf-8")
            self.records.append({"path": log.name, "command": args, "returncode": process.returncode,
                                 "timedOut": timed_out, "overflow": overflow,
                                 "reaped": reaped, "drained": drained,
                                 **identity(log, 2 * maximum + 65536)})
        if failure is not None:
            raise failure
        require(not timed_out and not overflow, "Command exceeded deadline/output bound")
        require(not check or process.returncode == 0, "Command failed (%s): %s" % (process.returncode, args[0]))
        return process.returncode, text[0], text[1]


def xml_revision(path, package):
    raw = read_bytes(path, 2 * 1024**2)
    require(b"<!DOCTYPE" not in raw and b"<!ENTITY" not in raw, "SDK XML entity/doctype is forbidden")
    root = ET.fromstring(raw)
    packages = [node for node in root.iter() if node.tag.split("}")[-1] == "localPackage"]
    require(len(packages) == 1 and packages[0].attrib.get("path") == package, "Installed SDK package path differs")
    revisions = [node for node in packages[0] if node.tag.split("}")[-1] == "revision"]
    require(len(revisions) == 1, "Installed SDK package revision is absent")
    values = {node.tag.split("}")[-1]: node.text for node in revisions[0]}
    require(set(values).issubset({"major", "minor", "micro"}) and "major" in values
            and all(isinstance(value, str) and re.fullmatch(r"0|[1-9][0-9]*", value) for value in values.values()),
            "Installed SDK revision is not a final numeric revision")
    parts = [int(values.get(name, "0")) for name in ("major", "minor", "micro")]
    while len(parts) > 1 and not parts[-1]:
        parts.pop()
    return ".".join(str(value) for value in parts)


def revision_parts(value):
    parts = value.split(".")
    require(1 <= len(parts) <= 3 and all(re.fullmatch(r"0|[1-9][0-9]*", part) for part in parts),
            "Final numeric SDK revision is malformed")
    return tuple(int(part) for part in parts) + (0,) * (3 - len(parts))


def tree_inventory(root):
    root = no_links(Path(root).absolute())
    require(root.is_dir(), "Reviewed SDK component directory is absent")
    rows = []
    directory_count = 0
    def unreadable(error):
        raise RuntimeError("Cannot enumerate complete reviewed SDK inventory") from error
    for folder, directories, files in os.walk(root, followlinks=False, onerror=unreadable):
        directory_count += len(directories)
        for name in sorted(directories):
            require(not (Path(folder) / name).is_symlink(), "Linked SDK directory is forbidden")
        require(len(rows) + directory_count <= MAX_INVENTORY, "SDK inventory exceeds bound")
        for name in sorted(files):
            path = no_links(Path(folder) / name)
            info = path.lstat()
            require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, "SDK inventory must contain unlinked regular files")
            rows.append({"path": path.relative_to(root).as_posix(), "size": info.st_size,
                         "sha256": sha256(path), "mode": stat.S_IMODE(info.st_mode)})
            require(len(rows) <= MAX_INVENTORY, "SDK inventory exceeds bound")
    return sorted(rows, key=lambda row: row["path"])


def check_inventory(rows):
    require(isinstance(rows, list) and rows and len(rows) <= MAX_INVENTORY, "Reviewed file inventory is required")
    paths = []
    for row in rows:
        require(isinstance(row, dict) and set(row) == {"path", "size", "sha256", "mode"}, "Reviewed inventory shape differs")
        paths.append(strict_path(row["path"]).as_posix())
        require(type(row["size"]) is int and row["size"] >= 0 and type(row["mode"]) is int
                and 0 <= row["mode"] <= 0o777 and re.fullmatch(r"[0-9a-f]{64}", str(row["sha256"])),
                "Reviewed file identity is malformed")
    require(paths == sorted(set(paths)), "Reviewed inventory paths must be sorted and unique")


def verify_expected(path, sdk, profile, commands):
    """Require externally reviewed pins, never infer acceptance from this install."""
    expected = json_input(path, 4 * 1024**2)
    require(set(expected) == {"schema", "profile", "review", "image", "emulator", "platformTools", "device"}
            and expected["schema"] == 1 and type(expected["schema"]) is int
            and expected["profile"] == profile, "Reviewed SDK identity schema/profile differs")
    review = expected["review"]
    require(isinstance(review, dict) and set(review) == {"repository", "commit", "path", "blob"}
            and re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", str(review["repository"]))
            and re.fullmatch(r"[0-9a-f]{40}", str(review["commit"]))
            and re.fullmatch(r"[0-9a-f]{40}", str(review["blob"])), "Immutable expected-identity review is absent")
    strict_path(review["path"])
    expected_path = no_links(Path(path).absolute()).resolve()
    require(expected_path.is_relative_to(ROOT) and not expected_path.is_relative_to(sdk),
            "Reviewed identity must be a committed source file, not an SDK-generated inventory")
    expected_source = git_blob(ROOT, expected_path.relative_to(ROOT).as_posix())
    require(review["repository"] == os.environ.get("GITHUB_REPOSITORY")
            and git_value(ROOT, "rev-parse", review["commit"] + ":" + review["path"]) == review["blob"],
            "Immutable review record Git blob differs or is unavailable")
    # No latest, capture-your-install-and-accept or uncommitted-pin interface.
    observed = {"expectedSource": expected_source}
    for name, package, directory in (("image", PROFILES[profile]["package"], PROFILES[profile]["directory"]),
                                     ("emulator", "emulator", "emulator"),
                                     ("platformTools", "platform-tools", "platform-tools")):
        row = expected[name]
        fields = {"package", "revision", "sourcePropertiesText", "files"}
        if name != "image":
            fields.add("versionText")
        require(isinstance(row, dict) and set(row) == fields and row["package"] == package
                and isinstance(row["revision"], str) and re.fullmatch(r"[1-9][0-9]*(?:\.[0-9]+){0,2}", row["revision"])
                and isinstance(row["sourcePropertiesText"], str) and row["sourcePropertiesText"],
                "Explicit final SDK package/revision/properties inventory is required: " + name)
        if name != "image":
            require(isinstance(row["versionText"], str) and row["versionText"].strip()
                    and len(row["versionText"]) <= 16384
                    and not re.search(r"(?i)\b(latest|placeholder|todo|unreviewed)\b", row["versionText"]),
                    "Exact reviewed tool version text is a prerequisite: " + name)
        if name == "image":
            require(row["revision"] == PROFILES[profile]["revision"], "Catalog image revision differs from fixed profile")
        check_inventory(row["files"])
        if name != "image":
            required_tool = "emulator" if name == "emulator" else "adb"
            require(required_tool in {entry["path"] for entry in row["files"]}
                    and {"source.properties", "package.xml"}.issubset({entry["path"] for entry in row["files"]}),
                    "Reviewed SDK tool/package inventory is incomplete: " + name)
        else:
            paths = {entry["path"] for entry in row["files"]}
            require({"source.properties", "package.xml", "system.img", "userdata.img", "ramdisk.img"}.issubset(paths)
                    and any(name.startswith("kernel-") for name in paths), "Reviewed image/kernel inventory is incomplete")
        component = sdk / directory
        require(revision_parts(xml_revision(component / "package.xml", package)) == revision_parts(row["revision"]),
                "Installed SDK revision differs: " + name)
        properties = read_bytes(component / "source.properties", 65536).decode("utf-8")
        require(properties == row["sourcePropertiesText"], "SDK source.properties text differs: " + name)
        revision = re.findall(r"(?m)^Pkg\.Revision\s*=\s*([^\r\n]+)", properties)
        require(len(revision) == 1 and revision[0].strip() == row["revision"], "SDK source.properties revision differs")
        actual = tree_inventory(component)
        require(actual == row["files"], "Complete installed SDK file inventory differs: " + name)
        observed[name] = {"package": package, "revision": row["revision"], "files": actual,
                          "sourcePropertiesText": properties}
        if name != "image":
            tool = component / ("emulator" if name == "emulator" else "adb")
            _, out, err = commands.execute([tool, "-version" if name == "emulator" else "version"], timeout=30)
            require(out + err == row["versionText"], "Actual tool version text differs: " + name)
            observed[name]["versionText"] = out + err
    device = expected["device"]
    require(isinstance(device, dict) and set(device) == {"fingerprint", "abi", "context", "enforcing", "uid"}
            and isinstance(device["fingerprint"], str) and 0 < len(device["fingerprint"]) <= 1024
            and not any(ord(c) < 33 for c in device["fingerprint"])
            and device["abi"] == "x86_64" and device["context"] == "u:r:shell:s0"
            and type(device["uid"]) is int and device["uid"] == 2000 and device["enforcing"] is True,
            "Explicit reviewed device fingerprint/UID/context/enforcing identity is required")
    return expected, {"review": review, "expectedFile": identity(path, 4 * 1024**2), **observed, "device": device}


def read_selection(path):
    selected = json_input(path, 1024**2)
    validate_runtime_selection_source(selected)
    objects = {name: git_value(ROOT, "rev-parse", "HEAD:" + name) for name in RUNTIME_INPUTS}
    require(selected.get("inputCompatibility") == {"method": "exact_git_objects", "objects": objects},
            "Selected runtime input objects differ from current committed inputs")
    require(re.fullmatch(r"[1-9][0-9]*", str(selected.get("runId", "")))
            and re.fullmatch(r"[1-9][0-9]*", str(selected.get("runAttempt", ""))), "Selected runtime run/attempt is absent")
    artifacts = selected.get("artifacts")
    require(isinstance(artifacts, list) and len(artifacts) == 1 and isinstance(artifacts[0], dict)
            and type(artifacts[0].get("id")) is int and artifacts[0]["id"] > 0
            and artifacts[0].get("name") == "native-runtime-android-x64", "Exactly one selected Android x64 artifact is required")
    return selected


def materialize(selection, downloads, work):
    """Consume download-artifact's exact artifact-ID directory, not a name glob.

    Required layout: downloads/<selected numeric artifact ID>/ plus its two
    original archive/sidecar files. The workflow owns the authenticated action
    download by ID/run. A bare loose archive or another-ID directory is refused.
    """
    downloads = confined(downloads, exists=True)
    artifact = selection["artifacts"][0]
    require({path.name for path in downloads.iterdir()} == {str(artifact["id"])}, "Download source artifact ID directory differs")
    source = no_links(downloads / str(artifact["id"]))
    require(source.is_dir(), "Selected artifact download directory is absent")
    name = "native-runtime-android-x64.tar.gz"
    require({path.name for path in source.iterdir()} == {name, name + ".sha256"}, "Selected download members differ")
    archive, sidecar = source / name, source / (name + ".sha256")
    for path in (archive, sidecar):
        info = no_links(path).lstat()
        require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, "Runtime download must be an unlinked regular file")
    require(0 < archive.stat().st_size <= MAX_RUNTIME_BYTES, "Runtime archive size exceeds bound")
    fields = read_bytes(sidecar, 1024).decode("ascii").split()
    require(len(fields) == 2 and fields[1] == name and re.fullmatch(r"[0-9a-f]{64}", fields[0])
            and sha256(archive) == fields[0], "Selected runtime archive sidecar differs")
    payload = work / "original-payload"
    payload.mkdir(mode=0o700)
    extract_runtime(archive, payload)
    validate_runtime_selection_source(selection)
    manifest = verify_runtime_payload(payload, "android-x64", selection)
    require(len(manifest["files"]) + len(manifest["nativeLibraries"]) <= MAX_DEVICE_FILES,
            "Device materialization exceeds the diagnostic file-count budget")
    target = work / "device-tree"
    target.mkdir(mode=0o700)
    (target / "native").mkdir(mode=0o700)
    seen = set()
    for row in manifest["files"]:
        path = strict_path(row["path"])
        asset = strict_path(row["asset"])
        require(path.parts[0] in ("sysroot", "licenses") and len(path.parts) > 1 and len(asset.parts) == 1
                and path.as_posix() not in seen, "Unsafe/duplicate guest target or flattened asset path")
        seen.add(path.as_posix())
        original = no_links(payload / "assets/miri" / asset.name)
        verify_file(original, row)
        destination = target / path
        require(not destination.exists(), "Conflicting materialized guest target")
        destination.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        destination.write_bytes(original.read_bytes())
        destination.chmod(0o600)
        verify_file(destination, row)
    require((target / "sysroot").is_dir(), "Materialized manifest contains no sysroot")
    library_root = payload / "native/build/runtime/android-x64"
    roles = {}
    for row in manifest["nativeLibraries"]:
        path = strict_path(row["path"])
        require(len(path.parts) == 1 and re.fullmatch(r"lib[A-Za-z0-9+._-]+\.so", path.name), "Unsafe native inventory basename")
        require(not (target / "native" / path.name).exists(), "Duplicate native inventory basename")
        original = no_links(library_root / path)
        verify_file(original, row)
        destination = target / "native" / path
        destination.write_bytes(original.read_bytes())
        destination.chmod(0o700)
        verify_file(destination, row)
        roles.setdefault(row.get("role"), []).append(path.name)
    require(len(roles.get("adapter", [])) == 1 and len(roles.get("backend", [])) == 1,
            "Exactly one producer adapter and backend are required")
    return manifest, target, {"artifactId": artifact["id"], "runId": selection["runId"],
                              "runAttempt": selection["runAttempt"], "archiveSha256": fields[0],
                              "manifestId": manifest.get("id"), "adapter": roles["adapter"][0],
                              "backend": roles["backend"][0], "selection": selection}


def library_layout(path):
    """Reuse the shared ELF reader, then enforce 16-KiB mapping/RELRO safety."""
    data = read_bytes(path, MAX_RUNTIME_BYTES)
    require(len(data) >= 64 and data[:7] == b"\x7fELF\x02\x01\x01", "Runtime is not ELF64LE")
    header = struct.unpack_from("<16sHHIQQQIHHHHHH", data)
    require(header[1:4] == (3, 62, 1) and header[9] == 56 and 0 < header[10] <= 128
            and header[5] >= 64 and header[5] + header[10] * 56 <= len(data), "Runtime ELF program headers differ")
    segments = [struct.unpack_from("<IIQQQQQQ", data, header[5] + index * 56) for index in range(header[10])]
    for row in segments:
        require(row[2] + row[5] <= len(data) and row[3] + row[6] < 2**64, "Runtime ELF segment escapes bounds")
        if row[0] == 1:
            require(row[5] <= row[6] and row[7] >= 16384 and row[7] & (row[7] - 1) == 0
                    and row[2] % 16384 == row[3] % 16384 and row[1] & 3 != 3,
                    "Runtime LOAD alignment/congruence/W^X is unsafe")
    loads = sorted((row for row in segments if row[0] == 1 and row[6]), key=lambda row: row[3])
    require(loads and all((left[3] + left[6] + 16383) // 16384 <= right[3] // 16384
                         for left, right in zip(loads, loads[1:])), "Runtime LOADs share a 16-KiB mapping page")
    dynamic = [row for row in segments if row[0] == 2]
    require(len(dynamic) == 1 and dynamic[0][5] % 16 == 0, "Runtime dynamic table is malformed")
    entries = []
    for cursor in range(dynamic[0][2], dynamic[0][2] + dynamic[0][5], 16):
        tag, value = struct.unpack_from("<qQ", data, cursor)
        entries.append((tag, value))
        if tag == 0:
            break
    require(entries and entries[-1][0] == 0, "Runtime dynamic table has no terminator")
    require(any(tag == 24 or tag == 30 and value & 8 or tag == 0x6FFFFFFB and value & 1
                for tag, value in entries), "Runtime RELRO requires eager binding")
    relros = [row for row in segments if row[0] == 0x6474E552]
    require(len(relros) == 1 and relros[0][6] > 0, "Runtime requires nonempty RELRO")
    relro = relros[0]
    start, end = relro[3], relro[3] + relro[6]
    owners = [row for row in loads if row[1] & 2 and not row[1] & 1 and row[2] <= relro[2]
              and relro[2] + relro[5] <= row[2] + row[5]
              and row[3] + relro[2] - row[2] == start]
    require(len(owners) == 1, "Runtime RELRO does not belong to one writable LOAD")
    owner = owners[0]
    isolated = start == owner[3] and end >= owner[3] + owner[6]
    require((start == owner[3] or start % 16384 == 0) and end <= (owner[3] + owner[6] + 16383) // 16384 * 16384
            and (end % 16384 == 0 or isolated)
            and (owner[3] + owner[6] <= end or end % 16384 == 0), "Runtime RELRO is not 16-KiB safe/isolated")
    require(all(row is owner or row[3] + row[6] <= start // 16384 * 16384
                or row[3] >= (end + 16383) // 16384 * 16384 for row in loads), "Runtime RELRO protection overlaps another LOAD")
    observed = inspect_elf(data)
    require(observed["architecture"] == "x64" and len(set(observed["dependencies"])) == len(observed["dependencies"])
            and all(value in ("$ORIGIN", "${ORIGIN}") for value in observed["rpaths"]), "Runtime architecture/search path differs")
    return {**observed, "relro": {"start": start, "end": end, "isolatedLoad": isolated},
            "loadSegments": [{"offset": row[2], "address": row[3], "size": row[6], "alignment": row[7]} for row in loads]}


def inspect_runtime(target, manifest, producer):
    records = []
    names = {row["path"] for row in manifest["nativeLibraries"]}
    for row in manifest["nativeLibraries"]:
        path = target / "native" / row["path"]
        verify_file(path, row)
        layout = library_layout(path)
        require(all(name in names or is_system_library(name, "android") for name in layout["dependencies"]),
                "Runtime dependency closure is incomplete")
        records.append({"path": row["path"], "role": row["role"], **identity(path, MAX_RUNTIME_BYTES), "elf": layout})
    adapter = target / "native" / producer["adapter"]
    exports = read_elf_exports(read_bytes(adapter, MAX_RUNTIME_BYTES), adapter.name)
    require(set((*REQUIRED_RUNTIME_SYMBOLS, *EXTRA_SYMBOLS)).issubset(exports), "Selected adapter lacks baseline27/additive exports")
    return {"libraries": records, "requiredExports": list((*REQUIRED_RUNTIME_SYMBOLS, *EXTRA_SYMBOLS))}


def compile_wrapper(ndk, work, output, commands):
    # Compile the unchanged real suite through the established both-target NDK
    # assertions/PIE reader before compiling the including same-process wrapper.
    compiled = compile_probe("x86_64-linux-android", ndk, work / "compile-suite", output / "compile-suite")
    tools = verify_ndk(ndk)
    compiler = executable(tools / "bin/x86_64-linux-android29-clang")
    source = git_blob(ROOT, WRAPPER)
    wrapper = work / "device-tree/native/qfli-device-runner"
    commands.execute([compiler, "-std=c11", "-Wall", "-Wextra", "-Werror", "-fPIE", "-pie", "-pthread",
                      "-I", ROOT / "native/miri_adapter", ROOT / WRAPPER, "-ldl",
                      "-Wl,-z,max-page-size=16384", "-Wl,-z,common-page-size=16384", "-Wl,-z,relro",
                      "-Wl,-z,now", "-Wl,-z,noexecstack", "-Wl,-rpath,$ORIGIN", "-o", wrapper], timeout=180)
    wrapper.chmod(0o700)
    return {"source": source, "compiler": tool_record(tools, compiler), "ndkVersion": NDK_VERSION,
            "suiteCompile": compiled, "binary": {**identity(wrapper), "elf": inspect_probe_elf(wrapper, "x86_64-linux-android")}}


class OwnedChild:
    """A host VM/server process with bounded continuously drained output."""
    def __init__(self, args, environment, output, name, on_start):
        self.name, self.output = name, Path(output)
        self.buffers = [bytearray(), bytearray()]
        self.overflow = False
        self.errors = []
        self.threads = []
        gate_read, gate_write = os.pipe2(os.O_CLOEXEC)
        try:
            self.process = subprocess.Popen([sys.executable, "-I", "-c", CHILD_GUARD, str(gate_read),
                                             *[str(arg) for arg in args]], env=environment, cwd=ROOT,
                                            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                            start_new_session=True, pass_fds=(gate_read,))
            os.close(gate_read)
            gate_read = None
            self.identity = process_identity(self.process.pid)
            self.identity["commandSha256"] = hashlib.sha256(Path("/proc", str(self.process.pid), "cmdline").read_bytes()).hexdigest()
            for index, stream in enumerate((self.process.stdout, self.process.stderr)):
                thread = threading.Thread(target=self._drain, args=(index, stream), daemon=True)
                thread.start()
                self.threads.append(thread)
            on_start(self.identity)
            require(os.write(gate_write, b"G") == 1, "Owned child start gate failed")
        except BaseException:
            # No emulator/adb tool starts without persisted process identity.
            os.close(gate_write)
            gate_write = None
            if hasattr(self, "process"):
                self.process.wait(timeout=5)
                for thread in self.threads:
                    thread.join(timeout=3)
                for stream in (self.process.stdout, self.process.stderr):
                    stream.close()
            raise
        finally:
            if gate_read is not None:
                os.close(gate_read)
            if gate_write is not None:
                os.close(gate_write)

    def _drain(self, index, stream):
        try:
            while True:
                data = stream.read(65536)
                if not data:
                    return
                remaining = LOG_LIMIT - len(self.buffers[index])
                self.buffers[index].extend(data[:remaining])
                self.overflow |= len(data) > remaining
        except OSError as error:
            self.errors.append(str(error))

    def healthy(self):
        require(self.process.poll() is None and not self.overflow and not self.errors, "Owned " + self.name + " died or overflowed")

    def finish(self):
        self.process.wait(timeout=5)
        for thread in self.threads:
            thread.join(timeout=3)
        drained = all(not thread.is_alive() for thread in self.threads) and not self.errors
        for stream in (self.process.stdout, self.process.stderr):
            if drained:
                stream.close()
        text = "stdout:\n" + self.buffers[0].decode("utf-8", errors="replace") + "\nstderr:\n" + self.buffers[1].decode("utf-8", errors="replace")
        path = self.output / (self.name + ".log")
        path.write_text(redact(text), encoding="utf-8")
        require(drained, "Owned host child output drain/join is unconfirmed")
        require(not self.overflow, "Owned host child log exceeded bound")
        stdout = self.buffers[0].decode("utf-8", errors="replace")
        require(len(re.findall(r"(?m)^QFLI_HOST_CHILD_REAPED exit=-?[0-9]+$", stdout)) == 1,
                "Owned host child guard did not acknowledge target wait/reap")
        return {"identity": self.identity, "reaped": True, "drained": True, "targetReaped": True,
                "exitCode": self.process.returncode,
                "log": {"path": path.name, **identity(path, 2 * LOG_LIMIT + 65536)}}


def host_identity_matches(expected):
    base = {key: expected[key] for key in ("pid", "group", "session", "start", "executable")}
    if not same_process(base):
        return False
    try:
        raw = Path("/proc", str(expected["pid"]), "cmdline").read_bytes()
        return hashlib.sha256(raw).hexdigest() == expected["commandSha256"]
    except OSError:
        return False


def stop_host_child(expected, child=None):
    if child is not None and child.process.poll() is not None:
        return child.finish()
    pid_path = Path("/proc", str(expected["pid"]))
    if pid_path.exists():
        require(host_identity_matches(expected), "Owned VM/server PID identity changed; refusing kill")
        base = {key: expected[key] for key in ("pid", "group", "session", "start", "executable")}
        signal_owned(base, signal.SIGTERM)
        deadline = time.monotonic() + 2
        while pid_path.exists() and time.monotonic() < deadline:
            if child is not None and child.process.poll() is not None:
                break
            time.sleep(0.1)
        if pid_path.exists() and (child is None or child.process.poll() is None):
            require(host_identity_matches(expected), "Owned VM/server identity changed before SIGKILL")
            signal_owned(base, signal.SIGKILL)
    if child is not None:
        return child.finish()
    deadline = time.monotonic() + 5
    while pid_path.exists() and time.monotonic() < deadline:
        time.sleep(0.1)
    require(not pid_path.exists(), "Resumed owned VM/server exit is unconfirmed")
    # A different process cannot attest waitpid or pipe EOF after controller loss.
    return {"identity": expected, "exitConfirmed": True, "reaped": False, "drained": False,
            "limitation": "original controller wait/stream acknowledgements unavailable"}


def save_state(work, state):
    temporary = work / (STATE + ".next")
    require(not temporary.is_symlink(), "Linked state temporary is forbidden")
    write_json(temporary, state)
    temporary.chmod(0o600)
    with temporary.open("rb") as stream:
        os.fsync(stream.fileno())
    temporary.replace(work / STATE)
    directory_fd = os.open(work, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
    try:
        os.fsync(directory_fd)
    finally:
        os.close(directory_fd)


def load_state(work, output):
    state = json_input(work / STATE, 1024**2)
    info = no_links(work / STATE).lstat()
    require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_uid == os.geteuid()
            and stat.S_IMODE(info.st_mode) == 0o600, "Cleanup state ownership/mode/type differs")
    require(state.get("schema") == 1 and state.get("source") == workflow_identity()
            and state.get("workRoot") == str(work) and state.get("outputDir") == str(output)
            and re.fullmatch(r"[0-9a-f]{32}", str(state.get("nonce", "")))
            and state.get("profile") in PROFILES and state.get("serial") == "emulator-" + str(state.get("consolePort")),
            "Cleanup state does not belong to this source/run/attempt/work/output identity")
    for name in ("adb", "emulator"):
        selected = no_links(Path(state["tools"][name]["path"]))
        require(identity(selected, 256 * 1024**2) == state["tools"][name]["identity"], "Cleanup tool bytes differ")
    return state


class Device:
    def __init__(self, state, commands):
        self.state, self.commands = state, commands
        self.adb = state["tools"]["adb"]["path"]

    def command(self, *arguments, timeout=45, check=True, maximum=LOG_LIMIT):
        require(self.state.get("adbProcess") and host_identity_matches(self.state["adbProcess"]),
                "Private adb server identity is lost; refusing auto-start")
        return self.commands.execute([self.adb, "-H", "127.0.0.1", "-P", str(self.state["adbPort"]),
                                      "-s", self.state["serial"], *arguments], timeout=timeout, check=check, maximum=maximum)

    def shell(self, arguments, **kwargs):
        return self.command("shell", shlex.join([str(value) for value in arguments]), **kwargs)

    def script(self, script, **kwargs):
        return self.shell(["/system/bin/sh", "-c", script], **kwargs)

    def value(self, arguments):
        _, out, err = self.shell(arguments)
        require(not err.strip(), "Unexpected adb shell stderr")
        return out.strip()

    def selinux_context(self):
        # Read procfs through the real transport without value()'s whitespace
        # stripping. The kernel may append one NUL, never an embedded/repeated
        # NUL or whitespace/control suffix. assert_device compares the identity.
        _, out, err = self.shell(["cat", "/proc/self/attr/current"])
        require(not err.strip(), "Unexpected SELinux context transport stderr")
        context = out[:-1] if out.endswith("\0") else out
        require(re.fullmatch(r"[\x21-\x7e]+", context),
                "Malformed SELinux context contains embedded/repeated NUL or noncontext bytes")
        return context

    def wait(self, *, root=False, timeout=120):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            status, out, _ = self.command("get-state", timeout=min(10, max(1, end - time.monotonic())), check=False)
            if status == 0 and out.strip() == "device":
                uid = self.value(["id", "-u"])
                if uid == ("0" if root else "2000"):
                    return
            time.sleep(2)
        raise RuntimeError("Explicit owned adb device/UID wait exceeded deadline")


def adb_server_arguments(state):
    # AOSP's listener parser accepts an explicit loopback hostname only as
    # "localhost"; numeric loopback remains valid for the separate client.
    return [state["tools"]["adb"]["path"], "-L", "tcp:localhost:" + str(state["adbPort"]),
            "server", "nodaemon"]


def wait_server_ready(state, child):
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        child.healthy()
        require(host_identity_matches(state["adbProcess"]), "Private adb process identity changed before socket readiness")
        try:
            with socket.create_connection(("127.0.0.1", state["adbPort"]), timeout=1):
                return
        except OSError:
            time.sleep(0.1)
    raise RuntimeError("Private adb server socket readiness deadline exceeded")


def choose_port():
    with socket.socket() as handle:
        handle.bind(("127.0.0.1", 0))
        return handle.getsockname()[1]


def prepare_avd(sdk, work, state):
    name = "qfli-abi-" + state["nonce"]
    home = work / "avd-home"
    home.mkdir(mode=0o700)
    avd = home / (name + ".avd")
    avd.mkdir(mode=0o700)
    image = sdk / PROFILES[state["profile"]]["directory"]
    (home / (name + ".ini")).write_text("avd.ini.encoding=UTF-8\npath=" + str(avd) + "\ntarget=android-" + str(PROFILES[state["profile"]]["sdk"]) + "\n", encoding="utf-8")
    config = {"AvdId": name, "avd.ini.displayname": name, "abi.type": "x86_64", "hw.cpu.arch": "x86_64",
              "hw.cpu.ncore": "2", "hw.ramSize": "4096", "disk.dataPartition.size": "4G", "hw.gpu.enabled": "yes",
              "hw.gpu.mode": "swiftshader_indirect", "hw.keyboard": "yes", "showDeviceFrame": "no",
              "image.sysdir.1": str(image) + "/", "tag.id": "google_apis_ps16k" if state["profile"] == "x64-16k" else "google_apis",
              "PlayStore.enabled": "false", "fastboot.forceColdBoot": "yes", "fastboot.forceFastBoot": "no"}
    (avd / "config.ini").write_text("".join(key + "=" + value + "\n" for key, value in config.items()), encoding="utf-8")
    state.update(avdName=name, avdHome=str(home))
    return home


def assert_device(device, expected, profile):
    observed = {"uid": device.value(["id", "-u"]), "context": device.selinux_context(),
                "enforcing": device.value(["getenforce"]), "sdk": device.value(["getprop", "ro.build.version.sdk"]),
                "abi": device.value(["getprop", "ro.product.cpu.abi"]), "pages": device.value(["getconf", "PAGE_SIZE"]),
                "fingerprint": device.value(["getprop", "ro.build.fingerprint"])}
    require(observed == {"uid": "2000", "context": expected["device"]["context"], "enforcing": "Enforcing",
                         "sdk": str(PROFILES[profile]["sdk"]), "abi": "x86_64", "pages": str(PROFILES[profile]["pages"]),
                         "fingerprint": expected["device"]["fingerprint"]}, "Real owned device UID/context/image/page identity differs")
    return observed


def deployment_inventory(manifest, runtime, compiled):
    """Freeze deployment identities from the verified producer and compile result.

    Never derive an expected hash from a later read of mutable staging. The
    runtime inspector's captured identities must agree with the producer rows;
    the only nonproducer file is the wrapper bound at compilation/ELF inspection.
    """
    files = {}
    def add(path, row, mode):
        relative = strict_path(path).as_posix()
        require(relative not in files and type(row.get("size")) is int and row["size"] > 0
                and re.fullmatch(r"[0-9a-f]{64}", str(row.get("sha256", ""))),
                "Deployment inventory has a duplicate path or invalid captured byte identity")
        files[relative] = {"path": relative, "size": row["size"], "sha256": row["sha256"], "mode": mode}
    for row in manifest["files"]:
        relative = strict_path(row["path"])
        require(relative.parts[0] in ("sysroot", "licenses") and len(relative.parts) > 1,
                "Deployment guest path is outside the verified roots")
        add(relative.as_posix(), row, 0o600)
    captured = runtime.get("libraries")
    require(isinstance(captured, list) and len(captured) == len(manifest["nativeLibraries"]),
            "Captured inspected runtime inventory is incomplete")
    captured_by_path = {row["path"]: row for row in captured}
    require(len(captured_by_path) == len(captured), "Captured inspected runtime paths are duplicated")
    for row in manifest["nativeLibraries"]:
        relative = strict_path(row["path"])
        require(len(relative.parts) == 1 and relative.as_posix() in captured_by_path,
                "Deployment native path is absent from the captured inspected runtime")
        actual = captured_by_path[relative.as_posix()]
        require(all(actual.get(key) == row.get(key) for key in ("size", "sha256", "role")),
                "Captured native inspection differs from verified producer identity")
        add("native/" + relative.as_posix(), row, 0o700)
    add("native/qfli-device-runner", compiled["binary"], 0o700)
    require(0 < len(files) <= MAX_DEVICE_FILES, "Captured deployment inventory exceeds its bound")
    paths = set(files)
    require(not any(parent.as_posix() in paths for path in paths for parent in PurePosixPath(path).parents
                    if parent != PurePosixPath(".")), "Deployment file/directory paths conflict")
    return [files[path] for path in sorted(files)]


def deployment_directories(inventory):
    return {parent.as_posix() for row in inventory for parent in PurePosixPath(row["path"]).parents
            if parent != PurePosixPath(".")}


def verify_staged_deployment(target, inventory):
    """Check a closed local set against captured identities before/after push."""
    target = no_links(Path(target))
    require(target.is_dir(), "Captured deployment staging root is absent")
    expected = {row["path"]: row for row in inventory}
    require(expected and len(expected) == len(inventory), "Captured deployment inventory is absent/duplicated")
    files, directories = set(), set()
    def unreadable(error):
        raise RuntimeError("Cannot enumerate closed deployment staging tree") from error
    for folder, children, leaves in os.walk(target, followlinks=False, onerror=unreadable):
        for name in children:
            path = no_links(Path(folder) / name)
            require(stat.S_ISDIR(path.lstat().st_mode), "Deployment staging directory changed type")
            directories.add(path.relative_to(target).as_posix())
        for name in leaves:
            path = no_links(Path(folder) / name)
            info = path.lstat()
            require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, "Deployment staging leaf is not an unlinked regular file")
            relative = path.relative_to(target).as_posix()
            require(relative in expected, "Deployment staging contains an undeclared file")
            verify_file(path, expected[relative])
            files.add(relative)
        require(len(files) + len(directories) <= MAX_INVENTORY, "Deployment staging tree exceeds its bound")
    require(files == set(expected) and directories == deployment_directories(inventory),
            "Closed deployment staging file/directory set differs from captured inventory")


def verify_remote_deployment(device, directory, inventory, *, initial=False):
    """Bind a closed real-device path/type/mode/byte set to original identities."""
    expected = {row["path"]: row for row in inventory}
    directories = deployment_directories(inventory)
    roots = sorted({row["path"].split("/", 1)[0] for row in inventory})
    if initial:
        selected = [directory]
        allowed = {directory, *(directory + "/" + path for path in directories | set(expected)),
                   directory + "/identity", directory + "/base", directory + "/base/special-fixtures", directory + "/control"}
    else:
        selected = [directory + "/" + root for root in roots]
        allowed = {directory + "/" + path for path in directories | set(expected)}
    _, out, err = device.shell(["find", *selected, "-print0"], maximum=LOG_LIMIT)
    require(not err.strip() and out.endswith("\0"), "Remote deployment inventory transport is incomplete")
    paths = out.split("\0")[:-1]
    require(paths and len(paths) <= MAX_INVENTORY and len(paths) == len(set(paths)) and set(paths) == allowed,
            "Closed remote deployment file/directory set differs from captured inventory")
    checked = []
    for relative in sorted(directories):
        metadata = device.value(["stat", "-c", "%f:%u:%g", directory + "/" + relative])
        fields = metadata.split(":")
        require(len(fields) == 3 and re.fullmatch(r"[0-9a-fA-F]+", fields[0])
                and int(fields[0], 16) == stat.S_IFDIR | 0o700 and fields[1:] == ["2000", "2000"],
                "Device-side deployment directory ownership/mode/type differs")
    for relative, wanted in sorted(expected.items()):
        remote = directory + "/" + relative
        metadata = device.value(["stat", "-c", "%f:%u:%g:%s:%h", remote]).split(":")
        require(len(metadata) == 5 and re.fullmatch(r"[0-9a-fA-F]+", metadata[0])
                and int(metadata[0], 16) == stat.S_IFREG | wanted["mode"]
                and metadata[1:] == ["2000", "2000", str(wanted["size"]), "1"],
                "Device-side captured deployment leaf ownership/mode/type/size/link count differs")
        digest = device.value(["sha256sum", remote]).split()
        require(digest == [wanted["sha256"], remote], "Device-side deployment byte differs from captured producer/compile identity")
        checked.append(dict(wanted))
    return {"files": checked, "directories": sorted(directories), "closedRemoteSet": True}


def fixture_mount_evidence(device, path):
    """Record the actual longest covering mount, including a nodev blocker."""
    require(path.startswith("/data/local/tmp/qfd-") and "\0" not in path and "\n" not in path,
            "Fixture mount evidence path is unsafe")
    _, text, error = device.shell(["cat", "/proc/self/mountinfo"], maximum=256 * 1024)
    require(not error.strip() and "\0" not in text, "Fixture mountinfo transport is malformed")
    lines = text.splitlines()
    require(0 < len(lines) <= MAX_INVENTORY, "Fixture mountinfo inventory is empty or excessive")
    matches = []
    def decode(value):
        return re.sub(r"\\([0-7]{3})", lambda match: chr(int(match[1], 8)), value)
    for line in lines:
        fields = line.split()
        require(len(fields) >= 10 and "-" in fields, "Fixture mountinfo record is malformed")
        separator = fields.index("-")
        require(separator >= 6 and len(fields) == separator + 4, "Fixture mountinfo fields differ")
        mount = decode(fields[4])
        require(mount.startswith("/"), "Fixture mount point is not absolute")
        if path == mount or path.startswith(mount.rstrip("/") + "/"):
            options, super_options = fields[5].split(","), fields[separator + 3].split(",")
            matches.append({"path": path, "mountId": fields[0], "parentId": fields[1], "device": fields[2],
                            "root": decode(fields[3]), "mountPoint": mount, "mountOptions": options,
                            "filesystem": fields[separator + 1], "source": decode(fields[separator + 2]),
                            "superOptions": super_options, "nodev": "nodev" in options or "nodev" in super_options,
                            "rawMountinfoLine": line})
    require(matches, "No actual covering mount was found for the special character fixture")
    lengths = sorted(matches, key=lambda row: len(row["mountPoint"]))
    require(len(lengths) == 1 or len(lengths[-2]["mountPoint"]) != len(lengths[-1]["mountPoint"]),
            "Fixture covering mount is ambiguous")
    return lengths[-1]


def provision(device, target, inventory, state, work):
    """Root is restricted to the two real fixture leaves, then unroot forever."""
    verify_staged_deployment(target, inventory)
    directory = "/data/local/tmp/qfd-" + state["nonce"][:16]
    state["deviceRoot"] = directory
    state["deviceBase"] = directory + "/base"
    state["deviceControl"] = directory + "/control"
    state["deviceRunner"] = directory + "/native/qfli-device-runner"
    require(len(state["deviceBase"]) < 80, "Suite base exceeds Unix socket path budget")
    state["provisionIntent"] = True
    save_state(work, state)  # Persist intent before any external mutation.
    device.script("set -eu; umask 077; test ! -e " + shlex.quote(directory) + "; mkdir " + shlex.quote(directory)
                  + "; mkdir " + shlex.join([directory + "/base", directory + "/base/special-fixtures", directory + "/control"])
                  + "; printf '%s\\n' " + shlex.quote(state["nonce"]) + " > " + shlex.quote(directory + "/identity"))
    state["deviceCreated"] = True
    save_state(work, state)
    # Push only the closed producer/compile-bound roots. A new digest of the
    # mutable local copy never becomes an expected deployment identity.
    verify_staged_deployment(target, inventory)
    for name in sorted({row["path"].split("/", 1)[0] for row in inventory}):
        device.command("push", target / name, directory + "/" + name, timeout=300)
    device.script("set -eu; chmod 0700 " + shlex.quote(directory) + "; find " + shlex.quote(directory)
                  + " -type d -exec chmod 0700 '{}' ';'; find " + shlex.quote(directory + "/native")
                  + " -type f -exec chmod 0700 '{}' ';'; find " + shlex.quote(directory + "/sysroot")
                  + " -type f -exec chmod 0600 '{}' ';'")
    if any(row["path"].startswith("licenses/") for row in inventory):
        device.script("set -eu; find " + shlex.quote(directory + "/licenses") + " -type f -exec chmod 0600 '{}' ';'")
    verify_staged_deployment(target, inventory)
    verify_remote_deployment(device, directory, inventory, initial=True)
    state["fixtureMount"] = fixture_mount_evidence(device, directory + "/base/special-fixtures/device.bin")
    save_state(work, state)
    # A real 1:3 node remains unopenable on a nodev /data mount even if root
    # created/chowned/labeled it. Keep that prerequisite explicit. Never remount
    # or relax policy, and never substitute a missing/denied path for the test.
    require(not state["fixtureMount"]["nodev"],
            "Real character-device raw-open prerequisite is blocked: covering fixture mount has nodev")
    try:
        device.command("root", timeout=30)
        device.wait(root=True)
        require(device.value(["getenforce"]) == "Enforcing", "Fixture provisioning requires enforcing SELinux")
        special = directory + "/base/special-fixtures"
        # set -e preserves every individual mknod/chown/chmod/chcon failure.
        # There is no policy edit, permissive switch or EACCES substitute.
        device.script("set -eu; umask 077; printf 'READABLE-DIFFERENT-OWNER\\n' > " + shlex.quote(special + "/wrong-owner.bin")
                      + "; chown 0:0 " + shlex.quote(special + "/wrong-owner.bin")
                      + "; chmod 0644 " + shlex.quote(special + "/wrong-owner.bin")
                      + "; mknod " + shlex.quote(special + "/device.bin") + " c 1 3"
                      + "; chown 2000:2000 " + shlex.quote(special + "/device.bin")
                      + "; chmod 0600 " + shlex.quote(special + "/device.bin")
                      + "; chcon u:object_r:null_device:s0 " + shlex.quote(special + "/device.bin"))
    finally:
        device.command("unroot", timeout=30)
        device.wait(root=False)
    require(device.value(["getenforce"]) == "Enforcing", "Device did not return to enforcing shell UID")
    device.shell(["ls", "-ldnZ", directory + "/base", special, special + "/wrong-owner.bin", special + "/device.bin"])
    # Recheck original identities and the closed deployed tree after unroot.
    verify_staged_deployment(target, inventory)
    deployed = verify_remote_deployment(device, directory, inventory)
    state["staged"] = True
    save_state(work, state)
    return {**deployed, "deviceRoot": directory, "specialLeavesRequireNativePreflight": True}


def remote_identity(device, state):
    _, out, err = device.shell(["cat", state["deviceControl"] + "/identity"], maximum=4096)
    require(not err.strip(), "Remote process identity stderr")
    fields = out.split()
    require(len(fields) == 9 and fields[0] == state["nonce"] and all(re.fullmatch(r"[1-9][0-9]*", item) for item in fields[1:]),
            "Remote PID/start/group/session identity is malformed")
    numbers = list(map(int, fields[1:]))
    parent, child = numbers[:4], numbers[4:]
    require(parent[0] > 1 and child[0] > 1 and parent[0] == parent[2] == parent[3]
            and child[0] == child[2] and child[3] == parent[0], "Remote process-group/session identity differs")
    return {"parentPid": parent[0], "parentStart": parent[1], "parentGroup": parent[2], "parentSession": parent[3],
            "childPid": child[0], "childStart": child[1], "childGroup": child[2], "childSession": child[3]}


def remote_result(device, state):
    code, out, err = device.shell(["cat", state["deviceControl"] + "/result"], maximum=8192, check=False)
    if code:
        # Missing result is pending only while explicit adb remains reachable.
        require(device.value(["id", "-u"]) == "2000", "adb lost during remote execution")
        return None
    require(not err.strip(), "Remote result contains stderr")
    try:
        def pairs(rows):
            result = {}
            for key, value in rows:
                require(key not in result, "Duplicate remote result key")
                result[key] = value
            return result
        result = json.loads(out, object_pairs_hook=pairs)
    except (ValueError, RecursionError) as error:
        raise RuntimeError("Malformed native supervisor result") from error
    fields = {"nonce", "exitCode", "timedOut", "cancelled", "overflow", "drained", "reaped",
              "parentPid", "parentStart", "parentGroup", "parentSession", "childPid", "childStart", "childGroup", "childSession"}
    require(isinstance(result, dict) and set(result) == fields and result["nonce"] == state["nonce"], "Native result identity differs")
    require(all(type(result[key]) is bool for key in ("timedOut", "cancelled", "overflow", "drained", "reaped"))
            and all(type(result[key]) is int and result[key] > 0 for key in fields - {"nonce", "exitCode", "timedOut", "cancelled", "overflow", "drained", "reaped"})
            and type(result["exitCode"]) is int and 0 <= result["exitCode"] <= 255, "Native result value types differ")
    expected = state.get("remoteIdentity")
    require(expected and all(result[key] == value for key, value in expected.items()), "Native result PID/start/group/session differs")
    return result


def wait_remote_absent(device, state, timeout=10):
    expected = state["remoteIdentity"]
    deadline = time.monotonic() + timeout
    script = "set -eu; test ! -e /proc/%d; test ! -e /proc/%d" % (expected["parentPid"], expected["childPid"])
    while time.monotonic() < deadline:
        code, _, _ = device.script(script, check=False, timeout=10)
        if code == 0:
            return
        time.sleep(0.2)
    raise RuntimeError("Remote supervisor/child disappearance is unconfirmed")


def execute_suite(device, state, producer, work, output, emulator, server):
    profile = PROFILES[state["profile"]]
    state["remoteLaunchIntent"] = True
    save_state(work, state)
    args = [state["deviceRunner"], "--supervise", state["nonce"], state["deviceControl"], str(SUITE_SECONDS),
            str(profile["pages"]), str(profile["sdk"]), state["deviceRoot"] + "/native/" + producer["adapter"],
            state["deviceRoot"] + "/sysroot", state["deviceRoot"] + "/native/" + producer["backend"], state["deviceBase"]]
    launch = "set -eu; nohup /system/bin/env GITHUB_ACTIONS=true RUNNER_ENVIRONMENT=github-hosted LD_LIBRARY_PATH="
    launch += shlex.quote(state["deviceRoot"] + "/native") + " " + shlex.join(args) + " </dev/null >/dev/null 2>&1 &"
    device.script(launch)
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        code, _, _ = device.shell(["test", "-f", state["deviceControl"] + "/identity"], check=False)
        if code == 0:
            state["remoteIdentity"] = remote_identity(device, state)
            save_state(work, state)
            break
        emulator.healthy(); server.healthy()
        time.sleep(0.5)
    require(state.get("remoteIdentity"), "Remote supervisor identity/start acknowledgement missing")
    deadline = time.monotonic() + SUITE_SECONDS + 30
    result = None
    while time.monotonic() < deadline:
        emulator.healthy(); server.healthy()
        result = remote_result(device, state)
        if result is not None:
            break
        time.sleep(2)
    require(result is not None, "Independent host suite deadline exceeded")
    wait_remote_absent(device, state)
    logs = {}
    for name in ("stdout", "stderr"):
        # The C supervisor bounds each remote log and acknowledges EOF before
        # publishing result; a successful cat alone cannot substitute for EOF.
        _, text, err = device.shell(["cat", state["deviceControl"] + "/" + name], maximum=LOG_LIMIT)
        require(not err.strip(), "Remote log transport stderr")
        path = output / ("suite-" + name + ".log")
        path.write_text(redact(text), encoding="utf-8")
        logs[name] = {"text": text, "path": path.name, **log_identity(path, LOG_LIMIT + 65536)}
    evidence = {"result": result, "logs": {name: {key: value for key, value in row.items() if key != "text"}
                                           for name, row in logs.items()}}
    write_json(output / "native-suite-result.json", evidence)
    validate_native_success(state, result, logs["stdout"]["text"], logs["stderr"]["text"])
    state["suiteVerified"] = True
    save_state(work, state)
    return evidence


def validate_native_success(state, result, stdout, stderr):
    require(result["exitCode"] == 0 and not result["timedOut"] and not result["cancelled"]
            and not result["overflow"] and result["drained"] and result["reaped"], "Native suite/timeout/reap/drain failed")
    lines = stdout.splitlines()
    require(lines.count(NATIVE_MARKER) == 1, "Original complete C suite success marker is absent/duplicated")
    nonce, pid = state["nonce"], state["remoteIdentity"]["childPid"]
    profile = PROFILES[state["profile"]]
    markers = ["QFLI_NATIVE_%s nonce=%s pid=%d uid=2000 gid=2000 sdk=%d pages=%d enforcing=1 context=u:r:shell:s0"
               % (phase, nonce, pid, profile["sdk"], profile["pages"]) for phase in ("PRECHECK", "POSTCHECK")]
    for marker in (*markers, "QFLI_NATIVE_FIXTURES owned-char=1:3 raw-open=ok root-regular-read=ok",
                   "QFLI_NATIVE_SUITE_OK nonce=%s pid=%d suiteExit=0" % (nonce, pid)):
        require(lines.count(marker) == 1, "Same-process native environment/fixture/suite marker missing or duplicated")
    require(lines.index(markers[0]) < lines.index(NATIVE_MARKER) < lines.index(markers[1]), "Native same-process marker order differs")
    require("QFLI_DEVICE_FAILURE" not in stdout + stderr, "Native wrapper reported a failure")


def confirm_remote_cleanup(device, state, work, *, allow_cancel):
    # A private server must never auto-restart during cleanup after its identity
    # was lost. Refuse adb commands rather than launch a new unowned process.
    require(state.get("adbProcess") and host_identity_matches(state["adbProcess"]),
            "Cleanup private adb server PID/start/group/session identity is lost")
    require(device.value(["id", "-u"]) == "2000" and device.value(["getenforce"]) == "Enforcing",
            "Cleanup lost adb/shell identity/enforcing mode")
    if not state.get("deviceCreated"):
        require(not state.get("remoteLaunchIntent") and not state.get("provisionIntent"),
                "Unconfirmed device provisioning/launch intent")
        return {"status": "not-created"}
    directory = state["deviceRoot"]
    require(directory == "/data/local/tmp/qfd-" + state["nonce"][:16], "Cleanup device path differs")
    require(device.value(["cat", directory + "/identity"]) == state["nonce"], "Cleanup device directory identity differs")
    if state.get("remoteLaunchIntent"):
        if not state.get("remoteIdentity"):
            # Capture only this nonce-bound supervisor record. No guessed PID.
            state["remoteIdentity"] = remote_identity(device, state)
            save_state(work, state)
        result = remote_result(device, state)
        if result is None and allow_cancel:
            device.shell([state["deviceRunner"], "--cancel", state["nonce"], state["deviceControl"]])
            deadline = time.monotonic() + 12
            while time.monotonic() < deadline:
                result = remote_result(device, state)
                if result is not None:
                    break
                time.sleep(0.2)
        require(result is not None and result["reaped"] and result["drained"] and not result["overflow"],
                "Cleanup remote join/reap/drain acknowledgement is missing")
        wait_remote_absent(device, state)
    # Device data is disposable and identity-bound. Restore search permission
    # only for caller-owned directories (the original suite makes real 0111).
    # find does not follow symlinks; rm follows neither directory symlinks nor
    # the prepared character-device leaf. The entire VM stops after this.
    device.script("set -eu; test \"$(stat -c %u " + shlex.quote(directory) + ")\" = 2000; "
                  + "find " + shlex.quote(directory) + " -type d -user 2000 -exec chmod u+rwx '{}' ';'; "
                  + "rm -rf -- " + shlex.quote(directory) + "; test ! -e " + shlex.quote(directory), timeout=90)
    state["remoteCleaned"] = True
    save_state(work, state)
    return {"status": "confirmed", "joined": True, "reaped": True, "drained": True, "deviceDataRemoved": True}


def confirm_vm_absent(state):
    """Observe nonce-bearing VM/AVD commands, without killing guessed PIDs."""
    name = state.get("avdName")
    require(name == "qfli-abi-" + state["nonce"], "Owned VM name/nonce differs")
    remaining = []
    for folder in Path("/proc").glob("[0-9]*"):
        try:
            if folder.stat().st_uid != os.geteuid():
                continue
            cmdline = (folder / "cmdline").read_bytes()
            require(len(cmdline) <= 1024**2, "Host process command identity exceeds bound")
            if name.encode("ascii") in cmdline:
                remaining.append(process_identity(int(folder.name)))
        except FileNotFoundError:
            continue
    require(not remaining, "Owned AVD/VM process remains after group stop")
    return {"avdName": name, "remainingNonceProcesses": 0}


def cleanup_resources(state, work, commands, children=None):
    children = children or {}
    result = {"status": "failed", "errors": []}
    try:
        if state.get("remoteCleaned"):
            result["remote"] = {"status": "already-confirmed"}
        elif state.get("emulatorProcess"):
            result["remote"] = confirm_remote_cleanup(Device(state, commands), state, work, allow_cancel=True)
        else:
            require(not state.get("remoteLaunchIntent"), "VM identity absent after launch")
            result["remote"] = {"status": "not-started"}
    except BaseException as error:
        result["errors"].append("remote: " + redact(str(error))[-2048:])
    # Even denied fixtures, lost adb or uncertain remote cleanup MUST stop only
    # this owned VM; never kill a shared default adb server or another device.
    for name, key in (("emulator", "emulatorProcess"), ("adb-server", "adbProcess")):
        if key not in state:
            continue
        try:
            if key + "Stopped" in state:
                require(not host_identity_matches(state[key]), "Previously stopped host child is still alive")
                result[name] = state[key + "Stopped"]
            else:
                result[name] = stop_host_child(state[key], children.get(name))
                state[key + "Stopped"] = result[name]
                save_state(work, state)
            require(result[name].get("reaped") is True and result[name].get("drained") is True
                    and result[name].get("targetReaped") is True,
                    "Original host child join/reap/drain is unconfirmed")
        except BaseException as error:
            result["errors"].append(name + ": " + redact(str(error))[-2048:])
    if state.get("emulatorProcess"):
        try:
            result["vmAbsent"] = confirm_vm_absent(state)
        except BaseException as error:
            result["errors"].append("VM absence: " + redact(str(error))[-2048:])
    if not result["errors"]:
        result["status"] = "confirmed"
    state["cleanup"] = result
    save_state(work, state)
    return result


def run_device(args):
    require_hosted_runner()
    require(sys.platform == "linux", "Device controller requires a GitHub-hosted Linux runner")
    require(re.fullmatch(r"emulator-([1-9][0-9]*)", args.serial), "One explicit emulator serial is required")
    port = int(args.serial.split("-")[1])
    require(5554 <= port <= 5682 and port % 2 == 0, "Explicit emulator console port is outside the supported even range")
    sdk = no_links(args.sdk_root.absolute()).resolve()
    ndk = no_links(args.ndk.absolute()).resolve()
    downloads = confined(args.downloads, exists=True)
    inputs = (sdk, ndk, downloads, args.selection, args.expected_identity)
    work = fresh(args.work_root, *inputs, args.output_dir)
    output = fresh(args.output_dir, *inputs, work)
    environment = command_environment(work, ROOT)
    environment.update(ANDROID_SDK_ROOT=str(sdk), ANDROID_HOME=str(sdk))
    commands = HostCommands(output, environment)
    record = {"schema": 1, "artifactKind": "android-toolchain-shell-abi-diagnostic", "status": "failed",
              "profile": args.profile, "runtimeExecuted": False, "deviceExecuted": False,
              "diagnosticExecution": False, "nextUidExecuted": False, "availability": False,
              "runtimePayloadModified": False}
    state = None
    children = {}
    failed = None
    stage = "source and reviewed prerequisites"
    try:
        record["source"] = capture_source(ROOT)
        record["controllerSources"] = [git_blob(ROOT, path) for path in
                                       ("scripts/android_toolchain_device.py", WRAPPER)]
        record["workflow"] = workflow_identity()
        expected, reviewed = verify_expected(args.expected_identity, sdk, args.profile, commands)
        record["sdk"] = reviewed
        selection = read_selection(args.selection)
        manifest, target, producer = materialize(selection, downloads, work)
        record["producer"] = producer
        record["runtime"] = inspect_runtime(target, manifest, producer)
        record["compiled"] = compile_wrapper(ndk, work, output, commands)
        inventory = deployment_inventory(manifest, record["runtime"], record["compiled"])
        record["deploymentInventory"] = inventory
        verify_staged_deployment(target, inventory)
        # Do not boot until all source, payload, NDK, binary and SDK prerequisites
        # have passed. Neither compile nor fixture mocks can set execution true.
        require(os.access("/dev/kvm", os.R_OK | os.W_OK), "Hosted KVM read/write access is required")
        disk = os.statvfs(work)
        require(disk.f_bavail * disk.f_frsize >= 8 * 1024**3, "Hosted VM needs eight GiB free scratch space")
        memory = Path("/proc/meminfo").read_text(encoding="ascii")
        match = re.search(r"(?m)^MemAvailable:\s+([0-9]+) kB$", memory)
        require(match and int(match[1]) >= 5 * 1024**2, "Hosted VM needs five GiB available memory")
        with socket.socket() as first, socket.socket() as second:
            first.bind(("127.0.0.1", port)); second.bind(("127.0.0.1", port + 1))
        state = {"schema": 1, "source": record["workflow"], "profile": args.profile, "serial": args.serial,
                 "consolePort": port, "adbPort": choose_port(), "nonce": secrets.token_hex(16),
                 "workRoot": str(work), "outputDir": str(output), "tools": {
                     name: {"path": str(sdk / relative), "identity": identity(sdk / relative, 256 * 1024**2)}
                     for name, relative in (("adb", "platform-tools/adb"), ("emulator", "emulator/emulator"))}}
        home = prepare_avd(sdk, work, state)
        environment.update(ANDROID_AVD_HOME=str(home), ANDROID_USER_HOME=str(work / "android-user"),
                           ADB_SERVER_SOCKET="tcp:127.0.0.1:" + str(state["adbPort"]),
                           ANDROID_ADB_SERVER_PORT=str(state["adbPort"]), ADB_SERVER_PORT=str(state["adbPort"]))
        save_state(work, state)
        def started(key):
            def persist(value):
                state[key] = value
                save_state(work, state)
            return persist
        server = OwnedChild(adb_server_arguments(state), environment, output, "adb-server", started("adbProcess"))
        children["adb-server"] = server
        wait_server_ready(state, server)
        device = Device(state, commands)
        commands.execute([state["tools"]["emulator"]["path"], "-accel-check"], timeout=30)
        emulator = OwnedChild([state["tools"]["emulator"]["path"], "-avd", state["avdName"], "-port", str(port),
                               "-no-window", "-no-audio", "-no-boot-anim", "-no-snapshot", "-wipe-data", "-gpu",
                               "swiftshader_indirect", "-accel", "on", "-memory", "4096", "-no-metrics",
                               "-adb-path", state["tools"]["adb"]["path"]],
                              environment, output, "emulator", started("emulatorProcess"))
        children["emulator"] = emulator
        device.wait(timeout=240)
        end = time.monotonic() + 240
        while device.value(["getprop", "sys.boot_completed"]) != "1":
            require(time.monotonic() < end, "Owned VM boot deadline exceeded")
            emulator.healthy(); server.healthy(); time.sleep(2)
        require(device.command("emu", "avd", "name")[1].splitlines()[0] == state["avdName"], "Explicit serial belongs to another AVD")
        record["deviceBefore"] = assert_device(device, expected, args.profile)
        stage = "fixture staging"
        record["staging"] = provision(device, target, inventory, state, work)
        stage = "native suite execution"
        record["suiteReport"] = "native-suite-result.json"
        record["suite"] = execute_suite(device, state, producer, work, output, emulator, server)
        record["deviceAfter"] = assert_device(device, expected, args.profile)
        verify_staged_deployment(target, inventory)
        record["deploymentAfter"] = verify_remote_deployment(device, state["deviceRoot"], inventory)
        # Source and SDK input stability is checked before any pass publication.
        require(capture_source(ROOT) == record["source"], "Committed native/controller source changed during execution")
        _, after = verify_expected(args.expected_identity, sdk, args.profile, commands)
        require(after == reviewed, "Reviewed SDK image/tool inventory changed during execution")
        record["producer"]["records"] = [
            {"path": "build-info/" + name, **identity(work / "original-payload/build-info" / name, 16 * 1024**2)}
            for name in ("ci-build.json", "compiler-build.json", "adapter-build.json", "miri-sysroot.json")]
        require(read_selection(args.selection) == selection, "Runtime selection changed during execution")
        verify_runtime_payload(work / "original-payload", "android-x64", selection)
    except BaseException as error:
        failed = error
        record["failedStage"] = stage
        record["error"] = redact(str(error))[-4096:]
    finally:
        if state is not None:
            record["fixtureMount"] = state.get("fixtureMount")
            cleanup = cleanup_resources(state, work, commands, children)
            record["cleanup"] = cleanup
            if cleanup["status"] != "confirmed" and failed is None:
                failed = RuntimeError("Device/VM cleanup is unconfirmed")
                record["error"] = str(failed)
        else:
            record["cleanup"] = {"status": "not-started"}
        record["commands"] = commands.records
        if failed is None and state and state.get("suiteVerified") and record["cleanup"]["status"] == "confirmed":
            record.update(status="executed-diagnostic", diagnosticExecution=True, runtimeExecuted=True, deviceExecuted=True)
        write_json(output / REPORT, record)
    if failed is not None:
        raise failed
    require(record["diagnosticExecution"], "No real original-suite execution evidence")
    return record


def cleanup(work_root, output_dir):
    require_hosted_runner()
    require(sys.platform == "linux", "Cleanup requires the original hosted Linux job")
    work, output = confined(work_root, exists=True), confined(output_dir, exists=True)
    ensure_disjoint_build_root(work, ROOT, output)
    state = load_state(work, output)
    private_environment = command_environment(work, ROOT)
    private_environment.update(ADB_SERVER_SOCKET="tcp:127.0.0.1:" + str(state["adbPort"]),
                               ANDROID_ADB_SERVER_PORT=str(state["adbPort"]), ADB_SERVER_PORT=str(state["adbPort"]))
    commands = HostCommands(output, private_environment)
    # Keep logs from earlier stages; resumption never overwrites their names.
    indexes = [int(path.stem.split("-")[1]) for path in output.glob("command-*.log")
               if re.fullmatch(r"command-[0-9]+", path.stem)]
    commands.counter = max(indexes, default=0)
    result = cleanup_resources(state, work, commands)
    write_json(output / "cleanup-resume.json", {"source": state["source"], "cleanup": result,
                                               "diagnosticExecution": False, "nextUidExecuted": False,
                                               "availability": False, "commands": commands.records})
    require(result["status"] == "confirmed", "Resumed cleanup is uncertain; diagnostic acceptance remains false")
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    stages = parser.add_subparsers(dest="stage", required=True)
    resolver = stages.add_parser("resolve")
    resolver.add_argument("--output-dir", required=True, type=Path)
    resolver.add_argument("--run-id")
    runner = stages.add_parser("run")
    runner.add_argument("--profile", required=True, choices=tuple(PROFILES))
    for name in ("sdk-root", "ndk", "expected-identity", "selection", "downloads", "work-root", "output-dir"):
        runner.add_argument("--" + name, required=True, type=Path)
    runner.add_argument("--serial", required=True)
    cleaner = stages.add_parser("cleanup")
    cleaner.add_argument("--work-root", required=True, type=Path)
    cleaner.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args(argv)
    require_hosted_runner()
    previous = signal.getsignal(signal.SIGTERM)
    def interrupted(_number, _frame):
        raise RuntimeError("Hosted controller received SIGTERM; cleanup required")
    try:
        signal.signal(signal.SIGTERM, interrupted)
        if args.stage == "resolve":
            resolve(args.output_dir, args.run_id)
        elif args.stage == "run":
            run_device(args)
        else:
            cleanup(args.work_root, args.output_dir)
    finally:
        signal.signal(signal.SIGTERM, previous)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (RuntimeError, ValueError, OSError, subprocess.SubprocessError, ET.ParseError) as error:
        print("Android device diagnostic failed: " + redact(str(error))[-4096:], file=sys.stderr)
        raise SystemExit(1)
