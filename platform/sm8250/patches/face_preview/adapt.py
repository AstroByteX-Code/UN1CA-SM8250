#!/usr/bin/env python3
"""Face registration preview of BiometricSetting for the HIDL face HAL of the Galaxy S20 Series.

The HAL hands its preview frames to system_server, which passes them on through
FaceManager.EnrollmentCallback.onImageProcessed; BiometricSetting of the source firmware does not override it and
waits for the HAL to draw into the preview surface, which this HAL never does (black preview). The callback of the
registration screen gets onImageProcessed, which hands the frame to FacePreview (src/FacePreview.java), and that
draws it into the preview TextureView. Everything is found through framework types and the field the screen
passes to FaceManager.enroll; a shape that does not match stops the build.
"""
import glob
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PACKAGE = "com/samsung/android/biometrics/app/setting/face/"
CALLBACK = "Landroid/hardware/face/FaceManager$EnrollmentCallback;"
METHOD = "onImageProcessed([BIIIILandroid/os/Bundle;)V"
HELPER = "Lcom/samsung/android/biometrics/app/setting/raito/FacePreview;"


def fail(message):
    print("face_preview/adapt.py: " + message, file=sys.stderr)
    sys.exit(1)


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def main(root):
    if not os.path.isfile(os.path.join(root, "apktool.yml")):
        fail("not an apktool tree: " + root)
    dexes = sorted(d for d in os.listdir(root) if re.fullmatch(r"smali(_classes\d+)?", d))

    def find(descriptor):
        found = [p for d in dexes for p in [os.path.join(root, d, descriptor[1:-1] + ".smali")] if os.path.isfile(p)]
        if len(found) != 1:
            fail("class %s: %d files" % (descriptor, len(found)))
        return found[0]

    callbacks = [p for d in dexes for p in glob.glob(os.path.join(root, d, PACKAGE, "*.smali"))
                 if re.search(r"^\.super %s$" % re.escape(CALLBACK), read(p), re.M)]
    if len(callbacks) != 1:
        fail("face enrollment callbacks: %s" % callbacks)
    path = callbacks[0]
    text = read(path)
    if re.search(r"^\.method [^\n]* %s$" % re.escape(METHOD), text, re.M):
        print("    the app handles the frames itself, nothing to do")
        return 0
    name = re.search(r"^\.class [^\n]*?(L\S+;)$", text, re.M).group(1)

    # the screen: outer class of the callback, with the TextureView it passes to FaceManager.enroll
    outer = re.findall(r"^\.field [^\n]*synthetic (\S+):(L%s[^;$]+;)$" % re.escape(PACKAGE), text, re.M)
    if len(outer) != 1:
        fail("%s: outer class %s" % (name, outer))
    field, screen = outer[0]
    screen_text = read(find(screen))
    views = re.findall(r"^\.field [^\n]*?(\w+):Landroid/view/TextureView;$", screen_text, re.M)
    if len(views) != 1:
        fail("%s: TextureView fields %s" % (screen, views))
    view = views[0]
    enroll = re.search(r"^\.method [^\n]*\n(?:(?!^\.end method).)*?iput-object (\w+), \w+, %s->%s:Landroid/view/TextureView;"
                       r"(?:(?!^\.end method).)*?Landroid/hardware/face/FaceManager;->enroll\("
                       % (re.escape(screen), view), screen_text, re.M | re.S)
    if not enroll:
        fail("%s does not pass %s to FaceManager.enroll" % (screen, view))

    text = text.rstrip("\n") + "\n\n" + """\
# Frames of the HIDL face HAL of the S20 Series: FacePreview draws them into the preview, see face_preview/adapt.py.
.method public final onImageProcessed([BIIIILandroid/os/Bundle;)V
    .locals 1

    iget-object v0, p0, {name}->{field}:{screen}

    iget-object v0, v0, {screen}->{view}:Landroid/view/TextureView;

    invoke-static {{v0, p2, p3, p4, p6}}, {helper}->frame(Landroid/view/TextureView;IIILandroid/os/Bundle;)V

    return-void
.end method
""".format(name=name, field=field, screen=screen, view=view, helper=HELPER)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)

    source = os.path.join(HERE, "smali")
    for base, _dirs, files in os.walk(source):
        for file in files:
            target = os.path.join(root, "smali", os.path.relpath(os.path.join(base, file), source))
            if os.path.exists(target):
                fail("already adapted: " + target)
            os.makedirs(os.path.dirname(target), exist_ok=True)
            shutil.copyfile(os.path.join(base, file), target)
    print("    %s draws the frames into %s->%s" % (name, screen, view))
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        fail("usage: adapt.py <decoded BiometricSetting.apk>")
    sys.exit(main(sys.argv[1]))
