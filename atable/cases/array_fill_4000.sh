# A-table case: array_fill_4000 [RECONSTRUCTED 2026-12-02]
# Indexed element writes a[i]=$i in a C-for loop, 4000 elements.
# Oct-25 rubash user 0.0552s ~= 13.8us per element write.
a=()
for ((i = 0; i < 4000; i++)); do
  a[i]=$i
done
echo "array_fill_4000 n=${#a[@]} last=${a[3999]}"
