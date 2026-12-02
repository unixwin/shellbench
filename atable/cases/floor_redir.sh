# A-table case: floor_redir [RECONSTRUCTED 2026-12-02]
# Redirection floor: 5000 iterations of `: >/dev/null`.
# Unit-cost cross-check: Oct-25 rubash user 0.0646s / 12.9us
# ~= 5000; GNU 0.0218 / 4.4us ~= 5000.
for ((i = 0; i < 5000; i++)); do
  : >/dev/null
done
echo "floor_redir done"
