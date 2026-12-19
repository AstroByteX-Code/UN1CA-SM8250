# 2026 Audio Pack
LOG_STEP_IN "- Adding 2026 Audio Pack"

DELETE_FROM_WORK_DIR "system" \
    "system/hidden/INTERNAL_SDCARD/Music/Samsung/Over_the_Horizon.mp3"

ADD_TO_WORK_DIR "m2qxxx" "system" \
    "system/hidden/INTERNAL_SDCARD/Music/Samsung/Over_the_Horizon.m4a" \
    0 0 644 "u:object_r:system_file:s0"

DELETE_FROM_WORK_DIR "system" "system/media/audio/notifications"
DELETE_FROM_WORK_DIR "system" "system/media/audio/ringtones"

if $TARGET_AUDIO_SUPPORT_ACH_RINGTONE; then
    ADD_TO_WORK_DIR "m2qxxx" "system" \
        "system/etc/ringtones_count_list.txt" \
        0 0 644 "u:object_r:system_file:s0"

    ADD_TO_WORK_DIR "m2qxxx" "system" \
        "system/media/audio/notifications" \
        0 0 755 "u:object_r:system_file:s0"

    ADD_TO_WORK_DIR "m2qxxx" "system" \
        "system/media/audio/ringtones" \
        0 0 755 "u:object_r:system_file:s0"

    SET_PROP "vendor" "ro.config.ringtone" "ACH_Galaxy_Bells.ogg"
    SET_PROP "vendor" "ro.config.notification_sound" "ACH_Brightline.ogg"
    SET_PROP "vendor" "ro.config.alarm_alert" "ACH_Morning_Xylophone.ogg"
    SET_PROP "vendor" "ro.config.media_sound" "Media_preview_Over_the_horizon.ogg"
    SET_PROP "vendor" "ro.config.ringtone_2" "ACH_Atomic_Bell.ogg"
    SET_PROP "vendor" "ro.config.notification_sound_2" "ACH_Three_Star.ogg"
else
    ADD_TO_WORK_DIR "a56xnaxx" "system" \
        "system/etc/ringtones_count_list.txt" \
        0 0 644 "u:object_r:system_file:s0"

    ADD_TO_WORK_DIR "a56xnaxx" "system" \
        "system/media/audio/notifications" \
        0 0 755 "u:object_r:system_file:s0"

    ADD_TO_WORK_DIR "a56xnaxx" "system" \
        "system/media/audio/ringtones" \
        0 0 755 "u:object_r:system_file:s0"

    SET_PROP "vendor" "ro.config.ringtone" "ACH_Galaxy_Bells.ogg"
    SET_PROP "vendor" "ro.config.notification_sound" "ACH_Spaceline.ogg"
    SET_PROP "vendor" "ro.config.alarm_alert" "ACH_Homecoming.ogg"
    SET_PROP "vendor" "ro.config.media_sound" "Media_preview_Over_the_horizon.ogg"
    SET_PROP "vendor" "ro.config.ringtone_2" "ACH_Atomic_Bell.ogg"
    SET_PROP "vendor" "ro.config.notification_sound_2" "ACH_Signal.ogg"
fi

ADD_TO_WORK_DIR "m2qxxx" "system" \
    "system/media/audio/ui/Media_preview_Over_the_horizon.ogg" \
    0 0 644 "u:object_r:system_file:s0"

APPLY_PATCH "system" \
    "system/priv-app/SecSoundPicker/SecSoundPicker.apk" \
    "$MODPATH/brandsound/SecSoundPicker.apk/0001-Enable-SUPPORT_SAMSUNG_BRAND_SOUND_ONEUI_7.patch"

LOG_STEP_OUT

# Adaptive colour tone
LOG_STEP_IN "- Adding Adaptive colour tone feature"

if [ "$SOURCE_PLATFORM_SDK_VERSION" -ge "36" ]; then
    LOG "- Keeping native Android 16 adaptive display implementation"
else
    ADD_TO_WORK_DIR "m2qxxx" "system" \
        "system/etc/permissions/privapp-permissions-com.samsung.android.sead.xml" \
        0 0 644 "u:object_r:system_file:s0"

    ADD_TO_WORK_DIR "m2qxxx" "system" \
        "system/priv-app/EnvironmentAdaptiveDisplay/EnvironmentAdaptiveDisplay.apk" \
        0 0 644 "u:object_r:system_file:s0"

    APPLY_PATCH "system" \
        "system/priv-app/EnvironmentAdaptiveDisplay/EnvironmentAdaptiveDisplay.apk" \
        "$MODPATH/ead_app/EnvironmentAdaptiveDisplay.apk/0001-Fix-resource-IDs-mismatch.patch"

    if $TARGET_LCD_SUPPORT_MDNIE_HW; then
        APPLY_PATCH "system" \
            "system/framework/services.jar" \
            "$MODPATH/ead/services.jar/0001-Add-Adaptive-color-tone-feature.patch"
    else
        APPLY_PATCH "system" \
            "system/framework/services.jar" \
            "$MODPATH/ead_mdnie/services.jar/0001-Add-Adaptive-color-tone-feature.patch"
    fi

    if $TARGET_COMMON_SUPPORT_DYN_RESOLUTION_CONTROL; then
        if [ "$TARGET_PLATFORM_SDK_VERSION" -ge "36" ]; then
            APPLY_PATCH "system" \
                "system/priv-app/SecSettings/SecSettings.apk" \
                "$MODPATH/ead_resolution/SecSettings.apk/0001-Add-Adaptive-color-tone-feature.patch"
        else
            APPLY_PATCH "system" \
                "system/priv-app/SecSettings/SecSettings.apk" \
                "$MODPATH/ead_resolution_legacy/SecSettings.apk/0001-Add-Adaptive-color-tone-feature.patch"
        fi
    else
        APPLY_PATCH "system" \
            "system/priv-app/SecSettings/SecSettings.apk" \
            "$MODPATH/ead/SecSettings.apk/0001-Add-Adaptive-color-tone-feature.patch"
    fi

    APPLY_PATCH "system" \
        "system/priv-app/SettingsProvider/SettingsProvider.apk" \
        "$MODPATH/ead/SettingsProvider.apk/0001-Add-Adaptive-color-tone-feature.patch"

    APPLY_PATCH "system_ext" \
        "priv-app/SystemUI/SystemUI.apk" \
        "$MODPATH/ead/SystemUI.apk/0001-Add-Adaptive-color-tone-toggle.patch"
fi

LOG_STEP_OUT

# Set AI Version to 20263
SET_FLOATING_FEATURE_CONFIG "SEC_FLOATING_FEATURE_COMMON_CONFIG_AI_VERSION" "20263"
SET_FLOATING_FEATURE_CONFIG "SEC_FLOATING_FEATURE_GENAI_CONFIG_LLM_VERSION" "0.81"
SET_FLOATING_FEATURE_CONFIG "SEC_FLOATING_FEATURE_GENAI_SUPPORT_OFFLINE_LANGUAGEMODEL" "TRUE"

# Galaxy AI Photo Editor
LOG_STEP_IN "- Adding Galaxy AI Photo Editor"
ADD_TO_WORK_DIR "m3qksx" "system" \
    "system/priv-app/PhotoEditor_AIFull/PhotoEditor_AIFull.apk" \
    0 0 644 "u:object_r:system_file:s0"

ADD_TO_WORK_DIR "m3qksx" "system" \
    "system/priv-app/PhotoRemasterService/PhotoRemasterService.apk" \
    0 0 644 "u:object_r:system_file:s0"

ADD_TO_WORK_DIR "m3qksx" "system" \
    "system/app/SketchBook/SketchBook.apk" \
    0 0 644 "u:object_r:system_file:s0"

ADD_TO_WORK_DIR "m3qksx" "system" \
    "system/etc/permissions/privapp-permissions-com.samsung.android.photoremasterservice.xml" \
    0 0 644 "u:object_r:system_file:s0"

ADD_TO_WORK_DIR "m3qksx" "system" \
    "system/etc/permissions/privapp-permissions-com.sec.android.mimage.photoretouching.xml" \
    0 0 644 "u:object_r:system_file:s0"

ADD_TO_WORK_DIR "m3qksx" "system" \
    "system/etc/sysconfig/preinstalled-packages-com.samsung.android.photoremasterservice.xml" \
    0 0 644 "u:object_r:system_file:s0"

ADD_TO_WORK_DIR "m3qksx" "system" \
    "system/etc/sysconfig/preinstalled-packages-com.sec.android.mimage.photoretouching.xml" \
    0 0 644 "u:object_r:system_file:s0"

LOG_STEP_OUT

# Samsung Gallery
LOG_STEP_IN "- Adding Samsung Gallery"
ADD_TO_WORK_DIR "m3qksx" "system" \
    "system/priv-app/SamsungGallery2018/SamsungGallery2018.apk" \
    0 0 644 "u:object_r:system_file:s0"

ADD_TO_WORK_DIR "m3qksx" "system" \
    "system/priv-app/MediaSearch/MediaSearch.apk" \
    0 0 644 "u:object_r:system_file:s0"

ADD_TO_WORK_DIR "m3qksx" "system" \
    "system/priv-app/VideoScan/VideoScan.apk" \
    0 0 644 "u:object_r:system_file:s0"

ADD_TO_WORK_DIR "m3qksx" "system" \
    "system/etc/default-permissions/default-permissions-com.samsung.mediasearch.xml" \
    0 0 644 "u:object_r:system_file:s0"

ADD_TO_WORK_DIR "m3qksx" "system" \
    "system/etc/default-permissions/default-permissions-com.samsung.videoscan.xml" \
    0 0 644 "u:object_r:system_file:s0"

ADD_TO_WORK_DIR "m3qksx" "system" \
    "system/etc/permissions/privapp-permissions-com.samsung.mediasearch.xml" \
    0 0 644 "u:object_r:system_file:s0"

ADD_TO_WORK_DIR "m3qksx" "system" \
    "system/etc/permissions/privapp-permissions-com.samsung.videoscan.xml" \
    0 0 644 "u:object_r:system_file:s0"

ADD_TO_WORK_DIR "m3qksx" "system" \
    "system/etc/permissions/privapp-permissions-com.sec.android.gallery3d.xml" \
    0 0 644 "u:object_r:system_file:s0"

ADD_TO_WORK_DIR "m3qksx" "system" \
    "system/etc/sysconfig/preinstalled-packages-com.samsung.mediasearch.xml" \
    0 0 644 "u:object_r:system_file:s0"

ADD_TO_WORK_DIR "m3qksx" "system" \
    "system/etc/sysconfig/preinstalled-packages-com.sec.android.gallery3d.xml" \
    0 0 644 "u:object_r:system_file:s0"
    
ADD_TO_WORK_DIR "m3qksx" "system" \
    "system/app/VideoEditorLite_Dream_N/VideoEditorLite_Dream_N.apk" \
    0 0 644 "u:object_r:system_file:s0"
    
ADD_TO_WORK_DIR "m3qksx" "system" \
    "system/lib64/libauto-reframing-arm64-v8a.so" \
    0 0 644 "u:object_r:system_lib_file:s0"       
    
LOG_STEP_OUT


# Samsung Live Effects
LOG_STEP_IN "- Adding Samsung Live Effects"
ADD_TO_WORK_DIR "m3qksx" "system" \
    "system/priv-app/LiveEffectService/LiveEffectService.apk" \
    0 0 644 "u:object_r:system_file:s0"

ADD_TO_WORK_DIR "m3qksx" "system" \
    "system/etc/permissions/privapp-permissions-com.samsung.android.liveeffectservice.xml" \
    0 0 644 "u:object_r:system_file:s0"

LOG_STEP_OUT        

# Samsung AI Core
LOG_STEP_IN "- Adding Samsung AI Core"
ADD_TO_WORK_DIR "m3qksx" "system" \
    "system/priv-app/SamsungAiCore/SamsungAiCore.apk" \
    0 0 644 "u:object_r:system_file:s0"

ADD_TO_WORK_DIR "m3qksx" "system" \
    "system/priv-app/AIOSKernelService/AIOSKernelService.apk" \
    0 0 644 "u:object_r:system_file:s0"

ADD_TO_WORK_DIR "m3qksx" "system" \
    "system/priv-app/SamsungCoreServices/SamsungCoreServices.apk" \
    0 0 644 "u:object_r:system_file:s0"

ADD_TO_WORK_DIR "m3qksx" "system" \
    "system/etc/permissions/privapp-permissions-com.samsung.android.aicore.xml" \
    0 0 644 "u:object_r:system_file:s0"

ADD_TO_WORK_DIR "m3qksx" "system" \
    "system/etc/permissions/privapp-permissions-com.samsung.android.aioskernelservice.xml" \
    0 0 644 "u:object_r:system_file:s0"

ADD_TO_WORK_DIR "m3qksx" "system" \
    "system/etc/sysconfig/preinstalled-packages-com.samsung.android.aicore.xml" \
    0 0 644 "u:object_r:system_file:s0"

LOG_STEP_OUT
  
# Samsung Keyboard
LOG_STEP_IN "- Adding Samsung Keyboard"
ADD_TO_WORK_DIR "m3qksx" "system" \
    "system/app/HoneyBoard/HoneyBoard.apk" \
    0 0 644 "u:object_r:system_file:s0"

LOG_STEP_OUT    
    
# Media Context Analyzer
LOG_STEP_IN "- Adding Media Context Analyzer feature"
ADD_TO_WORK_DIR "a56xnaxx" "system" "system/etc/mediacontextanalyzer/Detection.tflite" 0 0 644 "u:object_r:system_file:s0"
ADD_TO_WORK_DIR "a56xnaxx" "system" "system/etc/mediacontextanalyzer/human-pet-det_SR-V131.tflite" 0 0 644 "u:object_r:system_file:s0"
ADD_TO_WORK_DIR "a56xnaxx" "system" "system/etc/mediacontextanalyzer/human-pet-pose_SR-V200.tflite" 0 0 644 "u:object_r:system_file:s0"
ADD_TO_WORK_DIR "a56xnaxx" "system" "system/etc/mediacontextanalyzer/Keyword.tflite" 0 0 644 "u:object_r:system_file:s0"
ADD_TO_WORK_DIR "a56xnaxx" "system" "system/etc/mediacontextanalyzer/keyword-classification_SR-V031.tflite" 0 0 644 "u:object_r:system_file:s0"
EVAL "ln -s \"human-pet-pose_SR-V200.tflite\" \"$WORK_DIR/system/system/etc/mediacontextanalyzer/Pose.tflite\""
SET_METADATA "system" "system/etc/mediacontextanalyzer/Pose.tflite" 0 0 644 "u:object_r:system_file:s0"
ADD_TO_WORK_DIR "a56xnaxx" "system" "system/lib64/libcontextanalyzer_jni.media.samsung.so" 0 0 644 "u:object_r:system_lib_file:s0"
ADD_TO_WORK_DIR "a56xnaxx" "system" "system/lib64/libmediacontextanalyzer.so" 0 0 644 "u:object_r:system_lib_file:s0"
ADD_TO_WORK_DIR "a56xnaxx" "system" "system/lib64/libvideo-highlight-arm64-v8a.so" 0 0 644 "u:object_r:system_lib_file:s0"
SET_FLOATING_FEATURE_CONFIG "SEC_FLOATING_FEATURE_MMFW_CONFIG_MEDIA_CONTEXT_ANALYZER_CORE" "GPU"
SET_FLOATING_FEATURE_CONFIG "SEC_FLOATING_FEATURE_MMFW_SUPPORT_MEDIA_CONTEXT_ANALYZER" "TRUE"
LOG_STEP_OUT

# Audio eraser
# Requires SEC_PRODUCT_FEATURE_MMFW_SUPPORT_MEDIA_CONTEXT_ANALYZER
LOG_STEP_IN "- Adding Audio eraser feature"

ADD_TO_WORK_DIR "m2qxxx" "system" "system/etc/audio_ae_intervals.conf" 0 0 644 "u:object_r:system_file:s0"
ADD_TO_WORK_DIR "m2qxxx" "system" "system/etc/fastScanner.tflite" 0 0 644 "u:object_r:system_file:s0"
ADD_TO_WORK_DIR "m2qxxx" "system" "system/etc/mss_v0.23.0_VMWO_2_fp32.sorione" 0 0 644 "u:object_r:system_file:s0"
ADD_TO_WORK_DIR "m2qxxx" "system" "system/etc/public.libraries-audio.samsung.txt" 0 0 644 "u:object_r:system_file:s0"
ADD_TO_WORK_DIR "m2qxxx" "system" "system/lib64/libmediasndk.mediacore.samsung.so" 0 0 644 "u:object_r:system_lib_file:s0"
ADD_TO_WORK_DIR "m2qxxx" "system" "system/lib64/libmediasndk.so" 0 0 644 "u:object_r:system_lib_file:s0"
ADD_TO_WORK_DIR "m2qxxx" "system" "system/lib64/libmultisourceseparator.audio.samsung.so" 0 0 644 "u:object_r:system_lib_file:s0"
ADD_TO_WORK_DIR "m2qxxx" "system" "system/lib64/libmultisourceseparator.so" 0 0 644 "u:object_r:system_lib_file:s0"
ADD_TO_WORK_DIR "m2qxxx" "system" "system/lib64/libsbs.so" 0 0 644 "u:object_r:system_lib_file:s0"
ADD_TO_WORK_DIR "m2qxxx" "system" "system/lib64/libtensorflowlite_gpu_delegate.so" 0 0 644 "u:object_r:system_lib_file:s0"
ADD_TO_WORK_DIR "m2qxxx" "system" "system/lib64/libveframework.videoeditor.samsung.so" 0 0 644 "u:object_r:system_lib_file:s0"

SET_FLOATING_FEATURE_CONFIG \
    "SEC_FLOATING_FEATURE_AUDIO_CONFIG_MULTISOURCE_SEPARATOR" \
    "{FastScanning_6, SourceSeparator_4, Version_1.3.0}"

LOG_STEP_OUT

# Now brief
# Requires SEC_FLOATING_FEATURE_COMMON_CONFIG_AI_VERSION >= 20251
# or SEC_FLOATING_FEATURE_FRAMEWORK_SUPPORT_AI_BRIEF_FOR_UT
LOG_STEP_IN "- Adding Now brief feature"

ADD_TO_WORK_DIR "m2qxxx" "system" \
    "system/etc/default-permissions/default-permissions-com.samsung.android.app.moments.xml" \
    0 0 644 "u:object_r:system_file:s0"

ADD_TO_WORK_DIR "m2qxxx" "system" \
    "system/etc/permissions/privapp-permissions-com.samsung.android.app.moments.xml" \
    0 0 644 "u:object_r:system_file:s0"

ADD_TO_WORK_DIR "m2qxxx" "system" \
    "system/etc/sysconfig/moments.xml" \
    0 0 644 "u:object_r:system_file:s0"

ADD_TO_WORK_DIR "m2qxxx" "system" \
    "system/priv-app/Moments/Moments.apk" \
    0 0 644 "u:object_r:system_file:s0"

LOG "- Downloading Smart suggestions app with full-global-release flavor"

DOWNLOAD_FILE \
    "$(GET_GALAXY_STORE_DOWNLOAD_URL "com.samsung.android.smartsuggestions")" \
    "$WORK_DIR/system/system/priv-app/SamsungSmartSuggestions/SamsungSmartSuggestions.apk"

SET_FLOATING_FEATURE_CONFIG \
    "SEC_FLOATING_FEATURE_FRAMEWORK_SUPPORT_PERSONALIZED_DATA_CORE" \
    "TRUE"

LOG_STEP_OUT

# Game Booster
LOG "- Downloading latest Game Booster app"
DOWNLOAD_FILE "$(GET_GALAXY_STORE_DOWNLOAD_URL "com.samsung.android.game.gametools")" \
    "$WORK_DIR/system/system/priv-app/GameTools_Dream/GameTools_Dream.apk"

# Pet Detector in Galaxy AI
LOG_STEP_IN "- Adding Pet Detector support in Galaxy AI features"
if [ -d "$WORK_DIR/vendor/etc/petdetector/studio_pd" ]; then
    DELETE_FROM_WORK_DIR "vendor" "etc/petdetector/studio_pd"
fi
ADD_TO_WORK_DIR "gts11xx" "vendor" "etc/petdetector/studio_pd/config_thresholds.json" 0 0 644 "u:object_r:vendor_configs_file:s0"
ADD_TO_WORK_DIR "gts11xx" "vendor" "etc/petdetector/studio_pd/studio_pd_cnn.info" 0 0 644 "u:object_r:vendor_configs_file:s0"
ADD_TO_WORK_DIR "gts11xx" "vendor" "etc/petdetector/studio_pd/studio_pd_cnn.tflite" 0 0 644 "u:object_r:vendor_configs_file:s0"
LOG_STEP_OUT
