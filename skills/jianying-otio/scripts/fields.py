"""Field checks shared by the compiler and the local OTIOZ reader (Jianying V1, §5)."""

import math
import re
from fractions import Fraction

LIMIT = 9_007_199_254_740_991
RATIOS = "original 16:9 9:16 1:1 4:3 3:4 4:5 21:9 2.35:1 1.85:1 3:2 2:3".split()


def require(ok, where, reason):
    if not ok:
        raise ValueError(f"{where}：{reason}")


def fields(obj, where, allowed, required=""):
    require(isinstance(obj, dict), where, "应为对象")
    unknown = obj.keys() - set(allowed.split())
    missing = set(required.split()) - obj.keys()
    if unknown:
        raise ValueError(f"{where}：不支持的字段 {', '.join(sorted(unknown))}")
    if missing:
        raise ValueError(f"{where}：缺少 {', '.join(sorted(missing))}")
    return obj


def array(value, where, nonempty=False):
    require(isinstance(value, list) and (value or not nonempty), where, "应为有效数组")
    return value


def string(value, where):
    require(isinstance(value, str) and value.strip() and "\0" not in value, where, "应为非空文本")
    return value


def boolean(value, where):
    require(type(value) is bool, where, "应为 true 或 false")
    return value


def number(x, where, low=None, high=None, integer=False, positive=False):
    require(type(x) in (int, float) and math.isfinite(x), where, "应为有限数值")
    if integer:
        require(int(x) == x, where, "应为整数")
    if positive:
        require(x > 0, where, "应大于零")
    if low is not None:
        require(x >= low, where, f"不得小于 {low}")
    if high is not None:
        require(x <= high, where, f"不得大于 {high}")
    return x


def enum(value, where, choices):
    require(value in choices, where, "可选：" + " / ".join(choices))


def playback_us(duration, speed, where):
    number(speed, where + ".speed", 0.1, 100)
    result = round(Fraction(duration) / Fraction(str(speed)))
    return number(result, where + " 播放时长（微秒）", 1, LIMIT)


def canvas(obj):
    fields(obj, "canvas", "ratio width height")
    if "ratio" in obj:
        enum(obj["ratio"], "canvas.ratio", RATIOS)
    for key in ("width", "height"):
        if key in obj:
            number(obj[key], "canvas." + key, 1, 2_147_483_647, integer=True)


def resource(obj, where, panel=None, adjustable=False):
    allowed = "resource_id effect_id panel_id source_platform category_id"
    allowed += " value adjust_params" if adjustable else " name"
    fields(obj, where, allowed, "resource_id effect_id panel_id")
    for key in ("resource_id", "effect_id", "panel_id", "category_id", "name"):
        if key in obj:
            value = string(obj[key], where + "." + key)
            require(not re.search("替换为|占位|placeholder|^<.*>$", value, re.I),
                    where, "请使用资源方提供的真实描述，不能用示例 ID")
    if panel:
        require(obj["panel_id"] == panel, where, f"panel_id 应为 {panel}")
    number(obj.get("source_platform", 0), where + ".source_platform", 0, 1, integer=True)
    if adjustable:
        number(obj.get("value", 1), where + ".value", 0, 1)
        for item in array(obj.get("adjust_params", []), where + ".adjust_params"):
            fields(item, where, "name value default_value", "name value default_value")
            string(item["name"], where + ".name")
            for key in ("value", "default_value"):
                number(item[key], where + "." + key)


def color(value, where):
    require(re.fullmatch(r"#[a-fA-F0-9]{6}", string(value, where)), where, "颜色须为 #RRGGBB")


def text_style(style, where):
    ranges = {
        "bold_width": (-.05, .05), "underline_width": (0, 1), "underline_offset": (0, 1),
        "letter_spacing": (-.5, 5), "line_spacing": (-.5, 5), "opacity": (0, 1),
    }
    effect_ranges = {
        "background": {"opacity": (0, 1), "width": (0, 1), "height": (0, 1),
                       "round_radius": (0, 1), "horizontal_offset": (-1, 1),
                       "vertical_offset": (-1, 1)},
        "border": {"opacity": (0, 1), "width": (0, 1)},
        "shadow": {"opacity": (0, 1), "angle": (-9999, 9999), "smoothing": (0, 3),
                   "distance": (0, 100)},
        "curve": {"angle": (-9999, 9999)},
    }
    allowed = "font_size text_color alignment typesetting italic_degree has_underline font "
    fields(style, where, allowed + " ".join([*ranges, *effect_ranges]))
    number(style.get("font_size", 8), where + ".font_size", positive=True)
    number(style.get("typesetting", 0), where + ".typesetting", 0, 1, integer=True)
    number(style.get("italic_degree", 0), where + ".italic_degree", 0, 45, integer=True)
    boolean(style.get("has_underline", False), where + ".has_underline")
    color(style.get("text_color", "#FFFFFF"), where + ".text_color")
    enum(style.get("alignment", "center"), where + ".alignment", ["left", "center", "right"])
    if "font" in style:
        resource(style["font"], where + ".font", "fonts")
    for key in ranges.keys() & style.keys():
        number(style[key], where + "." + key, *ranges[key])
    for key in effect_ranges.keys() & style.keys():
        path = where + "." + key
        extra = {"background": "style", "border": "mode"}.get(key, "")
        allowed = "enabled " + ("" if key == "curve" else "color ") + extra
        limits = effect_ranges[key]
        effect = fields(style[key], path, allowed + " " + " ".join(limits))
        enabled = boolean(effect.get("enabled", True), path + ".enabled")
        if "color" in effect or (enabled and key != "curve"):
            color(effect.get("color"), path + ".color")
        for prop in limits.keys() & effect.keys():
            number(effect[prop], path + "." + prop, *limits[prop])
        if key == "background":
            enum(effect.get("style", "square"), path, ["square", "wrap", "wrap_line"])
        if key == "border":
            enum(effect.get("mode", "outer"), path, ["outer", "inner", "center"])


def geometry(edit, where):
    clip = fields(edit.get("clip", {}), where + ".clip", "transform scale rotation flip")
    for name in ("transform", "scale"):
        path = where + ".clip." + name
        for axis, val in fields(clip.get(name, {}), path, "x y").items():
            number(val, path + "." + axis, positive=(name == "scale"))
    number(clip.get("rotation", 0), where + ".clip.rotation")
    for axis, val in fields(clip.get("flip", {}), where + ".flip", "horizontal vertical").items():
        boolean(val, where + ".flip." + axis)
    if "crop" in edit:
        keys = "left top right bottom"
        crop = fields(edit["crop"], where + ".crop", keys, keys)
        for key, val in crop.items():
            number(val, where + ".crop." + key, 0, 1)
        require(crop["left"] < crop["right"] and crop["top"] < crop["bottom"],
                where + ".crop", "裁剪框必须有正的宽高")
    if "corner_pin" in edit:
        pins = fields(edit["corner_pin"], where + ".corner_pin",
                      "enabled upper_left upper_right lower_left lower_right")
        for key, val in pins.items():
            if key == "enabled":
                boolean(val, where + ".corner_pin.enabled")
            else:
                for xy in fields(val, key, "x y", "x y").values():
                    number(xy, where + ".corner_pin." + key)


def keyframes(obj, kind, play, where):
    fields(obj, where, "volume" if kind == "audio" else "scale transform rotation")
    require(obj, where, "关键帧不能为空")
    for prop, data in obj.items():
        axes = fields(data, where + "." + prop, "x y") if prop in ("scale", "transform") else {"": data}
        require(axes, where, "至少指定一个轴")
        for axis, points in axes.items():
            path = (where + "." + prop + "." + axis).rstrip(".")
            last = -1
            for point in array(points, path, nonempty=True):
                fields(point, path, "time_us value", "time_us value")
                now = number(point["time_us"], path + ".time_us", 0, LIMIT, integer=True)
                require(last < now < play, path, f"时间必须严格递增且小于播放时长 {play} 微秒")
                number(point["value"], path + ".value", 0 if prop == "volume" else None,
                       positive=(prop == "scale"))
                last = now


def edits(edit, kind, duration, where):
    """Validate per-kind edit fields, returning playback (not source) microseconds."""
    visual = "clip keyframes animations"
    picture = visual + " crop corner_pin mix_mode"
    allowed = {"video": picture + " volume speed", "image": picture, "text": visual,
               "audio": "volume speed fade_in_us fade_out_us keyframes",
               "sticker": visual + " corner_pin", "effect": "", "filter": ""}
    fields(edit, where, allowed[kind])
    play = playback_us(duration, edit.get("speed", 1), where)
    if kind in ("video", "image", "text", "sticker"):
        geometry(edit, where)
    number(edit.get("volume", 1), where + ".volume", 0)
    for key in ("fade_in_us", "fade_out_us"):
        number(edit.get(key, 0), where + "." + key, 0, LIMIT, integer=True)
    if "keyframes" in edit:
        keyframes(edit["keyframes"], kind, play, where + ".keyframes")
    if "mix_mode" in edit:
        resource(edit["mix_mode"], where + ".mix_mode", "mix")
    seen = set()
    total = 0
    for anim in array(edit.get("animations", []), where + ".animations"):
        path = where + ".animations"
        fields(anim, path, "type duration_us resource", "type duration_us resource")
        typ = anim["type"]
        panel = "video" if kind in ("image", "video") else kind
        enum(typ, path, ["in", "out", "group" if panel == "video" else "loop"])
        require(typ not in seen, path, f"重复动画 {typ}")
        seen.add(typ)
        resource(anim["resource"], path + ".resource", panel)
        length = number(anim["duration_us"], path, 1, play, integer=True)
        if typ != "loop":
            total += length
    require(total <= play, where, "动画合计超过片段播放时长")
    return play
