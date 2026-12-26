"""Compile an editable shot list. Plan times: seconds or a frame count like '15f'."""

import re
from fractions import Fraction

from effect_motion import expand_effect, preset
from fields import (LIMIT, array, fields, number, playback_us, require, string)
from media import Library, material_id, source_path


def stamp(us):
    return {"OTIO_SCHEMA": "RationalTime.1", "value": us, "rate": 1_000_000}


def span(start, duration):
    return {"OTIO_SCHEMA": "TimeRange.1", "start_time": stamp(start), "duration": stamp(duration)}


def gap(us):
    return {"OTIO_SCHEMA": "Gap.1", "source_range": span(0, us)}


def extension(values):
    return {"metadata": {"jianying": values}}


def parse_srt(path):
    def seconds(h, m, s, ms):
        require(int(m) < 60 and int(s) < 60, str(path), "SRT 分秒越界")
        return ((int(h) * 60 + int(m)) * 60 + int(s)) * 1000 + int(ms)

    clock = r"(\d+):(\d\d):(\d\d)[,.](\d{3})"
    contents = path.read_text(encoding="utf-8-sig").strip()
    for i, block in enumerate(re.split(r"\n[ \t]*\n+", contents), 1):
        lines = block.splitlines()
        if lines and lines[0].strip().isdigit():
            lines.pop(0)
        match = re.fullmatch(clock + r"\s*-->\s*" + clock, lines[0].strip()) if lines else None
        where = f"{path.name} 第 {i} 条"
        require(match and len(lines) > 1, where, "需要时间码和正文")
        start = seconds(*match.groups()[:4])
        end = seconds(*match.groups()[4:])
        require(end > start, where, "结束时间须晚于开始时间")
        text = "\n".join(lines[1:])
        require(not re.search(r"</?(?:b|u|i|font)\b|-->", text, re.I), where,
                "只支持纯文本 SRT，各条需以空行分隔")
        yield {"at": start / 1000, "duration": (end - start) / 1000, "text": text}


class Compiler:
    def __init__(self, root, plan):
        self.plan = fields(plan, "清单", "name canvas fps tracks cover", "name tracks")
        self.library = Library(root)
        fps = plan.get("fps", 30)
        if isinstance(fps, str):
            require(re.fullmatch(r"[1-9]\d*/[1-9]\d*", fps), "fps", "使用数值或如 30000/1001 的分数")
        else:
            number(fps, "fps", positive=True)
        self.fps = Fraction(str(fps))

    def us(self, value, where, positive=False):
        if isinstance(value, str) and re.fullmatch(r"\d+f", value):
            seconds = Fraction(int(value[:-1])) / self.fps
        else:
            seconds = Fraction(str(number(value, where, 0)))
        return number(round(seconds * 1_000_000), where, 1 if positive else 0, LIMIT, integer=True)

    def marker(self, mark, where):
        fields(mark, where, "at duration name comment color", "at")
        time = span(self.us(mark["at"], where), self.us(mark.get("duration", 0), where))
        return {"OTIO_SCHEMA": "Marker.2", "marked_range": time,
                **{k: mark[k] for k in ("name", "comment", "color") if k in mark}}

    def entry(self, spec, where, slot):
        if "gap" in spec:
            fields(spec, where, "gap")
            length = self.us(spec["gap"], where, positive=True)
            return gap(length), length
        if "transition" in spec:
            fields(spec, where, "transition duration", "duration")
            total = self.us(spec["duration"], where, positive=True)
            require(total >= 2, where, "转场太短")
            half = stamp(round(Fraction(total, 2)))
            return {"OTIO_SCHEMA": "Transition.1", "transition_type": "Custom_Transition",
                    "in_offset": half, "out_offset": half,
                    **extension({"resource": spec["transition"]})}, 0
        return self.clip(spec, where, slot)

    def clip(self, spec, where, slot):
        sources = {"file", "text", "sticker", "effect", "filter"}.intersection(spec)
        require(len(sources) == 1, where, "每个片段只填写 file、text、sticker、effect、filter 之一")
        kind = sources.pop()
        allowed = "at duration name edit " + kind
        if kind == "file":
            allowed += " in markers"
        if kind == "text":
            allowed += " style"
        fields(spec, where, allowed)
        start = self.us(spec.get("in", 0), where + ".in")
        remaining = None
        if kind == "file":
            ref = self.library.reference(spec["file"])
            info = self.library.info[ref["target_url"]]
            if "duration_us" in info:
                remaining = info["duration_us"] - start
            else:
                require(start == 0, where, "图片没有源入点")
        else:
            meta = {"material_id": material_id("clip:" + slot)}
            if kind == "text":
                style = spec.get("style", {})
                require(isinstance(style, dict) and not {"text", "material_id"}.intersection(style),
                        where + ".style", "仅填写文字样式")
                meta.update(text=spec["text"], **style)
            else:
                descriptor = spec[kind]
                if kind == "effect" and isinstance(descriptor, str):
                    descriptor = preset(descriptor, where + ".effect")["otio_resource"]
                meta.update(material_type=kind, resource=descriptor)
            ref = {"OTIO_SCHEMA": "MissingReference.1", **extension(meta)}

        if "duration" in spec:
            duration = self.us(spec["duration"], where + ".duration", positive=True)
        else:
            require(remaining is not None and remaining > 0, where, "需指定正的 duration，或检查入点")
            duration = remaining
        item = {"OTIO_SCHEMA": "Clip.1", "media_reference": ref, "source_range": span(start, duration)}
        if "name" in spec:
            item["name"] = string(spec["name"], where + ".name")
        if "markers" in spec:
            item["markers"] = [self.marker(m, where + ".markers") for m in array(spec["markers"], where)]
        edit = spec.get("edit", {})
        require(isinstance(edit, dict), where + ".edit", "应为对象")
        if edit:
            item.update(extension(edit))
        return item, playback_us(duration, edit.get("speed", 1), where)

    def track(self, track, i):
        path = f"tracks[{i}]"
        fields(track, path, "kind name muted clips srt style edit")
        require(("srt" in track) != ("clips" in track), path, "选用 clips 或 srt 之一")
        if "srt" in track:
            rows = parse_srt(source_path(self.library.root, track["srt"]))
            clips = [dict(row, style=track.get("style", {}), edit=track.get("edit", {})) for row in rows]
        else:
            require("style" not in track and "edit" not in track, path, "请在各片段上填写样式和编辑")
            clips = array(track["clips"], path + ".clips", nonempty=True)
        children = []
        cursor = 0
        # Number material IDs as in a hand-written list of all the short clips.
        slot = 0
        for j, spec in enumerate(clips):
            where = f"{path}.clips[{j}]"
            require(isinstance(spec, dict), where, "片段应为对象")
            if "at" in spec:
                target = self.us(spec["at"], where + ".at")
                require(target >= cursor - 1, where,
                        f"同轨重叠，前一段结束于 {cursor} 微秒；请缩短前段或另开轨道")
                # Adjacent frame counts can differ by 1 µs after rounding.
                if target > cursor + 1 or (not children and target > 0):
                    children.append(gap(target - cursor))
                    cursor = target
            if "effect_keyframes" in spec:
                fields(spec, where, "at duration name effect effect_keyframes step_frames", "effect duration")
                duration = self.us(spec["duration"], where + ".duration", positive=True)
                parts = expand_effect(spec, where, cursor, duration, self.fps)
            else:
                parts = (spec,)
            for part in parts:
                item, length = self.entry(part, where, f"{path}.clips[{slot}]")
                children.append(item)
                cursor += length
                slot += 1
        result = {"OTIO_SCHEMA": "Track.1", "kind": track.get("kind", "Video"), "children": children}
        if "name" in track:
            result["name"] = string(track["name"], path + ".name")
        if "muted" in track:
            result.update(extension({"muted": track["muted"]}))
        return result

    def compile(self):
        name = string(self.plan["name"], "name").strip()
        tracks = [self.track(t, i) for i, t in enumerate(array(self.plan["tracks"], "tracks", True))]
        meta = {"canvas": self.plan.get("canvas", {"ratio": "16:9"})}
        if "cover" in self.plan:
            cover = self.plan["cover"]
            already_used = cover in self.library.references if isinstance(cover, str) else False
            ref = self.library.reference(cover)
            meta["cover"] = ref["metadata"]["jianying"]["material_id"]
            if not already_used:
                meta["media_references"] = [ref]
        return {"OTIO_SCHEMA": "Timeline.1", "name": name,
                "tracks": {"OTIO_SCHEMA": "Stack.1", "children": tracks}, **extension(meta)}
