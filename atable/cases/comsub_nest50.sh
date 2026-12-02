# A-table case: comsub_nest50 [RECONSTRUCTED 2026-12-02]
# Command substitution nested 50 deep, single evaluation, UNQUOTED form.
# Oct-25: rubash wall 0.0646 vs GNU wall 0.0440.
# Form note: the double-quoted nesting form ("$(echo "...")") was
# rejected during reconstruction — on shipped rubash 1.5.3 it blows up
# exponentially (~x2/level; depth 20 does not finish in 20s), which is
# irreconcilable with the surviving Oct-25 numbers; the unquoted form
# matches them (GNU 0.053s on the rebuild host). The quoted-form blowup
# is recorded as a side finding in the rebuild dossier.
x=$(echo $(echo $(echo $(echo $(echo $(echo $(echo $(echo $(echo $(echo $(echo $(echo $(echo $(echo $(echo $(echo $(echo $(echo $(echo $(echo $(echo $(echo $(echo $(echo $(echo $(echo $(echo $(echo $(echo $(echo $(echo $(echo $(echo $(echo $(echo $(echo $(echo $(echo $(echo $(echo $(echo $(echo $(echo $(echo $(echo $(echo $(echo $(echo $(echo $(echo core))))))))))))))))))))))))))))))))))))))))))))))))))
echo "comsub_nest50 x=$x"
