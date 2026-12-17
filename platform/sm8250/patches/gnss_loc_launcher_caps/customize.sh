SKIPUNZIP=1

# I-210 (12-01). MEASURED on a tester's z3q beta7 report (boot_logcat.txt):
#   :5732 1692 E LocSvc_launcher: Could not set groups. errno:1, Operation not permitted   (xtra-daemon)
#   :5957 1692 W LocSvc_LocIpc: send:66] failed reason: Permission denied                   (socket_hal, system 0620)
#   logcat_main: every 5 min "On Req XTRA data ... isCon:0 isNonMetered:0 isGpsEnabled:0" -> "XTRA download result status:4"
# izat.conf gives xtra-daemon "inet gps system"; loc_launcher (user gps) needs CAP_SETUID/CAP_SETGID to hand them
# out and the stock init.qcom.rc never grants them - G981N/G986N/G988N/G781N/N981N/N986N/F916N/F707N all the same,
# while the S948N One UI 9 vendor's loc-launcher.rc has "capabilities SETUID SETGID". The vendor policy already
# allows vendor_location setuid/setgid (vendor_sepolicy.cil), so only the rc line is missing. lowi-server, the other
# child, gets its izat.conf groups too.
LOG_STEP_IN "- GNSS: loc_launcher gets SETUID/SETGID so xtra-daemon joins inet and system (I-210)"
_RC="$WORK_DIR/vendor/etc/init/hw/init.qcom.rc"
_BLK="$(awk '/^service loc_launcher /{on=1} on&&/^[[:space:]]*$/{exit} on' "$_RC" 2>/dev/null)"
if [ -z "$_BLK" ]; then
    LOG "- Skipped: no loc_launcher service in /vendor/etc/init/hw/init.qcom.rc"
elif grep -q 'capabilities' <<< "$_BLK"; then
    LOG "- Skipped: loc_launcher already has capabilities"
else
    # right after the service line, inside its block
    sed -i '/^service loc_launcher /a\    capabilities SETUID SETGID' "$_RC" || ABORT "[$TARGET_CODENAME] init.qcom.rc edit failed"
    _N="$(awk '/^service loc_launcher /{on=1} on&&/^[[:space:]]*$/{exit} on' "$_RC" | grep -c '^    capabilities SETUID SETGID$')"
    [ "$_N" = 1 ] || ABORT "[$TARGET_CODENAME] loc_launcher block has $_N capabilities lines after the edit, want 1"
fi
unset _RC _BLK _N
LOG_STEP_OUT
