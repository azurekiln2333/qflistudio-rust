#!/usr/bin/env python3
"""Verify existing toolchain inputs and copy exact bytes on a hosted runner.

This is a packaging consumer, not Core's capability codec/generator, a native
builder, or an execution/release gate. It deliberately accepts only unavailable
Rust profiles until the reviewed Core/Next integration enables proved actions.
"""

import argparse
import importlib.util
import json
import mmap
import os
from pathlib import Path
import re
import shutil
import stat
import struct
import subprocess
import sys
import tempfile
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tool/ci"))
sys.path.insert(0, str(ROOT / "scripts"))
from ci_support import redact, require_hosted_runner, sha256
from app_build import (
    RUNTIME_INPUTS, git_value, validate_runtime_selection_source,
    verify_runtime_payload,
)
from package_miri_runtime import inspect_elf, is_system_library

PACKAGE = "com.azurekiln.qfli.rust.toolchain"
PROTOCOL = "qfli-toolchain/1"
CONTRACT_SHA = "67b384e0be946af43796852ceb920f15ee0b5c42"
ABIS = {"arm64-v8a": "android-arm64", "x86_64": "android-x64"}
DRIVER = "libqfli_toolchain.so"
PREFIX = "com.azurekiln.qfli.toolchain."
METADATA_STRINGS = {
    "protocol": "qfli_toolchain_metadata_protocol",
    "language": "qfli_toolchain_metadata_language",
    "version": "qfli_toolchain_metadata_version",
    "actions": "qfli_toolchain_metadata_actions",
    "commands": "qfli_toolchain_metadata_commands",
    "assetsVersion": "qfli_toolchain_metadata_assets_version",
    "manifest": "qfli_toolchain_metadata_manifest",
}
ANDROID = "http://schemas.android.com/apk/res/android"
TOOLS = "http://schemas.android.com/tools"
MANIFEST_KEYS = {
    "schema", "platform", "packageName", "languages", "toolchainVersion",
    "capabilities", "actions", "commands", "driver", "nativeFiles", "assets", "limits",
}
LIMITS = {
    "assetBytes": (0, 2147483648), "assetFiles": (0, 100000),
    "stdinBytes": (0, 1048576), "argvCount": (0, 64), "argvBytes": (0, 16384),
    "timeoutMs": (1000, 120000), "eventLineBytes": (1024, 65536),
    "retainedOutputBytes": (1024, 131072), "artifactBytes": (0, 33554432),
    "artifactFiles": (0, 64),
}


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def safe_path(value, *, maximum=240):
    require(isinstance(value, str) and 0 < len(value.encode("utf-8")) <= maximum,
            f"Input path must contain 1..{maximum} UTF-8 bytes")
    require(not any(ord(c) < 32 or ord(c) == 127 for c in value)
            and not any(c in value for c in "\\:") and not value.startswith("/"),
            "Input path contains a forbidden character")
    require(all(part not in ("", ".", "..") for part in value.split("/")),
            "Input path must use canonical relative components")
    return value


def native_name(value):
    require(isinstance(value, str) and re.fullmatch(r"lib[A-Za-z0-9][A-Za-z0-9+._-]{0,119}\.so", value),
            "Invalid installed native basename")
    return value


def no_link_ancestors(path):
    for parent in (path, *path.parents):
        require(not parent.is_symlink() and not getattr(parent, "is_junction", lambda: False)(),
                "Input/output ancestors must not traverse links or junctions")


def regular_tree(root):
    """Inventory without following links, junctions or special-file inputs."""
    root = Path(root)
    require(root.is_dir() and not root.is_symlink()
            and not getattr(root, "is_junction", lambda: False)(), "Missing or linked staged input directory")
    result = {}
    total = 0
    entries = 0

    def walk_error(error):
        raise RuntimeError("Cannot inventory the complete staged input tree") from error

    for folder, directories, files in os.walk(root, followlinks=False, onerror=walk_error):
        for name in sorted(directories + files):
            entries += 1
            require(entries <= 300000, "Staged directory/file inventory exceeds its bound")
            path = Path(folder) / name
            # Contract asset/destination paths are checked at 240 bytes below.
            # Internal inventory prefixes must not shorten that portable limit.
            safe_path(path.relative_to(root).as_posix(), maximum=4096)
            mode = path.lstat().st_mode
            require(not path.is_symlink() and not getattr(path, "is_junction", lambda: False)(),
                    "Staged inputs must not contain links or junctions")
            require(stat.S_ISDIR(mode) or stat.S_ISREG(mode), "Staged input is not a regular file/directory")
            if stat.S_ISREG(mode):
                relative = path.relative_to(root).as_posix()
                result[relative] = path
                total += path.stat().st_size
                require(len(result) <= 150000 and total <= 16 * 1024**3,
                        "Staged file/byte inventory exceeds its bound")
    return result


def json_input(path, maximum):
    require(path.is_file() and not path.is_symlink() and path.stat().st_size <= maximum,
            "Missing or oversized JSON input: " + path.name)

    def pairs(rows):
        result = {}
        for key, value in rows:
            require(key not in result, "Duplicate decoded JSON key")
            result[key] = value
        return result

    def reject_number(value):
        raise RuntimeError("Noninteger JSON number is forbidden")

    try:
        with path.open("rb") as stream:
            raw = stream.read(maximum + 1)
        require(len(raw) <= maximum, "Oversized JSON input: " + path.name)
        document = json.loads(raw.decode("utf-8"), object_pairs_hook=pairs,
                              parse_float=reject_number, parse_constant=reject_number)
        # json.loads accepts escaped lone surrogates. They are not UTF-8 input values.
        pending = [document]
        while pending:
            value = pending.pop()
            if isinstance(value, dict):
                pending.extend(value.keys())
                pending.extend(value.values())
            elif isinstance(value, list):
                pending.extend(value)
            elif isinstance(value, str):
                value.encode("utf-8", errors="strict")
                require("\0" not in value, "NUL is forbidden in package JSON")
        return document
    except (ValueError, UnicodeError, RecursionError) as error:
        raise RuntimeError("Invalid strict JSON input: " + path.name) from error


def keys(value, expected, label):
    require(isinstance(value, dict) and set(value) == set(expected), "Invalid fields in " + label)


def identity(path, size, digest):
    require(type(size) is int and size >= 0 and isinstance(digest, str)
            and re.fullmatch(r"[0-9a-f]{64}", digest), "Invalid file byte identity")
    require(path.is_file() and not path.is_symlink() and path.stat().st_size == size
            and sha256(path) == digest, "Staged bytes differ: " + path.name)


def pubspec_version():
    text = (ROOT / "pubspec.yaml").read_text(encoding="utf-8")
    prerelease = r"(?:0|[1-9][0-9]*|[0-9A-Za-z-]*[A-Za-z-][0-9A-Za-z-]*)"
    matches = list(re.finditer(
        r"(?m)^version:[ \t]*((?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)"
        rf"(?:-{prerelease}(?:\.{prerelease})*)?)\+([1-9][0-9]*)[ \t]*\r?$", text))
    require(len(matches) == 1 and len(matches[0][1]) <= 128
            and 1 <= int(matches[0][2]) <= 2100000000,
            "pubspec.yaml requires one semantic version and positive Android build code")
    return matches[0][1], int(matches[0][2])


def unavailable_capabilities(document):
    """Check the currently permitted projection, without serializing canonical JSON.

    Nonempty profiles need the actual Core codec and the Next execution gate.
    They cannot be enabled by supplying self-asserted capability JSON here.
    """
    keys(document, {"schema", "protocol", "revision", "language", "languages", "platforms"}, "capabilities")
    require(type(document["schema"]) is int and document["schema"] == 1
            and document["protocol"] == PROTOCOL and type(document["revision"]) is int
            and 1 <= document["revision"] <= 2147483647 and document["language"] == "rust"
            and document["languages"] == ["rust"], "Rust capability identity differs")
    keys(document["platforms"], {"android", "ohos"}, "capability platforms")
    for profile in document["platforms"].values():
        keys(profile, {"actions", "commands", "delivery", "presentation", "nestedPath"}, "unavailable profile")
        require(profile["actions"] == [] and profile["commands"] == {} and profile["delivery"] == "none"
                and profile["nestedPath"] is False and profile["presentation"] in ("caller", "receiver"),
                "Nonempty profiles require reviewed Core/Next execution-gate integration")


def verify_elf(path, abi, kind):
    """Add executable-entry/Android PIE checks to the existing ELF dependency reader."""
    require(kind in ("pie", "shared"), "Rust native payload must be a PIE or shared dependency")
    with path.open("rb") as stream:
        require(os.fstat(stream.fileno()).st_size >= 64, "Truncated ELF header")
        with mmap.mmap(stream.fileno(), 0, access=mmap.ACCESS_READ) as data:
            require(data[:7] == b"\x7fELF\x02\x01\x01", "Expected a 64-bit little-endian ELF")
            header = struct.unpack_from("<16sHHIQQQIHHHHHH", data)
            require(header[1] == 3 and header[2] == {"arm64-v8a": 183, "x86_64": 62}[abi]
                    and header[3] == 1 and header[8] == 64 and header[9] == 56
                    and 1 <= header[10] <= 4096 and header[5] >= 64
                    and header[5] + header[9] * header[10] <= len(data), "Invalid ELF header/machine")
            segments = [struct.unpack_from("<IIQQQQQQ", data, header[5] + index * 56)
                        for index in range(header[10])]
            for row in segments:
                require(row[2] <= len(data) and row[5] <= len(data) - row[2]
                        and row[5] <= row[6], "ELF segment extends outside its file")
            loads = [row for row in segments if row[0] == 1]
            require(loads, "ELF has no load segments")
            for row in loads:
                require(row[7] >= 16384 and row[7] & (row[7] - 1) == 0
                        and row[2] % row[7] == row[3] % row[7], "ELF lacks valid 16 KiB PT_LOAD alignment")
            dynamics = [row for row in segments if row[0] == 2]
            require(len(dynamics) == 1 and dynamics[0][5] % 16 == 0
                    and 16 <= dynamics[0][5] <= 1048576, "Invalid ELF dynamic section")
            dynamic = dynamics[0]
            require(any(row[2] <= dynamic[2] and dynamic[2] - row[2] + dynamic[5] <= row[5]
                        and row[3] + dynamic[2] - row[2] == dynamic[3] for row in loads),
                    "ELF dynamic section is not mapped by a file-backed load segment")
            entries = []
            for cursor in range(dynamic[2], dynamic[2] + dynamic[5], 16):
                tag, value = struct.unpack_from("<qQ", data, cursor)
                if tag == 0:
                    break
                entries.append((tag, value))
            else:
                raise RuntimeError("ELF dynamic section lacks DT_NULL")
            require(not any(tag == 22 or tag == 30 and value & 4 for tag, value in entries),
                    "ELF text relocations are forbidden")
            strings = [value for tag, value in entries if tag == 5]
            sizes = [value for tag, value in entries if tag == 10]
            require(len(strings) == len(sizes) == 1 and sizes[0] > 0, "Invalid ELF dynamic strings")
            containers = [row for row in loads if row[3] <= strings[0]
                          and strings[0] - row[3] + sizes[0] <= row[5]]
            require(containers, "ELF strings exceed their file-backed load segment")
            string_start = containers[0][2] + strings[0] - containers[0][3]
            for tag, value in entries:
                if tag in (1, 14, 15, 29):
                    require(value < sizes[0] and data.find(b"\0", string_start + value,
                            string_start + sizes[0]) >= 0, "Invalid ELF dynamic string offset")
            interpreters = [data[row[2]:row[2] + row[5]] for row in segments if row[0] == 3]
            pie = any(tag == 0x6FFFFFFB and value & 0x08000000 for tag, value in entries)
            executable_entry = header[4] != 0 and any(row[1] & 1 and row[3] <= header[4] < row[3] + row[5]
                                                    for row in loads)
            if kind == "pie":
                require(executable_entry and pie and interpreters == [b"/system/bin/linker64\0"],
                        "Driver must have a real executable entry, Android interpreter and DF_1_PIE")
            else:
                require(header[4] == 0 and not pie and not interpreters,
                        "Shared dependency must not be a PIE executable")
            observed = inspect_elf(data)
    # Redact complete values before bounding; JSON escaping keeps log controls inert.
    diagnostic = {}
    for name, value in (("abi", abi), ("kind", kind), ("installedBasename", path.name),
                        ("observedSoname", observed["soname"])):
        value = redact(str(value))
        diagnostic[name] = value[:128] + ("..." if len(value) > 128 else "")
    require(observed["soname"] in (None, path.name),
            "ELF SONAME differs from its installed basename: "
            + json.dumps(diagnostic, ensure_ascii=True))
    require(all(value in ("$ORIGIN", "${ORIGIN}") for value in observed["rpaths"]),
            "ELF search paths must stay in the installed native directory")
    require(all("/" not in name and "\\" not in name for name in observed["dependencies"]),
            "ELF dependency must be a relocatable basename")
    return observed


def verify_core_capabilities(stage, core, dart, capabilities_hash):
    """Use the delivered Core CLI's check mode at the authorized immutable pin.

    A preparation-only source receipt is not an approved CORE_REF wave. The
    current old Core pin has no generator and therefore fails this prerequisite.
    No output generation, dependency restore or source-pin update happens here.
    """
    require_hosted_runner()
    approved = os.environ.get("APPROVED_CORE_SHA", "")
    require(re.fullmatch(r"[0-9a-f]{40}", approved)
            and os.environ.get("CORE_REF") == approved, "Approved immutable Core pin is required")
    require(core.is_absolute() and core.is_dir() and dart.is_absolute() and dart.is_file(),
            "Prepared Core checkout and Dart executable must be explicit absolute paths")
    no_link_ancestors(core)
    require(git_value(core, "rev-parse", "HEAD") == approved, "Core checkout differs from the approved pin")
    generator = "tool/interop/canonicalize_capabilities.dart"
    require((core / generator).is_file(), "Approved Core pin does not provide the capability generator")
    require(not git_value(core, "status", "--porcelain=v1", "--untracked-files=all", "--",
                          "lib", "tool/interop", "vendor", "pubspec.yaml", "pubspec.lock"),
            "Core generator/codec inputs differ from the committed pin")
    config_path = core / ".dart_tool/package_config.json"
    no_link_ancestors(config_path)
    config = json_input(config_path, 1048576)
    require(isinstance(config, dict) and type(config.get("configVersion")) is int
            and config["configVersion"] == 2 and isinstance(config.get("packages"), list),
            "Prepared Core package configuration is absent or invalid")
    packages = [row for row in config["packages"]
                if isinstance(row, dict) and row.get("name") == "qfli_studio_core"]
    require(len(packages) == 1 and packages[0].get("packageUri") == "lib/"
            and isinstance(packages[0].get("rootUri"), str), "Core package resolution is ambiguous")
    uri = urllib.parse.urlparse(packages[0]["rootUri"])
    require(uri.path and uri.scheme in ("", "file") and not uri.netloc
            and not uri.query and not uri.fragment, "Core package URI must be local and unqualified")
    resolved = Path(urllib.request.url2pathname(uri.path)) if uri.scheme == "file" else (
        config_path.parent / urllib.parse.unquote(uri.path))
    require(resolved.resolve() == core.resolve(), "Core package resolves outside the approved checkout")
    digest_file = stage / "capabilities.sha256"
    require(digest_file.is_file() and digest_file.read_bytes() == capabilities_hash.encode("ascii"),
            "Core digest sidecar must contain exactly the expected lowercase digest, without LF")
    environment = {key: value for key, value in os.environ.items()
                   if key not in ("GH_TOKEN", "GITHUB_TOKEN")}
    environment["PYTHONDONTWRITEBYTECODE"] = "1"
    subprocess.run([
        str(dart), "--packages=" + str(config_path), str(core / generator), "--check",
        "--input", str(ROOT / "toolchain/capabilities.json"),
        "--output", str(stage / "assets/qfli-toolchain/capabilities.json"),
        "--digest-output", str(digest_file),
    ], cwd=core, env=environment, check=True, timeout=120)


def verify_manifest(stage, manifest_hash, capabilities_hash):
    assets = stage / "assets"
    manifest_path = assets / "qfli-toolchain/manifest.json"
    capabilities_path = assets / "qfli-toolchain/capabilities.json"
    for path, expected in ((manifest_path, manifest_hash), (capabilities_path, capabilities_hash)):
        require(re.fullmatch(r"[0-9a-f]{64}", expected) and path.is_file() and sha256(path) == expected,
                "Generated resource differs from its explicit expected digest")
    manifest = json_input(manifest_path, 33554432)
    document = json_input(capabilities_path, 16384)
    unavailable_capabilities(document)
    # Core's generator owns canonical bytes. This consumer never regenerates them.
    source = json_input(ROOT / "toolchain/capabilities.json", 65536)
    unavailable_capabilities(source)
    require(source == document, "Generated capabilities differ from the sole versioned input")
    keys(manifest, MANIFEST_KEYS, "installed manifest")
    unavailable_capabilities(manifest["capabilities"])
    version, _ = pubspec_version()
    require(type(manifest["schema"]) is int and manifest["schema"] == 1
            and manifest["platform"] == "android" and manifest["packageName"] == PACKAGE
            and manifest["toolchainVersion"] == version and manifest["languages"] == document["languages"]
            and manifest["capabilities"] == document and manifest["actions"] == [] and manifest["commands"] == {}
            and manifest["driver"] == {"file": DRIVER, "kind": "pie"}, "Installed manifest projection differs")
    keys(manifest["limits"], LIMITS, "package limits")
    for name, (minimum, maximum) in LIMITS.items():
        value = manifest["limits"][name]
        require(type(value) is int and minimum <= value <= maximum, "Invalid package limit: " + name)
    keys(manifest["assets"], {"version", "archives", "files", "links"}, "asset inventory")
    require(isinstance(manifest["assets"]["version"], str)
            and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}", manifest["assets"]["version"]),
            "Invalid assets version")
    require(manifest["assets"]["archives"] == [] and manifest["assets"]["links"] == [],
            "Rust MIR staging currently accepts only direct regular data assets, not archives/layout links")
    return manifest, document


def verify_runtime_inputs(stage):
    selection = json_input(stage / "native-runtime-source.json", 1048576)
    validate_runtime_selection_source(selection)
    expected = {path: git_value(ROOT, "rev-parse", "HEAD:" + path) for path in RUNTIME_INPUTS}
    require(selection.get("inputCompatibility") == {"method": "exact_git_objects", "objects": expected},
            "Runtime native/scripts/workflow objects differ from this checkout")
    rows = selection.get("artifacts")
    require(isinstance(rows, list) and len(rows) == 2 and all(isinstance(row, dict) for row in rows)
            and {row.get("name") for row in rows}
            == {"native-runtime-" + key for key in ABIS.values()},
            "Both selected native producer artifacts are required")
    require(set(regular_tree(stage / "native-runtime"))
            == {key + "/" + name for key in ABIS.values()
                for name in regular_tree(stage / "native-runtime" / key)},
            "Undeclared native runtime payload root")
    manifests = {}
    for abi, key in ABIS.items():
        root = stage / "native-runtime" / key
        regular_tree(root)
        manifests[abi] = verify_runtime_payload(root, key, selection)
    return selection, manifests


def verify_driver_receipt(stage, selection):
    """Consume P5's one verifier; an undelivered implementation is a hard failure.

    The native owner defines/validates native-driver-build.json. This packaging
    consumer neither creates that receipt nor substitutes an ELF-only stub for it.
    Import is deferred so source/fixture review does not need an invented module.
    """
    require_hosted_runner()
    receipt = json_input(stage / "native-driver-build.json", 1048576)
    path = ROOT / "scripts/toolchain_driver_build.py"
    require(path.is_file() and not path.is_symlink(),
            "Native driver build verifier has not been delivered")
    spec = importlib.util.spec_from_file_location("_qfli_toolchain_driver_build", path)
    require(spec is not None and spec.loader is not None, "Cannot load the native owner's driver verifier")
    module = importlib.util.module_from_spec(spec)
    previous = sys.modules.get(spec.name)
    sys.modules[spec.name] = module
    try:
        spec.loader.exec_module(module)
        verifier = getattr(module, "verify_driver_build", None)
        require(callable(verifier), "Native driver build verifier does not provide its agreed callable")
        verified = verifier(stage, selection, root=ROOT)
        require(verified == receipt, "Native driver verifier must return the complete validated receipt")
        return verified
    finally:
        if previous is None:
            sys.modules.pop(spec.name, None)
        else:
            sys.modules[spec.name] = previous


def verify_driver_projection(manifest, receipt):
    """Bind the native owner's validated build to the manifest being packaged."""
    require(receipt["contractSha"] == CONTRACT_SHA
            and receipt["toolchain"]["compiledLimits"] == manifest["limits"],
            "Driver build contract or compiled limits differ from the installed manifest")
    for abi in ABIS:
        rows = [row for row in manifest["nativeFiles"]
                if row.get("abi") == abi and row.get("file") == DRIVER]
        require(len(rows) == 1 and rows[0].get("kind") == "pie", "Manifest requires one PIE driver per ABI")
        expected = {"path": f"jniLibs/{abi}/{DRIVER}",
                    "size": rows[0]["size"], "sha256": rows[0]["sha256"]}
        require(receipt["abis"][abi]["driver"] == expected,
                "Driver build bytes differ from the installed manifest: " + abi)


def verify_native(stage, manifest, runtimes):
    rows = manifest["nativeFiles"]
    require(isinstance(rows, list) and 2 <= len(rows) <= 4096, "Invalid dual-ABI native inventory")
    expected, binary = {}, {}
    for row in rows:
        keys(row, {"file", "abi", "kind", "size", "sha256"}, "native file")
        name, abi = native_name(row["file"]), row["abi"]
        require(abi in ABIS and type(row["size"]) is int and 1 <= row["size"] <= 2147483648,
                "Invalid native ABI/size")
        relative = f"{abi}/{name}"
        require(relative not in expected, "Duplicate native inventory identity")
        identity(stage / "jniLibs" / relative, row["size"], row["sha256"])
        binary[relative] = verify_elf(stage / "jniLibs" / relative, abi, row["kind"])
        expected[relative] = row
    require(set(regular_tree(stage / "jniLibs")) == set(expected), "Undeclared or absent staged native file")
    for abi in ABIS:
        driver = expected.get(f"{abi}/{DRIVER}")
        require(driver and driver["kind"] == "pie", "Both ABIs require the actual PIE driver")
        original = {row["path"]: row for row in runtimes[abi]["nativeLibraries"]}
        require(DRIVER not in original, "A runtime library cannot stand in for the new PIE driver")
        supplied = {row["file"]: row for row in rows if row["abi"] == abi and row["file"] != DRIVER}
        require(set(supplied) == set(original), "Shared dependency set differs from the selected producer")
        for name, row in supplied.items():
            require(row["kind"] == "shared" and row["size"] == original[name]["size"]
                    and row["sha256"] == original[name]["sha256"], "Runtime bytes differ from the language app producer")
        for relative, observed in binary.items():
            if not relative.startswith(abi + "/"):
                continue
            for dependency in observed["dependencies"]:
                require(is_system_library(dependency, "android") or dependency in supplied,
                        "Unresolved installed native dependency: " + dependency)
    return {"jniLibs/" + path: (row["size"], row["sha256"]) for path, row in expected.items()}


def verify_assets(stage, manifest, runtimes):
    rows = manifest["assets"]["files"]
    require(isinstance(rows, list) and len(rows) <= 100000, "Invalid asset inventory")
    layouts = {abi: {} for abi in ABIS}
    expected = {}
    for row in rows:
        keys(row, {"path", "size", "sha256", "abi", "source"}, "direct asset file")
        path = safe_path(row["path"])
        keys(row["source"], {"assetPath"}, "direct asset source")
        asset = safe_path(row["source"]["assetPath"])
        require(asset.startswith("qfli-toolchain/data/"), "Runtime data must stay under qfli-toolchain/data")
        require(row["abi"] in (*ABIS, "common"), "Invalid asset ABI")
        identity(stage / "assets" / asset, row["size"], row["sha256"])
        with (stage / "assets" / asset).open("rb") as stream:
            require(stream.read(4) != b"\x7fELF", "Executable ELF cannot be supplied as private data")
        value = (row["size"], row["sha256"])
        require(asset not in expected or expected[asset] == value, "Ambiguous APK asset identity")
        expected[asset] = value
        for abi in ABIS:
            if row["abi"] not in (abi, "common"):
                continue
            require(path not in layouts[abi], "Duplicate selected-layout destination")
            layouts[abi][path] = value
    for abi, layout in layouts.items():
        require(len(layout) <= manifest["limits"]["assetFiles"]
                and sum(size for size, _ in layout.values()) <= manifest["limits"]["assetBytes"],
                "Selected data layout exceeds package limits")
        destinations = set(layout)
        require(all("/".join(path.split("/")[:i]) not in destinations
                    for path in destinations for i in range(1, len(path.split("/")))),
                "Asset file/directory prefix conflict")
        original = {row["path"]: (row["size"], row["sha256"]) for row in runtimes[abi]["files"]}
        require(layout == original, "MIR/license layout differs from the verified native producer")
    expected.update({"qfli-toolchain/manifest.json": (None, None),
                     "qfli-toolchain/capabilities.json": (None, None)})
    require(set(regular_tree(stage / "assets")) == set(expected), "Undeclared or absent APK asset")
    for name in ("qfli-toolchain/manifest.json", "qfli-toolchain/capabilities.json"):
        path = stage / "assets" / name
        expected[name] = (path.stat().st_size, sha256(path))
    return {"assets/" + path: value for path, value in expected.items()}


def android_metadata_values(manifest):
    """Project the seven verified strings without reserializing capability JSON."""
    require(manifest["actions"] == [] and manifest["commands"] == {},
            "Nonempty metadata requires reviewed Core/Next execution-gate integration")
    values = {
        "protocol": PROTOCOL, "language": "rust", "version": manifest["toolchainVersion"],
        "actions": "[]", "commands": "{}", "assetsVersion": manifest["assets"]["version"],
        "manifest": "qfli-toolchain/manifest.json",
    }
    require(all(0 < len(value.encode("utf-8")) <= 16384 for value in values.values())
            and sum(len(value.encode("utf-8")) for value in values.values()) <= 32768,
            "Metadata string budget exceeded")
    return values


def android_metadata_strings(manifest):
    """Declare actual string resources so AAPT cannot infer scalar metadata types.

    Values currently contain only fixed protocol/path strings, strict semantic
    version/asset tokens and the exact empty JSON strings. Android's <string>
    resource type preserves numeric-, boolean- and float-like tokens as text.
    """
    root = ET.Element("resources")
    for key, value in android_metadata_values(manifest).items():
        item = ET.SubElement(root, "string", {
            "name": METADATA_STRINGS[key], "translatable": "false", "formatted": "false",
        })
        item.text = value
    return ET.tostring(root, encoding="utf-8", xml_declaration=True) + b"\n"


def android_manifest(manifest):
    """Use android:value string references; android:resource would expose integer IDs."""
    values = android_metadata_values(manifest)
    tree = ET.parse(Path(__file__).parent / "src/main/AndroidManifest.xml")
    root = tree.getroot()
    app = root.find("application")
    require(root.tag == "manifest" and len(root.findall("application")) == 1
            and app is not None and len(app) == 0
            and all(child is app or child.tag in ("uses-permission", "uses-permission-sdk-23")
                    and child.attrib == {"{" + TOOLS + "}node": "removeAll"} for child in root)
            and app.attrib == {"{" + ANDROID + "}" + name: value for name, value in {
                "allowBackup": "false", "extractNativeLibs": "true", "hasCode": "false",
                "label": "QFLI Rust Toolchain",
            }.items()}
            and not root.attrib,
            "Pure module manifest template changed")
    for key in values:
        ET.SubElement(app, "meta-data", {"{" + ANDROID + "}name": PREFIX + key,
                                        "{" + ANDROID + "}value": "@string/" + METADATA_STRINGS[key]})
    ET.register_namespace("android", ANDROID)
    ET.register_namespace("tools", TOOLS)
    return ET.tostring(tree.getroot(), encoding="utf-8", xml_declaration=True) + b"\n"


def prepare(stage, output, manifest_hash, capabilities_hash, core, dart):
    require_hosted_runner()
    require(stage.is_absolute() and output.is_absolute(), "Input/output paths must be explicit and absolute")
    # Runner-owned input trees and this module's build directory are the only write/read boundary.
    require(not stage.is_symlink() and stage.resolve() == stage
            and stage.is_relative_to(Path(os.environ["RUNNER_TEMP"]).resolve()),
            "Staged inputs must be an unlinked directory under RUNNER_TEMP")
    allowed = ROOT / "android/toolchain/build/generated"
    require(output == allowed / "verified-toolchain" and not output.is_symlink()
            and (not output.exists() or output.is_dir()),
            "Output must be the module's owned generated directory")
    require(not stage.is_relative_to(output) and not output.is_relative_to(stage), "Input/output trees overlap")
    for path in (stage, output):
        no_link_ancestors(path)
    files = regular_tree(stage)
    require(set(path.split("/", 1)[0] for path in files)
            == {"assets", "jniLibs", "native-runtime", "native-runtime-source.json",
                "native-driver-build.json", "capabilities.sha256"},
            "Unexpected staged input root")
    manifest, _ = verify_manifest(stage, manifest_hash, capabilities_hash)
    fixed_inputs = {
        "assets/qfli-toolchain/manifest.json": ((stage / "assets/qfli-toolchain/manifest.json").stat().st_size,
                                               manifest_hash),
        "assets/qfli-toolchain/capabilities.json": ((stage / "assets/qfli-toolchain/capabilities.json").stat().st_size,
                                                   capabilities_hash),
    }
    evidence = {name: ((stage / name).stat().st_size, sha256(stage / name))
                for name in ("native-runtime-source.json", "native-driver-build.json", "capabilities.sha256")}
    verify_core_capabilities(stage, core, dart, capabilities_hash)
    selection, runtimes = verify_runtime_inputs(stage)
    driver_build = verify_driver_receipt(stage, selection)
    verify_driver_projection(manifest, driver_build)
    copies = verify_native(stage, manifest, runtimes)
    copies.update(verify_assets(stage, manifest, runtimes))
    copies.update(fixed_inputs)
    generated_manifest = android_manifest(manifest)
    generated_strings = android_metadata_strings(manifest)
    for name, (size, digest) in evidence.items():
        identity(stage / name, size, digest)
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = Path(tempfile.mkdtemp(prefix="toolchain-verified-", dir=output.parent))
    for relative, (size, digest) in copies.items():
        source, target = stage / relative, temporary / relative
        identity(source, size, digest)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        identity(target, size, digest)
    (temporary / "AndroidManifest.xml").write_bytes(generated_manifest)
    string_resources = temporary / "res/values/qfli_toolchain_metadata.xml"
    string_resources.parent.mkdir(parents=True, exist_ok=True)
    string_resources.write_bytes(generated_strings)
    report = {"schema": 1, "status": "package_inputs_verified_not_device_accepted",
              "packageName": PACKAGE, "manifestSha256": manifest_hash,
              "capabilitiesSha256": capabilities_hash, "coreRevision": os.environ["CORE_REF"],
              "contractSha": CONTRACT_SHA, "nativeRuntimeSourceSha256": evidence["native-runtime-source.json"][1],
              "nativeDriverBuildSha256": evidence["native-driver-build.json"][1],
              "runtimeExecuted": False, "deviceExecuted": False,
              "nativeProducer": {key: selection[key] for key in ("runId", "runAttempt", "sourceCommit")},
              "abis": list(ABIS), "version": pubspec_version()[0], "versionCode": pubspec_version()[1]}
    (temporary / "verification.json").write_bytes((json.dumps(report, indent=2) + "\n").encode("utf-8"))
    if output.exists():
        # Preserve earlier runner-generated output instead of merging stale payloads.
        previous = Path(tempfile.mkdtemp(prefix="toolchain-previous-", dir=output.parent)) / "verified-toolchain"
        os.replace(output, previous)
    os.replace(temporary, output)
    return report


def main():
    require_hosted_runner()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--manifest-sha256", required=True)
    parser.add_argument("--capabilities-sha256", required=True)
    parser.add_argument("--core-dir", type=Path, required=True)
    parser.add_argument("--dart", type=Path, required=True)
    args = parser.parse_args()
    report = prepare(args.input_dir, args.output_dir, args.manifest_sha256, args.capabilities_sha256,
                     args.core_dir, args.dart)
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    main()
