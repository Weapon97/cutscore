"""Publish the same catalog and built-ins to the standalone, offline Skill."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REFS = ROOT / "skills/jianying-otio/references"


def main():
    catalog = ROOT / "resources/catalog.json"
    presets = [json.loads(file.read_text(encoding="utf-8"))
               for file in sorted((ROOT / "presets/built-in").glob("*.json"))]
    (REFS / "essentials.json").write_bytes(catalog.read_bytes())
    (REFS / "presets.json").write_text(
        json.dumps(presets, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
