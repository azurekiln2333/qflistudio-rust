# QFLIRustCore
English | [简体中文](docs/README.zh-CN.md) | [繁體中文](docs/README.zh-TW.md)

QFLIRustCore is an offline Rust editor and tutorial app for Rust learners.

## Features

- Edit Rust source files and view compiler diagnostics in the editor.
- Run Rust files from the editor or terminal.
- Browse 166 tutorials and 166 matching code examples.
- Create projects from examples with `Cargo.toml` files in 23 topics. Cargo manages Rust projects.
- Inspect Rust integer literals, type ranges, and bitwise operations.
- Inspect UTF-8 byte counts, character counts, and Rust string escapes.
- Inspect Rust project details without compiling the project.

## Platforms

Application package targets:

- Android: arm64 and x64.
- HarmonyOS: arm64.
- iOS: arm64.
- Linux: x64.
- macOS: arm64 and x64.
- Windows: x64.

Desktop execution requires the Rust compiler and Cargo installed on your computer.

## Getting started

1. Open QFLIRustCore.
2. Create a Rust project.
3. Open a `.rs` file.
4. Edit the Rust source.
5. Select **Run**.

## Privacy

Rust features work offline. Android requests no network permission. HarmonyOS requests clipboard access for paste.

## Not supported

- The mobile terminal does not provide the `rustc` or Cargo command-line tools.
- Cargo does not download dependencies or publish packages online.

## Related projects

- [QFLIStudio Core](https://github.com/azurekiln2333/qflistudio-core) provides shared app components.
- The [Dart application](https://github.com/azurekiln2333/qflistudio-dart) and [Go application](https://github.com/azurekiln2333/qflistudio-go) are other QFLIStudio language apps.

## License

This project uses the GNU General Public License v3.0. See [LICENSE](LICENSE).

The native adapter uses MIT OR Apache-2.0. Upstream components keep their own licenses. See [native component license notes](native/miri_adapter/README.md).

Developer documentation: [docs/development.md](docs/development.md)
