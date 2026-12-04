// Hosted Android diagnostic only. Keep the included owner suite byte-for-byte.
#define _GNU_SOURCE 1
#define main qdev_original_suite_main
#include "../native/miri_adapter/toolchain_abi_test.c"
#undef main

#include <ctype.h>
#include <poll.h>
#include <signal.h>
#include <sys/sysmacros.h>
#include <sys/system_properties.h>
#include <sys/utsname.h>
#include <sys/wait.h>

#define QDEV_LOG_LIMIT (2U * 1024U * 1024U)
static volatile sig_atomic_t qdev_stop;

struct qdev_process {
    long pid, group, session;
    unsigned long long start;
};

static int qdev_fail(const char *reason) {
    fprintf(stderr, "QFLI_DEVICE_FAILURE: %s (errno=%d)\n", reason, errno);
    return 120;
}

static int qdev_nonce(const char *value) {
    if (strlen(value) != 32) return 0;
    for (size_t index = 0; index < 32; ++index)
        if (!strchr("0123456789abcdef", value[index])) return 0;
    return 1;
}

static int qdev_text(const char *path, char *buffer, size_t capacity, int kernel_context) {
    if (capacity < 2) return -1;
    int fd = open(path, O_RDONLY | O_CLOEXEC | O_NOFOLLOW | O_NONBLOCK);
    if (fd < 0) return -1;
    size_t used = 0;
    while (used + 1 < capacity) {
        ssize_t count = read(fd, buffer + used, capacity - used - 1);
        if (count < 0 && errno == EINTR) continue;
        if (count < 0) { close(fd); return -1; }
        if (!count) break;
        used += (size_t)count;
    }
    char extra;
    ssize_t more;
    do { more = read(fd, &extra, 1); } while (more < 0 && errno == EINTR);
    int closed = close(fd);
    if (more != 0 || closed != 0) return -1;
    // Only attr/current may contain exactly one kernel terminal NUL. Never
    // strlen/strcmp an unchecked embedded NUL or trim malformed context bytes.
    if (kernel_context && used && buffer[used - 1] == '\0') --used;
    if (!kernel_context && used && buffer[used - 1] == '\n') --used;
    if (!used || memchr(buffer, '\0', used)) return -1;
    if (kernel_context) {
        for (size_t index = 0; index < used; ++index)
            if ((unsigned char)buffer[index] < 33 || (unsigned char)buffer[index] > 126) return -1;
    }
    buffer[used] = 0;
    return (int)used;
}

static int qdev_process_read(long pid, struct qdev_process *result) {
    char path[96], text[8192];
    snprintf(path, sizeof(path), "/proc/%ld/stat", pid);
    if (qdev_text(path, text, sizeof(text), 0) <= 0) return -1;
    char *end = strrchr(text, ')');
    if (!end || end[1] != ' ') return -1;
    char *save = NULL, *field = strtok_r(end + 2, " ", &save);
    long group = 0, session = 0;
    unsigned long long start = 0;
    for (int index = 0; field; ++index, field = strtok_r(NULL, " ", &save)) {
        if (index == 2) group = strtol(field, NULL, 10);
        if (index == 3) session = strtol(field, NULL, 10);
        if (index == 19) { start = strtoull(field, NULL, 10); break; }
    }
    if (group <= 0 || session <= 0 || !start) return -1;
    *result = (struct qdev_process){ .pid = pid, .group = group, .session = session, .start = start };
    return 0;
}

static int qdev_matches(const struct qdev_process *expected) {
    struct qdev_process actual;
    return !qdev_process_read(expected->pid, &actual) && actual.start == expected->start
        && actual.group == expected->group && actual.session == expected->session;
}

static int qdev_private_dir(const char *path) {
    struct stat info;
    return !lstat(path, &info) && S_ISDIR(info.st_mode) && info.st_uid == 2000
        && (info.st_mode & 07777) == 0700;
}

static int qdev_environment(long pages, long sdk, const char *phase, const char *nonce) {
    uid_t real, effective, saved;
    gid_t greal, geffective, gsaved;
    char context[256], enforcing[16], property[PROP_VALUE_MAX];
    struct utsname machine;
    if (getresuid(&real, &effective, &saved) || getresgid(&greal, &geffective, &gsaved)
        || real != 2000 || effective != 2000 || saved != 2000
        || greal != 2000 || geffective != 2000 || gsaved != 2000
        || sysconf(_SC_PAGESIZE) != pages || uname(&machine) || strcmp(machine.machine, "x86_64")
        || qdev_text("/proc/self/attr/current", context, sizeof(context), 1) <= 0
        || strcmp(context, "u:r:shell:s0")
        || qdev_text("/sys/fs/selinux/enforce", enforcing, sizeof(enforcing), 0) != 1
        || strcmp(enforcing, "1")
        || __system_property_get("ro.build.version.sdk", property) <= 0
        || strtol(property, NULL, 10) != sdk) return qdev_fail("native UID/page/SDK/context/enforcing check");
    printf("QFLI_NATIVE_%s nonce=%s pid=%ld uid=2000 gid=2000 sdk=%ld pages=%ld enforcing=1 context=%s\n",
           phase, nonce, (long)getpid(), sdk, pages, context);
    return fflush(stdout) ? qdev_fail("native marker flush") : 0;
}

static int qdev_fixtures(const char *base) {
    char path[4096]; struct stat info;
    if (!qdev_private_dir(base)) return qdev_fail("base ownership/mode");
    snprintf(path, sizeof(path), "%s/special-fixtures", base);
    if (!qdev_private_dir(path)) return qdev_fail("special-fixtures ownership/mode");
    DIR *directory = opendir(base);
    if (!directory) return qdev_fail("base enumeration");
    struct dirent *entry; int valid = 1, entries = 0;
    while ((entry = readdir(directory))) {
        if (!strcmp(entry->d_name, ".") || !strcmp(entry->d_name, "..")) continue;
        ++entries;
        if (strcmp(entry->d_name, "special-fixtures")) valid = 0;
    }
    if (closedir(directory) || !valid || entries != 1) return qdev_fail("base must initially contain only special-fixtures");
    snprintf(path, sizeof(path), "%s/special-fixtures/wrong-owner.bin", base);
    if (lstat(path, &info) || !S_ISREG(info.st_mode) || info.st_uid != 0 || info.st_size <= 0
        || (info.st_mode & 07777) != 0644) return qdev_fail("root-owned regular fixture");
    int fd = open(path, O_RDONLY | O_NOFOLLOW | O_CLOEXEC | O_NONBLOCK);
    struct stat opened; char byte;
    if (fd < 0 || fstat(fd, &opened) || opened.st_dev != info.st_dev || opened.st_ino != info.st_ino
        || read(fd, &byte, 1) != 1) { if (fd >= 0) close(fd); return qdev_fail("regular fixture raw read"); }
    if (close(fd)) return qdev_fail("regular fixture close");
    snprintf(path, sizeof(path), "%s/special-fixtures/device.bin", base);
    if (lstat(path, &info) || !S_ISCHR(info.st_mode) || info.st_uid != 2000
        || (info.st_mode & 07777) != 0600 || major(info.st_rdev) != 1 || minor(info.st_rdev) != 3)
        return qdev_fail("owned real character device 1:3");
    fd = open(path, O_RDONLY | O_NOFOLLOW | O_CLOEXEC | O_NONBLOCK);
    if (fd < 0 || fstat(fd, &opened) || opened.st_dev != info.st_dev || opened.st_ino != info.st_ino
        || !S_ISCHR(opened.st_mode) || opened.st_uid != 2000 || read(fd, &byte, 1) != 0) {
        if (fd >= 0) close(fd);
        return qdev_fail("character fixture raw open/read under enforcing SELinux");
    }
    if (close(fd)) return qdev_fail("character fixture close");
    puts("QFLI_NATIVE_FIXTURES owned-char=1:3 raw-open=ok root-regular-read=ok");
    return fflush(stdout) ? qdev_fail("fixture marker flush") : 0;
}

static int qdev_suite(char **argv, long pages, long sdk) {
    int failure = qdev_environment(pages, sdk, "PRECHECK", argv[2]);
    if (failure) return failure;
    if ((failure = qdev_fixtures(argv[10]))) return failure;
    char *original[] = { argv[0], argv[7], argv[8], argv[9], argv[10], NULL };
    // No exec, run-as, mock runtime or substitute subset: original argc5 entry.
    int status = qdev_original_suite_main(5, original);
    if (status) return status;
    if ((failure = qdev_environment(pages, sdk, "POSTCHECK", argv[2]))) return failure;
    printf("QFLI_NATIVE_SUITE_OK nonce=%s pid=%ld suiteExit=0\n", argv[2], (long)getpid());
    return fflush(stdout) ? qdev_fail("suite marker flush") : 0;
}

static void qdev_signal(int number) { (void)number; qdev_stop = 1; }

static int qdev_owned_file(const char *path, int flags) {
    int fd = open(path, flags | O_NOFOLLOW | O_CLOEXEC | O_NONBLOCK, 0600);
    struct stat info;
    if (fd < 0) return -1;
    if (fstat(fd, &info) || !S_ISREG(info.st_mode) || info.st_uid != 2000
        || (info.st_mode & 07777) != 0600) { close(fd); return -1; }
    return fd;
}

static int qdev_control_path(char *path, size_t capacity, const char *control, const char *name) {
    int length = snprintf(path, capacity, "%s/%s", control, name);
    return length > 0 && (size_t)length < capacity ? 0 : -1;
}

static int qdev_save_identity(const char *control, const char *nonce,
                              const struct qdev_process *parent, const struct qdev_process *child) {
    char path[4096], published[4096];
    if (qdev_control_path(path, sizeof(path), control, "identity.tmp")
        || qdev_control_path(published, sizeof(published), control, "identity")) return -1;
    int fd = qdev_owned_file(path, O_WRONLY | O_CREAT | O_EXCL);
    if (fd < 0) return -1;
    int wrote = dprintf(fd, "%s %ld %llu %ld %ld %ld %llu %ld %ld\n", nonce,
        parent->pid, parent->start, parent->group, parent->session,
        child->pid, child->start, child->group, child->session);
    int synced = fsync(fd), closed = close(fd);
    return wrote > 0 && !synced && !closed && !rename(path, published) ? 0 : -1;
}

static int qdev_cancel(const char *control, const char *nonce) {
    char path[4096], text[1024], recorded[64], extra;
    struct qdev_process parent, child;
    if (!qdev_private_dir(control) || qdev_control_path(path, sizeof(path), control, "identity"))
        return qdev_fail("cancel control identity");
    int fd = qdev_owned_file(path, O_RDONLY);
    if (fd < 0) return qdev_fail("cancel identity file");
    ssize_t count = read(fd, text, sizeof(text) - 1);
    if (close(fd) || count <= 0 || count >= (ssize_t)sizeof(text) - 1) return qdev_fail("cancel identity read");
    text[count] = 0;
    if (sscanf(text, "%63s %ld %llu %ld %ld %ld %llu %ld %ld %c", recorded,
        &parent.pid, &parent.start, &parent.group, &parent.session,
        &child.pid, &child.start, &child.group, &child.session, &extra) != 9
        || strcmp(recorded, nonce) || parent.pid <= 1 || parent.group != parent.pid
        || parent.session != parent.pid || child.pid <= 1 || child.group != child.pid
        || child.session != parent.pid || !qdev_matches(&parent))
        return qdev_fail("cancel PID/start/group/session mismatch");
    struct qdev_process observed;
    if (!qdev_process_read(child.pid, &observed) && !qdev_matches(&child))
        return qdev_fail("cancel child PID reused");
    // Only ask the still-matching supervisor to terminate, join, reap and drain.
    if (kill((pid_t)parent.pid, SIGTERM)) return qdev_fail("cancel supervisor signal");
    return 0;
}

static int qdev_write_result(const char *control, const char *nonce, int status,
                              int timed_out, int cancelled, int overflow, int drained, int reaped,
                              const struct qdev_process *parent, const struct qdev_process *child) {
    char path[4096], target[4096];
    if (qdev_control_path(path, sizeof(path), control, "result.tmp")
        || qdev_control_path(target, sizeof(target), control, "result")) return -1;
    int fd = qdev_owned_file(path, O_WRONLY | O_CREAT | O_EXCL);
    if (fd < 0) return -1;
    int wrote = dprintf(fd,
        "{\"nonce\":\"%s\",\"exitCode\":%d,\"timedOut\":%s,\"cancelled\":%s,"
        "\"overflow\":%s,\"drained\":%s,\"reaped\":%s,\"parentPid\":%ld,"
        "\"parentStart\":%llu,\"parentGroup\":%ld,\"parentSession\":%ld,"
        "\"childPid\":%ld,\"childStart\":%llu,\"childGroup\":%ld,\"childSession\":%ld}\n",
        nonce, status, timed_out ? "true" : "false", cancelled ? "true" : "false",
        overflow ? "true" : "false", drained ? "true" : "false", reaped ? "true" : "false",
        parent->pid, parent->start, parent->group, parent->session,
        child->pid, child->start, child->group, child->session);
    int synced = fsync(fd), closed = close(fd);
    return wrote > 0 && !synced && !closed && !rename(path, target) ? 0 : -1;
}

static int qdev_supervise(char **argv) {
    long seconds = strtol(argv[4], NULL, 10), pages = strtol(argv[5], NULL, 10), sdk = strtol(argv[6], NULL, 10);
    if (seconds < 1 || seconds > 2400 || (pages != 4096 && pages != 16384)
        || (sdk != 29 && sdk != 35) || !qdev_private_dir(argv[3])) return qdev_fail("supervisor arguments");
    if (qdev_environment(pages, sdk, "SUPERVISOR", argv[2]) || setsid() < 0)
        return qdev_fail("supervisor shell environment/session");
    struct sigaction action = { .sa_handler = qdev_signal };
    sigemptyset(&action.sa_mask);
    if (sigaction(SIGTERM, &action, NULL) || sigaction(SIGINT, &action, NULL)) return qdev_fail("signal handlers");
    struct sigaction ignored_pipe = { .sa_handler = SIG_IGN };
    sigemptyset(&ignored_pipe.sa_mask);
    if (sigaction(SIGPIPE, &ignored_pipe, NULL)) return qdev_fail("start-gate SIGPIPE handler");
    int logs[2], pipes[2][2], gate[2]; char path[4096];
    for (int index = 0; index < 2; ++index) {
        if (qdev_control_path(path, sizeof(path), argv[3], index ? "stderr" : "stdout")) return qdev_fail("log path");
        logs[index] = qdev_owned_file(path, O_WRONLY | O_CREAT | O_EXCL);
        if (logs[index] < 0 || pipe2(pipes[index], O_CLOEXEC)) return qdev_fail("log pipe");
    }
    if (pipe2(gate, O_CLOEXEC)) return qdev_fail("start gate");
    pid_t child_pid = fork();
    if (child_pid < 0) return qdev_fail("suite fork");
    if (!child_pid) {
        close(gate[1]);
        for (int index = 0; index < 2; ++index) { close(pipes[index][0]); close(logs[index]); }
        if (setpgid(0, 0)) _exit(120);
        char go; ssize_t count;
        do { count = read(gate[0], &go, 1); } while (count < 0 && errno == EINTR);
        if (count != 1 || go != 'G') _exit(120);
        close(gate[0]);
        action.sa_handler = SIG_DFL;
        sigaction(SIGTERM, &action, NULL); sigaction(SIGINT, &action, NULL);
        if (dup2(pipes[0][1], STDOUT_FILENO) < 0 || dup2(pipes[1][1], STDERR_FILENO) < 0) _exit(120);
        close(pipes[0][1]); close(pipes[1][1]);
        _exit(qdev_suite(argv, pages, sdk));
    }
    close(gate[0]);
    int setup_failed = setpgid(child_pid, child_pid) != 0;
    for (int index = 0; index < 2; ++index) {
        close(pipes[index][1]);
        int flags = fcntl(pipes[index][0], F_GETFL);
        if (flags < 0 || fcntl(pipes[index][0], F_SETFL, flags | O_NONBLOCK)) setup_failed = 1;
    }
    struct qdev_process parent, child;
    if (qdev_process_read(getpid(), &parent) || qdev_process_read(child_pid, &child)
        || child.group != child_pid || child.session != parent.pid
        || qdev_save_identity(argv[3], argv[2], &parent, &child)) setup_failed = 1;
    // On incomplete identity the gate closes without starting native execution.
    if (setup_failed || write(gate[1], "G", 1) != 1) {
        close(gate[1]); int ignored;
        while (waitpid(child_pid, &ignored, 0) < 0 && errno == EINTR) { }
        return qdev_fail("identity/start gate (child joined)");
    }
    close(gate[1]);
    size_t used[2] = {0, 0}; int eof[2] = {0, 0}, reaped = 0, overflow = 0, io_failed = 0;
    int wait_status = 0, timed_out = 0, cancelled = 0, term_sent = 0, kill_sent = 0;
    uint64_t deadline = monotonic_ms() + (uint64_t)seconds * 1000, term_at = 0, reaped_at = 0;
    for (;;) {
        uint64_t now = monotonic_ms();
        if (!reaped) {
            pid_t observed = waitpid(child_pid, &wait_status, WNOHANG);
            if (observed == child_pid) { reaped = 1; reaped_at = now; }
            else if (observed < 0 && errno != EINTR) { io_failed = 1; break; }
        }
        if (!reaped && (now >= deadline || qdev_stop || io_failed || overflow)) {
            timed_out |= now >= deadline; cancelled |= qdev_stop != 0;
            if (!term_sent) {
                if (!qdev_matches(&child) || kill(-(pid_t)child.group, SIGTERM)) { io_failed = 1; break; }
                term_sent = 1; term_at = now;
            } else if (!kill_sent && now - term_at >= 2000) {
                if (!qdev_matches(&child) || kill(-(pid_t)child.group, SIGKILL)) { io_failed = 1; break; }
                kill_sent = 1;
            } else if (kill_sent && now - term_at >= 5000) { io_failed = 1; break; }
        }
        struct pollfd fds[2] = {{.fd=pipes[0][0], .events=POLLIN}, {.fd=pipes[1][0], .events=POLLIN}};
        if (poll(fds, 2, 50) < 0 && errno != EINTR) io_failed = 1;
        for (int index = 0; index < 2; ++index) {
            if (eof[index]) continue;
            char buffer[8192];
            for (unsigned int burst = 0; burst < 32; ++burst) {
                ssize_t count = read(pipes[index][0], buffer, sizeof(buffer));
                if (count < 0 && errno == EINTR) continue;
                if (count < 0 && (errno == EAGAIN || errno == EWOULDBLOCK)) break;
                if (count < 0) { io_failed = 1; eof[index] = 1; break; }
                if (!count) { eof[index] = 1; break; }
                size_t keep = (size_t)count;
                if (keep > QDEV_LOG_LIMIT - used[index]) { keep = QDEV_LOG_LIMIT - used[index]; overflow = 1; }
                size_t offset = 0;
                while (offset < keep) {
                    ssize_t wrote = write(logs[index], buffer + offset, keep - offset);
                    if (wrote < 0 && errno == EINTR) continue;
                    if (wrote <= 0) { io_failed = 1; break; }
                    offset += (size_t)wrote;
                }
                used[index] += keep;
            }
        }
        if (reaped && eof[0] && eof[1]) break;
        if (reaped && now - reaped_at > 3000) { io_failed = 1; break; }
    }
    for (int index = 0; index < 2; ++index) {
        if (fsync(logs[index]) || close(logs[index])) io_failed = 1;
        close(pipes[index][0]);
    }
    int status = reaped && WIFEXITED(wait_status) ? WEXITSTATUS(wait_status) : 120;
    // After waitpid, a remaining process in the original group is not joined
    // cleanup, even if it closed stdout/stderr. Never signal a reused group.
    if (reaped && (kill(-(pid_t)child.group, 0) == 0 || errno != ESRCH)) io_failed = 1;
    int drained = eof[0] && eof[1] && !io_failed;
    if (qdev_write_result(argv[3], argv[2], status, timed_out, cancelled, overflow, drained,
                          reaped, &parent, &child)) return qdev_fail("result publication");
    return status || timed_out || cancelled || overflow || !drained || !reaped ? 120 : 0;
}

int main(int argc, char **argv) {
    if (argc < 3 || !qdev_nonce(argv[2])) return qdev_fail("nonce");
    if (argc == 4 && !strcmp(argv[1], "--cancel")) return qdev_cancel(argv[3], argv[2]);
    if (argc == 11 && !strcmp(argv[1], "--supervise")) return qdev_supervise(argv);
    return qdev_fail("usage");
}
