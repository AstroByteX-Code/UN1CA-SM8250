package com.samsung.android.biometrics.app.setting.raito;

import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.ImageFormat;
import android.graphics.Matrix;
import android.graphics.Paint;
import android.graphics.Rect;
import android.graphics.YuvImage;
import android.os.Bundle;
import android.os.Handler;
import android.os.HandlerThread;
import android.os.ParcelFileDescriptor;
import android.system.Os;
import android.system.OsConstants;
import android.util.Log;
import android.view.TextureView;

import java.io.ByteArrayOutputStream;
import java.io.FileDescriptor;
import java.util.concurrent.atomic.AtomicBoolean;

/**
 * Face registration preview for the HIDL face HAL of the Galaxy S20 FE.
 *
 * The HAL (vendor.samsung.hardware.biometrics.face@2.0) does not draw into the preview surface. It hands every
 * frame to system_server, which passes it on through FaceManager.EnrollmentCallback.onImageProcessed: NV21 in a
 * memory file ("memoryfile_descriptor" in the bundle). BiometricSetting of the source firmware waits for the HAL
 * to draw and ignores these frames, so the preview stayed black. The app of the stock firmware of this phone
 * drew them itself; this does the same, with the same turn and mirror, into the preview TextureView.
 */
public final class FacePreview {
    private static final String TAG = "RaitoFacePreview";
    private static final AtomicBoolean BUSY = new AtomicBoolean();
    private static final Paint PAINT = new Paint(Paint.FILTER_BITMAP_FLAG);
    private static Handler sHandler;
    private static boolean sLogged;

    private FacePreview() {
    }

    /** Called on the thread of the callback; the work runs on a thread of its own, one frame at a time. */
    public static void frame(TextureView view, int width, int height, int orientation, Bundle extras) {
        ParcelFileDescriptor file = null;
        try {
            file = extras == null ? null : extras.getParcelable("memoryfile_descriptor", ParcelFileDescriptor.class);
        } catch (Throwable t) {
            Log.w(TAG, "no frame in the bundle", t);
        }
        if (file == null) {
            return;
        }
        if (view == null || width <= 0 || height <= 0 || !BUSY.compareAndSet(false, true)) {
            close(file);
            return;
        }
        final ParcelFileDescriptor frame = file;
        handler().post(() -> draw(view, frame, width, height, orientation));
    }

    private static synchronized Handler handler() {
        if (sHandler == null) {
            HandlerThread thread = new HandlerThread(TAG);
            thread.start();
            sHandler = new Handler(thread.getLooper());
        }
        return sHandler;
    }

    private static void draw(TextureView view, ParcelFileDescriptor file, int width, int height, int orientation) {
        try {
            byte[] nv21 = new byte[width * height * 3 / 2];
            FileDescriptor fd = file.getFileDescriptor();
            Os.lseek(fd, 0, OsConstants.SEEK_SET);
            int done = 0;
            while (done < nv21.length) {
                int read = Os.read(fd, nv21, done, nv21.length - done);
                if (read <= 0) {
                    break;
                }
                done += read;
            }
            if (done < nv21.length) {
                return;
            }
            ByteArrayOutputStream jpeg = new ByteArrayOutputStream();
            new YuvImage(nv21, ImageFormat.NV21, width, height, null)
                    .compressToJpeg(new Rect(0, 0, width, height), 90, jpeg);
            Bitmap picture = BitmapFactory.decodeByteArray(jpeg.toByteArray(), 0, jpeg.size());
            if (picture == null) {
                return;
            }
            // as the stock app: 0 turns by 180 degrees, 270 by 270, then the picture is mirrored
            Matrix turn = new Matrix();
            if (orientation == 0 || orientation == 270) {
                turn.setRotate(orientation == 0 ? 180f : 270f, picture.getWidth() / 2f, picture.getHeight() / 2f);
            }
            turn.preScale(1f, -1f);
            Bitmap shown = Bitmap.createBitmap(picture, 0, 0, picture.getWidth(), picture.getHeight(), turn, true);
            Canvas canvas = view.lockCanvas();
            if (canvas == null) {
                return;
            }
            try {
                // the whole buffer: the transform of FaceCameraPreview stretches it back to the shape of the picture
                canvas.drawColor(Color.BLACK);
                canvas.drawBitmap(shown, null, new Rect(0, 0, canvas.getWidth(), canvas.getHeight()), PAINT);
            } finally {
                view.unlockCanvasAndPost(canvas);
            }
            if (!sLogged) {
                sLogged = true;
                Log.i(TAG, "first frame drawn: " + width + "x" + height + ", orientation " + orientation);
            }
        } catch (Throwable t) {
            Log.w(TAG, "frame not drawn", t);
        } finally {
            close(file);
            BUSY.set(false);
        }
    }

    private static void close(ParcelFileDescriptor file) {
        try {
            file.close();
        } catch (Throwable ignored) {
            // nothing to do
        }
    }
}
