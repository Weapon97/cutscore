"""Sample plan-only effect controls into contiguous, ordinary Jianying effects."""

import json
from bisect import bisect_left
from fractions import Fraction
from functools import lru_cache
from itertools import groupby
from pathlib import Path

from fields import array, number, require, resource, string


@lru_cache(maxsize=1)
def presets():
    path = Path(__file__).resolve().parents[1] / "references" / "essentials.json"
    catalog = json.loads(path.read_text(encoding="utf-8"))
    return {p["plan_alias"]: p for p in catalog["resources"]
            if "plan_alias" in p and p["direct_rendered"]}


def preset(name, where):
    choices = presets()
    require(name in choices, where, "可选：" + " / ".join(choices) + "，或填写完整特效资源描述")
    return choices[name]


def controls(points, params, where):
    """A missing channel at a point does not interrupt the other channels' curves."""
    curves = {}
    last = -1
    for i, point in enumerate(array(points, where, nonempty=True)):
        path = f"{where}[{i}]"
        require(isinstance(point, dict) and "t" in point and len(point) > 1,
                path, "需要进度 t 和至少一项特效参数")
        t = number(point["t"], path + ".t", 0, 1)
        require(t > last, path + ".t", "进度须严格递增")
        last = t
        for key, value in point.items():
            if key == "t":
                continue
            require(key in params, path + "." + key, "仅支持：" + " / ".join(params))
            number(value, path + "." + key, 0, 1)
            curves.setdefault(key, []).append((t, value))
    return curves


def interpolate(curve, t):
    i = bisect_left(curve, (t,))
    if i == 0:
        return curve[0][1]
    if i == len(curve):
        return curve[-1][1]
    a, start = curve[i - 1]
    b, end = curve[i]
    return start + (end - start) * ((t - a) / (b - a))


def expand_effect(spec, where, start_us, duration_us, fps):
    effect = spec["effect"]
    if isinstance(effect, str):
        entry = preset(effect, where + ".effect")
        base = entry["otio_resource"]
        params = entry.get("keyframe_params")
        require(params, where + ".effect", "此预设未声明可调节的参数")
        label = effect
    else:
        resource(effect, where + ".effect", adjustable=True)
        base = effect
        declared = base.get("adjust_params", [])
        params = {p["name"]: p for p in declared}
        require(params and len(params) == len(declared), where + ".effect.adjust_params",
                "请声明要调节的参数，名称不能重复")
        label = "特效"
    label = string(spec.get("name", label), where + ".name")
    points = spec["effect_keyframes"]
    curves = controls(points, params, where + ".effect_keyframes")
    step = int(number(spec.get("step_frames", 1), where + ".step_frames", 1, integer=True))

    frame_us = Fraction(1_000_000, 1) / fps
    first = round(start_us / frame_us)
    frames = round(duration_us / frame_us)
    require(abs(round(first * frame_us) - start_us) <= 1, where, "模拟关键帧的起点须对齐整帧")
    require(frames > 0 and abs(round(frames * frame_us) - duration_us) <= 1,
            where + ".duration", "模拟关键帧需整帧时长，如 60f")
    count = (frames + step - 1) // step
    require(count > 1 or len(points) == 1, where, "轨迹只采到一点，请缩小 step_frames 或延长片段")
    require(count <= 50_000, where, "单条轨迹超过 50000 次采样，请增大 step_frames")

    # Keep the original resource's parameter order and any unanimated settings.
    defaults = {p["name"]: p for p in base.get("adjust_params", [])}
    active = [(p, curves[key]) for key, p in params.items() if key in curves]

    def sample(i):
        # Endpoints belong to the first and last visible samples, not the out-point.
        t = i / (count - 1) if count > 1 else 0
        values = defaults.copy()
        for param, curve in active:
            values[param["name"]] = dict(param, value=round(interpolate(curve, t), 7))
        return list(values.values())

    # Merge holds and round absolute frame boundaries to avoid cumulative drift.
    begin = start_us
    for index, (settings, group) in enumerate(groupby(range(count), key=sample), 1):
        end_frame = first + min((max(group) + 1) * step, frames)
        end = round(end_frame * frame_us)
        yield {"name": f"{label} {index:02d}", "effect": dict(base, adjust_params=settings),
               "duration": (end - begin) / 1_000_000}
        begin = end
