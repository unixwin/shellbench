# Config parsing: INI file to assoc array, defaults,
# validation, interpolation, re-emission. Almost entirely in-process.
# Input: app.ini.
mkdir -p s
declare -A cfg
section=global bad=0
trim() { local v=$1; v=${v#"${v%%[![:space:]]*}"}; REPLY=${v%"${v##*[![:space:]]}"}; }
while IFS= read -r line || [[ -n $line ]]; do
    line=${line%%#*}
    trim "$line"; line=$REPLY
    [[ -z $line ]] && continue
    if [[ $line =~ ^\[([A-Za-z0-9_.-]+)\]$ ]]; then
        section=${BASH_REMATCH[1]}
    elif [[ $line == *=* ]]; then
        trim "${line%%=*}"; k=$REPLY
        trim "${line#*=}"; v=$REPLY
        v=${v//'${section}'/$section}
        cfg[$section.$k]=$v
    else
        bad=$((bad + 1))
        printf 'bad line: %s\n' "$line" >&2
    fi
done <app.ini 2>s/warnings
for k in global.port global.host; do : "${cfg[$k]:=default}"; done
on=0
for k in "${!cfg[@]}"; do
    case ${cfg[$k]} in yes | true | on) on=$((on + 1)) ;; esac
done
mapfile -t keys < <(printf '%s\n' "${!cfg[@]}" | sort)
for k in "${keys[@]}"; do printf '%s=%q\n' "$k" "${cfg[$k]}"; done >s/flat
echo "keys=${#cfg[@]} on=$on bad=$bad host=${cfg[global.host]}"
wc -l <s/warnings
cksum <s/flat
rm -rf s
