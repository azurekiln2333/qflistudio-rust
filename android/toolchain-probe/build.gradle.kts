import java.util.concurrent.TimeUnit

plugins {
    id("com.android.application")
}

val repositoryRoot = projectDir.resolve("../..").canonicalFile
val probePath = "android/toolchain-probe"

fun gitValue(vararg arguments: String): String {
    val process = ProcessBuilder(listOf("git", "-C", repositoryRoot.absolutePath) + arguments)
        .redirectErrorStream(true).start()
    if (!process.waitFor(30, TimeUnit.SECONDS)) {
        process.destroyForcibly()
        error("Timed out reading the committed metadata-probe source identity")
    }
    val output = process.inputStream.bufferedReader(Charsets.UTF_8).use { reader ->
        val buffer = CharArray(65537)
        var count = 0
        while (count < buffer.size) {
            val read = reader.read(buffer, count, buffer.size - count)
            if (read < 0) break
            count += read
        }
        check(count <= 65536) { "Metadata-probe Git inventory exceeds its bound" }
        String(buffer, 0, count)
    }
    check(process.exitValue() == 0) {
        "Cannot read the committed metadata-probe source identity"
    }
    return output.trim()
}

fun requiredEnvironment(name: String, grammar: String): String = System.getenv(name)?.also {
    check(Regex(grammar).matches(it)) { "Invalid metadata-probe build identity: $name" }
} ?: error("Missing metadata-probe build identity: $name")

val sourceSha = requiredEnvironment("GITHUB_SHA", "[0-9a-f]{40}")
val runId = requiredEnvironment("GITHUB_RUN_ID", "[1-9][0-9]{0,19}")
val runAttempt = requiredEnvironment("GITHUB_RUN_ATTEMPT", "[1-9][0-9]{0,9}")
val sourceTree = gitValue("rev-parse", "HEAD:$probePath")
check(Regex("[0-9a-f]{40}").matches(sourceTree)) { "The diagnostic source must be committed" }

fun verifyProbeSource() {
    check(gitValue("rev-parse", "HEAD") == sourceSha &&
        gitValue("rev-parse", "HEAD:$probePath") == sourceTree &&
        gitValue("status", "--porcelain=v1", "--untracked-files=all", "--", probePath).isEmpty()) {
        "Metadata-probe checkout differs from its committed workflow source"
    }
}
verifyProbeSource()

android {
    namespace = "com.azurekiln.qfli.rust.toolchain.probe"
    compileSdk = 36
    buildToolsVersion = "36.0.0"

    defaultConfig {
        applicationId = "com.azurekiln.qfli.rust.toolchain.probe"
        minSdk = 29
        targetSdk = 36
        versionCode = 1
        versionName = "1.0"
        buildConfigField("String", "PROBE_SOURCE_SHA", "\"$sourceSha\"")
        buildConfigField("String", "PROBE_SOURCE_TREE", "\"$sourceTree\"")
        buildConfigField("String", "PROBE_RUN_ID", "\"$runId\"")
        buildConfigField("String", "PROBE_RUN_ATTEMPT", "\"$runAttempt\"")
    }
    buildFeatures {
        buildConfig = true
        resValues = false
    }
    buildTypes {
        getByName("debug") {
            signingConfig = null
        }
        getByName("release") {
            // The caller must test-sign a copy explicitly; no implicit debug key.
            signingConfig = null
            isDebuggable = false
            isMinifyEnabled = false
        }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
}

// No dependencies block: use only Java and the Android framework APIs.
tasks.configureEach {
    if (name == "preBuild" || name.startsWith("compile") || name.startsWith("package") ||
        name.startsWith("assemble")) {
        doFirst { verifyProbeSource() }
    }
}
