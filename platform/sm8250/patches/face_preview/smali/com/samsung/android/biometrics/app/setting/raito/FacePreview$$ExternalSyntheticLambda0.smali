.class public final synthetic Lcom/samsung/android/biometrics/app/setting/raito/FacePreview$$ExternalSyntheticLambda0;
.super Ljava/lang/Object;
.source "D8$$SyntheticClass"

# interfaces
.implements Ljava/lang/Runnable;


# instance fields
.field public final synthetic f$0:Landroid/view/TextureView;

.field public final synthetic f$1:Landroid/os/ParcelFileDescriptor;

.field public final synthetic f$2:I

.field public final synthetic f$3:I

.field public final synthetic f$4:I


# direct methods
.method public synthetic constructor <init>(Landroid/view/TextureView;Landroid/os/ParcelFileDescriptor;III)V
    .registers 6

    .line 0
    invoke-direct {p0}, Ljava/lang/Object;-><init>()V

    iput-object p1, p0, Lcom/samsung/android/biometrics/app/setting/raito/FacePreview$$ExternalSyntheticLambda0;->f$0:Landroid/view/TextureView;

    iput-object p2, p0, Lcom/samsung/android/biometrics/app/setting/raito/FacePreview$$ExternalSyntheticLambda0;->f$1:Landroid/os/ParcelFileDescriptor;

    iput p3, p0, Lcom/samsung/android/biometrics/app/setting/raito/FacePreview$$ExternalSyntheticLambda0;->f$2:I

    iput p4, p0, Lcom/samsung/android/biometrics/app/setting/raito/FacePreview$$ExternalSyntheticLambda0;->f$3:I

    iput p5, p0, Lcom/samsung/android/biometrics/app/setting/raito/FacePreview$$ExternalSyntheticLambda0;->f$4:I

    return-void
.end method


# virtual methods
.method public final run()V
    .registers 5

    .line 0
    iget-object v0, p0, Lcom/samsung/android/biometrics/app/setting/raito/FacePreview$$ExternalSyntheticLambda0;->f$0:Landroid/view/TextureView;

    iget-object v1, p0, Lcom/samsung/android/biometrics/app/setting/raito/FacePreview$$ExternalSyntheticLambda0;->f$1:Landroid/os/ParcelFileDescriptor;

    iget v2, p0, Lcom/samsung/android/biometrics/app/setting/raito/FacePreview$$ExternalSyntheticLambda0;->f$2:I

    iget v3, p0, Lcom/samsung/android/biometrics/app/setting/raito/FacePreview$$ExternalSyntheticLambda0;->f$3:I

    iget p0, p0, Lcom/samsung/android/biometrics/app/setting/raito/FacePreview$$ExternalSyntheticLambda0;->f$4:I

    invoke-static {v0, v1, v2, v3, p0}, Lcom/samsung/android/biometrics/app/setting/raito/FacePreview;->lambda$frame$0(Landroid/view/TextureView;Landroid/os/ParcelFileDescriptor;III)V

    return-void
.end method
