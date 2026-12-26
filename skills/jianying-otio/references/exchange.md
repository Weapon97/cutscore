# 让另一个 Agent 接着剪

## 拿到的是哪种文件？

`.otioz` 是交换包，根目录有 UTF-8 JSON 文件 `content.otio` 和它引用的 `media/`。单独的 `.otio` 适合看结构、剪点和参数；要复现画面与声音，还需要相对路径一致的素材。普通源工程 ZIP 则可能同时附有清单、字幕、说明，不能直接当作 OTIOZ 导入。

剪映内草稿与先前的交换包是两份独立文件。使用手册描述的是从外部导入；在 macOS 剪映专业版 12.0.0 的草稿菜单和导出面板中未见反向 OTIO 导出。不要把既有交换包称为用户精修后导出的版本。若用户只有成片，可参考它重新分镜，无法从成片还原被遮挡的原始图层。

## 从交换包生成新版本

`OTIO` 指向本技能的 `scripts/otio.py`。以下操作只处理本地文件；`unpack` 会先校验，仅成功时生成新目录。已有展开的时间线和素材时，从第二条开始。

```sh
python3 -B "$OTIO" unpack cut-v1.otioz -o revision
# 在 revision/content.otio 中完成所需修改，保持 media/ 的相对关系
python3 -B "$OTIO" pack revision/content.otio -o cut-v2.otioz
python3 -B "$OTIO" check cut-v2.otioz
```

只分析不改时，`check` 可直接读包，返回轨道名、片段类型、源入点、源长度、实际入点 `at_us` 和播放长度 `play_us`；要研究正文、样式、关键帧等细节再读 `content.otio`。对照修改前后的目标片段、后续剪点和其他轨尾。重打包只收录被引用的本地文件。`pack` 不会更新原剪辑清单，`build` 也不会读取手改的 OTIO。交接时标明当前主版本，以免下一次构建覆盖创作意图。

## 直接改 JSON 时的落点

- 根对象是 `Timeline.1`，`name` 仅为草稿名，画布和封面在 `metadata.jianying`。`tracks.children[]` 是单层 Stack 中的轨道；每条轨的 `children[]` 依次为片段、空白或转场。按 `OTIO_SCHEMA` 识别类型，别假定第一项一定是镜头。
- 改片名找 `Clip.1.media_reference.metadata.jianying.text`；正文和字号在该引用上，位置、旋转、速度、动画及关键帧在片段自身的 `metadata.jianying`。只改 `Clip.name` 不会改屏幕文字。保留未涉及的字段和 UUID。
- 连续的短 `effect` 片段可能是[特效模拟关键帧](plan.md#特效模拟关键帧)。有源清单时改 `effect_keyframes` 后重新 `build`；只有 OTIO 时看各段的 `media_reference.metadata.jianying.resource.adjust_params`，按参数名调整 `value`，不要把清单字段写入 OTIO。
- 镜头用 `source_range.start_time` 和 `duration`，秒数 = `value / rate`。本工具写入的 rate 为 1000000，外来文件须读实际 rate。要移动时间线上的片段，调整前面的时长或 `Gap.1`；不要用修改源入点来整体后移。变速时按播放长度重算关键帧、转场及同步音频。
- `ExternalReference.1.target_url` 使用相对于工程根目录的 `media/` 路径，百分号编码按 URL 解码一次。复用同一 `material_id` 的引用必须一致。只替换一处共用素材时给新引用独立 UUID，按需同步封面指向和额外素材声明。
- 可用 `python3 -B "$OTIO" link cut-v2.otioz` 打印当前电脑的导入链接，不自动打开。链接含本机绝对路径，不作为跨机交付物。真正导入时先回剪映首页。

## 兼容边界

依据《剪映专业版 OTIO 开放草稿协议使用手册》和《剪映专业版 OTIO 协议 V1.0.0》第 2–5、9 章。脚本只处理本地单层 `Clip.1` 子集；不支持任意通用 OTIO、`Clip.2`、在线媒体、平台媒体来源、嵌套、额外附加文件、文字模板或未列出的元数据。即使第三方文件符合更宽的协议，也可能超出工具支持范围。遇到这种文件时保留原件，指出具体字段，不能靠删掉未知数据使检查通过。尤其不要丢掉 `extra/` 中的账号条件或生成记录。
