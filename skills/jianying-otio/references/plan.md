# 从分镜到清单

将清单放在项目根目录。清单里的素材路径与 SRT 路径均相对该目录，使用正斜杠，不用绝对路径、父目录或软链接。普通素材推荐 H.264 MP4、PNG / JPEG、WAV。先用 `probe` 确认类型、时长和是否带声；静态图没有源时长。

## 一个 5 秒片头

例中 `shot.mp4` 至少长 3.5 秒，`voice.wav` 至少长 4 秒。先截取 3 秒视频，以 1.5 倍速播放 2 秒，再显示图片 3 秒。标题与后一个画面错开 6 帧，配音在 0.5 秒处进入。

```json
{
  "name": "山下的早晨",
  "fps": 30,
  "canvas": {"ratio": "16:9", "width": 1920, "height": 1080},
  "cover": "media/hill.png",
  "tracks": [
    {"name": "镜头", "clips": [
      {"file": "media/shot.mp4", "in": 0.5, "duration": 3,
       "markers": [{"at": 2, "name": "回头", "color": "CYAN"}],
       "edit": {"speed": 1.5, "volume": 0}},
      {"file": "media/hill.png", "duration": "90f",
       "edit": {"keyframes": {"scale": {
         "x": [{"time_us": 0, "value": 1}, {"time_us": 2900000, "value": 1.05}],
         "y": [{"time_us": 0, "value": 1}, {"time_us": 2900000, "value": 1.05}]
       }}}}
    ]},
    {"name": "片名", "clips": [
      {"text": "山下的早晨", "at": "66f", "duration": "84f",
       "style": {"font_size": 14, "text_color": "#FFF2DB", "bold_width": 0.008},
       "edit": {"clip": {"transform": {"x": 0, "y": 0.25}}}}
    ]},
    {"name": "配音", "kind": "Audio", "clips": [
      {"file": "media/voice.wav", "at": 0.5, "duration": 4,
       "edit": {"volume": 0.9, "fade_in_us": 20000, "fade_out_us": 200000}}
    ]}
  ]
}
```

## 编排与时间

- 根对象必须有 `name`、非空 `tracks`。`canvas` 默认 16:9；指定尺寸优先于 `ratio`，改横竖屏时同步改宽高或只留比例。`cover` 为图片路径，可单独提供，不占用时间线。
- 轨道并行，从 0 开始。先排主画面，叠加画面、文字各占独立 `Video` 轨（默认）；纯音频用 `"kind":"Audio"`。`muted:true` 整轨静音；名称用于源文件辨识，不保证成为客户端轨道名。
- `in`、`at`、`duration`、`gap` 用数字秒或整帧字符串 `"15f"`。`fps` 默认 30，可填数值或 `"30000/1001"`。选择目标剪辑帧率，优先用整帧规划画面切点；导入后可能因客户端取整相差一帧。
- `in` 是音视频源入点，`duration` 是**变速前**的截取长度，省略时用至素材末尾。播放长度 = 源长度 ÷ `edit.speed`（0.1–100）。图片、文字和资源片段必须给出展示时长。
- 同轨默认顺接。`at` 是相对工程零点的**播放**时间，空白自动补为 Gap；也可写独立的 `{"gap":0.25}`。同轨不能重叠，画中画或交叠字幕另开轨。总长看最长轨道，留意音乐拖尾。
- `markers` 仅给普通文件；`at` 是素材绝对源时间，非工程时间，须在截取区间内。可填 `duration`（默认点标记）、`name`、`comment`、`color`（如 RED、ORANGE、CYAN）。示例的 2 秒标记映射至工程第 1 秒。
- 每个 `edit.keyframes` 数组至少一个点，按 `time_us` 严格递增；从本片段播放起点计微秒，首点 ≥ 0，末点**小于**变速后播放时长。线性插值，静态初值与首点保持一致。

## 字幕、画面和声音

整条 SRT 轨道用下例对象替代带 `clips` 的轨道。支持 UTF-8 纯文本、多行和空档，各条以空行分隔，不支持样式标签或同轨重叠。每条转为独立可编辑文本，原 SRT 留在工程源目录，修改后重建。

```json
{
  "name": "字幕",
  "srt": "dialogue.srt",
  "style": {"font_size": 7, "text_color": "#FFFFFF", "alignment": "center",
            "border": {"color": "#10131A", "width": 0.07, "mode": "outer"}},
  "edit": {"clip": {"transform": {"x": 0, "y": -0.70}}}
}
```

- 文字 `style` 写在 `text` 同级，支持字号（pt）、十六进制 `#RRGGBB`、`alignment`、`bold_width`、`letter_spacing`、`line_spacing`、`typesetting`、`opacity`、斜体、下划线、`background`、`border`、`shadow` 和 `curve`。颜色不带 Alpha，透明度单独填 0–1。不要把字号放到变换里。
- `edit.clip` 含 `transform`（画布中心为零，右 / 上为正）、`scale`（x/y 正倍率）、`rotation`（度）、`flip`（horizontal / vertical 布尔值）。`edit.keyframes` 只支持画面 `transform.x/y`、`scale.x/y`、`rotation`，以及独立音频的 `volume`。轴用嵌套对象表示，旋转和音量直接用点数组。
- 图片、视频支持 `edit.crop`：left、top、right、bottom 均为 0–1，须围成正面积。静态 `edit.corner_pin` 可填 upper_left、upper_right、lower_left、lower_right 的 x/y；相对素材中心，右 / **下**为正，默认左上角 (-1,-1)。资源贴纸也可四角变形。
- 音视频 `edit.volume` 为非负倍率，1 原声，0 静音。仅独立音频可用 `fade_in_us`、`fade_out_us` 或 `keyframes.volume`。需要调视频原声音量曲线时，先分离音轨，原视频静音，另建 Audio 轨并匹配截取和变速。

## 有真实剪映资源时

普通本地工程不需要平台资源。只有拿到适配目标平台的资源描述才添加。描述对象要求字符串 `resource_id`、`effect_id`、`panel_id`；不可推断两个 ID 相同。`source_platform`（0 或 1）、`category_id` 沿用提供方的值。脚本只核对结构，不能判断授权、下载或渲染效果。

- 文字 `style.font` 用面板 `fonts`；图片、视频 `edit.mix_mode` 用 `mix`。两者需要描述对象，不接受字体名或模式名字符串。
- `edit.animations` 是 `type`、`duration_us`、`resource` 组成的对象数组。图片和视频使用面板 `video`，类型 in / out / group；普通文字和贴纸使用 text / sticker，类型 in / out / loop。每类最多一次；除 loop（周期）外总时长不超过片段播放长度。
- `sticker`、`effect`、`filter` 三者之一可以替代 `file`，值为资源描述对象，另给 `duration`，均用 Video 轨。`effect` 也可直接填「放大镜」或「模糊」，由脚本读取[常用清单](essentials.json)。全局特效和滤镜不设变换或速度。
- 转场在同轨相邻两条普通视频或图片之间插入单独一项：`transition` 填资源描述对象，`duration` 填转场总长度。两侧自动平分，转场不推进时间线。0.4 秒转场要求前后各至少播放 0.8 秒；不能跨 Gap、跨轨或连放。没有真实资源时保留硬切，或与用户确认另一种实际可交付的效果。

精确字段白名单与范围见 [fields.py](../scripts/fields.py) 的 `text_style`、`geometry`、`keyframes` 和 `edits`。

## 特效模拟关键帧

在主画面之外增添这条轨道。30 fps 下，放大镜从第 3 秒开始，用 2 秒从左侧移到右侧，途中向下扫过画面：

```json
{
  "name": "细节",
  "clips": [{
    "effect": "放大镜", "at": 3, "duration": "60f", "step_frames": 1,
    "effect_keyframes": [
      {"t": 0, "x": 0.2, "y": 0.5, "size": 0.2},
      {"t": 0.5, "y": 0.4},
      {"t": 1, "x": 0.8, "y": 0.5}
    ]
  }]
}
```

- `t` 是从首个到最后一个采样点的相对进度（0–1），严格递增。各参数独立线性插值，首点前、末点后保持不变。例中 `size` 固定，`x` 匀速向右，只有 `y` 在中途转向。要停留，把同一组位置写在停留开始和结束两个点上。
- `step_frames` 是更新间隔，默认 1。例中每帧更新有 60 段，改为 3 则有 20 段。相邻参数相同时合并；尾段不足一步时只占剩余帧。起点和时长须对齐整帧，多点轨迹至少需两次采样，单条上限 50000 次。要对准片段的某一帧，用步长 1，按 `t = 帧号 / (总帧数 - 1)` 计算，帧号从 0 开始。
- 放大镜可调 `x`、`y`、`size`、`intensity`，数值均为 0–1。中心为 (0.5, 0.5)，向右、向上为正。**y 不是从顶端算的高度比例**。在 1920×1080 实测画面中，对准从左上角量得的目标像素 (X, Y)，可用 `x ≈ X / 1920`、`y ≈ 0.5 + (540 - Y) / 1910` 估算。例中 `y=0.4` 对应约第 731 行。其他画幅先校准。跟随移动物体要从画面取点，脚本不会自动识别目标。
- **扩大镜框**调 `size`，**放大镜内细节**调 `intensity`（剪映面板的「远近」）。在 macOS 剪映 12.0.0 的 1920×1080、30 fps 导出中，`size` 从 0.08 到 0.35 时外径约从 185 增至 809 px；固定 `size=0.32` 时，`intensity` 从 0 到 1 对应约 1 到 2 倍。降到 0 仍有镜框；要让镜框消失，在该处结束特效片段。
- 模糊渐强可写 `{"effect":"模糊","duration":"30f","effect_keyframes":[{"t":0,"blur":0},{"t":1,"blur":0.65}]}`。同一客户端实测 `blur` 从 0 升到 1 再回到 0，底图先模糊后恢复，上层字幕保持清晰。若用完整的 `effect` 描述，在控制点中用其 `adjust_params` 声明的原始参数名，模拟范围限 0–1。

`build` 把控制点展开为首尾相接的原生特效片段。不要给全局特效写 `edit.keyframes`。需要改轨迹时编辑原清单再构建，`unpack` 只能读到展开后的各段。
