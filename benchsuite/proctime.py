"""Measured process launch: wall clock + CPU time of the process tree.

One launch = one shell process (plus whatever it spawns), timed with the
monotonic ``perf_counter_ns`` clock around the whole subprocess. CPU time
is recorded next to wall time because on a shared machine wall time also
counts time the shell spent *waiting* (preempted, or blocked on a slow
producer) -- the A-table discipline has always kept both.

CPU accounting scope:

- POSIX: ``RUSAGE_CHILDREN`` delta around the launch -- the shell plus
  every descendant it waited for (scope ``tree``).
- Windows: the shell is placed in a fresh Job object right after creation
  and the job's basic accounting is read when the shell exits (scope
  ``tree``: every process the shell started, finished or not). If the job
  cannot be created/assigned, fall back to the shell process's own times
  (scope ``process``). Note Windows charges CPU time at scheduler-tick
  granularity (~15.6 ms), so per-launch CPU figures are coarse; medians
  over reps and the ~200 ms autorange target keep them usable as a load
  cross-check, but wall time stays the primary metric there.

Timeouts: on Windows ``subprocess.run`` only kills the direct child and
then blocks collecting output while any grandchild still holds the pipe;
the job object lets a timeout terminate the whole tree instead.
"""

from __future__ import annotations

import os
import subprocess
import time
from collections import namedtuple

Launch = namedtuple("Launch", "wall_ns user_ns sys_ns rc out err cpu_scope")

# --priority on Windows: the measured shell's priority class. On a machine
# shared with builds, "above" keeps the shell from queueing behind normal-
# priority compiler threads (it does not change how much CPU work the case
# needs; children the shell spawns still default to normal). Elsewhere the
# knob is recorded but ignored (raising priority needs privileges there).
PRIORITY_CLASSES = {"normal": 0, "above": 0x00008000, "high": 0x00000080}

# --console on Windows: whether the measured shell inherits the runner's
# console ("inherit", the default and what a terminal user gets) or runs
# with none ("detached", DETACHED_PROCESS). Console attachment is a
# measurement condition, not noise: console API calls are round-trips to
# conhost, and rubash 1.5.3 paid ~100 us per builtin write for one while a
# console was attached (2026-12-03 Windows leg). "detached" is for A/B of
# output paths only -- console programs the shell spawns then allocate
# consoles of their own.
DETACHED_PROCESS = 0x00000008


def runner_has_console() -> bool | None:
    """Windows: does this runner (and so an inheriting child) have a console?"""
    if os.name != "nt":
        return None
    try:
        import ctypes
        return bool(ctypes.windll.kernel32.GetConsoleWindow()) or \
            bool(ctypes.windll.kernel32.GetConsoleOutputCP())
    except Exception:
        return None


def _std_kwargs(capture) -> dict:
    if capture == "stdout":
        return dict(stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                    stdin=subprocess.DEVNULL)
    if capture:
        return dict(stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                    stdin=subprocess.DEVNULL)
    return dict(stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                stdin=subprocess.DEVNULL)


# ---------------------------------------------------------------------------
# POSIX
# ---------------------------------------------------------------------------

def _launch_posix(argv, cwd, env, timeout, capture) -> Launch:
    import resource

    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    t0 = time.perf_counter_ns()
    try:
        p = subprocess.run(argv, cwd=cwd, env=env, timeout=timeout,
                           **_std_kwargs(capture))
    except subprocess.TimeoutExpired as e:
        return Launch(None, None, None, None, e.output, "timeout", None)
    wall = time.perf_counter_ns() - t0
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    user = int(round((after.ru_utime - before.ru_utime) * 1e9))
    sys_ = int(round((after.ru_stime - before.ru_stime) * 1e9))
    return Launch(wall, user, sys_, p.returncode,
                  p.stdout if capture else None, None, "tree")


# ---------------------------------------------------------------------------
# Windows
# ---------------------------------------------------------------------------

_win = None


def _win_api():
    """Lazily bind the handful of kernel32 entry points we need."""
    global _win
    if _win is not None:
        return _win
    import ctypes
    from ctypes import wintypes

    k32 = ctypes.WinDLL("kernel32", use_last_error=True)

    class BasicAccounting(ctypes.Structure):
        _fields_ = [("TotalUserTime", ctypes.c_int64),
                    ("TotalKernelTime", ctypes.c_int64),
                    ("ThisPeriodTotalUserTime", ctypes.c_int64),
                    ("ThisPeriodTotalKernelTime", ctypes.c_int64),
                    ("TotalPageFaultCount", wintypes.DWORD),
                    ("TotalProcesses", wintypes.DWORD),
                    ("ActiveProcesses", wintypes.DWORD),
                    ("TotalTerminatedProcesses", wintypes.DWORD)]

    HANDLE = wintypes.HANDLE
    k32.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
    k32.CreateJobObjectW.restype = HANDLE
    k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    k32.OpenProcess.restype = HANDLE
    k32.AssignProcessToJobObject.argtypes = [HANDLE, HANDLE]
    k32.AssignProcessToJobObject.restype = wintypes.BOOL
    k32.QueryInformationJobObject.argtypes = [
        HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD,
        ctypes.POINTER(wintypes.DWORD)]
    k32.QueryInformationJobObject.restype = wintypes.BOOL
    k32.TerminateJobObject.argtypes = [HANDLE, wintypes.UINT]
    k32.TerminateJobObject.restype = wintypes.BOOL
    k32.GetProcessTimes.argtypes = [HANDLE] + [ctypes.POINTER(
        wintypes.FILETIME)] * 4
    k32.GetProcessTimes.restype = wintypes.BOOL
    k32.CloseHandle.argtypes = [HANDLE]
    k32.CloseHandle.restype = wintypes.BOOL
    _win = (ctypes, wintypes, k32, BasicAccounting)
    return _win


# OpenProcess access: SET_QUOTA | TERMINATE (job assignment) +
# QUERY_LIMITED_INFORMATION (GetProcessTimes fallback).
_PROC_ACCESS = 0x0100 | 0x0001 | 0x1000
_JOB_BASIC_ACCOUNTING = 1


def _ft_ns(ft) -> int:
    return ((ft.dwHighDateTime << 32) | ft.dwLowDateTime) * 100


def _launch_windows(argv, cwd, env, timeout, capture, priority,
                    console) -> Launch:
    ctypes, wintypes, k32, BasicAccounting = _win_api()
    flags = PRIORITY_CLASSES.get(priority or "normal", 0)
    if console == "detached":
        flags |= DETACHED_PROCESS
    job = k32.CreateJobObjectW(None, None)       # created outside the timed region
    hproc = None
    in_job = False
    try:
        t0 = time.perf_counter_ns()
        p = subprocess.Popen(argv, cwd=cwd, env=env, creationflags=flags,
                             **_std_kwargs(capture))
        hproc = k32.OpenProcess(_PROC_ACCESS, False, p.pid)
        if job and hproc:
            in_job = bool(k32.AssignProcessToJobObject(job, hproc))
        try:
            out, _ = p.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            if in_job:
                k32.TerminateJobObject(job, 1)
            else:
                p.kill()
            try:
                out, _ = p.communicate(timeout=30)
            except subprocess.TimeoutExpired:
                out = None
            return Launch(None, None, None, None, out, "timeout", None)
        wall = time.perf_counter_ns() - t0
        user = sys_ = None
        scope = None
        if in_job:
            info = BasicAccounting()
            if k32.QueryInformationJobObject(job, _JOB_BASIC_ACCOUNTING,
                                             ctypes.byref(info),
                                             ctypes.sizeof(info), None):
                user = info.TotalUserTime * 100
                sys_ = info.TotalKernelTime * 100
                scope = "tree"
        if user is None and hproc:
            c, e, kt, ut = (wintypes.FILETIME() for _ in range(4))
            if k32.GetProcessTimes(hproc, ctypes.byref(c), ctypes.byref(e),
                                   ctypes.byref(kt), ctypes.byref(ut)):
                user, sys_, scope = _ft_ns(ut), _ft_ns(kt), "process"
        return Launch(wall, user, sys_, p.returncode,
                      out if capture else None, None, scope)
    finally:
        if hproc:
            k32.CloseHandle(hproc)
        if job:
            k32.CloseHandle(job)          # no KILL_ON_JOB_CLOSE: stragglers
            # keep the pre-job semantics (they are not waited for)


def launch(argv, cwd=None, env=None, timeout=None, capture=False,
           priority=None, console=None) -> Launch:
    """Run ``argv`` once; return wall/CPU times, status and captured output.

    ``capture=True`` merges stderr into stdout and returns the bytes in
    ``out``; ``capture="stdout"`` returns stdout only (stderr discarded);
    otherwise all three standard streams are the null device.
    ``err`` is ``"timeout"`` (times ``None``) when the run was killed.
    ``priority`` / ``console`` (Windows only): a key of
    :data:`PRIORITY_CLASSES`; ``"inherit"`` (default) or ``"detached"``.
    """
    if os.name == "nt":
        return _launch_windows(argv, cwd, env, timeout, capture, priority,
                               console)
    return _launch_posix(argv, cwd, env, timeout, capture)
