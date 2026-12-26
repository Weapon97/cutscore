"""CutScore contracts not observable from the gallery alone."""
from copy import deepcopy
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase, main
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills/jianying-otio/scripts"))
from score import RESOURCES, by_name, resolve
from arrange import arrange
from timeline import Compiler
from protocol import Validator

EXAMPLE = ROOT / "examples/tutorial"


def read(name):
    return json.loads((EXAMPLE / (name + ".json")).read_text(encoding="utf-8"))


def fixed(rid, **params):
    return {"mode": "fixed", "id": rid, "params": params}


def score(selection, **base):
    return dict(read("starter"), selection=selection, **base)


class ScoreTests(TestCase):
    def test_identity_and_layers(self):
        personal = read("score")
        reference = resolve(personal)
        with patch.dict(RESOURCES["FX002"], name="新名字"), patch.dict(RESOURCES["FX001"], name="新原生名"):
            self.assertEqual(reference, resolve(personal))
            self.assertEqual(self.apply(personal)["tracks"][1]["clips"][0]["effect"], "放大镜")
        personal["selection"]["focus"] = {"mode": "auto"}
        self.assertEqual(resolve(personal)["selection"]["focus"], {"mode": "auto"})
        del personal["selection"]["focus"]
        self.assertEqual(resolve(personal)["selection"]["focus"]["id"], "FX002")
        once = resolve(personal, {"selection": {"focus": {"mode": "off"}}, "hold_s": 1})
        self.assertEqual(once["selection"]["focus"]["mode"], "off")
        self.assertIsNone(resolve(personal)["hold_s"])

    def test_bad_handoffs(self):
        for patch_data, where in [
            ({"schema_version": 7}, "schema_version"),
            ({"catalog_version": "0.9"}, "catalog_version"),
            ({"selection": {"caption": fixed("A001")}}, "caption.*类别"),
            ({"selection": {"caption": fixed("S099")}}, "S099.*未知"),
            ({"selection": {"focus": fixed("FX002", size=.9)}}, "focus.*size.*0.35"),
            ({"selection": {"transition": fixed("TR004")}}, "硬切.*替换.*跳过"),
            ({"selection": {"filter": {"mode": "off", "id": "FX003"}}}, "filter"),
            ({"hold_s": 1}, "hold_s")
        ]:
            with self.subTest(patch_data), self.assertRaisesRegex(ValueError, where):
                resolve({**read("score"), **patch_data})
        with patch.dict(RESOURCES["FX002"], retired=True), self.assertRaisesRegex(ValueError, "FX002.*下架"):
            resolve(read("score"))

    def test_no_implicit_local_default(self):
        with patch.dict(os.environ, CUTSCORE_HOME=""), self.assertRaisesRegex(ValueError, "未授权"):
            by_name("Mr7 科技教程")
        with TemporaryDirectory() as tmp, patch.dict(os.environ, CUTSCORE_HOME=tmp):
            with self.assertRaisesRegex(ValueError, "找不到"):
                by_name("Mr7 科技教程")
            for filename in ("one.json", "two.json"):
                (Path(tmp) / filename).write_bytes((EXAMPLE / "score.json").read_bytes())
            with self.assertRaisesRegex(ValueError, "多个同名"):
                by_name("Mr7 科技教程")

    def apply(self, personal, scene=None, source=None):
        plan = arrange(source or read("source"), scene or read("scene"), resolve(personal), EXAMPLE, RESOURCES)
        compiler = Compiler(EXAMPLE, plan)
        timeline = compiler.compile()
        Validator(compiler.library.info).validate(timeline)
        return plan

    def test_only_captions_keep_geometry(self):
        original = read("source")
        edit = {"clip": {"transform": {"x": .1, "y": -.54}},
                "keyframes": {"transform": {"y": [{"time_us": 0, "value": -.54}]}}}
        original["tracks"][-1]["edit"] = deepcopy(edit)
        plan = self.apply(score({"caption": fixed("S003", font_size=8)}), source=original)
        self.assertEqual(plan["tracks"][:-1], original["tracks"][:-1])
        self.assertEqual(plan["tracks"][-1]["edit"], edit)
        self.assertEqual(plan["tracks"][-1]["style"]["font_size"], 8)

    def test_resources_and_different_target(self):
        scene = read("scene")
        scene["actions"][1].update(target_px=[960, 540], click_frame=240)
        scene["effects"] = [{"at": "30f", "duration": "15f"}]
        plan = self.apply(score({"effect": fixed("FX003", blur=.35), "focus": fixed("FX001"),
                                 "title_in": fixed("A003"), "font": fixed("T002")}), scene)
        blur, lens, title = [t["clips"][0] for t in plan["tracks"][1:4]]
        self.assertEqual(blur["effect_keyframes"][0]["blur"], .35)
        self.assertEqual((lens["at"], lens["effect_keyframes"][0]["x"]), ("225f", .5))
        self.assertEqual(title["style"]["font"]["name"], "优设标题黑")
        self.assertEqual(title["edit"]["animations"][0]["resource"]["name"], "打字机 I")
        with patch.dict(RESOURCES["FX001"], direct_rendered=False):
            auto = self.apply(score({"focus": {"mode": "auto"}}))
            self.assertEqual(len(auto["tracks"]), 3)

    def test_policies(self):
        scene = read("scene")
        scene["highlights"] = [{"track": "讲解", "index": i, "kind": k}
                               for i, k in enumerate(["ordinary", "number", "conclusion", "number"])]
        tech = self.apply(score({}, base_preset="F001"), scene)
        self.assertEqual(len(tech["tracks"][1]["clips"]), 1)
        self.assertEqual(tech["tracks"][0]["clips"][1]["transition"], RESOURCES["TR002"]["otio_resource"])
        talk = self.apply(score({}, base_preset="F002"), scene)
        captions = talk["tracks"][-1]["clips"]
        self.assertEqual([i for i,c in enumerate(captions) if c["style"]["text_color"] == "#FFDA52"], [1,2,3])
        self.assertEqual(captions[1]["edit"]["animations"][0]["resource"]["name"], "弹入")
        film = self.apply(score({}, base_preset="F003"), scene)
        self.assertEqual(film["tracks"][0], read("source")["tracks"][0])
        self.assertEqual([a["type"] for a in film["tracks"][1]["clips"][0]["edit"]["animations"]], ["in", "out"])
        scene["cuts"][0]["kind"] = "ending"
        ending = self.apply(score({}, base_preset="F003"), scene)
        self.assertEqual(ending["tracks"][0]["clips"][1]["transition"], RESOURCES["TR001"]["otio_resource"])


if __name__ == "__main__":
    main()
