# A-table case: array_iterate_10000 [RECONSTRUCTED 2026-12-02]
# Iterate "${a[@]}" with a colon body. Setup fills via word-split (fast);
# Oct-25 rubash user 0.1107s ~= 11.1us per element over the whole script.
a=($(seq 0 9999))
for x in "${a[@]}"; do
  :
done
echo "array_iterate_10000 n=${#a[@]}"
