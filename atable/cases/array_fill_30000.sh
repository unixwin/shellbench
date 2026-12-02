# A-table case: array_fill_30000 [RECONSTRUCTED 2026-12-02]
# Indexed element writes a[i]=$i in a C-for loop, 30000 elements.
# Oct-25 rubash user 0.4061s ~= 13.5us per element write.
a=()
for ((i = 0; i < 30000; i++)); do
  a[i]=$i
done
echo "array_fill_30000 n=${#a[@]} last=${a[29999]}"
