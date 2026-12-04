#!/usr/bin/env python3
"""Statically verify the exact unsigned Android toolchain candidate APK.

This is an APK archive/compiled-manifest verifier, not a signing, PackageManager,
Next-UID, runtime, promotion or availability gate. Every source and tool identity
is supplied and hash-bound by the hosted candidate producer; this command has
no SDK/tool/latest-artifact discovery fallback.
"""

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path, PurePosixPath
import re
import selectors
import signal
import stat
import struct
import subprocess
import sys
import time
import zipfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tool/ci"))
from ci_support import redact, require_hosted_runner, sha256, write_json
from toolchain_driver_build import json_input as driver_json_input, read_bytes, require_same_record
import package_installer

CONTRACT_SHA = "67b384e0be946af43796852ceb920f15ee0b5c42"
CORE_SHA = "97cad7ed134f6f9f3f1dae00a1a4a51586b4a524"
PACKAGE = "com.azurekiln.qfli.rust.toolchain"
MODULE = "android/toolchain"
MODULE_REPORT = "verification.json"
REPORT = "toolchain-apk-static-verification.json"
EXPECTED_SCHEMA = 1
TOOLS_SCHEMA = 1
MAX_APK_BYTES = 4 * 1024**3
MAX_APK_MEMBERS = 100_000
MAX_APK_EXPANDED_BYTES = 8 * 1024**3
MAX_APK_METADATA_BYTES = 64 * 1024**2
MAX_TOOL_STREAM_BYTES = 2 * 1024**2
MAX_TOOL_LOG_BYTES = 2 * 1024**2
AGP_VCS_PATH = "META-INF/version-control-info.textproto"
AGP_VCS_BYTES = b"generate_error_reason: NO_SUPPORTED_VCS_FOUND\n"
AGP_VCS_SHA256 = "38d377afa76b6364e5bf551cf4ffec1a881a46102a0047f523fbf148e0df6928"
EXPECTED_KEYS = {
    "schema", "source", "sourceObjects", "contractSha", "coreSha", "packageName",
    "version", "versionCode", "apk", "manifestSha256", "capabilitiesSha256",
    "moduleVerification", "driverBuildReceipt", "nativeRuntimeSource", "nativeProducer",
    "assets", "nativeFiles",
}
IDENTITY_KEYS = {"size", "sha256"}
SOURCE_KEYS = {"repository", "commit", "ref", "event", "runId", "runAttempt"}
PRODUCER_KEYS = {"runId", "runAttempt", "sourceCommit"}
EXPECTED_SOURCE_OBJECTS = {
    "native", "scripts", ".github/workflows/native-runtime.yml", "tool/ci",
    "android/toolchain", "toolchain", "pubspec.yaml",
}
ASSET_KEYS = {"path", "size", "sha256"}
NATIVE_KEYS = {"path", "abi", "kind", "size", "sha256"}
STRING_VALUES = {
    "protocol": "qfli_toolchain_metadata_protocol",
    "language": "qfli_toolchain_metadata_language",
    "version": "qfli_toolchain_metadata_version",
    "actions": "qfli_toolchain_metadata_actions",
    "commands": "qfli_toolchain_metadata_commands",
    "assetsVersion": "qfli_toolchain_metadata_assets_version",
    "manifest": "qfli_toolchain_metadata_manifest",
}
ANDROID = "http://schemas.android.com/apk/res/android"
XMLTREE_ATTR = re.compile(r"^\s*A:\s+([^=\s]+)=(.*)$")
XMLTREE_ELEMENT = re.compile(r"^(\s*)E:\s+([^\s(]+)(?:\s+\(line=\d+\))?\s*$")
RESOURCE_ID = re.compile(r"^@0x([0-9a-fA-F]{8})$")
RESOURCE_NAME = re.compile(r"^\s*resource\s+0x([0-9a-fA-F]{8})\s+string/([A-Za-z0-9_]+)(?: PUBLIC| _PRIVATE_)?$")
BADGING_PACKAGE = re.compile(r"(?m)^package: name='([^']+)' versionCode='([0-9]+)' versionName='([^']*)'(?:\s|$)")
BADGING_SDK = re.compile(r"(?m)^sdkVersion:'([0-9]+)'\s*$")
BADGING_TARGET_SDK = re.compile(r"(?m)^targetSdkVersion:'([0-9]+)'\s*$")


class ApkVerificationError(RuntimeError):
    """The candidate, expected contract, SDK toolchain or static APK differs."""


def require(condition, message):
    if not condition:
        raise ApkVerificationError(message)


def exact_keys(value, keys, label):
    require(isinstance(value, dict) and set(value) == set(keys), label + " fields differ")


def no_links(path):
    path = Path(path)
    require(all(not package_installer.is_link(parent) for parent in (path, *path.parents)),
            "Verifier path traverses a link: " + path.name)
    return path


def regular(path, maximum):
    path = no_links(path)
    require(not package_installer.is_link(path), "Verifier input traverses a link: " + path.name)
    info = path.stat()
    require(stat.S_ISREG(info.st_mode) and info.st_size <= maximum,
            "Verifier input is not a bounded regular file: " + path.name)
    return info


def identity(path, maximum=MAX_APK_BYTES):
    info = regular(path, maximum)
    return {"size": info.st_size, "sha256": sha256(path)}


def strict_json(path, maximum):
    document = driver_json_input(Path(path), maximum)
    pending = [document]
    while pending:
        value = pending.pop()
        if isinstance(value, dict):
            pending.extend(value.keys())
            pending.extend(value.values())
        elif isinstance(value, list):
            pending.extend(value)
        elif isinstance(value, str):
            try:
                value.encode("utf-8", errors="strict")
            except UnicodeError:
                raise ApkVerificationError("Invalid Unicode in verifier JSON") from None
            require("\0" not in value, "NUL is forbidden in verifier JSON")
    return document


def runner_root():
    require_hosted_runner()
    value = Path(os.environ["RUNNER_TEMP"]).absolute()
    require(value.is_dir() and not package_installer.is_link(value), "RUNNER_TEMP must be an existing unlinked directory")
    return value.resolve()


def confined_file(path, temp, label, maximum):
    path = no_links(Path(path).absolute())
    require(not package_installer.is_link(path), label + " must not be a link")
    resolved = path.resolve(strict=True)
    require(resolved.is_relative_to(temp) and resolved != temp,
            label + " must stay below RUNNER_TEMP")
    regular(resolved, maximum)
    return resolved


def confined_directory(path, base, label):
    path = no_links(Path(path).absolute())
    require(not package_installer.is_link(path), label + " must not be a link")
    resolved = path.resolve(strict=True)
    require(resolved.is_relative_to(base) and resolved != base and resolved.is_dir(),
            label + " must be a directory within its owned root")
    cursor = resolved
    while cursor != base:
        require(not package_installer.is_link(cursor), label + " traverses a link")
        cursor = cursor.parent
    return resolved


def load_input_document(path, expected_digest, maximum, label):
    require(re.fullmatch(r"[0-9a-f]{64}", str(expected_digest or "")), label + " digest is malformed")
    observed = identity(path, maximum)
    require(observed["sha256"] == expected_digest, label + " differs from its explicit expected SHA-256")
    document = strict_json(path, maximum)
    require(isinstance(document, dict), label + " must be a JSON object")
    return document, observed


def validate_identity(value, label, *, allow_empty=False):
    exact_keys(value, IDENTITY_KEYS, label)
    require(type(value["size"]) is int and (value["size"] >= 0 if allow_empty else value["size"] > 0)
            and isinstance(value["sha256"], str) and re.fullmatch(r"[0-9a-f]{64}", value["sha256"]),
            label + " byte identity is invalid")


def validate_source(expected, root):
    source = expected["source"]
    exact_keys(source, SOURCE_KEYS, "Candidate source")
    require(source["repository"] == os.environ.get("GITHUB_REPOSITORY")
            and source["commit"] == os.environ.get("GITHUB_SHA")
            and re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", source["repository"])
            and re.fullmatch(r"[0-9a-f]{40}", source["commit"])
            and isinstance(source["ref"], str) and source["ref"].startswith("refs/")
            and source["ref"] == os.environ.get("GITHUB_REF")
            and source["event"] == os.environ.get("GITHUB_EVENT_NAME")
            and source["event"] in ("pull_request", "push", "workflow_dispatch")
            and str(source["runId"]) == os.environ.get("GITHUB_RUN_ID")
            and str(source["runAttempt"]) == os.environ.get("GITHUB_RUN_ATTEMPT")
            and re.fullmatch(r"[1-9][0-9]*", str(source["runId"]))
            and re.fullmatch(r"[1-9][0-9]*", str(source["runAttempt"])),
            "Candidate source/run identity differs from this workflow")
    objects = expected["sourceObjects"]
    exact_keys(objects, EXPECTED_SOURCE_OBJECTS, "Candidate source object inventory")
    for path, blob in objects.items():
        require(isinstance(blob, str) and re.fullmatch(r"[0-9a-f]{40}", blob),
                "Candidate source object is malformed: " + path)
        actual = package_installer.subprocess.check_output(["git", "rev-parse", "HEAD:" + path],
                                                            cwd=root, text=True).strip()
        require(actual == blob, "Candidate source object differs from checkout: " + path)
    dirty = package_installer.subprocess.check_output(
        ["git", "status", "--porcelain=v1", "--untracked-files=all", "--", *sorted(objects)],
        cwd=root, text=True).strip()
    require(not dirty, "Candidate verifier source inputs are not clean")
    head = package_installer.subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
    require(head == source["commit"], "Candidate verifier checkout SHA differs")


def validate_expected(expected, apk_identity):
    exact_keys(expected, EXPECTED_KEYS, "Static APK expected document")
    require(type(expected["schema"]) is int and expected["schema"] == EXPECTED_SCHEMA
            and expected["contractSha"] == CONTRACT_SHA and expected["coreSha"] == CORE_SHA
            and expected["packageName"] == PACKAGE,
            "Static APK expected contract/Core/package identity differs")
    require(isinstance(expected["version"], str) and 0 < len(expected["version"]) <= 128
            and type(expected["versionCode"]) is int and 1 <= expected["versionCode"] <= 2100000000,
            "Static APK version identity is invalid")
    validate_identity(expected["apk"], "Expected APK")
    require(expected["apk"] == apk_identity, "APK bytes differ from the producer's frozen candidate")
    for key in ("manifestSha256", "capabilitiesSha256"):
        require(re.fullmatch(r"[0-9a-f]{64}", str(expected[key])), "Expected " + key + " is malformed")
    for key in ("moduleVerification", "driverBuildReceipt", "nativeRuntimeSource"):
        validate_identity(expected[key], key)
    producer = expected["nativeProducer"]
    exact_keys(producer, {"runId", "runAttempt", "sourceCommit"}, "Native producer identity")
    require(re.fullmatch(r"[1-9][0-9]*", str(producer["runId"]))
            and re.fullmatch(r"[1-9][0-9]*", str(producer["runAttempt"]))
            and re.fullmatch(r"[0-9a-f]{40}", str(producer["sourceCommit"])),
            "Native producer identity is malformed")
    return expected


def module_verifier(root):
    path = Path(root) / MODULE / "prepare_inputs.py"
    regular(path, 4 * 1024**2)
    name = "_qfli_android_apk_prepare_inputs"
    spec = importlib.util.spec_from_file_location(name, path)
    require(spec is not None and spec.loader is not None, "Existing module verifier is unavailable")
    module = importlib.util.module_from_spec(spec)
    previous = sys.modules.get(name)
    sys.modules[name] = module
    try:
        spec.loader.exec_module(module)
        return module
    finally:
        if previous is None:
            sys.modules.pop(name, None)
        else:
            sys.modules[name] = previous


def validate_module_stage(stage, expected, module, *, root=ROOT):
    require(stage == (Path(root) / MODULE / "build/generated/verified-toolchain").resolve(),
            "APK stage must be the module's final generated verified-toolchain directory")
    files = module.regular_tree(stage)
    manifest_path = stage / "assets/qfli-toolchain/manifest.json"
    capabilities_path = stage / "assets/qfli-toolchain/capabilities.json"
    manifest, capabilities = module.verify_manifest(stage, expected["manifestSha256"],
                                                     expected["capabilitiesSha256"])
    require(manifest["packageName"] == expected["packageName"]
            and manifest["toolchainVersion"] == expected["version"]
            and type(expected["versionCode"]) is int
            and module.pubspec_version() == (expected["version"], expected["versionCode"]),
            "Final staged manifest package/version differs from expected candidate/source pubspec")
    report_path = stage / MODULE_REPORT
    validate_identity(expected["moduleVerification"], "Module verification")
    require(identity(report_path, 1024 * 1024) == expected["moduleVerification"],
            "Final module verification report differs from expected candidate")
    report = module.json_input(report_path, 1024 * 1024)
    expected_module_keys = {"schema", "status", "packageName", "manifestSha256", "capabilitiesSha256",
                            "coreRevision", "contractSha", "nativeRuntimeSourceSha256",
                            "nativeDriverBuildSha256", "runtimeExecuted", "deviceExecuted",
                            "nativeProducer", "abis", "version", "versionCode"}
    exact_keys(report, expected_module_keys, "Module verification report")
    require(type(report["schema"]) is int and report["schema"] == 1
            and report["status"] == "package_inputs_verified_not_device_accepted"
            and report["packageName"] == PACKAGE and report["manifestSha256"] == expected["manifestSha256"]
            and report["capabilitiesSha256"] == expected["capabilitiesSha256"]
            and report["coreRevision"] == CORE_SHA and report["contractSha"] == CONTRACT_SHA
            and report["runtimeExecuted"] is False and report["deviceExecuted"] is False
            and report["abis"] == ["arm64-v8a", "x86_64"]
            and report["version"] == expected["version"] and report["versionCode"] == expected["versionCode"],
            "Module verification report has invalid static-only identity")
    require_same_record(report["nativeProducer"], expected["nativeProducer"])
    require(expected["nativeRuntimeSource"]["sha256"] == report["nativeRuntimeSourceSha256"]
            and expected["driverBuildReceipt"]["sha256"] == report["nativeDriverBuildSha256"],
            "Module report does not bind the original selector and driver receipt")
    expected_assets = expected["assets"]
    require(isinstance(expected_assets, list) and 2 <= len(expected_assets) <= 100002,
            "Expected APK assets are missing or exceed their bound")
    asset_paths = []
    expected_asset_files = set()
    for row in expected_assets:
        exact_keys(row, ASSET_KEYS, "Expected asset row")
        package_installer.safe_relative(row["path"])
        require(row["path"].startswith("assets/qfli-toolchain/") and type(row["size"]) is int and row["size"] >= 0
                and re.fullmatch(r"[0-9a-f]{64}", str(row["sha256"])), "Expected APK asset identity is invalid")
        require(row["path"] not in expected_asset_files, "Expected APK asset path is duplicated")
        expected_asset_files.add(row["path"])
        asset_paths.append(row["path"])
        stage_path = stage / row["path"]
        require(identity(stage_path, 4 * 1024**3) == {"size": row["size"], "sha256": row["sha256"]},
                "Final staged asset differs from expected APK bytes: " + row["path"])
    require(asset_paths == sorted(asset_paths), "Expected APK assets must be sorted by path")
    validate_asset_projection(stage, manifest, expected_assets, module)
    require(manifest_path.relative_to(stage).as_posix() in files
            and capabilities_path.relative_to(stage).as_posix() in files,
            "Final generated stage omits manifest/capability bytes")
    # The module has one source of compiled metadata references. Verify these
    # exact generated files against the final manifest; runtime PackageManager
    # type/value proof remains explicitly false.
    source_manifest = module.android_manifest(manifest)
    source_resources = module.android_metadata_strings(manifest)
    require(read_bytes(stage / "AndroidManifest.xml", 1024**2) == source_manifest,
            "Generated AndroidManifest.xml differs from the final installed manifest")
    resource_path = stage / "res/values/qfli_toolchain_metadata.xml"
    require(read_bytes(resource_path, 1024**2) == source_resources,
            "Generated Android string resources differ from the final installed manifest")
    expected_module_files = {"AndroidManifest.xml", "assets", "jniLibs", "res", MODULE_REPORT}
    require({relative.split("/", 1)[0] for relative in files} == expected_module_files,
            "Final generated module stage has extra or missing roots")
    expected_native = expected["nativeFiles"]
    require(isinstance(expected_native, list) and 2 <= len(expected_native) <= 4096,
            "Expected APK native inventory is empty or exceeds its bound")
    native_paths, by_abi = [], {"arm64-v8a": {}, "x86_64": {}}
    for row in expected_native:
        exact_keys(row, NATIVE_KEYS, "Expected native row")
        package_installer.safe_relative(row["path"])
        require(row["abi"] in by_abi and row["path"].startswith("lib/" + row["abi"] + "/")
                and row["kind"] in ("pie", "shared") and type(row["size"]) is int and row["size"] > 0
                and re.fullmatch(r"[0-9a-f]{64}", str(row["sha256"])), "Expected native identity is invalid")
        filename = row["path"].split("/", 2)[2]
        module.native_name(filename)
        require(filename not in by_abi[row["abi"]], "Duplicate native basename in expected APK")
        stage_path = stage / "jniLibs" / row["abi"] / filename
        require(identity(stage_path, 2 * 1024**3) == {"size": row["size"], "sha256": row["sha256"]},
                "Final staged native bytes differ from expected APK: " + row["path"])
        binary = module.verify_elf(stage_path, row["abi"], row["kind"])
        by_abi[row["abi"]][filename] = {**row, "dependencies": binary["dependencies"]}
        native_paths.append(row["path"])
    require(native_paths == sorted(native_paths), "Expected APK native files must be sorted by path")
    for abi, libraries in by_abi.items():
        require(module.DRIVER in libraries and libraries[module.DRIVER]["kind"] == "pie",
                "Both ABIs require the distinct Android PIE driver")
        require(libraries[module.DRIVER]["size"] > 0, "Android PIE driver is empty")
        require(len([row for row in libraries.values() if row["kind"] == "pie"]) == 1,
                "Each ABI must contain exactly one PIE driver")
        for filename, row in libraries.items():
            require(all(module.is_system_library(name, "android")
                        or name in libraries and libraries[name]["kind"] == "shared"
                        for name in row["dependencies"]),
                    "APK native dependency is outside the closed selected ABI closure: " + abi + "/" + filename)
    require(all(any(row["kind"] == "shared" for row in libraries.values())
                for libraries in by_abi.values()),
            "Both universal APK ABIs require their selected shared runtime closure")
    expected_files = {"AndroidManifest.xml", "res/values/qfli_toolchain_metadata.xml", MODULE_REPORT}
    expected_files.update(expected_asset_files)
    expected_files.update("jniLibs/" + row["abi"] + "/" + row["path"].split("/", 2)[2]
                          for row in expected_native)
    require(set(files) == expected_files, "Final module stage contains undeclared or missing files")
    expected_manifest_rows = sorted((row["file"], row["abi"], row["kind"], row["size"], row["sha256"])
                                    for row in manifest["nativeFiles"])
    supplied_manifest_rows = sorted((row["path"].split("/", 2)[2], row["abi"], row["kind"], row["size"], row["sha256"])
                                    for row in expected_native)
    require(expected_manifest_rows == supplied_manifest_rows,
            "Expected APK native inventory differs from exact final manifest rows")
    return manifest, capabilities, report, by_abi


def validate_asset_projection(stage, manifest, assets, module):
    """Bind direct data paths/bytes/layout limits, without inventing producer receipts."""
    declared = {"assets/qfli-toolchain/manifest.json", "assets/qfli-toolchain/capabilities.json"}
    rows = manifest["assets"]["files"]
    require(isinstance(rows, list) and len(rows) <= 100000, "Invalid direct asset inventory")
    layouts = {abi: {} for abi in module.ABIS}
    for row in rows:
        exact_keys(row, {"path", "size", "sha256", "abi", "source"}, "Manifest direct asset")
        destination = module.safe_path(row["path"])
        exact_keys(row["source"], {"assetPath"}, "Manifest asset source")
        source = module.safe_path(row["source"]["assetPath"])
        require(source.startswith("qfli-toolchain/data/") and row["abi"] in (*module.ABIS, "common"),
                "Direct asset source/ABI differs")
        validate_identity({key: row[key] for key in IDENTITY_KEYS}, "Manifest direct asset", allow_empty=True)
        require(identity(stage / "assets" / source) == {key: row[key] for key in IDENTITY_KEYS},
                "Manifest direct asset bytes differ")
        with (stage / "assets" / source).open("rb") as stream:
            require(stream.read(4) != b"\x7fELF", "ELF cannot be packaged as private data")
        declared.add("assets/" + source)
        for abi, layout in layouts.items():
            if row["abi"] in (abi, "common"):
                require(destination not in layout, "Duplicate ABI-selected asset destination")
                layout[destination] = row["size"]
    require(declared == {row["path"] for row in assets}, "Expected assets differ from installed manifest inventory")
    for layout in layouts.values():
        require(len(layout) <= manifest["limits"]["assetFiles"]
                and sum(layout.values()) <= manifest["limits"]["assetBytes"], "Selected asset layout exceeds limits")
        require(all(parent.as_posix() not in layout for name in layout
                    for parent in PurePosixPath(name).parents if parent != PurePosixPath(".")),
                "Selected asset layout has a file/directory prefix conflict")


def load_android_tools(path, digest):
    expected, observed = load_input_document(path, digest, 64 * 1024, "Android tool identity")
    exact_keys(expected, {"schema", "buildToolsVersion", "aapt2", "zipalign"}, "Android tool identity")
    require(type(expected["schema"]) is int and expected["schema"] == TOOLS_SCHEMA
            and re.fullmatch(r"[0-9]+(?:\.[0-9]+)+", str(expected["buildToolsVersion"])),
            "Android build-tools version identity is invalid")
    sdk = os.environ.get("ANDROID_SDK_ROOT") or os.environ.get("ANDROID_HOME")
    require(isinstance(sdk, str) and sdk, "Prepared Android SDK root is required for explicit tool-path binding")
    sdk_root = no_links(Path(sdk).absolute()).resolve(strict=True)
    build_root = sdk_root / "build-tools" / expected["buildToolsVersion"]
    require(build_root.is_dir() and not package_installer.is_link(build_root),
            "Reviewed Android build-tools directory is missing or linked")
    tools = {}
    for name in ("aapt2", "zipalign"):
        row = expected[name]
        exact_keys(row, {"path", "size", "sha256"}, "Android " + name + " identity")
        path = Path(row["path"])
        require(path.is_absolute(), "Android " + name + " path must be absolute")
        validate_identity({key: row[key] for key in IDENTITY_KEYS}, "Android " + name)
        resolved = confined_file(path, sdk_root, "Android " + name, 512 * 1024**2)
        require(resolved.parent == build_root.resolve() and resolved.name == name
                and not package_installer.is_link(path),
                "Android " + name + " must come from the exact supplied build-tools version")
        identity_row = identity(resolved, 512 * 1024**2)
        require(identity_row == {"size": row["size"], "sha256": row["sha256"]}
                and os.access(resolved, os.X_OK), "Android " + name + " bytes/mode differ from supplied pin")
        tools[name] = resolved
    return expected, observed, tools


def zip_metadata(bundle, apk_path):
    infos = bundle.infolist()
    require(0 < len(infos) <= MAX_APK_MEMBERS, "APK ZIP member count is empty or exceeds its bound")
    expanded = 0
    metadata_bytes = len(bundle.comment)
    for info in infos:
        metadata_bytes += len(info.filename.encode("utf-8")) + len(info.extra) + len(info.comment) + 46
        expanded += info.file_size
        require(info.file_size >= 0 and info.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
                and expanded <= MAX_APK_EXPANDED_BYTES and metadata_bytes <= MAX_APK_METADATA_BYTES,
                "APK ZIP expanded/metadata bytes exceed bounds")
    # Require one ordinary ZIP at offset zero, no appended data and no APK
    # Signing Block. This producer promises an unsigned candidate.
    size = Path(apk_path).stat().st_size
    with Path(apk_path).open("rb") as stream:
        tail_size = min(size, 22 + 65535)
        stream.seek(size - tail_size)
        tail = stream.read(tail_size)
    eocd = tail.rfind(b"PK\x05\x06")
    require(eocd >= 0 and len(tail) - eocd >= 22, "APK lacks a complete ZIP end record")
    absolute_eocd = size - tail_size + eocd
    disk, central_disk, disk_count, total_count, central_size, central_offset, comment_size = struct.unpack_from(
        "<HHHHIIH", tail, eocd + 4)
    require(disk == central_disk == 0 and disk_count == total_count == len(infos)
            and comment_size == len(tail) - eocd - 22
            and absolute_eocd + 22 + comment_size == size
            and central_offset == bundle.start_dir and central_size == absolute_eocd - central_offset,
            "APK ZIP directory/end-record identity is ambiguous")
    require(bundle.start_dir >= 0, "APK ZIP central-directory offset is invalid")
    with Path(apk_path).open("rb") as stream:
        if bundle.start_dir >= 24:
            stream.seek(bundle.start_dir - 24)
            block_tail = stream.read(24)
            if block_tail[8:] == b"APK Sig Block 42":
                block_size = struct.unpack_from("<Q", block_tail, 0)[0]
                require(block_size + 8 <= bundle.start_dir,
                        "APK signing block length is malformed")
                stream.seek(bundle.start_dir - block_size - 8)
                block_head = stream.read(8)
                require(len(block_head) == 8 and struct.unpack("<Q", block_head)[0] == block_size,
                        "APK signing block sizes disagree")
                raise ApkVerificationError("Diagnostic unsigned APK contains an APK Signing Block")
    require(absolute_eocd + 22 + comment_size == size,
            "APK ZIP contains trailing signing or opaque data")
    validate_zip_local_records(infos, apk_path, bundle.start_dir)


def validate_zip_local_records(infos, apk, central_offset):
    """Reject preambles, hidden records/gaps, aliases and local/central disagreement."""
    cursor = 0
    with Path(apk).open("rb") as stream:
        for info in sorted(infos, key=lambda row: row.header_offset):
            require(info.header_offset == cursor, "APK ZIP has an opaque gap/overlap or preamble")
            stream.seek(cursor)
            header = stream.read(30)
            require(len(header) == 30 and header[:4] == b"PK\x03\x04", "APK local ZIP header is invalid")
            flags, method = struct.unpack_from("<HH", header, 6)
            crc, compressed, expanded = struct.unpack_from("<III", header, 14)
            name_size, extra_size = struct.unpack_from("<HH", header, 26)
            raw_name = stream.read(name_size)
            require(len(raw_name) == name_size and flags == info.flag_bits and method == info.compress_type,
                    "APK local/central ZIP flags or compression differ")
            name = raw_name.decode("utf-8" if flags & 0x800 else "cp437", errors="strict")
            require(name == info.orig_filename, "APK local/central ZIP member paths differ")
            extra = stream.read(extra_size)
            require(len(extra) == extra_size, "APK local ZIP extra data is truncated")
            offset = 0
            while offset < len(extra):
                # AOSP zipalign may append raw zero padding to the local extra.
                if not any(extra[offset:]):
                    break
                require(len(extra) - offset >= 4, "APK local ZIP extra field is truncated")
                tag, length = struct.unpack_from("<HH", extra, offset)
                offset += 4
                require(offset + length <= len(extra) and tag != 1,
                        "APK local ZIP extra field is malformed or ZIP64")
                offset += length
            cursor += 30 + name_size + extra_size + info.compress_size
            require(cursor <= central_offset, "APK local member crosses the central directory")
            if flags & 8:
                require((crc, compressed, expanded) in ((0, 0, 0),
                        (info.CRC, info.compress_size, info.file_size)), "APK descriptor header values differ")
                stream.seek(cursor)
                descriptor = stream.read(16)
                signed = descriptor[:4] == b"PK\x07\x08"
                data = descriptor[4:16] if signed else descriptor[:12]
                require(len(data) == 12 and struct.unpack("<III", data)
                        == (info.CRC, info.compress_size, info.file_size), "APK ZIP data descriptor differs")
                cursor += 16 if signed else 12
            else:
                require((crc, compressed, expanded) == (info.CRC, info.compress_size, info.file_size),
                        "APK local/central ZIP sizes or CRC differ")
            if info.is_dir():
                require(info.file_size == info.compress_size == 0, "APK directory entry has payload")
    require(cursor == central_offset, "Unsigned APK contains an opaque/signing block before its directory")


def _tool_log(log, command, captured, overflow):
    """Publish bounded redacted diagnostics, never the parsing input or raw files."""
    parts = ["Command: " + redact(repr(command)) + "\n"]
    for name in ("stdout", "stderr"):
        parts.append("\n" + name + ":\n")
        if name in overflow:
            parts.append("[stream exceeded capture limit; partial diagnostic omitted]\n")
            continue
        text = bytes(captured[name]).decode("utf-8", errors="replace")
        # A failed/partial tool output may end inside a private key block.
        text = re.sub(r"(?s)-----BEGIN [^-]*PRIVATE KEY-----.*?"
                      r"(?:-----END [^-]*PRIVATE KEY-----|\Z)", "[private key redacted]", text)
        parts.append(redact(text))
    payload = "".join(parts).encode("utf-8")
    if len(payload) > MAX_TOOL_LOG_BYTES:
        marker = b"\n[redacted diagnostic truncated; never used for parsing]\n"
        payload = payload[:MAX_TOOL_LOG_BYTES - len(marker)].decode("utf-8", errors="ignore").encode("utf-8") + marker
    with no_links(Path(log)).open("xb") as stream:
        stream.write(payload)


def _stop_tool(process):
    # Each invocation owns its process group. Close inherited pipe holders too,
    # without granting a new parsing/execution deadline after timeout/overflow.
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass


def capture_tool(command, log, *, cwd, timeout=120):
    """Return complete strict-UTF-8 original stdout from a hosted Linux tool.

    ci_support.run intentionally returns redacted, bounded diagnostics. Those
    bytes cannot establish AAPT structure/types: capture stdout and stderr
    separately here, fail on any overflow, and redact only the published log.
    No raw output is written to disk and no shared runner behavior is changed.
    """
    require_hosted_runner()
    require(sys.platform == "linux", "Android tool capture requires a hosted Linux runner")
    require(timeout > 0, "Android tool capture requires a positive timeout")
    command = [str(part) for part in command]
    captured = {"stdout": bytearray(), "stderr": bytearray()}
    overflow = set()
    process, completed = None, False
    deadline = time.monotonic() + timeout
    try:
        # Tool formatting and numeric spelling must not depend on runner locale.
        environment = {**os.environ, "LC_ALL": "C", "LANG": "C"}
        process = subprocess.Popen(command, cwd=cwd, env=environment, stdin=subprocess.DEVNULL,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                   bufsize=0, start_new_session=True)
        with selectors.DefaultSelector() as selector:
            selector.register(process.stdout, selectors.EVENT_READ, "stdout")
            selector.register(process.stderr, selectors.EVENT_READ, "stderr")
            while selector.get_map():
                remaining = deadline - time.monotonic()
                require(remaining > 0, "Android tool timed out; no partial dump accepted")
                for key, _ in selector.select(remaining):
                    name = key.data
                    room = MAX_TOOL_STREAM_BYTES - len(captured[name])
                    block = os.read(key.fd, min(65536, room + 1))
                    if not block:
                        selector.unregister(key.fileobj)
                        continue
                    captured[name].extend(block[:room])
                    if len(block) > room:
                        overflow.add(name)
                        raise ApkVerificationError("Android tool " + name + " exceeds capture limit; no truncated dump accepted")
            remaining = deadline - time.monotonic()
            require(remaining > 0, "Android tool timed out; no partial dump accepted")
            returncode = process.wait(timeout=remaining)
        completed = True
        require(returncode == 0, "Android tool failed (" + str(returncode) + "); see " + Path(log).name)
        try:
            return bytes(captured["stdout"]).decode("utf-8", errors="strict")
        except UnicodeError:
            raise ApkVerificationError("Android tool stdout is not strict UTF-8") from None
    except subprocess.TimeoutExpired:
        raise ApkVerificationError("Android tool timed out; no partial dump accepted") from None
    finally:
        try:
            if process is not None:
                if not completed:
                    _stop_tool(process)
                for stream in (process.stdout, process.stderr):
                    if stream is not None:
                        stream.close()
                if not completed:
                    try:
                        process.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        raise ApkVerificationError("Android tool cleanup did not finish; dump rejected") from None
        finally:
            _tool_log(log, command, captured, overflow)


def parse_xmltree(text):
    nodes, stack = [], []
    for line in text.splitlines():
        match = XMLTREE_ELEMENT.match(line)
        if match:
            indent, name = len(match.group(1)), match.group(2)
            while stack and stack[-1][0] >= indent:
                stack.pop()
            parent = stack[-1][1] if stack else None
            node = {"name": name, "parent": parent, "attributes": {}, "children": []}
            if parent is not None:
                parent["children"].append(node)
            nodes.append(node)
            stack.append((indent, node))
            continue
        match = XMLTREE_ATTR.match(line)
        if match:
            require(stack, "aapt2 XML tree contains an unattached attribute")
            attribute, raw_value = match.groups()
            attribute = re.sub(r"\(0x[0-9a-fA-F]+\)$", "", attribute)
            attribute = attribute.replace(ANDROID + ":", "android:")
            current = stack[-1][1]["attributes"]
            require(attribute not in current, "aapt2 XML tree repeats an attribute")
            current[attribute] = raw_value.strip()
            continue
        require(not line.strip() or re.fullmatch(
            r'\s*N:\s+android=http://schemas\.android\.com/apk/res/android(?:\s+\(line=\d+\))?\s*', line),
            "aapt2 XML tree contains unknown namespace/text/content")
    require(nodes and nodes[0]["name"] == "manifest" and nodes[0]["parent"] is None,
            "aapt2 XML tree has no manifest root")
    require(all(node is nodes[0] or node["parent"] is not None for node in nodes),
            "aapt2 XML tree has a detached element")
    return nodes


def _quoted_attr(value):
    match = re.fullmatch(r'^"((?:[^"\\]|\\.)*)"(?: \(Raw: "[^"\r\n]*"\))?$', value)
    require(match is not None, "aapt2 XML string attribute is not quoted")
    encoded = '"' + match.group(1) + '"'
    try:
        decoded = json.loads(encoded)
    except (ValueError, UnicodeError):
        raise ApkVerificationError("aapt2 XML string attribute escape is invalid") from None
    require(isinstance(decoded, str), "aapt2 XML attribute is not text")
    return decoded


def _integer_attr(value, expected, label):
    value = value.strip()
    match = re.fullmatch(r"(0x[0-9a-fA-F]+|[0-9]+)(?: \(Raw: \"[^\"]*\"\))?", value)
    require(match is not None, "aapt2 " + label + " is not an integer attribute")
    observed = int(match.group(1), 16 if match.group(1).startswith("0x") else 10)
    require(observed == expected, "aapt2 " + label + " differs from candidate")


def _boolean_attr(value):
    # AAPT2 BinaryPrimitive::PrettyPrint emits unquoted true/false. Quoted
    # strings (even with identical text) cannot satisfy a boolean attribute.
    match = re.fullmatch(r'(true|false)(?: \(Raw: "(?:true|false)"\))?', value)
    require(match is not None, "aapt2 boolean attribute is not a typed boolean")
    return match.group(1) == "true"


def validate_badging(text, expected):
    matches = list(BADGING_PACKAGE.finditer(text))
    require(len(matches) == 1, "aapt2 badging omitted or duplicated package/version identity")
    match = matches[0]
    require(match.group(1) == PACKAGE and match.group(2) == str(expected["versionCode"])
            and match.group(3) == expected["version"], "aapt2 badging package/version differs")
    min_sdk = BADGING_SDK.search(text)
    target_sdk = BADGING_TARGET_SDK.search(text)
    require(min_sdk and min_sdk.group(1) == "29" and target_sdk and target_sdk.group(1) == "36",
            "aapt2 badging min/target SDK differs from the source module")
    native = re.search(r"(?m)^native-code:(.*)$", text)
    require(native is not None and sorted(re.findall(r"'([^']+)'", native.group(1)))
            == ["arm64-v8a", "x86_64"],
            "aapt2 badging native ABI inventory differs")


def validate_manifest_xmltree(text, expected, manifest, module):
    nodes = parse_xmltree(text)
    root = nodes[0]
    root_attrs = root["attributes"]
    required_root = {"package", "android:versionCode", "android:versionName"}
    optional_root = {"platformBuildVersionCode", "platformBuildVersionName",
                     "android:compileSdkVersion", "android:compileSdkVersionCodename"}
    require(required_root <= set(root_attrs) <= required_root | optional_root,
            "Compiled manifest has extra or missing root attributes")
    require(_quoted_attr(root_attrs["package"]) == PACKAGE
            and _quoted_attr(root_attrs["android:versionName"]) == expected["version"],
            "Compiled manifest package/version attribute differs")
    _integer_attr(root_attrs["android:versionCode"], expected["versionCode"], "versionCode")
    for name in ("platformBuildVersionCode", "android:compileSdkVersion"):
        if name in root_attrs:
            _integer_attr(root_attrs[name], 36, name)
    if "platformBuildVersionName" in root_attrs:
        # This unnamespaced attribute has no Android string format constraint.
        # AAPT may compile Android 16's numeric codename as TYPE_INT_DEC.
        value = root_attrs["platformBuildVersionName"]
        if value.startswith('"'):
            require(_quoted_attr(value) == "16", "Compiled platform SDK codename differs")
        else:
            _integer_attr(value, 16, "platformBuildVersionName")
    if "android:compileSdkVersionCodename" in root_attrs:
        require(_quoted_attr(root_attrs["android:compileSdkVersionCodename"]) == "16",
                "Compiled Android SDK codename must be the exact string")
    root_children = root["children"]
    require(sorted(node["name"] for node in root_children) == ["application", "uses-sdk"],
            "Compiled manifest contains permissions, components or unexpected root elements")
    sdk = next(node for node in root_children if node["name"] == "uses-sdk")
    require(set(sdk["attributes"]) == {"android:minSdkVersion", "android:targetSdkVersion"}
            and not sdk["children"], "Compiled uses-sdk is not pure")
    _integer_attr(sdk["attributes"].get("android:minSdkVersion", ""), 29, "minSdkVersion")
    _integer_attr(sdk["attributes"].get("android:targetSdkVersion", ""), 36, "targetSdkVersion")
    application = next(node for node in root_children if node["name"] == "application")
    attrs = application["attributes"]
    require(set(attrs) == {"android:allowBackup", "android:extractNativeLibs",
                           "android:hasCode", "android:label"},
            "Compiled application has extra or missing attributes")
    require(_boolean_attr(attrs["android:allowBackup"]) is False
            and _boolean_attr(attrs["android:extractNativeLibs"]) is True
            and _boolean_attr(attrs["android:hasCode"]) is False
            and _quoted_attr(attrs["android:label"]) == "QFLI Rust Toolchain",
            "Compiled application manifest purity attributes differ")
    metadata = application["children"]
    require(len(metadata) == len(STRING_VALUES) and all(row["name"] == "meta-data" for row in metadata),
            "Compiled application contains components or an unexpected metadata count")
    names = {}
    references = {}
    for node in metadata:
        row = node["attributes"]
        require(set(row) == {"android:name", "android:value"} and not node["children"],
                "Compiled metadata has extra attributes, android:resource or nested content")
        name = _quoted_attr(row["android:name"])
        value = row["android:value"].split(" (Raw: ", 1)[0]
        reference = RESOURCE_ID.fullmatch(value.strip())
        require(reference is not None, "Compiled metadata must reference a typed string resource")
        require(name.startswith(module.PREFIX) and name[len(module.PREFIX):] in STRING_VALUES,
                "Compiled metadata name is outside the closed module contract")
        key = name[len(module.PREFIX):]
        require(key not in names, "Compiled metadata name is duplicated")
        names[key] = name
        references[STRING_VALUES[key]] = int(reference.group(1), 16)
    require(set(names) == set(STRING_VALUES) and len(set(references.values())) == len(STRING_VALUES),
            "Compiled metadata references differ or alias another key")
    return references


def validate_resource_table(text, references, expected_values):
    # AOSP aapt2/Debug.cpp prints the package once, unqualified resource
    # names, then one '(configuration) value' row. String::PrettyPrint puts
    # strings in quotes; primitive/reference/alias values are not strings.
    require(set(expected_values) == set(STRING_VALUES), "Expected metadata values differ")
    lines = [line for line in text.splitlines() if line.strip()]
    require(len(lines) >= 3 and lines[0] == "Binary APK"
            and lines[1] == "Package name=" + PACKAGE + " id=7f",
            "Compiled resource package identity differs")
    header = re.fullmatch(r"\s+type string id=([0-9a-fA-F]{2}) entryCount=7", lines[2])
    require(header is not None and int(header.group(1), 16) > 0,
            "Compiled APK must contain exactly one seven-entry string type")
    string_type = int(header.group(1), 16)
    by_name, values, current = {}, {}, None
    for line in lines[3:]:
        match = RESOURCE_NAME.fullmatch(line)
        if match:
            resource_id, name = match.groups()
            require(name in STRING_VALUES.values() and name not in by_name,
                    "Compiled APK has an extra or duplicated metadata string resource")
            by_name[name] = int(resource_id, 16)
            require(by_name[name] >> 16 == (0x7f << 8) | string_type,
                    "Metadata resource ID belongs to another package/type")
            current = name
            continue
        require(not line.lstrip().startswith("resource "), "Unexpected compiled resource type/name")
        if line.lstrip().startswith("("):
            require(current is not None and current not in values,
                    "Compiled metadata has duplicate/localized resource values")
            match = re.fullmatch(r'\s*\(\) "([^"\\\r\n]*)"\s*', line)
            require(match is not None, "Compiled metadata must be a default-config exact string, not a scalar/alias")
            values[current] = match.group(1)
        else:
            raise ApkVerificationError("Unexpected compiled resource table content")
    require(set(by_name) == set(values) == set(STRING_VALUES.values())
            and len(set(by_name.values())) == 7, "Compiled APK omits or aliases a metadata string resource")
    require(by_name == references, "Compiled manifest metadata points to another resource")
    require(values == {STRING_VALUES[key]: value for key, value in expected_values.items()},
            "Compiled resource values differ from the exact seven source strings")
    return {"resourceIds": by_name, "values": expected_values,
            "stringResourceTableEntries": len(by_name), "compiledStringValuesVerified": True}


def expected_archive_members(expected, module):
    files = {row["path"] for row in expected["assets"]}
    files.update(row["path"] for row in expected["nativeFiles"])
    files.update({"AndroidManifest.xml", "resources.arsc", AGP_VCS_PATH,
                  "META-INF/com/android/build/gradle/app-metadata.properties"})
    require("assets/qfli-toolchain/manifest.json" in files
            and "assets/qfli-toolchain/capabilities.json" in files,
            "APK expected inventory omits installed contract documents")
    return files


def validate_archive(apk, stage, expected, module):
    expected_files = expected_archive_members(expected, module)
    with zipfile.ZipFile(apk, "r") as bundle:
        entries = package_installer.archive_index(bundle)
        zip_metadata(bundle, apk)
        actual_files = {name for name, info in entries.items() if not info.is_dir()}
        require(all(stat.S_IFMT(info.external_attr >> 16) in
                    ((0, stat.S_IFDIR) if info.is_dir() else (0, stat.S_IFREG))
                    for info in entries.values()), "APK ZIP entry mode disagrees with its file/directory path")
        require(actual_files == expected_files,
                "APK ZIP file inventory differs from the exact candidate allowlist; extra/missing files present")
        directories = {name for name, info in entries.items() if info.is_dir()}
        required_dirs = set()
        for name in expected_files:
            path = PurePosixPath(name)
            required_dirs.update(parent.as_posix() for parent in path.parents if parent != PurePosixPath("."))
        require(directories.issubset(required_dirs), "APK ZIP contains undeclared directory entries")
        require({name.split("/", 2)[1] for name in actual_files if name.startswith("lib/")} ==
                {"arm64-v8a", "x86_64"}, "Universal APK ABI directories differ")
        require(not any(name.endswith((".dex", ".jar", ".class"))
                        or name.startswith(("assets/flutter_assets/", "lib/armeabi-v7a/", "lib/x86/"))
                        for name in actual_files), "APK contains executable Flutter, Dex or extra ABI content")
        require(not any(name.upper().startswith("META-INF/") and (
                    name.upper().endswith((".RSA", ".DSA", ".EC", ".SF"))
                    or name.upper() == "META-INF/MANIFEST.MF"
                    or name.upper().split("/")[-1].startswith("SIG-"))
                        for name in actual_files), "Unsigned candidate contains v1 signature files")
        for row in expected["assets"]:
            info = entries[row["path"]]
            require(info.file_size == row["size"] and package_installer.member_hash(bundle, entries, row["path"])
                    == row["sha256"], "APK asset bytes differ from expected source: " + row["path"])
        for row in expected["nativeFiles"]:
            info = entries[row["path"]]
            require(info.file_size == row["size"]
                    and info.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
                    and package_installer.member_hash(bundle, entries, row["path"]) == row["sha256"],
                    "APK native member differs from expected source: " + row["path"])
        vcs = entries[AGP_VCS_PATH]
        require(vcs.file_size == len(AGP_VCS_BYTES)
                and bundle.read(vcs) == AGP_VCS_BYTES
                and package_installer.member_hash(bundle, entries, AGP_VCS_PATH) == AGP_VCS_SHA256,
                "AGP standalone-module version-control metadata differs from exact reviewed bytes")
        for name in ("AndroidManifest.xml", "resources.arsc",
                     "META-INF/com/android/build/gradle/app-metadata.properties"):
            info = entries[name]
            require(0 < info.file_size <= MAX_APK_METADATA_BYTES,
                    "APK compiled metadata is empty or oversized")
            package_installer.member_hash(bundle, entries, name)  # Also verify CRC/decompression.
    return {"archiveFiles": len(expected_files), "assetFiles": len(expected["assets"]),
            "nativeFiles": len(expected["nativeFiles"]), "abis": ["arm64-v8a", "x86_64"]}


def verify_apk(apk: Path, stage: Path, expected_file: Path, expected_sha256: str,
               android_tools_file: Path, android_tools_sha256: str,
               output_dir: Path, *, root=ROOT) -> dict:
    """Audit final generated bytes; never execute code from the candidate APK."""
    temporary = runner_root()  # Guard before callable reads, mkdir or subprocesses.
    require(sys.platform == "linux", "APK static verification requires a GitHub-hosted Linux runner")
    paths = (apk, stage, expected_file, android_tools_file, output_dir, root)
    require(all(Path(path).is_absolute() for path in paths), "All verifier paths must be explicit and absolute")
    root = no_links(Path(root)).resolve(strict=True)
    stage = confined_directory(stage, root / MODULE / "build/generated", "Final generated stage")
    apk = confined_file(apk, temporary, "Candidate APK", MAX_APK_BYTES)
    expected_file = confined_file(expected_file, temporary, "Frozen expected JSON", 64 * 1024**2)
    android_tools_file = confined_file(android_tools_file, temporary, "Android tools JSON", 64 * 1024)
    output = no_links(Path(output_dir)).resolve()
    require(output.is_relative_to(temporary) and output != temporary and not output.exists(),
            "Verifier output must be a fresh directory below RUNNER_TEMP")
    for protected in (root, stage, apk, expected_file, android_tools_file):
        require(not output.is_relative_to(protected) and not protected.is_relative_to(output),
                "Verifier output overlaps a protected input/source")
    expected, expected_identity = load_input_document(expected_file, expected_sha256, 64 * 1024**2,
                                                     "Frozen expected JSON")
    apk_identity = identity(apk)
    validate_expected(expected, apk_identity)
    validate_source(expected, root)
    module = module_verifier(root)
    require(module.ROOT == root and module.CONTRACT_SHA == CONTRACT_SHA
            and module.METADATA_STRINGS == STRING_VALUES, "Module source identity differs")
    manifest, capabilities, module_report, native = validate_module_stage(stage, expected, module, root=root)
    tools_record, tools_identity, tools = load_android_tools(android_tools_file, android_tools_sha256)
    for tool in tools.values():
        require(not tool.is_relative_to(output) and not output.is_relative_to(tool.parent),
                "Verifier output overlaps prepared Android tools")
    frozen_stage = {name: identity(path) for name, path in module.regular_tree(stage).items()}
    output.mkdir(parents=True, mode=0o700)
    record = {"schema": 1, "status": "failed", "contractSha": CONTRACT_SHA, "coreSha": CORE_SHA,
              "packageName": PACKAGE, "apk": apk_identity, "expectedSha256": expected_identity["sha256"],
              "androidToolsSha256": tools_identity["sha256"], "androidTools": tools_record,
              "source": expected["source"], "sourceObjects": expected["sourceObjects"],
              "manifestSha256": expected["manifestSha256"],
              "capabilitiesSha256": expected["capabilitiesSha256"],
              "nativeProducer": expected["nativeProducer"],
              "moduleVerification": expected["moduleVerification"],
              "driverBuildReceipt": expected["driverBuildReceipt"],
              "nativeRuntimeSource": expected["nativeRuntimeSource"],
              "runtimeExecuted": False, "deviceExecuted": False, "nextUidExecuted": False,
              "packageManagerStringTypesVerified": False, "availability": False,
              "signing": "unsigned", "version": expected["version"], "versionCode": expected["versionCode"]}
    try:
        archive = validate_archive(apk, stage, expected, module)
        badging = capture_tool([tools["aapt2"], "dump", "badging", apk], output / "aapt2-badging.log",
                               cwd=root, timeout=120)
        validate_badging(badging, expected)
        tree = capture_tool([tools["aapt2"], "dump", "xmltree", "--file", "AndroidManifest.xml", apk],
                            output / "aapt2-xmltree.log", cwd=root, timeout=120)
        references = validate_manifest_xmltree(tree, expected, manifest, module)
        resources = capture_tool([tools["aapt2"], "dump", "resources", apk], output / "aapt2-resources.log",
                                 cwd=root, timeout=120)
        metadata = validate_resource_table(resources, references, module.android_metadata_values(manifest))
        capture_tool([tools["zipalign"], "-c", "-P", "16", "4", apk], output / "zipalign.log", cwd=root, timeout=120)
        require(identity(apk) == apk_identity, "Candidate APK changed during static verification")
        require(identity(expected_file, 64 * 1024**2) == expected_identity
                and identity(android_tools_file, 64 * 1024) == tools_identity,
                "Frozen expected/tools documents changed during static verification")
        require({name: identity(path) for name, path in module.regular_tree(stage).items()} == frozen_stage,
                "Final generated stage changed during static verification")
        require(load_android_tools(android_tools_file, android_tools_sha256)[0] == tools_record,
                "Prepared Android tools changed during static verification")
        validate_source(expected, root)
        record.update(status="unsigned_candidate_static_verified_not_runtime_accepted",
                      archive=archive, metadata=metadata, nativeInventory=native,
                      zipAlignment={"verified": True, "pageSizeKiB": 16, "alignmentBytes": 4},
                      compiledManifestPurityVerified=True)
    except BaseException as error:
        record["error"] = redact(str(error))[-4096:]
        raise
    finally:
        write_json(output / REPORT, record)
    return record


def main(argv=None):
    require_hosted_runner()
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    verify = modes.add_parser("verify")
    for option in ("apk", "stage", "expected", "android-tools", "output-dir"):
        verify.add_argument("--" + option, type=Path, required=True)
    verify.add_argument("--expected-sha256", required=True)
    verify.add_argument("--android-tools-sha256", required=True)
    args = parser.parse_args(argv)
    report = verify_apk(args.apk, args.stage, args.expected, args.expected_sha256,
                        args.android_tools, args.android_tools_sha256, args.output_dir)
    print(json.dumps(report, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
