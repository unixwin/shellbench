"""Timing runner: verify, autorange, warmup, interleaved timed repetitions.

Methodology (see DESIGN.md): every timed repetition is one process launch
measured with a monotonic nanosecond clock around the subprocess, plus the
process tree's CPU time (:mod:`benchsuite.proctime`). A single untimed
*verify* run with captured output runs first; if the case exits with an
unexpected status or its output fails the case's regex, the case is marked
``verify-failed`` and never timed (a fast wrong run is not data). Loop cases
are autoranged: a probe run scales the iteration count toward the target
(~200 ms) so per-op figures are not dominated by timer resolution.

Several shells can be timed in one pass (:func:`run_interleaved`): each
case is prepared, verified and autoranged per shell, then the timed
repetitions alternate between the shells, rotating which shell goes first
every rep. Slow machine drift then lands on every shell alike instead of
biasing whichever shell happened to run second (the sequential A-then-B
limitation of DESIGN.md section 8).

Slope mode (``slope=True``): scalable cases -- loop kind, or script kind
with an ``{iters}`` placeholder -- are also timed at ``iters_lo = iters //
SLOPE_DIVISOR`` inside the same reps. The marginal per-op cost is then the
median difference over the iteration difference, so process start-up,
setup and epilogue cancel instead of being amortised differently for a
fast and a slow shell.
"""

from __future__ import annotations

import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile

from .compile import render_argv, render_script
from .fixtures import materialize
from .hostinfo import (loadavg, missing_caps, platform_key, quietness,
                       shell_path)
from .model import Case, CaseResult
from .proctime import launch

TARGET_RUN_NS = 200_000_000       # autorange target: ~200 ms per repetition
MAX_AUTORANGE_FACTOR = 1000
# --autorange-down: a probe run longer than DOWN_TRIGGER x target shrinks
# iters toward the target, never below MIN_AUTORANGE_ITERS (opt-in: the
# historical autorange only scales up, so default numbers stay comparable)
DOWN_TRIGGER = 4
MIN_AUTORANGE_ITERS = 100
SLOPE_DIVISOR = 7                 # lo arm = iters // 7 (the 5000 -> 35000 probe shape)

_UNSAFE_PATH_CHARS = re.compile(r'[<>:"/\\|?*]')


def slope_capable(case: Case) -> bool:
    """True when the case's work scales with ``iters``."""
    if case.kind == "loop":
        return True
    if case.kind == "script":
        return "{iters}" in (case.setup + case.body + case.epilogue)
    return False


def _launch_error(what: str, err: str, case: Case) -> str:
    """Error text of a failed launch; a timeout names the limit it hit."""
    if err == "timeout":
        return "%s timeout after %g s" % (what, case.timeout)
    return "%s %s" % (what, err)


class _Arm:
    """One shell's prepared state for one case."""

    def __init__(self, runner, case, res, workdir):
        self.runner = runner
        self.case = case
        self.res = res
        self.workdir = workdir
        self.argv = self.env = None
        self.argv_lo = self.env_lo = None
        self.live = True

    def fail(self, status, error):
        res = self.res
        res.status, res.error = status, error
        res.runs_ns, res.cpu_ns = [], []
        res.runs_lo_ns, res.cpu_lo_ns = [], []
        res.cpu_scope, res.cpu_scopes, res.cpu_lo_scopes = "", [], []
        self.live = False


class Runner:
    def __init__(self, shell: str, reps: int = 5, warmup: int = 1,
                 root: str | None = None, caps=None, slope: bool = False,
                 target_ns: int = TARGET_RUN_NS, extra_env: dict | None = None,
                 path_prepend=(), priority: str | None = None,
                 console: str | None = None, autorange_down: bool = False):
        self.shell = shell
        self.reps = reps
        self.warmup = warmup
        self.root = root or tempfile.mkdtemp(prefix="benchsuite-")
        self.caps = caps                  # None = run everything
        self.slope = slope
        self.target_ns = int(target_ns)
        self.extra_env = dict(extra_env or {})
        self.path_prepend = tuple(path_prepend)
        self.priority = priority
        self.console = console
        self.autorange_down = autorange_down

    def _launch(self, argv, cwd, env, timeout, capture=False):
        return launch(argv, cwd=cwd, env=env, timeout=timeout,
                      capture=capture, priority=self.priority,
                      console=self.console)

    # -- environment -----------------------------------------------------------
    def base_env(self) -> dict:
        """Host environment with the suite's fixed conditions applied.

        LC_ALL is *forced* to C (DESIGN 3: fixed sort/locale conditions) --
        a locale exported by whoever launched the runner must not leak into
        the numbers; ``--env LC_ALL=...`` and per-case env still override.
        """
        env = dict(os.environ)
        env["LC_ALL"] = "C"
        env.update(self.extra_env)
        if self.path_prepend:
            env["PATH"] = os.pathsep.join(self.path_prepend +
                                          (env.get("PATH", ""),))
        return env

    # -- prepare a case's workdir / script / argv ---------------------------
    def _prepare(self, case: Case, workdir: str, script_name: str = "case.sh",
                 files: bool = True):
        os.makedirs(workdir, exist_ok=True)
        # newline="\n" everywhere: on Windows, text mode would translate
        # to CRLF and the shell under test would read CR as payload.
        if files:
            for rel, content in case.files:
                dest = os.path.join(workdir, rel.replace("{work}", workdir))
                os.makedirs(os.path.dirname(dest) or workdir, exist_ok=True)
                with open(dest, "w", encoding="utf-8", newline="\n") as f:
                    f.write(materialize(content))
        swork = shell_path(workdir)
        script_path = None
        if case.kind in ("loop", "script") or "{script}" in case.argv:
            script_path = os.path.join(workdir, script_name)
            with open(script_path, "w", encoding="utf-8", newline="\n") as f:
                f.write(render_script(case))
            script_path = shell_path(script_path)
        if case.kind == "process":
            argv = [self.shell] + render_argv(case, script_path, swork)
        else:
            argv = [self.shell, script_path]
        env = self.base_env()
        for k, v in case.env:
            env[k] = v.replace("{work}", swork)
        return argv, env

    def workdir_for(self, case: Case) -> str:
        return os.path.join(self.root, _UNSAFE_PATH_CHARS.sub("_", case.id))

    # -- phases ---------------------------------------------------------------
    def begin(self, case: Case) -> _Arm:
        """Applicability check, prepare, and the untimed verify run."""
        workdir = self.workdir_for(case)
        res = CaseResult(id=case.id, title=case.title, category=case.category,
                         kind=case.kind, iters=case.iters, runs_ns=[])
        arm = _Arm(self, case, res, workdir)
        miss = missing_caps(case, self.caps)
        if miss:
            arm.fail("inapplicable", "platform lacks %s" % ", ".join(miss))
            return arm
        try:
            arm.argv, arm.env = self._prepare(case, workdir)
        except Exception as e:  # fixture/compile errors are data too
            arm.fail("error", "prepare: %s" % e)
            return arm
        r = self._launch(arm.argv, workdir, arm.env, case.timeout,
                         capture=True)
        if r.err:
            arm.fail(r.err, _launch_error("verify run", r.err, case))
            return arm
        res.verified = True
        if r.rc != case.expect_rc:
            arm.fail("verify-failed", "rc=%s expected %s" % (r.rc, case.expect_rc))
            return arm
        if case.expect_out:
            text = (r.out or b"").decode("utf-8", "replace")
            if not re.search(case.expect_out, text):
                arm.fail("verify-failed",
                         "output does not match %r" % case.expect_out)
        return arm

    def autorange(self, arm: _Arm) -> None:
        case = arm.case
        if not (case.kind == "loop" and case.autorange):
            return
        r = self._launch(arm.argv, arm.workdir, arm.env, case.timeout)
        if r.err:
            arm.fail(r.err, _launch_error("probe run", r.err, case))
            return
        dt = r.wall_ns
        iters = case.iters
        if dt and dt < self.target_ns:
            factor = min(MAX_AUTORANGE_FACTOR,
                         max(1, self.target_ns // max(dt, 1)))
            iters = case.iters * factor
        elif (dt and self.autorange_down
              and dt > DOWN_TRIGGER * self.target_ns):
            iters = max(MIN_AUTORANGE_ITERS,
                        case.iters // max(1, dt // self.target_ns))
        if iters != case.iters:
            arm.case = case.with_iters(iters)
            arm.res.iters = iters
            try:
                arm.argv, arm.env = self._prepare(arm.case, arm.workdir,
                                                  files=False)
            except Exception as e:
                arm.fail("error", "prepare: %s" % e)

    def prepare_slope(self, arm: _Arm) -> None:
        if not (self.slope and slope_capable(arm.case)):
            return
        lo = max(1, arm.case.iters // SLOPE_DIVISOR)
        if lo >= arm.case.iters:
            return
        try:
            arm.argv_lo, arm.env_lo = self._prepare(
                arm.case.with_iters(lo), arm.workdir, script_name="case_lo.sh",
                files=False)
        except Exception as e:
            arm.fail("error", "prepare slope arm: %s" % e)
            return
        arm.res.iters_lo = lo

    def rep(self, arm: _Arm, index: int, record: bool = True) -> None:
        """One repetition of this arm: the case, plus its slope arm."""
        legs = [("hi", arm.argv, arm.env)]
        if arm.argv_lo:
            legs.append(("lo", arm.argv_lo, arm.env_lo))
            if index % 2:
                legs.reverse()
        what = "rep" if record else "warmup"
        for leg, argv, env in legs:
            r = self._launch(argv, arm.workdir, env, arm.case.timeout)
            if r.err:
                arm.fail(r.err, _launch_error(what, r.err, arm.case))
                return
            if not record:
                continue
            if r.rc != arm.case.expect_rc:
                arm.fail("verify-failed", "timed run rc=%s" % r.rc)
                return
            cpu = (r.user_ns + r.sys_ns) if r.user_ns is not None else None
            arm.res.record_cpu(cpu, r.cpu_scope, low=(leg == "lo"))
            if leg == "hi":
                arm.res.runs_ns.append(r.wall_ns)
            else:
                arm.res.runs_lo_ns.append(r.wall_ns)

    # -- whole-case entry points ----------------------------------------------
    def run_case(self, case: Case) -> CaseResult:
        return run_interleaved([self], case)[0]

    def verify_case(self, case: Case) -> CaseResult:
        """Single captured run, no timing: corpus hygiene check."""
        return self.begin(case).res


def _rotation(items: list, k: int) -> list:
    if not items:
        return items
    k %= len(items)
    return items[k:] + items[:k]


def run_interleaved(runners: list, case: Case) -> list:
    """Time ``case`` on every runner's shell with interleaved repetitions.

    Returns one :class:`CaseResult` per runner, in runner order.
    """
    arms = [r.begin(case) for r in runners]
    for a in arms:
        if a.live:
            a.runner.autorange(a)
    for a in arms:
        if a.live:
            a.runner.prepare_slope(a)
    for w in range(max(r.warmup for r in runners)):
        for a in _rotation(arms, w):
            if a.live and w < a.runner.warmup:
                a.runner.rep(a, w, record=False)
    for i in range(max(r.reps for r in runners)):
        for a in _rotation(arms, i):
            if a.live and i < a.runner.reps:
                a.runner.rep(a, i, record=True)
    return [a.res for a in arms]


def shell_version(shell: str) -> str:
    try:
        p = subprocess.run([shell, "--version"], stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                           timeout=15)
        line = p.stdout.decode("utf-8", "replace").splitlines()
        return line[0].strip() if line else "unknown"
    except Exception as e:
        return "unknown (%s)" % e


def host_meta() -> dict:
    meta = {
        "platform": platform.platform(),
        "platform_key": platform_key(),
        "machine": platform.machine(),
        "python": sys.version.split()[0],
        "cpu_count": os.cpu_count(),
    }
    la = loadavg()
    if la is not None:
        meta["loadavg_at_start"] = la
    meta["quiet_at_start"] = quietness()
    return meta
