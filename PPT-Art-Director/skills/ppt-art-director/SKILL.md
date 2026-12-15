---
name: ppt-art-director
description: >
  对已有 PPT Master 初稿工程或 PPTX 做平面美术重设计。用 Image 制作封面风格锚点和三种基础视觉变体，按内容自由重构页面，再由 PPT Master 导出主要文字与图形可编辑的新 PPTX。适用于整套视觉增强、重点页重设计；不是从零内容生成或视频优先工作流。
---

# PPT Art Director

PPT Master 做 PPT，本 Skill 做美术。先读完整初稿与实际页面，再设计。平面设计质量、主题适配、风格连续性优先；默认 Hybrid，适合编辑的文字、数据、图形优先原生，复杂美术允许 Raster。保留输入，输出新工程/新版本，不修改 PPT Master 安装文件。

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


## 入口与依赖

### 先接入唯一主工作台（支持网页操作与任意聊天直接遥控）

本机唯一整合后的工作台与资源大本营固定位于 `workbench.json` 登记的目录（含风格图集 `library/mrfz` 与 `library/endfield`、字体库 `library/fonts` 和动态配置 `config/motion`）。**严禁在任何临时聊天目录克隆或复制工作台仓库！** 无论当前会话处于哪个工作区沙箱，一律通过本 Skill 自带的 `scripts/pad_cli.py`（通过登记的 url 访问本地 HTTP API）遥控宿主机工作台：

1. **通过聊天调度可选后台（工作台 executor.py 调用 codex.exe，项目使用 codex_cli 模式）**：
   - 查看可用风格：`python "<本 Skill 目录>/scripts/pad_cli.py" styles`
   - 导入原稿并等待解析渲染：`python "<本 Skill 目录>/scripts/pad_cli.py" import "<PPTX 绝对路径>" --style mrfz-paper-editorial --strategy native`
   - 生成封面候选并拿回封面图路径：`python "<本 Skill 目录>/scripts/pad_cli.py" cover <project_id> --style <style_id> --mode manual --notes "<用户需求>" --wait`
     （将返回的封面图展示给用户确认，或提供 `http://127.0.0.1:8765/#projects` 网页入口供用户点选；不得未经用户确认代选封面，除非用户在当前请求中已明确指定或授权直接采用生成的单张方案完成成品！）
   - 确认封面并全自动完成整套重设计 + 宿主机 PowerPoint 渲染 + 逐页视觉复核：`python "<本 Skill 目录>/scripts/pad_cli.py" deck <project_id> --cover <cover_id> --wait`
   - 局部修改单页：`python "<本 Skill 目录>/scripts/pad_cli.py" revise <project_id> --instruction "第 2 页：..." --wait`
   - 导出干净交付成品包：`python "<本 Skill 目录>/scripts/pad_cli.py" deliver <project_id> --copy-to "<导出目录>"`

2. **打开网页工作台交互**：
   - 运行 `python "<本 Skill 目录>/scripts/open_workbench.py" --input "<PPTX 绝对路径>"` 即可自动校验主目录归属、导入原稿并返回 `http://127.0.0.1:8765/#projects`。

3. **处于工作台后台子进程执行（输入含 `jobs/<id>/task.md`）时**：
   - 直接履行当前阶段任务并按给定 schema 输出结果，不再启动 UI、不重复调用 `pad_cli.py` 创建递归任务。注意：无头沙箱中不要调用 PowerPoint COM（会报 `0x80070520`），导出 PPTX 后返回 `ready_for_render`，由外层宿主机自动执行 PowerPoint 渲染并发起第二轮真实看图视觉复核。


4. **在当前 Codex 会话制作与多轮打分/圈选修订（v0.4）**：导入项目后用 `prepare` 领取任务（支持 `--optimize-rounds 0~3`、`--target-score` 及修订时的 `--base-version`/`--pages`/`--op-type`/`--region`/`--screenshot`），完成封面并登记，得到用户选择后用 `select-cover --no-run` 领取整套任务。成品经 `submit-output` 实渲染并自动产出 `contact-sheet.png` 与 `low-contrast-proof.png`；按工作台优化轮次调用 `submit-score` 执行 5 维扣分与保优防退化，最终逐页看图提交 `submit-review`（定向修订须含 `change_verification` 与未选页零变动核验）后交付；随时可用 `versions` / `select-version` 查看和切换历史轮次。命令、来源标记与版本条件见 [Codex 会话直驱](references/integration.md#codex-会话直驱)。

读取当前会话提供的 `ppt-master/SKILL.md`，保留其绝对目录为 PM。先运行其 attribution_guard，再读 routing；失败立即停止该依赖，不修补或绕过。使用本机实际脚本 `--help` 和选定路由的文档，不假设在线最新版接口相同。安装检查与已验证命令见 [references/integration.md](references/integration.md)。

使用 Codex 原生生图能力，加载 `imagegen` Skill 并使用内置 `image_gen` 工具（PPT Master 的 host-native 路径）。不新建图片 API 后端。ComfyUI、Photoshop、Blender 不是基础依赖；仅用户请求视频或特定编辑时加载对应工具规范。

## 1. 读初稿，决定重点

**原稿版式只是输入，不是新设计的约束。**保留内容与信息关系（主次、因果、顺序、对比、归属），重新决定元素位置、分栏、图文比例、视觉重心和阅读路径。旧坐标、旧字号、旧容器与对齐轴不自动继承；仅用户明确要求保留的布局才构成约束。保留信息关系不等于保留其原来的空间表达。

输入接续与信息保护见 [references/intake.md](references/intake.md)；进入美术审查时读 [references/art-direction.md](references/art-direction.md)。

- 明确用户提供的工程/PPTX；上下文没有路径时只询问这一项，不扫描私人目录猜测输入。
- 源工程：读取完整 `svg_output/` 页序、实际页面、`images/`、必要的 notes/source 数据；已有 `design_spec.md` / `spec_lock.md` 是输入设计资料，缺失不代表工程无效。读取源设计资料发生在美术审查阶段，不把旧锁复制到新 Quick 工程。
- PPTX：用 PPT Master 的 intake/source conversion 获取文字、数据、素材和页面；同时查看 PowerPoint 渲染或实际页图。转换诊断不能忽略，截图不是完整内容的替代。嵌入图表/表格、备注、超链接及隐藏页按实际用途检查。
- 理解主题、受众、叙事、关键信息、原生对象与视觉问题。默认保留页数/顺序；改变需要用户已有意图支持。优先封面、章节、结论、核心展示及重要但薄弱的页面，普通页可轻调或保留。
- 可以改标题表达、信息层级与构图，不可改事实、数据、引文、专业术语、结论立场或遗漏信息。用输入和输出逐页核对语义，数字字符串检查仅是辅助。
- `scripts/art_audit.py inspect <input>` 提供只读页序/文本/原生对象摘要；它不是完整 PPT 解析器，也不是美术判断器。

## 2. 选定第一页风格

生成候选及扩展素材前读 [references/image-production.md](references/image-production.md)，其中定义候选差异、参考图职责和背景/前景分工。

先在独立美术准备目录制作封面候选，不启动 Quick 页面制作。默认单张快速方案；用户要求抽卡则生成约三张独立候选，支持组合意见。提示词由 Codex 根据初稿构思，以自然语言描述主体、媒介、构图、色彩比例、材质、光线和文字留白；不要求用户写提示词或草图。

显示实际候选，让用户选择/确认风格；这是主要的审美选择点。已有明确选定的参考或封面可直接沿用，不重复确认。不得伪造选择。测试中只有明确授权的测试锚点才可自动选用。

封面是审美起点，不是每页布局模板。先读取用户选定风格包 YAML 和少量实际参考图，建立初步视觉语言，再用封面确认色彩、字体层级、材质和形态。正文适配阅读，不能复制封面装饰密度。

## 3. 视觉变体与素材（v0.2）

选定封面后建立 A 主视觉、B 常规内容、C 变化展示三种角色。它们是资源复用策略，不是恰好三张图片的配额：允许原生纯色、渐变、几何、图片、纹理或混合，也允许额外素材。每页不必铺满一个背景。

默认 Hybrid，按内容实行**三层文字与媒介分工**：
- **风格化破型主标（Caption）**：输入初稿内容已定稿，封面主标题、章节页大标题及核心展示页的 **2～8 字短主标 / 短英文词组**，允许且鼓励用 Image 生成风格化破型艺术字（与前景主体前后穿插、上虚下实干箔或半调消融、印刷/金属质感），彻底告别“海报背景硬贴扁平文本框”。正文/展示页局部艺术字优先导出为独立透明 PNG 图块并将对应文字写入该页备注留底；视觉复核必须放大**逐字核验每个汉字笔画**，发现错笔或畸形立刻重绘或回退原生字体。
- **超尺度破型装饰字**：出血大字母、巨型编号与残影水印由 Image 融入画面或作独立图层。
- **正文、要点与数据图表**：长段中文（>15 字）、指标数据、表格与关系图严格保持**原生矢量可编辑**；PPTX 导出后经工作台 `scripts/fix_pptx_fonts.py` 自动修正 `<a:ea>` 东亚字槽，防止 ASCII 命名中文字体在 PowerPoint 中偷退回微软雅黑。复杂分形、纹理和插画无需拆成大量对象；合适场景允许整页图像，仍必须实际写入 PPTX 并核验清晰度、信息与渲染。不得谎称图片内部文字可编辑。

长期设计知识放风格包 style.yaml；参考图放 references/，实际可使用素材放 assets/。先看图再标注页型、构图、密度、焦点和用途，不能根据文件名伪造视觉分析。每页检索少量相关参考，不将整套图库塞入上下文。

本机的明日方舟与终末地外部图集及风格知识，按 [references/style-library.md](references/style-library.md) 读取；它们直接引用工作台素材目录。先区分整体设计、局部结构补充和材质参考，再选择图片。

选择字体时，读取 [字体库规范](references/font-library.md) 和任务字体目录。**拒绝全套只用两款保守字打到底**，须按 **魂字手书/特型 + 章节衬线/粗黑 + 引文小楷/仿宋 + 哥特/机能破型英文与大编号 + 清爽正文** 4～5 层角色矩阵跨类取已安装且 `render_ok` 为 true 的候选，用工作台 `scripts/font_library.py specimen` 对原句、真实字号比例、真底色与字色同屏试排并实际看图。将完整多角色字表锁定到 `art-direction.json`，并在 SVG 中按角色显式应用不同字体；导出后经工作台 `submit-output`（内置 `fix_pptx_fonts.py`）自动完成 `+mj/+mn` 主题占位符还原、Windows `nameID=1` 纠偏与 `<a:ea>` 修复，并在 PowerPoint 实渲染中核验每一层字体均真实生效。

外层工作台项目保存风格快照、真实封面选择与散列、art_direction、素材来源、生产记录。它与 PPT Master 执行工程分离。页面计划不要求逐页 YAML；根据当前路线使用支持的数据结构，不向 Quick 工程写入替代计划。

工作台根目录以任务书提供的绝对目录为准；不要猜测个人电脑路径。入口 `start.ps1`，图集与项目管理说明见该目录 README.md。执行适配器的存在不代表完整图像工具链已验收；缺失工具必须明确报告。

## 4. 调度 PPT Master，一次完成

逐页构图时，从已选风格的 `anti_box_rule`、`frame_breaking`、`micro_density`、`decorative_english` 提取具体做法。正文先用开放排版、对齐与字级建立归属，跨界大形和渐密小构成放在需要引导视线的区域。转入制作前读 [页面设计](references/art-direction.md)，生成底材与残影时读 [图片制作](references/image-production.md)，用 [交付检查](references/quality-review.md) 核对最终实渲染。

### 首次生成的逐页美术要求

按本页内容重新设计整个背景，允许底色、材质、空间、构图和线条全部变化。hero/content/showcase 表示用途。主要吸睛素材随内容更换，避免相邻页重复主图；少量装饰可呼应。重点页可用 Image 先设计完整画面，再按构图拆为背景、可单独移动的主图和原生标题正文。导出后核对焦点、字重、强调色与图文间距。**用户未明确要求静图时，一律采用默认 `--strategy native` 启用 PowerPoint 原生分层文字动画（切勿主动锁 `static`）**：SVG 须按阅读动线切分独立语义顶层 `<g id>`，终检通过后必须运行 PPT Master `animation_config.py list-groups` → 编写 `animations.json`（标题自动入场、内容模块按阅读顺序浮现/擦除、关键数据/警示克制强调、契合主题的页间切页如 `fade`/`curtains`/`morph`）→ `animation_config.py validate` → `svg_to_pptx.py` 导出。命名独立装饰或背景对象时使用 PAD_DECOR_ 或 PAD_BG_ 前缀；仅用户明确选择静态时遵循静态设置。

封面确认仅完成风格锚点，不代表正文设计完成。制作每页前先判断该页的信息重点、视觉主体、阅读顺序、构图与留白、素材和原生对象的分工；判断留在当前上下文，不为 Quick 新增逐页设计规格文件。不得默认退化为白底文本框、换色模板或底部裁一条封面图片。

以封面和相关参考图延续材质、色彩关系、边缘语言和字体层级，而不是复制其位置和装饰密度。需要复杂图像表达的页，主动使用 Image 编辑已有素材或生成整体视觉参考，再拆成背景/前景与主要可编辑文字；精确科学关系、事实数据和标签由原生对象控制。信息密集页可通过原生排版达到质量目标，不强制每页生图，不以素材数量判定质量，简洁设计本身不是缺陷。

完成整套后，必须实际查看最终导出页：先并排比较整套，再逐页看阅读尺寸。重点判断正文是否明显弱于封面、图像是否服务内容、主次与阅读是否清楚、页面是否机械重复。发现薄弱页先在内部集中修复一轮，再重新导出并检查受影响页以及整套关系。仍不通过时如实返回受阻；不得要求用户逐页验收，也不能用文件可打开、文字齐全替代美术检查。

工作台任务须按 task.md 中的 visual-review.json 合约保存**最终产物的检查证据**。它是生成后的检查记录，不是页面设计计划，不放进 PPT Master Quick 工程。只有实际查看过的最终渲染图才能登记；不能把源码、图片素材或旧版预览当作最终页。


读 [references/integration.md](references/integration.md) 并依当前 routing 选择恰好一个生命周期。全套重构通常 Generate；保持已有原生结构的局部修改选 Edit Native。不要把允许改写文案的任务误选为逐字保留的 Beautify，也不要把自生成封面参考误当作全套 Image-to-PPTX 输入。

本安装实例的用户已明确选择“封面选定后直接完成整套，不再逐页确认”的默认工作方式；沿用这项授权，准备完成后以明确的直接生成意图进入 Generate Quick，不要求用户每次重复该指令。当前请求明确要完整策略确认时改用 Default。此约定不代表封面已被选定，也不替代 Native 路线对具体修改范围的确认；Native 的范围计划尽量与封面选择一起呈现，在同一次实际确认中完成。不得编造依赖的确认文件。

Quick 工程单独初始化，不复制旧 spec/lock，不写替代设计计划/恢复状态机；判断留在当前上下文，资源和质量证据可保存。上下文丢失遵循当前 Quick 重启规定，已有素材可重新核实使用。Default/Native 则用各自的工程规范，互斥流程不混读混跑。

封面/章节/展示页可采用整体视觉参考；普通内容/图表页优先原生布局加独立素材。布局、前景、留白、色彩比例与视觉重心按内容变化，不机械重复。已有良好页面无需大改，但重新导出时须符合当前路由的 SVG 合约。

由主代理按 PPT Master 执行规范构建页面，调用其资源处理、字体测量、图表验证、SVG 检查和导出。不另写 PPT 引擎。凡事实图表，保留准确数据与标签；需要原生图表时按 native-data-interface 操作，不假装普通形状就是可编辑数据图表。

简洁设计也须让文字区保有材质，并在每页建立大、中、小三种尺度。按 [美术指导](references/art-direction.md#让视觉丰富而有整体结构) 的丰富度下限检查。

## 5. 检查与交付

读 [references/quality-review.md](references/quality-review.md)。该文档负责美术和信息核对，PPT Master 的检查器仍负责技术合约。

运行当前路由全部必要检查，修复可可靠判断的问题。另做实际导出 PPTX 的打开/渲染检查：文字溢出、遮挡、出界、对比度、清晰度、裁切、主题关联、风格断裂、信息保留。用户明确要求视觉检查时，不受只看源码限制。

用 `art_audit.py verify <project> --pptx <output>` 补充视觉变体资源与原生对象证据。脚本不能证明语义完整、美术质量或 PowerPoint 成功打开，最终需实际渲染与人工视觉判断。无真实数据图表的测试不能声称原生图表链路已验收。

必需图像生成失败、复杂源对象无法保留或导出不支持时，说明具体阻碍；不能以工具失败为由默默改为无图或整页截图；允许的 Raster 是主动设计选择。用户明确的图像要求优先于依赖的自动无图降级建议。

交付增强版 PPTX、可编辑源工程/素材和检查结果，报告实际验证状态。无需专门的返工流程或不满意提示。视频是之后的可选扩展，首版不以它为完成条件。

PPT Art Director 规范结束
