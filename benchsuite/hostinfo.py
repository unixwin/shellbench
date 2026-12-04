"""Host facts the methodology depends on: platform identity, capability
profiles, machine-quietness probes, and shell-binary identity.

Everything here is standard library only (ctypes on Windows) and degrades
to ``None`` rather than raising: a missing probe is recorded as unknown,
never guessed.
"""

from __future__ import annotations

import hashlib
import os
import platform
import re
import subprocess
import sys
import time

# ---------------------------------------------------------------------------
# Platform identity and capability profiles (DESIGN.md section 7.1)
# ---------------------------------------------------------------------------

ALL_CAPS = ("cap:devfs", "cap:posix-signals", "cap:utf8-locale",
            "cap:posix-path", "cap:case-sensitive-fs")

# What each platform + its shell stack provides. A case is applicable on a
# profile exactly when its cap:* tags are a subset of the profile's set.
PROFILES = {
    "linux": frozenset(ALL_CAPS),
    # near-Unix; the glibc locale spelling is not guaranteed (DESIGN 7.1)
    "android": frozenset(ALL_CAPS) - {"cap:utf8-locale"},
    # default APFS is case-insensitive; C.UTF-8 is not the macOS spelling
    "darwin": frozenset(ALL_CAPS) - {"cap:utf8-locale",
                                     "cap:case-sensitive-fs"},
    # /dev/null etc. are provided by the shell layer (rubash, MSYS);
    # POSIX signals, Unix PATH morphology and case-sensitive FS are not
    "windows": frozenset({"cap:devfs", "cap:utf8-locale"}),
}

_MACHINE_ALIASES = {"amd64": "x86_64", "x64": "x86_64", "arm64": "aarch64"}


def os_family(system: str | None = None) -> str:
    """Coarse OS family of this host: linux / android / darwin / windows."""
    if system is None:
        if sys.platform == "android" or "ANDROID_ROOT" in os.environ:
            return "android"
        system = platform.system()
    s = system.lower()
    if s.startswith("win"):
        return "windows"
    if s in ("darwin", "macos"):
        return "darwin"
    return s


def normalize_machine(machine: str) -> str:
    m = (machine or "unknown").lower()
    return _MACHINE_ALIASES.get(m, m)


def platform_key() -> str:
    """Same-platform pairing key, e.g. ``linux-x86_64``, ``windows-x86_64``."""
    return "%s-%s" % (os_family(), normalize_machine(platform.machine()))


def platform_key_of(meta: dict) -> str | None:
    """Platform key recorded in (or derivable from) a result file's meta."""
    if meta.get("platform_key"):
        return meta["platform_key"]
    plat = meta.get("platform") or ""
    fam = None
    for prefix, name in (("Linux", "linux"), ("Windows", "windows"),
                         ("macOS", "darwin"), ("Darwin", "darwin")):
        if plat.startswith(prefix):
            fam = name
            break
    if fam is None:
        return None
    return "%s-%s" % (fam, normalize_machine(meta.get("machine", "unknown")))


def resolve_caps(spec: str | None):
    """Map a ``--caps`` spec to the provided-capability set.

    ``auto`` (default) -> this host's profile; ``all`` -> ``None`` (no
    filtering, run everything); a profile name -> that profile; otherwise a
    comma list of capability names (``cap:`` prefix optional).
    """
    spec = (spec or "auto").strip()
    if spec == "all":
        return None
    if spec == "auto":
        return PROFILES.get(os_family(), frozenset(ALL_CAPS))
    if spec in PROFILES:
        return PROFILES[spec]
    caps = set()
    for item in spec.split(","):
        item = item.strip()
        if not item:
            continue
        cap = item if item.startswith("cap:") else "cap:" + item
        if cap not in ALL_CAPS:
            raise ValueError("unknown capability %r (known: %s)"
                             % (item, ", ".join(ALL_CAPS)))
        caps.add(cap)
    return frozenset(caps)


def missing_caps(case, provided) -> tuple:
    """Capabilities ``case`` requires that ``provided`` lacks (sorted)."""
    if provided is None:
        return ()
    return tuple(sorted(t for t in case.tags
                        if t.startswith("cap:") and t not in provided))


def shell_path(path: str) -> str:
    """Host path in a form that is safe to splice into shell code.

    On Windows a ``C:\\x\\y`` path pasted into ``-c`` text or a script loses
    its backslashes to quote removal (``source C:\\x`` reads ``C:x``);
    every shell under test (rubash, MSYS bash) accepts ``C:/x/y``.
    """
    if os.sep == "\\":
        return path.replace("\\", "/")
    return path


# ---------------------------------------------------------------------------
# Machine quietness probes
# ---------------------------------------------------------------------------

BUILDER_NAMES = ("cargo", "rustc", "cc1", "cc1plus", "cl", "link",
                 "lld-link", "ld", "clang", "gcc", "msbuild")


def loadavg() -> str | None:
    try:
        with open("/proc/loadavg") as f:
            return f.read().strip()
    except OSError:
        pass
    if hasattr(os, "getloadavg"):
        try:
            return " ".join("%.2f" % x for x in os.getloadavg())
        except OSError:
            pass
    return None


def load1() -> float | None:
    la = loadavg()
    if not la:
        return None
    try:
        return float(la.split()[0])
    except ValueError:
        return None


def _win_system_times():
    import ctypes
    from ctypes import wintypes

    idle, kernel, user = (wintypes.FILETIME(), wintypes.FILETIME(),
                          wintypes.FILETIME())
    ok = ctypes.windll.kernel32.GetSystemTimes(
        ctypes.byref(idle), ctypes.byref(kernel), ctypes.byref(user))
    if not ok:
        return None

    def ticks(ft):
        return (ft.dwHighDateTime << 32) | ft.dwLowDateTime

    return ticks(idle), ticks(kernel), ticks(user)


def cpu_busy_pct(sample_s: float = 0.5) -> float | None:
    """Whole-machine CPU utilisation (%) over a short sample window.

    Windows: GetSystemTimes (kernel time includes idle time). Elsewhere:
    /proc/stat deltas when available. ``None`` when unmeasurable.
    """
    if os.name == "nt":
        try:
            a = _win_system_times()
            time.sleep(sample_s)
            b = _win_system_times()
        except Exception:
            return None
        if not a or not b:
            return None
        d_idle = b[0] - a[0]
        d_total = (b[1] - a[1]) + (b[2] - a[2])
        if d_total <= 0:
            return None
        return max(0.0, min(100.0, 100.0 * (1.0 - d_idle / d_total)))

    def stat():
        with open("/proc/stat") as f:
            vals = [int(x) for x in f.readline().split()[1:]]
        idle = vals[3] + (vals[4] if len(vals) > 4 else 0)
        return idle, sum(vals)

    try:
        i0, t0 = stat()
        time.sleep(sample_s)
        i1, t1 = stat()
    except (OSError, ValueError, IndexError):
        return None
    if t1 <= t0:
        return None
    return max(0.0, min(100.0, 100.0 * (1.0 - (i1 - i0) / (t1 - t0))))


def busy_builders() -> dict | None:
    """Count of running compiler/linker processes, by name; None if unknown."""
    names = []
    if os.name == "nt":
        try:
            p = subprocess.run(["tasklist", "/FO", "CSV", "/NH"],
                               stdout=subprocess.PIPE,
                               stderr=subprocess.DEVNULL, timeout=30)
        except Exception:
            return None
        for line in p.stdout.decode("utf-8", "replace").splitlines():
            m = re.match(r'^"([^"]+)"', line)
            if m:
                names.append(m.group(1).lower())
        names = [n[:-4] if n.endswith(".exe") else n for n in names]
    elif os.path.isdir("/proc"):
        for pid in os.listdir("/proc"):
            if not pid.isdigit():
                continue
            try:
                with open("/proc/%s/comm" % pid) as f:
                    names.append(f.read().strip())
            except OSError:
                continue
    else:
        return None
    out = {}
    for n in names:
        if n in BUILDER_NAMES:
            out[n] = out.get(n, 0) + 1
    return out


def quietness(sample_s: float = 0.5) -> dict:
    """Snapshot of machine load for result metadata / sampling gates."""
    snap = {}
    la = loadavg()
    if la is not None:
        snap["loadavg"] = la
    busy = cpu_busy_pct(sample_s)
    if busy is not None:
        snap["cpu_busy_pct"] = round(busy, 1)
    b = busy_builders()
    if b is not None:
        snap["builders"] = b
    return snap


# ---------------------------------------------------------------------------
# Shell-binary identity
# ---------------------------------------------------------------------------

def sha256_file(path: str) -> str | None:
    try:
        h = hashlib.sha256()
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        return h.hexdigest()
    except OSError:
        return None


def _host_path_from_shell(p: str) -> str:
    """``/c/x/y`` (MSYS spelling) -> ``c:/x/y`` on Windows; else as-is."""
    if os.name == "nt":
        m = re.match(r"^/([A-Za-z])(/.*)?$", p)
        if m:
            return "%s:%s" % (m.group(1), m.group(2) or "/")
    return p


def shell_identity(shell: str, env: dict | None = None) -> dict:
    """What binary is really under test.

    A version banner is not an identity: on Windows rubash and niu answer
    ``--version`` with a GNU-bash-shaped banner (MSYS persona), and a
    ``bash.exe`` face may be a hardlink to niu or a launcher forwarding to
    it. So record the file's sha256/size, the full banner, any ``build:``
    line, and the shell's own ``$BASH`` (resolved and hashed when it names
    a host file) -- gap tables refuse to pair two runs whose identities
    overlap.
    """
    info = {"shell_sha256": sha256_file(shell)}
    try:
        info["shell_size"] = os.path.getsize(shell)
    except OSError:
        pass
    try:
        p = subprocess.run([shell, "--version"], stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                           timeout=15, env=env)
        lines = [l.rstrip() for l in
                 p.stdout.decode("utf-8", "replace").splitlines() if l.strip()]
        info["shell_version_full"] = lines[:12]
        for l in lines:
            s = l.strip()
            if s.startswith("build:") or s.startswith("rubash "):
                info["shell_build"] = s
                break
    except Exception as e:  # identity probes never abort a run
        info["shell_version_full"] = ["unknown (%s)" % e]
    try:
        p = subprocess.run([shell, "-c", 'printf "%s" "$BASH"'],
                           stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                           stdin=subprocess.DEVNULL, timeout=15, env=env)
        selfp = p.stdout.decode("utf-8", "replace").strip()
        if selfp:
            info["shell_self"] = selfp
            hostp = _host_path_from_shell(selfp)
            if os.path.isfile(hostp) and \
                    os.path.normcase(os.path.abspath(hostp)) != \
                    os.path.normcase(os.path.abspath(shell)):
                info["shell_self_sha256"] = sha256_file(hostp)
    except Exception:
        pass
    return info


def identity_hashes(meta: dict) -> set:
    return {h for h in (meta.get("shell_sha256"),
                        meta.get("shell_self_sha256")) if h}


def pairing_problems(a: dict, b: dict, same_shell_expected: bool = False):
    """Return (errors, warnings) for pairing two result metas.

    errors: the iron rule of DESIGN 7.1 -- ratios/deltas are same-platform
    only. warnings: for a gap pairing (subject vs reference), the two sides
    resolving to the same executable (a renamed/hardlinked/forwarded copy).
    """
    errors, warnings = [], []
    ka, kb = platform_key_of(a), platform_key_of(b)
    if ka and kb and ka != kb:
        errors.append("cross-platform pairing: %s vs %s (DESIGN 7.1: ratios "
                      "and baselines are same-platform only)" % (ka, kb))
    elif not ka or not kb:
        warnings.append("platform of one side is unknown (%s vs %s); "
                        "same-platform pairing not verified" % (ka, kb))
    if not same_shell_expected:
        common = identity_hashes(a) & identity_hashes(b)
        if common:
            warnings.append(
                "subject and reference resolve to the SAME executable "
                "(sha256 %s...): this is not a cross-shell comparison"
                % sorted(common)[0][:16])
    return errors, warnings
