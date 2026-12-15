# 本机集成与命令（Antigravity 版）

本插件在同插件目录的 `../ppt-master` 内置完整原样 **PPT Master 6.7.2**（MIT 许可）。执行前先将 `PM` 解析为当前插件内的 `ppt-master` 绝对目录（相对于本 `references/integration.md` 为 `../../ppt-master`，即 `<插件根目录>/skills/ppt-master`），并运行其归属完整检查：

```powershell
python -X utf8 "$PM/scripts/attribution_guard.py"
```

失败立即停止并报告，严禁修补或绕过 `attribution_guard.py` 或修改 PPT Master 安装文件。始终以本机实际脚本 `--help` 和选定路由的文档为准。

## 输入与路由

源工程直接读取其实际 SVG、素材和源内容；新建输出工程，不改动原工程。对于完整视觉重构，PPTX 是事实与设计输入；调用 `source_to_md.py` / `project_manager.py import-sources`（加 `--copy` 保留源文件），检查每项导入结果，退出码 0 不保证全部输入成功。

普通 PPTX 预览转换可调用：

```powershell
python -X utf8 "$PM/scripts/pptx_to_svg.py" $InputPptx -o $PreviewDirectory
```

默认产生 `svg/` 和 `svg-flat/`（仅用于导入预览，不是 roundtrip 编辑工程）。只有选择 Edit Native 并读其运行规范后，才加 `--roundtrip`，其可编辑目录为 `authoring-svg-flat/`。

## 明确授权的 Quick 执行

封面选择在进入本路由前完成。本安装实例默认沿用“封面选定后直接做完整套”的授权；用户要求完整策略确认时改走 Default。只加载 `workflows/profiles/quick-generate.md` 及其触发文档，不混读 Default 流程：

```powershell
python -X utf8 "$PM/scripts/project_manager.py" init art_redesign --dir $OutputParent --quick-generate
python -X utf8 "$PM/scripts/project_manager.py" import-sources $Project $InputPptx --copy
python -X utf8 "$PM/scripts/text_measure.py" calibrate $Project --role "title:Source Han Serif CN:48" --role "body:FZLanTingHei-L-GBK:24"
# 准备资源；主代理编写 svg_output（按阅读动线切分独立顶层 <g id>，多角色显式指定库内特色字体）。
python -X utf8 "$PM/scripts/svg_quality_checker.py" $Project --quick-generate --canonical-authoring --stage final --json
# 默认 native 策略（非显式 static）：编排 PowerPoint 原生分层文字动画与主题切页
python -X utf8 "$PM/scripts/animation_config.py" list-groups $Project
python -X utf8 "$PM/scripts/animation_config.py" scaffold $Project
# 按阅读动线编辑 $Project/animations.json（标题自动入场、内容模块按顺序浮现/擦除、核心数据强调、契合主题切页如 fade/curtains/morph）
python -X utf8 "$PM/scripts/animation_config.py" validate $Project
python -X utf8 "$PM/scripts/svg_to_pptx.py" $Project --quick-generate --no-notes
```

init 实际输出目录含日期，使用其返回路径。七页及以上须在第五页后按运行规范进行 early 检查。不得调用 `finalize_svg.py`，不得绕过 final report 指纹核验。SVG 改动后重新检查再导出。

## Image 对接（Antigravity 内置 Nano Banana · Path B）

本版本采用 PPT Master 的 **host-native（Path B）** 路径，直接调用 Antigravity 内置 **`image-generator`（Nano Banana）** 子代理生成与编辑图片，无需配置外部 API Key，也不新建图片后端：

1. **生成与编辑**：向内置 `image-generator` 子代理下达清晰的自然语言 brief（含镜头、四层提示词、尺寸比例、静区、透明底或编辑目标，并传入本地参考图路径用于风格/身份/局部重绘）。
2. **核验与入库**：拿到 `image-generator` 返回的真实本地文件路径后，先用 `read_file` 核实画面内容与文字笔画，再复制到工程 `images/<filename>`，检查像素尺寸与 Alpha 透明通道（如需透明），更新 `images/image_prompts.json` 对应条目为 `Generated`。
3. **刷新侧栏（不发外部 API 请求）**：调用 `python -X utf8 "$PM/scripts/image_gen.py" --render-md "$Project/images/image_prompts.json"` 与 `analyze_images.py` 更新资源分析；清单字段遵循当前 `$PM/references/image-generator.md` §6。
4. **登记工作台证据**：封面图通过 `pad_cli.py register-cover <pid> <png> --provenance "..." --host antigravity --engine nano-banana` 登记；项目内关键独立素材可通过 `<workbench_root>/scripts/register_asset.py` 以 `execution_environment: "antigravity_session"` 登记。

单张/三候选分别生成，不拼成三宫格；A/B/C 按内容实际需要采用原生、图片或混合实现。

## 局部保留原生的执行路径（Edit Native）

仅选定 Edit Native 时读取本节及其完整运行文档，不与 Quick 混用：

```powershell
python -X utf8 "$PM/scripts/pptx_to_svg.py" $InputPptx -o $NewWorkspace --inheritance-mode both --roundtrip
# 读 authoring-svg-flat/authoring_summary.json，确定实际范围并完成所需确认。
# 主代理在原树中编辑计划页；不改 immutable backing。
python -X utf8 "$PM/scripts/svg_authoring_view.py" "$NewWorkspace/authoring-svg-flat" --refresh-summary
python -X utf8 "$PM/scripts/svg_quality_checker.py" $NewWorkspace --roundtrip --json
python -X utf8 "$PM/scripts/svg_to_pptx.py" $NewWorkspace --roundtrip
python -X utf8 "$PM/scripts/pptx_delivery_check.py" $ActualExportPath
python -X utf8 "$PM/scripts/source_to_md/ppt_to_md.py" $ActualExportPath -o "$NewWorkspace/validation/readback.md"
```

图表/表格数据发生编辑时按接口增加 `--native-charts-and-tables`。

## 宿主机渲染与验证边界

完成 PPT Master checker 与导出后，**必须**通过工作台统一质检门禁完成主题占位/GDI 真名/`<a:ea>` 修复、`native` 原生动画 `<p:timing>` 门禁、Windows PowerPoint 真实渲染与证据链核验：

1. 提交输出并触发 `<a:ea>` 修复 + PowerPoint 实渲染：
   ```powershell
   python -X utf8 "<本 Skill 目录>/scripts/pad_cli.py" submit-output <project_id> "<导出 PPTX>" --host antigravity --engine nano-banana
   ```
2. 用 `read_file` 逐页查看返回的全部 `preview_paths` 渲染图，必要时修复并再次 `submit-output`。
3. 编写绑定最终 `output_sha256` 与每页 `render_sha256` 的 `visual-review.json` 并提交校验：
   ```powershell
   python -X utf8 "<本 Skill 目录>/scripts/pad_cli.py" submit-review <project_id> --review-file "<visual-review.json>" --host antigravity --engine nano-banana
   ```
4. 可选运行 `art_audit.py verify <project> --pptx <output>` 核对原生对象覆盖，最后调用 `pad_cli.py deliver` 导出白名单交付包。
