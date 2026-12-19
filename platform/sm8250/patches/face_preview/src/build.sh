#!/bin/bash
# Rebuilds ../smali from FacePreview.java. Not part of the ROM build, which copies the smali files.
# Needs: javac (JDK 17), android.jar of API 37, d8 of the Android build tools, apktool.jar (for baksmali).
#   ANDROID_JAR=.../android.jar D8=.../d8 APKTOOL_JAR=.../apktool.jar ./build.sh
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
javac --release 17 -nowarn -cp "$ANDROID_JAR" -d "$TMP/classes" "$HERE/FacePreview.java" 2>/dev/null || \
    javac -source 17 -target 17 -nowarn -cp "$ANDROID_JAR" -d "$TMP/classes" "$HERE/FacePreview.java"
"$D8" --release --min-api 34 --lib "$ANDROID_JAR" --output "$TMP" $(find "$TMP/classes" -name "*.class")
java -cp "$APKTOOL_JAR" com.android.tools.smali.baksmali.Main d --sequential-labels -o "$TMP/smali" "$TMP/classes.dex"
rm -rf "$HERE/../smali"
cp -r "$TMP/smali" "$HERE/../smali"
find "$HERE/../smali" -name "*.smali" | sed "s|$HERE/../||"
