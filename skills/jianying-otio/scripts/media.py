"""Local media only: use the stream being cut, not the longest stream in its container."""

import json
import shutil
import subprocess
from fractions import Fraction
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5


def material_id(key):
    return str(uuid5(NAMESPACE_URL, "urn:jianying-otio:" + key))


def source_path(root, relative):
    if not isinstance(relative, str) or not relative or "\\" in relative or ":" in relative:
        raise ValueError(f"请使用工程目录内的相对路径：{relative!r}")
    path = root
    for part in relative.split("/"):
        if part in ("", ".", "..") or "\0" in part:
            raise ValueError(f"路径不可越界或含空段：{relative}")
        path = path / part
        if path.is_symlink():
            raise ValueError(f"不能打包软链接：{relative}")
    if not path.is_file():
        raise ValueError(f"找不到素材：{relative}")
    return path


IMAGES = {".jpg": "mjpeg", ".jpeg": "mjpeg", ".png": "png", ".webp": "webp",
          ".bmp": "bmp", ".tif": "tiff", ".tiff": "tiff"}
TIMED = {".mp4", ".mov", ".m4v", ".mkv", ".webm", ".avi", ".m4a", ".wav",
         ".mp3", ".flac", ".aac", ".ogg", ".aif", ".aiff", ".opus"}


def probe(path):
    path = Path(path)
    if not path.is_file():
        raise ValueError(f"无法读取文件：{path}")
    ext = path.suffix.lower()
    if ext not in IMAGES and ext not in TIMED:
        raise ValueError(f"{path.name}：需要本地静态图或音视频；建议 PNG、MP4、WAV")
    if not shutil.which("ffprobe"):
        raise ValueError("找不到 ffprobe，请先安装 FFmpeg 并加入 PATH")
    args = [
        "ffprobe", "-v", "error", "-protocol_whitelist", "file",
        "-format_whitelist", "png_pipe,jpeg_pipe,webp_pipe,bmp_pipe,tiff_pipe,"
        "mov,mp4,m4a,3gp,3g2,mj2,matroska,webm,avi,wav,mp3,flac,aac,ogg,aiff",
        "-show_entries", "format=format_name,duration:stream=codec_type,codec_name,"
        "width,height,duration,duration_ts,time_base,avg_frame_rate,sample_rate,channels"
        ":stream_disposition=attached_pic", "-of", "json", str(path.resolve())
    ]
    result = subprocess.run(args, capture_output=True, encoding="utf-8", errors="replace")
    if result.returncode:
        raise ValueError(f"无法识别 {path.name}：{result.stderr.strip()}")
    info = json.loads(result.stdout)
    streams = [s for s in info.get("streams", [])
               if not s.get("disposition", {}).get("attached_pic")]
    visual = next((s for s in streams if s["codec_type"] == "video"), None)
    sound = next((s for s in streams if s["codec_type"] == "audio"), None)
    stream = visual or sound
    if not stream or not stream.get("codec_name"):
        raise ValueError(f"{path.name}：无可用媒体流")
    if visual and not (visual.get("width") and visual.get("height")):
        raise ValueError(f"{path.name}：画面尺寸无效")
    fmt = info["format"]
    if ext in IMAGES:
        if stream["codec_name"] != IMAGES[ext] or not fmt["format_name"].endswith("_pipe"):
            raise ValueError(f"{path.name}：扩展名与静态图像不符")
        kind = "image"
    else:
        kind = "video" if visual else "audio"
    details = {"type": kind, "codec": stream["codec_name"], "has_audio": bool(sound)}
    if visual:
        details.update(width=visual["width"], height=visual["height"])
    if kind != "image":
        if stream.get("duration_ts") is not None and stream.get("time_base"):
            seconds = Fraction(stream["duration_ts"]) * Fraction(stream["time_base"])
        else:
            seconds = Fraction(stream.get("duration") or fmt.get("duration") or "0")
        us = round(seconds * 1_000_000)
        if us <= 0:
            raise ValueError(f"{path.name}：读不到正的媒体时长，请重新封装素材")
        details["duration_us"] = us
        if visual:
            details["fps"] = visual.get("avg_frame_rate")
    return details


class Library:
    """Only package referenced files. Keep names stable across cuts and build hosts."""

    def __init__(self, root):
        self.root = root
        self.paths = {}
        self.info = {}
        self.references = {}

    def reference(self, file):
        if not isinstance(file, str):
            raise ValueError("file 必须是路径字符串")
        if file not in self.references:
            src = source_path(self.root, file)
            uid = material_id("file:" + file)
            url = f"media/{uid}{src.suffix.lower()}"
            self.info[url] = probe(src)
            self.paths[url] = src
            self.references[file] = {
                "OTIO_SCHEMA": "ExternalReference.1", "target_url": url,
                "name": src.name, "metadata": {"jianying": {"material_id": uid}}
            }
        return self.references[file]
