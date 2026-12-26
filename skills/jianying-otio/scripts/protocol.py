"""Read the wire format back independently of the shot list. Local V1 profile only."""

from fractions import Fraction
from urllib.parse import unquote
from uuid import UUID

from fields import (LIMIT, array, boolean, canvas, edits, enum, fields, number,
                    require, resource, string, text_style)


def schema(obj, expected, where, allowed, required=""):
    fields(obj, where, "OTIO_SCHEMA " + allowed, "OTIO_SCHEMA " + required)
    require(obj["OTIO_SCHEMA"] == expected, where, f"需要 {expected}")


def metadata(obj, where):
    if "metadata" not in obj:
        return {}
    meta = fields(obj["metadata"], where + ".metadata", "jianying")
    result = meta.get("jianying", {})
    require(isinstance(result, dict), where, "metadata.jianying 应为对象")
    return result


def time_us(obj, where, positive=False):
    schema(obj, "RationalTime.1", where, "value rate", "value rate")
    value = number(obj["value"], where + ".value", 0)
    rate = number(obj["rate"], where + ".rate", positive=True)
    us = round(Fraction(str(value)) * 1_000_000 / Fraction(str(rate)))
    return number(us, where + "（微秒）", 1 if positive else 0, LIMIT, integer=True)


def time_span(obj, where, marker=False):
    schema(obj, "TimeRange.1", where, "start_time duration", "start_time duration")
    start = time_us(obj["start_time"], where + ".start_time")
    duration = time_us(obj["duration"], where + ".duration", not marker)
    require(start + duration <= LIMIT, where, "结束时间越界")
    return start, duration


def markers(items, start, duration, where):
    seen = set()
    for i, mark in enumerate(array(items, where + ".markers")):
        loc = f"{where}.markers[{i}]"
        schema(mark, "Marker.2", loc, "name comment color marked_range", "marked_range")
        when, length = time_span(mark["marked_range"], loc, marker=True)
        require(start <= when < start + duration and when + length <= start + duration,
                loc, "标记必须处于当前截取的源区间")
        require(when not in seen, loc, "同一片段标记起点重复")
        seen.add(when)
        for key in ("name", "comment"):
            if key in mark:
                string(mark[key], loc + "." + key)
        enum(mark.get("color", "RED"), loc,
             "PINK RED ORANGE YELLOW GREEN CYAN BLUE PURPLE MAGENTA BLACK WHITE".split())


def transition(obj, where):
    schema(obj, "Transition.1", where, "in_offset out_offset transition_type metadata name",
           "in_offset out_offset transition_type metadata")
    string(obj["transition_type"], where + ".transition_type")
    left = time_us(obj["in_offset"], where, True)
    right = time_us(obj["out_offset"], where, True)
    require(left == right, where, "转场两侧必须等长")
    res = fields(metadata(obj, where), where, "resource", "resource")["resource"]
    fields(res, where, "panel_id resource_id effect_id source_platform category_id")
    resource(res, where)
    return left + right


class Validator:
    def __init__(self, files, load=None):
        self.files = files
        self.load = load
        self.used = set()
        self.materials = {}
        self.resources = False

    def reference(self, ref, where):
        require(isinstance(ref, dict), where, "引用应为对象")
        if "name" in ref:
            string(ref["name"], where + ".name")
        attr = metadata(ref, where)
        info = {}
        if ref.get("OTIO_SCHEMA") == "ExternalReference.1":
            schema(ref, "ExternalReference.1", where, "name target_url metadata", "target_url")
            fields(attr, where, "material_id")
            url = unquote(string(ref["target_url"], where), errors="strict")
            if url not in self.files and self.load:
                self.files[url] = self.load(url)
            require(url in self.files, where, f"引用不在本地素材包中：{url}")
            self.used.add(url)
            info = self.files[url]
            kind = info["type"]
        else:
            schema(ref, "MissingReference.1", where, "name metadata", "metadata")
            if "text" in attr:
                kind = "text"
                string(attr["text"], where + ".text")
                text_style({k: v for k, v in attr.items() if k not in ("material_id", "text")}, where)
                if "font" in attr:
                    self.resources = True
            else:
                fields(attr, where, "material_id resource material_type", "material_type resource")
                kind = attr["material_type"]
                enum(kind, where + ".material_type", ["sticker", "effect", "filter"])
                resource(attr["resource"], where + ".resource", adjustable=True)
                self.resources = True
        if "material_id" in attr:
            uid = string(attr["material_id"], where + ".material_id")
            require(str(UUID(uid)) == uid.lower(), where, "material_id 应为标准 UUID")
            old = self.materials.setdefault(uid.lower(), (kind, ref))
            require(old == (kind, ref), where, "相同 material_id 的引用不一致")
        return kind, info

    def track(self, track, index):
        path = f"tracks[{index}]"
        schema(track, "Track.1", path, "name children kind metadata", "children")
        track_kind = track.get("kind", "Video")
        enum(track_kind, path, ["Video", "Audio"])
        muted = fields(metadata(track, path), path, "muted").get("muted", False)
        boolean(muted, path + ".muted")
        if "name" in track:
            string(track["name"], path + ".name")
        clips = []
        cursor = 0
        previous_picture = 0
        pending = 0
        for j, obj in enumerate(array(track["children"], path, True)):
            loc = f"{path}.children[{j}]"
            require(isinstance(obj, dict), loc, "轨道内必须为片段对象")
            tag = obj.get("OTIO_SCHEMA")
            if tag == "Gap.1":
                schema(obj, tag, loc, "source_range", "source_range")
                require(not pending, loc, "转场右侧不能是空隙")
                _, length = time_span(obj["source_range"], loc)
                previous_picture = 0
            elif tag == "Transition.1":
                pending = transition(obj, loc)
                require(pending * 2 <= previous_picture, loc, "转场左侧须紧邻足够长的图片或视频")
                previous_picture = 0
                self.resources = True
                continue
            else:
                schema(obj, "Clip.1", loc, "name source_range media_reference markers metadata",
                       "source_range media_reference")
                if "name" in obj:
                    string(obj["name"], loc + ".name")
                ref = obj["media_reference"]
                kind, info = self.reference(ref, loc + ".media_reference")
                require((kind == "audio") == (track_kind == "Audio"), loc, f"{kind} 与 {track_kind} 轨不匹配")
                start, source = time_span(obj["source_range"], loc)
                if kind in ("video", "audio"):
                    require(start + source <= info["duration_us"], loc,
                            f"{ref.get('name', kind)} 截取至 {start+source} 微秒，素材仅 {info['duration_us']} 微秒")
                else:
                    require(start == 0, loc, f"{kind} 不接受源入点")
                edit = metadata(obj, loc)
                length = edits(edit, kind, source, loc + ".edit")
                if edit.get("animations") or "mix_mode" in edit:
                    self.resources = True
                if "markers" in obj:
                    require(kind in ("audio", "image", "video"), loc, "仅普通媒体可设标记")
                    markers(obj["markers"], start, source, loc)
                previous_picture = length if kind in ("video", "image") else 0
                require(pending * 2 <= previous_picture, loc, "转场右侧须紧邻足够长的图片或视频")
                record = {"type": kind, "name": obj.get("name", ref.get("name", kind)),
                          "at_us": cursor, "play_us": length, "source_in_us": start, "source_us": source}
                if pending:
                    record["transition_us"] = pending
                clips.append(record)
                pending = 0
            cursor += length
            require(cursor <= LIMIT, loc, "时间线越界")
        require(not pending, path, "转场右侧缺少画面")
        return {"kind": track_kind, "name": track.get("name", ""), "muted": muted,
                "duration_us": cursor, "clips": clips}

    def validate(self, obj):
        schema(obj, "Timeline.1", "content.otio", "name tracks metadata", "tracks")
        if "name" in obj:
            string(obj["name"], "name")
        stack = obj["tracks"]
        schema(stack, "Stack.1", "tracks", "children", "children")
        meta = fields(metadata(obj, "草稿"), "草稿", "canvas cover media_references")
        canvas(meta.get("canvas", {}))
        tracks = [self.track(t, i) for i, t in enumerate(array(stack["children"], "tracks", True))]
        count = sum(len(t["clips"]) for t in tracks)
        require(count > 0, "tracks", "至少需要一个有效片段")
        for i, ref in enumerate(array(meta.get("media_references", []), "media_references")):
            self.reference(ref, f"media_references[{i}]")
        if "cover" in meta:
            uid = string(meta["cover"], "cover").lower()
            require(uid in self.materials and self.materials[uid][0] == "image", "cover", "封面须引用已声明图片")
        require(self.used == self.files.keys(), "media", "含未引用的文件")
        return {"name": obj.get("name"), "canvas": meta.get("canvas", {}),
                "duration_us": max(t["duration_us"] for t in tracks), "clip_count": count,
                "media_count": len(self.used), "needs_platform_resources": self.resources, "tracks": tracks}
