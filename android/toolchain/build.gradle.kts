import java.io.File
import org.gradle.api.tasks.Exec

plugins {
    id("com.android.application")
}

check(gradle.gradleVersion == "8.14") {
    "Use the existing Android wrapper's pinned Gradle 8.14 distribution"
}

val repositoryRoot = projectDir.resolve("../..").canonicalFile
val prereleaseIdentifier = "(?:0|[1-9][0-9]*|[0-9A-Za-z-]*[A-Za-z-][0-9A-Za-z-]*)"
val versionMatch = Regex(
    "(?m)^version:[ \\t]*((?:0|[1-9][0-9]*)\\.(?:0|[1-9][0-9]*)\\.(?:0|[1-9][0-9]*)(?:-$prereleaseIdentifier(?:\\.$prereleaseIdentifier)*)?)\\+([1-9][0-9]*)[ \\t]*\\r?$"
).find(repositoryRoot.resolve("pubspec.yaml").readText())
    ?: error("pubspec.yaml must provide a semantic version and positive numeric build code")
val toolchainVersion = versionMatch.groupValues[1]
check(toolchainVersion.length <= 128) { "Toolchain semantic version exceeds metadata's 128-byte limit" }
val toolchainVersionCode = versionMatch.groupValues[2].toLongOrNull()
    ?.takeIf { it in 1L..2100000000L }?.toInt()
    ?: error("Android versionCode must be in 1..2100000000")

fun requiredProperty(name: String): String = providers.gradleProperty(name).orNull
    ?.takeIf { it.isNotBlank() } ?: error("Missing verified toolchain input property: $name")

fun requiredAbsolutePath(name: String): File = File(requiredProperty(name)).also {
    check(it.isAbsolute) { "$name must be an explicit absolute path" }
}

val inputDirectory = requiredAbsolutePath("qfliToolchainInputDir")
val pythonExecutable = requiredAbsolutePath("qfliToolchainPython")
val coreDirectory = requiredAbsolutePath("qfliToolchainCoreDir")
val dartExecutable = requiredAbsolutePath("qfliToolchainDart")
check(inputDirectory.isDirectory && coreDirectory.isDirectory) {
    "Toolchain staged inputs and the approved prepared Core checkout must exist"
}
check(pythonExecutable.isFile && dartExecutable.isFile) {
    "Toolchain Python and Dart must name the prepared runner's executable files"
}
val manifestHash = requiredProperty("qfliToolchainManifestSha256")
val capabilitiesHash = requiredProperty("qfliToolchainCapabilitiesSha256")
check(listOf(manifestHash, capabilitiesHash).all { Regex("[0-9a-f]{64}").matches(it) }) {
    "Expected generated manifest/capabilities digests must be lowercase SHA-256"
}

val verifiedDirectory = layout.buildDirectory.dir("generated/verified-toolchain")
val verifyToolchainInputs by tasks.registering(Exec::class) {
    description = "Verify and copy generated contract resources and exact dual-ABI runtime bytes"
    group = "verification"
    workingDir(repositoryRoot)
    environment("PYTHONDONTWRITEBYTECODE", "1")
    commandLine(
        pythonExecutable.absolutePath,
        projectDir.resolve("prepare_inputs.py").absolutePath,
        "--input-dir", inputDirectory.absolutePath,
        "--output-dir", verifiedDirectory.get().asFile.absolutePath,
        "--manifest-sha256", manifestHash,
        "--capabilities-sha256", capabilitiesHash,
        "--core-dir", coreDirectory.absolutePath,
        "--dart", dartExecutable.absolutePath,
    )
    // A prior successful run or remote cache must never hide changed inputs or an absent receipt.
    outputs.dir(verifiedDirectory)
    outputs.upToDateWhen { false }
    outputs.doNotCacheIf("Verify all selected input bytes on every invocation") { true }
}

android {
    namespace = "com.azurekiln.qfli.rust.toolchain"
    compileSdk = 36
    ndkVersion = "27.0.12077973"

    defaultConfig {
        applicationId = "com.azurekiln.qfli.rust.toolchain"
        minSdk = 29
        targetSdk = 36
        versionName = toolchainVersion
        versionCode = toolchainVersionCode
        ndk {
            abiFilters.clear()
            abiFilters += listOf("arm64-v8a", "x86_64")
        }
    }

    splits {
        abi {
            isEnable = false
        }
        density {
            isEnable = false
        }
    }

    buildFeatures {
        buildConfig = false
        resValues = false
    }

    buildTypes {
        release {
            // Central release signing is separate. The candidate is unsigned.
            signingConfig = null
            isMinifyEnabled = false
            isDebuggable = false
            isProfileable = false
        }
    }

    packaging {
        jniLibs {
            useLegacyPackaging = true
            // The installed manifest hashes original producer bytes, not stripped copies.
            keepDebugSymbols += "**/*.so"
        }
    }

    sourceSets {
        getByName("main") {
            manifest.srcFile(verifiedDirectory.map { it.file("AndroidManifest.xml") })
            assets.setSrcDirs(listOf(verifiedDirectory.map { it.dir("assets") }))
            jniLibs.setSrcDirs(listOf(verifiedDirectory.map { it.dir("jniLibs") }))
            java.setSrcDirs(emptyList<String>())
            res.setSrcDirs(listOf(verifiedDirectory.map { it.dir("res") }))
        }
    }
}

// AGP tasks may be invoked directly; do not rely only on assembleRelease's path.
tasks.configureEach {
    if (name == "preBuild" || name.startsWith("merge") || name.startsWith("process") ||
        name.startsWith("strip") || name.startsWith("package") || name.startsWith("assemble") ||
        name.startsWith("bundle") || name.startsWith("lint")) {
        dependsOn(verifyToolchainInputs)
    }
}
