# Camera of the Galaxy S20 FE

This module adapts Samsung Camera 17.0.00.43 to the Galaxy S20 FE (r8q). The module first checks for a local
`app/SamsungCamera.apk`, then uses the saved S928B Samsung Camera prebuilt under `prebuilts/extra` or
`prebuilts/extras`. If neither is present, it falls back to the source firmware APK. Shared SM8250 camera
libraries and their patches come from `platform/sm8250/patches/camera`; this target module avoids adding or
patching those a second time.

The adapter also supports the optional Camera 17.5.00.80 (One UI 9.5) APK override. That version needs the extra
steps for the One UI 9.0 apps around it (`hidden_albums`, `photo_editor_originals`, `motion_photo_service`),
which do nothing on 17.0.

| File | What it is |
|---|---|
| `customize.sh` | Target-specific steps: app adaptation, `/system/cameradata`, vendor fixes, SystemUI |
| `camera-feature.xml` | What this phone can do: lenses, sizes, modes |
| `app/SamsungCamera.apk` | Optional explicit donor override |
| `prebuilts/extra/system/priv-app/SamsungCamera/` or `prebuilts/extras/system/priv-app/SamsungCamera/` | S911B_INS default donor; use `SamsungCamera.apk` or split `SamsungCamera.apk.00` + `.01` |
| `app/adapt.py` | Makes every change to the app; `--report` shows them without writing anything |
| `app/device.json` | Numbers and names the changes need |
| `app/DeviceCompat.smali.in` | Our own code inside the app, called by the patched places |
| `app/lib`, `app/src` | `libhigh_dynamic_range.arcsoft.so`: gives the app the V4 HDR interface on top of the V3 library of this phone |
| `app/sum_wire.py` | Compares the Parcel formats of the media library (SUM) of the app and of the motion photo service |

The app is shrunk, so its class and method names change with every release. `adapt.py` therefore finds every
place through things that do not change: enum constants, log messages, framework types, metadata keys. A step
that does not find exactly one match stops the build and says which one.

## New app version

1. Put it in `app/SamsungCamera.apk`. It has to be a `hal3-release` build with the certificate of the camera
   app in the source firmware.
2. Decode it and run `app/adapt.py <dir> --feature-xml camera-feature.xml --system <work_dir>/system/system
   --vendor-libs <SEC_FLOATING_FEATURE_CAMERA_CONFIG_VENDOR_LIB_INFO of the ROM> --report`.
3. Compare its framework calls and native methods with the ROM. New gaps go to `framework_gaps` in
   `device.json` or into a new step.
4. Check that `libnode-jni.so` still calls the libraries of the nodes in the vendor library list the same way.
5. Talks with other apps: AIDL contracts, content provider queries (the media provider of the ROM may lack a
   table or a column the app asks for) and Parcelables sent to services.
6. Motion photos: if the app and the MotionPhoto app of the ROM carry their media library (SUM) in different
   packages, `motion_photo_service` moves the library of the app to the package of the service, but only for a
   pair of versions in `motion_photo_checked` of `device.json`. For a new pair decode both apps and run
   `app/sum_wire.py <camera dir> <service dir>`: every method that writes or reads a Parcel must match. Then add
   the pair.

## r8q compatibility notes

- On a Camera 16 to 17 update, stored resolution IDs for sizes unavailable on r8q are migrated to supported sizes
  with the same aspect ratio.
- The r8q distortion engine does not export `ARC_PDC_SET_InitMode`. The adapter records this single
  dynamically-resolved entry as optional; the S20 FE stock wrapper contains the same lookup.

## Left out on purpose

- Third picture stream (telephoto): the stock rule also depends on a feature the new app dropped.
- With 17.5: dual panorama, text recognition options and the OpenCL converter. Their native halves come with
  One UI 9.5; the app does not offer the first two on this phone and has another path for the third.
