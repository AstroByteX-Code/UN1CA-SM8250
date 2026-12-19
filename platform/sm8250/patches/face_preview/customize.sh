# Face registration preview for the HIDL face HAL of this phone, see adapt.py and src/FacePreview.java.
if [ -f "$WORK_DIR/vendor/bin/hw/vendor.samsung.hardware.biometrics.face@2.0-service" ]; then
    DECODE_APK "system" "system/priv-app/BiometricSetting/BiometricSetting.apk"
    LOG "- Drawing the face registration preview in /system/system/priv-app/BiometricSetting/BiometricSetting.apk"
    python3 -I "$MODPATH/adapt.py" "$APKTOOL_DIR/system/priv-app/BiometricSetting/BiometricSetting.apk" || \
        ABORT "BiometricSetting.apk does not fit, see the message above"
else
    LOGW "No HIDL face HAL in /vendor, the face registration preview stays as it is"
fi
