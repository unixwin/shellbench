# Log processing: access.log -> per-status, per-path and
# slow-request reports. Input: access.log (space-separated, 9 columns).
set -o pipefail
mkdir -p s
grep -v ' /health ' access.log | tee s/clean.log | cut -d' ' -f6 | sort | uniq -c | sort -k1,1rn -k2 >s/status.txt
awk '$7 > 900 { print $5, $7 }' s/clean.log | sort -k2,2rn -k1,1 | head -n 20 >s/slow.txt
declare -A hits bytes
errors=0
while read -r ip user day time path status ms size _; do
    [[ $path == /static/* ]] && continue
    key=${path%%\?*}
    hits[$key]=$((${hits[$key]:-0} + 1))
    bytes[$key]=$((${bytes[$key]:-0} + size))
    case $status in
        5??) errors=$((errors + 1)); printf '%s %s %s\n' "$day" "$time" "$path" >&3 ;;
    esac
done <s/clean.log 3>s/errors.txt
for key in "${!hits[@]}"; do
    printf '%s\t%d\t%d\n' "$key" "${hits[$key]}" "${bytes[$key]}"
done | sort >s/paths.tsv
echo "requests=$(wc -l <s/clean.log) errors=$errors paths=${#hits[@]}"
cat s/status.txt
head -n 3 s/slow.txt
cksum s/paths.tsv s/errors.txt
rm -rf s
