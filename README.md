# CutScore · 剪谱

[在线选风格](https://weapon97.github.io/cutscore/) · [下载本地版和 Skill](https://github.com/Weapon97/cutscore/releases/latest) · [使用说明](USAGE.md) · [查看构建](https://github.com/Weapon97/cutscore/actions/workflows/cutscore.yml)

在网页上预览字幕、转场和特效，把选好的方案连同素材交给 Agent，生成可在剪映里继续编辑的多轨工程。网页可独立使用；生成工程需要 [jianying-otio Skill](skills/jianying-otio/SKILL.md)。

> 剪一段软件教程时，用户在网页上选「极简科技风」，把字幕换成「深底白字」，指定用「移动放大镜」强调关键按钮，关闭滤镜，保存为「Mr7 科技教程」。第一次点「复制给 Agent」，将生成的要求和录屏一起交给 Agent。下次在已配置共享预设的本机，只需说：「用 Mr7 科技教程剪今天的录屏。」

**想先看看效果？** 对比 [12 秒原片](examples/tutorial/media/palette.mp4)和[剪映直接导出](evidence/Palette-CS16.mp4)，或下载[可编辑工程](projects/Palette-CS16.otioz)。第 5 秒切换章节，第 9 秒放大镜停在「导出」按钮上。

[首版任务清单](TASKS.md) · [快速复现](#快速复现) · [开发资料](#开发资料) · [产品交互](#产品交互) · [数据与交接](#数据与交接) · [工程设计](#工程设计) · [测试工程](#测试工程) · [首版验收](#首版验收)

## 打开网页，或直接生成教程工程

在仓库根目录使用 Node.js 22.12+ 和 npm：

```sh
npm --prefix web ci
npm --prefix web run dev
```

打开终端显示的网址。初始方案是三项示例；点「风格套装」选择「极简科技」，核对单项差异后应用。「我的剪谱」可导入 [Mr7 科技教程](examples/tutorial/score.json)。复制给 Agent 或导出 JSON，保存到共享目录请看[本地版说明](USAGE.md)。

不用网页也可以试剪这段 [12 秒原创录屏](examples/tutorial/media/palette.mp4)。准备 Python 3.9+、FFmpeg 的 `ffprobe`，使用未占用的输出目录：

```sh
D=examples/tutorial
python3 -B skills/jianying-otio/scripts/score.py arrange --score "$D/score.json" "$D/source.json" "$D/scene.json" --take "$D/take.json" -o out/tutorial
python3 -B tests/tutorial.py out/tutorial full
```

交付目录中 `project.otioz` 可导入，`edit.json` 可续改。应为 12 秒、4 轨、34 段。把 `score.json` 换成 `starter.json`、检查时去掉 `full`，即可复现不加转场的三项工程。换素材后由 Agent 重新看画面，编写源清单与场景。[验收标注](examples/tutorial/expected.json)只用于核对结果。

**看两版直出片的第 5 秒**：[三项版](evidence/Palette-CS06.mp4)直接切到导出设置，[完整版](evidence/Palette-CS16.mp4)只在这里推近，转场时长 0.4 秒。两版均未加滤镜。第 3 秒点「落日」时没有放大；第 9–10 秒，圆镜在「导出」按钮上停稳，随后点击。

## 快速复现

无需启动网页即可检查配套工程。安装 Python 3.9+ 和 FFmpeg（确保 `ffprobe` 在 PATH 中），在仓库根目录执行：

```sh
OTIO=skills/jianying-otio/scripts/otio.py
python3 -B "$OTIO" check projects/Palette-CS16.otioz
python3 -B "$OTIO" unpack projects/Palette-CS16.otioz -o out/editable
python3 -B "$OTIO" pack out/editable/content.otio -o out/repacked.otioz
python3 -B "$OTIO" check out/repacked.otioz
```

预期为 **12 秒、4 轨、34 个片段**，其中放大镜轨 25 段。`needs_platform_resources=true` 表示渲染要用剪映资源。工具不会覆盖已有文件，再次构建请换输出名。

**客户端验收**：使用国内剪映专业版桌面端 12.0.0+，确认首页草稿区有「… → 导入外部剪映草稿」。选取 `.otioz` 会新建本地草稿。先直接导出对比实际画面，再检查可编辑轨道。`check` 只验证本地协议和素材，不判断资源下载、账号权限或渲染是否成功。

## 开发资料

### 剪映协议参考

对接国内剪映专业版时，先看官方《剪映专业版 OTIO 开放草稿协议使用手册》，再按下表查《剪映专业版 OTIO 协议 V1.0.0》。随包工程可直接在本地构建。

| 开发任务 | 完整协议章节 | 关注点 |
|---|---|---|
| 交换包、时间线和多轨 | 第 2–4 章 | `content.otio`、媒体路径、画布、片段、留白和时间单位 |
| 素材、画面与声音 | `5.1–5.4` | 真实资源描述、变换、裁剪、关键帧、音量 |
| 文字与贴纸 | `5.5–5.6` | 字体、描边、动画、花字、气泡、文字模板及互斥条件 |
| 效果与转场 | `5.7–5.9` | 特效参数、滤镜、转场左右片段及持续时间约束 |
| AI 生成记录和账号条件 | 第 6–7 章 | 已有产物记录、引用关系与账号条件，不是生成请求 |
| 样例与兼容性 | 第 8–10 章 | 完整示例、必填组合、不支持的字段、能力矩阵 |

### 代码入口与证据

- [使用说明](skills/jianying-otio/SKILL.md) · [清单字段和示例](skills/jianying-otio/references/plan.md) · [交换与续改](skills/jianying-otio/references/exchange.md)。
- [命令行及打包](skills/jianying-otio/scripts/otio.py) · [清单编译](skills/jianying-otio/scripts/timeline.py) · [媒体探测](skills/jianying-otio/scripts/media.py) · [特效采样](skills/jianying-otio/scripts/effect_motion.py) · [字段检查](skills/jianying-otio/scripts/fields.py) · [时间线回读](skills/jianying-otio/scripts/protocol.py)。
- [资源维护源](resources/catalog.json) 包含字幕、原生候选、组合效果、实测结果及可用资源描述。[随包目录](skills/jianying-otio/references/essentials.json) 由脚本同步。
- [pyJianYingDraft](https://github.com/GuanYixuan/pyJianYingDraft) 的[资源元数据（本批核对版本）](https://github.com/GuanYixuan/pyJianYingDraft/tree/1e228479dda361e312e85f6037002346cf6dca9a/pyJianYingDraft/metadata)可用于查名称、参数和候选资源。它生成的是剪映内部草稿，不作为本项目的输出引擎或运行依赖。**不要把该库的 ID、缓存 ID 和 OTIO 实测 ID 混拼。**

协议决定能表达什么，现有 Skill 决定现在能生成什么，剪映实际导出决定用户能看到什么。三者分别记录。

## 产品交互

### 四条使用路径

| 用户想做的事 | 操作路径 | 交付结果 |
|---|---|---|
| 临时选几个效果 | 搜索或分类浏览 → 播放预览 → 加入方案 → 复制给 Agent | 包含选择、禁用项和创作意图的提示词 |
| 快速套用风格 | 预览整套风格 → 应用套装 → 局部替换 | 其他选项保留，能看清改动了哪一项 |
| 长期复用 | 另存为个人预设 → 命名 → 下次按名称调用 | 通过本地共享目录读取，或跨设备导入 JSON |
| 只用 Agent | 用户描述内容、用途和偏好 → Skill 按场景挑选 | 没有网页也能生成清单、素材包和 OTIOZ |

### 图鉴与搭配器

桌面端使用深色界面，左侧分类，中间大幅预览，右侧固定「我的剪辑方案」。移动端用点按播放，方案可收起，底部保留已选数量和复制入口。视觉重点放在实际效果，而不是资源编号。

- **浏览**：可按名称、口语场景词和标签搜索，按风格、收藏、验证状态筛选。搜「按钮」「教程」「局部强调」都应能找到移动放大镜。首批优先展示有可用内容的分类。
- **分类**：风格套装、字幕、标题、文字动画、视频动画、转场、画面特效、滤镜、贴纸、组合效果。标题可以是字体和动画的组合，不等同于剪映的原生文字模板。
- **预览**：静态资源展示样张，动态资源悬停时静音循环、移开停止；支持点按放大及应用前后对比。能用同一素材就用同一素材。注明「剪映直接导出」「手动修正」或「本地合成」，不能用网页动画冒充剪映效果。
- **详情**：解释适用和不适用的场景、推荐时长、可调参数、原生或组合方式、验证环境及已知限制。未验证项必须能识别；失败项显示原因，不作为自动推荐。
- **搭配**：支持添加、替换、移除、清空、修改参数。每个用途有「指定」「自动」「不使用」三态。应用新套装不得悄悄覆盖用户已明确指定或禁用的项；存在冲突时先展示差异。
- **交接**：面板常驻「保存为剪谱」「复制给 Agent」，另提供导出 JSON。给复制成功的反馈；如浏览器无法写剪贴板，保留可选中的完整文本。

### 预设要描述剪辑方法

[三套内置风格](presets/built-in/)都提供可执行的选用规则和有来源标注的代表性样片。

| 风格 | 默认搭配 | 何时用、何时收手 |
|---|---|---|
| 极简科技 | 口播白字、渐显标题、移动放大镜 | 只在关键操作对准目标；普通点击不重复放大；章节变化才考虑推近 |
| 知识口播 | 口播白字、重点黄字、短句弹入 | 连续口播保持版式稳定；只强调结论或数字，避免每句跳动 |
| 电影叙事 | 克制的片名、渐显渐隐、以硬切为主 | 随镜头内容换景；章节收束可闪黑，禁用夸张气泡和高频动效 |

套装的 `policy` 和 `selection` 表达节奏、转场频率、强调方式、动画限制及禁用项。内置预设可复制、另存为个人版本。个人预设支持新建、编辑、重命名、复制、删除、设为默认、导入与导出。更新公共库时保留个人设置；导入发生同名冲突时让用户选择另存或替换。

## 数据与交接

### 一个资源目录，两个使用入口

目录由同一来源发布给 Web 和 Skill。Web 用它查预览和显示名称；Agent 用它查语义、参数限制和编译方式。资源排序、改名或翻译不得改变稳定 ID。个人预设只保存引用与覆盖值，不复制整套剪映资源描述。

资源记录至少包含：

- **身份**：稳定 ID、名称、分类、数据版本、原生资源或组合配方。
- **选择依据**：标签、适用与避用场景、推荐时长、搭配约束。
- **预览与证据**：样张或视频位置、片段起止秒、预览来源、验证结果、系统及剪映版本、已知问题、来源和已知会员条件。未知条件保持未知。
- **执行参数**：默认值、可调范围、单位和对应编译方法。原生资源关联完整 `otio_resource`，组合效果引用基础资源及处理规则。

[目录中的移动放大镜](resources/catalog.json) 使用稳定 ID `FX002`，通过 `recipe.base_id` 引用原生放大镜 `FX001`。它的默认镜径为 0.2，`recipe.step_frames=1` 表示逐帧采样。剪映原生 ID 只取基础资源的 `otio_resource`。旧清单中的「放大镜」「模糊」通过固定 `plan_alias` 解析，展示名称不参与查找。

移动放大镜的时间和目标位置取决于用户素材，不能照搬红帆样片坐标。Agent 需观察关键画面、确定起止位置与停留点，再生成 `effect_keyframes`。若目标不明确，先确认要突出哪一处。

### 从搭配器传给 Agent

**在线版**可独立部署，使用复制提示词或下载 JSON 交接；浏览器收藏不等于 Agent 已读到预设。**本地版**通过用户选定的共享目录保存个人预设，Skill 读取同一目录。个人数据不放入 Git 仓库或安装目录。两条路径应能表达同样的选择。

下例为[可复用的个人剪谱](examples/tutorial/score.json)。`schema_version` 表示预设结构，`catalog_version` 表示资源目录版本。它们与剪映 OTIO 协议版本无关。

```json
{
  "schema_version": 1,
  "catalog_version": "1.0",
  "name": "Mr7 科技教程",
  "base_preset": "F001",
  "selection": {
    "caption": {"mode": "fixed", "id": "S003"},
    "title_in": {"mode": "fixed", "id": "A001"},
    "transition": {"mode": "fixed", "id": "TR002"},
    "focus": {"mode": "fixed", "id": "FX002", "params": {"size": 0.2}},
    "filter": {"mode": "off"},
    "sticker": {"mode": "auto"}
  },
  "rules": ["仅在章节切换时使用转场", "只强调关键操作，避免连续放大"]
}
```

**「复制给 Agent」** 包括可直接发送的选择说明、一行完整的「剪谱 JSON：」和独立的「本次补充：」。保留整段 UTF-8 文本为 `.txt`，可用 `score.py resolve --score message.txt` 读取。导出 JSON 和按名保存都不写入本次要求。

**解析规则**

1. 优先级为本次明确指令 → 用户对单项的选择 → 套装规则 → 素材及场景匹配 → 默认规则。`fixed` 锁定资源，`off` 禁止该类效果，`auto` 允许 Agent 决定是否使用；未覆盖的项继承套装。
2. 在输入边界校验结构版本、资源 ID、类别和参数范围。固定项缺失、版本无法解析、资源已下架或不适配时，指出受影响的选择，让用户决定替换或跳过。不要静默换款。
3. 将已解析方案写成[现有剪辑清单](skills/jianying-otio/references/plan.md)。字幕合并 `style` 和 `edit`，保留手工位置与关键帧；转场、字体、动画和特效各用对应字段。预设 JSON 不是剪辑清单，不能直接交给 `build`。
4. 构建后回读工程，核对固定项、禁用项、媒体引用、总时长和剪点。对外明确区分「已打包校验」和「已在剪映实际导出确认」。

## 工程设计

**同一个仓库，两个可独立运行的入口。** Web 做预览、选择与配置，Agent 负责理解素材、编排时间线和调用本地工具。用户只装 Skill 也能生成工程，只开网页也能选好方案并复制。

| 模块 | 位置 | 要求 |
|---|---|---|
| Web | `web/` | React + TypeScript + Vite。静态版可部署到 GitHub Pages。本地版支持预设文件交接 |
| 编译与检查 | `skills/jianying-otio/` | 复用现有 Python 实现，保留 `probe / build / check / unpack / pack / link` 和既有清单 |
| 共享数据 | `resources/`、`presets/built-in/`、`schemas/` | 用 JSON 和 JSON Schema 描述资源、套装、个人预设。当前数据从 Skill 的 `references/essentials.json` 迁入，避免同时维护两份 |
| 预览与验证 | `web/public/previews/`、`examples/`、`tests/` | 预览与资源 ID 对应；参考样片、验证结果、回归用例可追溯 |

### 更新和回归

只编辑 `resources/catalog.json` 与 `presets/built-in/`，再同步随包数据。结构变更同步更新 [JSON Schema](schemas/)。Web 在构建时检查资源引用、样片和 Skill 版本。

```sh
python3 -B tools/sync.py
npm --prefix web run build
python3 -B tests/test_score.py
npm --prefix web test
python3 -B tests/regression.py
python3 -B tools/bundle.py
```

浏览器测试需要已安装 Chrome 和空闲的本机 4178 端口。测试使用临时共享目录，把网页导出、三路工程与截图放入 `out/acceptance-*/`。打包脚本把静态版、本地版及独立 Skill 放到 `out/bundles/`。

### 提交后自动推送（可选）

每次克隆后，执行 `git config --local core.hooksPath .githooks` 即可启用 [post-commit](.githooks/post-commit)。此后每次提交都会推送当前分支，新分支首次推送时会自动设置上游。推送失败时，本地提交仍会保留。

### 自动构建与发布

[GitHub Actions](.github/workflows/cutscore.yml) 在 PR 中检查资源同步、构建网页、运行浏览器测试和工程回归。推送到 `main` 并通过检查后，自动部署 GitHub Pages。需要临时打包时，在 Actions → CutScore 选择 **Run workflow**，从 `cutscore-bundles` 取出三个 ZIP，不会更新线上站点。

正式发布时，先将 `web/package.json` 和锁文件的版本更新到目标版本。待 `main` 通过检查后，给该提交打标签并推送，例如版本 1.0.1：

```sh
git tag V1.0.1
git push origin V1.0.1
```

`V` 或 `v` 开头的三段数字标签必须匹配项目版本。检查通过后，工作流创建 GitHub Release 并附上 `cutscore-static.zip`、`cutscore-local.zip` 和 `jianying-otio.zip`。剪映客户端实测在本机单独进行。

### 更新预览

公开版随附 `web/public/previews/` 中的静音短片和样张。客户端预览的 `file`、`start_s`、`end_s` 记录原始导出片及左闭右开的截取区间。维护者持有完整《潮生》素材和导出片时，可运行 `node web/scripts/previews.mjs` 重新截取；`node web/scripts/styles.mjs` 用现有样张和教程录屏生成本地风格样片。两者需要 Chrome、FFmpeg 和中文字库。

**现有数据如何接入**

| 选择 | 从 `essentials.json` 读取 | 写入现有清单 |
|---|---|---|
| 深底白字 | `S003.recipe` 中的样式与编辑参数 | SRT 轨或单个文字片段的 `style`、`edit` |
| 渐显、字体 | `animation` 或 `font` 分类中通过验证的条目 | 动画写入 `edit.animations[]`，设置类型、时长和资源；字体写入 `style.font` |
| 推近 | `TR002` 的 `otio_resource` | 同轨相邻两段图片或视频之间插入 `transition` 并设置时长 |
| 移动放大镜 | `FX002` 配方、`FX001` 的 `keyframe_params` | 单独的 Video 轨填写 `effect`、`duration`、`effect_keyframes`、`step_frames`，由现有脚本展开 |

**边界**

- 不依赖剪映 MCP、剪映 Agent 或额外模型 API。默认无需注册或云数据库。离线可完成本地素材的构建与检查；剪映端的原生资源下载和授权另计。
- 不读写剪映私有草稿。以源清单、SRT 和媒体为可复用输入，OTIOZ 走官方导入。客户端手调不会自动回写清单。若只剩 OTIOZ，按 `unpack → 修改副本 → pack` 续改。
- 常规位移、缩放、旋转使用原生关键帧。移动放大镜等参数变化由多个连续原生特效片段实现；不要把它描述成一条原生特效曲线或自动追踪。V1.0.0 未定义可编辑的原生蒙版字段。
- 目前 Skill 只处理本地单层 `Clip.1` 子集。文字模板、花字、气泡、文字发光、远程媒体及 `extra/` 并非现成能力。不要删掉外部工程的未知字段来通过检查。
- 私人交接与公开发布分开。公开前确认素材、预览、模板和代码的分发权限；不提交个人预设、访问凭据、剪映私有缓存或受限资源文件。截取一段素材仍可能把整份源文件打进 OTIOZ。

## 测试工程

[光屿教程](examples/tutorial/)包含录屏、SRT、场景和剪谱。`projects/` 放可导入的工程，`evidence/` 放直出视频与测量表。

| 场景 | 清单与源文件 | 可导入工程 | 复核重点 |
|---|---|---|---|
| 光屿 · 三项版，12 秒 | [源清单](examples/tutorial/source.json) · [三项选择](examples/tutorial/starter.json) | [CS-06](projects/Palette-CS06.otioz) | [直接导出](evidence/Palette-CS06.mp4) · [逐帧测量](evidence/Palette-CS06-frames.csv) |
| 光屿 · Mr7 科技教程，12 秒 | [录屏与字幕](examples/tutorial/) · [完整剪谱](examples/tutorial/score.json) | [CS-16](projects/Palette-CS16.otioz) | [直接导出](evidence/Palette-CS16.mp4) · [逐帧测量](evidence/Palette-CS16-frames.csv) |

### 光屿教程的实测结果

macOS 剪映专业版 12.0.0，1920 × 1080，30 fps。两份工程均先原样导出，再检查视频、特效、标题和讲解四轨。讲解文字可编辑，导出片中 5 条字幕均为深底白字；标题渐显 0.6 秒。客户端把转场和特效显示为「视频 33」和「视频 32」，名称以工程中的资源 ID 核对，效果以导出画面为准。

逐帧表从 0 计数。圆心取自导出画面的镜框边缘，坐标以左上角为原点。两版均只在第 246–305 帧检出圆镜；第 270–299 帧连续 30 帧，圆心距按钮中心 (1476, 663) 均不到 1 像素。表中的亮度误差以原录屏为参照，标题和字幕栏统计对应区域的亮像素，推近时移入该区域的画面也会计入。

### 原生资源的验收基线

环境：macOS 剪映专业版 12.0.0，1920 × 1080，30 fps。以下是同一份 28 秒试片的定位点。**12 项中有 11 项无需手调即可生效**；3 套字幕预设「口播白字、重点黄字、深底白字」单独计算，不计入这 12 项。

| 时间 | 项目 | 结果 |
|---|---|---|
| 2 秒剪点 | 叠化 | 两张静图间虽有转场图标，直接导出为硬切。不可标为通过 |
| 4 / 6 / 8 秒剪点 | 闪黑、闪白、推近 | 3 项通过 |
| 10–18 秒，每 2 秒一项 | 渐显、渐隐、打字机 I、弹入 | 4 项通过 |
| 18–22 秒 | 抖音美好体、优设标题黑 | 与默认字体同字同字号对照，2 项通过 |
| 22.6–24.4 / 25.6–27.4 秒 | 模糊、放大镜 | 2 项通过 |

**叠化反例**：[直接导出](web/public/previews/TR004.mp4)是硬切；在剪映内重新添加叠化并按提示补重复帧后，[手调版](web/public/previews/TR004-0.mp4)才出现混合帧。正式方案只从 `direct_rendered: true` 的原生条目中自动选用。

### 动态效果的验收基线

- **移动**：1–5 秒每 24 帧更新；5.5–7.5 秒每 3 帧更新；8.5–10.5 秒逐帧更新。实测 240 个应出现圆镜的帧均有圆镜，最后 60 帧有 60 个不同的水平位置。参数中心是 (0.5, 0.5)，向右、向上为正；`y` 不是从画面顶部算的高度比例。
- **大小**：渐变片 1–6 秒，`size` 从 0.08 到 0.35 再回到 0.08。圆镜外径约 185 → 809 → 185 px。
- **放大倍率**：6–11 秒，固定 `size=0.32`，把 `intensity`（面板「远近」）从 0 升至 1 再返回，约 1× → 2× → 1×。数值为 0 仍有镜框；消失需结束特效片段。
- **模糊**：11–16 秒，`blur` 从 0 升至 1 再返回。底图边缘对比度约为初始值的 100% → 6% → 100%，上层字幕仍清晰。以上数值仅作这组素材和客户端的对照。

### 如何回归

运行 `python3 -B tests/regression.py`，独立 Skill 会在临时目录重建两份光屿工程，再拆包、重打包，逐一比对时间线与完整素材。

《潮生》的五份清单保留为编排参考，原片、配乐、完整导出视频和内含原片的工程不随公开仓库分发。维护者在本地配齐 `examples/media/` 和 `projects/First-Tide*.otioz` 后，同一命令会额外比对五个原工程，并检查 94 段的放大镜工程拆包、重打包结果。

## 首版验收

**贯穿用例**：准备一段有明确章节切换、按钮点击和讲解字幕的录屏。网页应用「极简科技风」，选「深底白字」「渐显」「推近」「移动放大镜」，禁用滤镜，要求点击前对准按钮并停留 1 秒，保存为「Mr7 科技教程」。分别走复制提示词、导出 JSON、本地按名称读取三条路径。核对三者解析出的固定资源、参数和禁用项一致，不要求自动剪辑的每个剪点完全相同。

| 验收项 | 通过标准 |
|---|---|
| 已有能力 | 两份教程工程可重建、检查、拆包和重打包；持有原素材时另测五套旧清单。这些本地操作均不要求启动 Web 或剪映 |
| 图鉴 | 12 个原生候选、3 套字幕均可查；能找到移动放大镜。11 项通过与叠化失败清楚区分；组合效果不冒充原生参数曲线 |
| 预览 | 静态可看样张，动态可播放；手机可点按。实测、手调和合成预览标注准确；同类效果可比较 |
| 风格与选择 | 至少 3 套完整风格有样片与规则；替换字幕不改变其他已选项。切换套装时处理冲突，禁用的滤镜不会被自动补回 |
| 个人预设 | 可保存、重命名、复制、编辑、删除、设默认；导出再导入不丢参数，更新公共库不覆盖个人版本 |
| Agent 交接 | 复制内容可直接发送；JSON 可跨设备复用；本地可按名称读取。离线安装的 Skill 能独立解析同版本资源 |
| 异常处理 | 未知 ID、不可用资源和参数越界都指明问题项；不静默替换。无权限写入剪贴板时仍能手动复制 |
| 工程结果 | 生成 OTIOZ、可续改清单及引用素材。实际导入后字幕可编辑、章节处有预期转场、放大镜对准目标并按要求停留、无滤镜；导出视频与选择相符 |

**剪映实测顺序**：先直接导出不带转场的三项工程，再验收带章节推近的完整工程。每次新建剪映草稿前单独取得导入授权。

**后续扩展**：电商带货与综艺娱乐风格、更多实测资源、原生花字与气泡、发光和文字模板、缓入缓出和贝塞尔路径采样、自动跟踪、音乐卡点、去静音、逐字高亮、社区预设分享，以及由 Agent 根据素材推荐几套带预览的方案。这些不阻塞首版。
