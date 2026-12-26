# 从选择风格到拿到工程

## 先试一个效果

直接打开[在线图鉴](https://weapon97.github.io/cutscore/)，预览和复制不需要安装 Skill。需要离线使用或在本机按名称调用剪谱时，从 [Releases](https://github.com/Weapon97/cutscore/releases/latest) 下载：

- `cutscore-local.zip`：网页、共享目录服务和 Skill，适合反复套用个人剪谱。
- `jianying-otio.zip`：独立 Skill，适合已有 Agent、只需要生成工程的用户。
- `cutscore-static.zip`：静态网站。解压后在有 `index.html` 的目录运行 `python3 -m http.server 4173 --bind 127.0.0.1`，打开 <http://127.0.0.1:4173/>。

1. 搜「按钮」，桌面端悬停播放，手机点播放。点「移动放大镜」看原片、实测移动和镜径渐变。样片展示的是已录制的参数，右侧「镜径」写入你的方案。
2. 首次打开是三项示例。要从套装原样起步，先点「清空」，在「风格套装」查看并应用；若已有指定或禁用项，先核对保留项。点击方案名称可编辑长期规则。右侧下拉菜单可指定、自动、禁用或恢复继承。
3. 例如选「极简科技」，指定深底白字、渐显、推近和移动放大镜，关闭滤镜。保存为「Mr7 科技教程」。在「本次要求」填「在点击『导出』前对准按钮，停留 1 秒」。点「复制给 Agent」并附上录屏。若无法自动复制，点「选中全文」再手动复制。
4. 「保存为剪谱」保存在当前浏览器。通过「我的剪谱」重命名、复制、设默认、删除或导入；导出 JSON 可带走长期设置。本次补充只随复制文本交接，用 JSON 时请另附这句话。

## 在本机按名称调用

解压本地版后进入 `cutscore-local/`。需要 Python 3.9+。选一个仓库和安装目录以外的专用文件夹，下面以 `~/CutScore` 为例。

```sh
mkdir -p "$HOME/CutScore" "$HOME/.config/cutscore"
printf '%s\n' "$HOME/CutScore" > "$HOME/.config/cutscore/directory"
python3 -B tools/local.py
```

第二行会设置共享目录。也可在网页服务和 Agent 进程中分别设置 `CUTSCORE_HOME` 为同一绝对路径，优先于配置文件。打开 <http://127.0.0.1:4178/?local>，在方案栏点击「写入共享目录」。同名时确认后才替换。成功后即可关闭网页，按 Ctrl+C 停止服务。

将独立包解压出的 `jianying-otio/` 放进 Agent 的技能目录（例如 `~/.codex/skills/`），或使用本地版的 `skills/jianying-otio/`。已有旧版时先备份，确认 Agent 用的是包含 `scripts/score.py` 的版本。让 Agent 重新加载技能，并保证能读共享目录和运行 FFmpeg 的 `ffprobe`。之后可以直接说：「用 Mr7 科技教程剪这段录屏。」再附上新的素材和当次要求。

## 导入剪映和续改

Agent 负责看素材、确定坐标和时间，按 Skill 的 `references/score.md` 编排。成套交付包括 `project.otioz`、`edit.json`、SRT、媒体和本次选择记录。原生资源的下载和权限取决于剪映客户端及账号。

使用国内剪映专业版桌面端 12.0.0+。在首页草稿区点「… → 导入外部剪映草稿」，选择 OTIOZ 将新建本地草稿。验收时先直接导出，再核对标题、字幕、转场和连续特效轨。记录任何手调。示例的三套风格预览为本地合成，不能替代客户端实测。

要续改，优先改 `edit.json` 或其引用的 SRT，再用 `python3 -B "$SKILL_DIR/scripts/otio.py" build edit.json -o v2.otioz`。其中 `SKILL_DIR` 指向技能目录。若只剩 OTIOZ，用 `unpack` 展开后改副本再 `pack`，详见 Skill 的 `references/exchange.md`。剪映内的手动修改不会回写清单。
