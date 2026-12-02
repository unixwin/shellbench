# A-table case: startup_echo [RECONSTRUCTED 2026-12-02]
# Shell startup + echo. The runner measures this specially: repeated
# fresh `shell -c 'echo startup'` invocations, median wall per
# invocation (Oct-25: rubash 0.0036s vs GNU 0.0026s).
# This file exists for inventory uniformity; run.py does not execute
# it as a script.
echo startup
