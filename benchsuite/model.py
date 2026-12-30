"""Benchmark case model.

A case is *data*: a shell snippet plus metadata. Three execution kinds:

- ``loop``    -- the body is wrapped in an in-shell counting loop and run
                 ``iters`` times inside one process; the metric is ns/op.
                 Setup runs once before the loop (inside the timed process,
                 but O(1) next to the loop).
- ``process`` -- each repetition launches the shell with ``argv`` (startup
                 family); the metric is wall time per launch.
- ``script``  -- setup+body are written to a file and run once per
                 repetition; ``iters`` is then the number of operations
                 the script performs (lines processed, elements touched),
                 used to derive throughput.

Placeholders substituted at compile time: ``{iters}``, ``{i}`` is *not*
available; loop bodies can read the loop counter as ``$__bs_i``.
File fixtures and env values may use ``{work}`` for the case workdir (in
argv/env it is spelled with forward slashes on Windows, so it survives
being pasted into shell code).
Fixture contents starting with ``@gen:`` are produced host-side by
:mod:`benchsuite.fixtures` (e.g. ``@gen:lines:100000``).

Per-result metrics: ``ns_per_op`` (median wall / iters; per launch for
``process``), ``cpu_ns_per_op`` (median user+sys in one CPU scope /
iters) and, when the run used ``--slope``, ``slope_ns_per_op``: the
marginal cost ``(median wall @iters - median wall @iters_lo) /
(iters - iters_lo)``, in which start-up, setup and epilogue cancel.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Case:
    id: str                       # unique, dotted: category.sub.name
    title: str
    category: str                 # top-level taxonomy node, e.g. "expand"
    body: str = ""                # shell snippet (the timed work)
    kind: str = "loop"            # loop | process | script
    setup: str = ""               # shell code run before the timed region
    epilogue: str = ""            # shell code run after (e.g. checksum echo)
    iters: int = 1000             # loop iterations / ops for script kind
    argv: tuple = ()              # process kind: argument template
    env: tuple = ()               # ((key, value), ...) extra environment
    files: tuple = ()             # ((relpath, content), ...) fixtures
    tags: tuple = ()
    timeout: float = 180.0        # per-repetition timeout, seconds
    expect_rc: int = 0            # sanity guard: expected exit status
    expect_out: str = ""          # optional regex checked on a verify run
    autorange: bool = True        # loop kind: scale iters toward ~200 ms

    def with_iters(self, iters: int) -> "Case":
        return Case(**{**self.__dict__, "iters": iters})


def _median(xs) -> float:
    import statistics
    xs = [x for x in xs if x is not None]
    return statistics.median(xs) if xs else float("nan")


def _min(xs) -> float:
    xs = [x for x in xs if x is not None]
    return min(xs) if xs else float("nan")


def _slope(hi: list, lo: list, d_iters: int, stat=_median) -> float:
    """Marginal per-op cost from two iteration counts: the fixed costs
    (process start, setup, epilogue) cancel in the difference."""
    if d_iters <= 0:
        return float("nan")
    return (stat(hi) - stat(lo)) / d_iters


@dataclass
class CaseResult:
    id: str
    title: str
    category: str
    kind: str
    iters: int                    # final iterations/ops actually timed
    runs_ns: list                 # wall time per repetition, nanoseconds
    status: str = "ok"            # ok | error | timeout | verify-failed |
                                  # inapplicable (platform lacks a cap:*)
    error: str = ""
    verified: bool = False
    cpu_ns: list = field(default_factory=list)      # user+sys per rep
    cpu_scope: str = ""                             # tree | process | mixed | unsupported
    # slope arm (``run --slope``): the same case at iters_lo, timed in the
    # same interleaved reps; 0 = no slope arm
    iters_lo: int = 0
    runs_lo_ns: list = field(default_factory=list)
    cpu_lo_ns: list = field(default_factory=list)
    cpu_scopes: list = field(default_factory=list)
    cpu_lo_scopes: list = field(default_factory=list)

    def record_cpu(self, ns, scope, *, low: bool) -> None:
        """Keep the scope of each timed launch, including the slope arm."""
        scope = scope if ns is not None and scope else "unsupported"
        if self.cpu_scope and self.cpu_scope != scope:
            self.cpu_scope = "mixed"
        else:
            self.cpu_scope = scope
        if low:
            self.cpu_lo_ns.append(ns)
            self.cpu_lo_scopes.append(scope)
        else:
            self.cpu_ns.append(ns)
            self.cpu_scopes.append(scope)

    @property
    def _cpu_unavailable(self) -> bool:
        return self.cpu_scope in ("mixed", "unsupported")

    @property
    def median_ns(self) -> float:
        return _median(self.runs_ns)

    @property
    def min_ns(self) -> float:
        return min(self.runs_ns) if self.runs_ns else float("nan")

    @property
    def p95_ns(self) -> float:
        if not self.runs_ns:
            return float("nan")
        s = sorted(self.runs_ns)
        import math
        return s[max(0, math.ceil(0.95 * len(s)) - 1)]

    @property
    def ns_per_op(self) -> float:
        if self.kind == "process":
            return self.median_ns
        return self.median_ns / self.iters if self.iters else float("nan")

    @property
    def ops_per_s(self) -> float:
        npo = self.ns_per_op
        return 1e9 / npo if npo and npo == npo and npo > 0 else float("nan")

    @property
    def cpu_ns_per_op(self) -> float:
        if self._cpu_unavailable:
            return float("nan")
        m = _median(self.cpu_ns)
        if self.kind == "process":
            return m
        return m / self.iters if self.iters else float("nan")

    @property
    def min_ns_per_op(self) -> float:
        """Best-rep per-op wall: interference only ever adds time, so on a
        shared machine the minimum is the least-contaminated estimate."""
        if self.kind == "process":
            return self.min_ns
        return self.min_ns / self.iters if self.iters else float("nan")

    @property
    def slope_ns_per_op(self) -> float:
        if not (self.iters_lo and self.runs_lo_ns and self.runs_ns):
            return float("nan")
        return _slope(self.runs_ns, self.runs_lo_ns, self.iters - self.iters_lo)

    @property
    def slope_min_ns_per_op(self) -> float:
        """Slope from the best rep of each arm (shared-machine estimator)."""
        if not (self.iters_lo and self.runs_lo_ns and self.runs_ns):
            return float("nan")
        return _slope(self.runs_ns, self.runs_lo_ns, self.iters - self.iters_lo,
                      stat=_min)

    @property
    def cpu_slope_ns_per_op(self) -> float:
        if self._cpu_unavailable or not (self.iters_lo and self.cpu_lo_ns
                                        and self.cpu_ns):
            return float("nan")
        return _slope(self.cpu_ns, self.cpu_lo_ns, self.iters - self.iters_lo)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "title": self.title,
            "category": self.category,
            "kind": self.kind,
            "iters": self.iters,
            "status": self.status,
            "error": self.error,
            "verified": self.verified,
            "runs_ns": self.runs_ns,
            "min_ns": self.min_ns,
            "median_ns": self.median_ns,
            "p95_ns": self.p95_ns,
            "ns_per_op": self.ns_per_op,
            "ops_per_s": self.ops_per_s,
            "min_ns_per_op": self.min_ns_per_op,
            "cpu_ns": self.cpu_ns,
            "cpu_scope": self.cpu_scope,
            "cpu_scopes": self.cpu_scopes,
            "cpu_ns_per_op": None if self._cpu_unavailable else self.cpu_ns_per_op,
            "iters_lo": self.iters_lo,
            "runs_lo_ns": self.runs_lo_ns,
            "cpu_lo_ns": self.cpu_lo_ns,
            "cpu_lo_scopes": self.cpu_lo_scopes,
            "slope_ns_per_op": self.slope_ns_per_op,
            "slope_min_ns_per_op": self.slope_min_ns_per_op,
            "cpu_slope_ns_per_op": (None if self._cpu_unavailable
                                    else self.cpu_slope_ns_per_op),
        }
