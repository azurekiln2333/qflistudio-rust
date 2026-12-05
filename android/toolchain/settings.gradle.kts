pluginManagement {
    check(System.getenv("GITHUB_ACTIONS") == "true" &&
        System.getenv("RUNNER_ENVIRONMENT") == "github-hosted" &&
        !System.getenv("RUNNER_TEMP").isNullOrBlank()) {
        "The Rust toolchain module builds only on GitHub-hosted runners"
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

// This directory is the complete build. Never include the parent Flutter build.
rootProject.name = "qfli-rust-toolchain"
