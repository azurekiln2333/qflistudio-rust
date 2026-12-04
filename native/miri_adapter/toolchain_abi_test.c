// Real additive ABI-1 probes. Build/run ONLY on GitHub-hosted Android runners.
// Usage: toolchain_abi_test <adapter.so> <guest-sysroot> <backend.so>
//                          <fresh-private-test-directory>
// The harness prepares real inputs, outside sentinels and special files. It
// rejects root execution so ownership/search-only negatives cannot pass via
// root privileges. No mock runtime, missing sentinel or desktop pass counts.
#define _GNU_SOURCE 1
#include "qfli_toolchain.h"

#undef NDEBUG
#include <assert.h>
#include <dirent.h>
#include <dlfcn.h>
#include <errno.h>
#include <fcntl.h>
#include <inttypes.h>
#include <pthread.h>
#include <stdarg.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/un.h>
#include <time.h>
#include <unistd.h>

#if !defined(__ANDROID__) || (!defined(__aarch64__) && !defined(__x86_64__))
#error "Execute the toolchain ABI suite on Android arm64-v8a/x86_64 only"
#endif

// Compile against the actual selected NDK headers on BOTH supported ABIs.
_Static_assert(O_RDONLY == 0 && O_NONBLOCK == 04000, "Android file flags");
_Static_assert(O_CLOEXEC == 02000000 && O_PATH == 010000000, "Android path flags");
#if defined(__aarch64__)
_Static_assert(O_DIRECTORY == 040000 && O_NOFOLLOW == 0100000, "NDK arm64 overrides");
#else
_Static_assert(O_DIRECTORY == 0200000 && O_NOFOLLOW == 0400000, "NDK x64 generic flags");
#endif
_Static_assert(sizeof(void *) == 8 && sizeof(size_t) == 8, "64-bit ABI");
_Static_assert(sizeof(QfliConfig) == 72, "legacy run config layout");
_Static_assert(offsetof(QfliConfig, source_path) == 8, "source offset");
_Static_assert(offsetof(QfliConfig, sysroot_path) == 16, "sysroot offset");
_Static_assert(offsetof(QfliConfig, stdin_data) == 24, "stdin offset");
_Static_assert(offsetof(QfliConfig, stdin_len) == 32, "stdin length offset");
_Static_assert(offsetof(QfliConfig, max_basic_blocks) == 40, "block offset");
_Static_assert(offsetof(QfliConfig, timeout_ms) == 48, "timeout offset");
_Static_assert(offsetof(QfliConfig, max_output_bytes) == 56, "output offset");
_Static_assert(offsetof(QfliConfig, max_guest_memory_bytes) == 64, "memory offset");
_Static_assert(sizeof(QfliAnalysisConfig) == 56, "legacy analysis config layout");
_Static_assert(offsetof(QfliAnalysisConfig, crate_name) == 24, "crate name offset");
_Static_assert(offsetof(QfliAnalysisConfig, edition) == 32, "edition offset");
_Static_assert(offsetof(QfliAnalysisConfig, crate_type) == 36, "crate type offset");
_Static_assert(offsetof(QfliAnalysisConfig, timeout_ms) == 40, "analysis timeout offset");
_Static_assert(offsetof(QfliAnalysisConfig, max_output_bytes) == 48, "analysis output offset");
_Static_assert(sizeof(QfliResult) == 24, "legacy result layout");
_Static_assert(offsetof(QfliResult, state) == 0 && offsetof(QfliResult, exit_code) == 4,
               "legacy result status offsets");
_Static_assert(offsetof(QfliResult, basic_blocks) == 8
               && offsetof(QfliResult, peak_guest_memory_bytes) == 16, "legacy counters");

static QfliSession *(*snapshot_run)(const QfliConfig *, const char *, const char *,
                                     const char *const *, size_t);
static QfliSession *(*project_analysis)(const QfliAnalysisConfig *, const char *, const char *);
static QfliSession *(*legacy_run)(const QfliConfig *, const char *);
static QfliSession *(*legacy_analysis)(const QfliAnalysisConfig *, const char *);
static int32_t (*run_session)(QfliSession *);
static int32_t (*analyze_session)(QfliSession *);
static void (*cancel_session)(QfliSession *);
static size_t (*copy_output)(const QfliSession *, uint32_t, uint8_t *, size_t);
static int32_t (*get_result)(const QfliSession *, QfliResult *);
static int32_t (*output_status)(const QfliSession *, uint32_t *);
static void (*destroy_session)(QfliSession *);
static const char *sysroot;
static const char *backend;

static void path_join(char *buffer, size_t size, const char *parent, const char *name) {
    int count = snprintf(buffer, size, "%s/%s", parent, name);
    assert(count > 0 && (size_t)count < size);
}

static void write_bytes(const char *path, const void *bytes, size_t count) {
    int fd = open(path, O_WRONLY | O_CREAT | O_TRUNC | O_NOFOLLOW | O_CLOEXEC, 0600);
    assert(fd >= 0);
    const uint8_t *cursor = bytes;
    while (count) {
        ssize_t wrote = write(fd, cursor, count);
        if (wrote < 0 && errno == EINTR) { continue; }
        assert(wrote > 0);
        cursor += wrote;
        count -= (size_t)wrote;
    }
    assert(close(fd) == 0);
}

static void write_text(const char *path, const char *text) {
    write_bytes(path, text, strlen(text));
}

static void write_format(const char *path, const char *format, ...) {
    char text[16384];
    va_list args;
    va_start(args, format);
    int count = vsnprintf(text, sizeof(text), format, args);
    va_end(args);
    assert(count > 0 && (size_t)count < sizeof(text));
    write_bytes(path, text, (size_t)count);
}

static QfliConfig config_for(const char *source, size_t output_limit) {
    return (QfliConfig) {
        .abi_version = 1, .source_path = source, .sysroot_path = sysroot,
        .max_basic_blocks = 100000000, .timeout_ms = 60000,
        .max_output_bytes = output_limit, .max_guest_memory_bytes = 256 * 1024 * 1024,
    };
}

static QfliAnalysisConfig analysis_for(const char *source, size_t output_limit) {
    return (QfliAnalysisConfig) {
        .abi_version = 1, .source_path = source, .sysroot_path = sysroot,
        .crate_name = "qfli_user_program", .edition = 2024, .crate_type = QFLI_ANALYSIS_CRATE_BIN,
        .timeout_ms = 60000, .max_output_bytes = output_limit,
    };
}

static uint64_t monotonic_ms(void) {
    struct timespec now;
    assert(clock_gettime(CLOCK_MONOTONIC, &now) == 0);
    return (uint64_t)now.tv_sec * 1000 + (uint64_t)now.tv_nsec / 1000000;
}

static void poll_delay(void) {
    struct timespec pause = { .tv_nsec = 1000000 };
    nanosleep(&pause, NULL);
}

static QfliResult result_of(QfliSession *session) {
    QfliResult result;
    assert(get_result(session, &result) == 0);
    return result;
}

static void expect_result(QfliSession *session, uint32_t state, int32_t code) {
    QfliResult result = result_of(session);
    if (result.state != state || result.exit_code != code) {
        fprintf(stderr, "state=%u exit=%d, expected state=%u exit=%d\n",
                result.state, result.exit_code, state, code);
        for (uint32_t channel = 0; channel != 3; ++channel) {
            uint8_t text[4096];
            size_t length = copy_output(session, channel, text, sizeof(text));
            fwrite(text, 1, length < sizeof(text) ? length : sizeof(text), stderr);
        }
        abort();
    }
}

static char *output(QfliSession *session, uint32_t channel) {
    size_t length = copy_output(session, channel, NULL, 0);
    assert(length <= 16 * 1024 * 1024);
    char *text = calloc(length + 1, 1);
    assert(text);
    assert(copy_output(session, channel, (uint8_t *)text, length) == length);
    return text;
}

static void expect_output(QfliSession *session, uint32_t channel, const char *expected) {
    char *text = output(session, channel);
    assert(strcmp(text, expected) == 0);
    free(text);
}

static void expect_contains(QfliSession *session, uint32_t channel, const char *expected) {
    char *text = output(session, channel);
    assert(strstr(text, expected));
    free(text);
}

static void expect_flags(QfliSession *session, uint32_t expected) {
    uint32_t flags = UINT32_MAX;
    assert(output_status(session, &flags) == 0 && flags == expected);
}

// Exact raw-byte/tree inventory, not a root mtime or a count-only assertion.
// Temporary guest entries, rewrites, replacement inodes and changed modes fail.
struct TreeEntry {
    char path[4096];
    struct stat metadata;
    uint8_t *bytes;
    size_t length;
};
struct Tree { struct TreeEntry *entries; size_t count; };

static void inventory(struct Tree *tree, const char *path) {
    tree->entries = realloc(tree->entries, (tree->count + 1) * sizeof(*tree->entries));
    assert(tree->entries);
    struct TreeEntry *entry = &tree->entries[tree->count++];
    memset(entry, 0, sizeof(*entry));
    assert(strlen(path) < sizeof(entry->path));
    strcpy(entry->path, path);
    assert(lstat(path, &entry->metadata) == 0);
    if (S_ISREG(entry->metadata.st_mode)) {
        int fd = open(path, O_RDONLY | O_NOFOLLOW | O_CLOEXEC);
        assert(fd >= 0 && entry->metadata.st_size >= 0);
        entry->length = (size_t)entry->metadata.st_size;
        entry->bytes = malloc(entry->length + 1);
        assert(entry->bytes);
        size_t offset = 0;
        while (offset < entry->length) {
            ssize_t count = read(fd, entry->bytes + offset, entry->length - offset);
            if (count < 0 && errno == EINTR) { continue; }
            assert(count > 0);
            offset += (size_t)count;
        }
        uint8_t extra;
        assert(read(fd, &extra, 1) == 0 && close(fd) == 0);
    } else if (S_ISDIR(entry->metadata.st_mode)) {
        DIR *dir = opendir(path);
        assert(dir);
        struct dirent *child;
        while ((child = readdir(dir))) {
            if (!strcmp(child->d_name, ".") || !strcmp(child->d_name, "..")) { continue; }
            char next[4096];
            path_join(next, sizeof(next), path, child->d_name);
            inventory(tree, next);
        }
        assert(closedir(dir) == 0);
    } else {
        // Sealed snapshots tested for immutability contain regular inputs only.
        assert(!"special file in immutable snapshot inventory");
    }
}

static int compare_entries(const void *left, const void *right) {
    return strcmp(((const struct TreeEntry *)left)->path, ((const struct TreeEntry *)right)->path);
}

static void expect_same_tree(const struct Tree *before, const char *root) {
    struct Tree after = {0};
    inventory(&after, root);
    qsort(after.entries, after.count, sizeof(*after.entries), compare_entries);
    assert(before->count == after.count);
    for (size_t index = 0; index < after.count; ++index) {
        const struct TreeEntry *a = &before->entries[index];
        struct TreeEntry *b = &after.entries[index];
        assert(!strcmp(a->path, b->path));
        assert(a->metadata.st_dev == b->metadata.st_dev && a->metadata.st_ino == b->metadata.st_ino);
        assert(a->metadata.st_mode == b->metadata.st_mode && a->metadata.st_uid == b->metadata.st_uid);
        assert(a->metadata.st_gid == b->metadata.st_gid && a->length == b->length);
        assert(a->metadata.st_mtim.tv_sec == b->metadata.st_mtim.tv_sec
               && a->metadata.st_mtim.tv_nsec == b->metadata.st_mtim.tv_nsec);
        assert(!memcmp(a->bytes ? a->bytes : (const uint8_t *)"",
                       b->bytes ? b->bytes : (const uint8_t *)"", a->length));
        free(b->bytes);
    }
    free(after.entries);
}

static void check_nested_and_isolation(const char *base) {
    char root[4096], src[4096], bin[4096], source[4096], shared[4096], helper[4096], data[4096], included[4096];
    path_join(root, sizeof(root), base, "sealed"); assert(mkdir(root, 0700) == 0);
    path_join(src, sizeof(src), root, "src"); assert(mkdir(src, 0700) == 0);
    path_join(bin, sizeof(bin), src, "bin"); assert(mkdir(bin, 0700) == 0);
    path_join(source, sizeof(source), bin, "example.rs");
    path_join(shared, sizeof(shared), root, "shared.rs");
    path_join(helper, sizeof(helper), bin, "helper.rs");
    path_join(data, sizeof(data), root, "data.txt");
    path_join(included, sizeof(included), root, "included.rs");
    write_text(shared, "pub fn value() -> u32 { 42 }\n");
    write_text(helper, "pub fn value() -> u32 { 7 }\n");
    write_text(included, "fn included_value() -> u32 { 11 }\n");
    write_text(data, "SEALED INPUT\n");
    write_text(source,
        "#[path=\"../../shared.rs\"] mod shared; mod helper;\n"
        "include!(\"../../included.rs\");\n"
        "const TEXT: &str = include_str!(\"../../data.txt\");\n"
        "const BYTES: &[u8] = include_bytes!(\"../../data.txt\");\n"
        "fn main() {\n"
        " let args: Vec<String> = std::env::args().collect();\n"
        " assert_eq!(args, vec![\"example\", \"\", \"--edition=2015\", \"雪🦀\"]);\n"
        " assert_eq!((shared::value(), helper::value(), included_value()), (42, 7, 11));\n"
        " assert_eq!(TEXT, \"SEALED INPUT\\n\"); assert_eq!(BYTES, TEXT.as_bytes());\n"
        " println!(\"snapshot ok\"); eprintln!(\"stderr ok\");\n"
        "}\n");
    struct Tree before = {0}; inventory(&before, root);
    qsort(before.entries, before.count, sizeof(*before.entries), compare_entries);
    char cwd[4096], after_cwd[4096]; assert(getcwd(cwd, sizeof(cwd)));
    QfliConfig config = config_for(source, 131072);
    char arg1[] = "", arg2[] = "--edition=2015", arg3[] = "雪🦀";
    const char *args[] = { arg1, arg2, arg3 };
    char copied_root[4096], copied_source[4096], copied_sysroot[4096];
    strcpy(copied_root, root); strcpy(copied_source, source); strcpy(copied_sysroot, sysroot);
    config.source_path = copied_source; config.sysroot_path = copied_sysroot;
    QfliSession *session = snapshot_run(&config, backend, copied_root, args, 3);
    assert(session);
    expect_flags(session, 0);
    assert(output_status(session, NULL) == -1);
    memset(copied_root, 'x', strlen(copied_root));
    memset(copied_source, 'x', strlen(copied_source));
    memset(copied_sysroot, 'x', strlen(copied_sysroot));
    memset(arg2, 'x', strlen(arg2)); memset(arg3, 'x', strlen(arg3)); args[0] = NULL;
    assert(analyze_session(session) == -1 && result_of(session).state == QFLI_READY);
    expect_same_tree(&before, root); // Constructor alone must not make a temp.
    assert(run_session(session) == 0); expect_result(session, QFLI_FINISHED, 0);
    expect_output(session, QFLI_STDOUT, "snapshot ok\n");
    expect_output(session, QFLI_STDERR, "stderr ok\n"); expect_flags(session, 0);
    assert(run_session(session) == -1);
    destroy_session(session);
    assert(getcwd(after_cwd, sizeof(after_cwd)) && !strcmp(cwd, after_cwd));
    expect_same_tree(&before, root);

    QfliAnalysisConfig analysis = analysis_for(source, 131072);
    strcpy(copied_root, root); strcpy(copied_source, source); strcpy(copied_sysroot, sysroot);
    char crate_name[] = "qfli_user_program";
    analysis.source_path = copied_source; analysis.sysroot_path = copied_sysroot;
    analysis.crate_name = crate_name;
    session = project_analysis(&analysis, backend, copied_root); assert(session);
    memset(copied_root, 'x', strlen(copied_root)); memset(crate_name, 'x', strlen(crate_name));
    memset(copied_source, 'x', strlen(copied_source)); memset(copied_sysroot, 'x', strlen(copied_sysroot));
    assert(run_session(session) == -1 && result_of(session).state == QFLI_READY);
    assert(analyze_session(session) == 0); expect_result(session, QFLI_FINISHED, 0);
    expect_output(session, QFLI_STDOUT, ""); expect_output(session, QFLI_STDERR, "");
    expect_output(session, QFLI_DIAGNOSTICS, "");
    expect_flags(session, 0); destroy_session(session); expect_same_tree(&before, root);

    // Legacy Android still refuses this host; this is NOT execution proof of
    // its narrower source-parent semantics. The unchanged OHOS suite owns that.
    analysis = analysis_for(source, 131072);
    session = legacy_analysis(&analysis, backend); assert(session);
    uint32_t flags = 99; assert(output_status(session, &flags) == -1 && flags == 99);
    assert(analyze_session(session) == 0); expect_result(session, QFLI_INTERNAL_ERROR, 1);
    expect_contains(session, QFLI_DIAGNOSTICS, "compiler boundary");
    destroy_session(session); expect_same_tree(&before, root);
    for (size_t index = 0; index < before.count; ++index) { free(before.entries[index].bytes); }
    free(before.entries);
}

static void check_pinned_project_root(const char *base) {
    char root[4096], retained[4096], source[4096];
    path_join(root, sizeof(root), base, "pinned-root"); assert(mkdir(root, 0700) == 0);
    path_join(retained, sizeof(retained), base, "pinned-original");
    path_join(source, sizeof(source), root, "main.rs");
    write_text(source, "fn main() { println!(\"original pinned root\"); }\n");
    QfliConfig config = config_for(source, 131072);
    QfliAnalysisConfig analysis = analysis_for(source, 131072);
    QfliSession *run = snapshot_run(&config, backend, root, NULL, 0); assert(run);
    QfliSession *check = project_analysis(&analysis, backend, root); assert(check);
    // Harness-controlled rename after creation proves reads use the already
    // pinned descriptor, not a fresh open/canonicalization of the old pathname.
    // Next's sealed snapshot lease separately forbids cooperating mutations.
    assert(rename(root, retained) == 0 && mkdir(root, 0700) == 0);
    write_text(source, "compile_error!(\"replacement root must never be read\"); fn main() {}\n");
    struct Tree original = {0}, replacement = {0};
    inventory(&original, retained); inventory(&replacement, root);
    qsort(original.entries, original.count, sizeof(*original.entries), compare_entries);
    qsort(replacement.entries, replacement.count, sizeof(*replacement.entries), compare_entries);
    assert(run_session(run) == 0); expect_result(run, QFLI_FINISHED, 0);
    expect_output(run, QFLI_STDOUT, "original pinned root\n"); destroy_session(run);
    assert(analyze_session(check) == 0); expect_result(check, QFLI_FINISHED, 0);
    expect_output(check, QFLI_DIAGNOSTICS, ""); destroy_session(check);
    expect_same_tree(&original, retained); expect_same_tree(&replacement, root);
    for (size_t i = 0; i < original.count; ++i) { free(original.entries[i].bytes); }
    for (size_t i = 0; i < replacement.count; ++i) { free(replacement.entries[i].bytes); }
    free(original.entries); free(replacement.entries);
}

static void check_guest_filesystem_isolation(const char *base) {
    char root[4096], source[4096], data[4096];
    path_join(root, sizeof(root), base, "guest-isolation"); assert(mkdir(root, 0700) == 0);
    path_join(source, sizeof(source), root, "main.rs");
    path_join(data, sizeof(data), root, "data.txt"); write_text(data, "SEALED INPUT\n");
    const char *operations[] = {
        "let _ = std::fs::read_to_string(\"data.txt\").unwrap();",
        "std::fs::write(\"must-not-exist\", b\"wrong\").unwrap();",
        "std::fs::create_dir(\"must-not-exist-dir\").unwrap();",
    };
    for (size_t operation = 0; operation != sizeof(operations) / sizeof(*operations); ++operation) {
        write_format(source, "fn main() { %s println!(\"UNREACHABLE-FS-SUCCESS\"); }\n", operations[operation]);
        struct Tree before = {0}; inventory(&before, root);
        qsort(before.entries, before.count, sizeof(*before.entries), compare_entries);
        QfliConfig config = config_for(source, 131072);
        QfliSession *session = snapshot_run(&config, backend, root, NULL, 0); assert(session);
        expect_same_tree(&before, root);
        assert(run_session(session) == 0);
        QfliResult result = result_of(session);
        assert(result.state == QFLI_FINISHED && result.exit_code != 0 && result.basic_blocks > 0);
        // Existing Miri isolation can abort rather than return an ordinary
        // guest I/O error. Do not assume a new read-only guest filesystem.
        char *diag = output(session, QFLI_DIAGNOSTICS), *err = output(session, QFLI_STDERR);
        assert(strstr(diag, "isolation") || strstr(diag, "isolated")
               || strstr(err, "isolation") || strstr(err, "isolated"));
        expect_output(session, QFLI_STDOUT, ""); free(diag); free(err);
        destroy_session(session); expect_same_tree(&before, root);
        for (size_t i = 0; i < before.count; ++i) { free(before.entries[i].bytes); }
        free(before.entries);
    }
}

static void check_arguments_and_validation(const char *base) {
    char root[4096], source[4096], outside[4096], link[4096], fake_backend[4096];
    path_join(root, sizeof(root), base, "validation"); assert(mkdir(root, 0700) == 0);
    path_join(source, sizeof(source), root, "main.rs"); write_text(source, "fn main() {}\n");
    path_join(outside, sizeof(outside), base, "outside.rs"); write_text(outside, "fn main() {}\n");
    path_join(fake_backend, sizeof(fake_backend), base, "not-a-backend.so");
    write_text(fake_backend, "not loaded: invalid roots must not claim this identity\n");
    QfliConfig config = config_for(source, 131072);
    QfliAnalysisConfig analysis = analysis_for(source, 131072);
    assert(!snapshot_run(NULL, backend, root, NULL, 0));
    assert(!project_analysis(NULL, backend, root));
    assert(!snapshot_run(&config, backend, NULL, NULL, 0));
    assert(!project_analysis(&analysis, backend, NULL));
    assert(!snapshot_run(&config, backend, root, NULL, 1));
    const char *bad_args[] = { NULL }; assert(!snapshot_run(&config, backend, root, bad_args, 1));
    char invalid_utf8[] = { (char)0xff, 0 }; bad_args[0] = invalid_utf8;
    assert(!snapshot_run(&config, backend, root, bad_args, 1));
    const char *args[65]; for (size_t i = 0; i != 65; ++i) { args[i] = ""; }
    assert(!snapshot_run(&config, backend, root, args, 65));
    char big[4098]; memset(big, 'a', sizeof(big) - 1); big[sizeof(big) - 1] = 0;
    args[0] = big; assert(!snapshot_run(&config, backend, root, args, 1));
    big[4096] = 0; for (size_t i = 0; i != 5; ++i) { args[i] = big; }
    assert(!snapshot_run(&config, backend, root, args, 5));
    config.stdin_len = 16 * 1024 * 1024 + 1;
    assert(!snapshot_run(&config, backend, root, NULL, 0));
    config.stdin_len = 1; assert(!snapshot_run(&config, backend, root, NULL, 0)); config.stdin_len = 0;
    config.max_basic_blocks = 0; assert(!snapshot_run(&config, backend, root, NULL, 0));
    config = config_for(source, 1023); assert(!snapshot_run(&config, backend, root, NULL, 0));
    config = config_for(outside, 131072); analysis.source_path = outside;
    assert(!snapshot_run(&config, fake_backend, root, NULL, 0));
    assert(!project_analysis(&analysis, fake_backend, root));
    config = config_for(source, 131072); analysis = analysis_for(source, 131072);
    assert(chmod(root, 0770) == 0);
    assert(!snapshot_run(&config, fake_backend, root, NULL, 0));
    assert(!project_analysis(&analysis, fake_backend, root)); assert(chmod(root, 0700) == 0);
    assert(chmod(root, 0702) == 0);
    assert(!snapshot_run(&config, fake_backend, root, NULL, 0));
    assert(!project_analysis(&analysis, fake_backend, root)); assert(chmod(root, 0700) == 0);
    path_join(link, sizeof(link), base, "linked-root"); assert(symlink(root, link) == 0);
    assert(!snapshot_run(&config, fake_backend, link, NULL, 0));
    assert(!project_analysis(&analysis, fake_backend, link));
    path_join(link, sizeof(link), root, "linked.rs"); assert(symlink(source, link) == 0);
    config.source_path = link; analysis.source_path = link;
    assert(!snapshot_run(&config, fake_backend, root, NULL, 0));
    assert(!project_analysis(&analysis, fake_backend, root));
    config.source_path = source; analysis.source_path = source;
    char noncanonical[4096]; path_join(noncanonical, sizeof(noncanonical), root, ".");
    assert(!snapshot_run(&config, fake_backend, noncanonical, NULL, 0));
    path_join(noncanonical, sizeof(noncanonical), root, "../validation");
    assert(!project_analysis(&analysis, fake_backend, noncanonical));
    QfliConfig invalid_sysroot = config; invalid_sysroot.sysroot_path = link;
    assert(!snapshot_run(&invalid_sysroot, fake_backend, root, NULL, 0));
    path_join(link, sizeof(link), base, "linked-sysroot"); assert(symlink(sysroot, link) == 0);
    invalid_sysroot.sysroot_path = link;
    QfliAnalysisConfig invalid_analysis_sysroot = analysis; invalid_analysis_sysroot.sysroot_path = link;
    assert(!snapshot_run(&invalid_sysroot, fake_backend, root, NULL, 0));
    assert(!project_analysis(&invalid_analysis_sysroot, fake_backend, root));
    // This successful creation proves invalid inputs did not claim fake_backend.
    QfliSession *session = snapshot_run(&config, backend, root, NULL, 0); assert(session);
    destroy_session(session);
    // Positive inclusive argument boundaries must reach the real guest intact.
    write_text(source,
        "fn main() { let a: Vec<String> = std::env::args().collect();\n"
        " assert_eq!(a.len(), 65); assert!(a[1..].iter().all(|v| v.is_empty())); }\n");
    for (size_t i = 0; i != 64; ++i) { args[i] = ""; }
    session = snapshot_run(&config, backend, root, args, 64); assert(session);
    assert(run_session(session) == 0); expect_result(session, QFLI_FINISHED, 0); destroy_session(session);
    write_text(source,
        "fn main() { let a: Vec<String> = std::env::args().collect(); assert_eq!(a.len(), 5);\n"
        " assert!(a[1..].iter().all(|v| v.len() == 4096 && v.bytes().all(|b| b == b'a'))); }\n");
    for (size_t i = 0; i != 4; ++i) { args[i] = big; }
    session = snapshot_run(&config, backend, root, args, 4); assert(session);
    memset(big, 'x', 4096);
    assert(run_session(session) == 0); expect_result(session, QFLI_FINISHED, 0); destroy_session(session);
}

static void expect_denial(const char *source, const char *root) {
    QfliConfig config = config_for(source, 131072);
    QfliSession *session = snapshot_run(&config, backend, root, NULL, 0); assert(session);
    assert(run_session(session) == 0); expect_result(session, QFLI_INTERNAL_ERROR, 1);
    expect_contains(session, QFLI_DIAGNOSTICS, "compiler boundary"); destroy_session(session);
    QfliAnalysisConfig analysis = analysis_for(source, 131072);
    session = project_analysis(&analysis, backend, root); assert(session);
    assert(analyze_session(session) == 0); expect_result(session, QFLI_INTERNAL_ERROR, 1);
    expect_contains(session, QFLI_DIAGNOSTICS, "compiler boundary"); destroy_session(session);
}

static void check_prepared_special_leaves(const char *base) {
    char root[4096], source[4096], wrong_owner[4096], device[4096];
    path_join(root, sizeof(root), base, "special-fixtures");
    struct stat root_metadata;
    assert(lstat(root, &root_metadata) == 0 && S_ISDIR(root_metadata.st_mode));
    assert(root_metadata.st_uid == geteuid() && (root_metadata.st_mode & 0777) == 0700);
    path_join(wrong_owner, sizeof(wrong_owner), root, "wrong-owner.bin");
    struct stat wrong_metadata;
    assert(lstat(wrong_owner, &wrong_metadata) == 0 && S_ISREG(wrong_metadata.st_mode));
    assert(wrong_metadata.st_uid != geteuid() && wrong_metadata.st_size > 0);
    int prepared = open(wrong_owner, O_RDONLY | O_NOFOLLOW | O_NONBLOCK | O_CLOEXEC);
    assert(prepared >= 0); uint8_t byte; assert(read(prepared, &byte, 1) == 1 && close(prepared) == 0);
    // Real caller-owned device node: a symlink to /dev/null is not a
    // substitute because confinement rejects links before opening a leaf.
    path_join(device, sizeof(device), root, "device.bin");
    struct stat device_metadata;
    assert(lstat(device, &device_metadata) == 0 && S_ISCHR(device_metadata.st_mode));
    assert(device_metadata.st_uid == geteuid() && (device_metadata.st_mode & 0444) != 0);
    prepared = open(device, O_RDONLY | O_NOFOLLOW | O_NONBLOCK | O_CLOEXEC);
    assert(prepared >= 0 && close(prepared) == 0); // Prove a real open, not only an SELinux denial.
    path_join(source, sizeof(source), root, "main.rs");
    write_text(source, "const _: &[u8] = include_bytes!(\"wrong-owner.bin\"); fn main() {}\n");
    expect_denial(source, root);
    write_text(source, "const _: &[u8] = include_bytes!(\"device.bin\"); fn main() {}\n");
    expect_denial(source, root);
}

static void check_descriptor_denials(const char *base) {
    char root[4096], source[4096], outside[4096], path[4096], dir[4096], payload[4096];
    path_join(root, sizeof(root), base, "denials"); assert(mkdir(root, 0700) == 0);
    path_join(source, sizeof(source), root, "main.rs");
    path_join(outside, sizeof(outside), base, "outside-sentinel");
    write_text(outside, "OUTSIDE-SECRET\n");
    write_format(source, "const _: &str = include_str!(\"%s\"); fn main() {}\n", outside);
    expect_denial(source, root);
    write_format(source, "const _: &[u8] = include_bytes!(\"%s\"); fn main() {}\n", outside);
    expect_denial(source, root);
    write_text(source, "const _: &str = include_str!(\"../outside-sentinel\"); fn main() {}\n");
    expect_denial(source, root);
    char outside_module[4096]; path_join(outside_module, sizeof(outside_module), base, "outside-module.rs");
    write_text(outside_module, "pub fn outside_value() -> u32 { 42 }\n");
    write_text(source, "include!(\"../outside-module.rs\"); fn main() { assert_eq!(outside_value(), 42); }\n");
    expect_denial(source, root);
    write_text(source, "#[path=\"../outside-module.rs\"] mod leak; fn main() { assert_eq!(leak::outside_value(), 42); }\n");
    expect_denial(source, root);
    path_join(path, sizeof(path), base, "denials-lookalike"); assert(mkdir(path, 0700) == 0);
    char prefix_sentinel[4096]; path_join(prefix_sentinel, sizeof(prefix_sentinel), path, "sentinel");
    write_text(prefix_sentinel, "PREFIX-LOOKALIKE-SECRET\n");
    write_format(source, "const _: &str = include_str!(\"%s\"); fn main() {}\n", prefix_sentinel);
    expect_denial(source, root);
    path_join(path, sizeof(path), root, "leak"); assert(symlink(outside, path) == 0);
    write_text(source, "const _: &str = include_str!(\"leak\"); fn main() {}\n"); expect_denial(source, root);
    path_join(dir, sizeof(dir), base, "outside-dir"); assert(mkdir(dir, 0700) == 0);
    path_join(payload, sizeof(payload), dir, "payload.rs"); write_text(payload, "pub fn value() {}\n");
    path_join(path, sizeof(path), root, "linked-dir"); assert(symlink(dir, path) == 0);
    write_text(source, "#[path=\"linked-dir/payload.rs\"] mod leak; fn main() {}\n"); expect_denial(source, root);
    path_join(path, sizeof(path), root, "oversized.bin");
    int oversized = open(path, O_WRONLY | O_CREAT | O_EXCL | O_NOFOLLOW | O_CLOEXEC, 0600);
    assert(oversized >= 0 && ftruncate(oversized, 8 * 1024 * 1024 + 1) == 0 && close(oversized) == 0);
    write_text(source, "const _: &[u8] = include_bytes!(\"oversized.bin\"); fn main() {}\n");
    expect_denial(source, root);
    char aggregate_source[16384]; size_t aggregate_used = 0;
    for (unsigned i = 0; i != 9; ++i) {
        char file[4096];
        snprintf(file, sizeof(file), "%s/aggregate-%u.bin", root, i);
        int fd = open(file, O_WRONLY | O_CREAT | O_EXCL | O_NOFOLLOW | O_CLOEXEC, 0600);
        assert(fd >= 0 && ftruncate(fd, 8 * 1024 * 1024) == 0 && close(fd) == 0);
        int count = snprintf(aggregate_source + aggregate_used, sizeof(aggregate_source) - aggregate_used,
                             "const _: &[u8] = include_bytes!(\"aggregate-%u.bin\");\n", i);
        assert(count > 0 && (size_t)count < sizeof(aggregate_source) - aggregate_used);
        aggregate_used += (size_t)count;
    }
    const char aggregate_tail[] = "fn main() {}\n";
    memcpy(aggregate_source + aggregate_used, aggregate_tail, sizeof(aggregate_tail) - 1);
    aggregate_used += sizeof(aggregate_tail) - 1;
    write_bytes(source, aggregate_source, aggregate_used);
    expect_denial(source, root); // Real compiler reads exceed the 64 MiB session budget.
    path_join(path, sizeof(path), root, "fifo"); assert(mkfifo(path, 0600) == 0);
    write_text(source, "const _: &[u8] = include_bytes!(\"fifo\"); fn main() {}\n"); expect_denial(source, root);
    path_join(path, sizeof(path), root, "socket");
    int sock = socket(AF_UNIX, SOCK_STREAM | SOCK_CLOEXEC, 0); assert(sock >= 0);
    struct sockaddr_un address = { .sun_family = AF_UNIX };
    assert(strlen(path) < sizeof(address.sun_path)); strcpy(address.sun_path, path);
    assert(bind(sock, (struct sockaddr *)&address, sizeof(address)) == 0);
    write_text(source, "const _: &[u8] = include_bytes!(\"socket\"); fn main() {}\n"); expect_denial(source, root);
    assert(close(sock) == 0);
    write_text(source, "const _: &[u8] = include_bytes!(\".\"); fn main() {}\n"); expect_denial(source, root);
    // Nonowned real device: opening /dev/null succeeds for nonroot, but its
    // descriptor is not an owned regular source file and must never be read.
    QfliConfig config = config_for("/dev/null", 131072);
    QfliAnalysisConfig analysis = analysis_for("/dev/null", 131072);
    assert(!snapshot_run(&config, backend, root, NULL, 0));
    assert(!project_analysis(&analysis, backend, root));
    // Root owner check uses a real system-owned directory, not a missing path.
    struct stat system_root; assert(stat("/", &system_root) == 0 && system_root.st_uid != geteuid());
    config = config_for(source, 131072); analysis = analysis_for(source, 131072);
    assert(!snapshot_run(&config, backend, "/", NULL, 0));
    assert(!project_analysis(&analysis, backend, "/"));
    // Missing module is a user diagnostic, not a sticky policy denial.
    write_text(source, "mod genuinely_missing; fn main() {}\n");
    QfliSession *session = project_analysis(&analysis, backend, root); assert(session);
    assert(analyze_session(session) == 0); expect_result(session, QFLI_FINISHED, 0);
    expect_contains(session, QFLI_DIAGNOSTICS, "E0583"); destroy_session(session);
    session = snapshot_run(&config, backend, root, NULL, 0); assert(session);
    assert(run_session(session) == 0); expect_result(session, QFLI_FINISHED, 1);
    expect_contains(session, QFLI_DIAGNOSTICS, "E0583"); destroy_session(session);
    // The outside sentinel still exists with the original bytes.
    FILE *file = fopen(outside, "rb"); assert(file);
    char sentinel[32] = {0}; assert(fread(sentinel, 1, sizeof(sentinel), file) == 15);
    assert(fclose(file) == 0 && !strcmp(sentinel, "OUTSIDE-SECRET\n"));
}

static void check_search_only_ancestors(const char *base) {
    char ancestor[4096], root[4096], source[4096];
    path_join(ancestor, sizeof(ancestor), base, "search-only"); assert(mkdir(ancestor, 0700) == 0);
    path_join(root, sizeof(root), ancestor, "project"); assert(mkdir(root, 0700) == 0);
    path_join(source, sizeof(source), root, "main.rs"); write_text(source, "fn main() { println!(\"search ok\"); }\n");
    assert(chmod(ancestor, 0111) == 0);
    errno = 0; DIR *denied = opendir(ancestor);
    assert(!denied && errno == EACCES); // Prove read/list really is unavailable.
    QfliConfig config = config_for(source, 131072);
    QfliSession *session = snapshot_run(&config, backend, root, NULL, 0); assert(session);
    assert(run_session(session) == 0); expect_result(session, QFLI_FINISHED, 0);
    expect_output(session, QFLI_STDOUT, "search ok\n"); destroy_session(session);
    QfliAnalysisConfig analysis = analysis_for(source, 131072);
    session = project_analysis(&analysis, backend, root); assert(session);
    assert(analyze_session(session) == 0); expect_result(session, QFLI_FINISHED, 0); destroy_session(session);
    assert(chmod(ancestor, 0700) == 0);
}

static void check_environment_macros(const char *base) {
    char root[4096], source[4096];
    path_join(root, sizeof(root), base, "environment"); assert(mkdir(root, 0700) == 0);
    path_join(source, sizeof(source), root, "main.rs");
    const char *name = "QFLI_TOOLCHAIN_TEST_SECRET";
    const char *previous = getenv(name); char *saved = previous ? strdup(previous) : NULL;
    assert(!previous || saved);
    assert(setenv(name, "PREPARED-HOST-ENV-SECRET", 1) == 0);
    assert(!strcmp(getenv(name), "PREPARED-HOST-ENV-SECRET"));
    write_text(source,
        "const _: () = assert!(option_env!(\"QFLI_TOOLCHAIN_TEST_SECRET\").is_none());\n"
        "fn main() { println!(\"env isolated\"); }\n");
    QfliConfig config = config_for(source, 131072);
    QfliAnalysisConfig analysis = analysis_for(source, 131072);
    QfliSession *session = snapshot_run(&config, backend, root, NULL, 0); assert(session);
    assert(run_session(session) == 0); expect_result(session, QFLI_FINISHED, 0);
    expect_output(session, QFLI_STDOUT, "env isolated\n"); destroy_session(session);
    session = project_analysis(&analysis, backend, root); assert(session);
    assert(analyze_session(session) == 0); expect_result(session, QFLI_FINISHED, 0);
    expect_output(session, QFLI_DIAGNOSTICS, ""); destroy_session(session);
    // A present host value must still be missing to env!, not silently copied.
    write_text(source,
        "const _: &str = env!(\"QFLI_TOOLCHAIN_TEST_SECRET\"); fn main() {}\n");
    for (int analyze = 0; analyze != 2; ++analyze) {
        session = analyze ? project_analysis(&analysis, backend, root)
                          : snapshot_run(&config, backend, root, NULL, 0);
        assert(session);
        assert((analyze ? analyze_session(session) : run_session(session)) == 0);
        expect_result(session, QFLI_FINISHED, analyze ? 0 : 1);
        expect_contains(session, QFLI_DIAGNOSTICS, "QFLI_TOOLCHAIN_TEST_SECRET");
        expect_contains(session, QFLI_DIAGNOSTICS, "not defined");
        char *diag = output(session, QFLI_DIAGNOSTICS);
        assert(!strstr(diag, "PREPARED-HOST-ENV-SECRET")); free(diag);
        expect_output(session, QFLI_STDOUT, ""); destroy_session(session);
    }
    if (saved) { assert(setenv(name, saved, 1) == 0); free(saved); }
    else { assert(unsetenv(name) == 0); }
}

static void check_entry_growth_after_create(const char *base) {
    char root[4096], source[4096];
    path_join(root, sizeof(root), base, "entry-growth"); assert(mkdir(root, 0700) == 0);
    path_join(source, sizeof(source), root, "main.rs"); write_text(source, "fn main() {}\n");
    QfliConfig config = config_for(source, 131072);
    QfliAnalysisConfig analysis = analysis_for(source, 131072);
    QfliSession *run = snapshot_run(&config, backend, root, NULL, 0); assert(run);
    QfliSession *check = project_analysis(&analysis, backend, root); assert(check);
    // Growth after constructor metadata validation cannot bypass the later
    // loader's per-file check. Mid-read racing growth remains a hosted probe.
    int fd = open(source, O_WRONLY | O_NOFOLLOW | O_CLOEXEC); assert(fd >= 0);
    assert(ftruncate(fd, 8 * 1024 * 1024 + 1) == 0 && close(fd) == 0);
    assert(run_session(run) == 0); expect_result(run, QFLI_INTERNAL_ERROR, 1);
    expect_contains(run, QFLI_DIAGNOSTICS, "compiler boundary"); destroy_session(run);
    assert(analyze_session(check) == 0); expect_result(check, QFLI_INTERNAL_ERROR, 1);
    expect_contains(check, QFLI_DIAGNOSTICS, "compiler boundary"); destroy_session(check);
}

static void check_streams_limits_and_analysis(const char *base) {
    char root[4096], source[4096], marker[4096];
    path_join(root, sizeof(root), base, "streams"); assert(mkdir(root, 0700) == 0);
    path_join(source, sizeof(source), root, "main.rs");
    write_text(source,
        "use std::io::{Read,Write}; fn main() { let mut b=Vec::new();\n"
        " std::io::stdin().read_to_end(&mut b).unwrap();\n"
        " assert_eq!(b, [0, 255, 226, 152, 131]);\n"
        " let mut end=[0]; assert_eq!(std::io::stdin().read(&mut end).unwrap(),0);\n"
        " std::io::stdout().write_all(&b).unwrap();\n"
        " std::io::stdout().write_all(&[0xf0,0x9f]).unwrap();\n"
        " std::io::stdout().write_all(&[0x8c,0x9f,0xff,0x00]).unwrap();\n"
        " std::process::exit(7); }\n");
    uint8_t input[] = { 0, 255, 226, 152, 131 }, saved[sizeof(input)]; memcpy(saved, input, sizeof(input));
    QfliConfig config = config_for(source, 131072); config.stdin_data = input; config.stdin_len = sizeof(input);
    QfliSession *session = snapshot_run(&config, backend, root, NULL, 0); assert(session);
    memset(input, 42, sizeof(input)); assert(run_session(session) == 0); expect_result(session, QFLI_FINISHED, 7);
    uint8_t actual[sizeof(input) + 6];
    assert(copy_output(session, QFLI_STDOUT, actual, sizeof(actual)) == sizeof(actual));
    assert(!memcmp(actual, saved, sizeof(saved)));
    const uint8_t split_utf8[] = { 0xf0, 0x9f, 0x8c, 0x9f, 0xff, 0x00 };
    assert(!memcmp(actual + sizeof(saved), split_utf8, sizeof(split_utf8)));
    expect_flags(session, 0); destroy_session(session);

    // Full toolchain stdin ceiling (1 MiB), distinct from the legacy 16 MiB ABI cap.
    write_text(source,
        "use std::io::Read; fn main() { let mut b=Vec::new();\n"
        " std::io::stdin().read_to_end(&mut b).unwrap();\n"
        " assert_eq!(b.len(), 1048576); assert_eq!(b[0], 0x5a); assert_eq!(b[1048575], 0x5a); }\n");
    uint8_t *maximum_input = malloc(1048576); assert(maximum_input);
    memset(maximum_input, 0x5a, 1048576);
    config = config_for(source, 131072); config.stdin_data = maximum_input; config.stdin_len = 1048576;
    session = snapshot_run(&config, backend, root, NULL, 0); assert(session);
    memset(maximum_input, 0x11, 1048576); assert(run_session(session) == 0);
    expect_result(session, QFLI_FINISHED, 0); free(maximum_input); destroy_session(session);

    write_text(source,
        "use std::io::{Read,Write}; fn main() { let mut b=Vec::new();\n"
        " std::io::stdin().read_to_end(&mut b).unwrap(); assert!(b.is_empty());\n"
        " for _ in 0..2048 { std::io::stdout().write_all(b\"0123456789abcdef\").unwrap(); }\n"
        " for _ in 0..64 { std::io::stderr().write_all(b\"dropped stderr\\n\").unwrap(); }\n"
        " std::process::exit(7); }\n");
    config = config_for(source, 1024);
    session = snapshot_run(&config, backend, root, NULL, 0); assert(session);
    assert(run_session(session) == 0); expect_result(session, QFLI_FINISHED, 7);
    expect_flags(session, 1); expect_flags(session, 1);
    size_t retained = 0; for (uint32_t c = 0; c != 3; ++c) { retained += copy_output(session, c, NULL, 0); }
    assert(retained <= 1024 && copy_output(session, QFLI_STDOUT, NULL, 0) == 512);
    expect_output(session, QFLI_STDERR, "");
    char *prefix = output(session, QFLI_STDOUT);
    for (size_t i = 0; i != 512; ++i) { assert(prefix[i] == "0123456789abcdef"[i % 16]); }
    free(prefix); destroy_session(session);
    // Existing ABI-1 overflow policy is source-preserved: the toolchain-only
    // constructor opts into drain/drop, while the legacy initializer stays false.
    // Legacy Android FileLoader support remains unavailable by design.
    path_join(marker, sizeof(marker), root, "analysis-must-not-run");
    write_format(source,
        "#[cfg(miri)] compile_error!(\"analysis must not set miri cfg\");\n"
        "fn main() { std::fs::write(\"%s\", b\"executed\").unwrap();\n"
        " panic!(\"analysis executed source\"); }\n", marker);
    struct Tree before = {0}; inventory(&before, root);
    qsort(before.entries, before.count, sizeof(*before.entries), compare_entries);
    QfliAnalysisConfig analysis = analysis_for(source, 131072);
    session = project_analysis(&analysis, backend, root); assert(session);
    assert(analyze_session(session) == 0); expect_result(session, QFLI_FINISHED, 0);
    expect_output(session, QFLI_STDOUT, ""); expect_output(session, QFLI_STDERR, "");
    expect_output(session, QFLI_DIAGNOSTICS, "");
    expect_flags(session, 0); destroy_session(session); expect_same_tree(&before, root);
    assert(access(marker, F_OK) != 0 && errno == ENOENT);
    for (size_t i = 0; i < before.count; ++i) { free(before.entries[i].bytes); } free(before.entries);
    // Compiler errors are nonexecuting analysis DATA, not checked-clean.
    write_text(source, "fn main() { let _: u32 = \"wrong\"; }\n");
    session = project_analysis(&analysis, backend, root); assert(session);
    assert(analyze_session(session) == 0); expect_result(session, QFLI_FINISHED, 0);
    expect_contains(session, QFLI_DIAGNOSTICS, "E0308"); expect_contains(session, QFLI_DIAGNOSTICS, "\"$message_type\"");
    destroy_session(session);
    config = config_for(source, 131072);
    session = snapshot_run(&config, backend, root, NULL, 0); assert(session);
    assert(run_session(session) == 0); expect_result(session, QFLI_FINISHED, 1);
    expect_contains(session, QFLI_DIAGNOSTICS, "E0308");
    expect_output(session, QFLI_STDOUT, ""); destroy_session(session);
    // Many diagnostics exceed retention without changing completion to timeout.
    char many[32768]; size_t used = (size_t)snprintf(many, sizeof(many), "fn main() {\n");
    for (unsigned i = 0; i != 100; ++i) {
        int count = snprintf(many + used, sizeof(many) - used, "let _: u32 = \"wrong%u\";\n", i);
        assert(count > 0); used += (size_t)count;
    }
    memcpy(many + used, "}\n", 2); used += 2; write_bytes(source, many, used);
    analysis.max_output_bytes = 1024;
    session = project_analysis(&analysis, backend, root); assert(session);
    assert(analyze_session(session) == 0); expect_result(session, QFLI_FINISHED, 0);
    expect_flags(session, 1); assert(copy_output(session, QFLI_DIAGNOSTICS, NULL, 0) <= 1024); destroy_session(session);
    // Do not treat legacy Android host refusal as a legacy overflow test.
    // The original analysis_abi_test.c owns overflow execution on OHOS.
    // Invalid UTF-8 retry must preserve the compiler diagnostic, not raw-host fallback.
    const uint8_t invalid[] = { '/', '/', '\n', 0xff, '\n' }; write_bytes(source, invalid, sizeof(invalid));
    analysis.max_output_bytes = 131072;
    session = project_analysis(&analysis, backend, root); assert(session);
    assert(analyze_session(session) == 0); expect_result(session, QFLI_FINISHED, 0);
    expect_contains(session, QFLI_DIAGNOSTICS, "utf-8"); destroy_session(session);
    config = config_for(source, 131072);
    session = snapshot_run(&config, backend, root, NULL, 0); assert(session);
    assert(run_session(session) == 0); expect_result(session, QFLI_FINISHED, 1);
    expect_contains(session, QFLI_DIAGNOSTICS, "utf-8"); destroy_session(session);
    write_text(source, "fn main() {}\n");
    analysis.timeout_ms = 1;
    session = project_analysis(&analysis, backend, root); assert(session);
    assert(analyze_session(session) == 0); expect_result(session, QFLI_LIMIT_REACHED, 124);
    expect_contains(session, QFLI_DIAGNOSTICS, "time limit"); destroy_session(session);
    write_text(source, "fn main() { loop { std::hint::black_box(1); } }\n");
    config = config_for(source, 131072); config.max_basic_blocks = 100;
    session = snapshot_run(&config, backend, root, NULL, 0); assert(session);
    assert(run_session(session) == 0); expect_result(session, QFLI_LIMIT_REACHED, 124);
    expect_contains(session, QFLI_DIAGNOSTICS, "basic block limit"); destroy_session(session);
    config = config_for(source, 131072); config.max_guest_memory_bytes = 1;
    session = snapshot_run(&config, backend, root, NULL, 0); assert(session);
    assert(run_session(session) == 0); expect_result(session, QFLI_LIMIT_REACHED, 124);
    expect_contains(session, QFLI_DIAGNOSTICS, "memory limit"); destroy_session(session);
    // A tiny native budget is a real timeout, distinct from the limits above.
    config = config_for(source, 131072); config.timeout_ms = 1;
    session = snapshot_run(&config, backend, root, NULL, 0); assert(session);
    assert(run_session(session) == 0); expect_result(session, QFLI_LIMIT_REACHED, 124);
    expect_contains(session, QFLI_DIAGNOSTICS, "time limit"); destroy_session(session);
}

static void *worker_run(void *session) { assert(run_session(session) == 0); return NULL; }

struct Poller {
    QfliSession *session;
    atomic_int stop;
    atomic_uint_fast64_t polls;
};

static void *worker_poll(void *opaque) {
    struct Poller *poller = opaque;
    while (!atomic_load_explicit(&poller->stop, memory_order_acquire)) {
        for (uint32_t channel = 0; channel != 3; ++channel) {
            uint8_t bytes[1024];
            assert(copy_output(poller->session, channel, bytes, sizeof(bytes)) <= 131072);
        }
        assert(result_of(poller->session).state <= QFLI_INTERNAL_ERROR);
        uint32_t flags; assert(output_status(poller->session, &flags) == 0 && (flags & ~1u) == 0);
        atomic_fetch_add_explicit(&poller->polls, 1, memory_order_release);
        poll_delay();
    }
    return NULL;
}

static void check_busy_cancel_and_fresh(const char *base) {
    char root[4096], source[4096], clean[4096];
    path_join(root, sizeof(root), base, "lifecycle"); assert(mkdir(root, 0700) == 0);
    path_join(source, sizeof(source), root, "loop.rs");
    path_join(clean, sizeof(clean), root, "clean.rs");
    write_text(source, "fn main() { println!(\"RUNNING\"); loop { std::hint::black_box(1); } }\n");
    write_text(clean, "fn main() { println!(\"fresh\"); }\n");
    QfliConfig config = config_for(source, 131072); config.max_basic_blocks = UINT64_MAX;
    QfliSession *run = snapshot_run(&config, backend, root, NULL, 0); assert(run);
    QfliAnalysisConfig analysis = analysis_for(clean, 131072);
    QfliSession *pending = project_analysis(&analysis, backend, root); assert(pending);
    struct Poller poller = { .session = run, .stop = 0, .polls = 0 };
    pthread_t worker, reader;
    assert(pthread_create(&reader, NULL, worker_poll, &poller) == 0);
    assert(pthread_create(&worker, NULL, worker_run, run) == 0);
    uint64_t deadline = monotonic_ms() + 60000;
    while (!copy_output(run, QFLI_STDOUT, NULL, 0)
           || !atomic_load_explicit(&poller.polls, memory_order_acquire)) {
        assert(monotonic_ms() < deadline && result_of(run).state <= QFLI_RUNNING); poll_delay();
    }
    assert(analyze_session(pending) == 2); expect_result(pending, QFLI_READY, -1);
    uint32_t flags; assert(output_status(run, &flags) == 0 && flags == 0);
    cancel_session(run); assert(pthread_join(worker, NULL) == 0);
    atomic_store_explicit(&poller.stop, 1, memory_order_release);
    assert(pthread_join(reader, NULL) == 0);
    expect_result(run, QFLI_CANCELLED, 130); destroy_session(run); // ALL calls joined FIRST
    assert(analyze_session(pending) == 0); expect_result(pending, QFLI_FINISHED, 0); destroy_session(pending);
    pending = project_analysis(&analysis, backend, root); assert(pending); cancel_session(pending);
    assert(analyze_session(pending) == 0); expect_result(pending, QFLI_CANCELLED, 130); destroy_session(pending);
    config = config_for(clean, 131072); run = snapshot_run(&config, backend, root, NULL, 0); assert(run);
    assert(run_session(run) == 0); expect_result(run, QFLI_FINISHED, 0);
    expect_output(run, QFLI_STDOUT, "fresh\n"); destroy_session(run);
}

int main(int argc, char **argv) {
    assert(argc == 5 && geteuid() != 0);
    const char *hosted = getenv("GITHUB_ACTIONS"), *environment = getenv("RUNNER_ENVIRONMENT");
    assert(hosted && !strcmp(hosted, "true") && environment && !strcmp(environment, "github-hosted"));
    sysroot = argv[2]; backend = argv[3]; const char *base = argv[4];
    assert(base[0] == '/' && strlen(base) < 80); // Bound the Unix socket pathname.
    struct stat metadata; assert(lstat(base, &metadata) == 0 && S_ISDIR(metadata.st_mode));
    assert(metadata.st_uid == geteuid() && (metadata.st_mode & 0777) == 0700);
    // Device leaves must be provisioned on the Android runner in the
    // caller-owned mode0700 special-fixtures directory.
    char special[4096]; path_join(special, sizeof(special), base, "special-fixtures");
    assert(lstat(special, &metadata) == 0 && S_ISDIR(metadata.st_mode));
    assert(metadata.st_uid == geteuid() && (metadata.st_mode & 0777) == 0700);
    DIR *empty = opendir(base); assert(empty); struct dirent *child;
    while ((child = readdir(empty))) {
        if (!strcmp(child->d_name, ".") || !strcmp(child->d_name, "..")) { continue; }
        assert(!strcmp(child->d_name, "special-fixtures"));
    }
    assert(closedir(empty) == 0);
    void *library = dlopen(argv[1], RTLD_NOW | RTLD_LOCAL);
    if (!library) { fprintf(stderr, "%s\n", dlerror()); abort(); }
#define LOAD(variable, symbol) do { *(void **)(&(variable)) = dlsym(library, symbol); assert(variable); } while (0)
    uint32_t (*abi_version)(void); LOAD(abi_version, "qfli_miri_abi_version"); assert(abi_version() == 1);
    LOAD(snapshot_run, "qfli_miri_create_snapshot_run");
    LOAD(project_analysis, "qfli_miri_create_analysis_with_project");
    LOAD(output_status, "qfli_miri_toolchain_output_status");
    LOAD(legacy_run, "qfli_miri_create_with_backend"); LOAD(legacy_analysis, "qfli_miri_create_analysis");
    LOAD(run_session, "qfli_miri_run"); LOAD(analyze_session, "qfli_miri_analyze");
    LOAD(cancel_session, "qfli_miri_cancel"); LOAD(copy_output, "qfli_miri_copy_output");
    LOAD(get_result, "qfli_miri_result"); LOAD(destroy_session, "qfli_miri_destroy");
#undef LOAD
    uint32_t flags = 123; assert(output_status(NULL, &flags) == -1 && flags == 123);
    // Validation must run before the first successful backend claim.
    check_arguments_and_validation(base);
    check_nested_and_isolation(base);
    check_pinned_project_root(base);
    check_guest_filesystem_isolation(base);
    check_descriptor_denials(base);
    check_prepared_special_leaves(base);
    check_search_only_ancestors(base);
    check_environment_macros(base);
    check_entry_growth_after_create(base);
    check_streams_limits_and_analysis(base);
    check_busy_cancel_and_fresh(base);
    puts("toolchain ABI: real Android source/root/argv/output/lifecycle probes passed");
    // Keep adapter/compiler/backend handles loaded to process exit.
    return 0;
}
