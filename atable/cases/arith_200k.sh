# A-table case: arith_200k [RECONSTRUCTED 2026-12-02]
# C-for arithmetic loop, 200000 iterations. Unit-cost cross-check: Oct-25
# rubash user 2.071s / 10.3us per arith iteration ~= 201000.
s=0
for ((i = 0; i < 200000; i++)); do
  ((s += i))
done
echo "arith_200k s=$s"
