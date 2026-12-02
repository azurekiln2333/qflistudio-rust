# Development guide

This guide contains developer information moved from the three user READMEs.
The [English](../README.md), [Simplified Chinese](README.zh-CN.md) and
[Taiwan Traditional Chinese](README.zh-TW.md) editions describe the application.

## Execution policy

Builds, tests, formatting, analysis, lint, dependency restoration, SDK setup and
artifact generation run only on GitHub-hosted Actions runners. Local work is
limited to source/document editing and read-only inventories. Keep artifacts on
GitHub. Do not download or execute them in a working clone.

Read the [cloud-only workspace policy](../.trellis/spec/guides/cloud-only-workspace.md)
and [repository collaboration rules](../AGENTS.md) before changing the project.
These rules override the historical command examples retained below.

## Repository layout and dependencies

This repository is the independent Flutter application `qflistudio-rust`.
Its Dart package name remains `qfli_rust`. The shared UI comes from
[`qflistudio-core`](https://github.com/azurekiln2333/qflistudio-core), whose Dart
package name remains `qfli_studio_core`.

Current sibling checkout names are:

```text
checkout-parent/
  qflistudio-core/
  qflistudio-rust/
```

[`pubspec.yaml`](../pubspec.yaml) uses `../qflistudio-core` and root overrides
for its `vendor/re_editor` and `vendor/xterm` packages. The old READMEs used
checkout folder names `qfli_studio_core` and `qfli_rust`. Those historical names
are preserved in the original-language notes below, not used for current setup.

Use the [application CI contract](../.trellis/spec/backend/github-app-builds.md)
for the immutable core revision, SDK recipe, lockfile paths, package resolution,
release preparation and signing states. Do not replace those pins with an
arbitrary current core checkout.

## Source and behavior contracts

The following links replace duplicated implementation descriptions from the old
READMEs. Each contract remains in its existing specification.

| Removed README topic | Authoritative contract and source |
| --- | --- |
| Shared editor, tutorials, examples and Rust-only offline profile | [Application integration](../.trellis/spec/frontend/index.md), [profile](../lib/main.dart) |
| Unsaved source mirror, metadata-only rustc diagnostics, no Cargo/build scripts/proc macros, explicit unavailable results | [Offline analysis](../.trellis/spec/backend/offline-analysis.md), [analyzer](../lib/rust_code_analyzer.dart) |
| Integer prefixes/suffixes, exact type bounds, arbitrary-precision arithmetic and selected-width bit operations | [Rust tools](../.trellis/spec/frontend/rust-tools.md), [utility implementation](../lib/rust_tool_utilities.dart) |
| String encoded-byte counts, character counts and Rust escape inspection | [Rust tools](../.trellis/spec/frontend/rust-tools.md), [tools page](../lib/rust_tools_tab.dart) |
| Rust project details without compilation, desktop cargo metadata and mobile Cargo.toml-only inspection | [Rust tools](../.trellis/spec/frontend/rust-tools.md), [project inspector](../lib/rust_tool_utilities.dart) |
| Configured Cargo target, standalone unregistered entry, saved current-file long press, unchanged configured entry and input.txt | [Run controls](../.trellis/spec/backend/rust-run-controls.md), [runner](../lib/rust_runner.dart) |
| rust run in both terminals, real desktop rustc/Cargo, no mobile compiler CLI, cached/local dependencies and rejected online operations | [Terminal contract](../.trellis/spec/backend/rust-terminal.md), [command delegate](../lib/rust_terminal_commands.dart) |
| Complete example project expansion, single-source imports, existing-directory preservation and content generation | [Content imports](../.trellis/spec/frontend/content-imports.md), [project store](../lib/rust_project_store.dart) |
| Packaged upstream rustc/Miri, platform manifests, native analysis extension and analysis stopping before evaluation | [Native runtime](../.trellis/spec/backend/native-runtime.md), [offline analysis](../.trellis/spec/backend/offline-analysis.md), [native components](../native/README.md) |
| Optional debugger capability discovery and source-only integration boundaries | [Offline debugger](../.trellis/spec/backend/offline-debugger.md) |
| Host catalog compilation versus packaged/native/device execution | [Catalog audit](../.trellis/spec/backend/catalog-audit.md) |

The authored curriculum contains 166 tutorials and 166 paired examples.
Twenty-three topics include Cargo project files. Sources are
`tool/rust_content/topics_001_084.json` and `topics_085_166.json`. Generated
catalogs live in `assets/content_rust/`. A fresh Rust project adds `Cargo.toml`
and ignores `target/`. Adding an existing directory does not rewrite it.

## Desktop compiler selection

Desktop Run uses the installed `cargo` and `rustc` commands on `PATH`.
The desktop analyzer has separate discovery: `QFLI_RUSTC`, then the pinned
checkout compiler, then `rustc` on `PATH`. `QFLI_RUSTC` configures analysis only,
not program execution. The exact discovery and nonexecution rules stay in the
[offline analysis contract](../.trellis/spec/backend/offline-analysis.md).

## Hosted workflows and package scope

| Workflow | Contract |
| --- | --- |
| [Cloud checks](../.github/workflows/cloud-checks.yml) | Python helper, policy and configured prose checks |
| [Application quality](../.github/workflows/app-quality.yml) | [Application quality and bootstrap contract](../.trellis/spec/backend/github-app-builds.md) |
| [App installers](../.github/workflows/app-installers.yml) | [Installer inputs, payload checks and signatures](../.trellis/spec/backend/github-app-builds.md) |
| [Native runtime](../.github/workflows/native-runtime.yml) | [Native producer identity](../.trellis/spec/backend/github-native-builds.md) |

The existing application matrix targets Android arm64/x64, OHOS arm64,
iOS arm64, Linux x64, Windows x64 and macOS arm64/x64. A native library build,
an application package and target-device execution are separate results.

Production signing belongs to the private `qflistudio-release` repository.
Keep keys and production credentials out of this repository. Read the
[application CI contract](../.trellis/spec/backend/github-app-builds.md) for
unsigned/debug-signing limitations and the accepted package contents.

The [native build guide](native-github-build.zh-CN.md) preserves the dated
native run, artifact names, checksums, retention and storage inventory.
The [migration task](../.trellis/tasks/11-26-github-workspace-migration/)
preserves later source-bound hosted evidence. The
[compatibility follow-ups](../.trellis/tasks/11-27-rust-compatibility-followups/)
keep product acceptance work separate from workspace migration.

## Network and permissions

[`lib/main.dart`](../lib/main.dart) selects the offline Rust profile.
The [Android main manifest](../android/app/src/main/AndroidManifest.xml)
declares no `uses-permission`. The
[OHOS main module](../ohos/entry/src/main/module.json5) requests only
`ohos.permission.READ_PASTEBOARD`, with a reason for pasting into the editor.

Android [debug](../android/app/src/debug/AndroidManifest.xml) and
[profile](../android/app/src/profile/AndroidManifest.xml) overlays declare
`android.permission.INTERNET` for Flutter development tooling. The README
permission statement is scoped to the main manifest, not those overlays or a
newly inspected merged package. Cargo's offline controls are documented in the
[terminal contract](../.trellis/spec/backend/rust-terminal.md).

## Screenshot provenance

The user-facing README editions exclude the historical phone and desktop terminal
fixtures. The images contain generated stdout and establish terminal layout only.
They do not establish program execution or package/device acceptance.

## Original README preservation

Source snapshot: `87179759f7ec9c0dfd958d5d318499d31d5f6f1f` (main before this
rollout). The immutable links retain every original paragraph, command, former
path and language link in its original language:

- [Original English README.en.md](https://github.com/azurekiln2333/qflistudio-rust/blob/87179759f7ec9c0dfd958d5d318499d31d5f6f1f/README.en.md)
- [Original Simplified Chinese README.md](https://github.com/azurekiln2333/qflistudio-rust/blob/87179759f7ec9c0dfd958d5d318499d31d5f6f1f/README.md)
- [Original Traditional Chinese README.zh-TW.md](https://github.com/azurekiln2333/qflistudio-rust/blob/87179759f7ec9c0dfd958d5d318499d31d5f6f1f/README.zh-TW.md)

The source/behavior table above maps implementation text to its current specs
instead of duplicating those specs. The excerpts below retain setup, verification
commands and dated evidence statements in the original languages. Historical
pending results are the original README's status, not a new check result.

### English notes moved from README.en.md

#### Adjacent directory and setup — historical folder names

This repository is an independent Git repository.
It depends on the adjacent `qfli_studio_core`.
Check out both repositories into sibling directories.

```text
checkout-parent/
  qfli_studio_core/
  qfli_rust/
```

The shared editor patch comes from `../qfli_studio_core/vendor/re_editor`.
`pubspec.yaml` wires both of them through path dependencies.

Place `qfli_studio_core` and `qfli_rust` side by side first.
Run these commands in the `qfli_rust` directory:

```text
flutter pub get
flutter run
```

Desktop also needs the official Rust toolchain installed.
Put `cargo` and `rustc` on `PATH`.
The desktop analyzer can read `QFLI_RUSTC`.
It takes priority over the pinned toolchain in the repository.
`QFLI_RUSTC` applies to desktop analysis only. It does not configure running your program.

#### Content verification — hosted-runner command reference

Tutorials and examples pair one to one, 166 pairs in total.
After you change the authored sources, run these commands:

```text
python scripts/generate_rust_content.py
python scripts/generate_rust_content.py --check
python scripts/verify_rust_content.py --report build/rust-content-verification.json
python -m unittest discover -s scripts -p test_rust_content.py
```

`verify_rust_content.py` compiles every lesson with a real host compiler.
It runs every program.
It then compares the actual output with the declared output.
It also checks the attached projects offline.
It fails when the compiler is missing.
It skips execution only when you explicitly add `--structure-only`.
A structure-only report makes no execution claim.

#### Platform/device status retained from the source snapshot

Android and OHOS have native manifests and packaging scripts.
The repository provides iOS build and packaging scripts.
iOS package artifacts and device verification remain pending.
Actual analysis verification on OHOS remains pending.

A host check cannot prove execution on OHOS.
This repository currently has no evidence of in-package source execution on OHOS.
An unsigned OHOS build cannot prove successful installation or execution.
An OHOS physical device needs a matching Rust signing configuration.
Historical Android integration tests cover representative cases only.
It does not cover the whole catalog.
Mobile execution results remain pending.

### 从 README.md 移入的简体中文说明

以下段落保留旧目录名和当时的状态。
所有命令只供 GitHub 托管运行器使用。
当前目录和规范链接见本文前半部分。

#### 相邻目录与安装运行

本仓库是一个独立 Git 仓库。
它依赖相邻的 `qfli_studio_core`。
请把两个仓库检出到同级目录。
共享编辑器补丁来自 `../qfli_studio_core/vendor/re_editor`。
`pubspec.yaml` 通过路径依赖接入这两处。

先并排放好 `qfli_studio_core` 与 `qfli_rust`。
在 `qfli_rust` 目录运行：

```text
flutter pub get
flutter run
```

桌面端还要装官方 Rust 工具链。
把 `cargo` 和 `rustc` 放进 `PATH`。
桌面分析器可读取 `QFLI_RUSTC`。
它优先于仓库内的固定工具链。
该变量不配置程序运行器。

#### 内容检查

教程与示例一一配对，共 166 对。
源文件改动后运行这些命令：

```text
python scripts/generate_rust_content.py
python scripts/generate_rust_content.py --check
python scripts/verify_rust_content.py --report build/rust-content-verification.json
python -m unittest discover -s scripts -p test_rust_content.py
```

`verify_rust_content.py` 用真实主机编译器逐课编译。
它运行每个程序。
它再比对程序输出与声明输出。
它同时离线检查附带项目。
缺编译器时它会失败。
只有显式加 `--structure-only` 才跳过运行。
结构检查报告不作运行结论。

#### 原文的平台和设备验证状态

Android 与 OHOS 已有原生清单与打包脚本。
仓库提供 iOS 构建与打包脚本。
iOS 打包产物与设备验证待完成。
OHOS 上的实际分析验证尚未完成。

主机检查不能证明 OHOS 上的运行。
当前仓库没有 OHOS 包内源码运行的证据。
未签名的 OHOS 构建不能证明安装或运行成功。
OHOS 物理设备需要匹配的 Rust 签名配置。
历史 Android 集成测试只覆盖代表性用例。
它没有覆盖全部目录。
移动端运行结果仍待补齐。

### 從 README.zh-TW.md 移入的繁體中文說明

以下段落保留舊目錄名稱與當時的狀態。
所有命令僅供 GitHub 託管執行器使用。
目前目錄與規範連結請見本文前半部分。

#### 相鄰目錄與安裝執行

這是一個獨立的 Git 儲存庫。
它依賴相鄰的 `qfli_studio_core`。
請把兩個儲存庫檢出到同級目錄。
共享編輯器補丁來自 `../qfli_studio_core/vendor/re_editor`。
`pubspec.yaml` 透過路徑相依接入這兩處。

先並排放好 `qfli_studio_core` 與 `qfli_rust`。
在 `qfli_rust` 目錄執行：

```text
flutter pub get
flutter run
```

桌面端還要安裝官方 Rust 工具鏈。
把 `cargo` 與 `rustc` 放進 `PATH`。
桌面分析器可讀取 `QFLI_RUSTC`。
它優先於儲存庫內的固定工具鏈。
此變數不設定程式執行器。

#### 內容檢查

教學與範例一一配對，共 166 對。
原始檔改動後執行這些命令：

```text
python scripts/generate_rust_content.py
python scripts/generate_rust_content.py --check
python scripts/verify_rust_content.py --report build/rust-content-verification.json
python -m unittest discover -s scripts -p test_rust_content.py
```

`verify_rust_content.py` 用真實主機編譯器逐課編譯。
它執行每個程式。
它再比對程式輸出與宣告輸出。
它同時離線檢查附帶專案。
缺少編譯器時它會失敗。
只有明確加上 `--structure-only` 才跳過執行。
結構檢查報告不作執行結論。

#### 原文的平台與裝置驗證狀態

Android 與 OHOS 已有原生清單與封裝腳本。
儲存庫提供 iOS 建置與封裝腳本。
iOS 封裝產物與裝置驗證待完成。
OHOS 上的實際分析驗證尚未完成。

主機檢查不能證明 OHOS 上的執行。
目前儲存庫沒有 OHOS 套件內原始碼執行的證據。
未簽章的 OHOS 建置不能證明安裝或執行成功。
OHOS 實體裝置需要相符的 Rust 簽章設定。
歷史 Android 整合測試只涵蓋代表性案例。
它沒有涵蓋全部目錄。
行動端執行結果仍待補齊。

## License references

The application uses [GNU GPL v3.0](../LICENSE). Components retain their separate
license declarations. The [native adapter notes](../native/miri_adapter/README.md)
record MIT OR Apache-2.0 and upstream component licenses.

本项目采用 GNU GPL v3.0，单独声明许可证的组件保留原声明。
本專案採用 GNU GPL v3.0，個別聲明授權條款的元件保留原聲明。
