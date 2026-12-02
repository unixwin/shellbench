# A-table case: array_iterate_20000 [RECONSTRUCTED 2026-12-02]
# Iterate "${a[@]}" with a colon body. Oct-25 rubash user 0.2248s
# ~= 11.2us per element (strictly linear vs the 10000/40000 sizes).
a=($(seq 0 19999))
for x in "${a[@]}"; do
  :
done
echo "array_iterate_20000 n=${#a[@]}"
