#!/usr/bin/env bash
# Copyright (c) 2026
# The phones (x1q/y2q/z3q) swap the donor's 64-bit WFD sink for a patched 32-bit one.
# gts7lwifi keeps the donor's own 64-bit stack (asserted in its stock_blobs patch), and the
# 32-bit bin/remotedisplay in system/ would overwrite it, so unzip only for the phones.
# shellcheck disable=SC2034 # read by APPLY_MODULE
SKIPUNZIP=1
if [ "$SOURCE_PLATFORM_SDK_VERSION" -lt 37 ]; then
    return 0
fi

# Keep the source firmware's WFD executable, libraries, app and framework as a
# set. The old R9q ARM32 overlay requires Qualcomm display/QSEE interfaces the
# SM8250 system does not supply. Its AudioTrack/vtable shims cannot repair that.
# The vendor OMX service stays ARM32; I-08 bridges metadata on the ARM64 client.
for WFD_FILE in bin/remotedisplay lib64/libremotedisplay.so \
        lib64/libremotedisplay_wfd.so lib64/libremotedisplayservice.so \
        lib64/libstagefright.so; do
    if ! WFD_ELF_HEADER="$(LC_ALL=C readelf -h "$WORK_DIR/system/system/$WFD_FILE" 2>/dev/null)"; then
        ABORT "Missing or invalid donor WFD file: $WFD_FILE"
        return 1
    fi
    if ! grep -q 'Class:.*ELF64' <<< "$WFD_ELF_HEADER" ||
            ! grep -q 'Machine:.*AArch64' <<< "$WFD_ELF_HEADER"; then
        ABORT "WFD requires the source firmware's ARM64 $WFD_FILE; recreate the work directory without the old ARM32 overlay"
        return 1
    fi
done
unset WFD_FILE WFD_ELF_HEADER

DELETE_FROM_WORK_DIR "system" "system/lib64/libhdcp_client_aidl.so"
DELETE_FROM_WORK_DIR "system" "system/lib64/libhdcp2.so"
DELETE_FROM_WORK_DIR "system" "system/lib64/libremotedisplay_wfd.so"
DELETE_FROM_WORK_DIR "system" "system/lib64/libremotedisplayservice.so"
DELETE_FROM_WORK_DIR "system" "system/lib64/libsecuibc.so"
DELETE_FROM_WORK_DIR "system" "system/lib64/libstagefright_hdcp.so"
DELETE_FROM_WORK_DIR "system" "system/lib64/vendor.samsung.hardware.security.hdcp.wifidisplay-V2-ndk.so"
DELETE_FROM_WORK_DIR "system" "system/lib64/wfd_log.so"

# Abort on an unknown donor instead of shipping a Smart View fix that skipped.
source "$MODPATH/i08_marshal.sh" || return 1

# This ARM32 library is still used by other legacy media clients. Retain its
# existing FORTIFY fix independently of the WFD executable's architecture.
if [ -f "$WORK_DIR/system/system/lib/libstagefright.so" ]; then
    WFD_STAGEFRIGHT_HEX="$(xxd -p -c 0 "$WORK_DIR/system/system/lib/libstagefright.so")"
    if [[ "$WFD_STAGEFRIGHT_HEX" == *204601214ff400722b46* ]]; then
        HEX_PATCH "$WORK_DIR/system/system/lib/libstagefright.so" \
            "204601214ff400722b46" "204601214ff0fe022b46" || return 1
    elif [[ "$WFD_STAGEFRIGHT_HEX" == *01214ff4007230462b460097* ]]; then
        HEX_PATCH "$WORK_DIR/system/system/lib/libstagefright.so" \
            "01214ff4007230462b460097" "01214ff0fe0230462b460097" || return 1
    fi
    unset WFD_STAGEFRIGHT_HEX
fi

# Apply explicitly so older Android releases keep their existing WFD behavior.
APPLY_PATCH "system" "system/framework/services.jar" \
    "$MODPATH/patches/0001-Recover-from-RemoteDisplay-listen-failure.patch" || return 1
