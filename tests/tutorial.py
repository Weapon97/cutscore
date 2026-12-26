"""Read the built OTIOZ, independent of the observation and composition path."""
import sys
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills/jianying-otio/scripts"))
from otio import decode, read_package
from score import RESOURCES


def verify(folder, full=False):
    project = folder / "project.otioz"
    expected = decode((ROOT / "examples/tutorial/expected.json").read_bytes())
    report = read_package(project)
    with ZipFile(project) as z:
        tracks = {t["name"]: t["children"] for t in decode(z.read("content.otio"))["tracks"]["children"]}
        for name in z.namelist():
            if name.startswith("media/"):
                assert z.read(name) == (folder / "media/palette.mp4").read_bytes()
    assert (folder / "tutorial.srt").is_file()
    fps = expected["fps"]
    assert report["duration_us"] * fps == expected["frames"] * 1_000_000
    assert report["media_count"] == 1
    assert all(c["type"] != "filter" for t in report["tracks"] for c in t["clips"])
    info = {t["name"]: t["clips"] for t in report["tracks"]}

    def frame(us):
        return round(us * fps / 1_000_000)

    def pairs(name):
        return zip((c for c in tracks[name] if c["OTIO_SCHEMA"] == "Clip.1"), info[name])

    assert [frame(c["at_us"]) for c in info["录屏"]] == [0] + expected["chapter_cuts"]
    cuts = [frame(c["at_us"]) for c in info["录屏"] if "transition_us" in c]
    assert cuts == (expected["chapter_cuts"] if full else [])
    for c in tracks["录屏"]:
        if c["OTIO_SCHEMA"] == "Transition.1":
            assert c["metadata"]["jianying"]["resource"] == RESOURCES["TR002"]["otio_resource"]
    captions = []
    for c, record in pairs("讲解"):
        style = c["media_reference"]["metadata"]["jianying"]
        assert style["text_color"] == "#FFFFFF"
        assert style["background"] == RESOURCES["S003"]["recipe"]["style"]["background"]
        assert c["metadata"]["jianying"]["clip"]["transform"]["y"] == -.7
        captions.append([frame(record["at_us"]), frame(record["at_us"] + record["play_us"]), style["text"]])
    assert captions == expected["captions"]
    assert len(info["标题"]) == 2
    for c, _ in pairs("标题"):
        assert c["metadata"]["jianying"]["animations"] == [
            {"type": "in", "resource": RESOURCES["A001"]["otio_resource"], "duration_us": 600000}]
    timeline = {}
    last = None
    for c, record in pairs("移动放大镜"):
        native = c["media_reference"]["metadata"]["jianying"]["resource"]
        assert native["resource_id"] == RESOURCES["FX001"]["otio_resource"]["resource_id"]
        params = {p["name"]: p["value"] for p in native["adjust_params"]}
        assert params["effects_adjust_size"] == .2
        assert params["effects_adjust_intensity"] == 1
        start = frame(record["at_us"])
        assert last is None or last == start
        last = frame(record["at_us"] + record["play_us"])
        xy = (params["effects_adjust_horizontal_shift"]*1920, 540-(params["effects_adjust_vertical_shift"]-.5)*1910)
        for i in range(start, last):
            timeline[i] = xy
    ordinary, export = expected["clicks"]
    assert not set(range(*ordinary["no_focus"])).intersection(timeline)
    steady = {timeline[i] for i in range(*export["steady"])}
    assert len(steady) == 1 and len(set(timeline.values())) > 1
    x, y = steady.pop()
    left, top, right, bottom = export["rect"]
    assert left <= x < right and top <= y < bottom
    assert export["frame"] - export["steady"][0] == fps
    print(f"{project}: {report['duration_us']/1e6:g}s · {report['clip_count']} clips · "
          f"{len(info['移动放大镜'])} lens segments · 30 frames at ({x:.1f}, {y:.1f}) · transitions {cuts}")


if __name__ == "__main__":
    verify(Path(sys.argv[1]), "full" in sys.argv[2:])
