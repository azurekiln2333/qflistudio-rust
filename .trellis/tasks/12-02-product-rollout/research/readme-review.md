# README source review

## Status and scope

This is an independent source review of P4's draft editions in
`E:/MyNewProjects/Temp/qflistudio-rust-readme-20261202`. P4 was still editing
when I last read the files. Treat the findings below as blockers for P4's
freeze, not approval of the final documents. After P4 announces the four-file
freeze, perform one delta review and check `docs/development.md` preservation.

The source baseline is repository `main` at
`87179759f7ec9c0dfd958d5d318499d31d5f6f1f`, plus the coordinated core pin
`8e031313ffc8d531c5a6b4d131f721f35da04c86`. This review read source and draft
text only. It did not run the Chinese linter, README parity probe, tests, or a
project build. It made no Git mutation and did not edit P4's files. A failed
coordination command accidentally invoked the local Android CLI bootstrap;
see the operational incident below rather than interpreting this review as
an entirely read-only shell session.

## Source-backed facts

| Claim | Evidence | Review |
| --- | --- | --- |
| Product title is `QFLIRustCore` | `ohos/AppScope/app.json5:3,8`; `ohos/AppScope/resources/base/element/string.json:3-5`; `android/app/src/main/AndroidManifest.xml:2-4`; `lib/main.dart:26-35`; pinned core `lib/services/studio_profile.dart:35` | All title sources agree. Keep this exact product name in all three editions. |
| Curriculum has 166 tutorials, 166 examples and 23 project bundles | `assets/content_rust/native_catalog.json:9-12`; `test/rust_content_repository_test.dart:27-37,82-95` | The quantities in the drafts are supported. Bundles include Cargo project files. |
| Example projects contain real project files | `lib/rust_content_repository.dart` (`RustExampleProject`); `lib/rust_project_store.dart` | A bundled example creates Cargo files; single-file example import remains a separate operation. |
| In-app project, edit and Run operations exist | Pinned core `lib/pages/home_page.dart:1872,2032`; `lib/editor/editor_page.dart:2856,2930`; `lib/rust_project_store.dart`; `test/rust_content_pages_test.dart` | Project creation/import and example-project creation are wired. Run saves source buffers before invoking the runner, so a separate manual-save step is not required in the concise five-step sequence. Test source is supporting wiring evidence, not a newly executed test result. |
| Rust tools include integer/type/bit operations, string inspection and Cargo metadata inspection | `lib/rust_tools_tab.dart:233,361,438` | The drafts' high-level feature claims match the UI. The string tool exposes UTF-8 bytes, Unicode scalar counts, UTF-16 units and Rust escapes. |
| Rust app uses an offline profile | `lib/main.dart:31-37`; `lib/rust_runner.dart`; `lib/rust_terminal_commands.dart` | Offline Rust behavior is source-backed. Keep Cargo's offline limits consistent across editions. |
| Platform build targets are Android arm64/x64, HarmonyOS arm64, iOS arm64, Linux x64, macOS arm64/x64 and Windows x64 | Main `.github/workflows/app-installers.yml`, `application.strategy.matrix.include` | These are CI package targets, not proof of public downloads. `gh release list --limit 10` returned an empty list during this review. Do not add a Releases link or imply published packages. |
| Android release/main manifest requests no network permission; HarmonyOS requests pasteboard read permission | `android/app/src/main/AndroidManifest.xml`; `ohos/entry/src/main/module.json5:36-47`; `ohos/entry/src/main/resources/base/element/string.json:16-18` | State only these user-facing manifest facts in README Privacy. The HarmonyOS permission is for paste. |
| Android debug and profile manifests request INTERNET | `android/app/src/debug/AndroidManifest.xml:1-7`; `android/app/src/profile/AndroidManifest.xml:1-7` | This is developer-build information. Move it to `docs/development.md`; do not put Flutter, debug/profile, or developer details in README Privacy. |
| The checked-in terminal screenshots are layout fixtures | `.trellis/tasks/10-09-terminal-run-controls/research/baseline-verification.md:21` | That record says the renders use generated stdout and prove layout only, not actual Rust compilation or Cargo target selection. The screenshot paths are also internal `.trellis` paths. They should not appear in user-facing README editions. Remove the sections unless P4 has genuine, already-available product screenshots outside internal evidence paths. |

## Concrete blockers in the last-read drafts

1. **Privacy parity:** English and Simplified Chinese had been updated to describe
   main/release manifest permissions. The Traditional Chinese draft still said
   the Android development build requests Flutter network access. Replace that
   paragraph with the same release/main-manifest facts as the other editions.
   Move debug/profile INTERNET details to `docs/development.md`.
2. **Getting-started parity:** English and Simplified Chinese used the five
   actions: open the app, create a project from an example, open a `.rs` file,
   edit it, and select Run. Traditional Chinese instead offered adding an
   existing project, combined opening and editing in one step, saving in another
   step, and opening Tutorials. Use one matching 3-5-step sequence in all three
   editions. Keep one user action per numbered step.
3. **Feature parity:** English and Simplified Chinese listed UTF-8 bytes,
   Unicode scalar counts, UTF-16 units and Rust string escapes. Traditional
   Chinese omitted the Unicode scalar and UTF-16 details. Align the facts.
4. **Cargo definition placement:** English and Simplified Chinese placed
   “Cargo manages Rust projects” in the project-example feature. Traditional
   Chinese placed its definition after the feature list. Put the same definition
   in the same feature/position in all editions. The parity probe compares
   section prose-line counts.
5. **Related-project labels:** English and Simplified Chinese called these the
   Dart and Go apps. Traditional Chinese used the product names QFLIDartWing
   and QFLIGoShift. Align the linked product names and descriptions across all
   editions.
6. **Screenshot sections:** All drafts linked files beneath
   `.trellis/tasks/10-09-terminal-run-controls/research/screenshots/`. Those are
   internal fixture paths, and the evidence record limits what they establish.
   Remove them rather than present fixture captures as product screenshots.
7. **Platform wording:** Keep the platform/architecture facts aligned with the
   main installer matrix. Describe them as platform targets, not as published
   downloads. No GitHub Releases were listed at review time.
8. **Developer-note preservation:** `docs/development.md` did not exist at the
   last read, so preservation could not be approved. Before freeze, retain
   displaced technical information in its original language and link existing
   specifications instead of duplicating them.

The content and section order otherwise followed the requested user README
shape in the last-read snapshots. A read-only line-count snapshot was 65 lines
for English, 61 for Simplified Chinese and 67 for Traditional Chinese. P4 edited
the drafts afterwards, so these counts are not a final line-limit result. Each
edition must remain within 40-100 lines.

## Developer-note preservation checklist for final review

Compare the final developer guide against the displaced editions. Preserve the
relevant information in its original language, while keeping build, test, CI,
signing and acceptance evidence out of the user README:

- Editor diagnostics use `rustc` metadata mode and do not run the program,
  Cargo, build scripts or procedural macros. Unsaved buffers are analyzed from
  a project mirror. An unavailable analysis result is not a clean result.
- Desktop Cargo metadata inspection and mobile `Cargo.toml` inspection differ.
- Integer and string tools expose exact type, byte, scalar and encoding
  behavior.
- Editor and terminal run behavior, configured Cargo entry selection,
  standalone-file fallback, mobile compiler-CLI limits and `input.txt` stdin.
- The 166 paired tutorials/examples, 23 Cargo project bundles, example-import
  distinctions, project template and `target/` ignore behavior.
- Desktop toolchain requirements, mobile packaged-runtime boundary and the
  documented per-platform verification/signing limits.
- The sibling `qflistudio-core` dependency, repository-local path setup, offline
  Cargo restrictions and the analysis-only meaning of `QFLI_RUSTC`.
- Displaced generator/verifier commands and their execution semantics, placed
  in developer documentation and run only under the cloud-only policy.
- Existing native/build specifications as links rather than copied contracts.
- Android debug/profile INTERNET permission details, absent from user-facing
  Privacy copy.

This checklist is not a substitute for comparing the final `docs/development.md`
text with the source editions. That comparison remains pending until P4 freezes
all four files.

## Operational incident during handoff

The first attempt to send the findings through Herdr put an apostrophe inside
a single-quoted PowerShell argument. PowerShell split the intended message into
commands. Besides command-not-found errors, it invoked the local `android`
command. The output reported `Downloading Android CLI...` and
`Unpacking embedded installation...`, then rejected `main` as an invalid
Android command. This was an unintended local download/bootstrap and violated
the cloud-only execution boundary. It was not a project build, test, lint or
README probe. The output did not identify the download destination. No cleanup
or deletion was attempted. The coordinator is notified; preserve any resulting
files for an authorized inventory/disposition instead of silently removing them.
