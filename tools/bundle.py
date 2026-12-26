"""Pack the static, local and standalone Skill distributions from a clean Web build."""
from pathlib import Path
import sys
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "web/dist"
SKILL = ROOT / "skills/jianying-otio"
OUTPUT = ROOT / "out/bundles"


def files(folder, patterns):
    return sorted(path for pattern in patterns.split() for path in folder.glob(pattern)
                  if path.is_file() and not path.is_symlink() and not path.name.startswith("."))


def package(name, entries):
    path = OUTPUT / (name + ".zip")
    with ZipFile(path, "w", compression=ZIP_DEFLATED) as archive:
        for source, relative in entries:
            archive.write(source, name + "/" + relative.as_posix())
    print(path.relative_to(ROOT))


def main():
    if not (DIST / "index.html").is_file():
        sys.exit("请先执行 npm --prefix web run build")
    OUTPUT.mkdir(parents=True, exist_ok=True)
    site = files(DIST, "index.html mark.svg assets/*.js assets/*.css previews/*.mp4 previews/*.jpg")
    skill = files(SKILL, "SKILL.md agents/openai.yaml scripts/*.py references/*.md "
                         "references/essentials.json references/presets.json assets/slate.json assets/media/sunmark.png")
    usage = ROOT / "USAGE.md"
    package("cutscore-static", [(f, f.relative_to(DIST)) for f in site] + [(usage, Path(usage.name))])
    package("cutscore-local", [(f, f.relative_to(ROOT)) for f in [usage, ROOT / "tools/local.py", *site, *skill]])
    package("jianying-otio", [(f, f.relative_to(SKILL)) for f in skill])


if __name__ == "__main__":
    main()
