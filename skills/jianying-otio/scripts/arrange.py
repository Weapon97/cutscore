"""Apply selected resources only to the tracks and events identified by the editor."""
from copy import deepcopy
from fractions import Fraction

from fields import array, fields, number, require, string
from media import source_path
from timeline import parse_srt


def merge(base, patch):
    result = deepcopy(base)
    for key, value in patch.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            value = merge(result[key], value)
        result[key] = value
    return result


def style_caption(target, choice):
    if not choice:
        return
    r, params = choice
    recipe = r["recipe"]
    style = target.get("style", {}).copy()
    # Remove styling left by the previous caption preset, not hand-placed geometry.
    for key in ("background", "border"):
        style.pop(key, None)
    target["style"] = {**style, **recipe["style"], **params}
    target["edit"] = merge(recipe["edit"], target.get("edit", {}))


def animate(clip, choice, limit):
    r, params = choice
    edit = clip.setdefault("edit", {})
    same = [a for a in edit.get("animations", []) if a["type"] != r["type"]]
    length = min(limit, params["duration_s"]) if limit else params["duration_s"]
    edit["animations"] = same + [{"type": r["type"], "resource": r["otio_resource"],
                                  "duration_us": round(length * 1_000_000)}]


def point(action, label, canvas):
    xy = array(action.get(label), label)
    require(len(xy) == 2, label, "请输入两个坐标")
    if label.endswith("_px"):
        require((canvas.get("width"), canvas.get("height")) == (1920, 1080), label,
                "仅 1920×1080 已校准；其他画幅请先量取原生 x、y 后填写 from 或 target")
        x = number(xy[0], label, 0, 1920) / 1920
        y = .5 + (540 - number(xy[1], label, 0, 1080)) / 1910
    else:
        x, y = (number(n, label, 0, 1) for n in xy)
    return {"x": round(x, 7), "y": round(y, 7)}


def lens(action, choice, canvas, fps, hold, resources):
    r, params = choice
    moving = r["implementation"] == "composite"
    base = resources[r["recipe"]["base_id"]] if moving else r
    target = point(action, "target_px" if "target_px" in action else "target", canvas)
    click = int(number(action["click_frame"], "click_frame", 0, integer=True))
    still = round((hold if hold is not None else .5) * fps)
    require(still > 0, "hold_s", "停留至少一帧")
    travel = int(number(action.get("travel_frames", 0), "travel_frames", 1, integer=True)) if moving else 0
    start = click - still - travel
    require(start >= 0, "click_frame", "点击前时间不足，请缩短移动或重新安排剪点")
    # Include the click and a short release. t=1 denotes the last visible sample.
    count = travel + still + max(1, round(fps / 5))
    if moving:
        origin = point(action, "from_px" if "from_px" in action else "from", canvas)
        points = [{"t": 0, **origin, **params}, {"t": travel / (count - 1), **target}, {"t": 1, **target}]
    else:
        points = [{"t": 0, **target, **params}]
    return {"effect": base["plan_alias"], "at": f"{start}f", "duration": f"{count}f",
            "step_frames": r.get("recipe", {}).get("step_frames", 1), "effect_keyframes": points}


def arrange(source, scene, resolved, root, resources):
    fields(scene, "场景", "titles captions highlights cuts actions effects")
    plan = deepcopy(source)
    tracks = array(plan.get("tracks"), "tracks", True)
    fps = Fraction(str(plan.get("fps", 30)))
    require(fps > 0, "fps", "请使用正帧率")
    policy = resolved["policy"]
    choices = resolved["selection"]

    def track(name):
        found = [t for t in tracks if t.get("name") == string(name, "轨道名")]
        require(len(found) == 1, name, "请明确指定唯一的源轨道名")
        return found[0]

    def selected(slot, match=None):
        choice = choices.get(slot)
        if not choice or choice["mode"] == "off":
            return None
        if choice["mode"] == "auto":
            if not match:
                return None
            r = resources[match]
            native = resources[r["recipe"]["base_id"]] if r["implementation"] == "composite" else r
            if r.get("retired") or native.get("retired"):
                return None
            if native["implementation"] == "native" and not native.get("direct_rendered"):
                return None
            return r, {k: p["default"] for k, p in r["params"].items()}
        return resources[choice["id"]], choice["params"]

    def disabled(slot):
        return choices.get(slot, {}).get("mode") == "off"

    for slot in ("filter", "sticker", "transition"):
        if disabled(slot):
            require(not any(slot in c for t in tracks for c in t.get("clips", [])),
                    slot, "源清单已有禁用项，请先确认移除对应片段后重新编排")

    def animation(clip, slot, typ, match=None):
        choice = selected(slot, match)
        if choice:
            # Explicit parameters win over built-in timing rules.
            limit = policy.get("animation_limit_s") if slot not in resolved["overrides"] else None
            animate(clip, choice, limit)
        elif disabled(slot) and "animations" in clip.get("edit", {}):
            edit = clip["edit"]
            edit["animations"] = [a for a in edit["animations"] if a["type"] != typ]

    for name in array(scene.get("titles", []), "titles"):
        title_track = track(name)
        require("clips" in title_track, name, "标题请使用独立 text 片段")
        for clip in title_track["clips"]:
            if "text" not in clip:
                continue
            font = selected("font")
            if font:
                clip.setdefault("style", {})["font"] = font[0]["otio_resource"]
            elif disabled("font"):
                clip.get("style", {}).pop("font", None)
            animation(clip, "title_in", "in", "A001")
            animation(clip, "title_out", "out")

    interval = policy.get("min_interval_s", 0)
    emphasize = policy.get("emphasize", ["key_action", "number", "conclusion"])
    highlights = {}
    for h in array(scene.get("highlights", []), "highlights"):
        fields(h, "重点", "track index kind", "track index kind")
        if h["kind"] in emphasize or "emphasis" in resolved["overrides"]:
            require(h["track"] in scene.get("captions", []), "重点", "请指定字幕轨")
            highlights.setdefault(h["track"], set()).add(number(h["index"], "index", 0, integer=True))
    for name in array(scene.get("captions", []), "captions"):
        t = track(name)
        if disabled("caption"):
            tracks.remove(t)
            continue
        marked = highlights.get(name, set()) if selected("emphasis", "S002") or selected("emphasis_in", "A004") else set()
        if "srt" in t:
            if not marked:
                style_caption(t, selected("caption", "S001"))
                continue
            rows = parse_srt(source_path(root, t.pop("srt")))
            style, edit = t.pop("style", {}), t.pop("edit", {})
            t["clips"] = [dict(row, style=deepcopy(style), edit=deepcopy(edit)) for row in rows]
        require(all(i < len(t["clips"]) and "text" in t["clips"][int(i)] for i in marked),
                name, "重点序号必须指向文字片段")
        previous = -float("inf")
        cursor = 0
        for i, clip in enumerate(t["clips"]):
            if "gap" in clip:
                cursor += seconds(clip["gap"], fps)
                continue
            if "text" not in clip:
                continue
            start = seconds(clip.get("at", cursor), fps)
            cursor = start + seconds(clip["duration"], fps)
            if i in marked and start - previous >= interval and not disabled("emphasis"):
                style_caption(clip, selected("emphasis", "S002") or selected("caption", "S001"))
                animation(clip, "emphasis_in", "in", "A004")
                previous = start
            else:
                style_caption(clip, selected("caption", "S001"))

    cuts = array(scene.get("cuts", []), "cuts")
    # Indices refer to the unmodified source, so insert from the end.
    for cut in cuts:
        fields(cut, "剪点", "track before kind", "track before kind")
        number(cut["before"], "before", 1, integer=True)
    for cut in sorted(cuts, key=lambda c: c["before"], reverse=True):
        kind = cut["kind"]
        require(kind in ("chapter", "ending", "cut"), "剪点", "请标记 chapter、ending 或 cut")
        frequency = policy.get("transition_on")
        if frequency == "none" and "transition" in resolved["overrides"]:
            frequency = None
        if frequency and kind != frequency:
            continue
        choice = selected("transition", "TR002" if kind == "chapter" else None)
        if not choice:
            continue
        clips = track(cut["track"])["clips"]
        idx = int(cut["before"])
        require(idx < len(clips) and "file" in clips[idx-1] and "file" in clips[idx],
                cut["track"], "转场须位于指定轨道相邻的两个画面之间")
        r, params = choice
        clips.insert(idx, {"transition": r["otio_resource"], "duration": params["duration_s"]})

    extra = []
    blur = selected("effect")
    if blur and scene.get("effects"):
        r, params = blur
        clips = []
        for event in array(scene["effects"], "effects"):
            fields(event, "特效", "at duration", "at duration")
            clips.append({**event, "effect": r["plan_alias"], "effect_keyframes": [{"t": 0, **params}]})
        extra.append({"name": r["name"], "clips": clips})
    focus = selected("focus", "FX002")
    if focus and ("key_action" in emphasize or "focus" in resolved["overrides"]):
        clips = []
        previous = -float("inf")
        for action in array(scene.get("actions", []), "actions"):
            fields(action, "操作", "kind click_frame from_px target_px from target travel_frames", "kind click_frame")
            if action["kind"] != "key_action":
                continue
            click = number(action["click_frame"], "click_frame", 0, integer=True)
            if click - previous < fps * interval:
                continue
            clips.append(lens(action, focus, plan.get("canvas", {}), fps, resolved["hold_s"], resources))
            previous = click
        if clips:
            extra.append({"name": focus[0]["name"], "clips": clips})
    # Keep editable text above the effect tracks.
    insertion = next((i for i, t in enumerate(tracks) if "srt" in t or
                      any("text" in c for c in t.get("clips", []))), len(tracks))
    tracks[insertion:insertion] = extra
    return plan


def seconds(value, fps):
    if isinstance(value, str) and value.endswith("f"):
        return float(int(value[:-1]) / fps)
    return number(value, "时间", 0)
