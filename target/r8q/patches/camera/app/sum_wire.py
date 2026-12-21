#!/usr/bin/env python3
"""Compares what the camera and the motion photo service send each other: for every class of the media library
(SUM) and of com.samsung.android.motionphoto present in both decoded apps, the methods that read or write a
Parcel (calls, fields, branches; logging left out) and the Serializable and enum classes (constants, fields,
serialVersionUID). Prints SAME or DIFFERENT for each and lists Parcelable or Serializable classes only one side
has. Look at every DIFFERENT and at every class only one side has before adding a pair to device.json.

    sum_wire.py <decoded SamsungCamera.apk> <decoded MotionPhoto.apk>
"""
import difflib
import glob
import re
import sys


def classes(root, prefixes):
    found = {}
    for prefix, short in prefixes:
        for path in glob.glob(root + "/smali*/" + prefix + "/**/*.smali", recursive=True):
            with open(path, encoding="utf-8") as f:
                found[short + "/" + path.split("/" + prefix + "/", 1)[1][:-6]] = f.read()
    return found


def plain(text):
    return re.sub(r"com/samsung/(vcore|android)/sum", "SUM", text).replace("com/samsung/vcore/platform/SLog", "SUM/core/SLog")


def steps(body):
    found = []
    for line in body.splitlines():
        line = line.strip()
        if re.match(r"invoke-\S+ ", line):
            found.append(re.sub(r"\{[^}]*\}, ", "", line))
        elif re.match(r"(iget|iput|sget|sput|const-string)\S* ", line):
            found.append(re.sub(r"^(\S+) (([vp]\d+), ?)+", r"\1 ", line))
        elif line.startswith("if-"):
            found.append(line.split(" ")[0])
    found = [re.sub(r"LSUM/core/[a-z]+/[a-z]{1,2};", "LSUM/lambda;", plain(x)) for x in found]
    return [x for x in found if "SLog;" not in x and "StringBuilder" not in x]


def parcel_methods(text):
    return {plain(head.split(" ")[-1]): steps(body)
            for head, body in re.findall(r"^\.method ([^\n]*)\n(.*?)^\.end method", text, re.M | re.S)
            if "Landroid/os/Parcel;" in head.split(" ")[-1] or "createFromParcel" in head}


def serial(text):
    return ".implements Ljava/io/Serializable;" in text or re.search(r"^\.super Ljava/lang/Enum;", text, re.M)


def shape(text):
    return (re.findall(r"^\.field public static final enum (\w+):", text, re.M),
            [plain(x) for x in re.findall(r"^\.field ((?!.*static).*)$", text, re.M)],
            re.findall(r"serialVersionUID:J = (\S+)", text))


def main(camera, service):
    a = classes(camera, [("com/samsung/vcore/sum", "SUM"), ("com/samsung/android/sum", "SUM"),
                         ("com/samsung/android/motionphoto", "MP")])
    b = classes(service, [("com/samsung/vcore/sum", "SUM"), ("com/samsung/android/sum", "SUM"),
                          ("com/samsung/android/motionphoto", "MP")])
    different = 0
    for name in sorted(set(a) & set(b)):
        x, y = parcel_methods(a[name]), parcel_methods(b[name])
        for method in sorted(set(x) | set(y)):
            if x.get(method) == y.get(method):
                print("SAME       %-55s %s" % (name, method))
                continue
            different += 1
            print("DIFFERENT  %-55s %s" % (name, method))
            for line in list(difflib.unified_diff(y.get(method) or ["(none)"], x.get(method) or ["(none)"],
                                                  "service", "camera", lineterm="", n=1))[2:40]:
                print("           " + line[:170])
        if serial(a[name]) or serial(b[name]):
            sa, sb = shape(a[name]), shape(b[name])
            if sa == sb:
                print("SAME       %-55s (Serializable)" % name)
            else:
                different += 1
                print("DIFFERENT  %-55s camera %s %s %s | service %s %s %s" % (
                    name, sorted(set(sa[0]) - set(sb[0])), sa[1][:4], sa[2], sorted(set(sb[0]) - set(sa[0])), sb[1][:4], sb[2]))
    for side, mine, other in (("camera", a, b), ("service", b, a)):
        only = [n for n in sorted(set(mine) - set(other)) if parcel_methods(mine[n]) or serial(mine[n])]
        print("\nParcelable or Serializable only in the %s: %d" % (side, len(only)))
        for name in only:
            print("    " + name)
    print("\n%d differences" % different)
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:3]) if len(sys.argv) == 3 else print(__doc__) or 2)
