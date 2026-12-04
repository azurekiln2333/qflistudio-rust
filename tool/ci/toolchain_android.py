#!/usr/bin/env python3
"""Build a hosted-only unavailable, unsigned Rust toolchain diagnostic APK.

Core owns capability canonicalization. The existing selector, runtime verifier,
driver builder and independent module remain the sole owners of their inputs.
This producer does not implement APK static audit, signing or Next acceptance.
"""

import argparse
import contextlib
import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import sys
import urllib.parse
import urllib.request

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from ci_support import require_hosted_runner, run, sha256, write_json, redact
import app_build
import toolchain_apk as apk_audit
import toolchain_driver_build as driver
from miri_build_support import ensure_disjoint_build_root

CORE_SHA = "97cad7ed134f6f9f3f1dae00a1a4a51586b4a524"
CONTRACT_SHA = "67b384e0be946af43796852ceb920f15ee0b5c42"
REQUIRED = ("android-arm64", "android-x64")
MODULE = "android/toolchain"
GENERATOR = "tool/interop/canonicalize_capabilities.dart"
ASSET_PREFIX = "qfli-toolchain/data/"
FIXED_LIMITS = {"stdinBytes": 1048576, "argvCount": 64, "argvBytes": 16384,
                "timeoutMs": 120000, "eventLineBytes": 65536,
                "retainedOutputBytes": 131072, "artifactBytes": 0, "artifactFiles": 0}
SOURCE_INPUTS = (*app_build.RUNTIME_INPUTS, "tool/ci", MODULE, "toolchain", "pubspec.yaml")
REPORT = "android-candidate.json"


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


@contextlib.contextmanager
def module_api(root=ROOT):
    path = Path(root) / MODULE / "prepare_inputs.py"
    driver.regular(path)
    name = "_qfli_android_candidate_module"
    spec = importlib.util.spec_from_file_location(name, path)
    require(spec and spec.loader, "The real module input verifier is missing")
    module = importlib.util.module_from_spec(spec)
    previous = sys.modules.get(name)
    sys.modules[name] = module
    try:
        spec.loader.exec_module(module)
        yield module
    finally:
        if previous is None:
            sys.modules.pop(name, None)
        else:
            sys.modules[name] = previous


def identity(path, max_size=4 * 1024**3):
    info = driver.regular(path, max_size)
    return {"size": info.st_size, "sha256": sha256(path)}


def snapshot(folder, package):
    return {name: identity(path) for name, path in sorted(package.regular_tree(folder).items())}


def unchanged(folder, expected, package):
    require(snapshot(folder, package) == expected, "Diagnostic input inventory or raw bytes changed")


def committed_inputs(root):
    # Preserve the existing release-consumer policy, including fork rejection.
    source, runtime_objects = driver.source_context(root)
    require(not app_build.git_value(root, "status", "--porcelain=v1", "--untracked-files=all", "--", *SOURCE_INPUTS),
            "Candidate producer inputs must be committed and clean")
    objects = {name: app_build.git_value(root, "rev-parse", "HEAD:" + name) for name in SOURCE_INPUTS}
    require(all(re.fullmatch(r"[0-9a-f]{40}", value) for value in objects.values()),
            "Candidate source Git object is malformed")
    for name in ("tool/ci/toolchain_android.py", MODULE + "/prepare_inputs.py",
                 MODULE + "/build.gradle.kts", MODULE + "/settings.gradle.kts",
                 "toolchain/capabilities.json", "pubspec.yaml"):
        driver.git_blob(root, name)
    return {"source": source, "objects": objects, "runtimeObjects": runtime_objects}


def prepared_file(path):
    path = Path(path)
    require(path.is_absolute(), "Prepared executable paths must be explicit and absolute")
    driver.no_links(path.parent)
    require(path.is_file() and os.access(path, os.X_OK), "Prepared executable is absent or not executable")
    return path


def core_inputs(core, dart, package):
    core = driver.no_links(Path(core).absolute()).resolve()
    require(os.environ.get("CORE_REF") == CORE_SHA and os.environ.get("APPROVED_CORE_SHA") == CORE_SHA,
            "Candidate requires the authorized immutable Core wave")
    require(app_build.git_value(core, "rev-parse", "HEAD") == CORE_SHA,
            "Prepared Core differs from the accepted merge")
    require(not app_build.git_value(core, "status", "--porcelain=v1", "--untracked-files=all", "--",
                                   "lib", "tool/interop", "vendor", "pubspec.yaml", "pubspec.lock"),
            "Prepared Core generator/codec inputs are dirty")
    generator = driver.git_blob(core, GENERATOR)
    codec = driver.git_blob(core, "lib/interop/interop_capabilities.dart")
    config = core / ".dart_tool/package_config.json"
    driver.regular(config, 1048576)
    parsed = package.json_input(config, 1048576)
    require(parsed.get("configVersion") == 2 and isinstance(parsed.get("packages"), list),
            "Prepared Core package configuration is missing")
    packages = [row for row in parsed["packages"]
                if isinstance(row, dict) and row.get("name") == "qfli_studio_core"]
    require(len(packages) == 1 and packages[0].get("packageUri") == "lib/"
            and isinstance(packages[0].get("rootUri"), str), "Core package root is ambiguous")
    uri = urllib.parse.urlparse(packages[0]["rootUri"])
    require(uri.path and uri.scheme in ("", "file") and not uri.netloc and not uri.query and not uri.fragment,
            "Core package resolution must be local")
    resolved = Path(urllib.request.url2pathname(uri.path)) if uri.scheme == "file" else (
        config.parent / urllib.parse.unquote(uri.path))
    require(resolved.resolve() == core, "Prepared Dart package resolves outside accepted Core")
    # Apply this before generation; module's real CLI --check repeats it later.
    prepared_file(dart)
    return {"commit": CORE_SHA, "generator": generator, "codec": codec,
            "packageConfig": identity(config), "dart": identity(Path(dart).resolve())}


def clean_environment(work):
    blocked = {"GH_TOKEN", "GITHUB_TOKEN", "GRADLE_OPTS", "JAVA_TOOL_OPTIONS", "_JAVA_OPTIONS",
               "DART_VM_OPTIONS", "RUSTFLAGS", "CARGO_ENCODED_RUSTFLAGS", "RUSTC",
               "RUSTC_WRAPPER", "RUSTC_WORKSPACE_WRAPPER"}
    env = {key: value for key, value in os.environ.items() if key not in blocked}
    env.update(PYTHONDONTWRITEBYTECODE="1", GRADLE_USER_HOME=str(work / "gradle-home"))
    return env


def resolve(output_dir, run_id=None, *, root=ROOT):
    require_hosted_runner()
    output = driver.scratch(output_dir)
    ensure_disjoint_build_root(output, root)
    require(not output.exists(), "Selection diagnostic directory must be fresh")
    binding = committed_inputs(root)
    output.mkdir(parents=True, mode=0o700)
    selection = app_build.select_runtime_source(
        binding["source"]["repository"], binding["runtimeObjects"], REQUIRED, run_id,
        output / "native-runtime-rejections.json", binding["source"])
    require(committed_inputs(root) == binding, "Candidate source changed during selection")
    write_json(output / "native-runtime-source.json", selection)
    return selection


def restore_runtimes(stage, downloaded, selection, package):
    """Verify sidecars and preserve each entire original extracted root."""
    app_build.validate_runtime_selection_source(selection)
    downloaded = driver.scratch(downloaded)
    inventory = package.regular_tree(downloaded)
    result, consumed = {}, set()
    require({row.get("name") for row in selection.get("artifacts", [])}
            == {"native-runtime-" + key for key in REQUIRED}
            and len(selection["artifacts"]) == 2, "Selection must contain both actual producer artifacts")
    for abi, key in package.ABIS.items():
        name = "native-runtime-" + key + ".tar.gz"
        matches = [(relative, path) for relative, path in inventory.items() if path.name == name]
        require(len(matches) == 1, "Expected one selected native archive: " + key)
        relative, archive = matches[0]
        driver.regular(archive, app_build.MAX_RUNTIME_BYTES)
        require(archive.stat().st_size > 0, "Native runtime archive is empty")
        sidecar = archive.with_suffix(archive.suffix + ".sha256")
        fields = driver.read_bytes(sidecar, 1024).decode("ascii").split()
        require(len(fields) == 2 and fields[1] == name and re.fullmatch(r"[0-9a-f]{64}", fields[0])
                and sha256(archive) == fields[0], "Selected runtime archive sidecar differs")
        consumed.update((relative, sidecar.relative_to(downloaded).as_posix()))
        original = stage / "native-runtime" / key
        original.mkdir(parents=True)
        app_build.extract_runtime(archive, original)
        package.regular_tree(original)
        result[abi] = app_build.verify_runtime_payload(original, key, selection)
    require(set(inventory) == consumed, "Downloaded native inputs contain unselected files")
    return result


def copy_exact(source, target, size, digest):
    require(identity(source) == {"size": size, "sha256": digest}, "Selected source bytes differ")
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        require(identity(target) == {"size": size, "sha256": digest}, "Conflicting staged bytes")
    else:
        with source.open("rb") as incoming, target.open("xb") as outgoing:
            shutil.copyfileobj(incoming, outgoing, 1024 * 1024)
    require(identity(source) == identity(target) == {"size": size, "sha256": digest},
            "Byte-preserving copy changed selected inputs")


def stage_payload(stage, runtimes, package):
    """Construct direct-data layouts and copy the unchanged native closure."""
    layouts, rows, native = {}, [], []
    for abi, key in package.ABIS.items():
        original = stage / "native-runtime" / key
        layout = {}
        for row in runtimes[abi]["files"]:
            path = package.safe_path(row["path"])
            require(path not in layout and type(row["size"]) is int and row["size"] >= 0
                    and re.fullmatch(r"[0-9a-f]{64}", row["sha256"]), "Invalid original data identity")
            asset = package.safe_path(row["asset"])
            require("/" not in asset, "Original flattened data asset is not a basename")
            source = original / "assets/miri" / asset
            driver.regular(source, 2147483648)
            require(identity(source) == {"size": row["size"], "sha256": row["sha256"]},
                    "Original MIR/license bytes differ from manifest")
            with source.open("rb") as incoming:
                require(incoming.read(4) != b"\x7fELF", "ELF bytes cannot be staged as private data")
            layout[path] = (row["size"], row["sha256"], source)
        paths = set(layout)
        require(all("/".join(path.split("/")[:i]) not in paths
                    for path in paths for i in range(1, len(path.split("/")))), "Data path prefix collision")
        require(len(layout) <= 100000 and sum(row[0] for row in layout.values()) <= 2147483648,
                "Selected decoded data exceeds frozen host ceilings")
        layouts[abi] = layout
        names = set()
        for row in runtimes[abi]["nativeLibraries"]:
            name = package.native_name(row["path"])
            require(name not in names and name != package.DRIVER, "Duplicate or preexisting native driver")
            names.add(name)
            source = original / "native/build/runtime" / key / name
            copy_exact(source, stage / "jniLibs" / abi / name, row["size"], row["sha256"])
            native.append({"file": name, "abi": abi, "kind": "shared", "size": row["size"], "sha256": row["sha256"]})
    for path in sorted(set().union(*(layout.keys() for layout in layouts.values()))):
        values = {abi: layout[path] for abi, layout in layouts.items() if path in layout}
        common = len(values) == len(package.ABIS) and len({value[:2] for value in values.values()}) == 1
        for abi, (size, digest, source) in values.items():
            if common and abi != next(iter(package.ABIS)):
                continue
            destination = ASSET_PREFIX + digest + ".bin"
            copy_exact(source, stage / "assets" / destination, size, digest)
            rows.append({"path": path, "size": size, "sha256": digest,
                         "abi": "common" if common else abi, "source": {"assetPath": destination}})
    rows.sort(key=lambda row: (row["abi"], row["path"]))
    require(len(rows) <= 100000 and len(native) + 2 <= 4096, "Universal manifest inventory exceeds A5 bounds")
    # Rust-internal content identity, NOT Core's capability canonical format.
    inventory = [{key: row[key] for key in ("abi", "path", "size", "sha256")} for row in rows]
    serialized = json.dumps(inventory, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")
    version = hashlib.sha256(serialized).hexdigest()
    limits = {"assetBytes": max(sum(value[0] for value in layout.values()) for layout in layouts.values()),
              "assetFiles": max(len(layout) for layout in layouts.values()), **FIXED_LIMITS}
    return {"version": version, "archives": [], "files": rows, "links": []}, native, limits


def initial_manifest(stage, runtimes, package, capabilities, version):
    package.unavailable_capabilities(capabilities)
    assets, native, limits = stage_payload(stage, runtimes, package)
    document = {"schema": 1, "platform": "android", "packageName": package.PACKAGE,
                "languages": capabilities["languages"], "toolchainVersion": version,
                "capabilities": capabilities, "actions": [], "commands": {},
                "driver": {"file": package.DRIVER, "kind": "pie"}, "nativeFiles": native,
                "assets": assets, "limits": limits}
    path = stage / "assets/qfli-toolchain/manifest.json"
    write_json(path, document)
    require(path.stat().st_size <= 33554432, "Installed manifest exceeds 32 MiB")
    return document


def finalize_manifest(stage, initial, receipt, package):
    document = copy.deepcopy(initial)
    require(receipt["contractSha"] == CONTRACT_SHA and receipt["toolchain"]["compiledLimits"] == document["limits"],
            "Actual driver build contract/limits differ")
    require(set(receipt["abis"]) == set(package.ABIS), "Actual driver build lacks an ABI")
    for abi in package.ABIS:
        row = receipt["abis"][abi]["driver"]
        require(row["path"] == f"jniLibs/{abi}/{package.DRIVER}", "Actual driver output path differs")
        require(identity(stage / row["path"]) == {key: row[key] for key in ("size", "sha256")},
                "Actual driver output bytes differ")
        document["nativeFiles"].append({"file": package.DRIVER, "abi": abi, "kind": "pie",
                                        "size": row["size"], "sha256": row["sha256"]})
    document["nativeFiles"].sort(key=lambda row: (row["abi"], row["file"]))
    path = stage / "assets/qfli-toolchain/manifest.json"
    write_json(path, document)
    require(path.stat().st_size <= 33554432, "Installed manifest exceeds 32 MiB")
    return identity(path)


def audit_expected(stage, package, source_binding, version, version_code, apk):
    """Freeze the static-audit input; this is not a release/gate receipt."""
    manifest = package.json_input(stage / "assets/qfli-toolchain/manifest.json", 33554432)
    assets = [{"path": "assets/" + name, **identity(path)}
              for name, path in sorted(package.regular_tree(stage / "assets").items())]
    native = [{"path": f"lib/{row['abi']}/{row['file']}",
               **{key: row[key] for key in ("abi", "kind", "size", "sha256")}}
              for row in manifest["nativeFiles"]]
    native.sort(key=lambda row: row["path"])
    native_producer = package.json_input(stage / "native-runtime-source.json", 1048576)
    return {"schema": 1, "source": source_binding["source"], "sourceObjects": source_binding["objects"],
            "contractSha": CONTRACT_SHA, "coreSha": CORE_SHA, "packageName": package.PACKAGE,
            "version": version, "versionCode": version_code, "apk": apk,
            "manifestSha256": sha256(stage / "assets/qfli-toolchain/manifest.json"),
            "capabilitiesSha256": sha256(stage / "assets/qfli-toolchain/capabilities.json"),
            "moduleVerification": identity(package.ROOT / MODULE / "build/generated/verified-toolchain/verification.json"),
            "driverBuildReceipt": identity(stage / driver.RECEIPT),
            "nativeRuntimeSource": identity(stage / "native-runtime-source.json"),
            "nativeProducer": {key: native_producer[key] for key in ("runId", "runAttempt", "sourceCommit")},
            "assets": assets, "nativeFiles": native}


def verify_static_audit(apk, generated, expected_path, android_tools_file, android_tools_sha256,
                        audit_output, source_binding, package, version, version_code, *, stage, root=ROOT):
    """Run and bind the P4 static verifier report to the producer's exact inputs."""
    expected_path, android_tools_file = Path(expected_path), Path(android_tools_file)
    expected_identity = identity(expected_path, 64 * 1024**2)
    tools_identity = identity(android_tools_file, 64 * 1024)
    require(tools_identity["sha256"] == android_tools_sha256,
            "Prepared Android tools digest differs before static audit")
    expected = driver.json_input(expected_path, 64 * 1024**2)
    require(type(expected.get("schema")) is int and expected["schema"] == 1
            and expected.get("contractSha") == CONTRACT_SHA
            and expected.get("coreSha") == CORE_SHA and expected.get("packageName") == package.PACKAGE
            and expected.get("source") == source_binding["source"]
            and expected.get("sourceObjects") == source_binding["objects"]
            and expected.get("version") == version and type(expected.get("versionCode")) is int
            and expected["versionCode"] == version_code
            and expected.get("apk") == identity(apk),
            "Static-audit expected input differs from candidate producer inputs")
    producer = driver.json_input(Path(stage) / "native-runtime-source.json", 1048576)
    manifest_path = Path(stage) / "assets/qfli-toolchain/manifest.json"
    capabilities_path = Path(stage) / "assets/qfli-toolchain/capabilities.json"
    receipt_path = Path(stage) / driver.RECEIPT
    verification_path = Path(package.ROOT) / MODULE / "build/generated/verified-toolchain/verification.json"
    for key, path in (("nativeRuntimeSource", Path(stage) / "native-runtime-source.json"),
                      ("driverBuildReceipt", receipt_path), ("moduleVerification", verification_path)):
        require(expected.get(key) == identity(path), "Static-audit expected receipt identity differs: " + key)
    require(expected.get("manifestSha256") == sha256(manifest_path)
            and expected.get("capabilitiesSha256") == sha256(capabilities_path)
            and expected.get("nativeProducer") == {name: producer[name] for name in ("runId", "runAttempt", "sourceCommit")},
            "Static-audit expected manifest/capability/native producer differs")

    result = apk_audit.verify_apk(apk, generated, expected_path, expected_identity["sha256"],
                                  android_tools_file, android_tools_sha256, audit_output, root=root)
    report_path = Path(audit_output) / apk_audit.REPORT
    saved = driver.json_input(report_path, 64 * 1024**2)
    driver.require_same_record(result, saved)
    required = {"schema", "status", "contractSha", "coreSha", "packageName", "apk", "expectedSha256",
                "androidToolsSha256", "androidTools", "source", "sourceObjects", "manifestSha256",
                "capabilitiesSha256", "nativeProducer", "moduleVerification", "driverBuildReceipt",
                "nativeRuntimeSource", "runtimeExecuted", "deviceExecuted", "nextUidExecuted",
                "packageManagerStringTypesVerified", "availability", "signing", "version", "versionCode",
                "archive", "metadata", "nativeInventory", "zipAlignment", "compiledManifestPurityVerified"}
    require(type(saved.get("schema")) is int and saved["schema"] == 1 and set(saved) == required
            and saved.get("status") == "unsigned_candidate_static_verified_not_runtime_accepted"
            and saved.get("contractSha") == CONTRACT_SHA and saved.get("coreSha") == CORE_SHA
            and saved.get("packageName") == package.PACKAGE and saved.get("apk") == expected["apk"]
            and saved.get("expectedSha256") == expected_identity["sha256"]
            and saved.get("androidToolsSha256") == android_tools_sha256
            and saved.get("source") == source_binding["source"]
            and saved.get("sourceObjects") == source_binding["objects"]
            and saved.get("manifestSha256") == expected["manifestSha256"]
            and saved.get("capabilitiesSha256") == expected["capabilitiesSha256"]
            and saved.get("nativeProducer") == expected["nativeProducer"]
            and saved.get("moduleVerification") == expected["moduleVerification"]
            and saved.get("driverBuildReceipt") == expected["driverBuildReceipt"]
            and saved.get("nativeRuntimeSource") == expected["nativeRuntimeSource"]
            and saved.get("version") == version and type(saved.get("versionCode")) is int
            and saved["versionCode"] == version_code and saved.get("signing") == "unsigned"
            and saved.get("compiledManifestPurityVerified") is True
            and saved.get("zipAlignment") == {"verified": True, "pageSizeKiB": 16, "alignmentBytes": 4}
            and all(saved.get(name) is False for name in ("runtimeExecuted", "deviceExecuted", "nextUidExecuted",
                                                         "packageManagerStringTypesVerified", "availability")),
            "Static-audit report is not bound to the exact unsigned candidate and producer inputs")
    driver.require_same_record(saved["androidTools"], driver.json_input(android_tools_file, 64 * 1024))
    driver.require_same_record(saved["zipAlignment"],
                               {"verified": True, "pageSizeKiB": 16, "alignmentBytes": 4})
    for key in ("apk", "source", "sourceObjects", "nativeProducer", "moduleVerification",
                "driverBuildReceipt", "nativeRuntimeSource"):
        driver.require_same_record(saved[key], expected[key])
    require(identity(apk) == expected["apk"] and identity(expected_path, 64 * 1024**2) == expected_identity
            and identity(android_tools_file, 64 * 1024) == tools_identity,
            "Candidate or static-audit inputs changed after verification")
    return {"path": str(report_path), **identity(report_path, 64 * 1024**2)}


def apk_output(root, package, version, version_code):
    folder = root / MODULE / "build/outputs/apk/release"
    metadata = package.json_input(folder / "output-metadata.json", 1048576)
    require(metadata.get("applicationId") == package.PACKAGE and metadata.get("variantName") == "release"
            and isinstance(metadata.get("elements"), list) and len(metadata["elements"]) == 1,
            "Independent module did not emit one release APK")
    row = metadata["elements"][0]
    require(row.get("versionName") == version and row.get("versionCode") == version_code
            and row.get("filters") == [] and isinstance(row.get("outputFile"), str), "APK metadata identity differs")
    name = row["outputFile"]
    require(package.safe_path(name) == name and Path(name).name == name and name.endswith("-unsigned.apk"),
            "Diagnostic APK must be an unsigned output basename")
    apk = folder / name
    require(identity(apk)["size"] > 0, "Diagnostic APK is empty")
    require([path.name for path in folder.glob("*.apk")] == [name], "Unexpected split or extra APK")
    return apk


def build(selection_file, runtime_dir, core_dir, dart, rust_toolchain, ndk, gradle,
          android_tools_file, android_tools_sha256, work_root, output_dir, *, root=ROOT):
    require_hosted_runner()
    require(sys.platform == "linux", "Diagnostic producer requires a GitHub-hosted Linux runner")
    require(all(Path(value).is_absolute() for value in
                (selection_file, runtime_dir, core_dir, dart, rust_toolchain, ndk, gradle,
                 android_tools_file, work_root, output_dir)),
            "All prepared input/output paths must be explicit and absolute")
    selection_file = driver.scratch(selection_file)
    root = driver.no_links(Path(root).absolute()).resolve()
    work, output = driver.scratch(work_root), driver.scratch(output_dir)
    core, ndk, toolchain = (driver.no_links(Path(value).absolute()).resolve() for value in (core_dir, ndk, rust_toolchain))
    dart, gradle = prepared_file(dart), prepared_file(gradle)
    ensure_disjoint_build_root(work, root, core, ndk, toolchain, runtime_dir, output, selection_file)
    ensure_disjoint_build_root(output, root, core, ndk, toolchain, runtime_dir, selection_file)
    require(not work.exists() and not output.exists() and not (root / MODULE / "build").exists(),
            "Candidate work/output/module build directories must be fresh")
    binding = committed_inputs(root)
    selection = driver.json_input(Path(selection_file))
    app_build.validate_runtime_selection_source(selection, binding["source"])
    require(selection["inputCompatibility"] == {"method": "exact_git_objects", "objects": binding["runtimeObjects"]},
            "Selected runtime input objects differ")
    work.mkdir(parents=True, mode=0o700)
    output.mkdir(parents=True, mode=0o700)
    reports = output / "reports"
    reports.mkdir()
    record = {"schema": 1, "status": "failed", "source": binding, "contractSha": CONTRACT_SHA,
              "runtimeExecuted": False, "deviceExecuted": False, "available": False,
              "apkAudited": False, "signing": "unsigned_diagnostic_not_release"}
    stage = work / "stage"
    stage.mkdir()
    env = clean_environment(work)
    try:
        with module_api(root) as package:
            require(package.CONTRACT_SHA == driver.CONTRACT_SHA == CONTRACT_SHA, "Candidate contract identities differ")
            version, version_code = package.pubspec_version()
            core_record = core_inputs(core, dart, package)
            rustc, cargo = driver.pinned_toolchain(toolchain)
            driver.verify_ndk(ndk)
            tools_record = {"rustc": identity(rustc), "cargo": identity(cargo),
                            "ndkProperties": identity(ndk / "source.properties"),
                            "gradleLauncher": identity(gradle.resolve())}
            gradle_version = run([gradle, "--version"], reports / "gradle-version.log", cwd=root, env=env, timeout=120)
            require(re.search(r"(?m)^Gradle 8\.14\s*$", gradle_version), "Prepared Gradle launcher must be exactly 8.14")
            dart_version = run([dart, "--version"], reports / "dart-version.log", cwd=root, env=env, timeout=60)
            require("Dart SDK version:" in dart_version, "Prepared Dart SDK identity is missing")
            # Re-select through the same real policy; a caller-written selector
            # file cannot bless different artifact IDs or producer attempts.
            selected = app_build.select_runtime_source(binding["source"]["repository"], binding["runtimeObjects"],
                REQUIRED, selection["runId"], reports / "native-runtime-rejections.json", binding["source"])
            require(selected == selection, "Selected native runtime receipt changed")
            write_json(stage / "native-runtime-source.json", selected)
            runtimes = restore_runtimes(stage, runtime_dir, selected, package)
            originals = snapshot(stage / "native-runtime", package)
            capabilities_path = stage / "assets/qfli-toolchain/capabilities.json"
            generator_command = [dart, "--packages=" + str(core / ".dart_tool/package_config.json"), core / GENERATOR,
                                 "--input", root / "toolchain/capabilities.json", "--output", capabilities_path,
                                 "--digest-output", stage / "capabilities.sha256"]
            run(generator_command, reports / "capabilities-generate.log", cwd=core, env=env, timeout=120)
            capabilities = package.json_input(capabilities_path, 16384)
            cap_identity = identity(capabilities_path)
            require(driver.read_bytes(stage / "capabilities.sha256", 64) == cap_identity["sha256"].encode("ascii"),
                    "Core capability digest must be exact lowercase SHA-256 without LF")
            package.verify_core_capabilities(stage, core, dart, cap_identity["sha256"])
            initial = initial_manifest(stage, runtimes, package, capabilities, version)
            manifest_path = stage / "assets/qfli-toolchain/manifest.json"
            frozen = snapshot(stage, package)
            run([sys.executable, root / "scripts/toolchain_driver_build.py", "build", "--stage", stage,
                 "--toolchain", toolchain, "--ndk", ndk, "--work-root", work / "driver-build"],
                reports / "driver-build.log", cwd=root, env=env, timeout=3600)
            after = snapshot(stage, package)
            additions = {driver.RECEIPT, *(f"jniLibs/{abi}/{driver.DRIVER}" for abi in package.ABIS)}
            require(set(after) == set(frozen) | additions
                    and all(after[name] == value for name, value in frozen.items()),
                    "Driver builder changed original staged input bytes")
            receipt = driver.verify_driver_build(stage, selected, root=root)
            manifest_identity = finalize_manifest(stage, initial, receipt, package)
            frozen = snapshot(stage, package)
            driver.verify_driver_build(stage, selected, root=root)
            generated = root / MODULE / "build/generated/verified-toolchain"
            prepare_command = [sys.executable, root / MODULE / "prepare_inputs.py", "--input-dir", stage,
                               "--output-dir", generated, "--manifest-sha256", manifest_identity["sha256"],
                               "--capabilities-sha256", cap_identity["sha256"], "--core-dir", core, "--dart", dart]
            run(prepare_command, reports / "module-prepare.log", cwd=root, env=env, timeout=600)
            unchanged(stage, frozen, package)
            run([gradle, "--no-daemon", "--console=plain", "--project-dir", root / MODULE, "assembleRelease",
                 "-PqfliToolchainInputDir=" + str(stage), "-PqfliToolchainPython=" + str(Path(sys.executable).resolve()),
                 "-PqfliToolchainCoreDir=" + str(core), "-PqfliToolchainDart=" + str(dart),
                 "-PqfliToolchainManifestSha256=" + manifest_identity["sha256"],
                 "-PqfliToolchainCapabilitiesSha256=" + cap_identity["sha256"]],
                reports / "module-build.log", cwd=root, env=env, timeout=1800)
            unchanged(stage, frozen, package)
            unchanged(stage / "native-runtime", originals, package)
            require(identity(manifest_path) == manifest_identity and identity(capabilities_path) == cap_identity,
                    "Frozen installed manifest or capabilities changed")
            require(core_inputs(core, dart, package) == core_record
                    and {"rustc": identity(rustc), "cargo": identity(cargo),
                         "ndkProperties": identity(ndk / "source.properties"),
                         "gradleLauncher": identity(gradle.resolve())} == tools_record,
                    "Prepared Core/Dart/Rust/NDK/Gradle identity changed")
            driver.pinned_toolchain(toolchain)
            driver.verify_ndk(ndk)
            require(committed_inputs(root) == binding, "Candidate source changed during build")
            driver.verify_driver_build(stage, selected, root=root)
            metadata = package.json_input(generated / "verification.json", 1048576)
            require(type(metadata.get("schema")) is int and metadata.get("schema") == 1
                    and metadata.get("status") == "package_inputs_verified_not_device_accepted"
                    and metadata.get("packageName") == package.PACKAGE and metadata.get("contractSha") == CONTRACT_SHA
                    and metadata.get("coreRevision") == CORE_SHA and metadata.get("version") == version
                    and type(metadata.get("versionCode")) is int and metadata["versionCode"] == version_code
                    and metadata.get("nativeRuntimeSourceSha256") == sha256(stage / "native-runtime-source.json")
                    and metadata.get("nativeDriverBuildSha256") == sha256(stage / driver.RECEIPT)
                    and metadata.get("nativeProducer") == {name: selected[name] for name in ("runId", "runAttempt", "sourceCommit")}
                    and metadata.get("abis") == list(package.ABIS)
                    and metadata.get("manifestSha256") == manifest_identity["sha256"]
                    and metadata.get("capabilitiesSha256") == cap_identity["sha256"]
                    and metadata.get("runtimeExecuted") is False and metadata.get("deviceExecuted") is False
                    and set(metadata) == {"schema", "status", "packageName", "manifestSha256", "capabilitiesSha256",
                                          "coreRevision", "contractSha", "nativeRuntimeSourceSha256",
                                          "nativeDriverBuildSha256", "runtimeExecuted", "deviceExecuted",
                                          "nativeProducer", "abis", "version", "versionCode"},
                    "Module verification report differs from final inputs")
            source_apk = apk_output(root, package, version, version_code)
            target_apk = output / "packages" / f"qfli-toolchain-rust-{version}-android-arm64-x64-unsigned.apk"
            apk_identity = identity(source_apk)
            copy_exact(source_apk, target_apk, apk_identity["size"], apk_identity["sha256"])
            expected_path = reports / "apk-expected.json"
            write_json(expected_path, audit_expected(stage, package, binding, version, version_code, apk_identity))
            static_audit = verify_static_audit(target_apk, generated, expected_path, android_tools_file,
                                               android_tools_sha256, output / "reports/static-audit",
                                               binding, package, version, version_code, stage=stage, root=root)
            unchanged(stage, frozen, package)
            require(committed_inputs(root) == binding, "Candidate source changed during static audit")
            record.update(status="diagnostic_unsigned_candidate_static_verified_not_runtime_accepted",
                apkAudited=True, staticAudit=static_audit,
                core=core_record,
                staticAuditExpected={"path": str(expected_path), **identity(expected_path)},
                tools={**tools_record, "gradleVersion": "8.14", "dartVersion": redact(dart_version)[:4096]},
                version=version, versionCode=version_code, stage=str(stage),
                apk={"path": str(target_apk), **apk_identity},
                manifest={"path": str(manifest_path), **manifest_identity},
                capabilities={"path": str(capabilities_path), **cap_identity},
                nativeRuntimeSource={"path": str(stage / "native-runtime-source.json"), **identity(stage / "native-runtime-source.json")},
                driverBuildReceipt={"path": str(stage / driver.RECEIPT), **identity(stage / driver.RECEIPT)},
                moduleVerification={"path": str(generated / "verification.json"), **identity(generated / "verification.json")},
                nativeProducer={name: selected[name] for name in ("runId", "runAttempt", "sourceCommit")})
    except BaseException as error:
        record["error"] = redact(str(error))[-4096:]
        raise
    finally:
        write_json(reports / REPORT, record)
    return record


def main(argv=None):
    require_hosted_runner()
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    select = modes.add_parser("resolve")
    select.add_argument("--output-dir", required=True, type=Path)
    select.add_argument("--run-id")
    make = modes.add_parser("build")
    for option in ("selection-file", "runtime-dir", "core-dir", "dart", "rust-toolchain", "ndk", "gradle",
                   "android-tools", "work-root", "output-dir"):
        make.add_argument("--" + option, required=True, type=Path)
    make.add_argument("--android-tools-sha256", required=True)
    args = parser.parse_args(argv)
    if args.mode == "resolve":
        result = resolve(args.output_dir, args.run_id)
    else:
        result = build(args.selection_file, args.runtime_dir, args.core_dir, args.dart,
                       args.rust_toolchain, args.ndk, args.gradle, args.android_tools,
                       args.android_tools_sha256, args.work_root, args.output_dir)
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
