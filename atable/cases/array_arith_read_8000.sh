# A-table case: array_arith_read_8000 [RECONSTRUCTED 2026-12-02]
# The famous $((a[i])) direct-read shape (Oct-25 user ratio 10.98x, the
# shape gap closed by PR #1615 to 2.99x by 2026-10-28). Setup fills via
# word-split (fast) so the timed mass is the arithmetic-context read loop.
a=($(seq 0 7999))
s=0
for ((i = 0; i < 8000; i++)); do
  ((s += a[i]))
done
echo "array_arith_read_8000 s=$s"
