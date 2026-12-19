#!/usr/bin/env bash
# Build the GNU 2.44 cross-disassembler from a local source archive.
# Usage: bash tools/build_blackfin_objdump.sh binutils-2.44.tar.xz /absolute/build-root
set -euo pipefail
archive=$(realpath "$1")
root=$(realpath -m "$2")
mkdir -p "$root/src" "$root/build"
tar -xJf "$archive" -C "$root/src"
cd "$root/build"
"$root/src/binutils-2.44/configure" --target=bfin-elf --disable-nls --disable-werror --disable-gdb --disable-sim --disable-gas --disable-ld --disable-gprof --disable-gprofng --disable-gold --without-zstd --disable-debuginfod --disable-shared
make -j"${JOBS:-4}" MAKEINFO=true all-binutils
./binutils/objdump --version
./binutils/objdump -i
