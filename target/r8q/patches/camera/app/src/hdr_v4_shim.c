/*
 * ArcSoft multi frame HDR: V4 entry points on top of the S20 FE (V3) library.
 *
 * Samsung Camera 17 dropped the "mfhdr.arcsoft.v3" node. The only node left that fits is V4, which
 * loads the same library name but looks up symbols with a _V4 suffix. The S20 FE library has the same
 * functions without the suffix. This library lives inside SamsungCamera.apk under that library name, so
 * only the camera app sees it, and passes every call to the real library in /system/lib64.
 *
 * What was compared (Ghidra, V3 node of the stock S20 FE camera 13.1.01.10 and of 16.0.00.74 against
 * the V4 node of 17.0.00.43):
 *  - INPUTINFO: int count, then five 0x40 byte ASVLOFFSCREEN at +8. V4 only appends float ev[] at +0x148,
 *    which the S20 FE library never reads.
 *  - PARAM (16 bytes), FACEINFO (count, rects, orientations) and the output ASVLOFFSCREEN are the same.
 *  - Init(): V4 passes 0 wide, 1 front, 2 tele, 3 ultra wide, 5 second tele. The S20 FE library wants the
 *    mode in bits 8-15 and takes 0, 0x100, 0x400 and 0x500; anything else falls back to wide. The stock
 *    V3 node uses 0x100 for the front camera, 0x400 for camera 52 (tele) and 0x500 for camera 50. The
 *    ultra wide camera of the S20 FE is camera 2, so it runs with mode 0.
 *  - SetReservedParam(): the S20 FE library handles key 0 only (1 = ZSL, 2 = OIS frames), as V4 uses it.
 *  - EnableProtect() does not exist in the S20 FE library.
 */
#include <android/log.h>
#include <dlfcn.h>
#include <pthread.h>
#include <stddef.h>

#define TAG "HdrV4Shim"
#define REAL_LIBRARY "/system/lib64/libhigh_dynamic_range.arcsoft.so"
#define EXPORT __attribute__((visibility("default")))
#define LOGI(...) __android_log_print(ANDROID_LOG_INFO, TAG, __VA_ARGS__)
#define LOGE(...) __android_log_print(ANDROID_LOG_ERROR, TAG, __VA_ARGS__)

#define MERR_UNSUPPORTED 3L

static struct {
    long (*init)(void **handle, int mode);
    long (*uninit)(void **handle);
    long (*get_default_param)(void *handle, void *param);
    long (*pre_process)(void *handle, const void *input, int index);
    long (*process)(void *handle, const void *param, const void *faces, void *output);
    void (*set_reserved_param)(void *handle, int key, void *value);
    void (*set_callback)(void *handle, void *callback, void *user);
    long (*parameter_detect)(void *, int, int, int, int *, void *);
    const void *(*get_version)(void);
} real;

static pthread_once_t once = PTHREAD_ONCE_INIT;

static void *lookup(void *library, const char *name)
{
    void *symbol = dlsym(library, name);
    if (symbol == NULL)
        LOGE("%s not found in %s: %s", name, REAL_LIBRARY, dlerror());
    return symbol;
}

static void load(void)
{
    void *library = dlopen(REAL_LIBRARY, RTLD_NOW | RTLD_LOCAL);
    if (library == NULL) {
        LOGE("dlopen(%s) failed: %s", REAL_LIBRARY, dlerror());
        return;
    }
    real.uninit = lookup(library, "ARC_HDR_Uninit");
    real.get_default_param = lookup(library, "ARC_HDR_GetDefaultParam");
    real.pre_process = lookup(library, "ARC_HDR_PreProcess");
    real.process = lookup(library, "ARC_HDR_Process");
    real.set_reserved_param = lookup(library, "ARC_HDR_SetReservedParam");
    real.set_callback = lookup(library, "ARC_HDR_SetCallback");
    real.parameter_detect = lookup(library, "ARC_HDR_ParameterDetect");
    real.get_version = lookup(library, "ARC_HDR_GetVersion");
    /* Init() is the gate: without any of the functions the node needs, report a failure there. */
    if (real.uninit && real.get_default_param && real.pre_process && real.process)
        real.init = lookup(library, "ARC_HDR_Init");
}

static int ready(void)
{
    pthread_once(&once, load);
    return real.init != NULL;
}

static int mode_from_v4_type(int type)
{
    switch (type) {
    case 1:
        return 0x100;
    case 2:
        return 0x400;
    default:
        return 0;
    }
}

EXPORT long ARC_HDR_Init_V4(void **handle, int type)
{
    if (!ready())
        return MERR_UNSUPPORTED;
    int mode = mode_from_v4_type(type);
    long result = real.init(handle, mode);
    LOGI("Init: camera type %d -> mode 0x%x, result %ld", type, mode, result);
    return result;
}

EXPORT long ARC_HDR_Uninit_V4(void **handle)
{
    return ready() ? real.uninit(handle) : MERR_UNSUPPORTED;
}

EXPORT long ARC_HDR_GetDefaultParam_V4(void *handle, void *param)
{
    return ready() ? real.get_default_param(handle, param) : MERR_UNSUPPORTED;
}

EXPORT long ARC_HDR_PreProcess_V4(void *handle, const void *input, int index)
{
    return ready() ? real.pre_process(handle, input, index) : MERR_UNSUPPORTED;
}

EXPORT long ARC_HDR_Process_V4(void *handle, const void *param, const void *faces, void *output)
{
    return ready() ? real.process(handle, param, faces, output) : MERR_UNSUPPORTED;
}

EXPORT void ARC_HDR_SetReservedParam_V4(void *handle, int key, void *value)
{
    if (ready() && real.set_reserved_param)
        real.set_reserved_param(handle, key, value);
}

EXPORT void ARC_HDR_EnableProtect_V4(void *handle, long enable)
{
    (void)handle;
    (void)enable;
}

EXPORT const void *ARC_HDR_GetVersion_V4(void)
{
    return ready() && real.get_version ? real.get_version() : NULL;
}

/* Unsuffixed names, for anything else in the app that opens the library by its usual name. */
EXPORT long ARC_HDR_Init(void **handle, int mode)
{
    return ready() ? real.init(handle, mode) : MERR_UNSUPPORTED;
}

EXPORT long ARC_HDR_Uninit(void **handle)
{
    return ARC_HDR_Uninit_V4(handle);
}

EXPORT long ARC_HDR_GetDefaultParam(void *handle, void *param)
{
    return ARC_HDR_GetDefaultParam_V4(handle, param);
}

EXPORT long ARC_HDR_PreProcess(void *handle, const void *input, int index)
{
    return ARC_HDR_PreProcess_V4(handle, input, index);
}

EXPORT long ARC_HDR_Process(void *handle, const void *param, const void *faces, void *output)
{
    return ARC_HDR_Process_V4(handle, param, faces, output);
}

EXPORT void ARC_HDR_SetReservedParam(void *handle, int key, void *value)
{
    ARC_HDR_SetReservedParam_V4(handle, key, value);
}

EXPORT void ARC_HDR_SetCallback(void *handle, void *callback, void *user)
{
    if (ready() && real.set_callback)
        real.set_callback(handle, callback, user);
}

EXPORT long ARC_HDR_ParameterDetect(void *a, int b, int c, int d, int *e, void *f)
{
    return ready() && real.parameter_detect ? real.parameter_detect(a, b, c, d, e, f) : MERR_UNSUPPORTED;
}

EXPORT const void *ARC_HDR_GetVersion(void)
{
    return ARC_HDR_GetVersion_V4();
}
