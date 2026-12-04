package com.azurekiln.qfli.rust.toolchain.probe;

import android.app.Activity;
import android.app.Instrumentation;
import android.content.pm.ApplicationInfo;
import android.content.pm.PackageInfo;
import android.content.pm.PackageManager;
import android.content.pm.Signature;
import android.os.Build;
import android.os.Bundle;
import android.os.Process;
import android.os.SystemClock;
import android.util.Base64;
import android.util.JsonReader;
import android.util.JsonToken;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.ByteArrayInputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Arrays;
import java.util.Collections;
import java.util.Enumeration;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;
import java.util.TreeSet;
import java.util.zip.ZipEntry;
import java.util.zip.ZipFile;

/** Framework-only diagnostic. It never creates an extension Context or loads its code. */
public final class MetadataProbeInstrumentation extends Instrumentation {
    private static final String PACKAGE = "com.azurekiln.qfli.rust.toolchain";
    private static final String PROBE_PACKAGE = "com.azurekiln.qfli.rust.toolchain.probe";
    private static final String PREFIX = "com.azurekiln.qfli.toolchain.";
    private static final String CONTRACT = "67b384e0be946af43796852ceb920f15ee0b5c42";
    private static final String MANIFEST = "qfli-toolchain/manifest.json";
    private static final String ARGUMENT = "qfliExpectationB64";
    private static final String RESULT_KEY = "qfliMetadataProbeResult";
    private static final String[] SUFFIXES = {
        "protocol", "language", "version", "actions", "commands", "assetsVersion", "manifest"
    };
    private static final Set<String> ABIS = Collections.unmodifiableSet(
        new HashSet<>(Arrays.asList("arm64-v8a", "x86_64")));
    private static final int MAX_EXPECTATION = 65536;
    private static final int MAX_RESULT = 16384;
    private static final long BUDGET_MS = 120000;
    private static final long MAX_APK = 8L * 1024 * 1024 * 1024;
    private static final int PACKAGE_FLAGS = PackageManager.GET_META_DATA
        | PackageManager.GET_ACTIVITIES | PackageManager.GET_SERVICES
        | PackageManager.GET_RECEIVERS | PackageManager.GET_PROVIDERS
        | PackageManager.GET_PERMISSIONS | PackageManager.GET_INSTRUMENTATION
        | PackageManager.GET_SIGNING_CERTIFICATES | PackageManager.MATCH_DISABLED_COMPONENTS;
    private Bundle arguments;
    private long deadline;

    @Override
    public void onCreate(Bundle supplied) {
        super.onCreate(supplied);
        arguments = supplied == null ? new Bundle() : new Bundle(supplied);
        start();
    }

    @Override
    public void onStart() {
        deadline = SystemClock.elapsedRealtime() + BUDGET_MS;
        JSONObject result = new JSONObject();
        boolean passed = false;
        String stage = "expectations";
        try {
            result.put("schema", 1);
            result.put("kind", "package_manager_metadata_diagnostic");
            result.put("contractSha", CONTRACT);
            result.put("sourceSha", BuildConfig.PROBE_SOURCE_SHA);
            result.put("probeSourceTree", BuildConfig.PROBE_SOURCE_TREE);
            result.put("runId", BuildConfig.PROBE_RUN_ID);
            result.put("runAttempt", BuildConfig.PROBE_RUN_ATTEMPT);
            result.put("packageManagerQueried", false);
            result.put("runtimeExecuted", false);
            result.put("nextUidExecuted", false);
            result.put("availabilityVerified", false);
            Expectations expected = readExpectations(arguments);
            result.put("caseId", expected.fields.get("caseId"));
            result.put("expectationSha256", expected.sha256);
            result.put("callerReportSha256", expected.fields.get("reportSha256"));
            require(Build.VERSION.SDK_INT >= 29, "api_below_29");
            result.put("apiLevel", Build.VERSION.SDK_INT);
            result.put("deviceFingerprintSha256", digest(utf8(Build.FINGERPRINT)));
            result.put("probeUid", Process.myUid());
            stage = "package_manager";
            PackageManager manager = getContext().getPackageManager();
            PackageInfo target = manager.getPackageInfo(PACKAGE, PACKAGE_FLAGS);
            PackageInfo probe = manager.getPackageInfo(PROBE_PACKAGE,
                PackageManager.GET_SIGNING_CERTIFICATES);
            result.put("packageManagerQueried", true);
            checkShape(target, expected);
            require(PROBE_PACKAGE.equals(getContext().getPackageName())
                && PROBE_PACKAGE.equals(probe.packageName), "probe_identity");
            Set<String> expectedSigner = Collections.singleton(expected.fields.get("testSignerSha256"));
            Set<String> targetSigners = currentSigners(target);
            require(targetSigners.equals(expectedSigner)
                && currentSigners(probe).equals(expectedSigner), "explicit_test_signer_mismatch");
            result.put("currentTestSignersSha256", new JSONArray(new TreeSet<>(targetSigners)));
            result.put("packageName", target.packageName);
            result.put("versionName", target.versionName);
            result.put("longVersionCode", Long.toString(target.getLongVersionCode()));
            stage = "metadata";
            checkMetadata(target.applicationInfo.metaData, expected.metadata, result);
            stage = "installed_apk";
            File apk = installedApk(target.applicationInfo);
            File probeApk = installedApk(probe.applicationInfo);
            String apkHash = fileDigest(apk);
            String probeHash = fileDigest(probeApk);
            require(apkHash.equals(expected.fields.get("apkSha256")), "installed_apk_hash");
            require(probeHash.equals(expected.fields.get("probeApkSha256")), "installed_probe_apk_hash");
            result.put("installedApkSha256", apkHash);
            result.put("installedProbeApkSha256", probeHash);
            checkApk(apk, expected.fields.get("manifestSha256"), result);
            stage = "package_recheck";
            PackageInfo after = manager.getPackageInfo(PACKAGE, PACKAGE_FLAGS);
            checkShape(after, expected);
            require(target.lastUpdateTime == after.lastUpdateTime
                && target.applicationInfo.uid == after.applicationInfo.uid
                && apk.getCanonicalPath().equals(installedApk(after.applicationInfo).getCanonicalPath())
                && target.applicationInfo.nativeLibraryDir.equals(after.applicationInfo.nativeLibraryDir)
                && currentSigners(after).equals(targetSigners), "package_changed_during_probe");
            checkMetadata(after.applicationInfo.metaData, expected.metadata, null);
            require(fileDigest(apk).equals(apkHash), "apk_changed_during_probe");
            result.put("packageRechecked", true);
            withinDeadline();
            result.put("status", "passed");
            result.put("scope", "installed_package_manager_metadata_only");
            result.put("stage", "complete");
            require(utf8(result.toString()).length <= MAX_RESULT, "result_budget");
            passed = true;
        } catch (ProbeFailure failure) {
            putFailure(result, stage, failure.code);
        } catch (PackageManager.NameNotFoundException failure) {
            putFailure(result, stage, "package_missing_or_not_visible");
        } catch (Exception failure) {
            // No caller value, exception message, path or stack trace is published.
            putFailure(result, stage, "framework_or_input_failure");
        }
        String json = result.toString();
        if (json.getBytes(StandardCharsets.UTF_8).length > MAX_RESULT) {
            json = "{\"schema\":1,\"status\":\"failed\",\"code\":\"result_budget\","
                + "\"runtimeExecuted\":false,\"nextUidExecuted\":false,\"availabilityVerified\":false}";
            passed = false;
        }
        Bundle output = new Bundle();
        output.putString(RESULT_KEY, json);
        output.putString("stream", "\nQFLI_METADATA_PROBE_RESULT=" + json + "\n");
        // am instrument can itself return shell exit 0 on a failed test. Consumers
        // must require both this result code (-1) and the bound JSON status.
        finish(passed ? Activity.RESULT_OK : Activity.RESULT_CANCELED, output);
    }

    private static void putFailure(JSONObject result, String stage, String code) {
        try {
            result.put("status", "failed");
            result.put("stage", stage);
            result.put("code", code);
        } catch (Exception ignored) {
            // onStart still finishes with an unsuccessful instrumentation result.
        }
    }

    private static final class ProbeFailure extends Exception {
        final String code;
        ProbeFailure(String code) { super(code); this.code = code; }
    }

    private static void require(boolean condition, String code) throws ProbeFailure {
        if (!condition) {
            throw new ProbeFailure(code);
        }
    }

    private static final class Expectations {
        final Map<String, String> fields;
        final Map<String, String> metadata;
        final String sha256;
        Expectations(Map<String, String> fields, Map<String, String> metadata, String sha256) {
            this.fields = fields;
            this.metadata = metadata;
            this.sha256 = sha256;
        }
    }

    private static Expectations readExpectations(Bundle arguments) throws Exception {
        Object argument = arguments.get(ARGUMENT);
        require(argument instanceof String, "expectation_argument_type");
        String encoded = (String) argument;
        require(encoded.length() <= 87382 && encoded.matches("[A-Za-z0-9_-]+"), "expectation_encoding");
        byte[] raw = Base64.decode(encoded, Base64.URL_SAFE | Base64.NO_PADDING | Base64.NO_WRAP);
        require(raw.length > 0 && raw.length <= MAX_EXPECTATION
            && Base64.encodeToString(raw, Base64.URL_SAFE | Base64.NO_PADDING | Base64.NO_WRAP).equals(encoded),
            "expectation_encoding");
        require(!(raw.length >= 3 && (raw[0] & 255) == 239 && (raw[1] & 255) == 187
            && (raw[2] & 255) == 191), "expectation_bom");
        String text = StandardCharsets.UTF_8.newDecoder()
            .onMalformedInput(CodingErrorAction.REPORT).onUnmappableCharacter(CodingErrorAction.REPORT)
            .decode(ByteBuffer.wrap(raw)).toString();
        // API29/API35 JsonReader(false) still admits semicolons, unknown
        // backslash escapes and raw controls. Fence grammar before decoding.
        try {
            StrictExpectationJson.validate(text);
        } catch (IllegalArgumentException failure) {
            throw new ProbeFailure("expectation_json_syntax");
        }
        Set<String> fieldNames = new HashSet<>(Arrays.asList(
            "contractSha", "sourceSha", "runId", "runAttempt", "caseId", "packageName",
            "versionName", "longVersionCode", "apkSha256", "probeApkSha256",
            "manifestSha256", "reportSha256", "testSignerSha256"));
        Map<String, String> fields = new HashMap<>();
        Map<String, String> metadata = new HashMap<>();
        Set<String> seen = new HashSet<>();
        try (JsonReader reader = new JsonReader(new InputStreamReader(
                new ByteArrayInputStream(utf8(text)), StandardCharsets.UTF_8))) {
            reader.setLenient(false);
            reader.beginObject();
            while (reader.hasNext()) {
                String name = reader.nextName();
                require(seen.add(name), "expectation_duplicate_key");
                if ("schema".equals(name)) {
                    require(reader.peek() == JsonToken.NUMBER && "1".equals(reader.nextString()),
                        "expectation_schema");
                } else if ("metadata".equals(name)) {
                    reader.beginObject();
                    while (reader.hasNext()) {
                        String key = reader.nextName();
                        require(requiredMetadata().contains(key) && !metadata.containsKey(key),
                            "expectation_metadata_key");
                        metadata.put(key, readString(reader));
                    }
                    reader.endObject();
                } else {
                    require(fieldNames.contains(name), "expectation_unknown_key");
                    fields.put(name, readString(reader));
                }
            }
            reader.endObject();
            require(reader.peek() == JsonToken.END_DOCUMENT, "expectation_trailing_data");
        }
        require(seen.size() == fieldNames.size() + 2 && seen.contains("schema")
            && seen.contains("metadata") && fields.keySet().equals(fieldNames)
            && metadata.keySet().equals(requiredMetadata()), "expectation_missing_key");
        require(CONTRACT.equals(fields.get("contractSha"))
            && BuildConfig.PROBE_SOURCE_SHA.equals(fields.get("sourceSha"))
            && BuildConfig.PROBE_RUN_ID.equals(fields.get("runId"))
            && BuildConfig.PROBE_RUN_ATTEMPT.equals(fields.get("runAttempt")), "expectation_source_binding");
        require(PACKAGE.equals(fields.get("packageName")), "expectation_package_identity");
        require(fields.get("caseId").matches("[A-Za-z0-9][A-Za-z0-9._-]{0,63}"), "expectation_case_id");
        require(fields.get("versionName").matches("[\\x20-\\x7e]{1,128}"), "expectation_version");
        String code = fields.get("longVersionCode");
        require(code.matches("[1-9][0-9]{0,18}"), "expectation_version_code");
        require(Long.parseLong(code) > 0, "expectation_version_code");
        for (String name : Arrays.asList("apkSha256", "probeApkSha256", "manifestSha256",
                "reportSha256", "testSignerSha256")) {
            require(fields.get(name).matches("[0-9a-f]{64}"), "expectation_digest");
        }
        int total = 0;
        for (String value : metadata.values()) {
            int length = utf8(value).length;
            require(length > 0 && length <= 16384, "expectation_metadata_budget");
            total += length;
        }
        require(total <= 32768, "expectation_metadata_budget");
        require("qfli-toolchain/1".equals(metadata.get(PREFIX + "protocol"))
            && "rust".equals(metadata.get(PREFIX + "language"))
            && fields.get("versionName").equals(metadata.get(PREFIX + "version"))
            && MANIFEST.equals(metadata.get(PREFIX + "manifest")), "expectation_metadata_identity");
        return new Expectations(fields, metadata, digest(raw));
    }

    private static String readString(JsonReader reader) throws Exception {
        require(reader.peek() == JsonToken.STRING, "expectation_string_type");
        String value = reader.nextString();
        utf8(value);
        return value;
    }

    private static Set<String> requiredMetadata() {
        Set<String> keys = new HashSet<>();
        for (String suffix : SUFFIXES) {
            keys.add(PREFIX + suffix);
        }
        return keys;
    }

    private static void checkShape(PackageInfo info, Expectations expected) throws Exception {
        ApplicationInfo app = info.applicationInfo;
        require(PACKAGE.equals(info.packageName) && app != null && PACKAGE.equals(app.packageName),
            "installed_package_identity");
        require(expected.fields.get("versionName").equals(info.versionName)
            && expected.fields.get("longVersionCode").equals(Long.toString(info.getLongVersionCode())),
            "installed_version");
        require((app.flags & ApplicationInfo.FLAG_HAS_CODE) == 0, "extension_has_code");
        require((app.flags & ApplicationInfo.FLAG_EXTRACT_NATIVE_LIBS) != 0, "native_extraction_disabled");
        require(app.splitSourceDirs == null || app.splitSourceDirs.length == 0, "extension_has_splits");
        require(info.splitNames == null || info.splitNames.length == 0, "extension_has_splits");
        require(empty(info.activities) && empty(info.services) && empty(info.receivers)
            && empty(info.providers) && empty(info.instrumentation), "extension_has_components");
        require(empty(info.permissions) && empty(info.requestedPermissions), "extension_has_permissions");
        require(app.nativeLibraryDir != null && new File(app.nativeLibraryDir).isAbsolute()
            && new File(app.nativeLibraryDir).isDirectory(), "installed_native_directory");
    }

    private static boolean empty(Object[] array) {
        return array == null || array.length == 0;
    }

    private static void checkMetadata(Bundle actual, Map<String, String> expected, JSONObject result)
            throws Exception {
        require(actual != null, "metadata_bundle_missing");
        Set<String> toolchainKeys = new HashSet<>();
        for (String key : actual.keySet()) {
            if (key.startsWith(PREFIX)) {
                toolchainKeys.add(key);
            }
        }
        boolean keysMatch = toolchainKeys.equals(requiredMetadata());
        JSONArray observations = new JSONArray();
        String firstFailure = keysMatch ? null : "metadata_key_set";
        for (String suffix : SUFFIXES) {
            String key = PREFIX + suffix;
            // Raw get is intentional: getString(), String.valueOf() or JSON
            // coercion would hide AAPT integer/boolean/float/resource-ID values.
            Object value = actual.get(key);
            JSONObject observation = new JSONObject();
            observation.put("key", key);
            observation.put("expectedSha256", digest(utf8(expected.get(key))));
            boolean isString = value instanceof String;
            observation.put("isString", isString);
            observation.put("actualType", value == null ? "missing_or_null"
                : isString ? "String" : value instanceof Integer ? "Integer"
                : value instanceof Boolean ? "Boolean" : value instanceof Float ? "Float"
                : "other");
            if (isString && ((String) value).length() <= 16384) {
                byte[] bytes = utf8((String) value);
                boolean matches = expected.get(key).equals(value);
                observation.put("bytes", bytes.length);
                observation.put("actualSha256", digest(bytes));
                observation.put("matches", matches);
                if ((bytes.length > 16384 || !matches) && firstFailure == null) {
                    firstFailure = "metadata_string_value";
                }
            } else {
                observation.put("matches", false);
                if (firstFailure == null) {
                    firstFailure = isString ? "metadata_string_budget" : "metadata_not_string";
                }
            }
            observations.put(observation);
        }
        if (result != null) {
            result.put("metadata", observations);
            result.put("metadataChecked", SUFFIXES.length);
        }
        require(firstFailure == null, firstFailure == null ? "metadata_mismatch" : firstFailure);
    }

    private static Set<String> currentSigners(PackageInfo info) throws Exception {
        require(info.signingInfo != null, "current_signers_missing");
        Signature[] signers = info.signingInfo.getApkContentsSigners();
        require(signers != null && signers.length > 0 && signers.length <= 16, "current_signers_missing");
        Set<String> hashes = new HashSet<>();
        for (Signature signer : signers) {
            require(signer != null && hashes.add(digest(signer.toByteArray())), "current_signers_duplicate");
        }
        return hashes;
    }

    private static File installedApk(ApplicationInfo info) throws Exception {
        require(info != null && info.sourceDir != null, "installed_apk_missing");
        File file = new File(info.sourceDir);
        require(file.isAbsolute() && file.isFile() && file.length() > 0 && file.length() <= MAX_APK,
            "installed_apk_bounds");
        return file;
    }

    private void checkApk(File file, String expectedManifest, JSONObject result) throws Exception {
        Set<String> entries = new HashSet<>();
        Set<String> observedAbis = new HashSet<>();
        Set<String> drivers = new HashSet<>();
        try (ZipFile apk = new ZipFile(file)) {
            Enumeration<? extends ZipEntry> iterator = apk.entries();
            while (iterator.hasMoreElements()) {
                withinDeadline();
                ZipEntry entry = iterator.nextElement();
                String name = entry.getName();
                require(entries.size() < 250000 && entries.add(name) && safeZipName(name), "apk_entry_inventory");
                require(!name.matches("classes[0-9]*\\.dex"), "extension_contains_dex");
                if (name.startsWith("lib/") && !entry.isDirectory()) {
                    String[] parts = name.split("/", -1);
                    require(parts.length == 3 && ABIS.contains(parts[1]) && parts[2].endsWith(".so"),
                        "packaged_native_abi");
                    observedAbis.add(parts[1]);
                    if ("libqfli_toolchain.so".equals(parts[2])) {
                        drivers.add(parts[1]);
                    }
                }
            }
            require(observedAbis.equals(ABIS) && drivers.equals(ABIS), "universal_abi_inventory");
            boolean deviceCompatible = false;
            for (String abi : Build.SUPPORTED_ABIS) {
                deviceCompatible |= ABIS.contains(abi);
            }
            require(deviceCompatible, "device_abi_unsupported");
            ZipEntry manifest = apk.getEntry("assets/" + MANIFEST);
            require(manifest != null && !manifest.isDirectory() && manifest.getSize() > 0
                && manifest.getSize() <= 32L * 1024 * 1024, "installed_manifest_bounds");
            String manifestHash;
            try (InputStream input = apk.getInputStream(manifest)) {
                manifestHash = streamDigest(input, 32L * 1024 * 1024, manifest.getSize());
            }
            require(manifestHash.equals(expectedManifest), "installed_manifest_hash");
            result.put("installedManifestSha256", manifestHash);
            result.put("packagedAbis", new JSONArray(Arrays.asList("arm64-v8a", "x86_64")));
            result.put("abiProof", "installed_apk_member_inventory_not_both_abi_execution");
            result.put("hasCode", false);
            result.put("permissions", 0);
            result.put("components", 0);
        }
    }

    private static boolean safeZipName(String value) {
        if (value.isEmpty() || value.startsWith("/") || value.contains("\\") || value.contains(":")) {
            return false;
        }
        for (int i = 0; i < value.length(); i++) {
            if (value.charAt(i) < 32 || value.charAt(i) == 127) {
                return false;
            }
        }
        String path = value.endsWith("/") ? value.substring(0, value.length() - 1) : value;
        for (String part : path.split("/", -1)) {
            if (part.isEmpty() || part.equals(".") || part.equals("..")) {
                return false;
            }
        }
        return true;
    }

    private static byte[] utf8(String value) throws CharacterCodingException, ProbeFailure {
        require(value != null && value.indexOf('\0') < 0, "invalid_unicode_or_nul");
        ByteBuffer buffer = StandardCharsets.UTF_8.newEncoder()
            .onMalformedInput(CodingErrorAction.REPORT).onUnmappableCharacter(CodingErrorAction.REPORT)
            .encode(java.nio.CharBuffer.wrap(value));
        byte[] bytes = new byte[buffer.remaining()];
        buffer.get(bytes);
        return bytes;
    }

    private static MessageDigest sha256() throws Exception {
        return MessageDigest.getInstance("SHA-256");
    }

    private static String digest(byte[] bytes) throws Exception {
        return hex(sha256().digest(bytes));
    }

    private static String hex(byte[] bytes) {
        StringBuilder value = new StringBuilder(bytes.length * 2);
        for (byte item : bytes) {
            value.append(Character.forDigit((item >>> 4) & 15, 16));
            value.append(Character.forDigit(item & 15, 16));
        }
        return value.toString();
    }

    private void withinDeadline() throws ProbeFailure {
        require(SystemClock.elapsedRealtime() <= deadline, "diagnostic_deadline");
    }

    private String fileDigest(File file) throws Exception {
        withinDeadline();
        long before = file.length();
        long modified = file.lastModified();
        require(before > 0 && before <= MAX_APK, "installed_apk_bounds");
        String hash;
        try (InputStream input = new FileInputStream(file)) {
            hash = streamDigest(input, MAX_APK, before);
        }
        require(file.length() == before && file.lastModified() == modified, "installed_apk_changed");
        return hash;
    }

    private String streamDigest(InputStream input, long maximum, long expected) throws Exception {
        MessageDigest hash = sha256();
        byte[] buffer = new byte[65536];
        long count = 0;
        int read;
        while ((read = input.read(buffer)) != -1) {
            withinDeadline();
            require(read > 0 && count <= maximum - read, "installed_bytes_budget");
            count += read;
            hash.update(buffer, 0, read);
        }
        require(count == expected, "installed_bytes_changed");
        return hex(hash.digest());
    }
}
