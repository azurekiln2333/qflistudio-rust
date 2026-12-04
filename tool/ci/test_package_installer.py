"""Hermetic packaging regressions. Execute only in the GitHub check jobs.

External platform tools are mocked here. Real hosted installer checks remain
mandatory and are not replaced by these tests.
"""

import copy
import hashlib
import io
import json
import os
from pathlib import Path
from types import SimpleNamespace
import plistlib
import stat
import tempfile
import unittest
from unittest import mock
import zipfile
import zlib

import app_build
import package_installer as packaging
from ci_support import APP_ID, PACKAGE_NAMES, SIGNING, read_json, sha256, write_json
from miri_build_support import GUEST_TARGET, RUST_COMMIT, RUST_VERSION


HOSTED = {"GITHUB_ACTIONS": "true", "RUNNER_ENVIRONMENT": "github-hosted"}


def setUpModule():
    # unittest discovery does not execute the __main__ block.
    packaging.require_hosted_runner()


class PackagingFixtures(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()
        self.output = self.root / "build/app-artifacts/app-installer-ios-arm64"
        self.output.mkdir(parents=True)
        self.source = {"repository": "azurekiln2333/qflistudio-rust", "commit": "a" * 40,
                       "ref": "refs/heads/main", "event": "push", "runId": "123", "runAttempt": "1"}
        self.environment = mock.patch.dict(os.environ, {
            **HOSTED, "RUNNER_TEMP": str(self.root), "GITHUB_REPOSITORY": self.source["repository"],
            "GITHUB_SHA": self.source["commit"], "GITHUB_REF": self.source["ref"],
            "GITHUB_EVENT_NAME": self.source["event"], "GITHUB_RUN_ID": self.source["runId"],
            "GITHUB_RUN_ATTEMPT": self.source["runAttempt"],
        })
        self.environment.start()
        self.addCleanup(self.environment.stop)

    def initialize(self, platform="ios", arch="arm64"):
        manifest = {"schemaVersion": 1, "platform": platform, "arch": arch,
                    "status": "incomplete", "completedStages": ["init", "build"],
                    "source": dict(self.source),
                    "core": {"commit": "core-commit"}}
        write_json(self.output / "manifest.json", manifest)
        return manifest

    def runtime(self, platform="ohos", arch="arm64"):
        host = {("ohos", "arm64"): "aarch64-unknown-linux-ohos",
                ("ios", "arm64"): "aarch64-apple-ios",
                ("android", "arm64"): "aarch64-linux-android",
                ("android", "x64"): "x86_64-linux-android"}[(platform, arch)]
        asset = b"MIR fixture"
        digest = hashlib.sha256(asset).hexdigest()
        libraries = [("libqfli_miri.so", b"adapter"), ("librustc_driver.so", b"driver"),
                     ("librustc_codegen_cranelift.so", b"backend")]
        if platform == "ios":
            libraries = [("qfli_miri.framework/qfli_miri", b"adapter"),
                         ("qfli_rustc_driver.framework/qfli_rustc_driver", b"driver"),
                         ("qfli_codegen_cranelift.framework/qfli_codegen_cranelift", b"backend")]
        manifest = {"schemaVersion": 1 if platform == "ohos" else 2,
                    "nativeHost": host, "rustVersion": RUST_VERSION, "rustCommit": RUST_COMMIT,
                    "guestTarget": GUEST_TARGET, "id": "runtime-fixture",
                    "nativeLibraries": [], "files": [
                        {"asset": digest + ".bin", "size": len(asset), "sha256": digest}]}
        if platform != "ohos":
            manifest.update(platform=platform, architecture=arch)
        for name, data in libraries:
            row = {"name" if platform == "ohos" else "path": name,
                   "sha256": hashlib.sha256(data).hexdigest()}
            if platform != "ohos":
                row["size"] = len(data)
            manifest["nativeLibraries"].append(row)
        path = self.root / "assets/miri" / f"manifest.{platform}-{arch}.json"
        write_json(path, manifest)
        assets = {"assets/miri/" + path.name: path.read_bytes(),
                  "assets/miri/" + digest + ".bin": asset}
        if platform == "ohos":
            legacy = path.with_name("manifest.json")
            legacy.write_bytes(path.read_bytes())
            assets["assets/miri/manifest.json"] = legacy.read_bytes()
        return manifest, assets, dict(libraries)

    def zip_bytes(self, entries, *, compression=zipfile.ZIP_STORED):
        stream = io.BytesIO()
        with zipfile.ZipFile(stream, "w", compression=compression) as bundle:
            rows = entries.items() if isinstance(entries, dict) else entries
            for name, data in rows:
                bundle.writestr(name, data)
        stream.seek(0)
        return stream

    def ohos_products(self, *, record=True, original_pack_info=True):
        runtime, assets, libraries = self.runtime()
        source_app = {"bundleName": "com.azurekiln.qfli.rust", "versionCode": 1, "versionName": "1.0.0"}
        write_json(self.root / "ohos/AppScope/app.json5", {"app": {
            **source_app, "versionCode": 1000000}})
        (self.root / "pubspec.yaml").write_text("version: 1.0.0+1\n", encoding="utf-8")
        entries = {"resources/rawfile/flutter_assets/" + name: data for name, data in assets.items()}
        entries.update({"libs/arm64-v8a/" + name: data for name, data in libraries.items()})
        entries.update({"libs/arm64-v8a/libflutter.so": b"engine", "libs/arm64-v8a/libapp.so": b"snapshot",
                        "resources/base.txt": b"independent resource",
                        "module.json": json.dumps({"app": source_app,
                                                   "module": {"name": "entry", "type": "entry"}}).encode(),
                        "pack.info": b'{"independent":"Flutter module before assembleApp"}'})
        if not original_pack_info:
            entries.pop("pack.info")
        hap = self.root / "ohos/entry/build/default/outputs/default/entry-default-unsigned.hap"
        hap.parent.mkdir(parents=True)
        original_bytes = self.zip_bytes(entries).getvalue()
        hap.write_bytes(original_bytes)
        app = self.root / "ohos/build/outputs/default/qfli-default-unsigned.app"
        app.parent.mkdir(parents=True)
        pack_info = {"summary": {"app": {"bundleName": source_app["bundleName"],
                                      "version": {"code": source_app["versionCode"], "name": source_app["versionName"]}},
                                 "modules": [{"distro": {"moduleType": "entry", "moduleName": "entry"}}]},
                     "packages": [{"name": "entry-default", "moduleType": "entry"}]}
        manifest = self.initialize("ohos", "arm64")
        objects = {name: str(index) * 40 for index, name in enumerate(app_build.RUNTIME_INPUTS, start=1)}
        manifest.update(core={"commit": "b" * 40}, flutter={"commit": app_build.FLUTTER_COMMIT},
                        ohosSdk={"release": app_build.OHOS_SDK_RELEASE, "sha256": app_build.OHOS_SDK_SHA256,
                                 "provenance": "third_party_repackaged_mirror"},
                        nativeRuntime={"status": "verified_and_installed", "sourceCommit": "c" * 40,
                                       "runId": "42", "runAttempt": "1", "packages": [{"target": "ohos-arm64"}],
                                       "inputCompatibility": {"method": "exact_git_objects", "objects": objects}})
        fixture = SimpleNamespace(hap=hap, app=app, entries=entries, pack_info=pack_info, manifest=manifest,
                                  objects=objects, runtime=runtime, nested_name="entry-default.hap",
                                  original_bytes=original_bytes,
                                  original=self.root / "build/ohos-packaging-inputs/original-unsigned.hap",
                                  canonical=self.root / "build/ohos-packaging-inputs/canonical-unsigned.hap")
        # Freeze before constructing the APP. Never derive the independent input
        # record from the later nested HAP, even in a negative fixture.
        with mock.patch.object(app_build, "ROOT", self.root):
            app_build.freeze_ohos_original_hap(
                SimpleNamespace(platform="ohos", arch="arm64"), manifest)
        fixture.original_record = copy.deepcopy(manifest["ohosOriginalHap"])
        self.rewrite_ohos_app(fixture)
        if record:
            self.record_ohos_fixture(fixture)
        return fixture

    def record_ohos_fixture(self, fixture):
        with mock.patch.object(app_build, "ROOT", self.root), \
                mock.patch.object(app_build, "git_value", side_effect=lambda root, *args: fixture.objects[args[-1][5:]]):
            app_build.record_ohos_products(SimpleNamespace(output=self.output), fixture.manifest)
        write_json(self.output / "manifest.json", fixture.manifest)

    def rewrite_ohos_app(self, fixture, *, nested_bytes=None, extra=None, include_info=True):
        if nested_bytes is None:
            nested_entries = dict(reversed(list(fixture.entries.items())))
            nested_entries["pack.info"] = json.dumps(fixture.pack_info).encode()
            nested_bytes = self.zip_bytes(nested_entries, compression=zipfile.ZIP_DEFLATED).getvalue()
        fixture.nested_bytes = nested_bytes
        entries = {fixture.nested_name: nested_bytes}
        if include_info:
            entries["pack.info"] = json.dumps(fixture.pack_info).encode()
        entries.update(extra or {})
        fixture.app.write_bytes(self.zip_bytes(entries, compression=zipfile.ZIP_DEFLATED).getvalue())

    def reconcile_ohos_fixture(self, fixture):
        return packaging.reconcile_ohos_hap(fixture.original, fixture.app, fixture.canonical,
                                           self.root, self.output / "reports", "arm64")

    def package_ohos_fixture(self, fixture, stage=None):
        stage = stage or self.root / "stage"
        stage.mkdir(parents=True, exist_ok=True)
        with mock.patch.object(app_build, "git_value", side_effect=lambda root, *args: fixture.objects[args[-1][5:]]):
            return packaging.package_ohos(self.root, stage, self.output / "reports", "arm64")


class PathAndArchiveTests(PackagingFixtures):
    def test_local_and_self_hosted_execution_are_rejected(self):
        for environment in ({}, {"GITHUB_ACTIONS": "true", "RUNNER_ENVIRONMENT": "self-hosted"},
                            {"GITHUB_ACTIONS": "false", "RUNNER_ENVIRONMENT": "github-hosted"}):
            with self.subTest(environment=environment), mock.patch.dict(os.environ, environment, clear=True):
                with self.assertRaisesRegex(RuntimeError, "GitHub-hosted"):
                    packaging.require_hosted_runner()

    def test_noncanonical_paths_are_rejected(self):
        for value in ("", "../escape", "/absolute", "C:/drive", "a\\b", "a//b", "./a", "a/../b", "a\nb", None):
            with self.subTest(value=value):
                with self.assertRaises(RuntimeError):
                    packaging.safe_relative(value)
        self.assertEqual(str(packaging.safe_relative("Payload/Runner.app/Info.plist")),
                         "Payload/Runner.app/Info.plist")

    def test_archive_rejects_traversal_and_case_collisions(self):
        for entries in ({"../escape": b"x"}, {"File": b"one", "file": b"two"}):
            with zipfile.ZipFile(self.zip_bytes(entries)) as bundle:
                with self.assertRaises(RuntimeError):
                    packaging.archive_index(bundle)

    def test_archive_rejects_symbolic_links(self):
        stream = io.BytesIO()
        with zipfile.ZipFile(stream, "w") as bundle:
            entry = zipfile.ZipInfo("Payload/Runner.app/link")
            entry.create_system = 3
            entry.external_attr = (stat.S_IFLNK | 0o777) << 16
            bundle.writestr(entry, "../../outside")
        stream.seek(0)
        with zipfile.ZipFile(stream) as bundle:
            with self.assertRaisesRegex(RuntimeError, "links"):
                packaging.archive_index(bundle)

    def test_mobile_zip_is_stable_across_source_mtime_and_creation_order(self):
        source = self.root / "app"
        source.mkdir()
        (source / "z").write_bytes(b"last")
        (source / "a").write_bytes(b"first")
        first, second = self.root / "first.ipa", self.root / "second.ipa"
        packaging.zip_tree(source, first, "Payload/Runner.app")
        os.utime(source / "a", (100000, 100000))
        packaging.zip_tree(source, second, "Payload/Runner.app")
        self.assertEqual(first.read_bytes(), second.read_bytes())
        with zipfile.ZipFile(first) as bundle:
            self.assertEqual(bundle.namelist(), ["Payload/Runner.app/a", "Payload/Runner.app/z"])
            self.assertTrue(all(row.date_time == (1980, 1, 1, 0, 0, 0) for row in bundle.infolist()))

    def test_artifact_checksum_inventory_covers_all_regular_files(self):
        (self.output / "packages").mkdir()
        (self.output / "packages/file.ipa").write_bytes(b"package")
        (self.output / "SIGNING.txt").write_bytes(b"unsigned")
        packaging.write_checksums(self.output)
        expected = (f"{sha256(self.output / 'SIGNING.txt')}  SIGNING.txt\n"
                    f"{sha256(self.output / 'packages/file.ipa')}  packages/file.ipa\n")
        self.assertEqual((self.output / "SHA256SUMS").read_text(), expected)
        packaging.write_checksums(self.output)
        self.assertEqual((self.output / "SHA256SUMS").read_text(), expected)

    def test_relative_bundle_symlink_is_preserved_or_explicitly_unsupported_by_host(self):
        source = self.root / "bundle"
        source.mkdir()
        (source / "real").write_bytes(b"payload")
        try:
            (source / "link").symlink_to("real")
        except OSError:
            self.skipTest("The hosted user lacks symlink privileges")
        copied = self.root / "copied"
        expected = packaging.copy_bundle(source, copied)
        self.assertEqual(expected["link"], {"link": "real"})
        self.assertTrue((copied / "link").is_symlink())
        (source / "link").unlink()
        (source / "link").symlink_to("../outside")
        (self.root / "outside").write_bytes(b"outside")
        with self.assertRaisesRegex(RuntimeError, "escapes"):
            packaging.tree_entries(source)


class RuntimeArchiveTests(PackagingFixtures):
    def test_ohos_schema1_does_not_require_schema2_fields(self):
        manifest, assets, libraries = self.runtime()
        self.assertNotIn("platform", manifest)
        self.assertNotIn("architecture", manifest)
        entries = {"resources/rawfile/flutter_assets/" + name: data for name, data in assets.items()}
        entries.update({"libs/arm64-v8a/" + name: data for name, data in libraries.items()})
        with zipfile.ZipFile(self.zip_bytes(entries)) as bundle:
            result = packaging.verify_runtime_members(bundle, packaging.archive_index(bundle), self.root,
                     "ohos", "arm64", "resources/rawfile/flutter_assets/", "libs/arm64-v8a/")
        self.assertEqual(set(result), set(libraries))

    def test_tampered_ohos_library_fails_even_when_manifest_is_present(self):
        _, assets, libraries = self.runtime()
        entries = {"resources/rawfile/flutter_assets/" + name: data for name, data in assets.items()}
        entries.update({"libs/arm64-v8a/" + name: data for name, data in libraries.items()})
        entries["libs/arm64-v8a/libqfli_miri.so"] = b"tampered"
        with zipfile.ZipFile(self.zip_bytes(entries)) as bundle:
            with self.assertRaisesRegex(RuntimeError, "native library differs"):
                packaging.verify_runtime_members(bundle, packaging.archive_index(bundle), self.root,
                     "ohos", "arm64", "resources/rawfile/flutter_assets/", "libs/arm64-v8a/")

    def test_stale_guest_asset_fails(self):
        _, assets, libraries = self.runtime("android")
        entries = {"assets/flutter_assets/" + name: data for name, data in assets.items()}
        entries.update({"lib/arm64-v8a/" + name: data for name, data in libraries.items()})
        asset = next(name for name in entries if name.endswith(".bin"))
        entries[asset] = b"bad MIR"
        with zipfile.ZipFile(self.zip_bytes(entries)) as bundle:
            with self.assertRaisesRegex(RuntimeError, "runtime asset differs"):
                packaging.verify_runtime_members(bundle, packaging.archive_index(bundle), self.root,
                     "android", "arm64", "assets/flutter_assets/", "lib/arm64-v8a/")

    def test_wrong_ohos_native_host_is_not_inferred_from_filename(self):
        manifest, _, _ = self.runtime()
        manifest["nativeHost"] = "x86_64-unknown-linux-ohos"
        write_json(self.root / "assets/miri/manifest.ohos-arm64.json", manifest)
        with self.assertRaisesRegex(RuntimeError, "nativeHost"):
            packaging.runtime_manifest(self.root, "ohos", "arm64")

    def test_missing_runtime_backend_is_rejected(self):
        manifest, _, _ = self.runtime()
        manifest["nativeLibraries"] = manifest["nativeLibraries"][:2]
        write_json(self.root / "assets/miri/manifest.ohos-arm64.json", manifest)
        with self.assertRaisesRegex(RuntimeError, "codegen backend"):
            packaging.runtime_manifest(self.root, "ohos", "arm64")

    def test_armv7_is_an_explicit_blocker(self):
        with self.assertRaisesRegex(RuntimeError, "armeabi-v7a"):
            packaging.runtime_manifest(self.root, "android", "armv7")
        with self.assertRaisesRegex(RuntimeError, "three-ABI"):
            packaging.package_android(self.root, self.root, self.output, "all")

    def test_hap_and_real_app_use_source_identity_and_exact_nested_runtime_bytes(self):
        fixture = self.ohos_products()
        rows = self.package_ohos_fixture(fixture)
        self.assertEqual([kind for _, kind, _ in rows], ["hap", "app"])
        for path, kind, checks in rows:
            self.assertEqual(checks["bundleIdentifier"], "com.azurekiln.qfli.rust")
            self.assertNotEqual(checks["bundleIdentifier"], APP_ID)
            self.assertFalse(checks["signatureVerified"])
            self.assertFalse(checks["installVerified"])
            self.assertEqual(checks["sourceProductSha256"], sha256(path))
            self.assertEqual(checks["sourceProductSize"], path.stat().st_size)
            self.assertEqual(checks["ohosBuildIdentity"]["sourceCommit"], "a" * 40)
        self.assertEqual(rows[0][0].read_bytes(), fixture.nested_bytes)
        self.assertEqual(rows[0][0].read_bytes(), fixture.canonical.read_bytes())
        self.assertNotEqual(rows[0][0].read_bytes(), fixture.original_bytes)
        self.assertEqual(fixture.original.read_bytes(), fixture.original_bytes)
        self.assertEqual(fixture.manifest["ohosOriginalHap"], fixture.original_record)
        self.assertEqual(rows[1][0].read_bytes(), fixture.app.read_bytes())
        checks = rows[1][2]
        self.assertEqual(checks["embeddedHap"], {"file": fixture.nested_name,
                         "size": len(fixture.nested_bytes), "sha256": sha256(fixture.canonical),
                         "appSha256": sha256(fixture.app), "originalPayload": {
                             "originalPackInfoSha256": hashlib.sha256(fixture.entries["pack.info"]).hexdigest(),
                             "nestedPackInfoSha256": hashlib.sha256(json.dumps(fixture.pack_info).encode()).hexdigest()}})
        with zipfile.ZipFile(fixture.original) as original, zipfile.ZipFile(fixture.canonical) as canonical:
            self.assertNotEqual(original.namelist(), canonical.namelist())
            self.assertEqual({entry.compress_type for entry in original.infolist()}, {zipfile.ZIP_STORED})
            self.assertEqual({entry.compress_type for entry in canonical.infolist()}, {zipfile.ZIP_DEFLATED})
            self.assertNotEqual(original.read("pack.info"), canonical.read("pack.info"))
        record = fixture.manifest["ohosBuildProducts"]
        self.assertEqual(record["schemaVersion"], 2)
        self.assertEqual(set(record), {"schemaVersion", "source", "sourceCommit", "coreCommit", "flutterCommit",
                         "ohosSdk", "nativeRuntime", "bundleIdentifier", "sourceApp", "originalHap", "embeddedHap", "products"})
        self.assertEqual(record["source"], self.source)
        self.assertEqual(record["originalHap"], fixture.original_record)
        self.assertEqual(record["products"]["hap"]["path"], "build/ohos-packaging-inputs/canonical-unsigned.hap")
        self.assertEqual(checks["embeddedNativeOutputHashes"], rows[0][2]["nativeOutputHashes"])
        self.assertEqual(checks["packInfoSchemaEvidence"]["summary"], fixture.pack_info["summary"])
        self.assertEqual(checks["packInfoSchemaEvidence"]["packages"], fixture.pack_info["packages"])
        identity = packaging.ohos_app_identity(self.root)
        self.assertEqual(identity, {"bundleName": "com.azurekiln.qfli.rust",
                                   "versionCode": 1, "versionName": "1.0.0"})
        self.assertEqual(read_json(self.root / "ohos/AppScope/app.json5")["app"]["versionCode"], 1000000)
        self.assertEqual((self.root / "pubspec.yaml").read_text(encoding="utf-8"), "version: 1.0.0+1\n")
        packaged_identity = checks["packInfoSchemaEvidence"]["summary"]["app"]
        self.assertEqual(packaged_identity["bundleName"], identity["bundleName"])
        self.assertEqual(packaged_identity["version"], {
            "code": identity["versionCode"], "name": identity["versionName"]})
        self.assertEqual(fixture.runtime["schemaVersion"], 1)

    def test_ohos_version_code_uses_flutter_numeric_minimum(self):
        fixture = self.ohos_products()
        for version in ("1.0.0+0", "1.0.0"):
            with self.subTest(version=version):
                (self.root / "pubspec.yaml").write_text(f"version: {version}\n", encoding="utf-8")
                self.assertEqual(packaging.ohos_app_identity(self.root), {
                    "bundleName": "com.azurekiln.qfli.rust",
                    "versionCode": 1,
                    "versionName": "1.0.0",
                })

    def test_hap_identity_mismatches_report_expected_and_observed(self):
        fixture = self.ohos_products()
        source_entries = copy.deepcopy(fixture.entries)
        for name, field, value in (
                ("bundle", "bundleName", "other.bundle"),
                ("version_name", "versionName", "2.0.0"),
                ("version_code", "versionCode", 2)):
            with self.subTest(field=field):
                fixture.entries = copy.deepcopy(source_entries)
                module = json.loads(fixture.entries["module.json"])
                module["app"][field] = value
                fixture.entries["module.json"] = json.dumps(module).encode()
                fixture.hap.write_bytes(self.zip_bytes(fixture.entries).getvalue())
                with self.assertRaisesRegex(RuntimeError, "HAP application identity/version") as raised:
                    packaging.verify_ohos_hap(fixture.hap, self.root, self.output / "reports", "arm64")
                message = str(raised.exception)
                self.assertIn('"expected"', message)
                self.assertIn('"observed"', message)
                self.assertIn('"versionCode": 1', message)
                self.assertIn('"versionName": "1.0.0"', message)
                if field == "bundleName":
                    self.assertIn('"bundleName": "com.azurekiln.qfli.rust"', message)
                    self.assertIn('"bundleName": "other.bundle"', message)
                elif field == "versionCode":
                    self.assertIn('"versionCode": 2', message)
                else:
                    self.assertIn('"versionName": "2.0.0"', message)

    def test_pack_info_empty_and_semantic_mismatches_fail(self):
        fixture = self.ohos_products()
        valid = copy.deepcopy(fixture.pack_info)
        mutations = {
            "empty": lambda info: info.clear(),
            "bundle": lambda info: info["summary"]["app"].update(bundleName=APP_ID),
            "version_code": lambda info: info["summary"]["app"]["version"].update(code=2),
            "version_type": lambda info: info["summary"]["app"]["version"].update(code="1"),
            "version_name": lambda info: info["summary"]["app"]["version"].update(name="2.0.0"),
            "distro_type": lambda info: info["summary"]["modules"][0]["distro"].update(moduleType="feature"),
            "distro_name": lambda info: info["summary"]["modules"][0]["distro"].update(moduleName="other"),
            "missing_module": lambda info: info["summary"].update(modules=[]),
            "extra_module": lambda info: info["summary"]["modules"].append(info["summary"]["modules"][0]),
            "package_type": lambda info: info["packages"][0].update(moduleType="feature"),
            "package_name": lambda info: info["packages"][0].update(name="other-default"),
            "extra_package": lambda info: info["packages"].append(info["packages"][0]),
        }
        for name, mutate in mutations.items():
            with self.subTest(mutation=name):
                fixture.pack_info = copy.deepcopy(valid)
                mutate(fixture.pack_info)
                self.rewrite_ohos_app(fixture)
                # Exercise semantic verification with a byte-matching pair;
                # recording/reconciliation would correctly reject it earlier.
                fixture.canonical.write_bytes(fixture.nested_bytes)
                with self.assertRaisesRegex(RuntimeError, "pack.info") as raised:
                    packaging.verify_ohos_pair(fixture.canonical, fixture.app, self.root,
                                               self.output / "reports", "arm64",
                                               original_hap=fixture.original)
                if name in ("bundle", "version_code", "version_name"):
                    message = str(raised.exception)
                    self.assertIn('"expected"', message)
                    self.assertIn('"observed"', message)
                    self.assertIn('"code": 1', message)
                    self.assertIn('"name": "1.0.0"', message)
                    if name == "bundle":
                        self.assertIn('"bundleName": "com.azurekiln.qfli.rust"', message)
                        self.assertIn('"bundleName": "com.azurekiln.qfli.rustcore"', message)
                    elif name == "version_code":
                        self.assertIn('"code": 2', message)
                    else:
                        self.assertIn('"name": "2.0.0"', message)

    def test_app_rejects_missing_info_extra_hap_unsafe_and_wrong_nested_bytes(self):
        fixture = self.ohos_products(record=False)
        for mode in ("missing_info", "extra_hap", "wrong_bytes", "renamed", "nested_path", "traversal"):
            with self.subTest(mode=mode):
                fixture.nested_name = {"renamed": "other-default.hap", "nested_path": "payload/entry-default.hap",
                                       "traversal": "../entry-default.hap"}.get(mode, "entry-default.hap")
                changed_entries = {**fixture.entries, "pack.info": json.dumps(fixture.pack_info).encode(),
                                   "libs/arm64-v8a/libapp.so": b"changed!"}
                changed_hap = self.zip_bytes(changed_entries).getvalue()
                baseline = {**changed_entries, "libs/arm64-v8a/libapp.so": b"snapshot"}
                self.assertEqual(len(changed_hap), len(self.zip_bytes(baseline).getvalue()))
                self.rewrite_ohos_app(fixture, include_info=mode != "missing_info",
                                     nested_bytes=changed_hap if mode == "wrong_bytes" else None,
                                     extra={"second.hap": fixture.hap.read_bytes()} if mode == "extra_hap" else None)
                with self.assertRaises(RuntimeError):
                    self.reconcile_ohos_fixture(fixture)
                self.assertFalse(fixture.canonical.exists())
                self.assertEqual(list(fixture.canonical.parent.glob(".canonical-hap-*")), [])

    def test_substituted_valid_pair_is_not_rehashed_into_build_provenance(self):
        fixture = self.ohos_products()
        original_manifest = copy.deepcopy(fixture.manifest)
        original_record = read_json(self.output / "reports/ohos-build-products.json")
        changed = dict(fixture.entries)
        changed["libs/arm64-v8a/libapp.so"] = b"different-valid-Flutter-snapshot"
        changed["pack.info"] = json.dumps(fixture.pack_info).encode()
        self.rewrite_ohos_app(fixture, nested_bytes=self.zip_bytes(changed).getvalue())
        fixture.canonical.write_bytes(fixture.nested_bytes)
        # The replacement pair is structurally and semantically valid on its
        # own. Only the already-recorded build provenance rejects substitution.
        packaging.verify_ohos_pair(fixture.canonical, fixture.app, self.root, None, "arm64")
        with self.assertRaisesRegex(RuntimeError, "bytes differ from the build product record"):
            self.package_ohos_fixture(fixture)
        self.assertEqual(read_json(self.output / "manifest.json"), original_manifest)
        self.assertEqual(read_json(self.output / "reports/ohos-build-products.json"), original_record)

    def test_rehashed_pair_still_replays_the_independent_original_payload(self):
        fixture = self.ohos_products()
        changed = dict(fixture.entries)
        changed["libs/arm64-v8a/libapp.so"] = b"changed!"
        changed["pack.info"] = json.dumps(fixture.pack_info).encode()
        self.rewrite_ohos_app(fixture, nested_bytes=self.zip_bytes(changed).getvalue())
        fixture.canonical.write_bytes(fixture.nested_bytes)
        record = fixture.manifest["ohosBuildProducts"]
        # Deliberately refresh BOTH derived rows. The immutable original is the
        # only remaining trust anchor; generic libapp bytes have no runtime hash.
        for kind, path in (("hap", fixture.canonical), ("app", fixture.app)):
            record["products"][kind].update(size=path.stat().st_size, sha256=sha256(path))
        record["embeddedHap"].update(size=fixture.canonical.stat().st_size,
                                     sha256=sha256(fixture.canonical), appSha256=sha256(fixture.app))
        write_json(self.output / "manifest.json", fixture.manifest)
        write_json(self.output / "reports/ohos-build-products.json", record)
        with self.assertRaisesRegex(RuntimeError, "payload differs from the frozen original"):
            self.package_ohos_fixture(fixture)
        self.assertEqual(fixture.original.read_bytes(), fixture.original_bytes)
        self.assertEqual(fixture.manifest["ohosOriginalHap"], fixture.original_record)

    def test_ohos_canonical_must_stay_exact_even_for_equivalent_zip_payloads(self):
        fixture = self.ohos_products()
        entries = dict(fixture.entries)
        entries["pack.info"] = json.dumps(fixture.pack_info).encode()
        fixture.canonical.write_bytes(self.zip_bytes(entries).getvalue())
        self.assertNotEqual(fixture.canonical.read_bytes(), fixture.nested_bytes)
        record = fixture.manifest["ohosBuildProducts"]
        record["products"]["hap"].update(size=fixture.canonical.stat().st_size, sha256=sha256(fixture.canonical))
        record["embeddedHap"].update(size=fixture.canonical.stat().st_size, sha256=sha256(fixture.canonical))
        write_json(self.output / "manifest.json", fixture.manifest)
        write_json(self.output / "reports/ohos-build-products.json", record)
        with self.assertRaisesRegex(RuntimeError, "nested HAP (?:size differs|differs)"):
            self.package_ohos_fixture(fixture)
        self.assertEqual(fixture.original.read_bytes(), fixture.original_bytes)

    def test_ohos_package_rejects_other_installer_run_or_attempt_with_same_native_tuple(self):
        fixture = self.ohos_products()
        producer = copy.deepcopy(fixture.manifest["nativeRuntime"])
        for key, value in (("GITHUB_RUN_ID", "42"), ("GITHUB_RUN_ATTEMPT", "2")):
            with self.subTest(key=key), mock.patch.dict(os.environ, {key: value}):
                with self.assertRaisesRegex(RuntimeError, "consumer manifest source differs"):
                    self.package_ohos_fixture(fixture, self.root / ("stage-" + key))
            self.assertEqual(fixture.manifest["nativeRuntime"], producer)
        # Also reject a coherent replay of the old source tuple in every record
        # when this installer's environment has not changed.
        replay = copy.deepcopy(fixture.manifest)
        replay["source"]["runId"] = "999"
        replay["ohosOriginalHap"]["buildIdentity"]["source"]["runId"] = "999"
        replay["ohosBuildProducts"]["source"]["runId"] = "999"
        replay["ohosBuildProducts"]["originalHap"] = copy.deepcopy(replay["ohosOriginalHap"])
        write_json(self.output / "manifest.json", replay)
        write_json(self.output / "reports/ohos-build-products.json", replay["ohosBuildProducts"])
        with self.assertRaisesRegex(RuntimeError, "consumer manifest source differs"):
            self.package_ohos_fixture(fixture)

    def test_staging_copy_must_match_recorded_bytes(self):
        fixture = self.ohos_products()
        original = packaging.shutil.copy2

        def corrupt(source, destination, *args, **kwargs):
            result = original(source, destination, *args, **kwargs)
            if Path(destination).suffix == ".app":
                Path(destination).write_bytes(b"substituted staged app")
            return result

        with mock.patch.object(packaging.shutil, "copy2", side_effect=corrupt):
            with self.assertRaisesRegex(RuntimeError, "Runtime file hash differs"):
                self.package_ohos_fixture(fixture)

    def test_ohos_package_metadata_member_and_expansion_bounds(self):
        fixture = self.ohos_products()
        for name, value in (("MAX_OHOS_METADATA_BYTES", 1), ("MAX_OHOS_ARCHIVE_MEMBERS", 1),
                            ("MAX_OHOS_PACKAGE_BYTES", 1)):
            with self.subTest(bound=name), mock.patch.object(packaging, name, value):
                with self.assertRaisesRegex(RuntimeError, "bound"):
                    self.package_ohos_fixture(fixture, self.root / ("stage-" + name))

    def test_ohos_reconciliation_streams_nested_hap_once_without_whole_file_reads(self):
        fixture = self.ohos_products(record=False)
        archive_open = zipfile.ZipFile.open
        read_bytes = Path.read_bytes
        nested_reads = []

        def open_member(bundle, name, *args, **kwargs):
            member = name.filename if isinstance(name, zipfile.ZipInfo) else name
            stream = archive_open(bundle, name, *args, **kwargs)
            if Path(bundle.filename) == fixture.app and member.lower().endswith(".hap"):
                nested_reads.append(member)
                read_chunk = stream.read

                def bounded_chunk(size=-1, *arguments, **keywords):
                    self.assertGreaterEqual(size, 0, "Production requested the whole nested HAP")
                    self.assertLessEqual(size, 1024 * 1024, "Production exceeded its streaming chunk bound")
                    return read_chunk(size, *arguments, **keywords)

                stream.read = bounded_chunk
            return stream

        def bounded_read(path):
            self.assertNotIn(path.suffix, (".hap", ".app"), "Production buffered an entire OHOS archive")
            self.assertFalse(path.name.startswith(".canonical-hap-"), "Production buffered the streamed temporary")
            return read_bytes(path)

        with mock.patch.object(zipfile.ZipFile, "open", new=open_member), \
                mock.patch.object(Path, "read_bytes", new=bounded_read):
            evidence = self.reconcile_ohos_fixture(fixture)
        # The production-only read guards have exited. These assertions may
        # read the tiny fixture ZIPs without exercising bounded_read.
        self.assertEqual(nested_reads, [fixture.nested_name])
        self.assertEqual(evidence["embeddedHap"]["sha256"], sha256(fixture.canonical))
        self.assertEqual(fixture.canonical.read_bytes(), fixture.nested_bytes)
        self.assertEqual(fixture.original.read_bytes(), fixture.original_bytes)
        self.assertEqual(list(fixture.canonical.parent.glob(".canonical-hap-*")), [])

    def test_ohos_reconciliation_allows_root_pack_info_insertion(self):
        fixture = self.ohos_products(original_pack_info=False)
        rows = self.package_ohos_fixture(fixture)
        self.assertEqual(rows[0][0].read_bytes(), fixture.nested_bytes)
        self.assertEqual(fixture.original.read_bytes(), fixture.original_bytes)
        with zipfile.ZipFile(fixture.original) as original:
            self.assertNotIn("pack.info", original.namelist())
        self.assertIsNone(rows[1][2]["embeddedHap"]["originalPayload"]["originalPackInfoSha256"])
        self.assertEqual(rows[1][2]["embeddedHap"]["originalPayload"]["nestedPackInfoSha256"],
                         hashlib.sha256(json.dumps(fixture.pack_info).encode()).hexdigest())

    def test_ohos_reconciliation_rejects_non_pack_info_payload_changes(self):
        fixture = self.ohos_products(record=False)
        baseline = {**fixture.entries, "pack.info": json.dumps(fixture.pack_info).encode()}
        baseline_bytes = self.zip_bytes(baseline).getvalue()
        mutations = {
            "same_size_snapshot": ("libs/arm64-v8a/libapp.so", b"changed!"),
            "same_size_native": ("libs/arm64-v8a/libqfli_miri.so", b"ADAPTER"),
            "added_file": ("resources/extra.txt", b"unexpected"),
            "nested_pack_info_is_not_exempt": ("resources/pack.info", b"not the root exception"),
            "missing_file": ("resources/base.txt", None),
        }
        for name, (member, replacement) in mutations.items():
            with self.subTest(mutation=name):
                entries = dict(baseline)
                if replacement is None:
                    entries.pop(member)
                else:
                    entries[member] = replacement
                changed = self.zip_bytes(entries).getvalue()
                if name.startswith("same_size"):
                    self.assertEqual(len(changed), len(baseline_bytes))
                self.rewrite_ohos_app(fixture, nested_bytes=changed)
                with self.assertRaisesRegex(RuntimeError, "(?:payload differs|regular-member paths differ|native library differs)"):
                    self.reconcile_ohos_fixture(fixture)
                self.assertFalse(fixture.canonical.exists())
                self.assertEqual(list(fixture.canonical.parent.glob(".canonical-hap-*")), [])
                self.assertEqual(fixture.original.read_bytes(), fixture.original_bytes)
                self.assertEqual(fixture.manifest["ohosOriginalHap"], fixture.original_record)

    def test_ohos_root_and_nested_pack_info_must_match_exact_bytes(self):
        fixture = self.ohos_products(record=False)
        # The JSON has identical semantics; the allowed exception still binds
        # exact root/nested bytes, not a normalized JSON representation.
        entries = dict(fixture.entries)
        entries["pack.info"] = json.dumps(fixture.pack_info, indent=2).encode()
        self.rewrite_ohos_app(fixture, nested_bytes=self.zip_bytes(entries).getvalue())
        with self.assertRaisesRegex(RuntimeError, "root and nested HAP pack.info bytes differ"):
            self.reconcile_ohos_fixture(fixture)
        self.assertFalse(fixture.canonical.exists())
        self.assertEqual(list(fixture.canonical.parent.glob(".canonical-hap-*")), [])
        self.assertEqual(fixture.original.read_bytes(), fixture.original_bytes)

    def test_ohos_zip_safety_is_checked_at_each_archive_layer(self):
        fixture = self.ohos_products(record=False)
        clean_original = fixture.original_bytes
        clean_nested = fixture.nested_bytes
        clean_app = fixture.app.read_bytes()
        for layer in ("original", "nested", "app"):
            for mutation in ("traversal", "absolute", "backslash", "nul", "duplicate", "case", "link", "special", "encrypted", "type"):
                with self.subTest(layer=layer, mutation=mutation):
                    fixture.original.write_bytes(clean_original)
                    fixture.app.write_bytes(clean_app)
                    entries = ([(fixture.nested_name, clean_nested), ("pack.info", json.dumps(fixture.pack_info).encode())]
                               if layer == "app" else list(fixture.entries.items()))
                    if layer == "nested":
                        entries = [(name, json.dumps(fixture.pack_info).encode() if name == "pack.info" else data)
                                   for name, data in entries]
                    if mutation in ("traversal", "absolute", "backslash"):
                        entries.append(({"traversal": "../escape", "absolute": "/escape",
                                         "backslash": "a/escape"}[mutation], b"x"))
                    elif mutation == "nul":
                        entries.append(("nul-fixture", b"x"))
                    elif mutation == "duplicate":
                        entries.append(entries[0])
                    elif mutation == "case":
                        entries.extend([("Collision", b"one"), ("collision", b"two")])
                    elif mutation in ("link", "special", "type"):
                        info = zipfile.ZipInfo("unsafe-member")
                        info.create_system = 3
                        mode = {"link": stat.S_IFLNK, "special": stat.S_IFIFO, "type": stat.S_IFDIR}[mutation]
                        info.external_attr = (mode | 0o755) << 16
                        entries.append((info, b"target"))
                    else:
                        entries.append(("encrypted-fixture", b"x"))
                    with mock.patch("warnings.warn"):
                        changed = self.zip_bytes(entries).getvalue()
                    if mutation == "backslash":
                        # Windows ZipInfo normalizes backslashes while writing.
                        # Change both serialized headers, preserving their size.
                        safe_name, unsafe_name = b"a/escape", b"a\\escape"
                        self.assertEqual(len(safe_name), len(unsafe_name))
                        self.assertEqual(changed.count(safe_name), 2)
                        self.assertNotIn(unsafe_name, changed)
                        changed = changed.replace(safe_name, unsafe_name)
                        self.assertEqual(changed.count(unsafe_name), 2)
                        self.assertNotIn(safe_name, changed)
                        with zipfile.ZipFile(io.BytesIO(changed)) as archive:
                            self.assertEqual(sum(row.orig_filename == "a\\escape"
                                                 for row in archive.infolist()), 1)
                    if mutation == "nul":
                        changed = changed.replace(b"nul-fixture", b"nul\x00fixture")
                    if mutation == "encrypted":
                        # zipfile does not write encrypted fixtures. Change the
                        # flag on the actual central and local headers instead.
                        payload = bytearray(changed)
                        with zipfile.ZipFile(io.BytesIO(changed)) as archive:
                            offset = archive.start_dir
                            for row in archive.infolist():
                                local = row.header_offset + 6
                                payload[local:local + 2] = (int.from_bytes(payload[local:local + 2], "little") | 1).to_bytes(2, "little")
                                payload[offset + 8:offset + 10] = (int.from_bytes(payload[offset + 8:offset + 10], "little") | 1).to_bytes(2, "little")
                                offset += 46 + len(row.filename.encode()) + len(row.extra) + len(row.comment)
                        changed = bytes(payload)
                    if layer == "original":
                        fixture.original.write_bytes(changed)
                    elif layer == "nested":
                        self.rewrite_ohos_app(fixture, nested_bytes=changed)
                    else:
                        fixture.app.write_bytes(changed)
                    with self.assertRaises(RuntimeError):
                        self.reconcile_ohos_fixture(fixture)
                    self.assertFalse(fixture.canonical.exists())
                    self.assertEqual(list(fixture.canonical.parent.glob(".canonical-hap-*")), [])
        fixture.original.write_bytes(clean_original)
        self.assertEqual(fixture.manifest["ohosOriginalHap"], fixture.original_record)

    def test_ohos_archive_bounds_cover_each_layer_without_giant_fixtures(self):
        fixture = self.ohos_products(record=False)
        # Inspect the actual original, APP member and outer APP. Safety tests
        # above also prove that reconciliation applies this index to all three.
        layers = {"original": fixture.original.read_bytes(), "nested": fixture.nested_bytes,
                  "app": fixture.app.read_bytes()}
        self.assertEqual(packaging.MAX_OHOS_ARCHIVE_MEMBERS, 30000)
        self.assertEqual(packaging.MAX_OHOS_METADATA_BYTES, 1024**2)
        for layer, data in layers.items():
            with zipfile.ZipFile(io.BytesIO(data)) as bundle:
                infos = bundle.infolist()
                bounds = {"MAX_OHOS_ARCHIVE_MEMBERS": len(infos),
                          "MAX_OHOS_PACKAGE_BYTES": sum(row.file_size for row in infos if not row.is_dir()),
                          "MAX_OHOS_METADATA_BYTES": len(bundle.comment) + sum(
                              len(row.filename.encode("utf-8")) + len(row.extra) + len(row.comment) + 46
                              for row in infos)}
                for bound, exact in bounds.items():
                    with self.subTest(bound=bound, layer=layer):
                        with mock.patch.object(packaging, bound, exact - 1):
                            with self.assertRaisesRegex(RuntimeError, "bound"):
                                packaging.ohos_archive_index(bundle)
                        with mock.patch.object(packaging, bound, exact):
                            self.assertEqual(len(packaging.ohos_archive_index(bundle)), len(infos))
        with zipfile.ZipFile(self.zip_bytes({"pack.info": b"x" * 128})) as bundle:
            with mock.patch.object(packaging, "MAX_OHOS_METADATA_BYTES", 127):
                with self.assertRaisesRegex(RuntimeError, "bound"):
                    packaging.ohos_archive_file(bundle, packaging.archive_index(bundle), "pack.info")

    def test_ohos_three_retained_inputs_share_one_four_gib_budget(self):
        fixture = self.ohos_products(record=False)
        self.assertEqual(packaging.MAX_OHOS_PACKAGE_BYTES, 4 * 1024**3)
        total = fixture.original.stat().st_size + fixture.app.stat().st_size + len(fixture.nested_bytes)
        self.assertTrue(all(size < total - 1 for size in (
            fixture.original.stat().st_size, fixture.app.stat().st_size, len(fixture.nested_bytes))))
        with mock.patch.object(packaging, "MAX_OHOS_PACKAGE_BYTES", total - 1):
            with self.assertRaisesRegex(RuntimeError, "retained inputs.*4 GiB bound"):
                self.reconcile_ohos_fixture(fixture)
        self.assertFalse(fixture.canonical.exists())
        self.assertEqual(list(fixture.canonical.parent.glob(".canonical-hap-*")), [])
        with mock.patch.object(packaging, "MAX_OHOS_PACKAGE_BYTES", total):
            self.reconcile_ohos_fixture(fixture)
        self.assertEqual(fixture.canonical.read_bytes(), fixture.nested_bytes)
        self.assertEqual(fixture.original.read_bytes(), fixture.original_bytes)

    def test_ios_records_transformed_final_native_hashes_but_still_checks_guest(self):
        _, assets, libraries = self.runtime("ios")
        prefix = "Payload/Runner.app/Frameworks/"
        entries = {prefix + "App.framework/flutter_assets/" + name: data for name, data in assets.items()}
        entries.update({prefix + name: data + b"ad-hoc-signature-change" for name, data in libraries.items()})
        with zipfile.ZipFile(self.zip_bytes(entries)) as bundle:
            result = packaging.verify_runtime_members(bundle, packaging.archive_index(bundle), self.root,
                     "ios", "arm64", prefix + "App.framework/flutter_assets/", prefix,
                     transformed_native=True)
        self.assertEqual(result["qfli_miri.framework/qfli_miri"],
                         hashlib.sha256(b"adapterad-hoc-signature-change").hexdigest())

    def test_ios_lipo_input_precedes_the_architecture_list_and_failure_stops_packaging(self):
        source = self.root / "build/ios/iphoneos/Runner.app"
        source.mkdir(parents=True)
        executable = source / "Runner"
        executable.write_bytes(b"fixture")
        (source / "Info.plist").write_bytes(plistlib.dumps(
            {"CFBundleIdentifier": APP_ID, "CFBundleExecutable": "Runner"}))
        with mock.patch.object(packaging, "run", side_effect=RuntimeError("wrong architecture")) as command, \
                mock.patch.object(packaging, "runtime_manifest") as runtime:
            with self.assertRaisesRegex(RuntimeError, "wrong architecture"):
                packaging.package_ios(self.root, self.root, self.output, "arm64")
        command.assert_called_once_with(
            ["xcrun", "lipo", executable, "-verify_arch", "arm64"], self.output / "ios-arch.log")
        runtime.assert_not_called()

    def test_android_rejects_extra_abi_before_external_tools(self):
        apk = self.root / "bad.apk"
        apk.write_bytes(self.zip_bytes({"lib/arm64-v8a/libapp.so": b"arm64",
                                       "lib/x86_64/libapp.so": b"x64"}).getvalue())
        with mock.patch.object(packaging, "run") as command:
            with self.assertRaisesRegex(RuntimeError, "ABI set"):
                packaging.verify_android(apk, self.root, "arm64", self.output)
        command.assert_not_called()


class DesktopContractTests(PackagingFixtures):
    def bundle(self, platform):
        folder = (self.root / "build/linux/x64/release/bundle" if platform == "linux"
                  else self.root / "build/windows/x64/runner/Release")
        files = (["qfli_rust", "lib/libflutter_linux_gtk.so", "data/icudtl.dat"]
                 if platform == "linux" else ["qfli_rust.exe", "flutter_windows.dll", "data/icudtl.dat"])
        for relative in files:
            path = folder / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"fixture")
        (folder / "data/flutter_assets").mkdir()
        return folder

    def test_desktop_bundle_requires_engine_and_assets(self):
        for platform in ("linux", "windows"):
            folder = self.bundle(platform)
            self.assertEqual(packaging.desktop_bundle(self.root, platform, "x64"), folder)
            (folder / "data/icudtl.dat").unlink()
            with self.assertRaisesRegex(RuntimeError, "icudtl"):
                packaging.desktop_bundle(self.root, platform, "x64")

    def test_windows_rejects_non_pe_before_inno_or_installer(self):
        self.bundle("windows")
        with mock.patch.object(packaging, "run") as command:
            with self.assertRaisesRegex(RuntimeError, "not PE"):
                packaging.package_windows(self.root, self.root, self.output, "x64")
        command.assert_not_called()

    def test_windows_wait_uses_start_process_wait_without_launching_app(self):
        with mock.patch.object(packaging, "run", return_value="") as command:
            packaging.windows_wait(["C:/path with space/setup.exe", "/DIR=C:/path with space/app", "/VERYSILENT"],
                                   self.output / "installer.log")
        arguments = command.call_args.args[0]
        self.assertEqual(arguments[:4], ["pwsh", "-NoProfile", "-NonInteractive", "-Command"])
        self.assertIn("Start-Process", arguments[4])
        self.assertIn("-Wait -PassThru", arguments[4])
        self.assertIn("setup.exe", arguments[4])

    def test_macos_verifies_architecture_signature_and_ad_hoc_state(self):
        app = self.root / "Test.app"
        (app / "Contents/MacOS").mkdir(parents=True)
        (app / "Contents/MacOS/qfli_rust").write_bytes(b"fixture")
        (app / "Contents/Info.plist").write_bytes(plistlib.dumps(
            {"CFBundleIdentifier": APP_ID, "CFBundleExecutable": "qfli_rust"}))
        executable = app / "Contents/MacOS/qfli_rust"
        for arch, expected in (("arm64", "arm64"), ("x64", "x86_64")):
            with self.subTest(arch=arch), \
                    mock.patch.object(packaging, "run", side_effect=["", "", "Signature=adhoc\n"]) as command:
                packaging.verify_macos(app, arch, self.output, "fixture")
            calls = [call.args[0] for call in command.call_args_list]
            self.assertEqual(calls[0], ["xcrun", "lipo", executable, "-verify_arch", expected])
            self.assertEqual(calls[1][:4], ["codesign", "--verify", "--deep", "--strict"])
        with mock.patch.object(packaging, "run", side_effect=RuntimeError("wrong architecture")) as command:
            with self.assertRaisesRegex(RuntimeError, "wrong architecture"):
                packaging.verify_macos(app, "arm64", self.output, "fixture")
        command.assert_called_once_with(
            ["xcrun", "lipo", executable, "-verify_arch", "arm64"], self.output / "macos-arch-fixture.log")
        with mock.patch.object(packaging, "run", side_effect=["", "", "Authority=Developer ID"]):
            with self.assertRaisesRegex(RuntimeError, "ad hoc"):
                packaging.verify_macos(app, "x64", self.output, "fixture")

    def test_apple_info_rejects_another_bundle_id(self):
        app = self.root / "Test.app"
        app.mkdir()
        (app / "Info.plist").write_bytes(plistlib.dumps(
            {"CFBundleIdentifier": "other.app", "CFBundleExecutable": "Runner"}))
        with self.assertRaisesRegex(RuntimeError, "identifier"):
            packaging.app_info(app, "ios")


class PublicationTests(PackagingFixtures):
    def test_actual_ohos_pair_passes_full_finalizer_and_bad_pair_never_survives(self):
        fixture = self.ohos_products()
        fixture.manifest["completedStages"] = ["init", "preflight", "verify-core", "setup-ohos", "setup-flutter",
                                               "resolve-runtime", "install-runtime", "build"]
        args = SimpleNamespace(output=self.output, platform="ohos", arch="arm64", job_status="success")
        for mode in ("success", "wrong_format", "missing_app", "extra", "changed_app"):
            with self.subTest(mode=mode), mock.patch.object(packaging.sys, "platform", "linux"), \
                    mock.patch.object(app_build, "ROOT", self.root), \
                    mock.patch.object(app_build, "git_value", side_effect=lambda root, *args: fixture.objects[args[-1][5:]]), \
                    mock.patch.object(app_build, "step_summary"):
                write_json(self.output / "manifest.json", fixture.manifest)
                rows = packaging.package_target("ohos", "arm64", self.output, root=self.root)
                self.assertEqual({row["format"] for row in rows}, {"hap", "app"})
                manifest = read_json(self.output / "manifest.json")
                if mode == "wrong_format":
                    report = read_json(self.output / "reports/packages.json")
                    next(row for row in report["packages"] if row["format"] == "app")["format"] = "hap"
                    write_json(self.output / "reports/packages.json", report)
                elif mode == "missing_app":
                    (self.output / "packages" / PACKAGE_NAMES["ohos", "arm64"][1]).unlink()
                elif mode == "extra":
                    (self.output / "packages/extra.app").write_bytes(b"not-declared")
                elif mode == "changed_app":
                    (self.output / "packages" / PACKAGE_NAMES["ohos", "arm64"][1]).write_bytes(b"substituted")
                if mode != "success":
                    with self.assertRaises(RuntimeError):
                        app_build.finalize(args, manifest)
                    self.assertEqual(manifest["status"], "failed")
                    self.assertEqual(manifest["packages"], [])
                    self.assertFalse((self.output / "packages").exists())
                    self.assertFalse((self.output / "reports/packages.json").exists())
                    self.assertFalse((self.output / ".verified-packages").exists())
                    self.assertNotIn("packages/", (self.output / "SHA256SUMS").read_text())
                else:
                    with mock.patch.object(packaging, "verify_ohos_pair", wraps=packaging.verify_ohos_pair) as pair_verifier:
                        app_build.finalize(args, manifest)
                    published = (self.output / "packages" / PACKAGE_NAMES["ohos", "arm64"][0],
                                 self.output / "packages" / PACKAGE_NAMES["ohos", "arm64"][1])
                    self.assertTrue(any(call.args[:2] == published
                                        and call.kwargs.get("original_hap") == fixture.original
                                        for call in pair_verifier.call_args_list))
                    self.assertEqual(manifest["status"], "success")
                    self.assertEqual(len(manifest["packages"]), 2)
                    for row in manifest["packages"]:
                        self.assertFalse(row["deviceReady"])
                        self.assertFalse(row["signatureVerified"])
                        self.assertEqual(row["signing"], SIGNING["ohos"])
                    sums = (self.output / "SHA256SUMS").read_text()
                    self.assertIn(sha256(self.output / "manifest.json"), sums)
                    for name in PACKAGE_NAMES["ohos", "arm64"]:
                        self.assertIn("packages/" + name, sums)
                self.assertFalse(manifest["deviceReady"])
                self.assertEqual(manifest["deviceTests"], "not_run")
                self.assertFalse(manifest["applicationUiVerified"])
        note = packaging.signing_note("ohos")
        self.assertIn("Unsigned HAP and APP build products", note)
        self.assertIn("ZIP verification is not signature verification", note)
        self.assertIn("Device ready: false", note)

    def test_ohos_changed_build_product_revokes_both_packages_and_stale_report(self):
        fixture = self.ohos_products()
        fixture.pack_info = {}
        self.rewrite_ohos_app(fixture)
        stale = self.output / "packages/stale.hap"
        stale.parent.mkdir()
        stale.write_bytes(b"old package")
        write_json(self.output / "reports/packages.json", {"packages": ["stale"]})
        with mock.patch.object(packaging.sys, "platform", "linux"), \
                mock.patch.object(app_build, "git_value", side_effect=lambda root, *args: fixture.objects[args[-1][5:]]):
            with self.assertRaisesRegex(RuntimeError, "bytes differ from the build product record"):
                packaging.package_target("ohos", "arm64", self.output, root=self.root)
        result = read_json(self.output / "manifest.json")
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["packages"], [])
        self.assertNotIn("package", result["completedStages"])
        self.assertFalse((self.output / "packages").exists())
        self.assertFalse((self.output / "reports/packages.json").exists())
        self.assertNotIn("packages/", (self.output / "SHA256SUMS").read_text())

    def test_ohos_finalizer_rechecks_original_derived_records_and_installer_tuple(self):
        base = self.root
        modes = ("original_bytes", "canonical_bytes", "app_bytes", "original_record", "canonical_record",
                 "app_record", "embedded_record", "package_original", "package_identity", "package_embedded",
                 "installer_run", "installer_attempt", "rehashed_pair")
        for mode in modes:
            root = base / mode
            with self.subTest(mode=mode), mock.patch.object(self, "root", root), \
                    mock.patch.object(self, "output", root / "build/app-artifacts/app-installer-ohos-arm64"):
                self.output.mkdir(parents=True)
                fixture = self.ohos_products()
                fixture.manifest["completedStages"] = ["init", "preflight", "verify-core", "setup-ohos", "setup-flutter",
                                                       "resolve-runtime", "install-runtime", "build"]
                write_json(self.output / "manifest.json", fixture.manifest)
                args = SimpleNamespace(output=self.output, platform="ohos", arch="arm64", job_status="success")
                with mock.patch.object(packaging.sys, "platform", "linux"), \
                        mock.patch.object(app_build, "ROOT", self.root), \
                        mock.patch.object(app_build, "git_value", side_effect=lambda root, *args: fixture.objects[args[-1][5:]]), \
                        mock.patch.object(app_build, "step_summary"):
                    packaging.package_target("ohos", "arm64", self.output, root=self.root)
                    manifest = read_json(self.output / "manifest.json")
                    record = manifest["ohosBuildProducts"]
                    report = read_json(self.output / "reports/packages.json")
                    environment = {}
                    if mode.endswith("_bytes"):
                        path = {"original_bytes": fixture.original, "canonical_bytes": fixture.canonical,
                                "app_bytes": fixture.app}[mode]
                        data = bytearray(path.read_bytes())
                        data[-1] ^= 1
                        path.write_bytes(data)
                    elif mode.endswith("_record"):
                        if mode == "original_record":
                            record["originalHap"]["sha256"] = "0" * 64
                            manifest["ohosOriginalHap"] = copy.deepcopy(record["originalHap"])
                        elif mode == "embedded_record":
                            record["embeddedHap"]["appSha256"] = "0" * 64
                        else:
                            kind = "hap" if mode == "canonical_record" else "app"
                            record["products"][kind]["sha256"] = "0" * 64
                    elif mode.startswith("package_"):
                        row = next(row for row in report["packages"] if row["format"] == "app")
                        if mode == "package_original":
                            row["originalHap"]["sha256"] = "0" * 64
                        elif mode == "package_identity":
                            row["ohosBuildIdentity"]["source"]["runId"] = "999"
                        else:
                            row["embeddedHap"]["originalPayload"] = {}
                    elif mode.startswith("installer_"):
                        environment = {"GITHUB_RUN_ID": "42"} if mode == "installer_run" else {"GITHUB_RUN_ATTEMPT": "2"}
                    else:
                        changed = dict(fixture.entries)
                        changed["libs/arm64-v8a/libapp.so"] = b"changed!"
                        changed["pack.info"] = json.dumps(fixture.pack_info).encode()
                        self.rewrite_ohos_app(fixture, nested_bytes=self.zip_bytes(changed).getvalue())
                        fixture.canonical.write_bytes(fixture.nested_bytes)
                        for kind, path in (("hap", fixture.canonical), ("app", fixture.app)):
                            product = record["products"][kind]
                            product.update(size=path.stat().st_size, sha256=sha256(path))
                            row = next(row for row in report["packages"] if row["format"] == kind)
                            (self.output / "packages" / row["file"]).write_bytes(path.read_bytes())
                            row.update(size=product["size"], sha256=product["sha256"],
                                       sourceProductSize=product["size"], sourceProductSha256=product["sha256"])
                        record["embeddedHap"].update(size=fixture.canonical.stat().st_size,
                                                    sha256=sha256(fixture.canonical), appSha256=sha256(fixture.app))
                        next(row for row in report["packages"] if row["format"] == "app")["embeddedHap"] = copy.deepcopy(record["embeddedHap"])
                    write_json(self.output / "manifest.json", manifest)
                    write_json(self.output / "reports/ohos-build-products.json", record)
                    write_json(self.output / "reports/packages.json", report)
                    expected = ("payload differs from the frozen original" if mode == "rehashed_pair"
                                else "consumer manifest source differs" if mode.startswith("installer_") else ".*")
                    with mock.patch.dict(os.environ, environment):
                        with self.assertRaisesRegex(RuntimeError, expected):
                            app_build.finalize(args, manifest)
                self.assertEqual(manifest["status"], "failed")
                self.assertEqual(manifest["packages"], [])
                self.assertEqual(manifest["packageStatus"], "failed")
                self.assertFalse((self.output / "packages").exists())
                self.assertFalse((self.output / ".verified-packages").exists())
                self.assertFalse((self.output / "reports/packages.json").exists())
                self.assertNotIn("packages/", (self.output / "SHA256SUMS").read_text())
                self.assertEqual(list(base.glob("qfli-package-*")), [])
                self.assertTrue(fixture.original.exists())
                self.assertTrue((self.output / "reports/ohos-build-products.json").exists())
                if mode != "original_bytes":
                    self.assertEqual(fixture.original.read_bytes(), fixture.original_bytes)

    def test_ohos_finalizer_archive_errors_revoke_previously_successful_packages(self):
        base = self.root
        for error_type in (zipfile.BadZipFile, zlib.error, EOFError):
            root = base / error_type.__name__
            with self.subTest(error=error_type.__name__), mock.patch.object(self, "root", root), \
                    mock.patch.object(self, "output", root / "build/app-artifacts/app-installer-ohos-arm64"):
                self.output.mkdir(parents=True)
                fixture = self.ohos_products()
                fixture.manifest["completedStages"] = ["init", "preflight", "verify-core", "setup-ohos", "setup-flutter",
                                                       "resolve-runtime", "install-runtime", "build"]
                write_json(self.output / "manifest.json", fixture.manifest)
                args = SimpleNamespace(output=self.output, platform="ohos", arch="arm64", job_status="success")
                with mock.patch.object(packaging.sys, "platform", "linux"), \
                        mock.patch.object(app_build, "ROOT", self.root), \
                        mock.patch.object(app_build, "git_value", side_effect=lambda root, *args: fixture.objects[args[-1][5:]]), \
                        mock.patch.object(app_build, "step_summary"):
                    packaging.package_target("ohos", "arm64", self.output, root=self.root)
                    manifest = read_json(self.output / "manifest.json")
                    app_build.finalize(args, manifest)
                    self.assertEqual(read_json(self.output / "manifest.json")["status"], "success")
                    report = read_json(self.output / "reports/packages.json")
                    if error_type is zipfile.BadZipFile:
                        # A real truncated APP retains only its ZIP signature.
                        # Refresh byte records, not source or original evidence,
                        # so the finalizer reaches ZIP parsing rather than hashes.
                        fixture.app.write_bytes(fixture.app.read_bytes()[:4])
                        product = manifest["ohosBuildProducts"]["products"]["app"]
                        product.update(size=fixture.app.stat().st_size, sha256=sha256(fixture.app))
                        manifest["ohosBuildProducts"]["embeddedHap"]["appSha256"] = product["sha256"]
                        row = next(row for row in report["packages"] if row["format"] == "app")
                        (self.output / "packages" / row["file"]).write_bytes(fixture.app.read_bytes())
                        row.update(size=product["size"], sha256=product["sha256"],
                                   sourceProductSize=product["size"], sourceProductSha256=product["sha256"])
                        row["embeddedHap"]["appSha256"] = product["sha256"]
                        manifest["packages"] = copy.deepcopy(report["packages"])
                        write_json(self.output / "manifest.json", manifest)
                        write_json(self.output / "reports/ohos-build-products.json", manifest["ohosBuildProducts"])
                        write_json(self.output / "reports/packages.json", report)
                        with self.assertRaises(zipfile.BadZipFile) as raised:
                            app_build.validate_packages(args)
                        message = str(raised.exception)
                    else:
                        message = "controlled OHOS archive read failure"
                    pending = self.output / ".verified-packages"
                    pending.mkdir()
                    (pending / "partial.app").write_bytes(b"partial publication")
                    with mock.patch.object(app_build, "validate_packages", wraps=app_build.validate_packages) as validator, \
                            mock.patch.object(packaging, "verify_ohos_pair", wraps=packaging.verify_ohos_pair) as pair:
                        if error_type is zipfile.BadZipFile:
                            with self.assertRaises(RuntimeError) as failed:
                                app_build.finalize(args, manifest)
                        else:
                            # Exercise decompression/stream failures at the real
                            # ZIP member-read boundary after every hash gate.
                            with mock.patch.object(zipfile.ZipExtFile, "read", side_effect=error_type(message)) as read:
                                with self.assertRaises(RuntimeError) as failed:
                                    app_build.finalize(args, manifest)
                            read.assert_called_once()
                        self.assertEqual(str(failed.exception), message)
                        validator.assert_called_once_with(args)
                        pair.assert_called_once()
                        self.assertEqual(pair.call_args.args[:2], (fixture.canonical, fixture.app))
                        self.assertEqual(pair.call_args.kwargs["original_hap"], fixture.original)
                self.assertEqual(manifest["status"], "failed")
                self.assertEqual(manifest["packageStatus"], "failed")
                self.assertEqual(manifest["packages"], [])
                self.assertEqual(manifest["stage"], "finalize")
                self.assertIn(message, manifest["error"])
                self.assertEqual(read_json(self.output / "manifest.json"), manifest)
                for name in ("packages", ".verified-packages", "reports/packages.json"):
                    self.assertFalse((self.output / name).exists(), name)
                for name in PACKAGE_NAMES["ohos", "arm64"]:
                    self.assertFalse((self.output / "packages" / name).exists(), name)
                sums = (self.output / "SHA256SUMS").read_text()
                self.assertNotIn("packages/", sums)
                self.assertIn(sha256(self.output / "manifest.json"), sums)
                self.assertEqual(fixture.original.read_bytes(), fixture.original_bytes)
                self.assertEqual(manifest["ohosOriginalHap"], fixture.original_record)

    def fake_packager(self, root, stage, reports, arch):
        path = stage / PACKAGE_NAMES[("ios", arch)][0]
        path.write_bytes(b"verified IPA fixture")
        return [(path, "ipa", {"validation": ["fixture-only"], "installVerified": False})]

    def test_success_is_stage_success_not_overall_or_device_success(self):
        original = self.initialize()
        with mock.patch.object(packaging.sys, "platform", "darwin"), \
                mock.patch.dict(packaging.PACKAGERS, {"ios": self.fake_packager}):
            rows = packaging.package_target("ios", "arm64", self.output, root=self.root)
        result = read_json(self.output / "manifest.json")
        self.assertEqual(result["status"], "incomplete")
        self.assertEqual(result["packageStatus"], "verified")
        self.assertEqual(result["source"], original["source"])
        self.assertEqual(result["core"], original["core"])
        self.assertFalse(result["deviceReady"])
        self.assertFalse(result["applicationUiVerified"])
        self.assertEqual(result["deviceTests"], "not_run")
        self.assertEqual(result["signing"], SIGNING["ios"])
        self.assertEqual(result["packages"], rows)
        self.assertIn("package", result["completedStages"])
        report = read_json(self.output / "reports/packages.json")
        self.assertEqual(report["packages"], rows)
        sums = (self.output / "SHA256SUMS").read_text()
        self.assertIn("manifest.json", sums)
        self.assertIn("reports/packages.json", sums)
        self.assertIn("SIGNING.txt", sums)
        self.assertIn("packages/" + rows[0]["file"], sums)
        self.assertIn("Unsigned IPA", (self.output / "SIGNING.txt").read_text())
        self.assertEqual(list(self.root.glob("qfli-package-*")), [])

    def test_second_package_failure_removes_stale_published_outputs(self):
        self.initialize("android", "arm64-x64")
        stale = self.output / "packages/stale.apk"
        stale.parent.mkdir()
        stale.write_bytes(b"old success")
        write_json(self.output / "reports/packages.json", {"packages": ["old"]})

        def fail_after_first(root, stage, reports, arch):
            (stage / PACKAGE_NAMES[("android", arch)][0]).write_bytes(b"partial")
            raise RuntimeError("second ABI verification failed")

        with mock.patch.object(packaging.sys, "platform", "linux"), \
                mock.patch.dict(packaging.PACKAGERS, {"android": fail_after_first}):
            with self.assertRaisesRegex(RuntimeError, "second ABI"):
                packaging.package_target("android", "arm64-x64", self.output, root=self.root)
        self.assertFalse((self.output / "packages").exists())
        self.assertFalse((self.output / "reports/packages.json").exists())
        result = read_json(self.output / "manifest.json")
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["packages"], [])
        self.assertFalse(result["packageCoverage"]["complete"])
        self.assertIn("three-ABI", result["packageCoverage"]["blockers"][0])
        self.assertIn("second ABI", (self.output / "reports/package-failure.txt").read_text())
        self.assertNotIn("packages/", (self.output / "SHA256SUMS").read_text())
        self.assertEqual(list(self.root.glob("qfli-package-*")), [])

    def test_failure_after_promotion_removes_packages_and_report(self):
        self.initialize()
        with mock.patch.object(packaging.sys, "platform", "darwin"), \
                mock.patch.dict(packaging.PACKAGERS, {"ios": self.fake_packager}), \
                mock.patch.object(packaging, "write_checksums", side_effect=[RuntimeError("checksum write failed"), None]):
            with self.assertRaisesRegex(RuntimeError, "checksum write failed"):
                packaging.package_target("ios", "arm64", self.output, root=self.root)
        self.assertFalse((self.output / "packages").exists())
        self.assertFalse((self.output / "reports/packages.json").exists())
        self.assertEqual(read_json(self.output / "manifest.json")["packages"], [])

    def test_missing_validation_evidence_never_promotes(self):
        self.initialize()

        def missing(root, stage, reports, arch):
            path = stage / PACKAGE_NAMES[("ios", arch)][0]
            path.write_bytes(b"unchecked fixture")
            return [(path, "ipa", {"installVerified": False})]

        with mock.patch.object(packaging.sys, "platform", "darwin"), \
                mock.patch.dict(packaging.PACKAGERS, {"ios": missing}):
            with self.assertRaisesRegex(RuntimeError, "verification evidence"):
                packaging.package_target("ios", "arm64", self.output, root=self.root)
        self.assertFalse((self.output / "packages").exists())

    def test_wrong_filename_never_promotes(self):
        self.initialize()

        def wrong(root, stage, reports, arch):
            path = stage / "wrong.ipa"
            path.write_bytes(b"bad name")
            return [(path, "ipa", {})]

        with mock.patch.object(packaging.sys, "platform", "darwin"), \
                mock.patch.dict(packaging.PACKAGERS, {"ios": wrong}):
            with self.assertRaisesRegex(RuntimeError, "filenames"):
                packaging.package_target("ios", "arm64", self.output, root=self.root)
        self.assertFalse((self.output / "packages").exists())

    def test_cancellation_cleans_packages(self):
        self.initialize()
        with mock.patch.object(packaging.sys, "platform", "darwin"), \
                mock.patch.dict(packaging.PACKAGERS, {"ios": mock.Mock(side_effect=KeyboardInterrupt)}):
            with self.assertRaises(KeyboardInterrupt):
                packaging.package_target("ios", "arm64", self.output, root=self.root)
        self.assertEqual(read_json(self.output / "manifest.json")["status"], "cancelled")
        self.assertFalse((self.output / "packages").exists())

    def test_failed_retry_removes_package_from_completed_stages(self):
        manifest = self.initialize()
        manifest["completedStages"].append("package")
        write_json(self.output / "manifest.json", manifest)
        with mock.patch.object(packaging.sys, "platform", "darwin"), \
                mock.patch.dict(packaging.PACKAGERS, {"ios": mock.Mock(side_effect=RuntimeError("retry failed"))}):
            with self.assertRaisesRegex(RuntimeError, "retry failed"):
                packaging.package_target("ios", "arm64", self.output, root=self.root)
        self.assertNotIn("package", read_json(self.output / "manifest.json")["completedStages"])

    def test_host_mismatch_fails_with_diagnostic_not_a_package(self):
        self.initialize()
        with mock.patch.object(packaging.sys, "platform", "linux"), \
                mock.patch.dict(packaging.PACKAGERS, {"ios": mock.Mock()}) as packagers:
            with self.assertRaisesRegex(RuntimeError, "darwin hosted runner"):
                packaging.package_target("ios", "arm64", self.output, root=self.root)
            packagers["ios"].assert_not_called()
        self.assertEqual(read_json(self.output / "manifest.json")["status"], "failed")

    def test_output_path_cannot_point_to_source(self):
        self.initialize()
        with self.assertRaisesRegex(RuntimeError, "target below"):
            packaging.package_target("ios", "arm64", self.root, root=self.root)
        self.assertTrue((self.output / "manifest.json").exists())

    def test_failed_manifest_requires_reinitialization(self):
        manifest = self.initialize()
        manifest["status"] = "failed"
        write_json(self.output / "manifest.json", manifest)
        with self.assertRaisesRegex(RuntimeError, "Reinitialize"):
            packaging.package_target("ios", "arm64", self.output, root=self.root)

    def test_signing_notes_never_claim_device_readiness(self):
        for platform in packaging.PACKAGERS:
            text = packaging.signing_note(platform)
            self.assertIn(SIGNING[platform], text)
            self.assertIn("Device ready: false", text)
        self.assertIn("not notarized", packaging.signing_note("macos"))
        self.assertIn("signing key", packaging.signing_note("ohos"))

    def test_publication_copy_failure_cleans_hidden_and_visible_outputs(self):
        self.initialize()
        with mock.patch.object(packaging.sys, "platform", "darwin"), \
                mock.patch.dict(packaging.PACKAGERS, {"ios": self.fake_packager}), \
                mock.patch.object(packaging.shutil, "copy2", side_effect=OSError("copy failed")):
            with self.assertRaisesRegex(OSError, "copy failed"):
                packaging.package_target("ios", "arm64", self.output, root=self.root)
        self.assertFalse((self.output / ".verified-packages").exists())
        self.assertFalse((self.output / "packages").exists())
        self.assertEqual(read_json(self.output / "manifest.json")["status"], "failed")

    def test_missing_runner_temp_fails_before_publishing(self):
        self.initialize()
        with mock.patch.object(packaging.sys, "platform", "darwin"), \
                mock.patch.dict(os.environ, {"RUNNER_TEMP": ""}):
            with self.assertRaisesRegex(RuntimeError, "GitHub-hosted"):
                packaging.package_target("ios", "arm64", self.output, root=self.root)
        self.assertFalse((self.output / "packages").exists())

    def test_missing_completed_build_stage_is_rejected(self):
        manifest = self.initialize()
        manifest["completedStages"] = ["init"]
        write_json(self.output / "manifest.json", manifest)
        with self.assertRaisesRegex(RuntimeError, "completed build stage"):
            packaging.package_target("ios", "arm64", self.output, root=self.root)
        self.assertFalse((self.output / "packages").exists())

    def test_windows_inno_source_does_not_launch_or_require_admin(self):
        source = Path(packaging.__file__).with_name("windows_installer.iss").read_text()
        self.assertIn("PrivilegesRequired=lowest", source)
        self.assertIn("x64compatible", source)
        self.assertNotIn("\n[Run]\n", source)


if __name__ == "__main__":
    packaging.require_hosted_runner()
    unittest.main()
