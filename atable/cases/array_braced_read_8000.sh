# A-table case: array_braced_read_8000 [RECONSTRUCTED 2026-12-02]
# Same array as array_arith_read_8000, read via braced expansion ${a[i]}.
a=($(seq 0 7999))
s=0
for ((i = 0; i < 8000; i++)); do
  ((s += ${a[i]}))
done
echo "array_braced_read_8000 s=$s"
