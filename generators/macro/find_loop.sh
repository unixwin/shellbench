# Find-and-process: walk a tree, act per file on type,
# with NUL-safe names. Builds its own tree of 120 files.
mkdir -p s
for d in a 'b c' d/e; do
    mkdir -p "s/tree/$d"
    for ((i = 0; i < 40; i++)); do
        case $((i % 4)) in
            0) printf 'key=%d\n' "$i" >"s/tree/$d/f$i.conf" ;;
            1) printf 'line %d\nTODO fix\n' "$i" >"s/tree/$d/n $i.txt" ;;
            2) : >"s/tree/$d/empty$i.tmp" ;;
            3) printf '#!/bin/sh\nexit 0\n' >"s/tree/$d/r$i.sh" ;;
        esac
    done
done
n=0 todo=0 moved=0
declare -A ext
while IFS= read -r -d '' f; do
    n=$((n + 1))
    base=${f##*/}
    e=${base##*.}
    ext[$e]=$((${ext[$e]:-0} + 1))
    if [[ ! -s $f ]]; then
        rm -- "$f"
        continue
    fi
    case $e in
        txt) grep -q TODO "$f" && todo=$((todo + 1)) ;;
        sh) chmod +x "$f" ;;
        conf) IFS== read -r _ v <"$f"; ((v % 8 == 0)) && { mv "$f" "${f%.conf}.ini"; moved=$((moved + 1)); } ;;
    esac
done < <(find s/tree -type f -print0 | sort -z)
echo "files=$n todo=$todo moved=$moved"
for e in conf sh tmp txt; do echo "$e=${ext[$e]}"; done
find s/tree -type f -name '*.sh' -exec sh -c 'for f; do "$f" || exit 1; done; echo ran $#' sh {} +
find s/tree -type f | sort | cksum
rm -rf s
