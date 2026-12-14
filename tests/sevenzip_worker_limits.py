"""Linux x86-64, synthetic decoder test worker only; no production sandbox."""
import ctypes as C
import errno
import os
import sys

# Deny by default: no new file descriptors, sockets, fork/clone/exec,
# filesystem writes by path, shared-memory creation, or arbitrary IPC.
# Existing input/output descriptors and memory allocation remain usable.
ALLOWED = (
    "read", "write", "writev", "close", "lseek", "pread64", "fstat",
    "newfstatat", "mmap", "mprotect", "munmap", "mremap", "brk",
    "madvise", "futex", "rt_sigaction", "rt_sigprocmask", "rt_sigreturn",
    "sigaltstack", "clock_gettime", "clock_nanosleep", "gettimeofday",
    "getrusage", "getpid", "gettid", "getrandom", "sched_yield",
    "restart_syscall", "exit", "exit_group",
)


def install_filter():
    if sys.platform != "linux" or os.uname().machine != "x86_64":
        raise ValueError("Linux x86-64 containment required")
    lib = C.CDLL("libseccomp.so.2")
    lib.seccomp_init.argtypes = [C.c_uint32]
    lib.seccomp_init.restype = C.c_void_p
    lib.seccomp_syscall_resolve_name.argtypes = [C.c_char_p]
    lib.seccomp_syscall_resolve_name.restype = C.c_int
    lib.seccomp_rule_add.argtypes = [C.c_void_p, C.c_uint32, C.c_int, C.c_uint]
    lib.seccomp_rule_add.restype = C.c_int
    lib.seccomp_load.argtypes = [C.c_void_p]
    lib.seccomp_load.restype = C.c_int
    lib.seccomp_release.argtypes = [C.c_void_p]
    lib.seccomp_release.restype = None
    ctx = lib.seccomp_init(0x00050000 | errno.EPERM)  # SCMP_ACT_ERRNO
    if not ctx:
        raise ValueError("seccomp allocation failed")
    try:
        for name in ALLOWED:
            nr = lib.seccomp_syscall_resolve_name(name.encode("ascii"))
            if nr < 0 or lib.seccomp_rule_add(ctx, 0x7fff0000, nr, 0) != 0:
                raise ValueError("seccomp rule failed: " + name)
        # Explicit no-new-privileges before filter load, no privilege required.
        libc = C.CDLL(None, use_errno=True)
        libc.prctl.argtypes = [C.c_int, C.c_ulong, C.c_ulong, C.c_ulong, C.c_ulong]
        libc.prctl.restype = C.c_int
        if libc.prctl(38, 1, 0, 0, 0) != 0:  # PR_SET_NO_NEW_PRIVS
            raise ValueError("no_new_privs failed")
        if lib.seccomp_load(ctx) != 0:
            raise ValueError("seccomp load failed")
    finally:
        lib.seccomp_release(ctx)


def preload_decoder():
    """Load decoder and glibc converters before denying new opens."""
    archive = C.CDLL("libarchive.so.13")
    libc = C.CDLL(None)
    libc.iconv_open.argtypes = [C.c_char_p, C.c_char_p]
    libc.iconv_open.restype = C.c_void_p
    # Retain the converter for this short-lived worker, avoiding lazy unload.
    converter = libc.iconv_open(b"UTF-8", b"UTF-16LE")
    if converter == C.c_void_p(-1).value:
        raise ValueError("UTF-16LE converter preload failed")
    return archive
