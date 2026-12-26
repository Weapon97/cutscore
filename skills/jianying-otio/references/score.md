# 把剪谱应用到这次素材

收到「用 Mr7 科技教程剪这段录屏」时，先读长期选择，再看录屏。用 `SKILL_DIR` 指向本技能目录。需要 Python 3.9+ 和 PATH 中的 `ffprobe`，不需要网页服务。

## 确认选择

按用户提供的方式选一条：

```sh
SCORE="$SKILL_DIR/scripts/score.py"
python3 -B "$SCORE" resolve --name "Mr7 科技教程"
python3 -B "$SCORE" resolve --score score.json
python3 -B "$SCORE" resolve --score message.txt
```

- 按名查找只读用户配置的共享目录。`~/.config/cutscore/directory` 里写一行绝对路径；环境变量 `CUTSCORE_HOME` 可为本次进程指定其他目录。两者均未配置、名称不存在或重名时，请用户提供 JSON 或更正配置。不能自行用同名示例或默认套装代替。
- 网页复制的完整要求保存为 UTF-8 `.txt`，保留「剪谱 JSON：」行和末尾「本次补充：」。长期设置用 JSON 行还原；若用户又明确要求修改其中一项，把修改写入本次覆盖。不要解析名字猜测资源 ID。
- 只说风格时，查看[内置规则](presets.json)。例如科技教程用 `{"schema_version":1,"catalog_version":"1.0","name":"本次教程","base_preset":"F001","selection":{}}`。口播用 F002，叙事用 F003；若已有明确选择，先保留。没有套装时也可只在 `selection` 中填需要修改的项。
- 本次明确要求优先于个人单项，单项优先于套装。省略用途才继承；`{"mode":"auto"}` 可按场景选择或不用，`{"mode":"off"}` 禁用，`{"mode":"fixed","id":"FX002","params":{"size":0.2}}` 指定资源及覆盖值。选择的用途、参数和单位见[资源目录](essentials.json)。规则文本由 Agent 结合画面落实到事件，脚本不做自然语言或图像识别。
- 有版本、下架、类别、范围或实测失败提示时，指出具体选项，等用户决定替换、跳过或在客户端手调。不可把「叠化」替换成别的转场。源清单已有禁用项时，先确认要移除哪些片段再改副本。

## 分开准备清单、场景和本次要求

1. 按[清单约定](plan.md)编排 `source.json`、SRT 和媒体。画面按剪点切成相邻片段，标题用独立文字轨，字幕用 SRT 或文字轨，给待编辑轨取唯一名称。用画面确定哪些是关键操作；目标不明确时先问。
2. 用 `scene.json` 指出这次素材里的位置。以下只示意字段；所有轨名、序号、时间和坐标都要从当前清单和画面取得。没有对应事件就省略该数组。

```json
{
  "titles": ["标题"],
  "captions": ["讲解"],
  "highlights": [{"track": "讲解", "index": 2, "kind": "number"}],
  "cuts": [{"track": "录屏", "before": 1, "kind": "chapter"}],
  "actions": [
    {"kind": "click", "click_frame": 60},
    {"kind": "key_action", "click_frame": 240, "travel_frames": 20,
     "from_px": [880, 410], "target_px": [1210, 520]}
  ],
  "effects": [{"at": "30f", "duration": "45f"}]
}
```

- `before` 是原轨右边片段的零基下标，`kind` 为章节 `chapter`、收束 `ending` 或普通剪点 `cut`。转场必须满足[相邻时长限制](plan.md#有真实剪映资源时)。
- `highlights` 的 `index` 从 0 数 SRT 条目或清单片段。只标数字 `number`、结论 `conclusion` 等确需强调的句子。仅个别句子需改样式时会把该 SRT 轨展开为可编辑的文字片段，后续以 `edit.json` 为主。
- 按时间顺序列操作。`click_frame` 从工程第 0 帧起计。普通 `click` 不加镜框。`key_action` 填按钮中心，移动镜还需前一落点和移动帧数。像素值按 1920×1080 左上原点校准；其他画幅改填已校准的 `from`、`target` 两个原生参数数组（x 右正，y 上正）。留出点击前移动和停留时间、点击后约 0.2 秒。检查轨尾是否超出素材。
- `effects` 给出模糊生效区间。固定项若缺少适用的目标、剪点或轨道，请说明缺什么，由用户决定是否调整，不要宣称已经应用。

3. 「这次停留 1 秒」只写到本次的 `take.json`：`{"request":"这次停留 1 秒","hold_s":1}`。如本次明确改变选项，可另加 `"selection":{"filter":{"mode":"off"}}`。`.txt` 已附原话时，只需写 `{"hold_s":1}`；若也写 `request`，两处须一致。无临时要求时省略 `--take`，镜头默认停留 0.5 秒。

## 构建并回读

```sh
python3 -B "$SCORE" arrange --score score.json source.json scene.json --take take.json -o cut-v1
python3 -B "$SKILL_DIR/scripts/otio.py" check cut-v1/project.otioz
```

也可把 `--score score.json` 换成 `--name "Mr7 科技教程"` 或 `--score message.txt`。交付新目录下的 `project.otioz`、`edit.json`、字幕及引用素材。`resolved.json` 是**这次**的选择记录，不作为下一次的个人剪谱。逐项比对剪点、时长、资源、参数、禁用项和文字；需查完整参数时查看包内 `content.otio`。只有实际导出后才能确认剪映画面。
