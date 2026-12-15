# 本机集成与命令（DeepSeek Harness 版）

本技能通过同目录 `workbench.json` 定位本地共享工作台目录（`root`）与服务地址（默认 `http://127.0.0.1:8765/`）。

## PPT Master 定位与校验

先将 `$PM` 解析为已安装的 `ppt-master` 目录（优先相邻 `~/.dsh/skills/ppt-master`，或工作台内 `<workbench_root>/vendor/ppt-master`），运行归属完整校验：

```powershell
python -X utf8 "$PM\scripts\attribution_guard.py"
```

失败立即停止并报告，严禁修改或绕过 `attribution_guard.py`。

## Quick Generate 标准导出与原生动画

```powershell
python -X utf8 "$PM\scripts\project_manager.py" init art_redesign --dir $OutputParent --quick-generate
python -X utf8 "$PM\scripts\project_manager.py" import-sources $Project $InputPptx --copy
# 编写按阅读动线拆顶层 <g id> 的 svg_output/*.svg
python -X utf8 "$PM\scripts\svg_quality_checker.py" $Project --quick-generate --canonical-authoring --stage final --json
# 默认 native 策略必须编排并校验 animations.json
python -X utf8 "$PM\scripts\animation_config.py" list-groups $Project
python -X utf8 "$PM\scripts\animation_config.py" scaffold $Project
# 编辑 $Project\animations.json 后校验并导出
python -X utf8 "$PM\scripts\animation_config.py" validate $Project
python -X utf8 "$PM\scripts\svg_to_pptx.py" $Project --quick-generate --no-notes
```

## 生图与视觉复核适配

- **生图**：若 DSH 已装生图插件（如 `dsh-image-gen`），可直接生图后拷贝进 `$Project\images\`；若已配置外部生图 API Key，可按 `$PM\references\image-generator.md` 使用 `image_gen.py`；若两者均未配置，优先纯矢量/几何/SVG 构图或请用户提供配图，严禁伪造。
- **宿主机门禁与实渲染**：导出后必须通过 `pad_cli.py submit-output` 完成字体槽修复、`<p:timing>` 原生动画检查与 Windows PowerPoint 实渲染。有多模态看图能力时实看 `preview_paths`；纯文本会话须交由用户在工作台（`http://127.0.0.1:8765/#projects`）看图确认后再走 `submit-review` 与 `deliver`。
