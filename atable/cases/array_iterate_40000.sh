# A-table case: array_iterate_40000 [RECONSTRUCTED 2026-12-02]
# Iterate "${a[@]}" with a colon body. Oct-25 rubash user 0.4557s
# ~= 11.4us per element (strictly linear vs the 10000/20000 sizes).
a=($(seq 0 39999))
for x in "${a[@]}"; do
  :
done
echo "array_iterate_40000 n=${#a[@]}"
