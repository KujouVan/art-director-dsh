# PPT Art Director（Antigravity Plugin 版）

本插件是 `PPT Art Director` 的 **Antigravity（Gemini）专属正式插件版**，连接本机共享底座（通过 `skills/ppt-art-director/workbench.json` 登记目录，即 `D:\Agent公共项目\PPT-Art-Director`），与共享图库、字体库、PowerPoint 渲染器及本地网页对比工作台协同运行。

## 核心特点

- **Antigravity 原生生图**：直接调用 Antigravity 内置 `image-generator`（Nano Banana）生成与编辑封面、破型主标、视觉变体和独立透明素材，无需额外 API Key。
- **内置 PPT Master 依赖**：本插件在 `skills/ppt-master/` 内自带完整原样 `ppt-master`（MIT 许可，保留完整归属与 `attribution_guard` 校验），随插件一键启停与卸载。
- **统一后端质量门禁**：产出的封面与 PPTX 通过 `pad_cli.py` 直驱命令登记回本地工作台，自动走 `+mj/+mn`/GDI 真名与 `<a:ea>` 东亚字槽修复、`native` 策略 `<p:timing>` 原生动画硬门禁、宿主机 PowerPoint 实渲染、`visual-review.json` 逐页核验与白名单交付打包。
- **统一双格式共享工作台**：在 `http://127.0.0.1:8765/#new` 可从主题、正文、Markdown、TXT、DOCX、PDF 或已有 PPTX 统一新建 **PowerPoint（`.pptx`）** 或 **离线 HTML（`.zip`）** 任务；聊天交接任务可直接复制粘贴到 Antigravity 完成后回工作台点击「检查并接收」。
- **共享底库、双端互通**：本机风格图库、228 款本地字体与 `projects/` / `studio-projects/` 项目目录仅存一份；网页工作台（`http://127.0.0.1:8765/`）提供高清并排对比、审稿灯箱「编辑本页」单页可视化编辑、圈选局部修订、风格/字体管理和交付下载。

## 更新、体检与卸载

在共享底座根目录执行：

```powershell
# 升级/重装 Antigravity 插件
python -X utf8 scripts/install_skill.py upgrade --target antigravity

# 运行插件完整性与环境体检
python -X utf8 scripts/install_skill.py doctor --target antigravity

# 仅卸载本插件（不会删除底座图库、字体和项目档案）
python -X utf8 scripts/install_skill.py uninstall --target antigravity
```
