#!/usr/bin/env python3
"""Prepare-only hosted Android SDK observations; never accepted device identity."""

import argparse
import errno
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import platform
import re
import selectors
import signal
import stat
import subprocess
import sys
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
import xml.parsers.expat as expat
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tool/ci"))
from ci_support import redact as shared_redact, require_hosted_runner, sha256, write_json
from app_build import git_value
from android_toolchain_device import (check_inventory, process_identity, revision_parts,
                                      signal_owned, tree_inventory)
from android_toolchain_gate import command_environment
from miri_build_support import ensure_disjoint_build_root
from toolchain_driver_build import git_blob, json_input, no_links, read_bytes, regular

RECIPE = "scripts/android_toolchain_identity_sources.json"
RECIPE_SHA256 = "932ee4002ff4fad56137a46a54f5472caa6af6b7af05dc052fbc6b2da7d62e3e"
REPORT = "android-sdk-preparation.json"
SOURCE_FILES = (RECIPE, "scripts/android_toolchain_identity_acquire.py",
                "scripts/test_android_toolchain_identity_acquire.py",
                "scripts/android_toolchain_device.py", "scripts/android_toolchain_gate.py",
                "scripts/toolchain_driver_build.py", "scripts/miri_build_support.py",
                "tool/ci/ci_support.py", "tool/ci/app_build.py")
SOURCE_TREES = ("scripts", "tool/ci", ".github/workflows")
MAX_METADATA = 16 * 1024**2
MAX_ARCHIVE = 2 * 1024**3
MAX_EXPANDED = 12 * 1024**3
MAX_MEMBER = 8 * 1024**3
MAX_MEMBERS = 10000
MAX_LOG = 2 * 1024**2
MAX_COMMANDS = 32
MAX_TOTAL_LOG = 16 * 1024**2
MAX_SDK_BYTES = MAX_EXPANDED + 128 * 1024**2
MAX_EVIDENCE_BYTES = 512 * 1024**2
MAX_JAVA_FILES = 20000
MAX_JAVA_BYTES = 4 * 1024**3
# Archive host tags, not type-details/abi or the runner architecture.
# None requires absence; it is not a wildcard or an inferred x86_64 alias.
EXPECTED_HOST_ARCH = {
    "cmdline-tools;24.0": None,
    "emulator": "x64",
    "platform-tools": None,
    "system-images;android-29;google_apis;x86_64": None,
    "system-images;android-35;google_apis_ps16k;x86_64": None,
}
EXPECTED_HOST_BITS = {name: None for name in EXPECTED_HOST_ARCH}
EXPECTED_HOST_OS = {name: None if name.startswith("system-images;") else "linux"
                    for name in EXPECTED_HOST_ARCH}


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def identity(path, maximum=None):
    info = regular(path, maximum)
    require(info.st_nlink == 1, "Acquisition file must not be hard-linked")
    return {"size": info.st_size, "sha256": sha256(path)}


def relative_path(text):
    require(isinstance(text, str) and 0 < len(text.encode("utf-8")) <= 4096
            and not any(ord(c) < 33 or ord(c) == 127 for c in text)
            and not any(c in text for c in ("\\", ":")), "Unsafe acquisition relative path")
    path = PurePosixPath(text)
    require(not path.is_absolute() and path.as_posix() == text
            and all(part not in ("", ".", "..") for part in text.split("/")),
            "Unsafe acquisition relative path")
    return path


def exact_url(value):
    require(isinstance(value, str) and not any(ord(c) <= 32 or ord(c) == 127 for c in value),
            "Acquisition URL is invalid")
    parsed = urllib.parse.urlsplit(value)
    require(parsed.scheme == "https" and parsed.netloc == "dl.google.com"
            and parsed.path.startswith("/android/repository/") and not parsed.query and not parsed.fragment
            and "%" not in parsed.path and "\\" not in parsed.path
            and all(part not in (".", "..") for part in parsed.path.split("/")),
            "Acquisition URL must remain the exact Google HTTPS source")
    return value


def load_recipe(path, *, root=ROOT):
    path = no_links(Path(path))
    require(path.is_absolute() and path == Path(root) / RECIPE, "Recipe must be the committed source path")
    identity(path, 65536)
    raw = read_bytes(path, 65536)
    require(hashlib.sha256(raw).hexdigest() == RECIPE_SHA256, "Recipe differs from the frozen source selection")
    recipe = json_input(path, 65536)
    require(set(recipe) == {"schema", "purpose", "sdkRoot", "repositories", "licenses", "materializer", "packages", "profiles"}
            and type(recipe["schema"]) is int and recipe["schema"] == 1
            and recipe["purpose"] == "acquisition_sources_not_accepted_identity"
            and recipe["sdkRoot"] == "/home/runner/work/_temp/qfli-android-identity-sdk",
            "Recipe schema, purpose or fixed SDK root differs")
    require(recipe["repositories"] == {"sdk": "https://dl.google.com/android/repository/repository2-3.xml",
                                       "images": "https://dl.google.com/android/repository/sys-img/google_apis/sys-img2-3.xml"},
            "Recipe repositories differ from the frozen primary sources")
    require(set(recipe["licenses"]) == {"android-sdk-license"}, "Recipe license set differs")
    license_record = recipe["licenses"]["android-sdk-license"]
    require(set(license_record) == {"repositories", "textSha256"}
            and license_record["repositories"] == ["sdk", "images"]
            and re.fullmatch(r"[0-9a-f]{64}", str(license_record["textSha256"])),
            "Recipe license identity is malformed")
    materializer = recipe["materializer"]
    require(set(materializer) == {"package", "bootstrapExecutable", "installedExecutable", "arguments",
                                  "generatedComponentFiles", "missingSha256", "archiveRootEvidence",
                                  "archiveModeEvidence", "javaProvenance"}
            and materializer["package"] == "cmdline-tools;24.0"
            and materializer["bootstrapExecutable"] == "bootstrap/cmdline-tools/bin/sdkmanager"
            and materializer["installedExecutable"] == "cmdline-tools/24.0/bin/sdkmanager"
            and materializer["arguments"] == ["--sdk_root=" + recipe["sdkRoot"], "--channel=0", "--install"]
            and materializer["generatedComponentFiles"] == ["package.xml"]
            and materializer["missingSha256"] == "hosted_derived_later_not_publisher_digest"
            and materializer["archiveRootEvidence"] == "expected_layout_requires_hosted_confirmation"
            and materializer["archiveModeEvidence"] == "unobserved_requires_hosted_inventory"
            and materializer["javaProvenance"] == "external_prepared_runtime_not_pinned",
            "Recipe materializer identity or policy marker differs")
    expected_packages = {"cmdline-tools;24.0", "emulator", "platform-tools",
                         "system-images;android-29;google_apis;x86_64",
                         "system-images;android-35;google_apis_ps16k;x86_64"}
    require(set(recipe["packages"]) == expected_packages, "Recipe package selection is not closed")
    for package, row in recipe["packages"].items():
        require(set(row) == {"repository", "revision", "channel", "directory", "license", "dependencies", "archive"}
                and row["repository"] in recipe["repositories"] and row["license"] in recipe["licenses"]
                and type(row["channel"]) is int and row["channel"] == 0
                and isinstance(row["revision"], str) and revision_parts(row["revision"])
                and isinstance(row["dependencies"], list), "Recipe package metadata is malformed: " + package)
        relative_path(row["directory"])
        for dependency in row["dependencies"]:
            require(set(dependency) == {"package", "minRevision"}
                    and dependency["package"] in expected_packages and revision_parts(dependency["minRevision"]),
                    "Recipe dependency is malformed: " + package)
        archive = row["archive"]
        require(set(archive) == {"url", "size", "sha1", "publishedSha256", "root"},
                "Recipe archive fields differ: " + package)
        exact_url(archive["url"])
        require(type(archive["size"]) is int and 0 < archive["size"] <= MAX_ARCHIVE
                and re.fullmatch(r"[0-9a-f]{40}", str(archive["sha1"]))
                and (archive["publishedSha256"] is None or
                     re.fullmatch(r"[0-9a-f]{64}", str(archive["publishedSha256"]))),
                "Recipe archive identity is malformed: " + package)
        relative_path(archive["root"])
    expected_profiles = {
        "api29-x64": {"image": "system-images;android-29;google_apis;x86_64",
                       "install": ["cmdline-tools;24.0", "emulator", "platform-tools",
                                   "system-images;android-29;google_apis;x86_64"]},
        "x64-16k": {"image": "system-images;android-35;google_apis_ps16k;x86_64",
                    "install": ["cmdline-tools;24.0", "emulator", "platform-tools",
                                "system-images;android-35;google_apis_ps16k;x86_64"]}}
    require(recipe["profiles"] == expected_profiles, "Recipe profile package closure differs")
    for profile in recipe["profiles"].values():
        for package in profile["install"]:
            for dependency in recipe["packages"][package]["dependencies"]:
                require(dependency["package"] in profile["install"]
                        and revision_parts(recipe["packages"][dependency["package"]]["revision"])
                        >= revision_parts(dependency["minRevision"]),
                        "Recipe dependency closure differs")
    return recipe


def capture_source(root, recipe):
    fields = (("repository", "GITHUB_REPOSITORY"), ("commit", "GITHUB_SHA"),
              ("ref", "GITHUB_REF"), ("event", "GITHUB_EVENT_NAME"),
              ("runId", "GITHUB_RUN_ID"), ("runAttempt", "GITHUB_RUN_ATTEMPT"), ("job", "GITHUB_JOB"))
    source = {key: os.environ.get(env) for key, env in fields}
    require(all(isinstance(value, str) and value and not any(ord(c) < 32 or ord(c) == 127 for c in value)
                for value in source.values()), "Acquisition workflow identity is incomplete")
    require(re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", source["repository"])
            and re.fullmatch(r"[0-9a-f]{40}", source["commit"])
            and source["event"] in ("push", "pull_request", "workflow_dispatch")
            and source["ref"].startswith("refs/")
            and all(re.fullmatch(r"[1-9][0-9]*", source[key]) for key in ("runId", "runAttempt")),
            "Acquisition workflow identity is invalid")
    require(git_value(root, "rev-parse", "HEAD") == source["commit"], "Acquisition checkout differs from workflow SHA")
    workflow_ref = os.environ.get("GITHUB_WORKFLOW_REF", "")
    prefix = source["repository"] + "/"
    require(workflow_ref.startswith(prefix) and "@" in workflow_ref, "Workflow source ref is absent")
    workflow = workflow_ref[len(prefix):].split("@", 1)[0]
    relative_path(workflow)
    require(workflow.startswith(".github/workflows/") and workflow.endswith((".yml", ".yaml")),
            "Workflow source path differs")
    require(not git_value(root, "status", "--porcelain=v1", "--untracked-files=all", "--", *SOURCE_TREES),
            "Acquisition inputs must be committed and clean")
    objects = {name: git_value(root, "rev-parse", "HEAD:" + name) for name in SOURCE_TREES}
    require(all(re.fullmatch(r"[0-9a-f]{40}", value) for value in objects.values()), "Acquisition source object is invalid")
    for name in (*SOURCE_FILES, workflow):
        identity(Path(root) / relative_path(name), MAX_METADATA)
    require(load_recipe(recipe, root=root), "Recipe is unavailable")
    return {"workflow": source, "workflowRef": workflow_ref, "objects": objects,
            "files": [git_blob(root, name) for name in (*SOURCE_FILES, workflow)]}


def fresh_paths(recipe, sdk_root, work_root, output_dir, java_home, *, root=ROOT):
    require_hosted_runner()
    require(sys.platform == "linux" and platform.machine() == "x86_64", "Acquisition requires hosted Linux x86_64")
    temporary = no_links(Path(os.environ["RUNNER_TEMP"]).absolute()).resolve(strict=True)
    require(str(sdk_root) == recipe["sdkRoot"], "SDK root differs from the fixed recipe path")
    java = no_links(Path(java_home))
    require(java.is_absolute() and java.is_dir(), "Prepared Java home must be an explicit directory")
    roots = [no_links(Path(value)) for value in (sdk_root, work_root, output_dir)]
    for path in roots:
        require(path.is_absolute() and ".." not in path.parts
                and path.resolve().is_relative_to(temporary) and path.resolve() != temporary
                and not path.exists(), "Acquisition directories must be fresh below RUNNER_TEMP")
        ensure_disjoint_build_root(path, root, java, *(other for other in roots if other != path))
    require(len(set(roots)) == 3, "Acquisition directories must be distinct")
    return (*roots, java)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, response, code, message, headers, new_url):
        raise RuntimeError("Redirected acquisition source is not permitted")


def download(url, destination, maximum, *, size=None, sha1=None, published_sha256=None):
    require_hosted_runner()
    exact_url(url)
    require(type(maximum) is int and 0 < maximum <= MAX_ARCHIVE, "Download bound is invalid")
    require(size is None or type(size) is int and 0 < size <= maximum, "Declared archive size is invalid")
    destination = no_links(Path(destination))
    require(not destination.exists(), "Download target already exists")
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    request = urllib.request.Request(url, headers={"Accept-Encoding": "identity", "User-Agent": "QFLI-SDK-identity-acquisition/1"})
    digests = {name: hashlib.new(name) for name in ("sha1", "sha256")}
    total = 0
    deadline = time.monotonic() + 1800
    destination.parent.mkdir(parents=True, exist_ok=True)
    with opener.open(request, timeout=30) as response, destination.open("xb") as output:
        require(response.status == 200 and response.geturl() == url, "Download response/source differs")
        require(response.headers.get("Content-Encoding", "identity") == "identity", "Encoded download is refused")
        declared = response.headers.get("Content-Length")
        if declared is not None:
            require(re.fullmatch(r"[0-9]+", declared) and int(declared) <= maximum
                    and (size is None or int(declared) == size), "Download content length differs")
        while True:
            require(time.monotonic() < deadline, "Download deadline exceeded")
            chunk = response.read(min(1024**2, maximum - total + 1))
            if not chunk:
                break
            total += len(chunk)
            require(total <= maximum and (size is None or total <= size), "Download exceeds declared byte bound")
            for digest in digests.values():
                digest.update(chunk)
            output.write(chunk)
        require(total > 0 and (declared is None or total == int(declared)) and (size is None or total == size),
                "Download is incomplete or differs in size")
    values = {name: value.hexdigest() for name, value in digests.items()}
    require(sha1 is None or values["sha1"] == sha1, "Downloaded archive SHA-1 differs")
    require(published_sha256 is None or values["sha256"] == published_sha256, "Downloaded published SHA-256 differs")
    return {"url": url, "resolvedUrl": url, "size": total, **values,
            "sha256Origin": "google_published" if published_sha256 else "hosted_derived_not_publisher_digest"}


def local_name(node):
    return node.tag.split("}")[-1]


def children(node, name):
    return [child for child in node if local_name(child) == name]


def one(node, name):
    values = children(node, name)
    require(len(values) == 1, "SDK metadata field is missing or duplicate: " + name)
    return values[0]


def parse_xml(raw):
    """Refuse declarations in the XML decoder's encoding before tree parsing."""
    def forbidden(*_args):
        raise RuntimeError("SDK XML entity/doctype is forbidden")

    # A raw ASCII substring scan misses UTF-16 and other XML encodings.
    # Expat calls these handlers before processing the DTD/entity contents.
    # Unsupported encodings and malformed XML also fail before ET.fromstring.
    parser = expat.ParserCreate()
    parser.StartDoctypeDeclHandler = forbidden
    parser.EntityDeclHandler = forbidden
    parser.ExternalEntityRefHandler = forbidden
    try:
        parser.Parse(raw, True)
    except (expat.ExpatError, LookupError, UnicodeError, ValueError) as error:
        raise RuntimeError("SDK XML is malformed or uses an unsupported encoding") from error
    return ET.fromstring(raw)


def xml_input(path):
    return parse_xml(read_bytes(path, MAX_METADATA))


def revision_xml(node):
    values = {}
    for child in node:
        name = local_name(child)
        require(name in ("major", "minor", "micro") and name not in values
                and isinstance(child.text, str) and re.fullmatch(r"0|[1-9][0-9]*", child.text),
                "SDK metadata revision is not final numeric")
        values[name] = child.text
    require("major" in values, "SDK metadata revision is missing")
    return tuple(int(values.get(name, "0")) for name in ("major", "minor", "micro"))


def dependencies_xml(node):
    containers = children(node, "dependencies")
    require(len(containers) <= 1, "Duplicate SDK dependencies")
    result = []
    for dependency in containers[0] if containers else []:
        require(local_name(dependency) == "dependency" and set(dependency.attrib) == {"path"},
                "Unexpected SDK dependency metadata")
        parts = revision_xml(one(dependency, "min-revision"))
        result.append((dependency.attrib["path"], parts))
    require(len(result) == len({package for package, _ in result}), "Duplicate SDK dependency")
    return sorted(result)


def selected_archive(archives_node, repository_url, package, archive_record):
    """Select a catalog archive by frozen payload identity, then check its host tags.

    Google uses ``x64`` for the stable emulator's host-arch value; the other
    selected archives omit host-arch and host-bits. Host metadata is therefore
    validated only after the exact recipe URL/size/SHA-1 tuple identifies the
    package archive; it is not used to discover a replacement payload.
    """
    matches = []
    for candidate in archives_node:
        require(local_name(candidate) == "archive", "Unexpected archive metadata")
        hosts = children(candidate, "host-os")
        bits = children(candidate, "host-bits")
        architectures = children(candidate, "host-arch")
        require(len(hosts) <= 1 and len(bits) <= 1 and len(architectures) <= 1,
                "Ambiguous archive host metadata")
        complete = one(candidate, "complete")
        checksum = one(complete, "checksum")
        size_text = one(complete, "size").text
        location = one(complete, "url").text
        require(isinstance(location, str), "Catalog archive URL is missing")
        resolved_url = urllib.parse.urljoin(repository_url, location)
        exact_identity = (resolved_url == archive_record["url"]
                          and checksum.attrib == {"type": "sha1"}
                          and checksum.text == archive_record["sha1"]
                          and size_text == str(archive_record["size"]))
        if not exact_identity:
            continue
        expected_arch = EXPECTED_HOST_ARCH[package]
        require([item.text for item in architectures] == ([] if expected_arch is None else [expected_arch]),
                "Pinned archive host-arch differs from its reviewed value: " + package)
        expected_bits = EXPECTED_HOST_BITS[package]
        require([item.text for item in bits] == ([] if expected_bits is None else [expected_bits]),
                "Pinned archive host-bits differ from its reviewed value: " + package)
        expected_os = EXPECTED_HOST_OS[package]
        require([item.text for item in hosts] == ([] if expected_os is None else [expected_os]),
                "Pinned archive host OS differs from its reviewed value: " + package)
        matches.append(candidate)
    require(len(matches) == 1,
            "Exact catalog archive URL/size/SHA-1 is absent or ambiguous: " + package)
    return matches[0]


def verify_catalog(path, repository, recipe, packages, output):
    root = xml_input(path)
    license_records = {}
    for name, expected in recipe["licenses"].items():
        if repository not in expected["repositories"]:
            continue
        nodes = [node for node in root if local_name(node) == "license" and node.attrib.get("id") == name]
        require(len(nodes) == 1 and not list(nodes[0]) and isinstance(nodes[0].text, str), "SDK license text is absent/ambiguous")
        raw = nodes[0].text.encode("utf-8")
        require(hashlib.sha256(raw).hexdigest() == expected["textSha256"], "SDK license text differs")
        target = output / (repository + "-" + name + ".txt")
        target.write_bytes(raw)
        license_records[name] = {"path": target.name, **identity(target, MAX_METADATA)}
    result = {}
    for package in packages:
        expected = recipe["packages"][package]
        if expected["repository"] != repository:
            continue
        nodes = [node for node in root if local_name(node) == "remotePackage" and node.attrib.get("path") == package
                 and len(children(node, "channelRef")) == 1 and one(node, "channelRef").attrib.get("ref") == "channel-0"]
        require(len(nodes) == 1, "Selected stable SDK package is absent or ambiguous: " + package)
        node = nodes[0]
        require(revision_xml(one(node, "revision")) == revision_parts(expected["revision"]), "Catalog revision drift: " + package)
        require(one(node, "uses-license").attrib == {"ref": expected["license"]}, "Catalog license ref differs")
        dependencies = [(row["package"], revision_parts(row["minRevision"])) for row in expected["dependencies"]]
        require(dependencies_xml(node) == sorted(dependencies), "Catalog dependency drift: " + package)
        archive = selected_archive(one(node, "archives"), recipe["repositories"][repository],
                                   package, expected["archive"])
        target = output / (hashlib.sha256(package.encode()).hexdigest()[:16] + "-remote-package.xml")
        target.write_bytes(ET.tostring(node, encoding="utf-8"))
        result[package] = {"selectedElement": {"path": target.name, **identity(target)},
                           "catalog": identity(path, MAX_METADATA), "revision": expected["revision"],
                           "archive": {"url": expected["archive"]["url"],
                                       "size": expected["archive"]["size"],
                                       "sha1": expected["archive"]["sha1"]},
                           "dependencies": expected["dependencies"], "license": expected["license"]}
    return {"packages": result, "licenses": license_records}


def validated_zip_member_name(info):
    """Reject names CPython may have normalized before archive path checks."""
    original_name = getattr(info, "orig_filename", None)
    require(isinstance(original_name, str) and original_name == info.filename,
            "ZIP member original filename differs from decoded filename")
    require("\x00" not in original_name and "\\" not in original_name,
            "ZIP member original name contains NUL or backslash")
    return original_name


def zip_plan(archive, expected_root):
    entries, seen, folded, files = [], set(), set(), set()
    expanded = 0
    with zipfile.ZipFile(archive) as bundle:
        require(0 < len(bundle.infolist()) <= MAX_MEMBERS, "Archive member count exceeds bound")
        for info in bundle.infolist():
            raw_name = validated_zip_member_name(info)
            name = raw_name[:-1] if info.is_dir() else raw_name
            path = relative_path(name)
            require(path.parts[0] == expected_root and (len(path.parts) > 1 or info.is_dir()), "Archive root differs")
            require(name not in seen and name.casefold() not in folded, "Duplicate/case-colliding ZIP member")
            seen.add(name)
            folded.add(name.casefold())
            mode = info.external_attr >> 16
            require(info.create_system == 3 and stat.S_IFMT(mode) in (stat.S_IFREG, stat.S_IFDIR)
                    and stat.S_ISDIR(mode) == info.is_dir() and not mode & 0o7000
                    and mode & 0o777, "Archive type/mode is missing, ambiguous or unsafe")
            require(not info.flag_bits & 1 and info.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
                    and 0 <= info.file_size <= MAX_MEMBER and 0 <= info.compress_size <= MAX_ARCHIVE
                    and info.file_size <= max(1, info.compress_size) * 1000, "Archive encryption/compression/bomb bound differs")
            expanded += info.file_size
            require(expanded <= MAX_EXPANDED, "Archive expanded byte bound exceeded")
            if info.is_dir():
                require(info.file_size == 0, "Directory ZIP member contains bytes")
            else:
                files.add(name)
            entries.append({"path": name, "directory": info.is_dir(), "mode": mode & 0o777,
                            "size": info.file_size, "compressedSize": info.compress_size,
                            "creator": info.create_system, "externalAttributes": info.external_attr,
                            "crc32": info.CRC})
    canonical_components = {}
    for name in seen:
        path = PurePosixPath(name)
        for component in (path, *path.parents):
            spelling = component.as_posix()
            prior = canonical_components.setdefault(spelling.casefold(), spelling)
            require(prior == spelling, "Archive case-colliding implicit directory")
        parents = path.parents
        require(all(parent.as_posix() not in files for parent in parents), "Archive file/directory prefix collision")
        require(all(parent.as_posix().casefold() not in {value.casefold() for value in files} for parent in parents),
                "Archive case-colliding file/directory prefix")
    require(files, "Archive contains no regular payload")
    return {"root": expected_root, "expandedBytes": expanded, "entries": entries}


def archive_identity(record):
    return {key: record[key] for key in ("size", "sha256")}


def extract_reference(archive, output, plan, expected_identity):
    require(identity(archive, MAX_ARCHIVE) == archive_identity(expected_identity),
            "Verified archive changed before extraction")
    require(not output.exists(), "Reference extraction root must be fresh")
    output.mkdir(parents=True, mode=0o700)
    with zipfile.ZipFile(archive) as bundle:
        for row in plan["entries"]:
            target = output / row["path"]
            if row["directory"]:
                target.mkdir(parents=True, exist_ok=True)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            written = 0
            with bundle.open(row["path"]) as incoming, target.open("xb") as outgoing:
                while True:
                    chunk = incoming.read(min(1024**2, row["size"] - written + 1))
                    if not chunk:
                        break
                    written += len(chunk)
                    require(written <= row["size"], "Extracted file exceeds ZIP declaration")
                    outgoing.write(chunk)
            require(written == row["size"], "Extracted file differs from ZIP size")
            target.chmod(row["mode"])
        for row in sorted(plan["entries"], key=lambda value: value["path"].count("/"), reverse=True):
            if row["directory"]:
                (output / row["path"]).chmod(row["mode"])
    require(identity(archive, MAX_ARCHIVE) == archive_identity(expected_identity),
            "Verified archive changed during extraction")
    root = output / plan["root"]
    rows = tree_inventory(root)
    check_inventory(rows)
    require({row["path"] for row in rows} == {row["path"].split("/", 1)[1]
            for row in plan["entries"] if not row["directory"]}, "Extracted regular-file inventory differs")
    return rows


def directory_inventory(root, *, maximum_bytes=MAX_SDK_BYTES, maximum_entries=MAX_MEMBERS * 20):
    root = no_links(Path(root).absolute())
    require(root.is_dir(), "Acquisition directory root is absent")
    files, directories, total = [], [], 0

    def walk_error(error):
        raise RuntimeError("Cannot enumerate complete acquisition tree") from error

    for folder, names, leaves in os.walk(root, followlinks=False, onerror=walk_error):
        folder_path = Path(folder)
        for name in sorted(names):
            path = no_links(folder_path / name)
            info = path.lstat()
            require(stat.S_ISDIR(info.st_mode), "Acquisition tree contains a linked or special directory")
            relative = path.relative_to(root).as_posix()
            relative_path(relative)
            directories.append({"path": relative, "mode": stat.S_IMODE(info.st_mode)})
            require(len(files) + len(directories) <= maximum_entries,
                    "Acquisition tree exceeds inventory entry bound")
        for name in sorted(leaves):
            path = no_links(folder_path / name)
            info = path.lstat()
            require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1,
                    "Acquisition tree contains a linked or special file")
            relative = path.relative_to(root).as_posix()
            relative_path(relative)
            total += info.st_size
            require(total <= maximum_bytes and len(files) + len(directories) < maximum_entries,
                    "Acquisition tree exceeds inventory bounds")
            files.append({"path": relative, "size": info.st_size,
                          "sha256": sha256(path), "mode": stat.S_IMODE(info.st_mode)})
    return {"files": sorted(files, key=lambda row: row["path"]),
            "directories": sorted(directories, key=lambda row: row["path"]),
            "rootMode": stat.S_IMODE(root.lstat().st_mode), "totalBytes": total}


def save_json(output, relative, value, budget):
    target = Path(output) / relative_path(relative)
    require(not target.exists(), "Refusing to overwrite acquisition evidence: " + relative)
    target.parent.mkdir(parents=True, exist_ok=True)
    write_json(target, value)
    record = {"path": relative, **identity(target, MAX_EVIDENCE_BYTES)}
    budget[0] += record["size"]
    require(budget[0] <= MAX_EVIDENCE_BYTES, "Acquisition evidence exceeds total byte bound")
    return record


def save_bytes(output, relative, payload, budget, maximum):
    require(isinstance(payload, bytes) and len(payload) <= maximum,
            "Acquisition evidence payload exceeds its byte bound")
    target = Path(output) / relative_path(relative)
    require(not target.exists(), "Refusing to overwrite acquisition evidence: " + relative)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(payload)
    record = {"path": relative, **identity(target, maximum)}
    budget[0] += record["size"]
    require(budget[0] <= MAX_EVIDENCE_BYTES, "Acquisition evidence exceeds total byte bound")
    return record


def redact(text):
    """Keep incomplete credential forms out of bounded collector diagnostics."""
    text = re.sub(r"(?s)-----BEGIN [^\r\n-]*PRIVATE KEY-----.*?(?:-----END [^\r\n-]*PRIVATE KEY-----|\Z)",
                  "[private key redacted]", text)
    # A capture can end before the shared redactor's minimum token length.
    text = re.sub(r"\b(?:gh[pousr]_[A-Za-z0-9]*|github_pat_[A-Za-z0-9_]*)",
                  "[token redacted]", text)
    return shared_redact(text)


def diagnostic_bytes(raw, maximum, *, overflow=False):
    # Once either stream overflows, neither retained prefix is safe to publish:
    # a PEM terminator or token suffix can lie beyond the capture boundary.
    if overflow:
        return b"[output omitted: overflow]\n"[:maximum]
    return redact(raw.decode("utf-8", errors="replace")).encode("utf-8")[:maximum]


def normalized_license(value):
    return re.sub(rb"\s+", b" ", value).strip()


def presented_license(stream, prompt, authorized):
    """Match the complete single-license envelope on the acceptance stream."""
    headers = list(re.finditer(rb"(?m)^(?:[0-9]+/[0-9]+:[ \t]*)?License [^\r\n]*\r?$", stream))
    require(len(headers) == 1 and headers[0].group(0).rstrip(b"\r") in
            (b"License android-sdk-license:", b"1/1: License android-sdk-license:"),
            "SDK manager license presentation header is absent, repeated or unreviewed")
    position = stream.find(prompt)
    require(position >= headers[0].end() and stream.count(prompt) == 1,
            "SDK manager license acceptance is not attached to its presentation")
    framed = stream[headers[0].end():position]
    envelope = re.fullmatch(rb"\r?\n(?P<separator>-{3,})[ \t]*\r?\n(?P<terms>.*)\r?\n(?P=separator)[ \t]*\r?\n[ \t\r\n]*",
                            framed, flags=re.DOTALL)
    require(envelope is not None and normalized_license(envelope.group("terms")) == normalized_license(authorized),
            "SDK manager presented license differs from the complete authorized terms")
    return {"size": len(envelope.group("terms")),
            "sha256": hashlib.sha256(envelope.group("terms")).hexdigest(),
            "normalizedSha256": hashlib.sha256(normalized_license(envelope.group("terms"))).hexdigest()}


# The supervisor never execs the SDK launcher. It stays the owned session/group
# leader and Linux subreaper until every adopted child has been reaped. A tool
# that daemonizes, execs Java, closes pipes or changes session cannot turn leader
# exit + EOF alone into a cleanup pass. Only direct unreaped children are killed.
SUPERVISOR = r'''
import ctypes, json, os, signal, sys, time
fd = int(sys.argv[1])
state = {"commandReturnCode": None, "descendantsObserved": False,
         "descendantsAbsent": False, "cleanupConfirmed": False}
cancelled = False
def cancel(number, frame):
    global cancelled
    cancelled = True
try:
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.prctl(36, 1, 0, 0, 0) != 0:
        raise OSError(ctypes.get_errno(), "Cannot establish command subreaper")
    signal.signal(signal.SIGTERM, cancel)
    child = os.fork()
    if child == 0:
        os.close(fd)
        signal.signal(signal.SIGTERM, signal.SIG_DFL)
        try:
            os.execv(sys.argv[2], sys.argv[2:])
        except BaseException:
            os._exit(127)
    for stream in (0, 1, 2):
        os.close(stream)
    deadline = kill_at = None
    while True:
        try:
            while True:
                pid, status = os.waitpid(-1, os.WNOHANG)
                if pid == 0:
                    break
                if pid == child:
                    state["commandReturnCode"] = os.waitstatus_to_exitcode(status)
                else:
                    state["descendantsObserved"] = True
        except ChildProcessError:
            state["descendantsAbsent"] = True
            state["cleanupConfirmed"] = True
            break
        children = [int(value) for value in
                    open("/proc/self/task/%d/children" % os.getpid()).read().split()]
        if state["commandReturnCode"] is not None and children:
            state["descendantsObserved"] = True
        if cancelled or state["commandReturnCode"] is not None:
            now = time.monotonic()
            if deadline is None:
                deadline, kill_at = now + 6, now + 2
            for pid in children:
                try:
                    os.kill(pid, signal.SIGKILL if now >= kill_at else signal.SIGTERM)
                except ProcessLookupError:
                    pass
            if now >= deadline:
                raise RuntimeError("Owned command descendants remain unreaped")
        time.sleep(0.02)
    state["cancelled"] = cancelled
except BaseException as error:
    state["error"] = str(error)[:1024]
finally:
    os.write(fd, json.dumps(state, sort_keys=True).encode("utf-8"))
    os.close(fd)
os._exit(0 if state["cleanupConfirmed"] else 125)
'''


def run_bounded(args, *, cwd, environment, timeout, output, stage, maximum=MAX_LOG,
                license_text=None, license_hash=None):
    """Run an absolute hosted command; retain bounded failure/cleanup evidence."""
    require_hosted_runner()
    args = [str(value) for value in args]
    require(args and Path(args[0]).is_absolute() and timeout > 0 and 0 < maximum <= MAX_LOG,
            "Hosted acquisition command shape/bounds differ")
    require((license_text is None) == (license_hash is None), "License acceptance binding is incomplete")
    if license_text is not None:
        require(license_text and hashlib.sha256(license_text).hexdigest() == license_hash,
                "Affirmative license input is not bound to the selected catalog terms")
    output = no_links(Path(output))
    prior = directory_inventory(output)
    counter = len(list(output.glob("command-*.json"))) + 1
    require(counter <= MAX_COMMANDS and prior["totalBytes"] + 2 * maximum + 65536 <= MAX_TOTAL_LOG,
            "Acquisition command count/aggregate log budget exceeded")
    prefix = "command-%03d" % counter
    require(not any((output / (prefix + suffix)).exists() for suffix in (".json", ".stdout", ".stderr")),
            "Acquisition command evidence already exists")
    status_read, status_write = os.pipe()
    try:
        process = subprocess.Popen([sys.executable, "-I", "-S", "-c", SUPERVISOR, str(status_write), *args],
            cwd=str(cwd), env=dict(environment), start_new_session=True, pass_fds=(status_write,),
            stdin=subprocess.PIPE if license_text is not None else subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    except BaseException as error:
        os.close(status_read)
        write_json(output / (prefix + ".json"), {"stage": stage, "argv": [redact(value) for value in args],
            "status": "spawn_failed", "reaped": False, "drained": False,
            "cleanupConfirmed": False, "error": redact(str(error))[-4096:]})
        raise
    finally:
        os.close(status_write)
    os.set_blocking(status_read, False)
    expected = None
    selector = selectors.DefaultSelector()
    streams = (process.stdout, process.stderr)
    captured = [bytearray(), bytearray()]
    interaction, input_buffer = bytearray(), bytearray()
    review_count = accepted_count = 0
    presented_terms = None
    timed_out = overflow = drained = reaped = False
    failure = None
    deadline = time.monotonic() + timeout
    exit_at = terminate_at = None
    killed = False
    eof = [False, False]
    review_prompt = b"Review licenses that have not been accepted (y/N)?"
    accept_prompts = (b"Accept? (y/N):", b"Accept? (y/n):")
    try:
        try:
            expected = process_identity(process.pid)
        except FileNotFoundError:
            require(process.poll() is not None, "Started acquisition process identity is unavailable")
        for index, stream in enumerate(streams):
            os.set_blocking(stream.fileno(), False)
            selector.register(stream, selectors.EVENT_READ, index)
        if process.stdin is not None:
            os.set_blocking(process.stdin.fileno(), False)
        while selector.get_map() or process.poll() is None:
            now = time.monotonic()
            if process.poll() is not None and exit_at is None:
                exit_at = now
            timed_out |= now >= deadline
            if (timed_out or overflow) and process.poll() is None:
                require(expected is not None, "No process identity for acquisition command cleanup")
                if terminate_at is None:
                    signal_owned(expected, signal.SIGTERM)
                    terminate_at = now
                elif not killed and now - terminate_at >= 8:
                    signal_owned(expected, signal.SIGKILL)
                    killed = True
                require(now - terminate_at <= 10, "Acquisition command termination/reap deadline exceeded")
            require(exit_at is None or now - exit_at <= 3,
                    "Acquisition command descendant output EOF is unconfirmed")
            for key, _ in selector.select(0.05):
                index = key.data
                try:
                    chunk = os.read(key.fileobj.fileno(), 65536)
                except OSError as error:
                    if error.errno in (errno.EINTR, errno.EAGAIN):
                        continue
                    raise
                if not chunk:
                    selector.unregister(key.fileobj)
                    eof[index] = True
                    continue
                remaining = maximum - len(captured[index])
                captured[index].extend(chunk[:remaining])
                overflow |= len(chunk) > remaining
            if license_text is not None:
                outputs = [bytes(value) for value in captured]
                combined = outputs[0] + b"\n" + outputs[1]
                reviews = sum(value.count(review_prompt) for value in outputs)
                accepts = sum(value.count(prompt) for value in outputs for prompt in accept_prompts)
                require(reviews <= 1 and accepts <= 1,
                        "SDK manager requested a repeated license or confirmation")
                if reviews > review_count:
                    require(accepted_count == 0, "SDK manager license review followed acceptance")
                    review_count = reviews
                    input_buffer.extend(b"y\n")
                    interaction.extend(b"review_prompt: one bounded affirmative response\n")
                if accepts > accepted_count:
                    require(not overflow, "Cannot accept a license from truncated command output")
                    index, prompt = next((index, prompt) for index, value in enumerate(outputs)
                                         for prompt in accept_prompts if prompt in value)
                    presented_terms = {"stream": "stdout" if index == 0 else "stderr",
                                       **presented_license(outputs[index], prompt, license_text)}
                    accepted_count = accepts
                    input_buffer.extend(b"y\n")
                    interaction.extend(b"accept_prompt: one catalog-bound license accepted\n")
                unrecognized = combined.replace(review_prompt, b"")
                for prompt in accept_prompts:
                    unrecognized = unrecognized.replace(prompt, b"")
                # Wait for the final ':'/'?' on a prompt split across pipe reads.
                require(not re.search(rb"\(y/[Nn]\)[?:]", unrecognized),
                        "SDK manager emitted an unrecognized affirmative prompt")
                if input_buffer:
                    require(process.stdin is not None and not process.stdin.closed,
                            "SDK manager input closed before bounded response")
                    try:
                        written = os.write(process.stdin.fileno(), input_buffer)
                        del input_buffer[:written]
                    except BlockingIOError:
                        pass
                if accepted_count and not input_buffer and not process.stdin.closed:
                    process.stdin.close()
        process.wait(timeout=5)
        reaped = True
        drained = all(eof) and not selector.get_map()
        require(not timed_out and not overflow and reaped and drained,
                "Command timeout, output overflow, reap or EOF failed")
        require(license_text is None or accepted_count == 1,
                "Exact catalog-bound license was not accepted")
        require(process.returncode == 0, "Command failed with status " + str(process.returncode))
        stdout = bytes(captured[0]).decode("utf-8", errors="strict")
        stderr = bytes(captured[1]).decode("utf-8", errors="strict")
    except BaseException as error:
        failure = error
    finally:
        try:
            if process.poll() is None:
                require(expected is not None, "Missing process identity during acquisition finalizer")
                signal_owned(expected, signal.SIGTERM)
            try:
                process.wait(timeout=8)
            except subprocess.TimeoutExpired:
                require(expected is not None, "Missing supervisor identity for forced cleanup")
                signal_owned(expected, signal.SIGKILL)
                process.wait(timeout=5)
                raise RuntimeError("Supervisor forced down; descendant cleanup is unconfirmed")
            reaped = True
        except BaseException as error:
            failure = RuntimeError(str(failure or "Command failed") + "; cleanup: " + str(error))
        selector.close()
        for stream in streams:
            stream.close()
        if process.stdin is not None and not process.stdin.closed:
            process.stdin.close()
    supervision = {}
    try:
        state_bytes = os.read(status_read, 8193)
        require(len(state_bytes) <= 8192, "Command supervisor state exceeds bound")
        supervision = json.loads(state_bytes.decode("utf-8"))
        require(supervision.get("cleanupConfirmed") is True and supervision.get("descendantsAbsent") is True,
                "Command supervisor descendant cleanup is unconfirmed")
        require(not supervision.get("descendantsObserved"), "Command left surviving/adopted descendants")
        require(supervision.get("commandReturnCode") == 0, "Supervised command returned nonzero status")
        require(supervision.get("cancelled") is False, "Command supervisor was cancelled")
    except BaseException as error:
        failure = failure or error
    finally:
        os.close(status_read)
    if "error" in supervision:
        supervision["error"] = redact(str(supervision["error"]))[-1024:]
    record = {"stage": stage, "argv": [redact(value) for value in args], "cwd": str(cwd), "timeoutSeconds": timeout,
              "returnCode": supervision.get("commandReturnCode"), "supervisorReturnCode": process.returncode,
              "supervision": supervision, "timedOut": timed_out,
              "outputOverflow": overflow, "reaped": reaped, "drained": drained,
              "licenseReviewPrompts": review_count, "licenseAcceptances": accepted_count,
              "presentedLicense": presented_terms,
              "diagnosticsOmittedForOverflow": overflow,
              "status": "failed" if failure else "completed"}
    for index, label in enumerate(("stdout", "stderr")):
        target = output / (prefix + "." + label)
        with target.open("xb") as stream:
            # Raw bytes stay in memory for strict decoding/license matching.
            # Persist only redacted diagnostics, including on failure.
            stream.write(diagnostic_bytes(bytes(captured[index]), maximum, overflow=overflow))
        record[label] = {"path": target.name, **identity(target, maximum)}
    if failure is not None:
        record["error"] = redact(str(failure))[-4096:]
    record["rawOutput"] = {label: {"size": len(captured[index]),
        "sha256": hashlib.sha256(captured[index]).hexdigest(), "retainedPrefixOnly": overflow}
        for index, label in enumerate(("stdout", "stderr"))}
    write_json(output / (prefix + ".json"), record)
    if failure is not None:
        raise RuntimeError(stage + ": " + record["error"][-1024:]) from failure
    return stdout, stderr, bytes(interaction), record


def verify_installed_package_xml(path, package, expected_revision, expected_license,
                                 expected_dependencies=()):
    raw = read_bytes(path, MAX_METADATA)
    root = parse_xml(raw)
    packages = [node for node in root.iter() if local_name(node) == "localPackage"]
    require(len(packages) == 1 and packages[0].attrib.get("path") == package
            and set(packages[0].attrib) <= {"path", "obsolete"}
            and packages[0].attrib.get("obsolete", "false") == "false",
            "Manager-generated package.xml has an unexpected local package")
    node = packages[0]
    require(revision_xml(one(node, "revision")) == revision_parts(expected_revision),
            "Manager-generated package.xml revision differs")
    licenses = [item.attrib.get("ref") for item in children(node, "uses-license")]
    require(licenses == [expected_license], "Manager-generated package.xml license differs")
    require(dependencies_xml(node) == sorted((row["package"], revision_parts(row["minRevision"]))
                                           for row in expected_dependencies),
            "Manager-generated package.xml dependencies differ")
    return {"size": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "package": package, "revision": expected_revision, "license": licenses[0]}


def installed_mapping(package, archive_row):
    components = PurePosixPath(package["directory"])
    archive_root = package["archive"]["root"]
    member = PurePosixPath(archive_row["path"])
    require(member.parts[0] == archive_root, "Archive member root differs from selected package")
    tail = member.parts[1:]
    if not tail:
        require(member.as_posix() == archive_root, "Archive root entry differs")
        return components.as_posix()
    return (components / PurePosixPath(*tail)).as_posix()


def compare_archive_payload(package, plan, extracted_root, installed_root, original_reference):
    reference = directory_inventory(extracted_root / plan["root"])
    require(reference == original_reference, "Verified reference payload changed before comparison")
    installed = directory_inventory(installed_root)
    expected_files = {}
    expected_dirs = set()
    for row in plan["entries"]:
        mapped = PurePosixPath(installed_mapping(package, row)).relative_to(package["directory"]).as_posix()
        if row["directory"]:
            if mapped != ".":
                expected_dirs.add(mapped)
            installed_directory = installed_root if mapped == "." else installed_root / mapped
            reference_directory = extracted_root / row["path"]
            require(stat.S_IMODE(installed_directory.lstat().st_mode) == row["mode"]
                    == stat.S_IMODE(reference_directory.lstat().st_mode),
                    "Installed SDK directory mode differs from verified archive")
        else:
            expected_files[mapped] = row
    for relative in list(expected_files) + list(expected_dirs):
        parent = PurePosixPath(relative).parent
        while parent.as_posix() != ".":
            expected_dirs.add(parent.as_posix())
            parent = parent.parent
    ref_by_path = {row["path"]: row for row in reference["files"]}
    installed_by_path = {row["path"]: row for row in installed["files"]}
    reference_payload = {}
    for row in plan["entries"]:
        if row["directory"]:
            continue
        source_relative = row["path"].split("/", 1)[1]
        source_row = ref_by_path.get(source_relative)
        require(source_row is not None and source_row["size"] == row["size"]
                and source_row["mode"] == row["mode"], "Reference extraction mode/size differs from ZIP")
        destination_relative = PurePosixPath(installed_mapping(package, row)).relative_to(package["directory"]).as_posix()
        installed_row = installed_by_path.get(destination_relative)
        require(installed_row is not None and installed_row["size"] == row["size"]
                and installed_row["sha256"] == source_row["sha256"]
                and installed_row["mode"] == source_row["mode"],
                "Installed SDK payload bytes/mode differ from verified archive: " + package["directory"])
        reference_payload[destination_relative] = {"size": source_row["size"],
                                                  "sha256": source_row["sha256"],
                                                  "mode": source_row["mode"]}
    extra_generated = "package.xml"
    if extra_generated not in expected_files:
        require(extra_generated in installed_by_path, "Manager-generated package.xml is absent")
        expected_files[extra_generated] = None
    require(set(installed_by_path) == set(expected_files),
            "Installed SDK package contains missing/extra payload files")
    require(set(row["path"] for row in installed["directories"]) == expected_dirs,
            "Installed SDK package contains missing/extra directory structure")
    return {"archiveRoot": plan["root"], "referenceFiles": len(reference_payload),
            "installedFiles": len(installed["files"]), "installedDirectories": len(installed["directories"]),
            "generatedPackageXml": extra_generated not in {row["path"].split("/", 1)[1]
                                                            for row in plan["entries"] if not row["directory"]},
            "payload": reference_payload, "directories": installed["directories"], "inventory": installed}


def package_selection(recipe, profile):
    require(profile in ("api29-x64", "x64-16k"), "Unsupported acquisition profile")
    selected = recipe["profiles"][profile]
    packages = selected["install"]
    require(len(packages) == 4 and len(set(packages)) == 4 and selected["image"] in packages,
            "Selected profile package list differs")
    return selected, packages


def verify_packages_xml(path, selected_packages, recipe):
    raw = read_bytes(path, MAX_METADATA)
    root = parse_xml(raw)
    nodes = [node for node in root.iter() if local_name(node) == "localPackage"]
    records = {}
    for node in nodes:
        package = node.attrib.get("path")
        require(package not in records and package in selected_packages,
                "SDK packages.xml contains an unselected or duplicate package")
        revision = revision_xml(one(node, "revision"))
        expected = recipe["packages"][package]
        require(revision == revision_parts(expected["revision"]),
                "SDK packages.xml revision differs from selected package")
        records[package] = expected["revision"]
    require(set(records) == set(selected_packages), "SDK packages.xml omits a selected package")
    return {"path": path.name, **identity(path, MAX_METADATA), "packages": records}


def sdk_root_inventory(sdk_root, selected_packages, recipe, verified_components):
    root = Path(sdk_root)
    expected_components = {recipe["packages"][name]["directory"] for name in selected_packages}
    require(set(verified_components) == expected_components,
            "SDK root requires every verified closed component inventory")
    for component, expected in verified_components.items():
        require(directory_inventory(root / component) == expected,
                "Installed component changed before SDK root closure")
    expected_dirs = {"licenses"}
    for component in expected_components:
        path = PurePosixPath(component)
        while path.as_posix() != ".":
            expected_dirs.add(path.as_posix())
            path = path.parent
    actual_dirs, actual_files = set(), set()
    def walk_error(error):
        raise RuntimeError("Cannot enumerate complete SDK root") from error

    for folder, directories, files in os.walk(root, followlinks=False, onerror=walk_error):
        base = Path(folder)
        for name in directories:
            path = no_links(base / name)
            info = path.lstat()
            require(stat.S_ISDIR(info.st_mode), "SDK root contains a linked or special directory")
            relative = path.relative_to(root).as_posix()
            actual_dirs.add(relative)
        # Component contents have their own exact archive/manager inventory.
        # Prune only after inspecting each root; retain every outside entry.
        directories[:] = [name for name in directories
                          if (base / name).relative_to(root).as_posix() not in expected_components]
        for name in files:
            path = no_links(base / name)
            info = path.lstat()
            require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1,
                    "SDK root contains a linked or special file")
            actual_files.add(path.relative_to(root).as_posix())
    require(actual_dirs == expected_dirs,
            "SDK root contains missing or extra component directories")
    expected_files = {"packages.xml", "repositories.cfg", "licenses/android-sdk-license"}
    require(actual_files <= expected_files,
            "SDK root contains an unexpected file")
    require("licenses/android-sdk-license" in actual_files,
            "SDK root omits manager-generated package or license metadata")
    license_path = root / "licenses/android-sdk-license"
    license_bytes = read_bytes(license_path, MAX_METADATA)
    require(license_bytes and len(license_bytes) <= MAX_METADATA,
            "SDK manager license record is empty or excessive")
    return {"directories": sorted(actual_dirs), "files": sorted(actual_files),
            "licenseRecord": {"path": "licenses/android-sdk-license", **identity(license_path, MAX_METADATA)},
            "packages": (verify_packages_xml(root / "packages.xml", selected_packages, recipe)
                         if "packages.xml" in actual_files else None),
            "repositoriesCfg": (identity(root / "repositories.cfg", MAX_METADATA)
                                if "repositories.cfg" in actual_files else None)}


def java_identity(java_home, work, output, *, root=ROOT):
    java_home = no_links(Path(java_home).absolute()).resolve(strict=True)
    require(java_home.is_dir(), "Prepared Java home is not a directory")
    java = no_links(java_home / "bin/java").resolve(strict=True)
    info = java.lstat()
    require(stat.S_ISREG(info.st_mode) and os.access(java, os.X_OK),
            "Prepared Java executable is not a regular executable")
    before = directory_inventory(java_home, maximum_bytes=MAX_JAVA_BYTES, maximum_entries=MAX_JAVA_FILES)
    env = command_environment(work, root)
    env.update(JAVA_HOME=str(java_home), PATH=str(java_home / "bin") + os.pathsep + os.defpath)
    stdout, stderr, _, command = run_bounded([java, "-version"], cwd=root, environment=env,
                                             timeout=60, output=output, stage="java-version")
    require(not stdout and stderr.strip() and len(stderr) <= 16384,
            "Prepared Java version text is absent or unexpected")
    after = directory_inventory(java_home, maximum_bytes=MAX_JAVA_BYTES, maximum_entries=MAX_JAVA_FILES)
    require(before == after, "Prepared Java runtime changed while recording version")
    return {"home": str(java_home), "java": {"path": str(java), **identity(java, 4 * 1024**2)},
            "versionText": redact(stderr), "versionCommand": command,
            "inventory": before}


def sdk_manager_environment(work, sdk_root, java_home, *, root=ROOT):
    env = command_environment(work, root)
    env.update(JAVA_HOME=str(java_home),
               PATH=str(Path(java_home) / "bin") + os.pathsep + os.defpath,
               ANDROID_HOME=str(sdk_root), ANDROID_SDK_ROOT=str(sdk_root),
               ANDROID_USER_HOME=str(Path(work) / "android-user"),
               ANDROID_SDK_HOME=str(Path(work) / "android-user"),
               ANDROID_AVD_HOME=str(Path(work) / "avd-home"),
               JAVA_TOOL_OPTIONS="", _JAVA_OPTIONS="", GRADLE_OPTS="")
    return env


def controller_version_environment(work, sdk_root, *, root=ROOT):
    # Match android_toolchain_device.main before private AVD/adb additions.
    # Tool selection is absolute; do not prepend Java or sdkmanager to PATH.
    env = command_environment(work, root)
    env.update(ANDROID_HOME=str(sdk_root), ANDROID_SDK_ROOT=str(sdk_root))
    return env


def bind_sdk_snapshot(snapshot, verified_components, manager_metadata):
    """Reconcile one complete snapshot with already verified closed inputs."""
    files = {row["path"]: row for row in snapshot["files"]}
    directories = {row["path"]: row["mode"] for row in snapshot["directories"]}
    expected_files = set(manager_metadata["files"])
    expected_dirs = set(manager_metadata["directories"])
    for component, inventory in verified_components.items():
        require(directories.get(component) == inventory["rootMode"],
                "SDK baseline component root mode differs from verified inventory")
        for row in inventory["files"]:
            path = component + "/" + row["path"]
            expected_files.add(path)
            require(files.get(path) == {**row, "path": path},
                    "SDK baseline payload differs from verified inventory")
        for row in inventory["directories"]:
            path = component + "/" + row["path"]
            expected_dirs.add(path)
            require(directories.get(path) == row["mode"],
                    "SDK baseline directory mode differs from verified inventory")
    require(set(files) == expected_files and set(directories) == expected_dirs,
            "SDK baseline file/directory closure differs from verified inputs")
    for path, record in (("licenses/android-sdk-license", manager_metadata["licenseRecord"]),
                         ("packages.xml", manager_metadata["packages"]),
                         ("repositories.cfg", manager_metadata["repositoriesCfg"])):
        if record is not None:
            require(path in files and {key: files[path][key] for key in ("size", "sha256")}
                    == {key: record[key] for key in ("size", "sha256")},
                    "SDK baseline manager bookkeeping differs from verified identity")


def copy_metadata(source, output, name, budget):
    payload = read_bytes(source, MAX_METADATA)
    return save_bytes(output, name, payload, budget, MAX_METADATA)


def prepare(recipe, profile, java_home, sdk_root, work_root, output_dir, *, root=ROOT):
    require_hosted_runner()
    require(all(Path(value).is_absolute() for value in (root, recipe, java_home, sdk_root, work_root, output_dir)),
            "Preparation source and input/output roots must be explicit absolute paths")
    root = no_links(Path(root)).resolve(strict=True)
    recipe_path = no_links(Path(recipe))
    recipe_data = load_recipe(recipe_path, root=root)
    selected_profile, packages = package_selection(recipe_data, profile)
    sdk, work, output, java = fresh_paths(recipe_data, Path(sdk_root), Path(work_root),
                                           Path(output_dir), Path(java_home), root=root)
    source = capture_source(root, recipe_path)
    output.mkdir(mode=0o700)
    logs = output / "logs"
    budget = [0]
    report = {"schema": 1, "purpose": "prepare_only_sdk_observation_not_accepted_identity",
              "status": "incomplete", "profile": profile, "source": source,
              "runtimeExecuted": False, "abiSuiteExecuted": False,
              "identityAccepted": False, "deviceExecuted": False,
              "diagnosticExecution": False, "nextUidExecuted": False,
              "availability": False, "logs": [], "packages": {}, "failedStage": None}
    try:
        report["stage"] = "initialization"
        logs.mkdir(mode=0o700)
        sdk.mkdir(mode=0o700)
        work.mkdir(mode=0o700)
        (work / "archives").mkdir(mode=0o700)
        (work / "reference").mkdir(mode=0o700)
        report["stage"] = "java-identity"
        env = sdk_manager_environment(work, sdk, java, root=root)
        report["java"] = java_identity(java, work, logs, root=root)
        report["stage"] = "catalog-verification"
        catalog_records = {}
        selected_by_repository = {repository: [name for name in packages
                                                if recipe_data["packages"][name]["repository"] == repository]
                                  for repository in recipe_data["repositories"]}
        license_bytes = None
        for repository, names in selected_by_repository.items():
            require(names, "Selected profile has no packages in a frozen primary catalog")
            record = recipe_data["repositories"][repository]
            catalog_path = work / (repository + "-catalog.xml")
            downloaded = download(record, catalog_path, MAX_METADATA)
            catalog_records[repository] = {**downloaded,
                "evidence": copy_metadata(catalog_path, output, "sources/" + repository + "-catalog.xml", budget)}
            catalog = verify_catalog(catalog_path, repository, recipe_data, names, work)
            catalog_records[repository]["selected"] = catalog["packages"]
            catalog_records[repository]["licenses"] = catalog["licenses"]
            for package_name, package_record in catalog["packages"].items():
                selected_file = work / package_record["selectedElement"]["path"]
                package_record["selectedElement"]["evidence"] = copy_metadata(selected_file, output,
                    "sources/" + selected_file.name, budget)
            for license_name, license_record in catalog["licenses"].items():
                license_bytes = read_bytes(work / license_record["path"], MAX_METADATA)
                require(hashlib.sha256(license_bytes).hexdigest() == recipe_data["licenses"][license_name]["textSha256"],
                        "Selected license bytes differ from the frozen recipe")
                license_record["evidence"] = copy_metadata(work / license_record["path"], output,
                    "sources/" + repository + "-" + license_name + ".txt", budget)
        require(license_bytes is not None, "Selected primary catalogs did not supply the pinned SDK license")
        report["catalogs"] = catalog_records
        package_archive_records = {}
        plans = {}
        reference_roots = {}
        for name in packages:
            report["stage"] = "download-" + hashlib.sha256(name.encode()).hexdigest()[:12]
            package = recipe_data["packages"][name]
            archive_spec = package["archive"]
            archive_path = work / "archives" / (hashlib.sha256(name.encode()).hexdigest()[:16] + ".zip")
            fetched = download(archive_spec["url"], archive_path, MAX_ARCHIVE,
                               size=archive_spec["size"], sha1=archive_spec["sha1"],
                               published_sha256=archive_spec["publishedSha256"])
            plan = zip_plan(archive_path, archive_spec["root"])
            extraction = (work / "bootstrap" if name == recipe_data["materializer"]["package"]
                          else work / "reference" / hashlib.sha256(name.encode()).hexdigest()[:16])
            reference_inventory = extract_reference(archive_path, extraction, plan, fetched)
            original_reference = directory_inventory(extraction / plan["root"])
            require(original_reference["files"] == reference_inventory,
                    "Reference files changed immediately after extraction")
            archive_record = {"package": name, "revision": package["revision"],
                              "archive": fetched, "archivePlan": plan,
                              "referenceInventory": original_reference}
            plan_evidence = save_json(output, "sources/" + hashlib.sha256(name.encode()).hexdigest()[:16]
                                      + "-archive-plan.json", archive_record, budget)
            package_archive_records[name] = {"package": name, "revision": package["revision"],
                                             "archive": fetched, "archivePlan": plan_evidence}
            plans[name] = (plan, extraction, fetched)
            reference_roots[name] = original_reference
        report["archives"] = package_archive_records
        report["stage"] = "bootstrap-verification"
        bootstrap_package = recipe_data["materializer"]["package"]
        bootstrap_plan, bootstrap_reference, bootstrap_archive = plans[bootstrap_package]
        bootstrap_relative = relative_path(recipe_data["materializer"]["bootstrapExecutable"])
        bootstrap = work / bootstrap_relative
        bootstrap_info = bootstrap.lstat()
        require(stat.S_ISREG(bootstrap_info.st_mode) and os.access(bootstrap, os.X_OK),
                "Verified command-line tools archive lacks its executable bootstrap manager")
        bootstrap_identity = {"path": str(bootstrap), **identity(bootstrap, MAX_LOG)}
        require(directory_inventory(bootstrap_reference / bootstrap_plan["root"]) == reference_roots[bootstrap_package],
                "Verified bootstrap distribution changed before execution")
        manager_version = run_bounded([bootstrap, "--version"], cwd=root, environment=env,
                                      timeout=60, output=logs, stage="bootstrap-sdkmanager-version")
        require(directory_inventory(bootstrap_reference / bootstrap_plan["root"]) == reference_roots[bootstrap_package],
                "Verified bootstrap distribution changed during version capture")
        report["bootstrapManager"] = {"executable": bootstrap_identity,
                                      "distributionInventory": package_archive_records[bootstrap_package]["archivePlan"],
                                      "versionText": redact(manager_version[0] + manager_version[1]),
                                      "command": manager_version[3]}
        install_args = [bootstrap, *recipe_data["materializer"]["arguments"], *selected_profile["install"]]
        report["stage"] = "sdkmanager-install"
        require(directory_inventory(bootstrap_reference / bootstrap_plan["root"]) == reference_roots[bootstrap_package],
                "Verified bootstrap distribution changed before SDK installation")
        install_stdout, install_stderr, interaction, install_command = run_bounded(
            install_args, cwd=root, environment=env, timeout=3600, output=logs,
            stage="sdkmanager-install", maximum=MAX_LOG, license_text=license_bytes,
            license_hash=recipe_data["licenses"]["android-sdk-license"]["textSha256"])
        require(directory_inventory(bootstrap_reference / bootstrap_plan["root"]) == reference_roots[bootstrap_package],
                "Verified bootstrap distribution changed during SDK installation")
        interaction_record = save_bytes(output, "license-interaction.txt", interaction, budget, 4096)
        install_output = {"stdout": save_bytes(output, "logs/sdkmanager-install.stdout",
                                               redact(install_stdout).encode("utf-8"), budget, MAX_LOG),
                          "stderr": save_bytes(output, "logs/sdkmanager-install.stderr",
                                               redact(install_stderr).encode("utf-8"), budget, MAX_LOG)}
        report["sdkmanagerInstall"] = {"command": install_command, "output": install_output,
                                       "licenseInteraction": interaction_record}
        installed_manager = sdk / relative_path(recipe_data["materializer"]["installedExecutable"])
        installed_info = installed_manager.lstat()
        require(stat.S_ISREG(installed_info.st_mode) and os.access(installed_manager, os.X_OK),
                "Installed official sdkmanager is missing or not executable")
        installed_manager_identity = {"path": str(installed_manager), **identity(installed_manager, MAX_LOG)}
        require(installed_manager_identity["sha256"] == bootstrap_identity["sha256"],
                "Installed sdkmanager differs from the verified bootstrap executable")
        selected_set = set(packages)
        installed_records, verified_components = {}, {}
        report["stage"] = "installed-payload-verification"
        for name in packages:
            package = recipe_data["packages"][name]
            component = sdk / relative_path(package["directory"])
            package_xml = component / "package.xml"
            property_path = component / "source.properties"
            package_node = one(xml_input(package_xml), "localPackage")
            require(revision_xml(one(package_node, "revision")) == revision_parts(package["revision"]),
                    "Installed manager metadata package/revision differs: " + name)
            package_xml_record = verify_installed_package_xml(package_xml, name,
                package["revision"], package["license"], package["dependencies"])
            source_properties_raw = read_bytes(property_path, 65536)
            source_properties = source_properties_raw.decode("utf-8", errors="strict")
            revisions = re.findall(r"(?m)^Pkg\.Revision\s*=\s*([^\r\n]+)", source_properties)
            require(len(revisions) == 1 and revisions[0].strip() == package["revision"],
                    "Installed source.properties final revision differs: " + name)
            plan, extracted, _ = plans[name]
            payload = compare_archive_payload(package, plan, extracted, component, reference_roots[name])
            package_files = payload.pop("inventory")
            verified_components[package["directory"]] = package_files
            inventory_record = save_json(output, "inventories/" + hashlib.sha256(name.encode()).hexdigest()[:16]
                                         + "-component.json", package_files, budget)
            directory_record = save_json(output, "inventories/" + hashlib.sha256(name.encode()).hexdigest()[:16]
                                         + "-directories.json", payload["directories"], budget)
            properties_record = save_bytes(output, "sources/" + hashlib.sha256(name.encode()).hexdigest()[:16]
                                           + "-source.properties", source_properties_raw, budget, 65536)
            package_xml_evidence = copy_metadata(package_xml, output,
                "manager/" + hashlib.sha256(name.encode()).hexdigest()[:16] + "-package.xml", budget)
            require(package_xml_record["package"] == name and package_xml_record["license"] == package["license"],
                    "Installed package identity differs")
            installed_records[name] = {"directory": package["directory"], "revision": package["revision"],
                "packageXml": {**package_xml_record, "evidence": package_xml_evidence},
                "sourcePropertiesText": source_properties, "sourceProperties": properties_record,
                "archivePayload": payload, "inventory": inventory_record,
                "directories": directory_record}
        report["packages"] = installed_records
        report["stage"] = "sdk-root-closure"
        before_commands = directory_inventory(sdk)
        sdk_manager_metadata = sdk_root_inventory(sdk, selected_set, recipe_data, verified_components)
        bind_sdk_snapshot(before_commands, verified_components, sdk_manager_metadata)
        require(directory_inventory(sdk) == before_commands,
                "Installed SDK changed after verified root closure")
        licenses_root = sdk / "licenses"
        license_inventory = directory_inventory(licenses_root)
        license_evidence = save_json(output, "manager/license-inventory.json", license_inventory, budget)
        package_inventory_evidence = save_json(output, "manager/sdk-root-inventory.json",
                                               sdk_manager_metadata, budget)
        report["managerMetadata"] = {**sdk_manager_metadata,
                                     "licenseInventory": license_evidence,
                                     "rootInventory": package_inventory_evidence,
                                     "installedSdkmanager": installed_manager_identity}
        report["stage"] = "installed-version-observation"
        report["preVersionSdkInventory"] = save_json(output, "inventories/sdk-before-versions.json",
                                                     before_commands, budget)
        version_env = controller_version_environment(work, sdk, root=root)
        report["versionEnvironment"] = {"kind": "controller_pre_avd", "values": version_env}

        def unchanged_version_inputs():
            require(directory_inventory(sdk) == before_commands,
                    "Installed SDK differs from the verified pre-version baseline")
            require(capture_source(root, recipe_path) == source,
                    "Committed acquisition source changed around version observation")

        unchanged_version_inputs()
        version_records = {}
        for package_name, tool_name, args in (("emulator", "emulator", ("-version",)),
                                               ("platform-tools", "adb", ("version",))):
            package = recipe_data["packages"][package_name]
            executable_path = sdk / relative_path(package["directory"]) / tool_name
            info = executable_path.lstat()
            require(stat.S_ISREG(info.st_mode) and os.access(executable_path, os.X_OK),
                    "Installed SDK identity executable is absent or nonexecutable: " + tool_name)
            repeats, raw_version_outputs = [], []
            for repeat in ("first", "second"):
                unchanged_version_inputs()
                stdout, stderr, _, command = run_bounded([executable_path, *args], cwd=root,
                    environment=version_env, timeout=60, output=logs,
                    stage=tool_name + "-version-" + repeat)
                unchanged_version_inputs()
                text = stdout + stderr
                require(text and len(text.encode("utf-8")) <= 16384,
                        "Installed SDK version text is empty or excessive: " + tool_name)
                require(redact(stdout) == stdout and redact(stderr) == stderr and redact(text) == text,
                        "Controller version text requires diagnostic redaction; exact observation refused")
                raw_version_outputs.append((stdout, stderr))
                repeats.append({"text": text, "command": command,
                                "textIdentity": {"size": len(text.encode("utf-8")),
                                                 "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest()},
                                "stdoutEvidence": save_bytes(output, "versions/" + tool_name + "-" + repeat + ".stdout",
                                                             stdout.encode("utf-8"), budget, MAX_LOG),
                                "stderrEvidence": save_bytes(output, "versions/" + tool_name + "-" + repeat + ".stderr",
                                                             stderr.encode("utf-8"), budget, MAX_LOG)})
            require(raw_version_outputs[0] == raw_version_outputs[1],
                    "Installed SDK tool version text differs between repeats: " + tool_name)
            version_records[tool_name] = {"text": repeats[0]["text"], "repeats": repeats}
            require(directory_inventory(sdk) == before_commands,
                    "Installed SDK bytes/inventory changed during tool identity capture")
        report["versionText"] = version_records
        report["stage"] = "final-immutability"
        report["finalSdkInventory"] = save_json(output, "inventories/sdk-final.json", before_commands, budget)
        require(directory_inventory(sdk) == before_commands,
                "Installed SDK changed after final complete inventory")
        require(capture_source(root, recipe_path) == source,
                "Committed acquisition source changed during preparation")
        require(directory_inventory(java, maximum_bytes=MAX_JAVA_BYTES,
                                    maximum_entries=MAX_JAVA_FILES) == report["java"]["inventory"],
                "Prepared Java runtime changed during SDK installation")
        for name in packages:
            archive_path = work / "archives" / (hashlib.sha256(name.encode()).hexdigest()[:16] + ".zip")
            require(identity(archive_path, MAX_ARCHIVE) == archive_identity(package_archive_records[name]["archive"]),
                    "Selected primary archive changed during preparation: " + name)
            plan, extraction, _ = plans[name]
            require(directory_inventory(extraction / plan["root"]) == reference_roots[name],
                    "Verified archive reference changed during preparation: " + name)
        report["status"] = "prepared_observation_only"
        report["completedStage"] = "sdk-materialized-and-verified"
    except BaseException as error:
        report["failedStage"] = report.get("stage", "initialization")
        report["error"] = redact(str(error))[-4096:]
        raise
    finally:
        finalization_error = None
        preparation_failed = report["failedStage"] is not None
        if "bootstrap_package" in locals():
            try:
                report["bootstrapUnchangedAtFinalization"] = (
                    directory_inventory(bootstrap_reference / bootstrap_plan["root"])
                    == reference_roots[bootstrap_package])
                require(report["bootstrapUnchangedAtFinalization"],
                        "Verified bootstrap reference changed during finalization")
            except Exception as error:
                finalization_error = error
                report["bootstrapUnchangedAtFinalization"] = False
                report["status"] = "incomplete"
                report.pop("completedStage", None)
                diagnostic = redact(str(error))[-4096:]
                if preparation_failed:
                    # Keep the original exception/stage as the primary failure.
                    report["bootstrapFinalizationError"] = diagnostic
                else:
                    report["failedStage"] = "bootstrap-finalization"
                    report["error"] = diagnostic
        report["logs"] = [path.name for path in sorted(logs.iterdir())] if logs.is_dir() else []
        write_json(output / REPORT, report)
        if finalization_error is not None and not preparation_failed:
            raise RuntimeError("Bootstrap finalization failed: " + report["error"]) from finalization_error
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    stages = parser.add_subparsers(dest="stage", required=True)
    prepare_parser = stages.add_parser("prepare", help="materialize selected SDK only; no VM or device execution")
    prepare_parser.add_argument("--recipe", required=True, type=Path)
    prepare_parser.add_argument("--profile", required=True, choices=("api29-x64", "x64-16k"))
    prepare_parser.add_argument("--java-home", required=True, type=Path)
    prepare_parser.add_argument("--sdk-root", required=True, type=Path)
    prepare_parser.add_argument("--work-root", required=True, type=Path)
    prepare_parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args(argv)
    prepare(args.recipe, args.profile, args.java_home, args.sdk_root,
            args.work_root, args.output_dir)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (RuntimeError, ValueError, OSError, zipfile.BadZipFile, ET.ParseError) as failure:
        print("Android SDK preparation failed: " + redact(str(failure))[-4096:], file=sys.stderr)
        raise SystemExit(1)
