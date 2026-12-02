# A-table case: big_scalar [RECONSTRUCTED 2026-12-02, LOW CONFIDENCE]
# Original form unrecoverable; Oct-25 signature: rubash wall 0.3983 /
# user 0.2662 vs GNU wall 0.2534 / user 0.0518 (wall >> user on both
# sides, allocator/copy-shaped). Reconstructed as: build a ~512KB scalar
# by repeated concatenation, then length + substring reads.
chunk="0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"
s=""
for ((i = 0; i < 2000; i++)); do
  s+="$chunk"
done
echo "big_scalar len=${#s} mid=${s:1000:16} tail=${s: -16}"
