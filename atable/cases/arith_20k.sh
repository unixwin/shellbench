# A-table case: arith_20k [RECONSTRUCTED 2026-12-02]
# C-for arithmetic loop, 20000 iterations. Unit-cost cross-check: Oct-25
# rubash user 0.2052s / 10.3us per arith iteration ~= 20000.
s=0
for ((i = 0; i < 20000; i++)); do
  ((s += i))
done
echo "arith_20k s=$s"
