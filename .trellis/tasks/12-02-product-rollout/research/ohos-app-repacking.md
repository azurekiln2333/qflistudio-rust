# OHOS APP repacking: source evidence and approved binding

## Status and scope

FROZEN for P5 (`w6C:p5`), 2026-12-03. The coordinator accepted the upstream
research and approved the repair below. This report is the research worker's
sole owned new file. No product code, other reports or `icon/` were changed.
Amendment3 remains PAUSED and was not reread.

## Immutable upstream evidence

Repository: `openharmony/developtools_packing_tool`.
Commit: `b2aa3f6abcdb0f2d3a63f5220019465e412fe22a`.
Sources were read as text through GitHub Contents API and decoded in memory.
Line references are source lines, not rendered HTML lines.

- [Compressor.java](https://github.com/openharmony/developtools_packing_tool/blob/b2aa3f6abcdb0f2d3a63f5220019465e412fe22a/adapter/ohos/Compressor.java#L1586-L1695):
  `compressAppMode()`, lines 1607-1619, selects a temporary rebuilt HAP unless
  replacement is disabled. Lines 1656-1662 embed the selected HAP in the APP.
  `compressPackinfoIntoHap()`, lines 2289-2329, opens a new ZIP, skips root
  `pack.info`, copies the remaining entry streams, and inserts the supplied
  APP `pack.info` as a STORED entry. Lines 2297-2307 clone STORED entry metadata
  but create fresh entries for other methods and recompress their content.
  Thus original HAP archive bytes, size, ZIP metadata and compressed bytes
  are not preserved invariants. Regular-file uncompressed content other than
  root `pack.info` is copied unchanged by this helper.
- [Utility.java](https://github.com/openharmony/developtools_packing_tool/blob/b2aa3f6abcdb0f2d3a63f5220019465e412fe22a/adapter/ohos/Utility.java#L64-L78):
  line 74 initializes `replacePackInfo` to an empty string.
  `isReplacePackInfo()`, lines 470-472, returns true unless the value equals
  literal `"false"` (`FALSE_STRING`, line 45). Replacement is enabled by default.
- [CommandParser.java](https://github.com/openharmony/developtools_packing_tool/blob/b2aa3f6abcdb0f2d3a63f5220019465e412fe22a/adapter/ohos/CommandParser.java#L262-L269):
  line 69 declares `--replace-pack-info`; lines 266-268 forward its value to
  `Utility.setReplacePackInfo()`.
  [README_zh.md:76-103](https://github.com/openharmony/developtools_packing_tool/blob/b2aa3f6abcdb0f2d3a63f5220019465e412fe22a/README_zh.md#L76-L103)
  documents the option and its default `true` at line 99.
- The bypass is proven for ordinary Java `app` mode only:
  `Compressor.compressExcute()`, lines 571-578, dispatches ordinary, fast and
  multi-app modes separately. `compressAppMode()`, lines 1610-1613, selects the
  original HAP when false. `compressFile()`, lines 2966-2988, streams that
  selected file into the outer APP; outer compression alone does not change
  the extracted member bytes.
- SO deduplication is a separate transformation path. `Utility.java:71`
  defaults it to `false`; `isDeduplicateSo()`, lines 428-429, parses that value.
  [SODeduplicator.java:94-108](https://github.com/openharmony/developtools_packing_tool/blob/b2aa3f6abcdb0f2d3a63f5220019465e412fe22a/adapter/ohos/SODeduplicator.java#L94-L108)
  returns module paths unchanged when deduplication is disabled.
  [PackInfo.java:25-54](https://github.com/openharmony/developtools_packing_tool/blob/b2aa3f6abcdb0f2d3a63f5220019465e412fe22a/adapter/ohos/PackInfo.java#L25-L54)
  is a metadata model, not the repacking implementation.

## Hosted failure and evidence boundary

Installer run `47024576977`, OHOS job `143976095600`, used PR2 head
`3970a86e7f820348864d6418f01cf55c8338beda` and checked out synthetic PR merge
`89efffdc6dd6b64efeb45a6ebe4057de65f8f849` (not a completed PR merge).
[Job evidence](https://github.com/azurekiln2333/qflistudio-rust/actions/runs/47024576977/job/143976095600)
shows Flutter's unsigned HAP reported as 359.3 MB, followed by successful
`PackageHap`, `PackageApp` and `assembleApp`. Packaging failed on
2026-12-03 at 04:30:30Z with:

> OHOS APP nested HAP size differs from the separately recorded HAP

At project commit `3970a86e7f820348864d6418f01cf55c8338beda`,
`tool/ci/package_installer.py:474-494` incorrectly requires original module HAP
whole-file equality with the APP member. `tool/ci/app_build.py:1160-1177`
runs APP assembly before recording the products. APP assembly reruns
`PackageHap`; the initial Flutter HAP is not proven identical to that later
module output. Source establishes the permitted repacking behavior, not the
exact binary delta in this failed run. No package bytes were downloaded.

## Hvigor and bundled JAR: unproven

The project pins SDK release `26.0.0.821`, archive SHA-256
`0cbdf7ac5c1be1e42694d448ffaee0c0be0ba9a948197e2bc5b61ca5bdc481f2`.
`tool/ci/app_build.py:1054-1063` supplies project/product/build-mode,
`assembleApp` and `--no-daemon`; no pack-info replacement option is supplied.
Neither Hvigor forwarding of `--replace-pack-info false` nor a
`-p replacePackInfo=false` property is proven. The inspected
[SDK mirror workflow](https://github.com/ErBWs/ohos-sdk/blob/8b294a949bdf7191e1a7ffa878be748c9032983b/.github/workflows/action.yml#L58-L104)
repackages command-line tools; it does not establish plugin forwarding or
bundled JAR equivalence to the upstream commit. Do not assume either.

## Minimal approved repair for P5

1. Preserve the independently recorded original module HAP and APP, including
   their confined paths, sizes, SHA-256 values and source/core/SDK/runtime
   identities. Do not overwrite the original HAP record with derived bytes.
2. From the recorded APP, require one safe root-level HAP member. Compare its
   regular-file inventory with the original HAP by canonical path, expanded
   size and streamed SHA-256. Reject additions, omissions or changed content
   except root `pack.info`. Do not compare ZIP compression or directory-entry
   metadata as payload. Keep duplicate/case-collision, traversal, link and
   encryption rejection plus existing member/expanded-byte/metadata bounds.
3. Require nested root `pack.info` bytes to equal APP root `pack.info`.
   Retain semantic app/version/module/package checks and independent
   runtime/ABI/payload verification. Reject other transformations, including
   native-payload changes; do not widen the exception beyond root `pack.info`.
4. Stream the exact nested HAP bytes to the canonical final HAP output without
   reconstructing its ZIP. Bind the derived record to APP hash, member name,
   nested size/hash and the independent original-HAP content comparison.
5. Require final standalone HAP size/SHA-256 to equal the APP member exactly.
   Keep original input provenance separate from derived final output metadata.
   Update staging, retained-input and finalization contracts coherently;
   finalization must recheck both original-input and exact-final bindings.

This is approved source-level guidance, not implemented or validated repair
coverage. No local build, execution of product/helper code, test, lint, syntax
check, install, artifact download, Git write or CI control was performed.
Hosted repair checks and package evidence remain P5/coordinator work. Signing,
provisioning, device installation and UI acceptance remain separate gates.
