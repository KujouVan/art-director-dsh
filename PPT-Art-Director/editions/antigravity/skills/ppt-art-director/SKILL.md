---
name: ppt-art-director
description: >
  Antigravity 专属平面美术重设计插件：对已有 PPT Master 初稿工程或 PPTX 做视觉升维与重构。调用 Antigravity 内置 image-generator（Nano Banana）制作封面风格锚点、破型主标与视觉变体，结合本地工作台字体试排、东亚字槽修复与插件内置 PPT Master 导出主要文字与图形可编辑的新 PPTX，并完成宿主机 PowerPoint 实渲染与逐页视觉复核。
---

# PPT Art Director（Antigravity 版）

PPT Master 做 PPT，本插件做平面美术。先读完整初稿与实际页面，再设计。平面设计质量、主题适配、风格连续性优先；默认 Hybrid，适合编辑的文字、数据、图形优先原生，复杂美术与破型主标允许使用宿主原生 Image 能力。保留输入，输出新工程/新版本，不修改 PPT Master 安装文件。

## 使用前先读完整规范

从本节顺序读到文件末行的「PPT Art Director 规范结束」，再选择命令和参数。Windows PowerShell 中，将 `$skillFile` 设为本次加载的 SKILL.md 绝对路径，执行：

```powershell
Get-Content -LiteralPath $skillFile -Encoding UTF8 -Raw -ErrorAction Stop
```

若读取报错，先修正命令并重读。若输出中间被截断、出现省略标记或缺少末行，请分段读取。在每次调用中重设同一个绝对路径，依次将 `$start` 设为 1、21、41……，直到读完。若某一段仍被截断，缩小该段行数，从缺失处继续。

```powershell
$lines = [System.IO.File]::ReadAllLines($skillFile, [System.Text.Encoding]::UTF8)
$end = [Math]::Min($start + 19, $lines.Length)
for ($n = $start; $n -le $end; $n++) { '{0}/{1}  {2}' -f $n, $lines.Length, $lines[$n - 1] }
```

随后按正文指引读取本次任务涉及的引用文档。


## 入口与双端共享底座

本插件通过同目录下的 `workbench.json` 连接本机唯一共享底座（例如 `D:\Agent公共项目\PPT-Art-Director`，含风格图集 `library/mrfz` 与 `library/endfield`、228 款本地字体 `library/fonts`、自定义风格 `styles/`、经典 PPT 项目档案 `projects/` 以及统一新建任务区 `studio-projects/`）。**严禁克隆或复制工作台仓库到临时目录。**

### 统一美术工作台交接（`http://127.0.0.1:8765/#new` · `studio-projects`）

当用户从统一工作台「新建项目」复制来 `studio-projects/w-*/work/task.md` 时，先读取同目录 `brief.json` 确认 `output_format`：
- 若 `output_format == "html"`：改按 `deck-art-director` 插件规范完成 `concept` 或 `author` 阶段，不走 PPTX 链路；
- 若 `output_format == "pptx"`：直接用本插件内置的 `../ppt-master` 整理原文事实并在当前 `work/` 目录下生成可编辑 `draft.pptx`（不改 `record.json`，不递归启动工作台或嵌套其他 Agent），完成后提醒用户回工作台「我的项目」点击 **「检查并接收」**，再点 **「进入 PPTX 重设计」** 转入下方的经典美术升维与 PowerPoint 实渲染闭环。

在 Antigravity 会话中，你直接作为主控执行者，使用 **内置 `image-generator`（Nano Banana）** 生图改图，使用 **同插件内置的 `../ppt-master`** 组稿导出，使用 **`scripts/pad_cli.py` 直驱命令** 接入本地工作台完成导入、登记、`<a:ea>` 修复、宿主机 PowerPoint 实渲染、逐页证据核验与交付打包：

### Antigravity 宿主直驱标准流水线

1. **查看风格 / 导入原稿（并自动渲染原稿页图）**：
   - `python -X utf8 "<本 Skill 目录>/scripts/pad_cli.py" styles`
   - `python -X utf8 "<本 Skill 目录>/scripts/pad_cli.py" import "<PPTX 绝对路径>" --style <style_id> --strategy native`
   - 用 `read_file` 实际查看返回的 `original_previews` 原稿页图。

2. **创建封面任务包（不触发外部后台进程）**：
   - `python -X utf8 "<本 Skill 目录>/scripts/pad_cli.py" prepare <project_id> --stage cover --style <style_id> --mode manual --count <1|3> --notes "<用户需求>" --host antigravity`
   - 读取返回的 `task_path`、`style_snapshot`、`font_catalog` 与参考图路径；用 `read_file` 查看关键参考图。

3. **调用 Antigravity 内置 `image-generator`（Nano Banana）生成封面并登记**：
   - 调用内置 `image-generator` 子代理生成 1 张或 3 张差异化 16:9 封面 PNG（参考图职责、四层提示词、先画满再压暗与破型主标见 [references/image-production.md](references/image-production.md)）。
   - 用 `read_file` 实看生成结果并核对文字笔画无畸形后，登记回工作台：
     `python -X utf8 "<本 Skill 目录>/scripts/pad_cli.py" register-cover <project_id> "<封面 PNG 路径>" --provenance "Antigravity Nano Banana 封面方案说明" --host antigravity --engine nano-banana`
   - 把封面图展示给用户确认（也可提示 `http://127.0.0.1:8765/#projects` 网页灯箱）；**不得未经用户明确授权代选封面**。

4. **确认封面并准备整套任务包**：
   - `python -X utf8 "<本 Skill 目录>/scripts/pad_cli.py" select-cover <project_id> --cover <cover_id|first> --no-run --host antigravity`
   - 如只需局部修改已有新稿：`python -X utf8 "<本 Skill 目录>/scripts/pad_cli.py" prepare <project_id> --stage revision --instruction "<修改意见>" --host antigravity`

5. **多字体戏剧试排 + Nano Banana 素材制作 + 内置 PPT Master 组稿与原生文字动画导出**：
   - **多字体选型（拒绝 2 款保守字打到底）**：先读 `font-catalog.json` 与 [references/font-library.md](references/font-library.md)，按 **魂字手书/特型 + 章节衬线/粗黑 + 引文小楷/仿宋 + 哥特/机能破型英文与大编号 + 清爽正文** 4～5 层角色矩阵跨类选字，调用 `<workbench_root>/scripts/font_library.py specimen` 对真实标题原句、实际字色与底色出 PNG 试排图并看图比稿，锁定多角色字表到 `art-direction.json`（切勿全套退化为单标题体+单正文体）。
   - **生图素材**：按需用内置 `image-generator`（Nano Banana）制作 A/B/C 视觉变体底图、异形透明贴片或风格化破型主标 PNG。
   - **组稿与默认原生分层文字动画**：按 [references/integration.md](references/integration.md) 定位插件内置 `../ppt-master`，先运行 `scripts/attribution_guard.py`；SVG 须按阅读动线切分独立语义顶层 `<g id>`。**除非用户明确选择 `static` 纯静态，默认策略为 `native`——终检通过后必须运行 `animation_config.py list-groups` 编写 `animations.json`（编排标题自动入场、内容/步骤文字按顺序浮现或擦除、核心数据/警示克制强调及契合主题的页间切页），经 `animation_config.py validate` 校验后再调用 `svg_to_pptx.py` 导出！**

6. **提交 PPTX 走宿主机统一质量门禁（自动字体修复 + 原生动画校验 + PowerPoint 实渲染 + 裁判辅助图）**：
   - `python -X utf8 "<本 Skill 目录>/scripts/pad_cli.py" submit-output <project_id> "<导出 PPTX 路径>" --host antigravity --engine nano-banana`
   - 后端会自动完成 `+mj/+mn` 主题占位还原、Windows GDI `nameID=1` 纠偏与 `<a:ea>` 东亚字槽修复、`native` 策略下的 `<p:timing>` 原生动画硬门禁（0 动画稿会被拦截）、SHA-256 指纹计算、宿主机 PowerPoint 逐页渲染，并生成 `contact_sheet_path`（全套并排总览图）、`low_contrast_proof_path`（480px 灰阶低反差模拟图）与 `unchanged_pages_check`（定向修订未选页保护核验）。

7. **多轮打分自检（按工作台 `optimize_rounds` 执行）与逐页证据链结单**：
   - 用 `read_file` 实看 `contact_sheet_path`、`low_contrast_proof_path` 与全部 `preview_paths`。
   - 当工作台设定的 `round_budget.optimize_rounds >= 1` 时，按 5 维扣分制与 P0 否决项评估并调用：
     `python -X utf8 "<本 Skill 目录>/scripts/pad_cli.py" submit-score <project_id> --score-file "<scorecard.json>" --host antigravity --engine nano-banana`
     - 若后端返回 `decision.action == "continue_repair"`：按 `focus_pages`（最弱 1～2 页）与 `recommended_ops`（`overlay_native` / `edit_image` / `replace_bg` / `restructure`）定向修复并重新 `submit-output` + `submit-score`；
     - 若返回 `rollback_to_best`：后端已自动回滚锁定历史最高分版本；
     - 达标早停或到达上限后，按 `task.md` 合约编写最终 `visual-review.json`（含 `scorecard`；若为定向/圈选修订必须包含对应用户原话的 `change_verification`）并提交结单：
       `python -X utf8 "<本 Skill 目录>/scripts/pad_cli.py" submit-review <project_id> --review-file "<visual-review.json 路径>" --host antigravity --engine nano-banana`

8. **单页可视化编辑、圈选修改、历史版本切换与交付打包**：
   - 历史版本查看与切换：`pad_cli.py versions <project_id>` / `pad_cli.py select-version <project_id> --version <version_id>`。
   - 审稿灯箱内可直接点「编辑本页」修改原生文字与坐标，触发宿主机 PowerPoint 单页实时预览并保存为独立新版本（保留原有原生动画与未选页像素）。
   - 聊天带截图或指定区域修订：`pad_cli.py prepare <project_id> --stage revision --base-version <vid> --pages 3 --op-type overlay_native --region 3:0.06,0.08,0.32,0.18 --screenshot "<截图路径>" --instruction "<用户原话>" --host antigravity`（后端自动生成红框标注图并在提交后核验未选页零变动）。
   - 交付导出：`python -X utf8 "<本 Skill 目录>/scripts/pad_cli.py" deliver <project_id> --copy-to "<导出目录>"`
   - 打开可视化对比工作台：`python -X utf8 "<本 Skill 目录>/scripts/open_workbench.py" --input "<PPTX 绝对路径>"`

### 辅助能力：以图建风格提炼与参考图打标（会话直做回写）

当用户要求“以图建风格提炼规则”或“给风格参考图自动打标”时，直接在 Antigravity 会话中完成，无需依赖外部后台进程：
- 用 `read_file` 实际查看参考图；
- 提炼出完整合法的 `style.yaml` 后，用 `pad_cli.py style-save <style_id> --yaml-file <path>`（新建加 `--create`）回写并经工作台严格 Schema 校验；
- 标注每张图的 `page_type`、`features`、`composition`、`notes` 后，用 `pad_cli.py tags-save <style_id> <rel_file> --tags-file <json>` 回写为 `reviewed` 状态。

---

## 1. 读初稿，决定重点

**原稿版式只是输入，不是新设计的约束。**保留内容与信息关系（主次、因果、顺序、对比、归属），重新决定元素位置、分栏、图文比例、视觉重心和阅读路径。旧坐标、旧字号、旧容器与对齐轴不自动继承；仅用户明确要求保留的布局才构成约束。

输入接续与信息保护见 [references/intake.md](references/intake.md)；进入美术审查时读 [references/art-direction.md](references/art-direction.md)。

- 明确用户提供的工程/PPTX；上下文没有路径时只询问这一项，不扫描私人目录猜测输入。
- PPTX：用 PPT Master 的 intake/source conversion 获取文字、数据、素材和页面；同时查看 PowerPoint 渲染页图。转换诊断不能忽略，截图不是完整内容的替代。
- 可以改标题表达、信息层级与构图，不可改事实、数据、引文、专业术语、结论立场或遗漏信息。用输入和输出逐页核对语义。
- `scripts/art_audit.py inspect <input>` 提供只读页序/文本/原生对象摘要；它不是完整 PPT 解析器，也不是美术判断器。

## 2. 选定第一页风格

生成候选及扩展素材前读 [references/image-production.md](references/image-production.md)，其中定义候选差异、参考图职责和背景/前景分工。

先在独立美术准备目录制作封面候选，不启动 Quick 页面制作。默认单张快速方案；用户要求抽卡则生成约三张独立候选，支持组合意见。提示词由当前会话根据初稿构思，以自然语言描述主体、媒介、构图、色彩比例、材质、光线和文字留白，不要求用户手写提示词。

显示实际候选，让用户选择/确认风格；这是主要的审美选择点。已有明确选定的参考或封面可直接沿用，不重复确认。不得伪造选择。

## 3. 视觉变体、三层文字与字体体系

选定封面后建立 A 主视觉、B 常规内容、C 变化展示三种角色。它们是资源复用策略，不是恰好三张图片的配额：允许原生纯色、渐变、几何、图片、纹理或混合，也允许额外素材。每页不必铺满一个背景。

默认 Hybrid，按内容实行**三层文字与媒介分工**：
- **风格化破型主标（Caption）**：输入初稿内容已定稿，封面主标题、章节页大标题及核心展示页的 **2～8 字短主标 / 短英文词组**，允许且鼓励用内置 `image-generator`（Nano Banana）生成风格化破型艺术字（与前景主体前后穿插、上虚下实干箔或半调消融、印刷/金属质感）。正文/展示页局部艺术字优先导出为独立透明 PNG 图块并将对应文字写入该页备注留底；视觉复核必须放大**逐字核验每个汉字笔画**，发现错笔或畸形立刻重绘或回退原生字体。
- **超尺度破型装饰字**：出血大字母、巨型编号与残影水印由 Image 融入画面或作独立图层。
- **正文、要点与数据图表**：长段中文（>15 字）、指标数据、表格与关系图严格保持**原生矢量可编辑**；通过 `pad_cli.py submit-output` 提交后，工作台会自动运行 `scripts/fix_pptx_fonts.py` 修复 `<a:ea>` 东亚字槽，防止 ASCII 命名中文字体在 PowerPoint 中回退微软雅黑。不得谎称图片内部文字可编辑。

参考图检索按 [references/style-library.md](references/style-library.md) 读取；字体选型按 [references/font-library.md](references/font-library.md) 执行原句试排与缺字检查。

## 4. 逐页设计与调度 PPT Master

逐页构图时，从已选风格的 `anti_box_rule`、`frame_breaking`、`micro_density`、`decorative_english` 提取具体做法，转入制作前读 [references/art-direction.md](references/art-direction.md)。

- 按本页内容重新设计整个背景与构图，避免相邻页机械重复；禁止退化为白底纯色矩形框模板，也禁止闲置本地 200+ 字体库而全套仅用两款平庸安全字。
- **默认启用 PowerPoint 原生分层文字动画（`--strategy native`）**：非用户明确要求静图时禁止主动锁 `--strategy static`；每页通过 PPT Master `animations.json`（经 `animation_config.py validate` 校验）实现标题自动入场、内容/步骤/要点按阅读动线逐层浮现、关键指标与警示带克制强调、页间配主题契合切页（如 `fade` / `curtains` / `morph`）；命名独立装饰或背景对象时使用 `PAD_DECOR_` 或 `PAD_BG_` 前缀；仅用户明确选择静态时保持纯静态。
- 读 [references/integration.md](references/integration.md) 并依当前 routing 选择恰好一个生命周期（全套重构选 Generate Quick；保持原生结构的局部修改选 Edit Native）。
- 本安装实例默认沿用“封面选定后直接完成整套，不再逐页确认”的授权进入 Generate Quick；若用户要求完整策略确认则改用 Default。
- 由主代理按 PPT Master 执行规范构建页面，调用其资源处理、字体测量、图表验证、SVG 检查和导出，不另写 PPT 引擎。

## 5. 检查与交付

读 [references/quality-review.md](references/quality-review.md)。运行 PPT Master 必要检查后，必须通过 `pad_cli.py submit-output` 在宿主机 PowerPoint 实际渲染并用 `read_file` 逐页检查文字溢出、遮挡、出界、对比度、汉字笔画、风格连续性与信息保留，再通过 `pad_cli.py submit-review` 写入并核验 `visual-review.json`。

- 用 `art_audit.py verify <project> --pptx <output>` 补充视觉变体资源与原生对象证据。
- 必需图像生成失败、复杂源对象无法保留或导出不支持时，说明具体阻碍，严禁静默降级或伪造视觉复核记录。
- 最终通过 `pad_cli.py deliver` 导出白名单交付包并向用户报告真实验证状态。

PPT Art Director 规范结束
