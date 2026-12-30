# Build-script shape: configure checks, staleness test,
# parallel "compile" jobs with a bounded pool, "link", rebuild, install, clean.
set -e
mkdir -p s/src s/obj
for ((i = 0; i < 24; i++)); do
    printf 'unit %d\ndep %d\n' "$i" $((i % 3)) >"s/src/u$i.c"
done
have() { command -v "$1" >/dev/null 2>&1; }
for tool in sed sort cksum no_such_tool_cov; do
    if have "$tool"; then echo "checking for $tool... yes"; else echo "checking for $tool... no"; fi
done >s/config.log
log() { printf '[%s] %s\n' "$1" "$2" >>s/build.log; }
compile() {
    local src=$1 obj=s/obj/${1##*/}
    obj=${obj%.c}.o
    sed -e 's/unit/UNIT/' "$src" >"$obj.tmp" && mv "$obj.tmp" "$obj"
}
build() {
    local src obj jobs=0 built=0
    for src in s/src/*.c; do
        obj=s/obj/${src##*/}
        obj=${obj%.c}.o
        [[ -e $obj && ! $src -nt $obj ]] && continue
        if ((jobs >= 4)); then wait -n; jobs=$((jobs - 1)); fi
        compile "$src" &
        jobs=$((jobs + 1)) built=$((built + 1))
    done
    while ((jobs > 0)); do wait -n; jobs=$((jobs - 1)); done
    log build "$built units"
    cat s/obj/*.o | sort >s/app
}
build
build
rm s/obj/u3.o s/obj/u17.o
build
(
    export DESTDIR=s/root PREFIX=/usr
    mkdir -p "$DESTDIR$PREFIX/bin"
    cp s/app "$DESTDIR$PREFIX/bin/app"
    chmod 755 "$DESTDIR$PREFIX/bin/app"
)
if ! (exit 3); then log test 'expected failure seen'; fi
cat s/config.log s/build.log
cksum <s/root/usr/bin/app
rm -rf s
