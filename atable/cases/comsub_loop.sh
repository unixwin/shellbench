# A-table case: comsub_loop [RECONSTRUCTED 2026-12-02]
# Command-substitution loop, 1000 iterations of a builtin comsub.
# Oct-25: rubash wall 0.0511 vs GNU 0.6851 (0.07x) — the zero-fork
# in-process comsub structural win.
x=""
for ((i = 0; i < 1000; i++)); do
  x=$(echo comsub)
done
echo "comsub_loop x=$x"
