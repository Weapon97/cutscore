#!/usr/bin/env python3
"""Resolve a CutScore handoff, then apply observations to a separate edit plan."""
import argparse
from copy import deepcopy
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile

from fields import array, fields, number, require, string
from media import source_path
from otio import build, decode, read_package

REFS = Path(__file__).resolve().parents[1] / "references"
CATALOG = decode((REFS / "essentials.json").read_bytes())
RESOURCES = {r["id"]: r for r in CATALOG["resources"]}
BUILTINS = {p["id"]: p for p in decode((REFS / "presets.json").read_bytes())}
PREFIX = "剪谱 JSON："


def shared_folder():
    folder = os.environ.get("CUTSCORE_HOME")
    config = Path.home() / ".config/cutscore/directory"
    if folder is None and config.is_file():
        folder = config.read_text(encoding="utf-8").strip()
    require(folder, "共享目录未授权", "请在 ~/.config/cutscore/directory 写入共享目录绝对路径，或提供剪谱 JSON")
    root = Path(folder).expanduser()
    require(root.is_absolute() and root.is_dir(), root, "共享目录不可用，请核对绝对路径和读取权限")
    root = root.resolve()
    install = REFS.parent
    # A source checkout or a local bundle has the same skills/ layout.
    if install.parent.name == "skills" and (install.parents[1] / "web").is_dir():
        install = install.parents[1]
    require(not root.is_relative_to(install), root, "共享目录须位于仓库和 Skill 安装目录之外")
    return root


def matching_files(root, name):
    matches = []
    for path in root.iterdir():
        if path.suffix != ".json" or path.is_symlink() or not path.is_file():
            continue
        try:
            item = decode(path.read_bytes())
        except ValueError as exc:
            raise ValueError(f"{path.name}：无效 JSON，请修复或移出共享目录") from exc
        if isinstance(item, dict) and "selection" in item and item.get("name") == name:
            matches.append((path, item))
    return matches


def by_name(name):
    matches = matching_files(shared_folder(), name)
    require(matches, name, "找不到同名剪谱，请先写入共享目录或提供 JSON")
    require(len(matches) == 1, name, "有多个同名剪谱，请重命名或明确指定 JSON 文件")
    return matches[0][1]


def handoff(path):
    if path.suffix.lower() != ".txt":
        return decode(path.read_bytes()), ""
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    rows = [i for i, line in enumerate(lines) if line.startswith(PREFIX)]
    require(len(rows) == 1, path, "请使用网页复制的完整文本，或改用剪谱 JSON")
    i = rows[0]
    note = "\n".join(lines[i+1:])
    require(note.startswith("本次补充："), path, "缺少本次补充，请重新复制")
    return decode(lines[i][len(PREFIX):].encode()), note[len("本次补充："):].strip()


def validate_selection(selection, where):
    fields(selection, where, " ".join(CATALOG["slots"]))
    for slot, c in selection.items():
        loc = where + "." + slot
        fields(c, loc, "mode id params", "mode")
        if c["mode"] in ("auto", "off"):
            fields(c, loc, "mode")
            continue
        require(c["mode"] == "fixed", loc, "请指定 fixed、auto 或 off")
        rid = string(c.get("id"), loc + ".id")
        r = RESOURCES.get(rid)
        loc += " " + rid
        require(r, loc, "未知 ID，请核对目录或重新选择")
        require(slot in r["slots"], loc, "类别不符，请改选" + CATALOG["slots"][slot])
        require(not r.get("retired"), loc, "资源已下架，请确认替换或跳过")
        require(r["verification"]["status"] != "failed", loc,
                r["name"] + "：" + r["verification"]["note"] + " 请决定替换、跳过或手调。")
        if r["implementation"] == "composite":
            native = RESOURCES.get(r["recipe"]["base_id"])
            require(native and not native.get("retired") and native.get("direct_rendered"),
                    loc, "基础特效不可用，请确认替换或跳过")
        params = fields(c.get("params", {}), loc, " ".join(r["params"]))
        for key, value in params.items():
            p = r["params"][key]
            number(value, loc + "." + key, p["min"], p["max"])


def resolve(score, take=None):
    take = {} if take is None else take
    fields(score, "剪谱", "schema_version catalog_version name base_preset selection rules",
           "schema_version catalog_version name selection")
    fields(take, "本次要求", "request selection hold_s")
    for key in ("schema_version", "catalog_version"):
        require(type(score[key]) == type(CATALOG[key]) and score[key] == CATALOG[key],
                key, f"版本不兼容，请使用 {CATALOG[key]} 或更新 Skill")
    name = string(score["name"], "name")
    require(name.strip() == name and len(name) <= 80 and "\n" not in name, "name", "使用 1–80 字单行名称，首尾不留空格")
    base = {}
    if "base_preset" in score:
        pid = string(score["base_preset"], "base_preset")
        require(pid in BUILTINS, pid, "未知套装，请核对目录或移除基础套装")
        base = BUILTINS[pid]
    rules = [string(rule, "rules") for rule in array(score.get("rules", []), "rules")]
    choices = {}
    for label, layer in [("base_preset", base), ("selection", score), ("本次要求", take)]:
        selected = layer.get("selection", {})
        validate_selection(selected, label)
        for slot, c in selected.items():
            lower = choices.get(slot, {})
            if c["mode"] == "fixed" and c["id"] == lower.get("id"):
                c = dict(c, params={**lower.get("params", {}), **c.get("params", {})})
            choices[slot] = deepcopy(c)
    for choice in choices.values():
        if choice["mode"] == "fixed":
            r = RESOURCES[choice["id"]]
            params = {k: p["default"] for k, p in r["params"].items()}
            params.update(choice.get("params", {}))
            choice["params"] = params
    if "hold_s" in take:
        number(take["hold_s"], "本次停留秒数", positive=True)
    require(isinstance(take.get("request", ""), str), "request", "请填写本次要求文本")
    return {"name": name, "schema_version": score["schema_version"], "catalog_version": score["catalog_version"],
            "base_preset": base.get("id"), "selection": choices, "policy": base.get("policy", {}),
            "overrides": sorted(set(score["selection"]) | set(take.get("selection", {}))),
            "rules": [*rules, *base.get("rules", [])], "request": take.get("request", ""),
            "hold_s": take.get("hold_s")}


def deliver(source, scene, resolved, output):
    from arrange import arrange
    root = source.resolve().parent
    original = decode(source.read_bytes())
    plan = arrange(original, scene, resolved, root, RESOURCES)
    files = {t["srt"] for t in original["tracks"] if "srt" in t}
    if "cover" in plan:
        files.add(plan["cover"])
    for track in plan["tracks"]:
        files.update(c["file"] for c in track.get("clips", []) if "file" in c)
    require(not output.exists() and not output.is_symlink(), output, "已存在，请换用新目录")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as temp:
        folder = Path(temp) / "delivery"
        folder.mkdir()
        for file in files:
            src = source_path(root, file)
            dst = folder / file
            dst.parent.mkdir(exist_ok=True, parents=True)
            shutil.copyfile(src, dst)
        for filename, obj in (("edit.json", plan), ("resolved.json", resolved)):
            with (folder / filename).open("x", encoding="utf-8") as f:
                json.dump(obj, f, ensure_ascii=False, indent=2)
                f.write("\n")
        package = folder / "project.otioz"
        build(folder / "edit.json", package)
        report = read_package(package)
        folder.rename(output)
    return {"package": str(output / package.name), "duration_us": report["duration_us"],
            "tracks": [t["name"] for t in report["tracks"]], "clip_count": report["clip_count"]}


def main():
    parser = argparse.ArgumentParser(description="剪谱解析与编排（不导入剪映）")
    commands = parser.add_subparsers(dest="action", required=True)
    for action in ("resolve", "arrange"):
        cmd = commands.add_parser(action)
        mode = cmd.add_mutually_exclusive_group(required=True)
        mode.add_argument("--score", type=Path, help="个人剪谱 JSON 或网页复制的完整 TXT")
        mode.add_argument("--name", help="按 CUTSCORE_HOME 目录中的剪谱名称读取")
        cmd.add_argument("--take", type=Path, help="Agent 为本次请求写的覆盖 JSON")
        if action == "arrange":
            cmd.add_argument("source", type=Path, help="源清单")
            cmd.add_argument("scene", type=Path, help="看过素材后记录的场景与剪点")
            cmd.add_argument("-o", "--output", type=Path, required=True, help="新的交付目录")
    args = parser.parse_args()
    score, note = handoff(args.score) if args.score else (by_name(args.name), "")
    take = decode(args.take.read_bytes()) if args.take else {}
    if note:
        require(isinstance(take, dict) and take.get("request", note) == note, "本次要求", "请核对复制文本与 take.request")
        take = dict(take, request=note)
    result = resolve(score, take)
    if args.action == "arrange":
        require(not result["request"] or args.take, "本次补充", "先将本次要求落实到场景和 --take，不自动猜测自然语言")
        result = deliver(args.source, decode(args.scene.read_bytes()), result, args.output)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, OverflowError) as exc:
        sys.exit(f"剪谱：{exc}")
