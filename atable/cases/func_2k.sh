# A-table case: func_2k [RECONSTRUCTED 2026-12-02]
# Function-call floor: 2000 calls of a colon-bodied function.
# Unit-cost cross-check: Oct-25 rubash user 0.0315s / 15.7us per call
# ~= 2000; GNU 0.0111 / 5.4us ~= 2000.
f() { :; }
for ((i = 0; i < 2000; i++)); do
  f
done
echo "func_2k done"
