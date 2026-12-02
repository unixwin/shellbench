# A-table case: assoc_fill_100k [RECONSTRUCTED 2026-12-02]
# Associative array inserts m[k$i]=$i, 100000 entries.
# Oct-25 rubash user 1.373s ~= 13.7us per insert; GNU 3.5us.
declare -A m
for ((i = 0; i < 100000; i++)); do
  m["k$i"]=$i
done
echo "assoc_fill_100k n=${#m[@]} last=${m[k99999]}"
