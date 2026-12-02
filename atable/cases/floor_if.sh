# A-table case: floor_if [RECONSTRUCTED 2026-12-02]
# if-statement floor: 5000 iterations of `if true; then :; fi`.
# Unit-cost cross-check: Oct-25 rubash user 0.0719s / 14.4us per if
# ~= 5000; GNU 0.0181 / 3.6us ~= 5000.
for ((i = 0; i < 5000; i++)); do
  if true; then
    :
  fi
done
echo "floor_if done"
