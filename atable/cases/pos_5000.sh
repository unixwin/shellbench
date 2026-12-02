# A-table case: pos_5000 [RECONSTRUCTED 2026-12-02, LOW CONFIDENCE]
# Original form unrecoverable; Oct-25 signature: rubash user 0.0087s
# over a 5000-count positional-parameter workload (~1.7us/op).
# Reconstructed as: set 5000 positional parameters, shift through them.
set -- $(seq 1 5000)
n=0
while (( $# > 0 )); do
  shift
  ((n++))
done
echo "pos_5000 n=$n"
