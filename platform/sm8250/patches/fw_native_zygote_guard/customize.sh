SKIPUNZIP=1

LOG_STEP_IN "- Native app zygote: give up on a dead child after 12 s, close failed sockets (framework.jar)"
# MEASURED (r16, 10-10, ops/oneui9_probe/wdt_20261010/RCA.md): Chrome's first run bound a native-only
# isolated service, zygote_next's child aborted (kernel cap gap, fixed by kernel 0031), and
# ZygoteProcess.waitForConnectionToZygote(addr, isNative=true) retried the dead socket 12001 x 5 ms on
# ActivityManager:procStart - twice, with AppZygote's retry - until the watchdog restarted system_server.
# FD 1265 -> 1824 meanwhile: a failed LocalSocket was never closed.
#
# The patch was derived on the r16 decode of the S918B framework.jar and assembled with apktool's smali
# (api 29 and 35) before it came here (ops/oneui9_probe/zygote_guard/). The native bound is 0x898 (2201
# tries, ~12 s); every other caller keeps 0x2ee0. APPLY_PATCH only logs a SKIP, so git apply is called
# directly and a failure stops the build - the soft reboot must not ship again silently.
_P="$MODPATH/0001-Give-up-on-a-dead-native-app-zygote-after-12s.patch"
_REL="smali_classes3/android/os/ZygoteProcess.smali"
DECODE_APK "system" "system/framework/framework.jar"
_D="$APKTOOL_DIR/system/framework/framework.jar"
[ -f "$_D/$_REL" ] || ABORT "[$TARGET_CODENAME] native zygote guard: $_REL is not in the decoded framework.jar - the dex split moved, re-derive"
LC_ALL=C git apply --check --directory="$_D" --unsafe-paths "$_P" 2>/dev/null \
    || ABORT "[$TARGET_CODENAME] native zygote guard does not apply to waitForConnectionToZygote - the donor changed, re-derive"
LC_ALL=C git apply --directory="$_D" --unsafe-paths "$_P" \
    || ABORT "[$TARGET_CODENAME] native zygote guard: git apply failed after a clean --check"

# Read back: inside waitForConnectionToZygote(LocalSocketAddress;Z) the native bound, the stock bound and
# the close must all be there, in that order.
_G="$(awk '/^\.method .* waitForConnectionToZygote\(Landroid\/net\/LocalSocketAddress;Z\)V/,/^\.end method/' "$_D/$_REL" \
     | grep -oE 'const/16 v0, 0x2ee0|const/16 v0, 0x898|IoUtils;->closeQuietly' | tr '\n' ' ')"
[ "$_G" = "const/16 v0, 0x2ee0 const/16 v0, 0x898 IoUtils;->closeQuietly " ] \
    || ABORT "[$TARGET_CODENAME] native zygote guard: the method does not read back as patched: ${_G:-nothing}"
LOG "- waitForConnectionToZygote: native bound 0x898 (~12 s), failed sockets closed"
unset _P _REL _D _G
LOG_STEP_OUT
