.class public final Lcom/samsung/android/biometrics/app/setting/raito/FacePreview;
.super Ljava/lang/Object;
.source "FacePreview.java"


# static fields
.field private static final BUSY:Ljava/util/concurrent/atomic/AtomicBoolean;

.field private static final PAINT:Landroid/graphics/Paint;

.field private static final TAG:Ljava/lang/String; = "RaitoFacePreview"

.field private static sHandler:Landroid/os/Handler;

.field private static sLogged:Z


# direct methods
.method static constructor <clinit>()V
    .registers 2

    .line 36
    new-instance v0, Ljava/util/concurrent/atomic/AtomicBoolean;

    invoke-direct {v0}, Ljava/util/concurrent/atomic/AtomicBoolean;-><init>()V

    sput-object v0, Lcom/samsung/android/biometrics/app/setting/raito/FacePreview;->BUSY:Ljava/util/concurrent/atomic/AtomicBoolean;

    .line 37
    new-instance v0, Landroid/graphics/Paint;

    const/4 v1, 0x2

    invoke-direct {v0, v1}, Landroid/graphics/Paint;-><init>(I)V

    sput-object v0, Lcom/samsung/android/biometrics/app/setting/raito/FacePreview;->PAINT:Landroid/graphics/Paint;

    return-void
.end method

.method private constructor <init>()V
    .registers 1

    .line 41
    invoke-direct {p0}, Ljava/lang/Object;-><init>()V

    return-void
.end method

.method private static close(Landroid/os/ParcelFileDescriptor;)V
    .registers 1

    .line 127
    :try_start_0
    invoke-virtual {p0}, Landroid/os/ParcelFileDescriptor;->close()V
    :try_end_0
    .catchall {:try_start_0 .. :try_end_0} :catchall_0

    :catchall_0
    return-void
.end method

.method private static draw(Landroid/view/TextureView;Landroid/os/ParcelFileDescriptor;III)V
    .registers 16

    .line 74
    const-string v0, "RaitoFacePreview"

    mul-int v1, p2, p3

    mul-int/lit8 v1, v1, 0x3

    const/4 v2, 0x0

    :try_start_0
    div-int/lit8 v1, v1, 0x2

    new-array v4, v1, [B

    .line 75
    invoke-virtual {p1}, Landroid/os/ParcelFileDescriptor;->getFileDescriptor()Ljava/io/FileDescriptor;

    move-result-object v3

    .line 76
    sget v5, Landroid/system/OsConstants;->SEEK_SET:I

    const-wide/16 v6, 0x0

    invoke-static {v3, v6, v7, v5}, Landroid/system/Os;->lseek(Ljava/io/FileDescriptor;JI)J

    move v5, v2

    :goto_0
    if-ge v5, v1, :cond_1

    sub-int v6, v1, v5

    .line 79
    invoke-static {v3, v4, v5, v6}, Landroid/system/Os;->read(Ljava/io/FileDescriptor;[BII)I

    move-result v6
    :try_end_0
    .catchall {:try_start_0 .. :try_end_0} :catchall_1

    if-gtz v6, :cond_0

    goto :goto_1

    :cond_0
    add-int/2addr v5, v6

    goto :goto_0

    :cond_1
    :goto_1
    if-ge v5, v1, :cond_2

    .line 120
    :goto_2
    invoke-static {p1}, Lcom/samsung/android/biometrics/app/setting/raito/FacePreview;->close(Landroid/os/ParcelFileDescriptor;)V

    .line 121
    sget-object p0, Lcom/samsung/android/biometrics/app/setting/raito/FacePreview;->BUSY:Ljava/util/concurrent/atomic/AtomicBoolean;

    invoke-virtual {p0, v2}, Ljava/util/concurrent/atomic/AtomicBoolean;->set(Z)V

    return-void

    .line 88
    :cond_2
    :try_start_1
    new-instance v1, Ljava/io/ByteArrayOutputStream;

    invoke-direct {v1}, Ljava/io/ByteArrayOutputStream;-><init>()V

    .line 89
    new-instance v9, Landroid/graphics/YuvImage;

    const/16 v5, 0x11

    const/4 v8, 0x0

    move-object v3, v9

    move v6, p2

    move v7, p3

    invoke-direct/range {v3 .. v8}, Landroid/graphics/YuvImage;-><init>([BIII[I)V

    new-instance v3, Landroid/graphics/Rect;

    invoke-direct {v3, v2, v2, p2, p3}, Landroid/graphics/Rect;-><init>(IIII)V

    const/16 v4, 0x5a

    .line 90
    invoke-virtual {v9, v3, v4, v1}, Landroid/graphics/YuvImage;->compressToJpeg(Landroid/graphics/Rect;ILjava/io/OutputStream;)Z

    .line 91
    invoke-virtual {v1}, Ljava/io/ByteArrayOutputStream;->toByteArray()[B

    move-result-object v3

    invoke-virtual {v1}, Ljava/io/ByteArrayOutputStream;->size()I

    move-result v1

    invoke-static {v3, v2, v1}, Landroid/graphics/BitmapFactory;->decodeByteArray([BII)Landroid/graphics/Bitmap;

    move-result-object v4

    if-nez v4, :cond_3

    goto :goto_2

    .line 96
    :cond_3
    new-instance v9, Landroid/graphics/Matrix;

    invoke-direct {v9}, Landroid/graphics/Matrix;-><init>()V

    if-eqz p4, :cond_4

    const/16 v1, 0x10e

    if-ne p4, v1, :cond_6

    :cond_4
    if-nez p4, :cond_5

    const/high16 v1, 0x43340000    # 180.0f

    goto :goto_3

    :cond_5
    const/high16 v1, 0x43870000    # 270.0f

    .line 98
    :goto_3
    invoke-virtual {v4}, Landroid/graphics/Bitmap;->getWidth()I

    move-result v3

    int-to-float v3, v3

    const/high16 v5, 0x40000000    # 2.0f

    div-float/2addr v3, v5

    invoke-virtual {v4}, Landroid/graphics/Bitmap;->getHeight()I

    move-result v6

    int-to-float v6, v6

    div-float/2addr v6, v5

    invoke-virtual {v9, v1, v3, v6}, Landroid/graphics/Matrix;->setRotate(FFF)V

    :cond_6
    const/high16 v1, 0x3f800000    # 1.0f

    const/high16 v3, -0x40800000    # -1.0f

    .line 100
    invoke-virtual {v9, v1, v3}, Landroid/graphics/Matrix;->preScale(FF)Z

    .line 101
    invoke-virtual {v4}, Landroid/graphics/Bitmap;->getWidth()I

    move-result v7

    invoke-virtual {v4}, Landroid/graphics/Bitmap;->getHeight()I

    move-result v8

    const/4 v10, 0x1

    const/4 v5, 0x0

    const/4 v6, 0x0

    invoke-static/range {v4 .. v10}, Landroid/graphics/Bitmap;->createBitmap(Landroid/graphics/Bitmap;IIIILandroid/graphics/Matrix;Z)Landroid/graphics/Bitmap;

    move-result-object v1

    .line 102
    invoke-virtual {p0}, Landroid/view/TextureView;->lockCanvas()Landroid/graphics/Canvas;

    move-result-object v3
    :try_end_1
    .catchall {:try_start_1 .. :try_end_1} :catchall_1

    if-nez v3, :cond_7

    goto :goto_2

    :cond_7
    const/high16 v4, -0x1000000

    .line 108
    :try_start_2
    invoke-virtual {v3, v4}, Landroid/graphics/Canvas;->drawColor(I)V

    .line 109
    new-instance v4, Landroid/graphics/Rect;

    invoke-virtual {v3}, Landroid/graphics/Canvas;->getWidth()I

    move-result v5

    invoke-virtual {v3}, Landroid/graphics/Canvas;->getHeight()I

    move-result v6

    invoke-direct {v4, v2, v2, v5, v6}, Landroid/graphics/Rect;-><init>(IIII)V

    sget-object v5, Lcom/samsung/android/biometrics/app/setting/raito/FacePreview;->PAINT:Landroid/graphics/Paint;

    const/4 v6, 0x0

    invoke-virtual {v3, v1, v6, v4, v5}, Landroid/graphics/Canvas;->drawBitmap(Landroid/graphics/Bitmap;Landroid/graphics/Rect;Landroid/graphics/Rect;Landroid/graphics/Paint;)V
    :try_end_2
    .catchall {:try_start_2 .. :try_end_2} :catchall_0

    .line 111
    :try_start_3
    invoke-virtual {p0, v3}, Landroid/view/TextureView;->unlockCanvasAndPost(Landroid/graphics/Canvas;)V

    .line 113
    sget-boolean p0, Lcom/samsung/android/biometrics/app/setting/raito/FacePreview;->sLogged:Z

    if-nez p0, :cond_8

    const/4 p0, 0x1

    .line 114
    sput-boolean p0, Lcom/samsung/android/biometrics/app/setting/raito/FacePreview;->sLogged:Z

    .line 115
    new-instance p0, Ljava/lang/StringBuilder;

    invoke-direct {p0}, Ljava/lang/StringBuilder;-><init>()V

    const-string v1, "first frame drawn: "

    invoke-virtual {p0, v1}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    invoke-virtual {p0, p2}, Ljava/lang/StringBuilder;->append(I)Ljava/lang/StringBuilder;

    const-string p2, "x"

    invoke-virtual {p0, p2}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    invoke-virtual {p0, p3}, Ljava/lang/StringBuilder;->append(I)Ljava/lang/StringBuilder;

    const-string p2, ", orientation "

    invoke-virtual {p0, p2}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    invoke-virtual {p0, p4}, Ljava/lang/StringBuilder;->append(I)Ljava/lang/StringBuilder;

    invoke-virtual {p0}, Ljava/lang/StringBuilder;->toString()Ljava/lang/String;

    move-result-object p0

    invoke-static {v0, p0}, Landroid/util/Log;->i(Ljava/lang/String;Ljava/lang/String;)I

    goto :goto_4

    :catchall_0
    move-exception p2

    .line 111
    invoke-virtual {p0, v3}, Landroid/view/TextureView;->unlockCanvasAndPost(Landroid/graphics/Canvas;)V

    .line 112
    throw p2
    :try_end_3
    .catchall {:try_start_3 .. :try_end_3} :catchall_1

    :catchall_1
    move-exception p0

    .line 118
    :try_start_4
    const-string p2, "frame not drawn"

    invoke-static {v0, p2, p0}, Landroid/util/Log;->w(Ljava/lang/String;Ljava/lang/String;Ljava/lang/Throwable;)I
    :try_end_4
    .catchall {:try_start_4 .. :try_end_4} :catchall_2

    .line 120
    :cond_8
    :goto_4
    invoke-static {p1}, Lcom/samsung/android/biometrics/app/setting/raito/FacePreview;->close(Landroid/os/ParcelFileDescriptor;)V

    .line 121
    sget-object p0, Lcom/samsung/android/biometrics/app/setting/raito/FacePreview;->BUSY:Ljava/util/concurrent/atomic/AtomicBoolean;

    invoke-virtual {p0, v2}, Ljava/util/concurrent/atomic/AtomicBoolean;->set(Z)V

    return-void

    :catchall_2
    move-exception p0

    .line 120
    invoke-static {p1}, Lcom/samsung/android/biometrics/app/setting/raito/FacePreview;->close(Landroid/os/ParcelFileDescriptor;)V

    .line 121
    sget-object p1, Lcom/samsung/android/biometrics/app/setting/raito/FacePreview;->BUSY:Ljava/util/concurrent/atomic/AtomicBoolean;

    invoke-virtual {p1, v2}, Ljava/util/concurrent/atomic/AtomicBoolean;->set(Z)V

    .line 122
    throw p0
.end method

.method public static frame(Landroid/view/TextureView;IIILandroid/os/Bundle;)V
    .registers 14

    const/4 v0, 0x0

    if-nez p4, :cond_0

    goto :goto_0

    .line 48
    :cond_0
    :try_start_0
    const-string v1, "memoryfile_descriptor"

    const-class v2, Landroid/os/ParcelFileDescriptor;

    invoke-virtual {p4, v1, v2}, Landroid/os/Bundle;->getParcelable(Ljava/lang/String;Ljava/lang/Class;)Ljava/lang/Object;

    move-result-object p4

    check-cast p4, Landroid/os/ParcelFileDescriptor;
    :try_end_0
    .catchall {:try_start_0 .. :try_end_0} :catchall_0

    move-object v0, p4

    :goto_0
    move-object v5, v0

    goto :goto_1

    :catchall_0
    move-exception p4

    .line 50
    const-string v1, "RaitoFacePreview"

    const-string v2, "no frame in the bundle"

    invoke-static {v1, v2, p4}, Landroid/util/Log;->w(Ljava/lang/String;Ljava/lang/String;Ljava/lang/Throwable;)I

    goto :goto_0

    :goto_1
    if-nez v5, :cond_1

    return-void

    :cond_1
    if-eqz p0, :cond_3

    if-lez p1, :cond_3

    if-lez p2, :cond_3

    .line 55
    sget-object p4, Lcom/samsung/android/biometrics/app/setting/raito/FacePreview;->BUSY:Ljava/util/concurrent/atomic/AtomicBoolean;

    const/4 v0, 0x0

    const/4 v1, 0x1

    invoke-virtual {p4, v0, v1}, Ljava/util/concurrent/atomic/AtomicBoolean;->compareAndSet(ZZ)Z

    move-result p4

    if-nez p4, :cond_2

    goto :goto_2

    .line 60
    :cond_2
    invoke-static {}, Lcom/samsung/android/biometrics/app/setting/raito/FacePreview;->handler()Landroid/os/Handler;

    move-result-object p4

    new-instance v0, Lcom/samsung/android/biometrics/app/setting/raito/FacePreview$$ExternalSyntheticLambda0;

    move-object v3, v0

    move-object v4, p0

    move v6, p1

    move v7, p2

    move v8, p3

    invoke-direct/range {v3 .. v8}, Lcom/samsung/android/biometrics/app/setting/raito/FacePreview$$ExternalSyntheticLambda0;-><init>(Landroid/view/TextureView;Landroid/os/ParcelFileDescriptor;III)V

    invoke-virtual {p4, v0}, Landroid/os/Handler;->post(Ljava/lang/Runnable;)Z

    return-void

    .line 56
    :cond_3
    :goto_2
    invoke-static {v5}, Lcom/samsung/android/biometrics/app/setting/raito/FacePreview;->close(Landroid/os/ParcelFileDescriptor;)V

    return-void
.end method

.method private static declared-synchronized handler()Landroid/os/Handler;
    .registers 3

    const-class v0, Lcom/samsung/android/biometrics/app/setting/raito/FacePreview;

    monitor-enter v0

    .line 64
    :try_start_0
    sget-object v1, Lcom/samsung/android/biometrics/app/setting/raito/FacePreview;->sHandler:Landroid/os/Handler;

    if-nez v1, :cond_0

    .line 65
    new-instance v1, Landroid/os/HandlerThread;

    const-string v2, "RaitoFacePreview"

    invoke-direct {v1, v2}, Landroid/os/HandlerThread;-><init>(Ljava/lang/String;)V

    .line 66
    invoke-virtual {v1}, Landroid/os/HandlerThread;->start()V

    .line 67
    new-instance v2, Landroid/os/Handler;

    invoke-virtual {v1}, Landroid/os/HandlerThread;->getLooper()Landroid/os/Looper;

    move-result-object v1

    invoke-direct {v2, v1}, Landroid/os/Handler;-><init>(Landroid/os/Looper;)V

    sput-object v2, Lcom/samsung/android/biometrics/app/setting/raito/FacePreview;->sHandler:Landroid/os/Handler;

    .line 69
    :cond_0
    sget-object v1, Lcom/samsung/android/biometrics/app/setting/raito/FacePreview;->sHandler:Landroid/os/Handler;
    :try_end_0
    .catchall {:try_start_0 .. :try_end_0} :catchall_0

    monitor-exit v0

    return-object v1

    :catchall_0
    move-exception v1

    monitor-exit v0

    throw v1
.end method

.method static synthetic lambda$frame$0(Landroid/view/TextureView;Landroid/os/ParcelFileDescriptor;III)V
    .registers 5

    .line 60
    invoke-static {p0, p1, p2, p3, p4}, Lcom/samsung/android/biometrics/app/setting/raito/FacePreview;->draw(Landroid/view/TextureView;Landroid/os/ParcelFileDescriptor;III)V

    return-void
.end method
