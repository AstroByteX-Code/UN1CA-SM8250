#!/bin/bash
# Rebuilds the HDR V4 shim that adapt.py puts into SamsungCamera.apk. Needs an Android NDK (r27 was used):
#   NDK=/path/to/android-ndk ./build.sh
set -eu
cd "$(dirname "$0")"
NDK="${NDK:-$HOME/tools/android-ndk-r27c}"
TOOLS="$NDK/toolchains/llvm/prebuilt/linux-x86_64/bin"
NAME="libhigh_dynamic_range.arcsoft.so"
OUT="../lib/arm64-v8a/$NAME"
mkdir -p "$(dirname "$OUT")"
"$TOOLS/aarch64-linux-android33-clang" -shared -fPIC -O2 -Wall -Wextra -Werror \
    -fvisibility=hidden -fno-ident -ffile-prefix-map="$PWD=." \
    -Wl,-soname,"$NAME" -Wl,-z,max-page-size=16384 -Wl,-z,now -Wl,--hash-style=gnu \
    -Wl,--build-id=none -Wl,--no-undefined -Wl,-s \
    -o "$OUT" hdr_v4_shim.c -llog -ldl
"$TOOLS/llvm-readelf" -d "$OUT" | grep -E "NEEDED|SONAME"
"$TOOLS/llvm-nm" -D --defined-only "$OUT"
sha256sum "$OUT"
