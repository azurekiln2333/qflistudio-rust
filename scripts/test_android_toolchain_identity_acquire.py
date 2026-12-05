"""Hosted-only acquisition regressions; no network, SDK install or device proof.

Fixture archives/manager metadata are synthetic test inputs, never production
metadata. The module guard runs before any temporary files, mocks or subprocesses.
"""

import copy
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import stat
import sys
import tempfile
import unittest
from unittest import mock
import xml.etree.ElementTree as ET
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import android_toolchain_identity_acquire as acquire

acquire.require_hosted_runner()


EMULATOR_URL = "https://dl.google.com/android/repository/emulator-linux_x64-16970787.zip"
EMULATOR_SIZE = 350068887
EMULATOR_SHA1 = "5f7314368fc6c05c937f6991bb4106214dc389e7"
EMULATOR_SHA256 = "a4405349d8a9c52136ab7861e5331dc40e85574bd91cb8889a298a2ff4c52e26"
LICENSE_TEXT = b"frozen catalog license text"
LICENSE_PROMPT = b"Accept? (y/N):"


def temporary_root(path):
    """Resolve hosted temporary roots before applying no-link input checks."""
    return Path(path).resolve()


def license_presentation(terms=LICENSE_TEXT, *, header=b"License android-sdk-license:"):
    return header + b"\n-------\n" + terms + b"\n-------\n" + LICENSE_PROMPT


def emulator_catalog(host_arch, *, url=EMULATOR_URL, size=EMULATOR_SIZE,
                     sha1=EMULATOR_SHA1):
    return ET.fromstring(
        "<repository>"
        "<license id=\"android-sdk-license\">" + LICENSE_TEXT.decode("ascii") + "</license>"
        "<remotePackage path=\"emulator\">"
        "<channelRef ref=\"channel-0\"/>"
        "<revision><major>37</major><minor>3</minor><micro>10</micro></revision>"
        "<uses-license ref=\"android-sdk-license\"/>"
        "<dependencies/>"
        "<archives><archive>"
        "<host-os>linux</host-os>"
        "<host-arch>" + host_arch + "</host-arch>"
        "<complete><size>" + str(size) + "</size>"
        "<checksum type=\"sha1\">" + sha1 + "</checksum>"
        "<url>" + url + "</url></complete>"
        "</archive></archives></remotePackage></repository>")


def recipe():
    return {
        "repositories": {"sdk": "https://dl.google.com/android/repository/repository2-3.xml"},
        "licenses": {"android-sdk-license": {
            "repositories": ["sdk"],
            "textSha256": hashlib.sha256(LICENSE_TEXT).hexdigest(),
        }},
        "packages": {"emulator": {
            "repository": "sdk", "revision": "37.3.10", "license": "android-sdk-license",
            "dependencies": [],
            "archive": {"url": EMULATOR_URL, "size": EMULATOR_SIZE,
                        "sha1": EMULATOR_SHA1, "publishedSha256": EMULATOR_SHA256,
                        "root": "emulator"},
        }},
    }


class CatalogHostArchitectureTests(unittest.TestCase):
    def verify(self, root, *, host_arch="x64", url=EMULATOR_URL,
               size=EMULATOR_SIZE, sha1=EMULATOR_SHA1):
        catalog_path = root / "repository2-3.xml"
        catalog_path.write_bytes(ET.tostring(
            emulator_catalog(host_arch, url=url, size=size, sha1=sha1), encoding="utf-8"))
        return acquire.verify_catalog(
            catalog_path, "sdk", recipe(), ["emulator"], root)

    def test_stable_emulator_catalog_uses_x64_and_keeps_exact_pinned_identity(self):
        with tempfile.TemporaryDirectory() as temporary:
            result = self.verify(temporary_root(temporary))
        self.assertEqual(acquire.EXPECTED_HOST_ARCH["emulator"], "x64")
        self.assertEqual(result["packages"]["emulator"]["archive"], {
            "url": EMULATOR_URL, "size": EMULATOR_SIZE, "sha1": EMULATOR_SHA1,
        })

    def test_emulator_host_tag_is_not_x86_64_alias(self):
        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaisesRegex(RuntimeError, "host-arch"):
                self.verify(temporary_root(temporary), host_arch="x86_64")

    def test_missing_host_arch_tag_fails_closed(self):
        catalog = emulator_catalog("x64")
        archive_node = catalog.find("./remotePackage/archives/archive")
        archive_node.remove(archive_node.find("host-arch"))
        with tempfile.TemporaryDirectory() as temporary:
            root = temporary_root(temporary)
            catalog_path = root / "repository2-3.xml"
            catalog_path.write_bytes(ET.tostring(catalog, encoding="utf-8"))
            with self.assertRaisesRegex(RuntimeError, "host-arch"):
                acquire.verify_catalog(catalog_path, "sdk", recipe(), ["emulator"], root)

    def test_host_arch_tag_cannot_substitute_for_pinned_archive_tuple(self):
        changed = (
            {"url": "https://dl.google.com/android/repository/emulator-linux_x64-other.zip"},
            {"size": EMULATOR_SIZE + 1},
            {"sha1": "0" * 40},
        )
        for mutation in changed:
            with self.subTest(mutation=mutation), tempfile.TemporaryDirectory() as temporary:
                with self.assertRaisesRegex(RuntimeError, "(?i)exact catalog archive"):
                    self.verify(temporary_root(temporary), **mutation)

    def test_image_abi_is_not_an_archive_host_architecture_tag(self):
        self.assertEqual(acquire.EXPECTED_HOST_ARCH, {
            "cmdline-tools;24.0": None,
            "emulator": "x64",
            "platform-tools": None,
            "system-images;android-29;google_apis;x86_64": None,
            "system-images;android-35;google_apis_ps16k;x86_64": None,
        })


# Recovery additions follow; preserve the original catalog regression vectors.


def zip_bytes(rows):
    """Rows: (name, payload, POSIX mode); generate test bytes only on a runner."""
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w") as archive:
        for name, payload, mode in rows:
            info = zipfile.ZipInfo(name)
            info.create_system = 3
            info.external_attr = mode << 16
            archive.writestr(info, payload)
    return output.getvalue()


def local_package(name, revision, *, license_name="android-sdk-license", dependencies=(), obsolete=False):
    node = ET.Element("localPackage", {"path": name, "obsolete": "false"})
    if obsolete:
        node.set("obsolete", "true")
    version = ET.SubElement(node, "revision")
    for tag, value in zip(("major", "minor", "micro"), revision.split(".")):
        ET.SubElement(version, tag).text = value
    ET.SubElement(node, "uses-license", {"ref": license_name})
    if dependencies:
        container = ET.SubElement(node, "dependencies")
        for row in dependencies:
            item = ET.SubElement(container, "dependency", {"path": row["package"]})
            minimum = ET.SubElement(item, "min-revision")
            for tag, value in zip(("major", "minor", "micro"), row["minRevision"].split(".")):
                ET.SubElement(minimum, tag).text = value
    return node


def package_xml(name, revision, **kwargs):
    root = ET.Element("repository")
    root.append(local_package(name, revision, **kwargs))
    return ET.tostring(root, encoding="utf-8")


class StrictCatalogTests(unittest.TestCase):
    def check(self, catalog):
        with tempfile.TemporaryDirectory() as temporary:
            root = temporary_root(temporary)
            path = root / "catalog.xml"
            path.write_bytes(ET.tostring(catalog))
            return acquire.verify_catalog(path, "sdk", recipe(), ["emulator"], root)

    def test_host_field_presence_is_closed_per_package(self):
        for package, expected in acquire.EXPECTED_HOST_ARCH.items():
            catalog = emulator_catalog("x64")
            archive = catalog.find("./remotePackage/archives/archive")
            if package != "emulator":
                archive.remove(archive.find("host-arch"))
            if package.startswith("system-images;"):
                archive.remove(archive.find("host-os"))
            with self.subTest(package=package):
                acquire.selected_archive(catalog.find("./remotePackage/archives"),
                    recipe()["repositories"]["sdk"], package, recipe()["packages"]["emulator"]["archive"])
                if expected is None:
                    ET.SubElement(archive, "host-arch").text = "x86_64"
                else:
                    ET.SubElement(archive, "host-bits").text = "64"
                with self.assertRaisesRegex(RuntimeError, "host-(arch|bits)"):
                    acquire.selected_archive(catalog.find("./remotePackage/archives"),
                        recipe()["repositories"]["sdk"], package, recipe()["packages"]["emulator"]["archive"])

    def test_images_reject_invented_host_os_and_all_packages_reject_host_bits(self):
        for package in acquire.EXPECTED_HOST_ARCH:
            catalog = emulator_catalog("x64")
            archive = catalog.find("./remotePackage/archives/archive")
            if acquire.EXPECTED_HOST_ARCH[package] is None:
                archive.remove(archive.find("host-arch"))
            if acquire.EXPECTED_HOST_OS[package] is None:
                archive.remove(archive.find("host-os"))
            for field in (("host-os",) if package.startswith("system-images;") else ()) + ("host-bits",):
                node = ET.SubElement(archive, field)
                node.text = "linux" if field == "host-os" else "64"
                with self.subTest(package=package, field=field), self.assertRaisesRegex(RuntimeError, "host"):
                    acquire.selected_archive(catalog.find("./remotePackage/archives"),
                        recipe()["repositories"]["sdk"], package, recipe()["packages"]["emulator"]["archive"])
                archive.remove(node)

    def test_revision_dependency_license_channel_and_duplicate_drift(self):
        for mutation in ("revision", "dependency", "license-ref", "license-text", "channel", "duplicate", "host-os", "duplicate-archive"):
            catalog = emulator_catalog("x64")
            package = catalog.find("remotePackage")
            if mutation == "revision":
                package.find("revision/micro").text = "11"
            elif mutation == "dependency":
                dependency = ET.SubElement(package.find("dependencies"), "dependency", {"path": "extra"})
                ET.SubElement(ET.SubElement(dependency, "min-revision"), "major").text = "1"
            elif mutation == "license-ref":
                package.find("uses-license").set("ref", "other-license")
            elif mutation == "license-text":
                catalog.find("license").text += " changed"
            elif mutation == "channel":
                package.find("channelRef").set("ref", "channel-1")
            elif mutation == "duplicate":
                catalog.append(copy.deepcopy(package))
            elif mutation == "host-os":
                package.find("archives/archive/host-os").text = "windows"
            else:
                package.find("archives").append(copy.deepcopy(package.find("archives/archive")))
            with self.subTest(mutation=mutation), self.assertRaises(RuntimeError):
                self.check(catalog)

    def test_xml_entities_and_duplicate_revision_fields_are_refused(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = temporary_root(temporary) / "catalog.xml"
            path.write_bytes(b'<!DOCTYPE repository [<!ENTITY x "license">]><repository/>')
            with self.assertRaisesRegex(RuntimeError, "entity/doctype"):
                acquire.xml_input(path)
        with self.assertRaisesRegex(RuntimeError, "revision"):
            acquire.revision_xml(ET.fromstring("<revision><major>1</major><major>1</major></revision>"))


class XmlDeclarationRefusalTests(unittest.TestCase):
    def readers(self, path):
        return (
            ("catalog", lambda: acquire.xml_input(path)),
            ("component", lambda: acquire.verify_installed_package_xml(
                path, "emulator", "37.3.10", "android-sdk-license")),
            ("root-packages", lambda: acquire.verify_packages_xml(path, ["emulator"], recipe())),
        )

    def test_encoded_dtd_and_entity_declarations_fail_before_tree_parsing(self):
        encodings = (("utf-8", "UTF-8"), ("utf-16", "UTF-16"),
                     ("utf-16-le", "UTF-16"), ("utf-16-be", "UTF-16"),
                     ("utf-32-le", "UTF-32"), ("utf-32-be", "UTF-32"),
                     ("iso-8859-1", "ISO-8859-1"), ("cp1252", "windows-1252"))
        declarations = ('<!DOCTYPE repository [<!ENTITY injected "emulator">]>',
                        '<!DOCTYPE repository SYSTEM "file:///unavailable-external.dtd">')
        with tempfile.TemporaryDirectory() as temporary:
            path = temporary_root(temporary) / "metadata.xml"
            for codec, declared in encodings:
                for declaration in declarations:
                    text = ('<?xml version="1.0" encoding="' + declared + '"?>' + declaration
                            + '<repository><value>caf\u00e9</value></repository>')
                    path.write_bytes(text.encode(codec))
                    for reader, invoke in self.readers(path):
                        with self.subTest(codec=codec, declaration=declaration, reader=reader), \
                                mock.patch.object(acquire.ET, "fromstring") as tree_parser:
                            with self.assertRaises(RuntimeError):
                                invoke()
                            tree_parser.assert_not_called()

    def test_standalone_entity_and_unknown_encoding_fail_before_tree_parsing(self):
        vectors = (b'<!ENTITY injected "emulator"><repository/>',
                   b'<?xml version="1.0" encoding="not-an-xml-encoding"?><repository/>')
        with tempfile.TemporaryDirectory() as temporary:
            path = temporary_root(temporary) / "metadata.xml"
            for raw in vectors:
                path.write_bytes(raw)
                for reader, invoke in self.readers(path):
                    with self.subTest(raw=raw, reader=reader), \
                            mock.patch.object(acquire.ET, "fromstring") as tree_parser:
                        with self.assertRaises(RuntimeError):
                            invoke()
                        tree_parser.assert_not_called()

    def test_safe_utf8_utf16_and_declared_single_byte_metadata_remain_readable(self):
        plain = package_xml("emulator", "37.3.10").decode("utf-8")
        for codec, declared in (("utf-8", "UTF-8"), ("utf-16", "UTF-16"),
                                ("utf-16-le", "UTF-16"), ("utf-16-be", "UTF-16"),
                                ("iso-8859-1", "ISO-8859-1")):
            with self.subTest(codec=codec), tempfile.TemporaryDirectory() as temporary:
                path = temporary_root(temporary) / "metadata.xml"
                text = '<?xml version="1.0" encoding="' + declared + '"?>' + plain
                path.write_bytes(text.encode(codec))
                self.assertEqual(acquire.xml_input(path).tag, "repository")
                self.assertEqual(acquire.verify_installed_package_xml(path, "emulator", "37.3.10",
                                 "android-sdk-license")["package"], "emulator")
                self.assertEqual(acquire.verify_packages_xml(path, ["emulator"], recipe())["packages"],
                                 {"emulator": "37.3.10"})


@unittest.skipUnless(sys.platform == "linux", "POSIX mode/link and runner path contract")
class PathAndZipTests(unittest.TestCase):
    def test_frozen_recipe_bytes_and_source_location(self):
        acquire.load_recipe(acquire.ROOT / acquire.RECIPE)
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            target = root / acquire.RECIPE
            target.parent.mkdir(parents=True)
            target.write_bytes((acquire.ROOT / acquire.RECIPE).read_bytes())
            acquire.load_recipe(target, root=root)
            with self.assertRaisesRegex(RuntimeError, "committed source path"):
                acquire.load_recipe(target, root=acquire.ROOT)
            target.write_bytes(target.read_bytes() + b"\n")
            with self.assertRaisesRegex(RuntimeError, "frozen source selection"):
                acquire.load_recipe(target, root=root)

    def test_fresh_paths_confine_all_three_outputs_and_protect_inputs(self):
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            repo, java = base / "source", base / "java"
            repo.mkdir()
            java.mkdir()
            sdk, work, output = base / "sdk", base / "work", base / "output"
            spec = {"sdkRoot": str(sdk)}
            with mock.patch.dict(os.environ, {"RUNNER_TEMP": str(base)}):
                self.assertEqual(acquire.fresh_paths(spec, sdk, work, output, java, root=repo),
                                 (sdk, work, output, java))
                invalid = ((sdk, sdk, output), (sdk, sdk / "nested", output),
                           (sdk, repo / "owned", output), (sdk, java / "owned", output),
                           (sdk, base, output), (sdk, base.parent / "escaped", output))
                for roots in invalid:
                    with self.subTest(roots=roots), self.assertRaises((RuntimeError, ValueError)):
                        acquire.fresh_paths(spec, *roots, java, root=repo)
                work.mkdir()
                (work / "sentinel").write_bytes(b"preserve")
                with self.assertRaises(RuntimeError):
                    acquire.fresh_paths(spec, sdk, work, output, java, root=repo)
                self.assertEqual((work / "sentinel").read_bytes(), b"preserve")
                alias = base / "alias"
                alias.symlink_to(java, target_is_directory=True)
                with self.assertRaises(RuntimeError):
                    acquire.fresh_paths(spec, sdk, alias / "child", output, java, root=repo)

    def test_relative_paths_and_urls_do_not_normalize_unsafe_inputs(self):
        for value in ("", "/absolute", "../escape", "root/../escape", "root//file", "root/./file",
                      "root\\file", "C:/file", "root/with space", "root/zero\x00tail"):
            with self.subTest(path=value), self.assertRaises(RuntimeError):
                acquire.relative_path(value)
        for url in ("http://dl.google.com/android/repository/a.zip",
                    "https://dl.google.com.evil/android/repository/a.zip",
                    "https://dl.google.com/android/repository/../a.zip",
                    "https://dl.google.com/android/repository/%2e%2e/a.zip",
                    "https://dl.google.com/android/repository/a.zip?mirror=x"):
            with self.subTest(url=url), self.assertRaises(RuntimeError):
                acquire.exact_url(url)

    def test_original_zip_spelling_precedes_normalized_filename_checks(self):
        nul = zipfile.ZipInfo("root/file\x00hidden")
        self.assertNotEqual(nul.orig_filename, nul.filename)
        for info in (nul, zipfile.ZipInfo("root\\file"), zipfile.ZipInfo("root\\\\file")):
            with self.subTest(original=info.orig_filename), self.assertRaisesRegex(RuntimeError, "original"):
                acquire.validated_zip_member_name(info)
        # Patch both actual ZIP filename records, not only a fabricated ZipInfo.
        raw = zip_bytes([("root/fileXtail", b"data", stat.S_IFREG | 0o644)])
        raw = raw.replace(b"root/fileXtail", b"root/file\x00tail")
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "nul.zip"
            path.write_bytes(raw)
            with self.assertRaisesRegex(RuntimeError, "original"):
                acquire.zip_plan(path, "root")

    def test_strict_zip_member_and_inventory_rejections(self):
        normal = ("root/file", b"payload", stat.S_IFREG | 0o644)
        vectors = {
            "traversal": [("root/../escape", b"x", stat.S_IFREG | 0o644)],
            "absolute": [("/root/file", b"x", stat.S_IFREG | 0o644)],
            "drive": [("C:/file", b"x", stat.S_IFREG | 0o644)],
            "backslash": [("root\\file", b"x", stat.S_IFREG | 0o644)],
            "wrong-root": [("other/file", b"x", stat.S_IFREG | 0o644)],
            "duplicate": [normal, normal],
            "case": [normal, ("root/FILE", b"x", stat.S_IFREG | 0o644)],
            "prefix": [normal, ("root/file/child", b"x", stat.S_IFREG | 0o644)],
            "case-prefix": [normal, ("root/FILE/child", b"x", stat.S_IFREG | 0o644)],
            "implicit-case-dir": [("root/Dir/a", b"x", stat.S_IFREG | 0o644),
                                  ("root/dir/b", b"x", stat.S_IFREG | 0o644)],
            "link": [("root/link", b"file", stat.S_IFLNK | 0o777)],
            "special": [("root/fifo", b"", stat.S_IFIFO | 0o644)],
            "setuid": [("root/file", b"x", stat.S_IFREG | 0o4755)],
            "missing-mode": [("root/file", b"x", stat.S_IFREG)],
            "type-less-mode": [("root/file", b"x", 0o644)],
            "directory-bytes": [("root/", b"x", stat.S_IFDIR | 0o755)],
        }
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "input.zip"
            for name, rows in vectors.items():
                path.write_bytes(zip_bytes(rows))
                with self.subTest(vector=name), self.assertRaises(RuntimeError):
                    acquire.zip_plan(path, "root")
            path.write_bytes(zip_bytes([normal]))
            with mock.patch.object(acquire, "MAX_MEMBER", 1), self.assertRaises(RuntimeError):
                acquire.zip_plan(path, "root")
            with mock.patch.object(acquire, "MAX_MEMBERS", 0), self.assertRaises(RuntimeError):
                acquire.zip_plan(path, "root")
            # Set encrypted bits in both the local and central headers.
            encrypted = bytearray(path.read_bytes())
            central = encrypted.index(b"PK\x01\x02")
            encrypted[6] |= 1
            encrypted[central + 8] |= 1
            path.write_bytes(encrypted)
            with self.assertRaisesRegex(RuntimeError, "encryption/compression"):
                acquire.zip_plan(path, "root")

    def test_unsupported_zip_creator_and_compression_fail_closed(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "input.zip"
            original = zip_bytes([("root/file", b"payload", stat.S_IFREG | 0o644)])
            for mutation in ("creator", "compression"):
                raw = bytearray(original)
                central = raw.index(b"PK\x01\x02")
                if mutation == "creator":
                    raw[central + 5] = 0
                else:
                    raw[8:10] = (99).to_bytes(2, "little")
                    raw[central + 10:central + 12] = (99).to_bytes(2, "little")
                path.write_bytes(raw)
                with self.subTest(mutation=mutation), self.assertRaises(RuntimeError):
                    acquire.zip_plan(path, "root")

    def test_rich_download_identity_is_projected_without_losing_provenance(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            archive = root / "input.zip"
            archive.write_bytes(zip_bytes([("root/file", b"payload", stat.S_IFREG | 0o755)]))
            record = {**acquire.identity(archive), "url": EMULATOR_URL, "sha1": "a" * 40,
                      "sha256Origin": "hosted_derived_not_publisher_digest"}
            plan = acquire.zip_plan(archive, "root")
            rows = acquire.extract_reference(archive, root / "reference", plan, record)
            self.assertEqual(rows[0]["sha256"], hashlib.sha256(b"payload").hexdigest())
            self.assertEqual(rows[0]["mode"], 0o755)
            archive.write_bytes(archive.read_bytes() + b"changed")
            with self.assertRaisesRegex(RuntimeError, "changed before extraction"):
                acquire.extract_reference(archive, root / "second", plan, record)

    def test_directory_inventory_rejects_links_hardlinks_and_special_files(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "file").write_bytes(b"data")
            (root / "alias").symlink_to(root / "file")
            with self.assertRaises(RuntimeError):
                acquire.directory_inventory(root)
            (root / "alias").unlink()
            os.link(root / "file", root / "hardlink")
            with self.assertRaises(RuntimeError):
                acquire.directory_inventory(root)
            (root / "hardlink").unlink()
            os.mkfifo(root / "fifo")
            with self.assertRaises(RuntimeError):
                acquire.directory_inventory(root)


@unittest.skipUnless(sys.platform == "linux", "POSIX SDK payload contract")
class InstalledPayloadTests(unittest.TestCase):
    def fixture(self, root, *, archived_metadata=False):
        package = {"directory": "cmdline-tools/24.0", "archive": {"root": "cmdline-tools"}}
        rows = [("cmdline-tools/bin/", b"", stat.S_IFDIR | 0o755),
                ("cmdline-tools/bin/sdkmanager", b"official-launcher", stat.S_IFREG | 0o755),
                ("cmdline-tools/source.properties", b"Pkg.Revision=24.0\n", stat.S_IFREG | 0o644)]
        metadata = package_xml("cmdline-tools;24.0", "24.0")
        if archived_metadata:
            rows.append(("cmdline-tools/package.xml", metadata, stat.S_IFREG | 0o644))
        archive = root / "input.zip"
        archive.write_bytes(zip_bytes(rows))
        plan = acquire.zip_plan(archive, "cmdline-tools")
        reference = root / "reference"
        acquire.extract_reference(archive, reference, plan, acquire.identity(archive))
        original = acquire.directory_inventory(reference / "cmdline-tools")
        installed = root / "installed"
        shutil.copytree(reference / "cmdline-tools", installed)
        if not archived_metadata:
            (installed / "package.xml").write_bytes(metadata)
            (installed / "package.xml").chmod(0o644)
        return package, plan, reference, installed, original

    def test_component_relative_mapping_and_generated_metadata_evidence(self):
        for archived in (False, True):
            with self.subTest(archived=archived), tempfile.TemporaryDirectory() as temporary:
                package, plan, reference, installed, original = self.fixture(Path(temporary), archived_metadata=archived)
                result = acquire.compare_archive_payload(package, plan, reference, installed, original)
                self.assertIn("bin/sdkmanager", result["payload"])
                self.assertNotIn("cmdline-tools/24.0/bin/sdkmanager", result["payload"])
                self.assertEqual(result["directories"], result["inventory"]["directories"])
                self.assertEqual(result["generatedPackageXml"], not archived)

    def test_postinstall_bytes_mode_missing_extra_and_reference_drift(self):
        for mutation in ("bytes", "mode", "missing", "extra", "directory-mode", "both-reference-and-installed"):
            with self.subTest(mutation=mutation), tempfile.TemporaryDirectory() as temporary:
                package, plan, reference, installed, original = self.fixture(Path(temporary))
                target = installed / "bin/sdkmanager"
                if mutation == "bytes":
                    target.write_bytes(b"changed-launcher!")
                elif mutation == "mode":
                    target.chmod(0o644)
                elif mutation == "missing":
                    target.unlink()
                elif mutation == "extra":
                    (installed / "invented.xml").write_bytes(b"unexpected")
                elif mutation == "directory-mode":
                    (installed / "bin").chmod(0o700)
                else:
                    target.write_bytes(b"changed-launcher!")
                    (reference / "cmdline-tools/bin/sdkmanager").write_bytes(b"changed-launcher!")
                with self.assertRaises(RuntimeError):
                    acquire.compare_archive_payload(package, plan, reference, installed, original)

    def test_manager_metadata_is_parsed_not_repaired(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "package.xml"
            path.write_bytes(package_xml("cmdline-tools;24.0", "24.0"))
            self.assertEqual(acquire.verify_installed_package_xml(path, "cmdline-tools;24.0", "24.0",
                             "android-sdk-license")["revision"], "24.0")
            for payload in (package_xml("other", "24.0"), package_xml("cmdline-tools;24.0", "25.0"),
                            package_xml("cmdline-tools;24.0", "24.0", license_name="other"),
                            package_xml("cmdline-tools;24.0", "24.0", obsolete=True),
                            b'<!DOCTYPE x><repository/>'):
                path.write_bytes(payload)
                with self.subTest(payload=payload), self.assertRaises(RuntimeError):
                    acquire.verify_installed_package_xml(path, "cmdline-tools;24.0", "24.0", "android-sdk-license")
                self.assertEqual(path.read_bytes(), payload)

    def test_closed_subtrees_and_optional_root_packages_xml(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            component = root / "emulator"
            (component / "lib").mkdir(parents=True)
            (component / "lib/payload").write_bytes(b"payload")
            (component / "package.xml").write_bytes(package_xml("emulator", "37.3.10"))
            (root / "licenses").mkdir()
            (root / "licenses/android-sdk-license").write_bytes(b"manager-produced-license-record")
            spec = recipe()
            spec["packages"]["emulator"]["directory"] = "emulator"
            verified = {"emulator": acquire.directory_inventory(component)}
            result = acquire.sdk_root_inventory(root, ["emulator"], spec, verified)
            self.assertIsNone(result["packages"])
            self.assertFalse((root / "packages.xml").exists())
            (root / "packages.xml").write_bytes(package_xml("emulator", "37.3.10"))
            self.assertEqual(acquire.sdk_root_inventory(root, ["emulator"], spec, verified)["packages"]["packages"],
                             {"emulator": "37.3.10"})
            (root / "packages.xml").write_bytes(package_xml("extra", "1"))
            with self.assertRaisesRegex(RuntimeError, "unselected"):
                acquire.sdk_root_inventory(root, ["emulator"], spec, verified)
            (root / "packages.xml").unlink()
            (root / "unexplained-file").write_bytes(b"not manager bookkeeping")
            with self.assertRaisesRegex(RuntimeError, "unexpected file"):
                acquire.sdk_root_inventory(root, ["emulator"], spec, verified)
            (root / "unexplained-file").unlink()
            (root / "extra-package").mkdir()
            with self.assertRaisesRegex(RuntimeError, "extra component"):
                acquire.sdk_root_inventory(root, ["emulator"], spec, verified)
            (root / "extra-package").rmdir()
            (component / "lib/payload").write_bytes(b"changed")
            with self.assertRaisesRegex(RuntimeError, "component changed"):
                acquire.sdk_root_inventory(root, ["emulator"], spec, verified)


class DiagnosticRedactionTests(unittest.TestCase):
    def test_full_credentials_are_redacted_before_the_published_byte_limit(self):
        secret = b"PRIVATE-CONTENT-THAT-MUST-NOT-SURVIVE"
        for ending in (b"\n-----END PRIVATE KEY-----", b""):
            raw = b"prefix\n-----BEGIN PRIVATE KEY-----\n" + secret * 20 + ending
            with self.subTest(ending=ending):
                result = acquire.diagnostic_bytes(raw, 96)
                self.assertLessEqual(len(result), 96)
                self.assertIn(b"[private key redacted]", result)
                self.assertNotIn(secret, result)
                self.assertNotIn(b"BEGIN PRIVATE KEY", result)
        for token in (b"ghp_x", b"github_pat_x"):
            with self.subTest(token=token):
                self.assertNotIn(token, acquire.diagnostic_bytes(token, 96))

    def test_overflow_discards_unsafe_retained_prefix_and_obeys_even_small_bound(self):
        prefix = b"-----BEGIN PRIVATE KEY-----\nprivate-prefix"
        for bound in (1, 8, 96):
            with self.subTest(bound=bound):
                result = acquire.diagnostic_bytes(prefix, bound, overflow=True)
                self.assertLessEqual(len(result), bound)
                self.assertNotIn(b"private-prefix", result)
                self.assertEqual(result, b"[output omitted: overflow]\n"[:bound])
        self.assertEqual(acquire.diagnostic_bytes(b"ordinary\n", 96), b"ordinary\n")


class LicensePresentationTests(unittest.TestCase):
    def test_complete_single_license_envelope_and_whitespace_normalization(self):
        for header in (b"License android-sdk-license:", b"1/1: License android-sdk-license:"):
            terms = b" frozen\r\n catalog\tlicense text "
            for newline in (b"\n", b"\r\n"):
                stream = license_presentation(terms, header=header)
                if newline == b"\r\n":
                    stream = stream.replace(b"\r\n", b"\n").replace(b"\n", newline)
                with self.subTest(header=header, newline=newline):
                    record = acquire.presented_license(stream, LICENSE_PROMPT, LICENSE_TEXT)
                    self.assertEqual(record["normalizedSha256"], hashlib.sha256(LICENSE_TEXT).hexdigest())
                    self.assertGreater(record["size"], len(LICENSE_TEXT))

    def test_partial_extra_repeated_or_wrong_license_terms_are_refused(self):
        vectors = (
            license_presentation(LICENSE_TEXT[:-1]),
            license_presentation(LICENSE_TEXT + b" additional obligation"),
            license_presentation(b"additional obligation " + LICENSE_TEXT),
            license_presentation(LICENSE_TEXT + b"\n" + LICENSE_TEXT),
            license_presentation(header=b"License another-license:"),
            license_presentation(header=b"1/2: License android-sdk-license:"),
            license_presentation() + license_presentation(),
            license_presentation() + LICENSE_PROMPT,
            LICENSE_TEXT + b"\n" + LICENSE_PROMPT,
            license_presentation().replace(b"\n-------\n", b"\n", 1),
            license_presentation().replace(b"\n-------\nAccept", b"\n------\nAccept"),
            LICENSE_PROMPT + b"\n" + license_presentation().replace(LICENSE_PROMPT, b""),
        )
        for stream in vectors:
            with self.subTest(stream=stream), self.assertRaises(RuntimeError):
                acquire.presented_license(stream, LICENSE_PROMPT, LICENSE_TEXT)


@unittest.skipUnless(sys.platform == "linux", "Linux supervisor/subreaper contract")
class HostedCommandTests(unittest.TestCase):
    def command(self, root, source, **kwargs):
        logs = root / "logs"
        logs.mkdir(exist_ok=True)
        return acquire.run_bounded([sys.executable, "-I", "-S", "-c", source], cwd=root,
            environment=acquire.sdk_manager_environment(root, root / "sdk", Path(sys.executable).parent.parent),
            timeout=kwargs.pop("timeout", 5), output=logs, stage="fixture-command", **kwargs)

    def test_launcher_exec_preserves_supervisor_identity_and_redacts_saved_output(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            secret = "ghp_" + "a" * 40
            source = "import os,sys; os.execv(sys.executable,[sys.executable,'-c',%r])" % ("print(%r)" % secret)
            stdout, _, _, record = self.command(root, source)
            self.assertIn(secret, stdout)  # raw parsing return, never a published stream
            self.assertTrue(record["supervision"]["descendantsAbsent"])
            self.assertTrue(record["supervision"]["cleanupConfirmed"])
            published = b"".join(path.read_bytes() for path in (root / "logs").iterdir())
            self.assertNotIn(secret.encode(), published)

    def test_overflow_omits_both_stream_prefixes_with_incomplete_private_material(self):
        source = ("import os\n"
                  "os.write(2,b'ghp_short')\n"
                  "os.write(1,b'-----BEGIN PRIVATE KEY-----\\n' + b'private-fragment'*64)\n")
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            with self.assertRaises(RuntimeError):
                self.command(root, source, maximum=64)
            record = json.loads(next((root / "logs").glob("command-*.json")).read_text())
            self.assertTrue(record["outputOverflow"])
            self.assertTrue(record["diagnosticsOmittedForOverflow"])
            for label in ("stdout", "stderr"):
                saved = (root / "logs" / record[label]["path"]).read_bytes()
                self.assertEqual(saved, b"[output omitted: overflow]\n")
                self.assertTrue(record["rawOutput"][label]["retainedPrefixOnly"])

    def test_split_license_prompts_are_consumed_once_and_flushed_before_eof(self):
        source = (
            "import sys,time\n"
            "sys.stdout.write('Review licenses that have not been accepted (y/N)?');sys.stdout.flush()\n"
            "assert sys.stdin.readline() == 'y\\n'\n"
            "time.sleep(.15)\n"
            "sys.stdout.write(%r);sys.stdout.flush()\n"
            "time.sleep(.15);sys.stdout.write(':');sys.stdout.flush()\n"
            "assert sys.stdin.readline() == 'y\\n'\n"
            "assert sys.stdin.read() == ''\n" % ("\n" + license_presentation().decode()[:-1])
        )
        with tempfile.TemporaryDirectory() as temporary:
            _, _, interaction, record = self.command(Path(temporary), source, license_text=LICENSE_TEXT,
                license_hash=hashlib.sha256(LICENSE_TEXT).hexdigest())
            self.assertEqual(record["licenseReviewPrompts"], 1)
            self.assertEqual(record["licenseAcceptances"], 1)
            self.assertEqual(interaction.count(b"catalog-bound"), 1)
            self.assertEqual(record["presentedLicense"]["stream"], "stdout")
            self.assertEqual(record["presentedLicense"]["normalizedSha256"],
                             hashlib.sha256(LICENSE_TEXT).hexdigest())

    def test_changed_or_repeated_license_fails_and_retains_diagnostics(self):
        for prompt in (license_presentation(b"wrong terms").decode(),
                       (license_presentation() + LICENSE_PROMPT).decode()):
            with self.subTest(prompt=prompt), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                with self.assertRaises(RuntimeError):
                    self.command(root, "import sys,time;print(%r,flush=True);time.sleep(2)" % prompt,
                        license_text=LICENSE_TEXT, license_hash=hashlib.sha256(LICENSE_TEXT).hexdigest())
                record = json.loads(next((root / "logs").glob("command-*.json")).read_text())
                self.assertEqual(record["status"], "failed")
                self.assertTrue(record["reaped"])
                self.assertTrue(record["supervision"]["cleanupConfirmed"])

    def test_timeout_overflow_nonzero_and_invalid_utf8_are_not_successes(self):
        vectors = (("import time;time.sleep(60)", {"timeout": 1}, "timedOut"),
                   ("import sys;sys.stdout.write('x'*10000);sys.stdout.flush()", {"maximum": 32}, "outputOverflow"),
                   ("import sys;print('diagnostic',flush=True);sys.exit(7)", {}, None),
                   ("import os;os.write(1,b'\\xff')", {}, None))
        for source, options, flag in vectors:
            with self.subTest(source=source), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                with self.assertRaises(RuntimeError):
                    self.command(root, source, **options)
                record = json.loads(next((root / "logs").glob("command-*.json")).read_text())
                self.assertEqual(record["status"], "failed")
                self.assertTrue(record["reaped"])
                self.assertTrue(record["supervision"]["cleanupConfirmed"])
                if flag:
                    self.assertTrue(record[flag])
                if "sys.exit(7)" in source:
                    self.assertEqual(record["returnCode"], 7)
                    self.assertIn(b"diagnostic", next((root / "logs").glob("*.stdout")).read_bytes())

    def test_orphan_with_closed_or_inherited_pipes_cannot_survive_success(self):
        for close_pipes in (False, True):
            with self.subTest(close_pipes=close_pipes), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                source = (
                    "import os,time\n"
                    "pid=os.fork()\n"
                    "if pid == 0:\n"
                    " os.setsid()\n"
                    " open('descendant.pid','w').write(str(os.getpid()))\n"
                    + (" os.close(1);os.close(2)\n" if close_pipes else "") +
                    " time.sleep(60)\n"
                    "else:\n"
                    " time.sleep(.2)\n"
                    " os._exit(0)\n"
                )
                with self.assertRaisesRegex(RuntimeError, "descendants"):
                    self.command(root, source)
                pid = int((root / "descendant.pid").read_text())
                self.assertFalse(Path("/proc", str(pid)).exists())
                record = json.loads(next((root / "logs").glob("command-*.json")).read_text())
                self.assertTrue(record["supervision"]["descendantsObserved"])
                self.assertTrue(record["supervision"]["cleanupConfirmed"])

    def test_cleanup_uncertainty_cannot_be_relabelled_as_success(self):
        # Never force-kill a real supervisor/child for this negative fixture.
        # Replace only its final status read after a harmless real command ends.
        original_read = os.read
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            def uncertain(fd, size):
                if size == 8193:
                    return b'{"commandReturnCode":0,"cleanupConfirmed":false,"descendantsAbsent":false}'
                return original_read(fd, size)
            with mock.patch.object(acquire.os, "read", side_effect=uncertain):
                with self.assertRaisesRegex(RuntimeError, "cleanup is unconfirmed"):
                    self.command(root, "print('harmless')")
            record = json.loads(next((root / "logs").glob("command-*.json")).read_text())
            self.assertEqual(record["status"], "failed")


class SdkSnapshotBindingTests(unittest.TestCase):
    def test_baseline_must_equal_verified_payload_modes_closure_and_manager_bytes(self):
        payload = {"path": "emulator", "size": 7, "sha256": "a" * 64, "mode": 0o755}
        license_record = {"path": "licenses/android-sdk-license", "size": 9,
                          "sha256": "b" * 64, "mode": 0o644}
        verified = {"emulator": {"rootMode": 0o755, "files": [payload],
                                  "directories": [{"path": "lib", "mode": 0o755}]}}
        metadata = {"files": [license_record["path"]], "directories": ["emulator", "licenses"],
                    "licenseRecord": license_record, "packages": None, "repositoriesCfg": None}
        baseline = {"files": [{**payload, "path": "emulator/emulator"}, license_record],
                    "directories": [{"path": path, "mode": 0o755}
                                    for path in ("emulator", "emulator/lib", "licenses")]}
        acquire.bind_sdk_snapshot(baseline, verified, metadata)
        for mutation in ("payload-hash", "payload-size", "payload-mode", "component-mode",
                         "child-mode", "missing-file", "extra-file", "missing-directory",
                         "extra-directory", "license-hash", "license-size"):
            observed = copy.deepcopy(baseline)
            if mutation.startswith("payload-"):
                key = {"hash": "sha256", "size": "size", "mode": "mode"}[mutation.split("-")[1]]
                observed["files"][0][key] = "c" * 64 if key == "sha256" else 0
            elif mutation in ("component-mode", "child-mode"):
                observed["directories"][0 if mutation == "component-mode" else 1]["mode"] = 0o700
            elif mutation == "missing-file":
                observed["files"].pop(0)
            elif mutation == "extra-file":
                observed["files"].append({**payload, "path": "emulator/unlisted"})
            elif mutation == "missing-directory":
                observed["directories"].pop(1)
            elif mutation == "extra-directory":
                observed["directories"].append({"path": "emulator/unlisted", "mode": 0o755})
            else:
                key = "sha256" if mutation == "license-hash" else "size"
                observed["files"][1][key] = "c" * 64 if key == "sha256" else 0
            with self.subTest(mutation=mutation), self.assertRaisesRegex(RuntimeError, "SDK baseline"):
                acquire.bind_sdk_snapshot(observed, verified, metadata)
        self.assertEqual(verified["emulator"]["files"][0], payload)
        self.assertEqual(metadata["licenseRecord"], license_record)


class SourceBindingTests(unittest.TestCase):
    def test_capture_source_rejects_workflow_sha_dirty_trees_and_wrong_workflow(self):
        root = acquire.ROOT
        environment = {"GITHUB_REPOSITORY": "owner/repository", "GITHUB_SHA": "a" * 40,
            "GITHUB_REF": "refs/heads/recovery", "GITHUB_EVENT_NAME": "push",
            "GITHUB_RUN_ID": "123", "GITHUB_RUN_ATTEMPT": "2", "GITHUB_JOB": "acquire",
            "GITHUB_WORKFLOW_REF": "owner/repository/.github/workflows/acquire.yml@refs/heads/recovery"}
        for mutation in (None, "sha", "dirty", "workflow"):
            def git_value(_root, *args):
                if args == ("rev-parse", "HEAD"):
                    return "b" * 40 if mutation == "sha" else "a" * 40
                if args[0] == "status":
                    return " M scripts/android_toolchain_identity_acquire.py" if mutation == "dirty" else ""
                return "c" * 40
            env = dict(environment)
            if mutation == "workflow":
                env["GITHUB_WORKFLOW_REF"] = "other/repository/.github/workflows/acquire.yml@refs/heads/main"
            with self.subTest(mutation=mutation), mock.patch.dict(os.environ, env), \
                    mock.patch.object(acquire, "git_value", side_effect=git_value), \
                    mock.patch.object(acquire, "identity", return_value={"size": 1, "sha256": "e" * 64}), \
                    mock.patch.object(acquire, "git_blob", side_effect=lambda _root, name: {"path": name, "blob": "d" * 40}):
                if mutation is None:
                    result = acquire.capture_source(root, root / acquire.RECIPE)
                    self.assertEqual(result["workflow"]["runAttempt"], "2")
                    self.assertEqual(set(result["objects"]), set(acquire.SOURCE_TREES))
                else:
                    with self.assertRaises(RuntimeError):
                        acquire.capture_source(root, root / acquire.RECIPE)

    def test_clean_environment_drops_ambient_sdk_tokens_loaders_and_java_options(self):
        work, sdk, java = Path("/work"), Path("/sdk"), Path("/java")
        with mock.patch.dict(os.environ, {"GH_TOKEN": "do-not-inherit", "HTTPS_PROXY": "http://proxy",
                "LD_PRELOAD": "/untrusted.so", "JAVA_TOOL_OPTIONS": "-javaagent:bad.jar",
                "ANDROID_HOME": "/ambient-sdk"}):
            env = acquire.sdk_manager_environment(work, sdk, java)
        for key in ("GH_TOKEN", "HTTPS_PROXY", "LD_PRELOAD"):
            self.assertNotIn(key, env)
        self.assertEqual(env["JAVA_TOOL_OPTIONS"], "")
        self.assertEqual(env["ANDROID_HOME"], str(sdk))
        self.assertEqual(env["JAVA_HOME"], str(java))
        self.assertEqual(env["PATH"].split(os.pathsep)[0], str(java / "bin"))

    def test_version_environment_matches_controller_without_manager_or_java_overrides(self):
        work, sdk, root = Path("/work"), Path("/sdk"), Path("/source")
        ambient = {"JAVA_HOME": "/ambient-java", "JAVA_TOOL_OPTIONS": "-javaagent:bad.jar",
                   "PATH": "/ambient-tools", "ANDROID_AVD_HOME": "/ambient-avd",
                   "ANDROID_USER_HOME": "/ambient-user", "ANDROID_SDK_HOME": "/ambient-home",
                   "GH_TOKEN": "do-not-inherit", "LD_PRELOAD": "/ambient.so",
                   "ANDROID_HOME": "/ambient-sdk", "ANDROID_SDK_ROOT": "/ambient-sdk"}
        with mock.patch.dict(os.environ, ambient):
            expected = acquire.command_environment(work, root)
            expected.update(ANDROID_HOME=str(sdk), ANDROID_SDK_ROOT=str(sdk))
            observed = acquire.controller_version_environment(work, sdk, root=root)
        self.assertEqual(observed, expected)
        self.assertEqual(observed["PATH"], os.defpath)
        for key in ("JAVA_HOME", "JAVA_TOOL_OPTIONS", "ANDROID_AVD_HOME", "ANDROID_USER_HOME",
                    "ANDROID_SDK_HOME", "GH_TOKEN", "LD_PRELOAD"):
            self.assertNotIn(key, observed)

    def test_cli_keeps_exact_prepare_only_callable_and_flags(self):
        args = ["prepare", "--recipe", "/source/recipe", "--profile", "api29-x64",
                "--java-home", "/java", "--sdk-root", "/sdk", "--work-root", "/work",
                "--output-dir", "/output"]
        with mock.patch.object(acquire, "prepare") as prepare:
            self.assertEqual(acquire.main(args), 0)
            prepare.assert_called_once_with(Path("/source/recipe"), "api29-x64", Path("/java"),
                Path("/sdk"), Path("/work"), Path("/output"))
        with mock.patch.object(acquire, "prepare") as prepare, mock.patch("sys.stderr", new_callable=io.StringIO):
            with self.assertRaises(SystemExit):
                acquire.main(["execute", *args[1:]])
            prepare.assert_not_called()


@unittest.skipUnless(sys.platform == "linux", "Prepare SDK fixture uses POSIX executable modes")
class PrepareOrchestrationTests(unittest.TestCase):
    """Real inventories/XML/ZIP comparisons with only network/tool boundaries mocked.

    The fixture's SDK-manager stub writes synthetic metadata in disposable runner
    storage. Production must obtain these bytes from the official installer.
    """
    def scenario(self, root, *, profile="api29-x64", failure=None, finalization_failure=None,
                 source_drift_at=None, version_mutation=None, baseline_mutation=None):
        spec = copy.deepcopy(acquire.load_recipe(acquire.ROOT / acquire.RECIPE))
        sdk, work, output, java = (root / name for name in ("sdk", "work", "output", "java"))
        java.mkdir()
        (java / "release").write_bytes(b"fixture prepared Java runtime")
        java_inventory = acquire.directory_inventory(java)
        spec["sdkRoot"] = str(sdk)
        spec["licenses"]["android-sdk-license"]["textSha256"] = hashlib.sha256(LICENSE_TEXT).hexdigest()
        spec["materializer"]["arguments"][0] = "--sdk_root=" + str(sdk)
        selected = spec["profiles"][profile]["install"]
        archives = {}
        for name in selected:
            package = spec["packages"][name]
            prefix = package["archive"]["root"]
            rows = [(prefix + "/source.properties", ("Pkg.Revision=" + package["revision"] + "\n").encode(),
                     stat.S_IFREG | 0o644)]
            if name == "cmdline-tools;24.0":
                rows.extend([(prefix + "/bin/", b"", stat.S_IFDIR | 0o755),
                             (prefix + "/bin/sdkmanager", b"#!/bin/sh\n# official fixture launcher\n", stat.S_IFREG | 0o755),
                             (prefix + "/lib/", b"", stat.S_IFDIR | 0o755),
                             (prefix + "/lib/manager.jar", b"fixture jar bytes", stat.S_IFREG | 0o644)])
            elif name in ("emulator", "platform-tools"):
                rows.append((prefix + "/" + ("adb" if name == "platform-tools" else "emulator"),
                             b"fixture executable", stat.S_IFREG | 0o755))
            else:
                rows.append((prefix + "/system.img", b"fixture image bytes", stat.S_IFREG | 0o644))
            raw = zip_bytes(rows)
            archives[package["archive"]["url"]] = raw
            package["archive"].update(size=len(raw), sha1=hashlib.sha1(raw).hexdigest())
            if package["archive"]["publishedSha256"]:
                package["archive"]["publishedSha256"] = hashlib.sha256(raw).hexdigest()
        catalog_bytes = {}
        for repository, url in spec["repositories"].items():
            catalog = ET.Element("repository")
            ET.SubElement(catalog, "license", {"id": "android-sdk-license"}).text = LICENSE_TEXT.decode()
            for name in selected:
                package = spec["packages"][name]
                if package["repository"] != repository:
                    continue
                node = local_package(name, package["revision"], dependencies=package["dependencies"])
                node.tag = "remotePackage"
                node.attrib = {"path": name}
                ET.SubElement(node, "channelRef", {"ref": "channel-0"})
                archive = ET.SubElement(ET.SubElement(node, "archives"), "archive")
                if acquire.EXPECTED_HOST_OS[name] is not None:
                    ET.SubElement(archive, "host-os").text = acquire.EXPECTED_HOST_OS[name]
                if acquire.EXPECTED_HOST_ARCH[name] is not None:
                    ET.SubElement(archive, "host-arch").text = acquire.EXPECTED_HOST_ARCH[name]
                if acquire.EXPECTED_HOST_BITS[name] is not None:
                    ET.SubElement(archive, "host-bits").text = acquire.EXPECTED_HOST_BITS[name]
                complete = ET.SubElement(archive, "complete")
                ET.SubElement(complete, "size").text = str(package["archive"]["size"])
                ET.SubElement(complete, "checksum", {"type": "sha1"}).text = package["archive"]["sha1"]
                ET.SubElement(complete, "url").text = package["archive"]["url"]
                catalog.append(node)
            catalog_bytes[url] = ET.tostring(catalog)
        calls, downloads = [], []
        inventory = acquire.directory_inventory
        finalization_pending = finalization_injected = False
        baseline_injected = False
        sdk_inventory_reads = 0
        final_image_reference = (work / "reference" / hashlib.sha256(selected[-1].encode()).hexdigest()[:16]
                                 / spec["packages"][selected[-1]]["archive"]["root"])
        bootstrap_reference = work / "bootstrap/cmdline-tools"

        def observe_directory(path, **kwargs):
            nonlocal finalization_pending, finalization_injected, baseline_injected, sdk_inventory_reads
            path = Path(path)
            if path == sdk:
                sdk_inventory_reads += 1
                if baseline_mutation and sdk_inventory_reads == 1:
                    baseline_injected = True
                    target = sdk / "platform-tools/adb"
                    if baseline_mutation == "payload":
                        target.write_bytes(b"changed-before-version-baseline")
                    elif baseline_mutation == "payload-mode":
                        target.chmod(0o644)
                    elif baseline_mutation == "component-mode":
                        (sdk / "platform-tools").chmod(0o700)
                    elif baseline_mutation == "directory-mode":
                        (sdk / "cmdline-tools/24.0/bin").chmod(0o700)
                    elif baseline_mutation == "extra":
                        (sdk / "platform-tools/unlisted").write_bytes(b"not in verified inventory")
                    elif baseline_mutation == "missing":
                        target.unlink()
                    else:
                        self.fail("Unknown baseline mutation: " + baseline_mutation)
            if finalization_failure and finalization_pending and path == bootstrap_reference:
                finalization_injected = True
                if finalization_failure == "drift":
                    (bootstrap_reference / "lib/manager.jar").write_bytes(b"finalization-only drift")
                else:
                    errors = {"read-oserror": OSError, "read-runtime": RuntimeError, "read-value": ValueError}
                    raise errors[finalization_failure]("fixture bootstrap manifest read failed")
            result = inventory(path, **kwargs)
            # The last regular reference check has returned successfully. The
            # next bootstrap inventory is the finalizer, not an earlier guard.
            if len(calls) == 6 and path == final_image_reference:
                finalization_pending = True
            return result

        source = {"workflow": {"commit": "a" * 40, "runId": "123", "runAttempt": "1"}, "files": []}
        # Initial capture, baseline fence, before/after each of four commands,
        # then final source fence. A finite list catches accidental extra calls.
        captures = [copy.deepcopy(source) for _ in range(11)]
        if failure == "source":
            captures[1]["workflow"]["commit"] = "b" * 40
        if source_drift_at is not None:
            captures[source_drift_at - 1]["workflow"]["commit"] = "b" * 40

        def download(url, destination, maximum, **expected):
            downloads.append(url)
            raw = catalog_bytes[url] if url in catalog_bytes else archives[url]
            if failure == "download" and url in archives:
                raise RuntimeError("fixture acquisition stopped")
            Path(destination).write_bytes(raw)
            digest = hashlib.sha256(raw).hexdigest()
            if expected:
                self.assertEqual(expected["size"], len(raw))
                self.assertEqual(expected["sha1"], hashlib.sha1(raw).hexdigest())
            return {"url": url, "resolvedUrl": url, "size": len(raw), "sha1": hashlib.sha1(raw).hexdigest(),
                    "sha256": digest, "sha256Origin": "google_published" if expected.get("published_sha256")
                    else "hosted_derived_not_publisher_digest"}

        def run(args, **kwargs):
            nonlocal finalization_pending
            args = [str(value) for value in args]
            calls.append(args)
            if "--install" in args:
                self.assertEqual(args, [str(work / spec["materializer"]["bootstrapExecutable"]),
                                        *spec["materializer"]["arguments"], *selected])
                self.assertEqual(kwargs["license_text"], LICENSE_TEXT)
                for name in selected:
                    package = spec["packages"][name]
                    key = hashlib.sha256(name.encode()).hexdigest()[:16]
                    extracted = work / ("bootstrap" if name == "cmdline-tools;24.0" else "reference/" + key)
                    component = sdk / package["directory"]
                    shutil.copytree(extracted / package["archive"]["root"], component)
                    (component / "package.xml").write_bytes(package_xml(name, package["revision"],
                        dependencies=package["dependencies"]))
                (sdk / "licenses").mkdir()
                (sdk / "licenses/android-sdk-license").write_bytes(b"official fixture license hash record")
                if failure == "extra-package":
                    (sdk / "build-tools/99").mkdir(parents=True)
                if failure == "metadata":
                    (sdk / "emulator/package.xml").write_bytes(package_xml("emulator", "99"))
                if failure == "payload":
                    (sdk / "platform-tools/adb").write_bytes(b"changed bytes")
                if failure == "bootstrap":
                    (work / "bootstrap/cmdline-tools/lib/manager.jar").write_bytes(b"changed jar")
                if failure == "install":
                    finalization_pending = True
                    raise RuntimeError("fixture official manager failed")
                return "fixture install output", "", b"one bounded acceptance\n", {"returnCode": 0}
            if failure == "version-drift" and args[0] == str(sdk / "emulator/emulator"):
                (sdk / "emulator/source.properties").write_bytes(b"Pkg.Revision=999\n")
            if failure == "java-drift" and args[0] == str(sdk / "platform-tools/adb"):
                (java / "release").write_bytes(b"changed Java runtime")
            if args[0] in (str(sdk / "emulator/emulator"), str(sdk / "platform-tools/adb")):
                tool = "emulator" if args[0] == str(sdk / "emulator/emulator") else "adb"
                self.assertEqual(args, [str(sdk / ("emulator/emulator" if tool == "emulator"
                                                  else "platform-tools/adb")),
                                        "-version" if tool == "emulator" else "version"])
                self.assertTrue(Path(args[0]).is_absolute())
                self.assertEqual(kwargs["environment"],
                                 acquire.controller_version_environment(work, sdk, root=acquire.ROOT))
                self.assertEqual(kwargs["cwd"], acquire.ROOT)
                self.assertEqual(kwargs["timeout"], 60)
                repeated = sum(call[0] == args[0] for call in calls)
                if tool == "emulator" and version_mutation == "redacted":
                    return "ghp_sensitive_version\n", "", b"", {"returnCode": 0}
                if tool == "emulator" and repeated == 2:
                    if version_mutation == "text":
                        return "changed tool version\n", "", b"", {"returnCode": 0}
                    if version_mutation == "streams":
                        # Same concatenation, different raw channel observations.
                        return "", "fixture tool version\n", b"", {"returnCode": 0}
            return "fixture tool version\n", "", b"", {"returnCode": 0}

        with mock.patch.object(acquire, "load_recipe", return_value=spec), \
                mock.patch.object(acquire, "fresh_paths", return_value=(sdk, work, output, java)), \
                mock.patch.object(acquire, "capture_source", side_effect=captures) as capture, \
                mock.patch.object(acquire, "java_identity", return_value={"inventory": java_inventory}), \
                mock.patch.object(acquire, "download", side_effect=download), \
                mock.patch.object(acquire, "directory_inventory", side_effect=observe_directory), \
                mock.patch.object(acquire, "run_bounded", side_effect=run):
            if failure or finalization_failure or source_drift_at or version_mutation or baseline_mutation:
                with self.assertRaises((RuntimeError, OSError)) as raised:
                    acquire.prepare(acquire.ROOT / acquire.RECIPE, profile, java, sdk, work, output)
                report = json.loads((output / acquire.REPORT).read_text())
                self.assertEqual(report["status"], "incomplete")
                self.assertTrue(report["failedStage"])
                self.assertNotIn("completedStage", report)
                if baseline_mutation:
                    self.assertTrue(baseline_injected)
                    self.assertEqual(len(calls), 2)  # Reject before the first identity-tool invocation.
                    self.assertEqual(report["failedStage"], "sdk-root-closure")
                    self.assertRegex(str(raised.exception), "SDK baseline|component changed")
                if source_drift_at:
                    self.assertEqual(capture.call_count, source_drift_at)
                    self.assertIn("source changed", str(raised.exception))
                if version_mutation:
                    self.assertEqual(report["failedStage"], "installed-version-observation")
                    self.assertIn("version text", str(raised.exception))
                if finalization_failure:
                    self.assertTrue(finalization_injected)
                    self.assertIs(report["bootstrapUnchangedAtFinalization"], False)
                    if failure:
                        self.assertEqual(str(raised.exception), "fixture official manager failed")
                        self.assertEqual(report["failedStage"], "sdkmanager-install")
                        self.assertIn("fixture official manager failed", report["error"])
                        self.assertIn("bootstrapFinalizationError", report)
                    else:
                        self.assertIsInstance(raised.exception, RuntimeError)
                        self.assertIn("Bootstrap finalization failed:", str(raised.exception))
                        self.assertEqual(report["failedStage"], "bootstrap-finalization")
                        self.assertTrue(report["error"])
            else:
                result = acquire.prepare(acquire.ROOT / acquire.RECIPE, profile, java, sdk, work, output)
                report = json.loads((output / acquire.REPORT).read_text())
                self.assertEqual(report, result)
                self.assertEqual(report["status"], "prepared_observation_only")
                self.assertIs(report["bootstrapUnchangedAtFinalization"], True)
                self.assertIsNone(report["failedStage"])
                self.assertEqual(capture.call_count, 11)
                self.assertEqual(set(report["packages"]), set(selected))
                self.assertEqual(len(downloads), 6)
                self.assertEqual(len(calls), 6)  # bootstrap, install, two repeats per identity tool
                self.assertIsNone(report["managerMetadata"]["packages"])
                expected_environment = acquire.controller_version_environment(work, sdk, root=acquire.ROOT)
                self.assertEqual(report["versionEnvironment"],
                                 {"kind": "controller_pre_avd", "values": expected_environment})
                for tool in ("emulator", "adb"):
                    versions = report["versionText"][tool]
                    self.assertEqual(versions["text"], "fixture tool version\n")
                    self.assertEqual(len(versions["repeats"]), 2)
                    for observation in versions["repeats"]:
                        for label, expected_bytes in (("stdout", b"fixture tool version\n"), ("stderr", b"")):
                            evidence = observation[label + "Evidence"]
                            self.assertEqual((output / evidence["path"]).read_bytes(), expected_bytes)
                            self.assertEqual(evidence["size"], len(expected_bytes))
                            self.assertEqual(evidence["sha256"], hashlib.sha256(expected_bytes).hexdigest())
                self.assertEqual((output / report["preVersionSdkInventory"]["path"]).read_bytes(),
                                 (output / report["finalSdkInventory"]["path"]).read_bytes())
            for flag in ("runtimeExecuted", "abiSuiteExecuted", "identityAccepted", "deviceExecuted",
                         "diagnosticExecution", "nextUidExecuted", "availability"):
                self.assertIs(report[flag], False)
            self.assertFalse((output / "expected-identity.json").exists())
            self.assertTrue(java.exists())
            self.assertTrue(work.exists())  # failed preparation preserves evidence, never recursive deletion
            return report

    def test_both_profiles_follow_exact_official_install_and_observation_only_api(self):
        for profile in ("api29-x64", "x64-16k"):
            with self.subTest(profile=profile), tempfile.TemporaryDirectory() as temporary:
                self.scenario(Path(temporary), profile=profile)

    def test_failure_boundaries_mutations_and_extra_packages_keep_incomplete_report(self):
        for failure in ("download", "install", "metadata", "payload", "bootstrap", "extra-package",
                        "version-drift", "source", "java-drift"):
            with self.subTest(failure=failure), tempfile.TemporaryDirectory() as temporary:
                self.scenario(Path(temporary), failure=failure)

    def test_source_identity_is_fenced_before_and_after_every_version_command(self):
        for capture_index in range(2, 12):
            with self.subTest(capture_index=capture_index), tempfile.TemporaryDirectory() as temporary:
                self.scenario(Path(temporary), source_drift_at=capture_index)

    def test_pre_version_sdk_baseline_cannot_rebaseline_changed_verified_components(self):
        for mutation in ("payload", "payload-mode", "component-mode", "directory-mode", "extra", "missing"):
            with self.subTest(mutation=mutation), tempfile.TemporaryDirectory() as temporary:
                self.scenario(Path(temporary), baseline_mutation=mutation)

    def test_version_repeats_reject_changed_channels_text_and_redacted_observations(self):
        for mutation in ("text", "streams", "redacted"):
            with self.subTest(mutation=mutation), tempfile.TemporaryDirectory() as temporary:
                self.scenario(Path(temporary), version_mutation=mutation)

    def test_finalization_reference_drift_and_manifest_read_errors_refuse_success(self):
        for profile in ("api29-x64", "x64-16k"):
            for failure in ("drift", "read-oserror", "read-runtime", "read-value"):
                with self.subTest(profile=profile, failure=failure), tempfile.TemporaryDirectory() as temporary:
                    self.scenario(Path(temporary), profile=profile, finalization_failure=failure)

    def test_finalization_failure_preserves_an_existing_preparation_error(self):
        for failure in ("drift", "read-oserror"):
            with self.subTest(failure=failure), tempfile.TemporaryDirectory() as temporary:
                self.scenario(Path(temporary), failure="install", finalization_failure=failure)

    def test_initialized_failure_keeps_incomplete_report_and_existing_inputs(self):
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            sdk, work, output, java = (base / name for name in ("sdk", "work", "output", "java"))
            sdk.mkdir()
            (sdk / "sentinel").write_bytes(b"preserve pre-existing data")
            java.mkdir()
            spec = acquire.load_recipe(acquire.ROOT / acquire.RECIPE)
            with mock.patch.object(acquire, "load_recipe", return_value=spec), \
                    mock.patch.object(acquire, "fresh_paths", return_value=(sdk, work, output, java)), \
                    mock.patch.object(acquire, "capture_source", return_value={"commit": "a" * 40}), \
                    mock.patch.object(acquire, "run_bounded") as command:
                with self.assertRaises(FileExistsError):
                    acquire.prepare(acquire.ROOT / acquire.RECIPE, "api29-x64", java, sdk, work, output)
                command.assert_not_called()
            report = json.loads((output / acquire.REPORT).read_text())
            self.assertEqual(report["failedStage"], "initialization")
            self.assertEqual(report["status"], "incomplete")
            self.assertEqual((sdk / "sentinel").read_bytes(), b"preserve pre-existing data")
            self.assertFalse(work.exists())

    def test_relative_input_source_cannot_be_normalized_into_the_committed_recipe(self):
        with mock.patch.object(acquire, "load_recipe") as load:
            with self.assertRaisesRegex(RuntimeError, "explicit absolute paths"):
                acquire.prepare(Path(acquire.RECIPE), "api29-x64", Path("/java"), Path("/sdk"),
                                Path("/work"), Path("/output"))
            load.assert_not_called()

    def test_invalid_source_fails_before_any_owned_directory_creation(self):
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            paths = [base / name for name in ("sdk", "work", "output", "java")]
            with mock.patch.object(acquire, "load_recipe", side_effect=RuntimeError("source rejected")), \
                    mock.patch.object(acquire, "run_bounded") as command, \
                    mock.patch.object(acquire, "download") as download:
                with self.assertRaisesRegex(RuntimeError, "source rejected"):
                    acquire.prepare(acquire.ROOT / acquire.RECIPE, "api29-x64", paths[3], *paths[:3])
                command.assert_not_called()
                download.assert_not_called()
            self.assertFalse(any(path.exists() for path in paths))


if __name__ == "__main__":
    unittest.main()

