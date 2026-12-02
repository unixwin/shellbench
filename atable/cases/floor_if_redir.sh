# A-table case: floor_if_redir [RECONSTRUCTED 2026-12-02]
# if + redirection composite floor: 2000 iterations. Unit-cost
# cross-check: Oct-25 rubash user 0.1027s / 51.3us per composite
# ~= 2000; the baseline doc attributes the cost to dispatch tax x3
# commands per iteration, not redirection bookkeeping.
for ((i = 0; i < 2000; i++)); do
  if true; then
    : >/dev/null
  fi
done
echo "floor_if_redir done"
