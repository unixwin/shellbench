# A-table case: declare_p_dump [RECONSTRUCTED 2026-12-02, LOW CONFIDENCE]
# Original form unrecoverable; Oct-25 signature: rubash wall 0.5157 /
# user 0.2492 (wall >> user). Reconstructed as: define 2000 variables,
# then dump `declare -p` 10 times to /dev/null.
for ((i = 0; i < 2000; i++)); do
  declare "dv$i=value$i"
done
for ((j = 0; j < 10; j++)); do
  declare -p >/dev/null
done
echo "declare_p_dump done"
