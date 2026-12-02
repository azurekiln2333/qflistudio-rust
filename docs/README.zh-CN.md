# QFLIRustCore
[English](../README.md) | 简体中文 | [繁體中文](README.zh-TW.md)

QFLIRustCore 是面向 Rust 学习者的离线编辑器和教程应用。

## 功能

- 编辑 Rust 源文件，在编辑器中查看编译器诊断。
- 从编辑器或终端运行 Rust 文件。
- 阅读 166 篇教程和 166 个配对代码示例。
- 从示例创建项目，23 个主题附带 Cargo 文件。Cargo 用于管理 Rust 项目。
- 查看 Rust 整数写法、类型范围和位运算结果。
- 查看 UTF-8 字节数、字符数和 Rust 转义。
- 查看 Rust 项目详情，不编译项目。

## 支持平台

应用安装包的目标平台：

- Android：arm64 和 x64。
- HarmonyOS：arm64。
- iOS：arm64。
- Linux：x64。
- macOS：arm64 和 x64。
- Windows：x64。

桌面运行需要在电脑上安装 Rust 编译器和 Cargo。

## 快速上手

1. 打开 QFLIRustCore。
2. 新建 Rust 项目。
3. 打开 `.rs` 文件。
4. 编辑 Rust 源码。
5. 点击**运行**。

## 隐私与权限

Rust 功能离线运行。Android 不申请联网权限。HarmonyOS 申请剪贴板读取权限来粘贴内容。

## 不支持

- 移动端终端不提供 `rustc` 和 Cargo 命令行工具。
- Cargo 不在线下载依赖或发布软件包。

## 相关项目

- [QFLIStudio Core](https://github.com/azurekiln2333/qflistudio-core) 提供共用应用组件。
- [Dart 应用](https://github.com/azurekiln2333/qflistudio-dart) 和 [Go 应用](https://github.com/azurekiln2333/qflistudio-go) 是 QFLIStudio 的其他语言应用。

## 许可证

本项目采用 GNU GPL v3.0，完整条款见 [LICENSE](../LICENSE)。

原生适配器采用 MIT OR Apache-2.0，上游组件保留各自许可证。详情见[原生组件许可证说明](../native/miri_adapter/README.md)。

开发者文档：[docs/development.md](development.md)
