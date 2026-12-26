"""Compare actual timeline fields and referenced media, not ZIP metadata."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
PAIRS = {
    "first-tide": "First-Tide",
    "first-tide-fx": "First-Tide-FX",
    "native12": "First-Tide-Native12",
    "lens": "First-Tide-Lens",
    "ramps": "First-Tide-Ramps",
}


def same(a, b):
    with ZipFile(a) as built, ZipFile(b) as original:
        assert set(built.namelist()) == set(original.namelist()), (a, b)
        assert json.loads(built.read("content.otio")) == json.loads(original.read("content.otio")), a
        for item in original.namelist():
            if item.startswith("media/"):
                assert built.read(item) == original.read(item), item


def check_first_tide(examples, cli):
    plans = [examples / (stem + ".json") for stem in PAIRS]
    batch = cli("build", *plans).splitlines()
    assert len(batch) == len(plans)
    for path, line in zip(plans, batch):
        rebuilt = path.with_suffix(".otioz")
        original = ROOT / "projects" / (PAIRS[path.stem] + ".otioz")
        report = json.loads(cli("check", original))
        build = json.loads(line)
        same(rebuilt, original)
        for key in ("duration_us", "tracks", "media_count", "clip_count"):
            assert report[key] == build[key], (path, key)
        print(path.stem, report["duration_us"] / 1e6, len(report["tracks"]), report["clip_count"])
    roundtrip(cli, examples.parent, ROOT / "projects/First-Tide-Lens.otioz", 94)


def roundtrip(cli, root, ref, clips):
    folder = ref.stem
    destination = folder + ".otioz"
    cli("unpack", ref, "-o", folder)
    cli("pack", folder + "/content.otio", "-o", destination)
    check = json.loads(cli("check", destination))
    assert check["clip_count"] == clips
    same(root / destination, ref)
    assert cli("link", destination).startswith("videocut://")


def regression(root):
    skill = root / "jianying-otio"
    shutil.copytree(ROOT / "skills/jianying-otio", skill)
    examples = root / "examples"
    shutil.copytree(ROOT / "examples", examples, ignore=shutil.ignore_patterns("*.otioz"))

    def run(script, *args):
        return subprocess.check_output([sys.executable, "-B", skill / "scripts" / script, *args],
                                       cwd=root, text=True)

    def cli(*args):
        return run("otio.py", *args)

    print(cli("probe", examples / "tutorial/media/palette.mp4").strip())
    # The original five projects embed full media. Test the entire set when present.
    if (examples / "media").exists() or any((ROOT / "projects").glob("First-Tide*.otioz")):
        check_first_tide(examples, cli)

    sample = examples / "tutorial"
    for name, score in [("Palette-CS06", "starter"), ("Palette-CS16", "score")]:
        output = root / "build" / name
        run("score.py", "arrange", "--score", sample / (score + ".json"), sample / "source.json",
            sample / "scene.json", "--take", sample / "take.json", "-o", output)
        reference = ROOT / "projects" / (name + ".otioz")
        same(output / "project.otioz", reference)
        roundtrip(cli, root, reference, 34)
        print(name, "时间线、素材和重打包与剪映实测工程一致")

    auto = json.loads((sample / "score.json").read_text(encoding="utf-8"))
    auto["selection"] = {"focus": {"mode": "auto"}}
    (root / "auto.json").write_text(json.dumps(auto), encoding="utf-8")
    run("score.py", "arrange", "--score", "auto.json", sample / "source.json",
        sample / "scene.json", "-o", "delivery")
    result = json.loads(cli("check", "delivery/project.otioz"))
    assert len(result["tracks"][1]["clips"]) == 25
    assert result["tracks"][0]["clips"][1]["transition_us"] == 400000
    print("独立 Skill 离线编排通过。")


if __name__ == "__main__":
    with TemporaryDirectory() as folder:
        regression(Path(folder))
