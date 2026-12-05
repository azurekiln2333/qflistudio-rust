#ifndef QFLI_TOOLCHAIN_H
#define QFLI_TOOLCHAIN_H

/* Additive Rust toolchain-only ABI-1 symbols.
 *
 * The existing qfli_miri.h is intentionally unchanged. These symbols are
 * optional, Android arm64-v8a/x86_64 implementation entry points. They do not
 * change QfliConfig, QfliAnalysisConfig, QfliResult or any legacy behavior.
 * Keep the adapter and its compiler/backend libraries loaded until process
 * exit, and destroy each session only after every active call has returned.
 */
#include "qfli_miri.h"

#ifdef __cplusplus
extern "C" {
#endif

/* Nonexecuting compiler-backed analysis with an explicit immutable project
 * snapshot root. The existing analysis config layout remains unchanged.
 * `config->source_path` must name an owned, regular file beneath project_root.
 * Project/sysroot roots must be absolute canonical lexical UTF-8 paths, owned
 * by the calling effective UID and not group/other writable. Both roots and
 * the entry are opened without following links before any backend is claimed.
 * Existing analysis options/layout and source-parent constructor stay intact.
 * Returns NULL on any invalid or unsupported input before claiming a backend.
 */
QfliSession *qfli_miri_create_analysis_with_project(
    const QfliAnalysisConfig *config,
    const char *backend_path,
    const char *project_root);

/* Execute Miri against a sealed, read-only project snapshot. This session has
 * no EmbeddedFileSystem, guest filesystem, project temporary or write access.
 * Its compiler loader reads only project_root and the pinned guest sysroot.
 * `argv` contains finite program arguments after the usual derived argv[0];
 * it accepts at most 64 strings, 16 KiB aggregate UTF-8 bytes and 4096 bytes
 * per string, with no NUL. The caller's array/strings are copied at creation.
 * The existing config ABI/input/output limits are not extended; Android's
 * wrapper applies its smaller cross-app limits before creation. Returns NULL
 * on any invalid or unsupported input before claiming a backend.
 */
QfliSession *qfli_miri_create_snapshot_run(
    const QfliConfig *config,
    const char *backend_path,
    const char *project_root,
    const char *const *argv,
    size_t argv_count);

/* Toolchain-only retained-output status. May overlap run/analyze while the
 * session is alive, and remains valid after completion until destroy. On
 * success writes bit 0 iff this session discarded at least one native output
 * byte after retaining its bounded prefix; every other bit is zero. The bit
 * is monotone and remains latched until destroy. Returns 0 for a toolchain
 * session, or -1 for a null/non-toolchain session or null flags pointer.
 * Dangling/foreign pointers are not valid inputs. Join every worker and
 * poll/cancel/output call before destroy. Truncation never stops execution.
 */
int32_t qfli_miri_toolchain_output_status(
    const QfliSession *session,
    uint32_t *flags);

#ifdef __cplusplus
}
#endif
#endif
