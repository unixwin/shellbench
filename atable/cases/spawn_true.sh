# A-table case: spawn_true [RECONSTRUCTED 2026-12-02]
# External spawn floor: 300 x /bin/true. Unit-cost cross-check:
# Oct-25 rubash user 0.1328s / 442.8us per spawn = 300;
# GNU 0.1034 / 344.7us = 300.
for ((i = 0; i < 300; i++)); do
  /bin/true
done
echo "spawn_true done"
