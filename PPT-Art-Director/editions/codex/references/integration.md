# 本机集成与命令

2026-10-26 核对：PPT Master 6.7.2，安装于 `<用户技能目录>/ppt-master`；执行时以会话提供路径和实际版本为准。本 Skill 不更改依赖。

## Codex 会话直驱

从当前 Codex 技能目录读取安装器生成的 `workbench.json`。其中 `edition` 为 `codex`，`root` 定位共享图库、字体、项目和脚本，`url` 定位本地服务（默认 `http://127.0.0.1:8765/`）。核对 `/api/version` 的根目录和版本与登记一致；本协议对应 0.3.0。版本漂移时保留只读查询，提示升级。直驱要求底座实现本版的 `auto_run: false` 和复核 API；旧底座继续使用原有后台流程。后台可用性见 `codex_available`，当前会话直驱无需启动 `executor.py`。

以下 PowerShell 片段沿用同一项目。将 `$SkillDir` 设为当前技能绝对目录；按实际输入、CLI 返回值和用户选择填入变量。

```powershell
$cli = Join-Path $SkillDir 'scripts/pad_cli.py'
python $cli styles
python $cli import $InputPptx --style $StyleId --strategy native
python $cli prepare $ProjectId --stage cover --style $StyleId --count 1 --host codex
```

从返回的 `task_path` 读任务书，按 `style_snapshot`、`font_catalog` 和实际参考图准备封面。使用内置 `image_gen`，取得真实图片路径后逐张登记。来源说明写明实际参考和制作方式，`--engine gpt-image` 对应本例实际引擎。向用户展示已登记的候选，按其确认或已有明确授权取得候选 ID。

```powershell
python $cli register-cover $ProjectId $CoverPath --provenance $Provenance --host codex --engine gpt-image
python $cli select-cover $ProjectId --cover $CoverId --no-run --host codex
```

选封面会创建 deck 任务。直接读取返回的新任务书和快照，在当前会话按下文选定的 PPT Master 路由完成制作。局部修改以 `prepare $ProjectId --stage revision --instruction $Instruction --host codex` 领取修改任务。任务调用方负责提交；收到后台任务书的子进程遵循任务书的结果 schema。

```powershell
python $cli submit-output $ProjectId $OutputPptx --host codex --engine gpt-image
```

底座先按字体目录修复东亚字体映射（`<a:ea>`），再计算最终散列并用 PowerPoint 渲染。核对 `ea_font_fix`、`active_job`、`job_dir` 和 `output_sha256`。打开 `preview_paths` 返回的每一张最终 PNG，逐页检查。按该任务书的 schema 编写 visual-review.json，绑定本次成品散列、每页实渲染 PNG 的路径和 `render_sha256`，写入实际观察。发现问题先修正、重新提交成品并核对新证据，全部解决后填写 `unresolved: []`。

```powershell
python $cli submit-review $ProjectId --review-file $ReviewPath --file $OutputName --host codex --engine gpt-image
python $cli deliver $ProjectId --copy-to $DeliveryDirectory
```

`$OutputName` 使用此次提交后项目 output 目录内的实际 PPTX 文件名。仅在复核返回 `static_reviewed` 且指向本次成品后执行最后的白名单导出。

## 输入与路由

源工程直接读取其实际 SVG、素材和源内容。新建输出工程，不在原工程改动。对于完整视觉重构，PPTX 是事实与设计输入；调用 `source_to_md.py` / `project_manager.py import-sources`，后者保存 `analysis/<stem>.identity.json`、`<stem>.slide_library.json` 和 `source_profile.json`。检查每项导入结果，退出码 0 不保证全部输入成功。`--copy` 保留源文件。

普通 PPTX 的预览转换可调用：

```powershell
python "$PM/scripts/pptx_to_svg.py" $InputPptx -o $PreviewDirectory
```

默认产生 `svg/` 和 `svg-flat/`；这只是导入预览，不是 roundtrip 编辑工程。只有选择 Edit Native 并读其运行规范后，才加 `--roundtrip`，它的可编辑目录为 `authoring-svg-flat/`。不要把普通导入输出直接当 canonical SVG 导出。

源工程的原有 spec/lock 可在美术审查中读取；Quick 输出不继承这些文件。输入原生结构若要求严格保持，用 Native 路线；Generate 重构不能承诺母版、动画或所有源对象逐字节保留。

## 明确授权的 Quick 执行

封面选择在进入本路由前完成。本安装实例已获用户“选定后直接做完”的默认授权，沿用该意图使用下列路径；用户要求策略确认时改走 Default。只加载 `workflows/profiles/quick-generate.md` 以及它触发的文档，不加载 Default 过程。先读完它规定的 planning batch 和 execution core，再按页面需求加载图像/图表等模块。

```powershell
python "$PM/scripts/project_manager.py" init art_redesign --dir $OutputParent --quick-generate
python "$PM/scripts/project_manager.py" import-sources $Project $InputPptx --copy
python "$PM/scripts/text_measure.py" calibrate $Project --role "title:Source Han Serif CN:48" --role "body:FZLanTingHei-L-GBK:24"
# 准备资源；主代理编写 svg_output（按阅读动线切分独立顶层 <g id>，多角色显式指定库内特色字体）。
python "$PM/scripts/svg_quality_checker.py" $Project --quick-generate --canonical-authoring --stage final --json
# 默认 native 策略（非显式 static）：编排 PowerPoint 原生分层文字动画与主题切页
python "$PM/scripts/animation_config.py" list-groups $Project
python "$PM/scripts/animation_config.py" scaffold $Project
# 按阅读动线编辑 $Project/animations.json（标题自动入场、内容模块按顺序浮现/擦除、核心数据强调、契合主题切页如 fade/curtains/morph）
python "$PM/scripts/animation_config.py" validate $Project
python "$PM/scripts/svg_to_pptx.py" $Project --quick-generate --no-notes
```

init 实际输出目录含日期，使用其返回路径。七页及以上须在第五页后按运行规范进行 early 检查。图表按 verify-charts；notes/animations 按真实需求启用。不得调用 `finalize_svg.py`；不得绕过 final report 的指纹核验。SVG 改动后重新检查再导出。使用默认导出位置保留备份/postflight。

## Image 对接

本机可用内置 `image_gen`，按 imagegen Skill 调用；无需读取或打印 API key。使用 PPT Master host-native（Path B）：工具生成 → 获取真实输出路径 → 复制到 `images/<filename>` → 核实尺寸 → 更新原生 manifest `Generated`。调用 `image_gen.py --render-md <manifest>` 只产生提示词侧栏，不发起 API 请求。`analyze_images.py` 更新资源分析。清单字段详见当前 `references/image-generator.md` §6 和 `image-base.md`，不要造另一套后端清单。

单张/三候选分别调用；A/B/C 按实际需求选择原生、图片或混合实现，三者是视觉角色，不限制背景文件数。封面图保留为风格锚点。检查与参考编辑可按用户明确要求查看生成图。透明前景使用工具真实 alpha 输出。

## 局部保留原生的执行路径

仅选定 Edit Native 时读取本节及其完整运行文档。当前 6.7.2 的关键命令如下，不与 Quick 混用：

```powershell
python "$PM/scripts/pptx_to_svg.py" $InputPptx -o $NewWorkspace --inheritance-mode both --roundtrip
# 读 authoring-svg-flat/authoring_summary.json，确定实际范围并完成所需确认。
# 主代理在原树中编辑计划页；不改 immutable backing。
python "$PM/scripts/svg_authoring_view.py" "$NewWorkspace/authoring-svg-flat" --refresh-summary
python "$PM/scripts/svg_quality_checker.py" $NewWorkspace --roundtrip --json
python "$PM/scripts/svg_to_pptx.py" $NewWorkspace --roundtrip
python "$PM/scripts/pptx_delivery_check.py" $ActualExportPath
python "$PM/scripts/source_to_md/ppt_to_md.py" $ActualExportPath -o "$NewWorkspace/validation/readback.md"
```

图表/表格数据发生编辑时按接口增加 `--native-charts-and-tables`。不使用 `project_manager.py init`，不创建 `svg_output/`，不手写 Generate 的页面元数据。页序未变时无需 `page_plan.json`；改变页序/重复页时由当前 Native schema 定义映射。输出命名取实际命令返回值。

## 验证边界

先通过 PPT Master checker、export postflight，再在 Windows PowerPoint 打开输出并导出页图，检查每页；仅关闭由本次自动化打开的文档，不关闭用户已有窗口。原生对象可由 OOXML 摘要辅助核验。数值/引文核对对照源页语义进行，不能仅靠全局字符串存在判断。

可选安装 `<用户配置的 ComfyUI CLI>` 和 `comfyui-manager`、`comfyui-animatool` Skill；未因目录存在就宣称视频可运行。MiniMax H3 节点、首尾帧参数和 MP4 嵌入均需另行实测，第一版不实现这些接口。
