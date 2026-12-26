#!/usr/bin/env python3
"""Create and inspect portable, local-media Jianying OTIOZ drafts."""

import argparse
from fractions import Fraction
import json
import os
from pathlib import Path
import shutil
import stat
import sys
import tempfile
from urllib.parse import quote
import zipfile

from fields import require
from media import probe, source_path
from protocol import Validator
from timeline import Compiler


def reject_constant(value):
    raise ValueError(f"不允许非有限数值：{value}")


def unique(items):
    obj = {}
    for key, value in items:
        if key in obj:
            raise ValueError(f"重复字段：{key}")
        obj[key] = value
    return obj


def decode(data):
    return json.loads(data.decode("utf-8-sig"), parse_constant=reject_constant, object_pairs_hook=unique)


def encode(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"), sort_keys=True, allow_nan=False)


def write_package(output, timeline, paths):
    require(output.suffix.lower() == ".otioz", output, "输出扩展名须为 .otioz")
    require(not output.exists() and not output.is_symlink(), output, "已存在，请选用新文件名")
    output.parent.mkdir(parents=True, exist_ok=True)
    # Fixed timestamps, ordering and paths: build artifacts do not depend on local mtimes.
    with tempfile.TemporaryDirectory(dir=output.parent) as temp:
        pending = Path(temp) / "project.otioz"
        with zipfile.ZipFile(pending, "w") as archive:
            archive.writestr(zipfile.ZipInfo("content.otio"), encode(timeline).encode("utf-8"),
                             compress_type=zipfile.ZIP_DEFLATED)
            for url, src in sorted(paths.items()):
                header = zipfile.ZipInfo(url)
                header.file_size = src.stat().st_size
                with src.open("rb") as reader, archive.open(header, "w") as writer:
                    shutil.copyfileobj(reader, writer, 1024 * 1024)
        # Publish without ever replacing an existing project.
        os.link(pending, output)


def frame_grid(tracks, fps):
    """Flag off-frame cuts. fps describes the intended grid, not a client setting."""
    boundaries = set()
    for track in tracks:
        if track["kind"] == "Video":
            for clip in track["clips"]:
                boundaries.add(clip["at_us"])
                boundaries.add(clip["at_us"] + clip["play_us"])
    frame_us = Fraction(1_000_000, 1) / fps
    off_grid = []
    for us in sorted(boundaries):
        nearest = round(round(us / frame_us) * frame_us)
        if abs(nearest - us) > 1:
            off_grid.append({"cut_us": us, "nearest_us": nearest})
    return {"fps": str(fps), "off_grid": off_grid}


def build(plan, output):
    compiler = Compiler(plan.resolve().parent, decode(plan.read_bytes()))
    timeline = compiler.compile()
    result = Validator(compiler.library.info).validate(timeline)
    result["frame_grid"] = frame_grid(result["tracks"], compiler.fps)
    write_package(output, timeline, compiler.library.paths)
    return {"package": str(output.resolve()), **result}


def pack(source, output):
    """Repackage a local timeline without rebuilding or changing its edit decisions."""
    root = source.resolve().parent
    require(not (root / "extra").exists(), source, "本地子集不支持 extra/，请保留原工程及附加信息")
    timeline = decode(source.read_bytes())
    paths = {}

    def load(url):
        require(url.startswith("media/"), url, "仅支持 media/ 中的素材")
        paths[url] = source_path(root, url)
        return probe(paths[url])

    result = Validator({}, load=load).validate(timeline)
    write_package(output, timeline, paths)
    return {"package": str(output.resolve()), **result}


def read_package(path, folder=None):
    files = {}
    seen = set()
    timeline = None
    with zipfile.ZipFile(path) as archive, tempfile.TemporaryDirectory() as temp:
        for item in archive.infolist():
            key = item.filename
            require(key not in seen and key == item.orig_filename, key, "重复或非法条目")
            seen.add(key)
            require(not stat.S_ISLNK(item.external_attr >> 16), key, "不允许符号链接")
            require(not item.flag_bits & 1, key, "不支持加密条目")
            if key == "content.otio":
                require(item.file_size <= 64 * 1024**2, key, "清单超过本地检查上限 64 MiB")
                timeline = decode(archive.read(item))
            elif key != "media/":
                parts = key.split("/")
                require(parts[0] == "media" and len(parts) >= 2 and
                        all(p not in ("", ".", "..") for p in parts) and
                        ":" not in key and "\\" not in key, key, "仅支持 media/ 中的安全本地文件")
                require(item.compress_size > 0 and item.file_size <= item.compress_size * 500,
                        key, "文件为空或压缩比异常")
                # Only unpack validated media paths, into a fresh private directory.
                target = folder / key if folder else Path(temp) / ("clip" + Path(key).suffix)
                target.parent.mkdir(parents=True, exist_ok=True)
                require(item.file_size < shutil.disk_usage(target.parent).free, key, "磁盘空间不足")
                with archive.open(item) as src, target.open("xb") as dst:
                    shutil.copyfileobj(src, dst, 1024 * 1024)
                files[key] = probe(target)
                if not folder:
                    target.unlink()
    require(timeline is not None, path, "根目录缺少 content.otio")
    result = Validator(files).validate(timeline)
    if folder:
        (folder / "content.otio").write_text(
            json.dumps(timeline, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    return {"package": str(path.resolve()), **result}


def unpack(path, output):
    require(not output.exists() and not output.is_symlink(), output, "目标已存在，请选新目录")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as temp:
        folder = Path(temp) / "project"
        folder.mkdir()
        result = read_package(path, folder)
        folder.rename(output)
    return {"timeline": str(output.resolve() / "content.otio"), **result}


def deeplink(path):
    require(path.is_file() and path.suffix.lower() == ".otioz", path, "需要本机已存在的 .otioz 文件")
    entry = {"sence": "main", "feature": "import_otio",
             "feature_context": {"otioz_url": str(path.resolve())}}
    return "videocut://com.ies.videocut/uganchor/anchor_point/import_otio?featureEntry=" + quote(encode(entry), safe="")


def main():
    parser = argparse.ArgumentParser(description="从本地剪辑清单生成剪映开放草稿（OTIOZ V1.0.0 子集）")
    cmds = parser.add_subparsers(dest="action", required=True)
    cmds.add_parser("probe", help="检查本地素材类型、尺寸和时长").add_argument("files", type=Path, nargs="+")
    make = cmds.add_parser("build", help="打包一份或多份 JSON 清单，默认输出同名 .otioz")
    make.add_argument("plans", type=Path, nargs="+")
    make.add_argument("-o", "--output", type=Path, help="单个工程的目标路径（不覆盖旧文件）")
    unpack_cmd = cmds.add_parser("unpack", help="检查本地 OTIOZ 并展开为可编辑的 content.otio 和 media/")
    unpack_cmd.add_argument("package", type=Path)
    unpack_cmd.add_argument("-o", "--output", type=Path, required=True, help="新目录")
    pack_cmd = cmds.add_parser("pack", help="校验并重打包已有 .otio 和所引用的 media/ 素材")
    pack_cmd.add_argument("timeline", type=Path)
    pack_cmd.add_argument("-o", "--output", type=Path, required=True, help="新的 .otioz 文件")
    cmds.add_parser("check", help="从包内回读时间线并探测实际素材").add_argument("package", type=Path)
    cmds.add_parser("link", help="仅打印本机导入链接，不启动客户端").add_argument("package", type=Path)
    args = parser.parse_args()
    if args.action == "link":
        print(deeplink(args.package))
    elif args.action == "probe":
        for file in args.files:
            print(encode({"file": str(file), **probe(file)}))
    elif args.action == "check":
        print(encode(read_package(args.package)))
    elif args.action == "unpack":
        print(encode(unpack(args.package, args.output)))
    elif args.action == "pack":
        print(encode(pack(args.timeline, args.output)))
    else:
        if args.output and len(args.plans) > 1:
            parser.error("批量构建使用各清单的同名文件，不指定 -o")
        for plan in args.plans:
            try:
                result = build(plan, args.output or plan.with_suffix(".otioz"))
            except (ValueError, OSError) as exc:
                raise ValueError(f"{plan}: {exc}") from exc
            print(encode(result), flush=True)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, zipfile.BadZipFile, OverflowError, NotImplementedError) as exc:
        sys.exit(f"OTIOZ: {exc}")
