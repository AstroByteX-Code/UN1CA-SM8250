# shellcheck shell=bash
# shellcheck disable=SC2034
SKIPUNZIP=1

[ "$SOURCE_PLATFORM_SDK_VERSION" -ge 37 ] || return 0

# Surface::disconnect() clears mGenerationNumber, but BufferQueue retains it.
# Keep the Surface's value so OMX can attach buffers after reconnecting.
HEX_PATCH "$WORK_DIR/system/system/lib64/libgui.so" \
    "7f6212397f6a03b968b20d39" "7f6212391f2003d568b20d39" || return 1
if [ -f "$WORK_DIR/system/system/lib/libgui.so" ]; then
    HEX_PATCH "$WORK_DIR/system/system/lib/libgui.so" \
        "86f8805286f878520560" "86f8805286f8785200bf" || return 1
fi
