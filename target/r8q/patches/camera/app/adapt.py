#!/usr/bin/env python3
"""Fit the One UI 9 Samsung Camera app (S23 "hal3-release" build) to the Galaxy S20 FE.

Works on an apktool-decoded SamsungCamera.apk. The app is shrunk by R8, so class, method and field names
change with every release and nothing here relies on them: every name is looked up through things R8 cannot
rename (enum constants, log messages, framework types, metadata keys). A step that does not find exactly
what it expects stops the build, so a half adapted camera is never shipped.

Every patched class moves to a new classesN.dex together with the helper class, because the stock dex files
sit at the 65536 method limit.

Device data (resolution numbers, aliases, icons) is in device.json, the reasons are next to each step.
"""
import argparse
import glob
import json
import os
import re
import shutil
import struct
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
HELPER = "Lcom/sec/android/app/camera/raito/DeviceCompat;"
CORE2 = "Lcom/samsung/android/camera/core2/"
CAM_CAPABILITY = CORE2 + "CamCapability;"
FEATURE_CAPABILITY = CORE2 + "local/capability/FeatureCapability;"
AVAILABLE_FEATURE = CORE2 + "local/capability/AvailableFeature;"
CAPTURE_RESULT_KEYS = CORE2 + "local/vendorkey/SemCaptureResult;"
PARAMETERS = CORE2 + "container/DeviceConfiguration$Parameters;"
PIC_CONFIG = CORE2 + "container/PicCbImgSizeConfig;"
NODE_VERSION = CORE2 + "node/NodeFeature$NodeFeatureVersion;"
SIZE = "Landroid/util/Size;"
PAIR = "Landroid/util/Pair;"
REG = r"[vp]\d+"


class AdaptError(Exception):
    pass


def need(condition, message):
    if not condition:
        raise AdaptError(message)


def log(message):
    print("    " + message)


def esc(text):
    return re.escape(text)


# ---------------------------------------------------------------------------------------------- smali tree


class SmaliClass:
    def __init__(self, path):
        self.path = path
        with open(path, encoding="utf-8") as f:
            self.text = f.read()
        self.name = re.search(r"^\.class [^\n]*?(L\S+;)$", self.text, re.M).group(1)
        self.changed = False

    @property
    def super_name(self):
        return re.search(r"^\.super (L\S+;)$", self.text, re.M).group(1)

    def methods(self):
        for m in re.finditer(r"^\.method ([^\n]*)\n(.*?)^\.end method", self.text, re.M | re.S):
            yield m

    def method(self, signature):
        """The one method whose header ends with the signature, e.g. onCreate()V."""
        found = [m for m in self.methods() if m.group(1).split(" ")[-1] == signature]
        need(len(found) == 1, "%s: %d methods %s" % (self.name, len(found), signature))
        return found[0]

    def method_around(self, position):
        for m in self.methods():
            if m.start() <= position < m.end():
                return m
        raise AdaptError("%s: no method at offset %d" % (self.name, position))

    def edit(self, start, end, new):
        self.text = self.text[:start] + new + self.text[end:]
        self.changed = True

    def replace_once(self, old, new):
        need(self.text.count(old) == 1, "%s: %d times %r" % (self.name, self.text.count(old), old[:90]))
        self.text = self.text.replace(old, new)
        self.changed = True

    def make_public(self, member):
        """Members the helper uses must be public; R8 nearly always did that already."""
        m = re.search(r"^\.(?:field|method) ([^\n]*?)(%s)" % esc(member), self.text, re.M)
        need(m, "%s: no member %s" % (self.name, member))
        flags = m.group(1)
        if "public" not in flags.split():
            kept = " ".join(x for x in flags.split() if x not in ("private", "protected"))
            self.edit(m.start(1), m.end(1), ("public " + kept).strip() + " ")


class App:
    def __init__(self, root, literals):
        self.root = root
        need(os.path.isfile(os.path.join(root, "apktool.yml")), "not an apktool tree: " + root)
        dirs = [d for d in os.listdir(root) if re.fullmatch(r"smali(_classes\d+)?", d)]
        self.dex = sorted(dirs, key=lambda d: int(d[13:] or 1))
        need(self.dex and self.dex[0] == "smali", "no smali in " + root)
        self.loaded = {}
        self.hits = {}
        self.scan(literals)

    def files(self):
        for d in self.dex:
            for base, _dirs, files in os.walk(os.path.join(self.root, d)):
                for name in files:
                    path = os.path.join(base, name)
                    with open(path, "rb") as f:
                        yield path, f.read()

    def scan(self, literals):
        wanted = [(x, x.encode()) for x in literals if x not in self.hits]
        self.hits.update((x, []) for x, _raw in wanted)
        for path, data in self.files():
            for text, raw in wanted:
                if raw in data:
                    self.hits[text].append(path)

    def matching(self, pattern):
        """Classes whose file matches a regular expression."""
        raw = re.compile(pattern.encode())
        return [self.load(path) for path, data in self.files() if raw.search(data)]

    def load(self, path):
        if path not in self.loaded:
            self.loaded[path] = SmaliClass(path)
        return self.loaded[path]

    def cls(self, descriptor):
        for d in self.dex:
            path = os.path.join(self.root, d, descriptor[1:-1] + ".smali")
            if os.path.isfile(path):
                return self.load(path)
        raise AdaptError("class not found: " + descriptor)

    def having(self, literal, *also):
        if literal not in self.hits:
            self.scan([literal])
        found = [self.load(p) for p in sorted(self.hits[literal])]
        return [c for c in found if all(a in c.text for a in also)]

    def only(self, literal, *also):
        found = self.having(literal, *also)
        need(len(found) == 1, "%d classes with %r %s: %s" % (
            len(found), literal, also, " ".join(c.name for c in found[:6])))
        return found[0]

    def save(self, helper_text):
        """Write the changed classes and the helper to a new dex."""
        new_dex = "smali_classes%d" % (len(self.dex) + 1)
        moved = 0
        for c in self.loaded.values():
            if not c.changed:
                continue
            target = os.path.join(self.root, new_dex, c.name[1:-1] + ".smali")
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with open(target, "w", encoding="utf-8") as f:
                f.write(c.text)
            os.remove(c.path)
            moved += 1
        target = os.path.join(self.root, new_dex, HELPER[1:-1] + ".smali")
        os.makedirs(os.path.dirname(target), exist_ok=True)
        need(not os.path.exists(target), "already adapted: " + target)
        with open(target, "w", encoding="utf-8") as f:
            f.write(helper_text)
        log("%d patched classes and the helper are in %s" % (moved, new_dex))

    def class_names(self):
        """Internal names (a/b/C) of all classes; apktool names every file after its class."""
        names = set()
        for d in self.dex:
            top = os.path.join(self.root, d)
            for base, _dirs, files in os.walk(top):
                for name in files:
                    if name.endswith(".smali"):
                        names.add(os.path.relpath(os.path.join(base, name), top)[:-6].replace(os.sep, "/"))
        return names

    def texts(self):
        """(path, text) of every class, the edited text where a step changed it."""
        for path, data in self.files():
            yield path, self.loaded[path].text if path in self.loaded else data.decode("utf-8")

    def rename(self, prefix, renamed):
        """Moves classes to another package: every type descriptor of a renamed class changes, in code,
        signatures, annotations and strings alike, and the file moves within its dex directory. A class a step
        changed stays where it is, save() writes it to the new dex under its new name."""
        pattern = re.compile(r"L(%s[\w/$]*)(?=[;<])" % esc(prefix))
        edited = 0
        for path, data in list(self.files()):
            c = self.loaded.get(path)
            text = c.text if c else data.decode("utf-8")
            new = pattern.sub(lambda m: "L" + renamed.get(m.group(1), m.group(1)), text)
            if new == text:
                continue
            edited += 1
            name = re.search(r"^\.class [^\n]*?(L\S+;)$", new, re.M).group(1)
            if c and c.changed:
                c.text, c.name = new, name
                continue
            dex = os.path.relpath(path, self.root).split(os.sep)[0]
            target = os.path.join(self.root, dex, name[1:-1] + ".smali")
            if target != path:
                need(not os.path.exists(target), "rename target exists: " + target)
                os.makedirs(os.path.dirname(target), exist_ok=True)
                os.remove(path)
            with open(target, "w", encoding="utf-8") as f:
                f.write(new)
            if c:
                del self.loaded[path]
                c.text, c.name, c.path = new, name, target
                self.loaded[target] = c
        self.hits = {}
        return edited


def written_types(text):
    """(offset, register, type or None) for every register write; None means "something else"."""
    result = []
    returns = None
    types = {}
    for m in re.finditer(r"^    ([a-z][\w/-]*)(?: ([^\n]*))?$", text, re.M):
        op, args = m.group(1), m.group(2) or ""
        if op.startswith("invoke"):
            returns = args.rsplit(")", 1)[-1]
            continue
        if op.startswith(("iput", "sput", "aput", "if-", "return", "goto", "throw", "monitor", "fill-array",
                          "packed-switch", "sparse-switch", "nop", "filled-new")):
            continue
        first = re.match(REG, args)
        if not first:
            continue
        register = first.group(0)
        kind = None
        if op == "move-result-object":
            kind = returns
        elif op in ("iget-object", "sget-object"):
            kind = args.rsplit(":", 1)[-1]
        elif op in ("check-cast", "new-instance"):
            kind = args.rsplit(", ", 1)[-1]
        elif op.startswith("move-object"):
            kind = types.get(args.split(", ")[1])
        types[register] = kind
        result.append((m.start(), register, kind))
        if "wide" in op or op.endswith(("-long", "-double")):
            types[register[0] + str(int(register[1:]) + 1)] = None
            result.append((m.start(), register[0] + str(int(register[1:]) + 1), None))
    return result


def register_holding(method_text, position, wanted):
    """A register that holds one of the wanted types at the position and nothing else in the method."""
    writes = written_types(method_text)
    last = {}
    for offset, register, kind in writes:
        if offset < position:
            last[register] = kind
    for register, kind in last.items():
        if kind in wanted and all(k in wanted for _o, r, k in writes if r == register):
            return register
    for register, kind in last.items():  # reused register: the last write before the position decides
        if kind in wanted:
            return register
    return None


def call(register, method):
    return "    invoke-static/range {%s .. %s}, %s\n\n" % (register, register, method)


def dex_classes(data):
    """Descriptors of the classes a dex file defines (header, string, type and class tables only)."""
    strings_off, types_n, types_off = struct.unpack_from("<I2I", data, 0x3C)
    defs_n, defs_off = struct.unpack_from("<2I", data, 0x60)
    names = set()
    for i in range(defs_n):
        type_index = struct.unpack_from("<I", data, defs_off + 32 * i)[0]
        string_index = struct.unpack_from("<I", data, types_off + 4 * type_index)[0]
        at = struct.unpack_from("<I", data, strings_off + 4 * string_index)[0]
        while data[at] & 0x80:  # uleb128 length in UTF-16 units, not needed
            at += 1
        names.add(data[at + 1:data.index(b"\0", at + 1)].decode("utf-8", "replace"))
    need(len(names) == defs_n and types_n, "dex class table")
    return names


def apk_classes(apk):
    with zipfile.ZipFile(apk) as z:
        names = set()
        for n in z.namelist():
            if re.fullmatch(r"classes\d*\.dex", n):
                names |= dex_classes(z.read(n))
        return names, z.namelist()


def mangle(name):
    """JNI name of a class, method or argument list (a/b/C, method, [BI)."""
    special = {"/": "_", "_": "_1", ";": "_2", "[": "_3"}
    return "".join(special.get(ch) or (ch if ch.isalnum() and ord(ch) < 128 else "_0%04x" % ord(ch)) for ch in name)


def members(text):
    """{name:type or name(args)return: access flags} of a smali class."""
    found = {}
    for m in re.finditer(r"^\.(field|method) ([^\n]*)$", text, re.M):
        words = m.group(2).split(" = ")[0].split()
        found[words[-1]] = set(words[:-1])
    return found


# --------------------------------------------------------------------------------------------------- steps


class Adapter:
    LITERALS = [
        '"getResolution : argument is invalid - "',
        "->RESOLUTION_7296X5472:",
        "enum FRONT_CAMERA_PICTURE_RATIO:",
        '"BACK_SUPER_RESOLUTION_CAMERA_ID"',
        "->FRONT_CAMERA_PICTURE_SIZE_TOGGLE_MENU:",
        '"getSensorCropResolution : Argument is wrong = "',
        '"setLiveHdr : Returned because it is not supported current device."',
        "->AF_TRANSITION_SPEED_PHOTO:",
        "<init>(" + PARAMETERS + ")V",
        '"samsung.android.control.textDetectionInfo"',
        "TextDetectionInfoCallbackForwarder;",
        "/sum/core/filter/EncoderFilter;",
        "Landroid/util/SparseIntArray;->put(II)V",
    ]

    def __init__(self, root, xml, vendor_libs, system, device):
        self.device = device
        self.vendor_libs = [x for x in vendor_libs.split(",") if x]
        self.system = system
        self.root = root
        with open(os.path.join(root, "apktool.yml"), encoding="utf-8") as f:
            metadata = f.read()
        version = re.search(r"^\s*versionName: ([^\n]+)$", metadata, re.M)
        need(version, "camera versionName in apktool.yml")
        self.app_version = version.group(1)
        with open(xml, encoding="utf-8") as f:
            self.xml = f.read()
        modes = set(re.findall(r'(?:back|front)="([^"]+)"', self.xml))
        self.modes = {'"%s"' % m for m in modes if m}
        literals = self.LITERALS + sorted(self.modes) + list(device["framework_gaps"])
        self.app = App(root, literals)
        self.names = {"HELPER": HELPER}
        self.helper = open(os.path.join(HERE, "DeviceCompat.smali.in"), encoding="utf-8").read()

    # -- lookups shared by several steps

    def lookup(self):
        app, n = self.app, self.names
        res = app.only('"getResolution : argument is invalid - "', "enum RESOLUTION_")
        n["RES"] = res.name
        keys = app.only("enum FRONT_CAMERA_PICTURE_RATIO:", "enum HDR_ENABLED:")
        n["KEY"] = keys.name

        # settings object: the class whose method (KEY)I is used with the HDR switch
        hdr = app.only('"setLiveHdr : Returned because it is not supported current device."')
        get = re.search(r"invoke-(?:virtual|interface) \{%s, %s\}, (L\S+;)->(\w+)\(%s\)I"
                        % (REG, REG, esc(keys.name)), hdr.text)
        if get:
            n["SETTINGS"], n["GET"] = get.group(1), get.group(2)
        else:
            get = re.search(r"sget-object (%s), %s->HDR_ENABLED:.*?"
                            r"invoke-(?:virtual|interface) \{%s, \1\}, (L\S+;)->(\w+)\(%s\)I"
                            % (REG, esc(keys.name), REG, esc(keys.name)), hdr.text, re.S)
            need(get, "settings getter next to HDR_ENABLED")
            n["SETTINGS"], n["GET"] = get.group(2), get.group(3)

        # capability wrapper and its CamCapability field, same place
        m = re.search(r"iget-object %s, %s, (L\S+;)->(\w+):%s" % (REG, REG, esc(CAM_CAPABILITY)),
                      hdr.text[get.end():])
        if m:
            n["CAPABILITY"], n["CAMCAP_FIELD"] = m.group(1), m.group(2)
        else:
            capability = app.having(CAM_CAPABILITY)
            wrappers = [c for c in capability
                        if ".implements Lcom/sec/android/app/camera/engine/interfaces/Capability;" in c.text]
            fields = [(c, re.search(r"^\.field [^\n]*?(\w+):%s" % esc(CAM_CAPABILITY), c.text, re.M))
                      for c in wrappers]
            fields = [(c, field) for c, field in fields if field]
            need(len(fields) == 1, "camera capability wrapper: %s" % [c.name for c, _field in fields])
            n["CAPABILITY"], n["CAMCAP_FIELD"] = fields[0][0].name, fields[0][1].group(1)

        # String read(String key) of the camera-feature.xml loader
        key = '"BACK_SUPER_RESOLUTION_CAMERA_ID"'
        feature_reader = app.only(key).text
        m = re.search(r"const-string(?:/jumbo)? (%s), %s\n\n    invoke-static \{\1\}, "
                      r"(L\S+;->\w+\(Ljava/lang/String;\)Ljava/lang/String;)\n" % (REG, key), feature_reader)
        if m:
            n["FEATURE_READ"] = m.group(2)
            n["CAMERA_ID_LOAD"] = (
                '    const-string v1, "BACK_WIDE_CAMERA_ID"\n\n'
                "    invoke-static {v1}, %s\n\n"
                "    move-result-object v1\n\n"
                "    if-eqz v1, :end\n\n"
                % n["FEATURE_READ"]
            )
        else:
            m = re.search(r"const-string(?:/jumbo)? (%s), %s.*?"
                          r"invoke-static \{(%s), \1\}, (L\S+;->\w+\(ILjava/lang/String;\)I)"
                          % (REG, key, REG), feature_reader, re.S)
            need(m, "camera-feature.xml reader")
            n["FEATURE_READ"] = m.group(3)
            self.feature_reader_returns_int = True
            n["CAMERA_ID_LOAD"] = (
                '    const-string v2, "BACK_WIDE_CAMERA_ID"\n\n'
                "    const/4 v3, -0x1\n\n"
                "    invoke-static {v3, v2}, %s\n\n"
                "    move-result v2\n\n"
                "    if-ltz v2, :end\n\n"
                "    invoke-static {v2}, Ljava/lang/Integer;->toString(I)Ljava/lang/String;\n\n"
                "    move-result-object v1\n\n"
                % n["FEATURE_READ"]
            )

        camcap = app.cls(CAM_CAPABILITY)
        m = re.search(r"^\.field [^\n]*?(\w+):%s" % esc(FEATURE_CAPABILITY), camcap.text, re.M)
        need(m, "FeatureCapability field")
        n["FEATURE_FIELD"] = m.group(1)
        features = app.cls(FEATURE_CAPABILITY)
        has = re.findall(r"^\.method [^\n]*?(\w+)\(%s\)Ljava/lang/Boolean;" % esc(AVAILABLE_FEATURE),
                         features.text, re.M)
        ids = re.findall(r"^\.field [^\n]*?(\w+):\[I", features.text, re.M)
        has_available_feature = any(
            os.path.isfile(os.path.join(app.root, dex, AVAILABLE_FEATURE[1:-1] + ".smali"))
            for dex in app.dex
        )
        if has_available_feature:
            need(len(has) == 1 and len(ids) == 1, "FeatureCapability shape: %s %s" % (has, ids))
            n["HAS_FEATURE"], n["FEATURE_IDS"] = has[0], ids[0]
            need("DYNAMIC_SHOT_INFO:" in app.cls(AVAILABLE_FEATURE).text,
                 "AvailableFeature.DYNAMIC_SHOT_INFO")
            n["FEATURE_IDS_LOAD"] = (
                "    sget-object v2, %s->DYNAMIC_SHOT_INFO:%s\n\n"
                "    invoke-virtual {v1, v2}, %s->%s(%s)Ljava/lang/Boolean;\n\n"
                "    iget-object v1, v1, %s->%s:[I\n\n"
                % (AVAILABLE_FEATURE, AVAILABLE_FEATURE, FEATURE_CAPABILITY, n["HAS_FEATURE"],
                   AVAILABLE_FEATURE, FEATURE_CAPABILITY, n["FEATURE_IDS"])
            )
        else:
            getters = [m.group(1).split(" ")[-1] for m in features.methods()
                       if m.group(1).endswith("()[I")]
            need(len(ids) == 1 and len(getters) == 1,
                 "FeatureCapability array loader: %s %s" % (ids, getters))
            n["FEATURE_IDS"] = ids[0]
            n["FEATURE_IDS_LOAD"] = (
                "    invoke-virtual {v1}, %s->%s()[I\n\n"
                "    move-result-object v1\n\n" % (FEATURE_CAPABILITY, getters[0])
            )
            self.feature_reader_returns_int = getattr(self, "feature_reader_returns_int", False)
        live = [m.group(1).split(" ")[-1] for m in camcap.methods() if "->LIVE_HDR_AVAILABLE_MODES:" in m.group(2)]
        if len(live) == 1 and live[0].endswith("()Ljava/lang/Boolean;"):
            self.live_hdr = live[0]
        else:
            capability = app.cls(n["CAPABILITY"])
            method = capability.method("isLiveHdrSupported()Z")
            live = re.findall(r"invoke-virtual \{%s\}, %s->(\w+\(\)Ljava/lang/Boolean;)"
                              % (REG, esc(CAM_CAPABILITY)), method.group(2))
            need(len(live) == 1, "live HDR capability: %s" % live)
            self.live_hdr = live[0]

    # -- steps

    def resolutions(self):
        """The app throws on a size it does not know, and camera-feature.xml of the S20 FE uses sizes that
        Samsung removed together with the older phones. The numbers are fixed in device.json: the app stores
        them in its settings, so they must never change or collide with numbers Samsung adds later."""
        res = self.app.cls(self.names["RES"])
        used = sorted(set(re.findall(r"(?<!\w)(\d{3,5}x\d{3,5})(?!\w)", self.xml)))
        have = set(re.findall(r"^\.field public static final enum RESOLUTION_(\d+X\d+):", res.text, re.M))
        missing = [x for x in used if x.upper() not in have]
        known = self.device["resolutions"]
        need(all(x in known for x in missing), "add to device.json: %s" % [x for x in missing if x not in known])
        self.added = missing
        ctor = re.search(r"invoke-direct/range \{v\d+ \.\. v\d+\}, %s-><init>\(Ljava/lang/String;IIII(L\S+?;)I\)V"
                         % esc(res.name), res.text)
        need(ctor, "resolution constructor")
        ratios = ctor.group(1)
        ratio_text = self.app.cls(ratios).text

        builder = [m for m in res.methods() if "new-array" in m.group(2)
                   and re.search(r"\(\)\[%s$" % esc(res.name), m.group(1))]
        need(len(builder) == 1, "values() builder")
        builder = builder[0]
        size = re.search(r"const/16 (v\d+), (0x[0-9a-f]+)\n\n    new-array \1, \1, \[%s" % esc(res.name), builder.group(2))
        put = re.findall(r"sget-object (v\d+), %s->\w+:%s\n\n    const(?:/4|/16) (v\d+), 0x[0-9a-f]+\n\n"
                         r"    aput-object \1, (v\d+), \2" % (esc(res.name), esc(res.name)), builder.group(2))
        need(size and put, "values() builder shape")
        item, index, array = put[-1]
        first = int(size.group(2), 16)
        used_ids = set(self.resolution_ids(res).values())

        fields, create, add = [], [], []
        locals_line = re.search(r"\.method static constructor <clinit>\(\)V\n    \.locals (\d+)\n", res.text)
        need(locals_line, "resolution <clinit>")
        base = int(locals_line.group(1))
        for i, x in enumerate(missing):
            width, height = (int(v) for v in x.split("x"))
            number, ratio = known[x]["id"], known[x]["ratio"]
            need(number not in used_ids and number > 30000, "resolution number %d is taken" % number)
            need("enum %s:" % ratio in ratio_text, "no aspect ratio " + ratio)
            name = "RESOLUTION_%dX%d" % (width, height)
            ref = "%s->%s:%s" % (res.name, name, res.name)
            fields.append(".field public static final enum %s:%s\n\n" % (name, res.name))
            values = ['new-instance v%d, %s' % (base, res.name), 'const-string v%d, "%s"' % (base + 1, name)]
            for k, v in enumerate((first + i, number, width, height)):
                values.append("const/16 v%d, 0x%x" % (base + 2 + k, v))
            values += ["sget-object v%d, %s->%s:%s" % (base + 6, ratios, ratio, ratios),
                       "const/16 v%d, 0x1e" % (base + 7),
                       "invoke-direct/range {v%d .. v%d}, %s-><init>(Ljava/lang/String;IIII%sI)V"
                       % (base, base + 7, res.name, ratios),
                       "sput-object v%d, %s" % (base, ref)]
            create += ["    %s\n\n" % v for v in values]
            add += ["    sget-object %s, %s\n\n" % (item, ref), "    const/16 %s, 0x%x\n\n" % (index, first + i),
                    "    aput-object %s, %s, %s\n\n" % (item, array, index)]
        if not missing:
            return "nothing to add"
        body = builder.group(0)
        new = body.replace("const/16 %s, %s\n" % (size.group(1), size.group(2)),
                           "const/16 %s, 0x%x\n" % (size.group(1), first + len(missing)), 1)
        need(new.count("    return-object %s\n" % array) == 1, "values() builder return")
        new = new.replace("    return-object %s\n" % array, "".join(add) + "    return-object %s\n" % array)
        res.edit(builder.start(), builder.end(), new)
        builder_name = builder.group(1).split(" ")[-1]
        res.replace_once("    invoke-static {}, %s->%s\n" % (res.name, builder_name),
                         "".join(create) + "    invoke-static {}, %s->%s\n" % (res.name, builder_name))
        res.replace_once(locals_line.group(0), locals_line.group(0).replace(
            ".locals %d" % base, ".locals %d" % (base + 8)))
        last = [m for m in re.finditer(r"^\.field public static final enum RESOLUTION_[^\n]*\n\n?", res.text, re.M)][-1]
        res.edit(last.end(), last.end(), "".join(fields))
        return "added " + " ".join(missing)

    @staticmethod
    def resolution_ids(res):
        """{"4032x3024": 64, ...} read from the enum constructor calls."""
        clinit = res.method("<clinit>()V").group(2)
        registers, ids = {}, {}
        for line in clinit.splitlines():
            line = line.strip()
            m = re.match(r"const(?:/4|/16)? (v\d+), (-?0x[0-9a-f]+)$", line)
            if m:
                registers[m.group(1)] = int(m.group(2), 16)
                continue
            m = re.match(r'const-string(?:/jumbo)? (v\d+), "RESOLUTION_(\w+)"$', line)
            if m:
                registers[m.group(1)] = m.group(2).lower()
                continue
            m = re.match(r"move(?:/from16|/16)? (v\d+), (v\d+)$", line)
            if m:
                registers[m.group(1)] = registers.get(m.group(2))
                continue
            m = re.match(r"invoke-direct/range \{v(\d+) \.\. v(\d+)\}, \S+-><init>\(Ljava/lang/String;IIII", line)
            if m:
                a = int(m.group(1))
                name, number = registers.get("v%d" % (a + 1)), registers.get("v%d" % (a + 3))
                if isinstance(name, str) and isinstance(number, int):
                    ids[name] = number
        need(len(ids) > 100, "only %d resolutions decoded" % len(ids))
        return ids

    def high_resolution(self):
        """32 MP front pictures must count as "high resolution"; otherwise the app looks for a cropped
        variant of them and throws. The size gets the class of a known high resolution size."""
        res = self.names["RES"]
        tools = self.app.only('"getSensorCropResolution : Argument is wrong = "')
        done = []
        for size, data in self.device["resolutions"].items():
            like = data.get("high_resolution_like")
            if not like or size not in self.added:
                continue
            pattern = (r"sget-object (v\d+), (L\S+;->\w+):\[I\n\n    sget-object (v\d+), %s->RESOLUTION_%s:%s\n\n"
                       r"    invoke-virtual \{\3\}, \S+->ordinal\(\)I\n\n    move-result \3\n\n"
                       r"(?:    const(?:/4|/16) (v\d+), (0x[0-9a-f]+)\n\n)    aput \4, \1, \3\n"
                       % (esc(res), like.upper(), esc(res)))
            for c in self.app.having("->RESOLUTION_7296X5472:"):
                for m in re.finditer(pattern, c.text):
                    array, number = m.group(2), m.group(5)
                    # only tables behind a "is this size ...?" function matter, not the label tables
                    if not any(array + ":[I" in x.group(2) for x in tools.methods()
                               if x.group(1).endswith("(%s)Z" % res)):
                        continue
                    end = c.method("<clinit>()V")
                    need(end.group(2).count("    return-void\n") == 1, "switch table initializer")
                    at = end.start(2) + end.group(2).rindex("    return-void\n")
                    c.edit(at, at, (
                        "    sget-object v0, {a}:[I\n\n    sget-object v1, {r}->RESOLUTION_{s}:{r}\n\n"
                        "    invoke-virtual {{v1}}, Ljava/lang/Enum;->ordinal()I\n\n    move-result v1\n\n"
                        "    const/16 v2, {n}\n\n    aput v2, v0, v1\n\n").format(
                            a=array, r=res, s=size.upper(), n=number))
                    done.append("%s like %s (%s)" % (size, like, number))
                    break
        need(len(done) == sum(1 for s, d in self.device["resolutions"].items()
                              if d.get("high_resolution_like") and s in self.added), "high resolution table: %s" % done)
        return ", ".join(done) or "nothing to do"

    def drawable(self, name):
        with open(os.path.join(self.root, "res/values/public.xml"), encoding="utf-8") as f:
            m = re.search(r'type="drawable" name="%s" id="(0x[0-9a-f]+)"' % name, f.read())
        need(m, "no drawable " + name)
        return m.group(1)

    def icons(self):
        """The quick setting icon table has no entry for 32 MP and the lookup throws while the app starts.
        The three drawables come from the One UI 8 camera."""
        source = os.path.join(HERE, "res/drawable")
        target = os.path.join(self.root, "res/drawable")
        public = os.path.join(self.root, "res/values/public.xml")
        with open(public, encoding="utf-8") as f:
            text = f.read()
        numbers = [int(x, 16) for x in re.findall(r'type="drawable" name="[^"]+" id="(0x[0-9a-f]+)"', text)]
        following = max(numbers) + 1
        public_names = set(re.findall(r'type="drawable" name="([^"]+)"', text))
        new = []
        for name in sorted(os.listdir(source)):
            if os.path.exists(os.path.join(target, name)):
                need(name[:-4] in public_names, "drawable has no public resource ID: " + name)
                continue
            for used in re.findall(r"@drawable/(\w+)", open(os.path.join(source, name), encoding="utf-8").read()):
                need(os.path.exists(os.path.join(target, used + ".xml"))
                     or os.path.exists(os.path.join(source, used + ".xml")), "drawable missing: " + used)
            shutil.copyfile(os.path.join(source, name), os.path.join(target, name))
            new.append('    <public type="drawable" name="%s" id="0x%08x" />\n' % (name[:-4], following))
            following += 1
        if new:
            at = [m.end() for m in re.finditer(r'^    <public type="drawable"[^\n]*\n', text, re.M)][-1]
            with open(public, "w", encoding="utf-8") as f:
                f.write(text[:at] + "".join(new) + text[at:])

        prefix = "key_screen_quick_setting_"
        old = self.drawable(prefix + "picture_resolution_40mp_selector")
        old_indicator = self.drawable(prefix + "indicator_picture_resolution_40mp_selector")
        self.names["ICON"] = self.drawable(prefix + "picture_resolution_32mp_10mp_selector")
        self.names["ICON_INDICATOR"] = self.drawable(prefix + "indicator_picture_resolution_32mp_10mp_selector")
        res = self.names["RES"]
        tables = [c for c in self.app.having("->RESOLUTION_7296X5472:") if ", %s\n" % old in c.text and c.name != res]
        need(len(tables) == 1, "icon table: %s" % [c.name for c in tables])
        table = tables[0]
        clinit = table.method("<clinit>()V")
        maps = []
        for number in (old, old_indicator):
            at = clinit.group(2).index(", %s\n" % number)
            m = re.compile(r"    sput-object v\d+, (%s->\w+:L\S+;)\n\n" % esc(table.name)).search(clinit.group(2), at)
            need(m, "icon map after " + number)
            maps.append(m)
        self.names["ICON_MAP"], self.names["ICON_INDICATOR_MAP"] = maps[0].group(1), maps[1].group(1)
        need(maps[0].group(1) != maps[1].group(1), "both icon maps are the same field")
        at = clinit.start(2) + maps[1].end()
        table.edit(at, at, "    invoke-static {}, %s->registerIcons()V\n\n" % HELPER)
        for m in maps:
            table.make_public(m.group(1).split("->")[1])

        # the quick setting list maps every size icon to the base icon
        base = self.drawable(prefix + "picture_resolution_10mp_selector")
        moved = 0
        for c in self.app.having("Landroid/util/SparseIntArray;->put(II)V"):
            m = re.search(r"    const (v\d+), %s\n\n    invoke-virtual \{(v\d+), \1, (v\d+)\}, "
                          r"Landroid/util/SparseIntArray;->put\(II\)V\n\n" % old, c.text)
            if not m or not re.search(r"const %s, %s\n" % (m.group(3), base), c.text[:m.start()]):
                continue
            c.edit(m.end(), m.end(), m.group(0).replace(old, self.names["ICON"]))
            moved += 1
        need(moved == 1, "base icon map: %d" % moved)
        return "32 MP icons registered in %s" % table.name

    def second_picture(self):
        """The photo camera of the S20 FE (id 20, wide + ultra wide) asks for a second picture stream in the
        size of the ultra wide sensor (available feature 20, SECOND_PICTURE_CONFIG). Newer phones do not, so
        Samsung dropped it. Same rule as the stock S20 FE camera, in photo and in video mode."""
        app, n = self.app, self.names
        connect = [c for c in app.having("<init>(" + PARAMETERS + ")V")
                   if len(re.findall(r"new-instance %s, %s" % (REG, esc(PIC_CONFIG)), c.text)) == 2]
        need(len(connect) == 1, "connect request: %s" % [c.name for c in connect])
        m = re.search(r"iget-object (%s), %s, (L\S+;)->(\w+):%s\n\n    if-eqz \1, \S+\n\n    new-instance %s, %s"
                      % (REG, REG, esc(PAIR), REG, esc(PIC_CONFIG)), connect[0].text)
        need(m, "second picture size in the connect request")
        info = m.group(2)
        n["CONNECTION"], n["SECOND_FIELD"] = info, m.group(3)
        sizes = re.findall(r"iget-object (%s), %s, %s->(\w+):%s\n\n(?:    const/4 [^\n]*\n\n)?    if-eqz \1, \S+\n\n"
                           r"    new-instance %s, %s" % (REG, REG, esc(info), esc(SIZE), REG, esc(PIC_CONFIG)),
                           connect[0].text)
        need(len(sizes) == 1, "first picture size in the connect request: %s" % sizes)
        n["FIRST_FIELD"] = sizes[0][1]
        hooks = []
        ctor = r"invoke-direct \{(%s), %s\}, %s-><init>\(%s\)V\n" % (REG, REG, esc(info), esc(PARAMETERS))
        for c in app.having("<init>(" + PARAMETERS + ")V"):
            for start in [x for x in re.finditer(ctor, c.text)][::-1]:
                put = re.compile(r"    iput-object %s, %s, %s->%s:%s\n\n" % (
                    REG, start.group(1), esc(info), n["FIRST_FIELD"], esc(SIZE))).search(c.text, start.end())
                need(put, "%s: picture size is not set" % c.name)
                method = c.method_around(start.start())
                need(put.end() < method.end(), "%s: picture size set in another method" % c.name)
                body = method.group(0)
                wanted = {t for _o, _r, t in written_types(body)
                          if t and t.startswith("L") and self.is_capability(t)}
                register = register_holding(body, put.start() - method.start(), wanted)
                need(register and all(x[0] == "v" and int(x[1:]) < 16 for x in (start.group(1), register)),
                     "%s: capability register %s" % (c.name, register))
                c.edit(put.end(), put.end(), "    invoke-static {%s, %s}, %s->secondPicture(%sLjava/lang/Object;)V\n\n"
                       % (start.group(1), register, HELPER, info))
                hooks.append(c.name)
        need(len(hooks) == 2, "photo and video prepare requests: %s" % hooks)
        config = app.cls(info)
        config.make_public("%s:%s" % (n["FIRST_FIELD"], SIZE))
        config.make_public("%s:%s" % (n["SECOND_FIELD"], PAIR))
        app.cls(n["CAPABILITY"]).make_public("%s:%s" % (n["CAMCAP_FIELD"], CAM_CAPABILITY))
        return "ultra wide picture stream in " + " ".join(hooks)

    def is_capability(self, descriptor):
        wrapper = self.app.cls(self.names["CAPABILITY"]).text
        return descriptor == self.names["CAPABILITY"] or "\n.implements %s\n" % descriptor in wrapper

    def text_detection(self):
        """Document and text suggestions wait for textDetectionInfo, which the S20 FE camera HAL does not
        send. Its scene detection reports text (2) and documents (39) instead."""
        keys = self.app.only('"samsung.android.control.textDetectionInfo"', "sceneDetectionInfo")
        need(keys.name == CAPTURE_RESULT_KEYS, "capture result keys: " + keys.name)

        def field(key):
            m = re.search(r'const-string(?:/jumbo)? v\d+, "samsung\.android\.control\.%s"\n.*?sput-object v\d+, '
                          r"%s->(\w+):" % (key, esc(keys.name)), keys.text, re.S)
            need(m, "capture result key " + key)
            return m.group(1)
        text, self.names["SCENE_KEY"] = field("textDetectionInfo"), field("sceneDetectionInfo")
        use = r"(sget-object (%s), %s->%s:\S+\n\n    invoke-static \{(%s), \2\}, )%s->(\w+)(\(\S+\)Ljava/lang/Object;)" % (
            REG, esc(keys.name), text, REG, esc(keys.name))
        users = [c for c in self.app.having("TextDetectionInfoCallbackForwarder;") if re.search(use, c.text)]
        need(len(users) == 1, "text detection callback: %s" % [c.name for c in users])
        m = re.search(use, users[0].text)
        self.names["RESULT_GET"] = m.group(4) + m.group(5)
        users[0].edit(m.start(), m.end(), m.group(1) + "%s->textDetection%s" % (HELPER, m.group(5)))
        return "text detection falls back to scene detection in " + users[0].name

    def photo_hdr(self):
        """"Apply HDR to every photo" of the stock S20 FE camera (Settings.Global unica_camera_hdr_always):
        turns the app's HDR value 1 (auto) into 2 (always) where a photo preview starts and where the HDR
        button changes. Video is left alone."""
        n = self.names
        starts = 0
        pattern = re.compile(
            r"    invoke-virtual \{%s\}, %s->\w+\(\)I\n\n    move-result (%s)\n\n"
            r"(?=    invoke-virtual \{%s\}, %s->%s\n)" % (
                REG, esc(n["SETTINGS"]), REG, REG, esc(CAM_CAPABILITY), esc(self.live_hdr)))
        for c in self.app.having("->AF_TRANSITION_SPEED_PHOTO:", CAM_CAPABILITY + "->" + self.live_hdr):
            at = c.text.index("->AF_TRANSITION_SPEED_PHOTO:")
            m = pattern.search(c.text, at)
            if not m or m.start() - at > 1500:
                continue
            c.edit(m.end(), m.end(), call(m.group(1), HELPER + "->photoHdr(I)I")
                   + "    move-result %s\n\n" % m.group(1))
            starts += 1
        need(starts == 1, "photo preview start: %d" % starts)
        hdr = self.app.only('"setLiveHdr : Returned because it is not supported current device."')
        at = hdr.text.index('"setLiveHdr : Returned because it is not supported current device."')
        m = re.compile(r"    invoke-direct \{%s, (%s), %s\}, L\S+;-><init>\(II\)V\n" % (REG, REG, REG)).search(hdr.text, at)
        need(m and m.start() - at < 1500, "HDR button handler")
        hdr.edit(m.start(), m.start(), call(m.group(1), HELPER + "->photoHdr(I)I")
                 + "    move-result %s\n\n" % m.group(1))
        return "HDR value adjusted at preview start and in " + hdr.name

    def front_32m_button(self):
        """32 MP exists only for 3:4 selfies; in every other ratio both choices give the same size. Show the
        10M/32M button at 3:4, or while 32M is still selected so that it can be turned off."""
        n = self.names
        pattern = re.compile(
            r"(    sget-object (%s), (L\S+;)->SUPPORT_FRONT_HIGH_RESOLUTION:\3\n\n"
            r"    invoke-static \{\2\}, L\S+;->\w+\(\3\)Z\n\n    move-result \2\n\n    if-eqz \2, (:\w+)\n\n)"
            r"    sget-object \2, (L\S+;)->FRONT_CAMERA_PICTURE_SIZE_TOGGLE_MENU:\5\n\n    goto(?:/16)? :\w+\n\n"
            r"    \4\n    sget-object \2, \5->EMPTY:" % REG)
        menus = []
        for c in self.app.having("->FRONT_CAMERA_PICTURE_SIZE_TOGGLE_MENU:"):
            for m in [x for x in pattern.finditer(c.text)][::-1]:
                method = c.method_around(m.start())
                register = register_holding(method.group(0), m.start() - method.start(), {n["SETTINGS"]})
                need(register, "%s: no settings register" % c.name)
                c.edit(m.end(1), m.end(1), call(register, "%s->frontSizeMatters(%s)Z" % (HELPER, n["SETTINGS"]))
                       + "    move-result %s\n\n    if-eqz %s, %s\n\n" % (m.group(2), m.group(2), m.group(4)))
                menus.append(c)
        need(len(menus) == 2 and menus[0] is menus[1], "quick setting menus: %s" % [c.name for c in menus])

        # refresh the buttons when the front picture size changes; the app only refreshes the zoom bar
        controller = self.app.cls(menus[0].super_name)
        lists = [m.group(1).split(" ")[-1] for m in controller.methods()
                 if m.group(1).endswith("()Ljava/util/List;")]
        refresh = [m.group(1).split(" ")[-1] for m in controller.methods() if m.group(1).endswith("()V")
                   and sum("%s->%s" % (controller.name, x) in m.group(2) for x in lists) >= 2]
        need(len(refresh) == 1, "quick setting refresh: %s" % refresh)
        both = (r"    invoke-static \{p\d\}, (L\S+;->\w+\(I\)Z)\n\n    move-result (p\d)\n\n"
                r"    invoke-static \{p\d\}, \1\n\n    move-result (p\d)\n\n")
        check = re.compile(both + r"(?=    if-ne \2, \3, :\w+\n\n    goto(?:/16)? :\w+\n\n    :\w+\n"
                           r"    iget-object p0, p0, (L\S+;)->\w+:)")
        done = []
        for c in self.app.matching(both):
            for m in [x for x in check.finditer(c.text)][::-1]:
                presenter = self.app.cls(m.group(4))
                calls = [x.group(1).split(" ")[-1] for x in presenter.methods() if x.group(1).endswith("()V")
                         and x.group(2).count("invoke-") == 1 and "%s->%s" % (controller.name, refresh[0]) in x.group(2)]
                need(len(calls) == 1, "presenter refresh: %s" % calls)
                c.edit(m.end(), m.end(), "    invoke-virtual {p0}, %s->%s\n\n" % (presenter.name, calls[0]))
                done.append(c.name)
        need(len(done) == 1, "front picture size listener: %s" % done)
        return "button rule in %s, refresh in %s" % (menus[0].name, done[0])

    def back_picture_size_button(self):
        """The quick setting that switches the back camera between 12M and its high resolution mode. Its icon is
        registered only when camera-feature.xml names a high resolution size (BACK_CAMERA_RESOLUTION_SUPER_RESOLUTION
        gives SUPPORT_BACK_HIGH_RESOLUTION). Version 16 listed the button only then. Version 17 lists it on every
        phone without several high resolution modes, so this 12 MP phone crashed as soon as the camera opened:
        "Cannot find resource ID: BACK_CAMERA_PICTURE_SIZE_TOGGLE_MENU". Put the rule of version 16 back in both
        places: the list of all quick settings (a choice whose other side is the menu for several modes) and the
        button of the photo mode."""
        n = self.names
        in_list = re.compile(r"    :\w+\n(    sget-object (%s), (L\S+;)->BACK_CAMERA_PICTURE_SIZE_TOGGLE_MENU:\3\n)\n"
                             r"(?=    goto(?:/16)? :\w+\n)" % REG)
        chosen = re.compile(r"    sget-object (%s), (L\S+;)->BACK_CAMERA_PICTURE_SIZE_TOGGLE_MENU:\2\n\n"
                            r"    return-object \1\n" % REG)
        several = "->SUPPORT_BACK_MULTI_HIGH_RESOLUTION:"
        lists, buttons = [], []
        for c in self.app.having("->BACK_CAMERA_PICTURE_SIZE_TOGGLE_MENU:"):
            for m in in_list.finditer(c.text):
                before = c.text[max(0, m.start() - 700):m.start()]
                if several in before and "->BACK_CAMERA_PICTURE_SIZE_MENU:" in before:
                    lists.append((c, m))
            for m in chosen.finditer(c.text):
                if several in c.method_around(m.start()).group(0):
                    buttons.append((c, m))
        need(len(lists) == 1 and len(buttons) == 1,
             "back picture size button: %s in lists, %s chosen" % ([c.name for c, _m in lists], [c.name for c, _m in buttons]))
        (lc, lm), (bc, bm) = lists[0], buttons[0]
        need(lc is not bc, "list and choice in one class: " + lc.name)
        menu = lm.group(3)
        check = re.search(r"sget-object (%s), (L\S+;)->SUPPORT_BACK_MULTI_HIGH_RESOLUTION:\2\n\n"
                          r"    invoke-static \{\1\}, (L\S+;->\w+\(\2\)Z)\n" % REG,
                          lc.text[max(0, lm.start() - 700):lm.start()])
        need(check, "feature check before the back picture size menu")
        feature = check.group(2)
        need(re.search(r"^\.field public static final enum SUPPORT_BACK_HIGH_RESOLUTION:", self.app.cls(feature).text, re.M),
             feature + " has no SUPPORT_BACK_HIGH_RESOLUTION")
        need(re.search(r"^\.field public static final enum EMPTY:", self.app.cls(menu).text, re.M), menu + " has no EMPTY")
        n["MENU"], n["BOOL_FEATURE"], n["BOOL_FEATURE_ON"] = menu, feature, check.group(3)
        get = "    invoke-static {}, %s->backPictureSizeButton()%s\n\n    move-result-object %s\n"
        lc.edit(lm.start(1), lm.end(1), get % (HELPER, menu, lm.group(2)))
        register = bm.group(1)
        bc.edit(bm.start(), bm.end(), get % (HELPER, menu, register)
                + "\n    if-nez %s, :raito_back_picture_size\n\n    sget-object %s, %s->EMPTY:%s\n\n"
                  "    :raito_back_picture_size\n    return-object %s\n" % (register, register, menu, menu, register))
        return "only with a back high resolution mode: list in %s, choice in %s" % (lc.name, bc.name)

    def encoder_color_format(self):
        """Motion photo and filter encoders ask for the flexible YUV input format, which the OMX encoders of
        the S20 FE do not take; they get a surface."""
        done = []
        for c in self.app.having("/sum/core/filter/EncoderFilter;"):
            if not c.name.endswith("/sum/core/filter/EncoderFilter;"):
                continue
            for m in c.methods():
                if " configCodec(" not in " " + m.group(1) or "0x7f420888" not in m.group(2):
                    continue
                need(m.group(2).count("0x7f420888") == 1, c.name + ": color format")
                at = m.start(2) + m.group(2).index("0x7f420888")
                c.edit(at, at + 10, "0x7f000789")
                done.append(c.name)
        need(len(done) == 1, "encoder filter: %s" % done)
        return done[0]

    def nodes(self):
        """The vendor library list of the S20 FE names its HDR libraries v3. The camera has no v3 node any
        more, but its v4 nodes fit: low light HDR directly, multi frame HDR through the shim in lib/. The
        list itself stays as it is, other apps read it too."""
        versions = self.app.cls(NODE_VERSION)
        for newer, device in self.device["node_aliases"].items():
            need(device in self.vendor_libs, device + " is not in the vendor library list")
            need('"%s"' % device not in versions.text, "the app knows %s again, drop the alias" % device)
            versions.replace_once('"%s"' % newer, '"%s"' % device)
        ignored = self.device["ignored_vendor_libs"]
        lost = [x for x in self.vendor_libs if '"%s"' % x not in versions.text and x not in ignored
                and x.split(".")[0] not in self.device["vendor_libs_of_other_apps"]]
        need(not lost, "the camera has no node for %s" % lost)

        # HAL camera type -> ArcSoft camera type, shared by both v4 nodes. The S20 FE HAL numbers its tele
        # camera 2 (4 on newer phones), and its libraries know the types 0 to 4 only.
        path = os.path.join(self.root, "lib/arm64-v8a/libnode-jni.so")
        with open(path, "rb") as f:
            data = f.read()
        old, new = struct.pack("<6i", 0, 0, 0, 3, 2, 5), struct.pack("<6i", 0, 0, 2, 3, 2, 2)
        need(data.count(old) == 1, "camera type table: %d" % data.count(old))
        with open(path, "wb") as f:
            f.write(data.replace(old, new))
        wanted = set(re.findall(rb"(?<=\0)ARC_HDR_\w+_V4(?=\0)", data))
        need(wanted, "the app does not look up any ARC_HDR_*_V4 function")
        for name in sorted(os.listdir(os.path.join(HERE, "lib/arm64-v8a"))):
            source, target = os.path.join(HERE, "lib/arm64-v8a", name), os.path.join(self.root, "lib/arm64-v8a", name)
            need(not os.path.exists(target), "library exists in the app: " + name)
            with open(source, "rb") as f:
                have = f.read()
            lacking = [x.decode() for x in wanted if b"\0" + x + b"\0" not in have]
            need(not lacking, "the HDR shim lacks %s" % lacking)
            shutil.copyfile(source, target)
            os.chmod(target, 0o644)
        return "HDR nodes: " + ", ".join("%s -> %s" % (b, a) for a, b in self.device["node_aliases"].items())

    def settings(self):
        """Samsung renumbered the resolutions in version 17 and the app trusts the stored numbers, so "Full"
        of version 16 would become 12000x9000 and the camera would not start. Runs once after the update."""
        if self.app_version.startswith("16."):
            self.names["OLD_IDS"] = ";;"
            return "Camera 16 settings use the donor's resolution IDs; no migration needed"
        ids = self.resolution_ids(self.app.cls(self.names["RES"]))
        fallbacks = self.device.get("old_resolution_fallbacks", {})
        supported = set(re.findall(r"(?<!\w)(\d{3,5}x\d{3,5})(?!\w)", self.xml))
        pairs = []
        for name, number in sorted(self.device["old_resolution_ids"].items(), key=lambda x: x[1]):
            target = name if name in ids else fallbacks.get(name)
            need(target in ids, "resolution %s is gone and has no supported fallback" % name)
            if target != name:
                need(target in supported, "fallback %s for %s is not in camera-feature.xml" % (target, name))
            if ids[target] != number:
                pairs.append("%d=%d" % (number, ids[target]))
        self.names["OLD_IDS"] = ";" + ";".join(pairs) + ";"
        application = self.app.cls("Lcom/sec/android/app/camera/CameraApplication;")
        m = application.method("onCreate()V")
        start = re.match(r"    \.locals \d+\n\n", m.group(2))
        need(start, "CameraApplication.onCreate")
        at = m.start(2) + start.end()
        application.edit(at, at, call("p0", HELPER + "->migrateSettings(Landroid/content/Context;)V"))
        return "%d stored resolution numbers are converted" % len(pairs)

    def framework_gaps(self):
        """Calls into a newer framework than ours; the list comes from the audit of the app version (README).
        drop: a call without a result is removed. Anything else is the DeviceCompat method that replaces it."""
        done = []
        for target, action in self.device["framework_gaps"].items():
            owner, member = target.split("->")
            users = self.app.having(target)
            if not users:
                continue
            for c in users:
                if action == "drop":
                    need(target.endswith(")V"), "only calls without a result can be dropped: " + target)
                    text, count = re.subn(r"    invoke-\S+ \{[^}\n]*\}, %s\n\n" % esc(target), "", c.text)
                else:
                    name, arguments = member.split("(", 1)
                    need(".method public static %s(%s%s\n" % (action, owner, arguments) in self.helper,
                         "DeviceCompat has no %s" % action)
                    text, count = re.subn(r"invoke-(?:virtual|interface)(/range)? (\{[^}\n]*\}), %s\n" % esc(target),
                                          lambda m: "invoke-static%s %s, %s->%s(%s%s\n" % (
                                              m.group(1) or "", m.group(2), HELPER, action, owner, arguments), c.text)
                need(count == c.text.count(target), "%s: %s" % (c.name, target))
                c.text, c.changed = text, True
            done.append(member.split("(")[0])
        return ", ".join(done) or "nothing to do"

    def media_library(self):
        """The image pipeline (motion photo, Ultra HDR) of builds for One UI 9.5 registers an OpenCL plugin whose
        native half libsum_jni.so of One UI 9.0 does not have, and loads a library that only allocates buffers
        for callers that do not exist. Either failure would take the whole pipeline down."""
        libraries = os.path.join(self.system, "lib64")
        plugin = "com/samsung/vcore/sum/core/plugin/OpenCLPlugin"
        done = []
        users = [c for c in self.app.having("L%s;-><init>()V" % plugin) if c.name != "L%s;" % plugin]
        with open(os.path.join(libraries, "libsum_jni.media.samsung.so"), "rb") as f:
            known = plugin.encode() in f.read()
        if users and not known:
            need(len(users) == 1, "OpenCL plugin users: %s" % [c.name for c in users])
            text, count = re.subn(
                r"    sget-object (v\d+), [^\n]*\n\n    new-instance (v\d+), L{p};\n\n    invoke-direct \{\2\}, L{p};"
                r"-><init>\(\)V\n\n    filled-new-array \{\2\}, [^\n]*\n\n    move-result-object \2\n\n"
                r"    invoke-virtual \{\1, \2\}, \S+->add\([^\n]*\n\n(?=    sget-object \1, )".replace("{p}", plugin),
                "", users[0].text)
            need(count == 1, "OpenCL plugin registration: %d" % count)
            users[0].text, users[0].changed = text, True
            director = self.app.cls("Lcom/samsung/vcore/sum/solution/uniimgp/UniImgpDirector;")
            director.replace_once("    if-eqz p0, :cond_0\n\n    invoke-static {}, Lcom/samsung/vcore/sum/solution/uniimgp/UniImgp;"
                                  "->newBuilder()Lcom/samsung/vcore/sum/solution/uniimgp/UniImgpBuilder;\n\n"
                                  "    move-result-object p0\n\n    sget-object v0, Lcom/samsung/vcore/sum/core/types/ImgpType;"
                                  "->CVT_GAMUT:",
                                  "    const/4 p0, 0x0\n\n    if-eqz p0, :cond_0\n\n    invoke-static {}, "
                                  "Lcom/samsung/vcore/sum/solution/uniimgp/UniImgp;->newBuilder()"
                                  "Lcom/samsung/vcore/sum/solution/uniimgp/UniImgpBuilder;\n\n    move-result-object p0\n\n"
                                  "    sget-object v0, Lcom/samsung/vcore/sum/core/types/ImgpType;->CVT_GAMUT:")
            done.append("OpenCL plugin not registered")
        name = "sum_mediabuffer_jni.media.samsung"
        loaders = self.app.having('"%s"' % name)
        if loaders and not os.path.exists(os.path.join(libraries, "lib%s.so" % name)):
            natives = re.findall(r"^\.method [^\n]* native (\w+)\(", "".join(c.text for c in loaders), re.M)
            need(natives == ["nativeCreateHardwareBuffer"], "%s is used for %s" % (name, natives))
            need(not self.app.having("MediaBufferAlloc;->allocateHwBufferInNative()"), name + " is needed now")
            text, count = re.subn(r'(    const-string(?:/jumbo)? (v\d+), "%s"\n\n)    invoke-virtual \{v\d+, \2, v\d+\}, '
                                  r"\S+;->load\([^\n]*\)V\n\n" % esc(name), r"\1", loaders[0].text)
            need(count == 1, "loading of " + name)
            loaders[0].text, loaders[0].changed = text, True
            done.append("lib%s.so not loaded" % name)
        return ", ".join(done) or "nothing to do"

    def exif_model(self):
        """The model in the EXIF data of pictures the app encodes itself comes from Build.MODEL, which is the
        source model in this ROM (the HAL names the phone itself, see camera.qcom.so in customize.sh). UN1CA's
        SamsungPropsHooks used to set the field for the camera, but Android 17 does not let an app that targets
        it change a static final field, and 17.5 does. Only the methods that name the phone for EXIF change; the
        other readers of Build.MODEL (update check, brand text) pick behaviour and stay as they are."""
        done = []
        for c in self.app.having('"SM-"', '"SAMSUNG"', "Landroid/os/Build;->MODEL:"):
            def fix(m):
                body = m.group(0)
                if not ('"SM-"' in body and '"SAMSUNG"' in body and "Landroid/os/Build;->MODEL:" in body):
                    return body
                done.append(c.name + "->" + m.group(1).split(" ")[-1])
                return re.sub(r"    sget-object (%s), Landroid/os/Build;->MODEL:Ljava/lang/String;\n" % REG,
                              lambda r: "    invoke-static {}, %s->model()Ljava/lang/String;\n\n"
                                        "    move-result-object %s\n" % (HELPER, r.group(1)), body)
            text = re.sub(r"^\.method ([^\n]*)\n.*?^\.end method", fix, c.text, flags=re.M | re.S)
            if text != c.text:
                c.text, c.changed = text, True
        need(len(done) == 2, "EXIF device name methods: %s" % done)
        return ", ".join(done)

    def hidden_albums(self):
        """Version 17.5 leaves out pictures of hidden albums through the hide_album table of the media provider of
        One UI 9.5. The provider of this ROM has no such table; it marks every hidden file (is_hide), which is what
        the camera asked before. Each query for the latest picture failed and the gallery button stayed empty."""
        with zipfile.ZipFile(os.path.join(self.system, "priv-app/SecMediaProvider/SecMediaProvider.apk")) as z:
            code = b"".join(z.read(n) for n in z.namelist() if re.fullmatch(r"classes\d*\.dex", n))
        need(b"is_hide" in code, "the media provider does not know is_hide")
        if b"hide_album" in code:
            return "nothing to do, the media provider knows hide_album"
        conditions = {"hide_album.is_hide IS NULL": "(is_hide != 1 OR is_hide is NULL)",
                      "hide_album.is_hide IS NOT NULL": "is_hide = 1"}
        users = self.app.having("hide_album.")
        if not users:
            return "nothing to do, the camera does not use hide_album"
        done = 0
        for c in users:
            def fix(m):
                value = m.group(2)
                for old, new in conditions.items():
                    value = value.replace(old, new)
                return m.group(1) + value + '"'
            text, count = re.subn(r'(const-string(?:/jumbo)? %s, ")([^"\n]*hide_album\.[^"\n]*)"' % REG, fix, c.text)
            need("hide_album." not in text, "%s: an unknown hide_album condition" % c.name)
            c.text, c.changed = text, True
            done += count
        need(done, "no hide_album condition")
        return "%d conditions use is_hide" % done

    def photo_editor_originals(self):
        """With a filter the camera keeps the unfiltered picture too, and Gallery can revert to it. Camera 17.5 keeps
        it in /data/sec/<user>/photoeditor of One UI 9.5 but writes /data/sec/photoeditor/<user>/<file> into the
        picture; the Gallery of this ROM looks for exactly that file and accepts nothing outside
        /data/sec/photoeditor/, so the directory moves there. The other secure camera files keep their new root,
        which the app also uses to tidy up the old one."""
        node = self.app.cls(CORE2 + "node/NonDestructionNode;")
        if '"/data/sec/photoeditor/0/"' not in node.text:
            return "nothing to do, the picture names the file where it is"
        field = "%s->HIDDEN_FILE_DIRECTORY:Ljava/lang/String;" % node.name
        sets = list(re.finditer(r"    sput-object (%s), %s\n" % (REG, esc(field)), node.text))
        need(len(sets) == 1, "%s: %d writes of HIDDEN_FILE_DIRECTORY" % (node.name, len(sets)))
        m = sets[0]
        node.edit(m.start(), m.start(), "    invoke-static {%s}, %s->photoEditorDirectory(Ljava/lang/String;)Ljava/lang/String;"
                                         "\n\n    move-result-object %s\n\n" % (m.group(1), HELPER, m.group(1)))
        return "originals in /data/sec/photoeditor/<user> (%s)" % node.name

    def distortion_correction(self):
        """Wide angle (0.5x) distortion correction runs in libraries of /system/lib64; customize.sh says why they
        are the ones of this phone. Every native method the app calls must be in the library its class loads and
        every engine function a wrapper calls must be in the engine. device.json lists the native methods that only
        modes this phone does not have call."""
        load = r'const-string(?:/jumbo)? %s, "(\w*DistortionCorrection\.camera\.samsung)"\n\n    invoke-static \{%s\}, ' \
               r'Ljava/lang/System;->loadLibrary\(Ljava/lang/String;\)V' % (REG, REG)
        engines = [(c, re.search(load, c.text).group(1)) for c in self.app.matching(load)]
        need(len(engines) == 2, "distortion correction engines: %s" % [c.name for c, _l in engines])
        natives = {c: re.findall(r"^\.method [^\n]* native (\w+)\(([^)]*)\)", c.text, re.M) for c, _l in engines}
        self.app.scan(["%s->%s(" % (c.name, n) for c, found in natives.items() for n, _a in found])
        with open(os.path.join(self.system, "lib64/libPortraitDistortionCorrection.arcsoft.so"), "rb") as f:
            engine = f.read()
        with open(os.path.join(self.system, "lib64/libPortraitDistortionCorrectionCali.arcsoft.so"), "rb") as f:
            engine += f.read()
        done = []
        for c, name in engines:
            with open(os.path.join(self.system, "lib64/lib%s.so" % name), "rb") as f:
                lib = f.read()
            for method, args in natives[c]:
                if not self.app.hits["%s->%s(" % (c.name, method)]:
                    continue
                short = "Java_%s_%s" % (mangle(c.name[1:-1]), mangle(method))
                if b"\0%s\0" % short.encode() in lib or b"\0%s__%s\0" % (short.encode(), mangle(args).encode()) in lib:
                    continue
                need(method in self.device["unused_natives"], "lib%s.so has no %s" % (name, short))
            lacking = [x.decode() for x in set(re.findall(rb"\0(ARC_PDC_\w+)\0", lib))
                       if b"\0%s\0" % x not in engine]
            optional = self.device.get("unused_engine_functions", {}).get(name, {})
            unexpected = [x for x in lacking if x not in optional]
            need(not unexpected, "the distortion engine lacks %s for lib%s.so" % (sorted(unexpected), name))
            label = name.split("DistortionCorrection")[0] or "UW"
            if lacking:
                label += " (optional engine entry unavailable: %s)" % ", ".join(sorted(lacking))
            done.append(label)
        return "native methods and engine functions found for %s" % ", ".join(done)

    def motion_photo_service(self):
        """Motion photos are put together by the MotionPhoto app of the ROM (MPRemoteService); the camera sends it
        Parcelables of its own copy of Samsung's media library (SUM), which carry their class names. Camera 17.5
        has SUM 4.1 in com.samsung.vcore.sum, while the service of One UI 9.0 (SUM 3.7) and the cameras before 17.5
        use com.samsung.android.sum: the service could not load MFDescriptorGraph and crashed on every motion
        photo. The library of the camera moves back to the package of the service, except the classes that native
        libraries reach by name. The Parcel formats of the two versions were compared with sum_wire.py, so only a
        pair of versions listed in device.json passes."""
        old, new, probe = "com/samsung/vcore/sum/", "com/samsung/android/sum/", "core/graph/MFDescriptorGraph"
        names = self.app.class_names()
        if old + probe not in names:
            need(new + probe in names, "the camera has no MFDescriptorGraph")
            return "nothing to do, the camera uses " + new
        service, files = apk_classes(os.path.join(self.system, "app/MotionPhoto/MotionPhoto.apk"))
        if "L%s%s;" % (old, probe) in service:
            return "nothing to do, the service uses " + old
        need("L%s%s;" % (new, probe) in service, "the motion photo service has no MFDescriptorGraph")
        service_version = [re.search(r"_v([\d.]+)_", f).group(1) for f in files
                           if re.fullmatch(r"META-INF/MotionPhotoLib_v[\d.]+_release\.kotlin_module", f)]
        camera_version = [re.search(r"_v([\d.]+)_", f).group(1) for f in os.listdir(os.path.join(self.root, "unknown/META-INF"))
                          if re.fullmatch(r"sum_core_v[\d.]+_release\.kotlin_module", f)]
        need(len(service_version) == 1 and len(camera_version) == 1, "versions: %s %s" % (service_version, camera_version))
        pair = "SUM %s / MotionPhoto %s" % (camera_version[0], service_version[0])
        need(pair in self.device["motion_photo_checked"], "Parcel formats of %s were not compared, see README" % pair)

        # what stays: classes with native methods and classes native libraries name, each with its inner classes
        mine = sorted(n for n in names if n.startswith(old))
        texts = {n: self.app.cls("L%s;" % n).text for n in mine}
        roots = {n for n in mine if re.search(r"^\.method [^\n]* native ", texts[n], re.M)}
        named = set()
        for lib in glob.glob(os.path.join(self.root, "lib/arm64-v8a/*.so")) + glob.glob(os.path.join(self.system, "lib64/*.so")):
            if os.path.isfile(lib) and not os.path.islink(lib):
                with open(lib, "rb") as f:
                    data = f.read()
                if old.encode() in data:
                    named |= {x.decode() for x in re.findall(rb"%s[\w/$]*" % re.escape(old.encode()), data)}
        need(named <= set(mine), "native libraries name classes the camera does not have: %s" % sorted(named - set(mine)))
        roots |= named
        keep = {n for n in mine if any(n == r or n.startswith(r + "$") for r in roots)}
        renamed = {n: new + n[len(old):] for n in mine if n not in keep}
        need(not set(renamed.values()) & names, "classes in both packages: %s" % sorted(set(renamed.values()) & names)[:5])
        by_string = [n for n in mine if re.search(r'const-string(?:/jumbo)? %s, "com\.samsung\.vcore\.sum\.' % REG, texts[n])]
        need(not by_string, "SUM looks up classes by name: %s" % by_string)

        # classes that leave the package of a kept class lose package access to it, and the other way round
        package = lambda n: n.rsplit("/", 1)[0]
        flags = {n: set(re.search(r"^\.class ([^\n]*?)L\S+;$", texts[n], re.M).group(1).split()) for n in mine}
        declared = {n: members(texts[n]) for n in mine}
        parent = {n: re.search(r"^\.super L(\S+);$", texts[n], re.M).group(1) for n in mine}

        def ancestors(n):
            while n in parent:
                n = parent[n]
                yield n

        opened = set()
        for a in mine:
            for b in sorted(set(re.findall(r"L(%s[\w/$]+);" % esc(old), texts[a]))):
                if b not in texts or (a in keep) == (b in keep) or package(a) != package(b):
                    continue
                need("public" in flags[b], "%s uses the package class %s" % (a, b))
                for member in set(re.findall(r"L%s;->([\w$<>-]+(?::\S+|\([^)\n]*\)\S+))" % esc(b), texts[a])):
                    owner = next((o for o in [b] + list(ancestors(b)) if o in declared and member in declared[o]), None)
                    if owner is None or {"public"} & declared[owner][member]:
                        continue
                    if "protected" in declared[owner][member] and owner in ancestors(a):
                        continue
                    need(":" in member, "%s calls the package method %s->%s" % (a, owner, member))
                    opened.add((owner, member))
            for p in ancestors(a):
                if p in texts and (a in keep) != (p in keep) and package(a) == package(p):
                    for member, access in declared[p].items():
                        virtual = "(" in member and not member.startswith("<")
                        need(not (virtual and member in declared[a] and not access & {"public", "protected", "private", "static"}),
                             "%s overrides the package method %s->%s" % (a, p, member))
        for owner, member in sorted(opened):
            self.app.cls("L%s;" % owner).make_public(member)
        self.renames = (old, new, renamed)
        return "%d classes move to %s, %d stay (native code)%s" % (
            len(renamed), new, len(keep), ", public: " + " ".join(m for _o, m in sorted(opened)) if opened else "")

    def shooting_modes(self):
        """A mode name in camera-feature.xml that the app does not know disappears without a message."""
        lost = sorted(m for m in self.modes if not self.app.hits[m])
        need(not lost, "unknown mode names in camera-feature.xml: %s" % lost)
        return "%d mode names known" % len(self.modes)

    # motion_photo_service is the last step: it renames classes the other steps look up by name
    STEPS = ("shooting_modes", "resolutions", "high_resolution", "icons", "second_picture", "text_detection",
             "photo_hdr", "front_32m_button", "back_picture_size_button", "encoder_color_format", "nodes", "settings",
             "framework_gaps", "media_library", "exif_model", "hidden_albums", "photo_editor_originals",
             "distortion_correction", "motion_photo_service")

    def run(self, keep_going):
        failed = []
        self.renames = None
        self.lookup()
        for name in self.STEPS:
            try:
                log("%-21s %s" % (name, getattr(self, name)()))
            except AdaptError as e:
                if not keep_going:
                    raise AdaptError("%s: %s" % (name, e))
                log("%-21s FAILED: %s" % (name, e))
                failed.append(name)
        need(not failed or keep_going == "report", "failed steps: " + " ".join(failed))
        text = re.sub(r"@(\w+)@", lambda m: self.names[m.group(1)], self.helper) if not failed else None
        if text and self.renames:
            old, new, renamed = self.renames
            log("%-21s %d classes rewritten" % ("renaming", self.app.rename(old, renamed)))
            text = re.sub(r"L(%s[\w/$]*)(?=[;<])" % esc(old), lambda m: "L" + renamed.get(m.group(1), m.group(1)), text)
            self.check_references(old, new)
        if text:
            self.app.save(text)
        return failed

    def check_references(self, *prefixes):
        """After a rename every reference into the packages must name a class of the app."""
        defined, used = set(), set()
        pattern = re.compile(r"L((?:%s)[\w/$]*);" % "|".join(esc(p) for p in prefixes))
        for _path, text in self.app.texts():
            defined.add(re.search(r"^\.class [^\n]*?L(\S+);$", text, re.M).group(1))
            used |= set(pattern.findall(text))
        need(used <= defined, "references to missing classes: %s" % sorted(used - defined)[:5])


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("apk_dir", help="decoded SamsungCamera.apk")
    p.add_argument("--feature-xml", required=True, help="camera-feature.xml that will be in the ROM")
    p.add_argument("--vendor-libs", required=True,
                   help="value of SEC_FLOATING_FEATURE_CAMERA_CONFIG_VENDOR_LIB_INFO in the ROM")
    p.add_argument("--system", required=True, help="/system of the ROM, to see which libraries it has")
    p.add_argument("--report", action="store_true", help="try every step and report, write nothing but resources")
    a = p.parse_args()
    with open(os.path.join(HERE, "device.json"), encoding="utf-8") as f:
        device = json.load(f)
    try:
        adapter = Adapter(a.apk_dir, a.feature_xml, a.vendor_libs, a.system, device)
        failed = adapter.run("report" if a.report else None)
    except AdaptError as e:
        print("adapt.py: " + str(e), file=sys.stderr)
        return 1
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
