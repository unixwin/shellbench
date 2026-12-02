# A-table case: func_20k [RECONSTRUCTED 2026-12-02]
# Function-call floor: 20000 calls of a colon-bodied function.
# Unit-cost cross-check: Oct-25 rubash user 0.3147s / 15.7us per call
# ~= 20000; GNU 0.1087 / 5.4us ~= 20000.
f() { :; }
for ((i = 0; i < 20000; i++)); do
  f
done
echo "func_20k done"
