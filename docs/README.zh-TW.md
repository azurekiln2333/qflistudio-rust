# QFLIRustCore
[English](../README.md) | [简体中文](README.zh-CN.md) | 繁體中文

QFLIRustCore 是提供給 Rust 學習者離線編寫專案與閱讀教學的應用程式。

## 功能

- 編輯 Rust 原始碼，並在編輯器查看編譯器診斷。
- 從編輯器或終端執行 Rust 檔案。
- 閱讀 166 篇教學與 166 個配對程式碼範例。
- 從範例建立專案，其中 23 個主題附帶 Cargo 檔案。Cargo 用於管理 Rust 專案。
- 查看 Rust 整數寫法、型別範圍與位元運算結果。
- 查看 UTF-8 位元組數、字元數與 Rust 字串跳脫寫法。
- 查看 Rust 專案詳情，不編譯專案。

## 支援平台

應用程式套件目標平台：

- Android：arm64 與 x64。
- HarmonyOS：arm64。
- iOS：arm64。
- Linux：x64。
- macOS：arm64 與 x64。
- Windows：x64。

桌面執行需要在電腦安裝 Rust 編譯器與 Cargo。

## 開始使用

1. 開啟 QFLIRustCore。
2. 建立 Rust 專案。
3. 開啟 `.rs` 檔案。
4. 編輯 Rust 原始碼。
5. 點選**執行**。

## 隱私與權限

Rust 功能離線執行。Android 不申請網路權限。HarmonyOS 申請剪貼簿讀取權限，用於貼上內容。

## 不支援

- 行動端終端不提供 `rustc` 與 Cargo 命令列工具。
- Cargo 不會線上下載相依套件或發佈套件。

## 相關專案

- [QFLIStudio Core](https://github.com/azurekiln2333/qflistudio-core) 提供共用應用程式元件。
- [Dart 應用程式](https://github.com/azurekiln2333/qflistudio-dart) 與 [Go 應用程式](https://github.com/azurekiln2333/qflistudio-go) 是 QFLIStudio 的其他語言應用程式。

## 授權條款

本專案採用 GNU GPL v3.0，完整條款請見 [LICENSE](../LICENSE)。

原生配接器採用 MIT OR Apache-2.0，上游元件保留各自的授權條款。詳情請見[原生元件授權說明](../native/miri_adapter/README.md)。

開發者文件：[docs/development.md](development.md)
