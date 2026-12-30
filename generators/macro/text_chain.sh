# Text-transform chain: external filters, then a builtin
# rewriting pass, then a here-document report. Input: words.txt.
mkdir -p s
tr 'a-z' 'A-Z' <words.txt | sed -e 's/ALPHA/first/g' -e 's/  */ /g' | sort | uniq -c | sort -k1,1rn -k2 >s/freq.txt
mapfile -t rows <s/freq.txt
total=0
out=()
for row in "${rows[@]}"; do
    read -r count rest <<<"$row"
    total=$((total + count))
    words=($rest)
    out+=("${words[0],,}:${#words[@]}:${rest//[AEIOU]/_}")
done
printf '%s\n' "${out[@]}" | rev | rev >s/out.txt
title='Word report'
cat <<END | fold -w 60 >s/report.txt
${title^^}
lines: ${#rows[@]}
total: $total
$(head -n 5 s/out.txt)
END
diff <(cut -d: -f1 s/out.txt | sort -u) <(printf '%s\n' "${out[@]%%:*}" | sort -u) && echo consistent
cat s/report.txt
cksum <s/out.txt
rm -rf s
