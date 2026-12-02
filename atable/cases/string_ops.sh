# A-table case: string_ops [RECONSTRUCTED 2026-12-02]
# Mixed string-operation loop: prefix/suffix removal, substitution,
# case conversion, substring, length — 20000 iterations.
# Oct-25: rubash user 0.3012s (~15us/iter for the bundle), ratio ~1x.
s="alpha_beta-gamma.delta epsilon zeta"
t=0
a="" b="" c="" d="" e=""
for ((i = 0; i < 20000; i++)); do
  a=${s#*_}
  b=${s%%.*}
  c=${s/_/-/}
  d=${s^^}
  e=${s:3:8}
  t=$((t + ${#s}))
done
echo "string_ops a=$a b=$b c=$c e=$e t=$t"
