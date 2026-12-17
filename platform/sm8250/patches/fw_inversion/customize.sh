SKIPUNZIP=1

# Platform-wide since 11-17 (was target/y2q): the X810 FZK2 framework.jar/services.jar, decoded --no-debug-info as
# DECODE_APK does, takes this patch unchanged (git apply --check, 11-17).
# I-07 began on the T970, so the tablets need it as much as y2q.
# An 8.5 donor keeps the settings mod's 9008-oneui85.
_OU="$(GET_PROP "system" "ro.build.version.oneui" 2>/dev/null)"
case "$_OU" in
    ''|*[!0-9]*) ABORT "[$TARGET_CODENAME] cannot read the donor One UI version (got \"$_OU\")" ;;
esac
if [ "$_OU" -lt 90000 ]; then
    LOG "- 9008 for One UI 9: not a One UI 9 donor, the settings mod's 9008-oneui85 applies"
    return 0
fi

LOG_STEP_IN "- Colour inversion: route it to mDNIe negative instead of the DPU matrix (I-07, 9008 for One UI 9)"
# WHY (ops/issues/I-07.md, ops/oneui9_probe/r10_sweep_20261004.txt "Colour inversion on y2q"): on the
# kona A13 SDM stack the DPU PCC matrix drops the translation term, so MATRIX_INVERT_COLOR becomes a
# black screen; the T970 was fixed by routing inversion to SemMdnieManager.setmDNIeNegative (8-bar photo,
# 09-06). y2q's vendor libsdm-color.so is byte-identical to the T970's (md5 0b5480098e60...), and the r10
# kernel log shows the mDNIe accessibility node in use, but settings-mod 9008-oneui85 SKIPped
# (y2q_build.log:2154): One UI 9 tests `getIntForUser(...) == 1` where 8.5 tested a boolean.
# NOT MEASURED on y2q yet: the black screen itself. Routing to hardware mDNIe negative is what stock
# Samsung firmware does on this panel, so the route is safe either way; the device check is in
# ops/oneui9_probe/r11_fix_framework_ports.md.
#
# ColorDisplayService is a donor class and the helper is self-contained. This runs before the settings mod; the oneui85 copy there then fails as a
# whole (its hunk 1 expects .locals 4) and changes nothing. APPLY_PATCH only logs a SKIP, so git apply is
# called directly and a failure stops the build.
_P="$MODPATH/9008-Route-color-inversion-to-mDNIe-oneui9.patch"
_REL="smali/com/android/server/display/color/ColorDisplayService.smali"
DECODE_APK "system" "system/framework/services.jar"
_D="$APKTOOL_DIR/system/framework/services.jar"
[ -f "$_D/$_REL" ] || ABORT "[$TARGET_CODENAME] inversion: $_REL is not in the decoded services.jar - the dex split moved, re-derive"
LC_ALL=C git apply --check --directory="$_D" --unsafe-paths "$_P" 2>/dev/null \
    || ABORT "[$TARGET_CODENAME] inversion: 9008-oneui9 does not apply to ColorDisplayService - the donor changed, re-derive"
LC_ALL=C git apply --directory="$_D" --unsafe-paths "$_P" \
    || ABORT "[$TARGET_CODENAME] inversion: git apply failed after a clean --check"

# Read the body back: the matrix is null unless the mDNIe node is missing, and mDNIe follows the flag.
_BODY="$(awk '/^\.method public final onAccessibilityInversionChanged\(\)V/,/^\.end method/' "$_D/$_REL")"
grep -qx '    .locals 5' <<< "$_BODY" \
    && grep -qF 'invoke-static {v4, v2}, Lcom/android/server/display/color/ColorDisplayService;->minsosSetMdnieNegative(Landroid/content/Context;Z)V' <<< "$_BODY" \
    && grep -qF 'const-string v3, "/sys/class/mdnie/mdnie/accessibility"' <<< "$_BODY" \
    && [ "$(grep -c 'MATRIX_INVERT_COLOR' <<< "$_BODY")" = 1 ] \
    && ! grep -q 'goto :goto_0' <<< "$_BODY" \
    || ABORT "[$TARGET_CODENAME] inversion: onAccessibilityInversionChanged() was not rewritten: $(tr '\n' ' ' <<< "$_BODY")"
[ "$(grep -c '^\.method public static minsosSetMdnieNegative(Landroid/content/Context;Z)V' "$_D/$_REL")" = 1 ] \
    || ABORT "[$TARGET_CODENAME] inversion: minsosSetMdnieNegative is not defined exactly once"
LOG "- ColorDisplayService inverts through SemMdnieManager.setmDNIeNegative (DPU matrix only without the mDNIe node)"
unset _P _REL _D _BODY
LOG_STEP_OUT
