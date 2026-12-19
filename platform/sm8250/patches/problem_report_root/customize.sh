# shellcheck shell=bash disable=SC2034
# MinsOS b7c793d8, adapted to the UN1CA platform module loader.
# Problem report root helper: the kernel log, /data/adb and its modules, the system/vendor mount lines and
# Android/data|obb|media ownership for Create problem report, plus this boot's and the previous boot's
# first ten minutes of logcat and kernel log. Why in full: files/system/bin/minsos_reportlog.
# Settings' half is io/mesalabs/unica/reports/BugReport (platform/sm8250/mods/settings).
SKIPUNZIP=1

LOG_STEP_IN "- Problem report root helper (minsos_reportlog)"
ADD_TO_WORK_DIR "$MODPATH/files" "system" "bin/minsos_reportlog" 0 0 755 "u:object_r:system_file:s0"
ADD_TO_WORK_DIR "$MODPATH/files" "system" "etc/init/minsos_reportlog.rc" 0 0 644 "u:object_r:system_file:s0"
EVAL "chmod 755 \"$WORK_DIR/system/system/bin/minsos_reportlog\""
for _F in system/bin/minsos_reportlog system/etc/init/minsos_reportlog.rc; do
    [ -f "$WORK_DIR/system/$_F" ] \
        || ABORT "[$TARGET_CODENAME] $_F did not land in the work dir"
    cmp -s "$MODPATH/files/$_F" "$WORK_DIR/system/$_F" \
        || ABORT "[$TARGET_CODENAME] landed $_F differs from the source"
    grep -q "^system/${_F#system/} " "$WORK_DIR/configs/fs_config-system" 2>/dev/null \
        || ABORT "[$TARGET_CODENAME] $_F has no fs_config entry - the image build would refuse it"
done
unset _F
_RC="$WORK_DIR/system/system/etc/init/minsos_reportlog.rc"
[ "$(grep -c 'seclabel u:r:minsos_reportlog:s0' "$_RC")" = 2 ] \
    || ABORT "[$TARGET_CODENAME] minsos_reportlog.rc lost a seclabel - that service would die with status 127"
grep -q '^on property:sys\.minsos\.report=\*$' "$_RC" \
    || ABORT "[$TARGET_CODENAME] minsos_reportlog.rc lost the sys.minsos.report trigger Settings uses"
unset _RC

# The domain, its folder's type and Settings' read access (Settings and init are plat).
_PLAT_CIL="$WORK_DIR/system/system/etc/selinux/plat_sepolicy.cil"
[ -f "$_PLAT_CIL" ] || ABORT "[$TARGET_CODENAME] plat_sepolicy.cil is not in the work dir"
grep -q "(type minsos_reportlog)" "$_PLAT_CIL" \
    && ABORT "[$TARGET_CODENAME] plat_sepolicy.cil already declares minsos_reportlog - the work dir was not rebuilt from the donor"
for _T in system_app system_data_file system_data_root_file adb_data_file media_userdir_file media_rw_data_file \
          logcat_exec logdr_socket logdw_socket logd kernel system_prop toolbox_exec shell_exec socket_device \
          null_device mlstrustedsubject file_type data_file_type core_data_file_type; do
    grep -qE "\(type(attribute)? $_T\)" "$_PLAT_CIL" \
        || ABORT "[$TARGET_CODENAME] plat_sepolicy.cil has no $_T - the minsos_reportlog rules would not compile"
done
unset _T
cat <<'EOF' >> "$_PLAT_CIL"
; Added by platform/sm8250/patches/problem_report_root/customize.sh (MinsOS b7c793d8).
; Domain for the problem report's root helper and the folder it hands its files to Settings through.
(type minsos_reportlog)
(roletype r minsos_reportlog)
; The trailing space before )) below is deliberate. Do not remove it.
; unica/mods/prophide rewrites every line starting with (typeattributeset domain using
; s/))/prophide ))/ - without the space its name is glued onto ours and secilc fails (2026-08-17).
(typeattributeset domain (minsos_reportlog ))
(typeattributeset coredomain (minsos_reportlog ))
; Per-app folders under Android/data, obb and media carry the app's MLS categories (I-188).
(typeattributeset mlstrustedsubject (minsos_reportlog ))
(type minsos_report_file)
(roletype object_r minsos_report_file)
(typeattributeset file_type (minsos_report_file ))
(typeattributeset data_file_type (minsos_report_file ))
(typeattributeset core_data_file_type (minsos_report_file ))
(allow init minsos_reportlog (process (transition)))
; init runs /system/bin/sh with the script as its argument, so the entrypoint is shell_exec. An entrypoint
; on the system_file script itself breaks domain.te's neverallow with neverallow checks on.
(allow minsos_reportlog shell_exec (file (entrypoint read open execute map getattr)))
(allow minsos_reportlog system_file (file (read open map getattr)))
(allow minsos_reportlog system_file (dir (search read open getattr)))
; find, stat, head, grep, getprop, dmesg, sleep and log are toybox/toolbox, labelled toolbox_exec.
(allow minsos_reportlog toolbox_exec (file (read open execute execute_no_trans getattr map)))
(allow minsos_reportlog logcat_exec (file (read open execute execute_no_trans getattr map)))
; No dac_override / dac_read_search (domain.te neverallows both): the rc gives the service the groups of
; the folders it reads and writes - misc (/data/misc is system:misc 1771), media_rw, ext_data_rw, ext_obb_rw.
; dmesg (dmesg_restrict=1): the same two rules dumpstate has.
(allow minsos_reportlog self (capability2 (syslog)))
(allow minsos_reportlog kernel (system (syslog_read)))
(allow minsos_reportlog socket_device (dir (search)))
(allow minsos_reportlog logdr_socket (sock_file (write)))
(allow minsos_reportlog logd (unix_stream_socket (connectto)))
(allow minsos_reportlog logdw_socket (sock_file (write)))
(allow minsos_reportlog logd (unix_dgram_socket (sendto)))
(allow minsos_reportlog null_device (chr_file (read write open getattr)))
(allow minsos_reportlog system_prop (file (read open getattr map)))
(allow minsos_reportlog system_data_root_file (dir (search getattr)))
; /data/misc/minsos_report is made by this domain and named into its own type.
(allow minsos_reportlog system_data_file (dir (search getattr write add_name)))
(typetransition minsos_reportlog system_data_file dir "minsos_report" minsos_report_file)
(allow minsos_reportlog minsos_report_file (dir (create search read write open getattr setattr add_name remove_name rmdir rename reparent)))
(allow minsos_reportlog minsos_report_file (file (create read write open getattr setattr append unlink rename)))
; /data/adb: list the root manager's folder and read each module's module.prop.
(allow minsos_reportlog adb_data_file (dir (search read open getattr)))
(allow minsos_reportlog adb_data_file (file (read open getattr)))
(allow minsos_reportlog adb_data_file (lnk_file (getattr)))
(allow minsos_reportlog media_userdir_file (dir (search getattr)))
(allow minsos_reportlog media_rw_data_file (dir (search read open getattr)))
(allow minsos_reportlog media_rw_data_file (file (getattr)))
(allow minsos_reportlog media_rw_data_file (lnk_file (getattr)))
; Settings (system_app) reads what the helper wrote. It already may search /data/misc (domain rule).
(allow system_app minsos_report_file (dir (search read open getattr)))
(allow system_app minsos_report_file (file (read open getattr)))
EOF
grep -q "(typetransition minsos_reportlog system_data_file dir \"minsos_report\" minsos_report_file)" "$_PLAT_CIL" \
    || ABORT "[$TARGET_CODENAME] the minsos_reportlog CIL block did not land in plat_sepolicy.cil"
unset _PLAT_CIL

# Keep the folder's label when /data is relabelled after an update.
if $TARGET_OS_BUILD_SYSTEM_EXT_PARTITION; then
    _SE="$WORK_DIR/system_ext/etc/selinux"
else
    _SE="$WORK_DIR/system/system/system_ext/etc/selinux"
fi
[ -f "$_SE/system_ext_file_contexts" ] || ABORT "[$TARGET_CODENAME] no system_ext_file_contexts at ${_SE#"$WORK_DIR"/}"
grep -q '^/data/misc/minsos_report' "$_SE/system_ext_file_contexts" \
    || EVAL "printf '/data/misc/minsos_report(/.*)?\tu:object_r:minsos_report_file:s0\n' >> \"$_SE/system_ext_file_contexts\""
grep -q '^/data/misc/minsos_report(/\.\*)?.*u:object_r:minsos_report_file:s0' "$_SE/system_ext_file_contexts" \
    || ABORT "[$TARGET_CODENAME] /data/misc/minsos_report label did not land"
unset _SE

LOG "- minsos_reportlog: boot copy + report helper, sepolicy domain and /data/misc/minsos_report"
LOG_STEP_OUT
