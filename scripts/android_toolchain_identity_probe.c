// Acquisition-only Android process identity and prepared-fixture observer.
// This is deliberately separate from the native ABI suite and its markers.
#define _GNU_SOURCE 1

#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <signal.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/sysmacros.h>
#include <sys/system_properties.h>
#include <sys/types.h>
#include <sys/utsname.h>
#include <unistd.h>

#define PROBE_EXIT_FAILURE 1
#define NONCE_LENGTH 32
#define NONCE_PREFIX_LENGTH 16
#define BASE_BUFFER_SIZE 128
#define KERNEL_VALUE_LIMIT 256
#define JSON_BUFFER_SIZE 2048
#define SHELL_ID 2000

static const char kExpectedContext[] = "u:r:shell:s0";
static const char kMarker[] = "QFLI_ANDROID_TOOLCHAIN_IDENTITY:";

struct fixture_identity {
    uid_t uid;
    gid_t gid;
    mode_t mode;
    off_t size;
    unsigned int raw_read_bytes;
    unsigned int device_major;
    unsigned int device_minor;
};

static int fail_at(const char *stage) {
    int saved_errno = errno;
    (void)fprintf(stderr, "QFLI_ANDROID_TOOLCHAIN_IDENTITY_FAILURE stage=%s errno=%d\n",
                  stage, saved_errno);
    return PROBE_EXIT_FAILURE;
}

static int write_all(int fd, const char *bytes, size_t length) {
    size_t offset = 0;
    while (offset < length) {
        ssize_t count = write(fd, bytes + offset, length - offset);
        if (count < 0 && errno == EINTR) continue;
        if (count <= 0) return -1;
        offset += (size_t)count;
    }
    return 0;
}

static bool valid_nonce(const char *value) {
    if (strlen(value) != NONCE_LENGTH) return false;
    for (size_t index = 0; index < NONCE_LENGTH; ++index) {
        if (!((value[index] >= '0' && value[index] <= '9') ||
              (value[index] >= 'a' && value[index] <= 'f'))) return false;
    }
    return true;
}

static bool expected_profile(const char *sdk_text, const char *pages_text,
                             long *sdk, long *pages) {
    if (!strcmp(sdk_text, "29") && !strcmp(pages_text, "4096")) {
        *sdk = 29;
        *pages = 4096;
        return true;
    }
    if (!strcmp(sdk_text, "35") && !strcmp(pages_text, "16384")) {
        *sdk = 35;
        *pages = 16384;
        return true;
    }
    return false;
}

static int read_bounded(const char *path, unsigned char *buffer, size_t capacity,
                        size_t *length, const char *open_stage,
                        const char *read_stage, const char *close_stage) {
    int fd = open(path, O_RDONLY | O_CLOEXEC | O_NOFOLLOW | O_NONBLOCK);
    if (fd < 0) return fail_at(open_stage);

    size_t used = 0;
    while (used < capacity) {
        ssize_t count = read(fd, buffer + used, capacity - used);
        if (count < 0 && errno == EINTR) continue;
        if (count < 0) {
            int saved_errno = errno;
            (void)close(fd);
            errno = saved_errno;
            return fail_at(read_stage);
        }
        if (count == 0) break;
        used += (size_t)count;
    }

    if (used == capacity) {
        unsigned char extra;
        ssize_t count;
        do {
            count = read(fd, &extra, 1);
        } while (count < 0 && errno == EINTR);
        if (count != 0) {
            int saved_errno = count < 0 ? errno : EOVERFLOW;
            (void)close(fd);
            errno = saved_errno;
            return fail_at(read_stage);
        }
    }

    if (close(fd)) return fail_at(close_stage);
    *length = used;
    return 0;
}

static int read_process_context(char *context, size_t capacity) {
    static const char path[] = "/proc/self/attr/current";
    unsigned char raw[KERNEL_VALUE_LIMIT];
    size_t length = 0;
    if (read_bounded(path, raw, sizeof(raw), &length, "context_open",
                     "context_read", "context_close")) return PROBE_EXIT_FAILURE;

    size_t expected_length = sizeof(kExpectedContext) - 1;
    if (length == expected_length + 1 && raw[length - 1] == '\0') --length;
    if (length != expected_length || memchr(raw, '\0', length) != NULL ||
        memcmp(raw, kExpectedContext, expected_length) != 0 || capacity <= length) {
        errno = 0;
        return fail_at("context_format");
    }
    memcpy(context, raw, length);
    context[length] = '\0';
    return 0;
}

static int read_enforcing(bool *enforcing) {
    static const char path[] = "/sys/fs/selinux/enforce";
    unsigned char raw[8];
    size_t length = 0;
    if (read_bounded(path, raw, sizeof(raw), &length, "enforcing_open",
                     "enforcing_read", "enforcing_close")) return PROBE_EXIT_FAILURE;

    if (length == 2 && raw[1] == '\n') --length;
    if (length != 1 || raw[0] != '1') {
        errno = 0;
        return fail_at("enforcing_value");
    }
    *enforcing = true;
    return 0;
}

static int read_api_level(long expected_sdk, long *actual_sdk) {
    char value[PROP_VALUE_MAX];
    int length = __system_property_get("ro.build.version.sdk", value);
    if (length <= 0 || (size_t)length >= sizeof(value) || value[length] != '\0') {
        errno = 0;
        return fail_at("sdk_property");
    }

    unsigned long parsed = 0;
    for (int index = 0; index < length; ++index) {
        if (value[index] < '0' || value[index] > '9') {
            errno = 0;
            return fail_at("sdk_property_format");
        }
        unsigned int digit = (unsigned int)(value[index] - '0');
        if (parsed > (UINT32_MAX - digit) / 10U) {
            errno = ERANGE;
            return fail_at("sdk_property_range");
        }
        parsed = parsed * 10U + digit;
    }
    if ((long)parsed != expected_sdk) {
        errno = 0;
        return fail_at("sdk_property_mismatch");
    }
    *actual_sdk = (long)parsed;
    return 0;
}

static int observe_process(long expected_sdk, long expected_pages,
                           uid_t *real_uid, uid_t *effective_uid, uid_t *saved_uid,
                           gid_t *real_gid, gid_t *effective_gid, gid_t *saved_gid,
                           long *actual_sdk, long *actual_pages, char *context,
                           size_t context_capacity, bool *enforcing,
                           struct utsname *machine) {
    if (getresuid(real_uid, effective_uid, saved_uid)) return fail_at("getresuid");
    if (*real_uid != SHELL_ID || *effective_uid != SHELL_ID || *saved_uid != SHELL_ID) {
        errno = 0;
        return fail_at("uid_identity");
    }
    if (getresgid(real_gid, effective_gid, saved_gid)) return fail_at("getresgid");
    if (*real_gid != SHELL_ID || *effective_gid != SHELL_ID || *saved_gid != SHELL_ID) {
        errno = 0;
        return fail_at("gid_identity");
    }
    if (uname(machine)) return fail_at("uname");
    if (strcmp(machine->machine, "x86_64")) {
        errno = 0;
        return fail_at("machine_identity");
    }

    long pages = sysconf(_SC_PAGESIZE);
    if (pages < 0) return fail_at("page_size_sysconf");
    if (pages != expected_pages) {
        errno = 0;
        return fail_at("page_size_mismatch");
    }
    *actual_pages = pages;

    if (read_api_level(expected_sdk, actual_sdk)) return PROBE_EXIT_FAILURE;
    if (read_process_context(context, context_capacity)) return PROBE_EXIT_FAILURE;
    if (read_enforcing(enforcing)) return PROBE_EXIT_FAILURE;
    return 0;
}

static int open_confined_directories(const char *nonce, const char *base_argument,
                                     int *base_fd, int *fixtures_fd) {
    char qfd_name[32];
    int qfd_length = snprintf(qfd_name, sizeof(qfd_name), "qfd-%.*s",
                              NONCE_PREFIX_LENGTH, nonce);
    if (qfd_length <= 0 || (size_t)qfd_length >= sizeof(qfd_name)) {
        errno = EOVERFLOW;
        return fail_at("base_name");
    }

    char expected_base[BASE_BUFFER_SIZE];
    int base_length = snprintf(expected_base, sizeof(expected_base),
                               "/data/local/tmp/%s/base", qfd_name);
    if (base_length <= 0 || (size_t)base_length >= sizeof(expected_base) ||
        strcmp(base_argument, expected_base)) {
        errno = 0;
        return fail_at("base_path");
    }

    int current = open("/", O_RDONLY | O_DIRECTORY | O_CLOEXEC | O_NOFOLLOW);
    if (current < 0) return fail_at("root_directory_open");

    const char *components[] = {"data", "local", "tmp", qfd_name, "base", "special-fixtures"};
    const char *open_stages[] = {"data_directory_open", "local_directory_open",
        "tmp_directory_open", "nonce_directory_open", "base_directory_open",
        "fixtures_directory_open"};
    int base = -1;
    int fixtures = -1;

    for (size_t index = 0; index < sizeof(components) / sizeof(components[0]); ++index) {
        int next = openat(current, components[index],
                          O_RDONLY | O_DIRECTORY | O_CLOEXEC | O_NOFOLLOW);
        if (next < 0) {
            int saved_errno = errno;
            (void)close(current);
            errno = saved_errno;
            return fail_at(open_stages[index]);
        }
        struct stat info;
        if (fstat(next, &info) || !S_ISDIR(info.st_mode)) {
            int saved_errno = errno;
            if (!saved_errno) saved_errno = ENOTDIR;
            (void)close(next);
            (void)close(current);
            errno = saved_errno;
            return fail_at("directory_identity");
        }
        if (index >= 3 && (info.st_uid != SHELL_ID || info.st_gid != SHELL_ID ||
                           (info.st_mode & 07777) != 0700)) {
            (void)close(next);
            (void)close(current);
            errno = 0;
            return fail_at(index == 3 ? "nonce_directory_owner_mode" :
                           index == 4 ? "base_owner_mode" : "fixtures_owner_mode");
        }
        if (index == 4) {
            base = fcntl(next, F_DUPFD_CLOEXEC, 0);
            if (base < 0) {
                int saved_errno = errno;
                (void)close(next);
                (void)close(current);
                errno = saved_errno;
                return fail_at("base_directory_duplicate");
            }
        }
        if (index == 5) fixtures = next;
        if (close(current)) {
            int saved_errno = errno;
            (void)close(next);
            if (base >= 0) (void)close(base);
            errno = saved_errno;
            return fail_at("directory_close");
        }
        current = next;
    }

    *base_fd = base;
    *fixtures_fd = fixtures;
    return 0;
}

static int verify_directory_entries(int directory_fd, bool is_base) {
    int duplicate = dup(directory_fd);
    if (duplicate < 0) return fail_at(is_base ? "base_enumerate_dup" : "fixtures_enumerate_dup");
    DIR *directory = fdopendir(duplicate);
    if (!directory) {
        int saved_errno = errno;
        (void)close(duplicate);
        errno = saved_errno;
        return fail_at(is_base ? "base_enumerate_open" : "fixtures_enumerate_open");
    }

    bool saw_special = false;
    bool saw_wrong_owner = false;
    bool saw_device = false;
    int invalid = 0;
    errno = 0;
    struct dirent *entry;
    while ((entry = readdir(directory)) != NULL) {
        if (!strcmp(entry->d_name, ".") || !strcmp(entry->d_name, "..")) continue;
        if (is_base) {
            if (!strcmp(entry->d_name, "special-fixtures") && !saw_special) saw_special = true;
            else invalid = 1;
        } else if (!strcmp(entry->d_name, "wrong-owner.bin") && !saw_wrong_owner) {
            saw_wrong_owner = true;
        } else if (!strcmp(entry->d_name, "device.bin") && !saw_device) {
            saw_device = true;
        } else {
            invalid = 1;
        }
    }
    int read_errno = errno;
    int close_result = closedir(directory);
    if (read_errno) {
        errno = read_errno;
        return fail_at(is_base ? "base_enumerate_read" : "fixtures_enumerate_read");
    }
    if (close_result) return fail_at(is_base ? "base_enumerate_close" : "fixtures_enumerate_close");
    if (invalid || (is_base ? !saw_special : (!saw_wrong_owner || !saw_device))) {
        errno = 0;
        return fail_at(is_base ? "base_contents" : "fixtures_contents");
    }
    return 0;
}

static bool same_object(const struct stat *before, const struct stat *after) {
    return before->st_dev == after->st_dev && before->st_ino == after->st_ino;
}

static int observe_wrong_owner_fixture(int fixtures_fd, struct fixture_identity *result) {
    struct stat before;
    if (fstatat(fixtures_fd, "wrong-owner.bin", &before, AT_SYMLINK_NOFOLLOW))
        return fail_at("wrong_owner_lstat");
    if (!S_ISREG(before.st_mode) || before.st_uid != 0 || before.st_size <= 0 ||
        (before.st_mode & 07777) != 0644) {
        errno = 0;
        return fail_at("wrong_owner_metadata");
    }

    int fd = openat(fixtures_fd, "wrong-owner.bin",
                    O_RDONLY | O_CLOEXEC | O_NOFOLLOW | O_NONBLOCK);
    if (fd < 0) return fail_at("wrong_owner_open");
    struct stat opened;
    if (fstat(fd, &opened)) {
        int saved_errno = errno;
        (void)close(fd);
        errno = saved_errno;
        return fail_at("wrong_owner_fstat");
    }
    if (!same_object(&before, &opened) || !S_ISREG(opened.st_mode) ||
        opened.st_uid != 0 || opened.st_size <= 0 || (opened.st_mode & 07777) != 0644) {
        (void)close(fd);
        errno = 0;
        return fail_at("wrong_owner_opened_identity");
    }

    unsigned char discarded;
    ssize_t count;
    do {
        count = read(fd, &discarded, 1);
    } while (count < 0 && errno == EINTR);
    int read_errno = count < 0 ? errno : 0;
    int close_result = close(fd);
    if (count != 1) {
        errno = read_errno ? read_errno : 0;
        return fail_at("wrong_owner_raw_read");
    }
    if (close_result) return fail_at("wrong_owner_close");

    result->uid = opened.st_uid;
    result->gid = opened.st_gid;
    result->mode = opened.st_mode & 07777;
    result->size = opened.st_size;
    result->raw_read_bytes = 1;
    result->device_major = 0;
    result->device_minor = 0;
    return 0;
}

static int observe_character_fixture(int fixtures_fd, struct fixture_identity *result) {
    struct stat before;
    if (fstatat(fixtures_fd, "device.bin", &before, AT_SYMLINK_NOFOLLOW))
        return fail_at("device_node_lstat");
    if (!S_ISCHR(before.st_mode) || before.st_uid != SHELL_ID ||
        before.st_gid != SHELL_ID || (before.st_mode & 07777) != 0600 ||
        major(before.st_rdev) != 1 || minor(before.st_rdev) != 3) {
        errno = 0;
        return fail_at("device_node_metadata");
    }

    int fd = openat(fixtures_fd, "device.bin",
                    O_RDONLY | O_CLOEXEC | O_NOFOLLOW | O_NONBLOCK);
    if (fd < 0) return fail_at("device_node_open");
    struct stat opened;
    if (fstat(fd, &opened)) {
        int saved_errno = errno;
        (void)close(fd);
        errno = saved_errno;
        return fail_at("device_node_fstat");
    }
    if (!same_object(&before, &opened) || !S_ISCHR(opened.st_mode) ||
        opened.st_uid != SHELL_ID || opened.st_gid != SHELL_ID ||
        (opened.st_mode & 07777) != 0600 || major(opened.st_rdev) != 1 ||
        minor(opened.st_rdev) != 3) {
        (void)close(fd);
        errno = 0;
        return fail_at("device_node_opened_identity");
    }

    unsigned char discarded;
    ssize_t count;
    do {
        count = read(fd, &discarded, 1);
    } while (count < 0 && errno == EINTR);
    int read_errno = count < 0 ? errno : 0;
    int close_result = close(fd);
    if (count != 0) {
        errno = read_errno ? read_errno : (count > 0 ? EPROTO : 0);
        return fail_at("device_node_raw_eof");
    }
    if (close_result) return fail_at("device_node_close");

    result->uid = opened.st_uid;
    result->gid = opened.st_gid;
    result->mode = opened.st_mode & 07777;
    result->size = opened.st_size;
    result->raw_read_bytes = 0;
    result->device_major = major(opened.st_rdev);
    result->device_minor = minor(opened.st_rdev);
    return 0;
}

static int emit_observation(const char *nonce, uid_t real_uid, uid_t effective_uid,
                            uid_t saved_uid, gid_t real_gid, gid_t effective_gid,
                            gid_t saved_gid, long sdk, long pages, const char *machine,
                            const char *context, const struct fixture_identity *wrong_owner,
                            const struct fixture_identity *device_node) {
    char json[JSON_BUFFER_SIZE];
    int length = snprintf(json, sizeof(json),
        "{\"schema\":1,\"kind\":\"android_toolchain_identity_observation\","
        "\"nonce\":\"%s\",\"pid\":%ld,"
        "\"realUid\":%lu,\"effectiveUid\":%lu,\"savedUid\":%lu,"
        "\"realGid\":%lu,\"effectiveGid\":%lu,\"savedGid\":%lu,"
        "\"machine\":\"%s\",\"sdk\":%ld,\"pageSize\":%ld,"
        "\"selinuxContext\":\"%s\",\"selinuxEnforcing\":true,"
        "\"fixtures\":{"
        "\"wrongOwner\":{\"type\":\"regular\",\"uid\":%lu,\"gid\":%lu,"
        "\"mode\":%u,\"size\":%llu,\"rawReadBytes\":%u},"
        "\"deviceNode\":{\"type\":\"character\",\"uid\":%lu,\"gid\":%lu,"
        "\"mode\":%u,\"major\":%u,\"minor\":%u,\"rawReadBytes\":%u}},"
        "\"runtimeExecuted\":false,\"abiSuiteExecuted\":false,"
        "\"deviceExecuted\":false,\"diagnosticExecution\":false,"
        "\"nextUidExecuted\":false,\"availability\":false}\n",
        nonce, (long)getpid(), (unsigned long)real_uid, (unsigned long)effective_uid,
        (unsigned long)saved_uid, (unsigned long)real_gid, (unsigned long)effective_gid,
        (unsigned long)saved_gid, machine, sdk, pages, context,
        (unsigned long)wrong_owner->uid, (unsigned long)wrong_owner->gid,
        (unsigned int)wrong_owner->mode, (unsigned long long)wrong_owner->size,
        wrong_owner->raw_read_bytes, (unsigned long)device_node->uid,
        (unsigned long)device_node->gid, (unsigned int)device_node->mode,
        device_node->device_major, device_node->device_minor,
        device_node->raw_read_bytes);
    if (length <= 0 || (size_t)length >= sizeof(json)) {
        errno = EOVERFLOW;
        return fail_at("output_format");
    }

    char output[sizeof(kMarker) + JSON_BUFFER_SIZE];
    int output_length = snprintf(output, sizeof(output), "%s%s", kMarker, json);
    if (output_length <= 0 || (size_t)output_length >= sizeof(output)) {
        errno = EOVERFLOW;
        return fail_at("output_format");
    }
    if (write_all(STDOUT_FILENO, output, (size_t)output_length))
        return fail_at("output_write");
    return 0;
}

int main(int argc, char **argv) {
    (void)signal(SIGPIPE, SIG_IGN);
    if (argc != 13 || strcmp(argv[1], "--nonce") ||
        strcmp(argv[3], "--expected-sdk") || strcmp(argv[5], "--expected-pages") ||
        strcmp(argv[7], "--base") || strcmp(argv[9], "--wrong-owner") ||
        strcmp(argv[11], "--device-node")) {
        errno = 0;
        return fail_at("arguments");
    }
    if (!valid_nonce(argv[2])) {
        errno = 0;
        return fail_at("nonce_format");
    }

    long expected_sdk = 0;
    long expected_pages = 0;
    if (!expected_profile(argv[4], argv[6], &expected_sdk, &expected_pages)) {
        errno = 0;
        return fail_at("expected_sdk_pages");
    }

    char expected_base[BASE_BUFFER_SIZE];
    int base_length = snprintf(expected_base, sizeof(expected_base),
                               "/data/local/tmp/qfd-%.*s/base",
                               NONCE_PREFIX_LENGTH, argv[2]);
    if (base_length <= 0 || (size_t)base_length >= sizeof(expected_base) ||
        strcmp(argv[8], expected_base)) {
        errno = 0;
        return fail_at("base_argument");
    }
    char expected_wrong_owner[BASE_BUFFER_SIZE];
    char expected_device_node[BASE_BUFFER_SIZE];
    int wrong_length = snprintf(expected_wrong_owner, sizeof(expected_wrong_owner),
        "%s/special-fixtures/wrong-owner.bin", expected_base);
    int device_length = snprintf(expected_device_node, sizeof(expected_device_node),
        "%s/special-fixtures/device.bin", expected_base);
    if (wrong_length <= 0 || (size_t)wrong_length >= sizeof(expected_wrong_owner) ||
        device_length <= 0 || (size_t)device_length >= sizeof(expected_device_node) ||
        strcmp(argv[10], expected_wrong_owner) || strcmp(argv[12], expected_device_node)) {
        errno = 0;
        return fail_at("fixture_path_arguments");
    }

    uid_t real_uid, effective_uid, saved_uid;
    gid_t real_gid, effective_gid, saved_gid;
    long sdk = 0, pages = 0;
    char context[sizeof(kExpectedContext)];
    bool enforcing = false;
    struct utsname machine;
    if (observe_process(expected_sdk, expected_pages,
                        &real_uid, &effective_uid, &saved_uid,
                        &real_gid, &effective_gid, &saved_gid,
                        &sdk, &pages, context, sizeof(context), &enforcing, &machine))
        return PROBE_EXIT_FAILURE;
    if (!enforcing) {
        errno = 0;
        return fail_at("enforcing_state");
    }

    int base_fd = -1;
    int fixtures_fd = -1;
    if (open_confined_directories(argv[2], argv[8], &base_fd, &fixtures_fd))
        return PROBE_EXIT_FAILURE;
    if (verify_directory_entries(base_fd, true) ||
        verify_directory_entries(fixtures_fd, false)) return PROBE_EXIT_FAILURE;

    struct fixture_identity wrong_owner = {0};
    struct fixture_identity device_node = {0};
    if (observe_wrong_owner_fixture(fixtures_fd, &wrong_owner) ||
        observe_character_fixture(fixtures_fd, &device_node)) return PROBE_EXIT_FAILURE;

    if (close(fixtures_fd)) return fail_at("fixtures_directory_close");
    if (close(base_fd)) return fail_at("base_directory_close");

    // Recheck execution identity after touching kernel and fixture interfaces.
    if (observe_process(expected_sdk, expected_pages,
                        &real_uid, &effective_uid, &saved_uid,
                        &real_gid, &effective_gid, &saved_gid,
                        &sdk, &pages, context, sizeof(context), &enforcing, &machine))
        return PROBE_EXIT_FAILURE;
    if (!enforcing) {
        errno = 0;
        return fail_at("postcheck_enforcing_state");
    }

    return emit_observation(argv[2], real_uid, effective_uid, saved_uid,
                            real_gid, effective_gid, saved_gid, sdk, pages,
                            machine.machine, context, &wrong_owner, &device_node);
}
