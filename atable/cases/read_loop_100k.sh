# A-table case: read_loop_100k [RECONSTRUCTED 2026-12-02]
# Read loop over 100000 lines. Oct-25 signature: wall >> user on both
# shells (rubash 2.681/1.180, GNU 0.8571/0.4074) — producer/pipe-bound
# shape, so the producer is the external `seq` (identical cost for both
# shells; the ratio isolates the read loop). The loop runs in the
# current shell via process substitution so the counter survives.
c=0
while IFS= read -r line; do
  ((c++))
done < <(seq 100000)
echo "read_loop_100k c=$c"
