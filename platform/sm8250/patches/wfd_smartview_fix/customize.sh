#!/usr/bin/env bash
# Copyright (c) 2026

# The phones (x1q/y2q/z3q) swap the donor's 64-bit WFD sink for a patched 32-bit one.
# gts7lwifi keeps the donor's own 64-bit stack (asserted in its stock_blobs patch), and the
# 32-bit bin/remotedisplay in system/ would overwrite it, so unzip only for the phones.
# shellcheck disable=SC2034 # read by APPLY_MODULE
SKIPUNZIP=1
if [[ "$TARGET_CODENAME" == "gts7lwifi" ]]; then
    LOG "- Skipping the 32-bit WFD swap on $TARGET_CODENAME"
else
    ADD_TO_WORK_DIR "$MODPATH" "system" "." 0 0 755 "u:object_r:system_file:s0"

    DELETE_FROM_WORK_DIR "system" "system/lib64/libhdcp_client_aidl.so"
    DELETE_FROM_WORK_DIR "system" "system/lib64/libhdcp2.so"
    DELETE_FROM_WORK_DIR "system" "system/lib64/libremotedisplay_wfd.so"
    DELETE_FROM_WORK_DIR "system" "system/lib64/libremotedisplayservice.so"
    DELETE_FROM_WORK_DIR "system" "system/lib64/libsecuibc.so"
    DELETE_FROM_WORK_DIR "system" "system/lib64/libstagefright_hdcp.so"
    DELETE_FROM_WORK_DIR "system" "system/lib64/vendor.samsung.hardware.security.hdcp.wifidisplay-V2-ndk.so"
    DELETE_FROM_WORK_DIR "system" "system/lib64/wfd_log.so"


    # Hex patch libremotedisplay_wfd.so to bypass unsupported WFD R2 parameters
    if [ -f "$WORK_DIR/system/system/lib/libremotedisplay_wfd.so" ]; then
        if xxd -p -c 0 "$WORK_DIR/system/system/lib/libremotedisplay_wfd.so" | grep -q "94f80d0318b994f8141301290ed1"; then
            # r9qxxx (Snapdragon S23 / S21 FE) WFD R2 bypass
            HEX_PATCH "$WORK_DIR/system/system/lib/libremotedisplay_wfd.so" \
                "94f80d0318b994f8141301290ed1" \
                "00f00fb818b994f8141301290ed1"
        elif xxd -p -c 0 "$WORK_DIR/system/system/lib/libremotedisplay_wfd.so" | grep -q "94f81d0318b994f8241301290ed1"; then
            # r9sxxx (Exynos S23 / S22) WFD R2 bypass
            HEX_PATCH "$WORK_DIR/system/system/lib/libremotedisplay_wfd.so" \
                "94f81d0318b994f8241301290ed1" \
                "00f00fb818b994f8241301290ed1"
        fi
    fi

    # Android 17 changed the AudioTrack constructor and object layout, so the
    # r9q 32-bit libremotedisplay_wfd.so needs the compatibility shim and patches
    # for the object allocation and initCheck() offset.
    if [ -f "$WORK_DIR/system/system/lib/libremotedisplay_wfd.so" ] && \
            [ -f "$WORK_DIR/system/system/lib/libremotedisplay_wfd_audiotrack_shim_a17.so" ]; then
        SHIM="libremotedisplay_wfd_audiotrack_shim_a17.so"
        HEX_PATCH "$WORK_DIR/system/system/lib/libremotedisplay_wfd.so" \
            "$(printf '%s' "libclang_rt.ubsan_standalone-arm-android.so" | xxd -p -c 256)00" \
            "$(printf '%s' "$SHIM" | xxd -p -c 256)00"
        # AudioTrack: operator new(0x400) -> 0x418
        HEX_PATCH "$WORK_DIR/system/system/lib/libremotedisplay_wfd.so" \
            "c8f800604ff480608cf0d8e9" "c8f8006040f218408cf0d8e9"
        # AudioTrack: initCheck() mStatus +0x1dc -> +0x1ec
        HEX_PATCH "$WORK_DIR/system/system/lib/libremotedisplay_wfd.so" \
            "8cf0a0e8d5f8dc51002d40f0" "8cf0a0e8d5f8ec51002d40f0"
        # AudioTrack: sized operator delete on the constructor unwind path
        HEX_PATCH "$WORK_DIR/system/system/lib/libremotedisplay_wfd.so" \
            "4eb150464ff480618bf07eef" "4eb1504640f218418bf07eef"
    fi

    # Android 17 libgui shifted getConsumerUsage() from vtable +0x7c to +0x80.
    # Replacing the old CFI check with a direct load fixes gray sink buffers.
    if [ -f "$WORK_DIR/system/system/lib/libremotedisplay_wfd.so" ]; then
        HEX_PATCH "$WORK_DIR/system/system/lib/libremotedisplay_wfd.so" \
            "43f0c2e8e26f06a928469047" "d4f8802006a92846904700bf"

        # AudioSource grew from 0x120 to 0x128 bytes.
        HEX_PATCH "$WORK_DIR/system/system/lib/libremotedisplay_wfd.so" \
            "d8eb00274ff49070099745f0" "d8eb00274ff49470099745f0"
        HEX_PATCH "$WORK_DIR/system/system/lib/libremotedisplay_wfd.so" \
            "ffe730464ff4907145f03ced" "ffe730464ff4947145f03ced"

        # Surface grew from 0x260 to 0x288 bytes for the DirectRenderer sink role.
        HEX_PATCH "$WORK_DIR/system/system/lib/libremotedisplay_wfd.so" \
            "002e4ed04ff4187087f08eed" "002e4ed04ff4227087f08eed"
        HEX_PATCH "$WORK_DIR/system/system/lib/libremotedisplay_wfd.so" \
            "b2ec20464ff4187187f066eb" "b2ec20464ff4227187f066eb"
        HEX_PATCH "$WORK_DIR/system/system/lib/libremotedisplay_wfd.so" \
            "86f0e0e94ff4187086f084ea" "86f0e0e94ff4227086f084ea"
        HEX_PATCH "$WORK_DIR/system/system/lib/libremotedisplay_wfd.so" \
            "24e958464ff4187185f0d6ef" "24e958464ff4227185f0d6ef"
    fi

    # Hex patch libstagefright.so to fix ACodec getProcessNameByPid buffer overflow
    if [ -f "$WORK_DIR/system/system/lib/libstagefright.so" ]; then
        if xxd -p -c 0 "$WORK_DIR/system/system/lib/libstagefright.so" | grep -q "204601214ff400722b46"; then
            # r11qxxx / Android 16 ARM32 ACodec getProcessNameByPid buffer overflow fix (512 -> 254 bytes)
            HEX_PATCH "$WORK_DIR/system/system/lib/libstagefright.so" \
                "204601214ff400722b46" \
                "204601214ff0fe022b46"
        elif xxd -p -c 0 "$WORK_DIR/system/system/lib/libstagefright.so" | grep -q "01214ff4007230462b460097"; then
            # Legacy ACodec getProcessNameByPid buffer overflow fix
            HEX_PATCH "$WORK_DIR/system/system/lib/libstagefright.so" \
                "01214ff4007230462b460097" \
                "01214ff0fe0230462b460097"
        fi
    fi
fi
