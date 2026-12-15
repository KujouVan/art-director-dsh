# PPT Art Director 美术工作台（v0.4.0 双宿主插件 · 正式收口版）

本目录（`D:\Agent公共项目\PPT-Art-Director`）是本地共享底座，唯一存放风格图集、本地字体库、动态配置、渲染/修复脚本与重设计项目档案；通过统一插件管理器分别装配 **Codex Skill 版** 与 **Antigravity（Gemini）正式 Plugin 版**，双端平等并存、同库互通。

核心闭环已全部实机验收：**默认 `native` PowerPoint 原生分层动画 + 跨页 Morph 与 `<p:timing>` 硬门禁**、**4～5 层真实已安装字体编排与 `+mj/+mn`/GDI 真名/`<a:ea>` 自动修复**、**可配置多轮打分自检优化（0～3 轮）**、**历史版本保优归档与切换**、**审稿灯箱「编辑本页」单页可视化编辑器**以及**圈选修改与未选页零变动保护**。

## 在同一个工作台选择 PPTX 或 HTML

原启动方式保留。运行 start.ps1 后进入 [新建项目](http://127.0.0.1:8765/#new)，先选交付格式，再选资料。可以从主题、正文、大纲、Word（DOCX）、PDF、Markdown、TXT 或已有 PPTX 开始。资料和参考合计上限为 100 MB。工作台只监听本机地址。

| 生成格式 | 操作与交付 |
|---|---|
| PowerPoint（.pptx） | 选择已有 PPTX 会走原稿分析、PowerPoint 实渲染、项目设计、封面与重设计。其他资料先制作可编辑初稿，随后可下载或点击「进入 PPTX 重设计」。初稿不含最终美术与原生动画。 |
| HTML（.zip） | 选择字体、切页和点击节奏。在项目卡片查看校样、放映或下载。解压后双击 index.html，按 E 改内容，按 M 调节动效。浏览器编辑后请使用编辑器的导出或保存功能，预览不会覆盖工作台原件。 |

**本机快速排版**适合已有正文。可按 Markdown 一级或二级标题及独立一行的 --- 分页。DOCX 和 PDF 仅读取文本层，PDF 依赖 PyMuPDF。PPTX 转 HTML 会重新排版可提取的文字、表格内容和图片，无法无损转换母版、复杂图表、媒体或原生动画。

**AI 创作**可选当前聊天或本机 Codex CLI。使用当前聊天时，在「我的项目」复制任务，粘贴到 Codex 或 Antigravity。等任务完成后回来点「检查并接收」。HTML 分提案和整稿两次交接，先看内容方案并选封面，再制作整稿。后台方式依赖本机登录和模型可用性，提交与选定封面后会按阶段执行，可能消耗额度。美术分数来自创作者自评，浏览器检查负责页面和动效的技术验收。

PPT 项目仍保存在 projects/。新任务使用独立的 studio-projects/，已有 Deck 工程从相邻 Deck-Art-Director/decks/ 只读发现，可通过 DAD_ROOT 指定 Deck 项目根目录。新建 HTML 需要 Deck 的运行时、Node 和 Edge。HTML 放映使用独立的本机只读地址。离线包仅包含 index.html、runtime/ 与 assets/ 下的演示资源。工作区、上传原件、备选封面与验收记录另存，不随 ZIP 发出。请只打开可信的本地 HTML。

## 两个宿主安装版（共用底座、互不污染）

| 版本 | 安装路径 | 原生生图引擎 | `ppt-master` 来源 | 执行方式 |
| :--- | :--- | :--- | :--- | :--- |
| **Antigravity Plugin 版** | `~/.gemini/config/plugins/ppt-art-director/` | Antigravity 内置 `image-generator`（Nano Banana） | 插件内置原样副本（`skills/ppt-master/`，MIT） | Antigravity 聊天窗直驱（`pad_cli.py`）+ 网页对比与单页编辑工作台（零 Codex 依赖） |
| **Codex Skill 版** | `~/.codex/skills/ppt-art-director/` | Codex 内置 `image_gen`（`imagegen` Skill） | `~/.codex/skills/ppt-master/` | Codex 聊天窗直驱 / `pad_cli.py` + 网页后台执行器（`executor.py`） |

## 插件安装、升级、体检与卸载

```powershell
# 同时安装或升级 Codex 版 + Antigravity Plugin 版（自动清理旧散装 ~/.gemini/config/skills/ppt-art-director）
python -X utf8 scripts/install_skill.py upgrade --target all

# 仅安装/升级单个宿主版
python -X utf8 scripts/install_skill.py upgrade --target antigravity
python -X utf8 scripts/install_skill.py upgrade --target codex

# 双版完整性、版本同步、plugin.json、attribution_guard 与跨宿主防泄漏体检
python -X utf8 scripts/install_skill.py doctor --target all

# 仅卸载插件壳（不会删除本共享底座中的图库、字体与项目档案）
python -X utf8 scripts/install_skill.py uninstall --target antigravity
```

## 快速上手（双栖模式）

### 方式一：在 Antigravity 或 Codex 聊天窗直接驱动
在任意聊天窗口发送 PPTX 并说明期望风格即可，对应宿主会按规范完整读取 `SKILL.md`、调用各自内置生图能力（Antigravity 用 Nano Banana，Codex 用 `image_gen`）并经 `pad_cli.py` 走同一套后端质量门禁：
`原稿导入（默认 native 原生动画策略）→ 封面生成与登记 → 确认封面 → 4~5 层字体试排与整套重设计 → animations.json 校验与导出 → 主题占位/GDI 真名/<a:ea> 字槽自动修复 + <p:timing> 原生动画门禁 + 宿主机 PowerPoint 实渲染 → 逐页看图提交 visual-review.json 结单 → 导出白名单交付包`

### 方式二：本地网页工作台可视化操作
1. 在 PowerShell 运行 `./start.ps1`（或 `python -X utf8 app.py`），打开 http://127.0.0.1:8765/ 。
2. 导入 PPTX 原稿，在“项目设计”中选择风格、字体、动态策略（默认 `native`）与 **自检优化轮次（0 / 1 / 2 / 3 轮）** 及高级早停参数（达标分数、跑满轮次、返修生图开关）。
3. 完成后在审稿灯箱里并排对比原稿与新稿、查看全套总览图与 480px 灰阶低反差放映模拟、切换任意历史轮次设为采用稿，还可：
   - 点击 **「编辑本页」** 直接在真实页面点选文字/图形对象修改文字与坐标，由宿主机 PowerPoint 单页实时预览并保存为独立新版本（保留原有原生动画与未选页零变动）；
   - 点击 **「⬚ 圈选修改本页」** 框选具体区域 + 指定操作级别（叠加原生 / 局部编辑底图 / 更换底图 / 重排本页）提交定向修订，一键导出干净的 `delivery.zip` 交付成品。

## 统一目录结构
- `editions/antigravity/`：Antigravity 正式 Plugin 壳（`plugin.json`、`assets/logo.svg`、Nano Banana 专属 `SKILL.md` / `integration.md`）
- `editions/codex/`：Codex Skill 专属覆写层（`image_gen` 专属 `SKILL.md` / `integration.md`、`agents/openai.yaml`）
- `skills/ppt-art-director/`：共享纯美术规则（`references/`）与共享遥控脚本（`pad_cli.py`、`open_workbench.py`、`art_audit.py`）
- `scripts/`：核心门禁与工具脚本（`accept_output.py`、`fix_pptx_fonts.py`、`quality_rounds.py`、`slide_editor.py`、`install_skill.py`、`render.ps1` 等）
- `web/`：浅海视觉工作台前端（含 `slide-editor.js` / `slide-editor.css` 单页可视化编辑器）
- `projects/`：双端共享的项目档案、原稿副本、封面、任务记录、渲染预览与交付成品
- `library/mrfz/` & `library/endfield/` & `library/style-packs/`：精选横版风格参考图库与知识包
- `library/fonts/`：228 款已安装到本地的字体库（支持缺字检测、实画像素门禁、原句试排、主题占位与 GDI 真名还原及 `<a:ea>` 修复）
- `styles/`：内置与自定义视觉风格规则（本机精选参考图保存在本地 `styles/*/references/`，不纳入 Git 仓库体积）
- `config/motion/`：可选实验扩展——ComfyUI AI 动态视觉配置与工作流（非主版本交付前置项，详见 [MOTION-INTEGRATION.md](MOTION-INTEGRATION.md)）
- `docs/dual-host-contract-v0.3.md`：双宿主架构与 HTTP/CLI 接口契约

详细验收记录与安全边界见 [TEST-REPORT.md](TEST-REPORT.md) 与 [docs/acceptance-boundaries.md](docs/acceptance-boundaries.md)。
