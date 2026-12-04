pluginManagement {
    check(System.getenv("GITHUB_ACTIONS") == "true" &&
        System.getenv("RUNNER_ENVIRONMENT") == "github-hosted") {
        "The metadata diagnostic builds only on GitHub-hosted runners"
    }
    val scratch = System.getenv("RUNNER_TEMP")?.let { java.io.File(it) }
    check(scratch != null && scratch.isAbsolute && scratch.isDirectory) {
        "An existing absolute RUNNER_TEMP is required before plugin resolution"
    }
    check(gradle.gradleVersion == "8.14") {
        "Use the existing Android wrapper's pinned Gradle 8.14 distribution"
    }
    plugins {
        id("com.android.application") version "8.11.1"
    }
    repositories {
        google()
        mavenCentral()
        gradlePluginPortal()
    }
}

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        google()
        mavenCentral()
    }
}

// One independent diagnostic APK. Never evaluate the editor or extension build.
rootProject.name = "qfli-rust-toolchain-probe"
