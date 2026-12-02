# A-table case: startup_colon [RECONSTRUCTED 2026-12-02]
# Shell startup + colon. The runner measures this specially: repeated
# fresh `shell -c ':'` invocations, median wall per invocation
# (Oct-25: rubash 0.0036s vs GNU 0.0026s; cf. PERF-BASELINE section 1).
# This file exists for inventory uniformity; run.py does not execute
# it as a script.
:
