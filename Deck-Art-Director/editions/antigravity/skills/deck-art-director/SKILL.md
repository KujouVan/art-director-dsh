---
name: deck-art-director
description: Antigravity 专属 HTML 美术导演演示插件：结合内置 image-generator（Nano Banana）与共享平面风格/本地字体库，从图片、视频、GIF、HTML 参考学习画面与动效，制作可离线双击点击翻页、带页内步进与跨页 Morph、按 E 键可视化改字按 M 键调动效，并经本机 Edge 无头分段抽帧实渲染验收的高审美 HTML 演示稿。
---

# Deck Art Director（Antigravity 正式插件版）

主仓库固定在 `D:\Agent公共项目\Deck-Art-Director`（下文记作 `$DAD`）。不重复造轮子：底层放映与浏览器可视化编辑直接复用成熟 MIT 开源上游（**帆页 Anchor Deck `html-deck-editor` v0.1.8**、**`frontend-slides`**、可选 **`Reveal.js` v6.0.2**）与离线 **GSAP v3.15.1**；平面美术风格与本地字体库只读共享 `D:\Agent公共项目\PPT-Art-Director`。

## 统一美术工作台

入口为 http://127.0.0.1:8765/#new ，由 D:\Agent公共项目\PPT-Art-Director 启动。先认清生成格式。选择 PPTX 时交给 PPT Art Director，选择 HTML 时用本技能。上传的 PPTX 可以只是 HTML 的内容来源。已有内容直接在聊天里制作时依旧支持命令行工程和 decks 目录。

工作台交来的 `task.md` 以所属目录的 `brief.json` 为准，按当前阶段交付，不再启动工作台或嵌套其他 Agent，不改 `record.json`：
- **`concept` 阶段**：仅在 `work/` 输出页序与视觉提案 `plan.md`，并调用内置 **`image-generator`（Nano Banana）**（数据型主题也可实排后用浏览器渲染）产出指定数量的 16:9 横版实图 `cover-1.png`～`cover-N.png`，经 `read_file` 逐张核验后停止，等待用户在工作台选封面。
- **`author` 阶段**：按 `plan.md`、已选封面 `cover-<selected>.png` 与 `style-context.json` 在已搭好的 `work/deck/index.html` 中完成整套制作（静态与终态均需运行 `python -X utf8 "$DAD\scripts\verify_deck.py"` 并用 `read_file` 实看接触表及抽帧拼图），最后在 `work/review.json` 写入 5 个 0～20 维度分（`dimensions`）、`issues` 与 `vetoes: []`。验收、发布和离线 ZIP 打包由工作台负责；完成后提醒用户回到「我的项目」点击 **「检查并接收」**。

沿用 PPT Art Director 的美术方法。阅读其 skills/ppt-art-director/references 下的 art-direction.md、image-production.md 和 quality-review.md，查看选中风格的真实参考图，用标题和正文原句试排。区分 A 主视觉、B 内容阅读、C 变化展示。以实际内容决定主次、字级、信息密度和图文比例。保留可编辑 HTML 文本和独立图片。先逐页查看静态终态和低对比校样，修正弱页，再设计动效，验证步进和切页。PPTX 专属渲染、打包和原生动画规则只用于 PowerPoint 目标。

## 使用前先读完整规范

从本节顺序读到文件末行的「Deck Art Director 规范结束」，再决定命令和参数。Antigravity 会话常处于无工作区状态，执行脚本时**一律使用主仓库绝对路径**（或先 `Set-Location 'D:\Agent公共项目\Deck-Art-Director'`）并加 `python -X utf8`，严禁把 `.tmp/` 临时分析文件放进最终交付目录。

## Antigravity 宿主工具分工

- **看图验收与参考读图**：一律使用内置 `read_file` 实看 `reference.png`、`verify/contact-sheet.png`、分段/转场拼图（如 `P1-S0.png`、`T1-2-crossfade.png`）与 `motion-cue.png`，不得仅靠 JSON 退出码替代视觉复核。
- **主视觉与定制配图**：需要封面视觉、氛围底图、角色/道具插画或透明前景贴片时，直接调用 Antigravity 内置 **`image-generator`（Nano Banana）** 子代理生成并复制到演示工程的 `assets/images/`，用相对路径引用保证断网离线可播；严禁使用外链图片或外部字体 CDN。
- **无头实渲染验收**：优先使用主仓库内置的 `scripts/verify_deck.py`（基于 Node 24 + 本机无头 Edge CDP）自动完成逐页 1920×1080 截屏、分段/转场抽帧、像素回拖比对与 `E`/`M` 面板自检；仅当需要人工交互演示或验证复杂实机操作时，按需调用 `browser` 子代理。

---

## 1. 先定方向，再查风格与字体

执行优先级为 **用户明确要求 > 参考作品中可观察的规律 > 选定风格包 > 通用默认值**。已有稿局部修改时保留未点名的版式、手调值和节奏。无参考的新稿按用途和视觉气质查本地候选，选择 1 个最贴切的。用户要选风格才展示 2～3 个方案。允许将信息结构、外观、运动分给不同来源。不强制用户提供素材或登录。

### 参考学习（提供了参考，或要求分析、模仿、换风格时）

每次分析使用主仓库 `.tmp/` 下全新独立目录，避免覆盖上轮记录：

```powershell
$DAD = 'D:\Agent公共项目\Deck-Art-Director'
python -X utf8 "$DAD\scripts\style_ref.py" "visual=D:\参考\版式.png" "motion=D:\参考\片头.mp4" "structure=$DAD\decks\city-shade" --out "$DAD\.tmp\refs\first"
python -X utf8 "$DAD\scripts\style_ref.py" "motion=D:\参考\片头.gif" --times 0.2,0.3,0.4,0.5 --out "$DAD\.tmp\refs\detail"
```

1. 读取 `manifest.json`，**必须用 `read_file` 查看 `reference.png`**。单输入角色可省略。视频默认片内 5 点采样，长视频用 `--start 秒 --duration 秒` 截段，复杂处加 `--count 12` 或 `--times`。Deck 用 `--page 1 --step 0` 定位。普通 HTML 只打开可信本地文件，查看对应源码与实帧。脚本实时录得的时间仅作估算，不保证回拖。静态图不能证明动画。
2. 仅当用户明确指定 MotionHarness 模板时运行 `python -X utf8 "$DAD\scripts\style_ref.py" "mh:模板ID或完整模板链接" --out "$DAD\.tmp\refs\mh"`。只使用本机已有登录，不自动登录、上传或导入。超时或缺权限说明原因，继续处理可用来源。缺失来源不得冒充已分析。
3. 由当前会话亲自完成 `brief.md`，标出各参考和关键帧时间；分开记录**实测**（源码参数、画面可见特征）、**推测**（速度变化、缓动、转场手法和可信度）、**本稿决策**（主次层级、留白、字形、色彩、分步、时长和适配原因）。勿从几张截图捏造精确曲线。提取规律后按新内容重排，保留可编辑文字，不复制参考作品的正文和私有素材。
4. 将意图映射到支持的效果，无法映射时明示近似或实现可回放的局部动画。交稿前对照参考和成稿，写回调整记录。默认只在本项目学习。

### 查询共享风格与本地字体

```powershell
$DAD = 'D:\Agent公共项目\Deck-Art-Director'
python -X utf8 "$DAD\scripts\list_assets.py" styles
python -X utf8 "$DAD\scripts\list_assets.py" fonts --cjk --limit 30
python -X utf8 "$DAD\scripts\list_assets.py" fonts --query "Bebas"
```

- **深度平面美术风格**（适合强设计/游戏/工业/海报感演示）：读取 list_assets.py styles 列出的 style_yaml 和 example_paths。精选包的 references_manifest 中相对路径以 PPT-Art-Director 为根目录。
- **精选 Bold 模板库**（适合常规汇报/发布会/创意提案）：参考 `D:\Agent公共项目\Deck-Art-Director\upstream\frontend-slides-main\bold-template-pack\selection-index.json` 与 `STYLE_PRESETS.md`。

### 动态风格库与显式收藏

- 生成前先查已收藏案例：`python -X utf8 "$DAD\scripts\motion_library.py" search "浅色 数据"`（无关键词列出全部）。用 `read_file` 阅读命中目录的 `style.yaml`、`analysis.md`、`pages.png` 和 `preview.webp`，按本稿用途复用节奏、重新组织内容。
- 仅在用户明确要求收藏时运行 `collect`：须先在临时目录完成 `brief.md`（替换待填章节）、实帧验收及看图审查，提供成功验收的 `verify-report.json`、已采样段 `--segment`、真实 `#RRGGBB` 配色、使用范围与新 ID。绝不自动入库。
- 大改已有工程前，先将原 `index.html` 按时间戳另存至 `$DAD\.history\<项目名>\`（交付目录内不放历史）。涉及运行时或素材的测试用独立副本，禁止用脚手架强制覆盖。

---

## 2. 初始化工程（自动装配离线运行时与字体）

```powershell
$DAD = 'D:\Agent公共项目\Deck-Art-Director'
python -X utf8 "$DAD\scripts\scaffold_deck.py" "<项目名>" `
  --title "<标题>" `
  --fonts "Source Han Serif CN,Noto Sans SC,Bebas Neue,Montserrat Black"
```

- 如有自定义输出位置（如用户指定目录或 `D:\Antigravity\Projects\<项目名>`），追加 `--out "<目标目录>"`；默认生成在 `$DAD\decks\<slug>`。
- 从旧 `.pptx` 迁移时追加 `--from-pptx "<绝对路径.pptx>"`，脚本会自动提取文字与图片到 `source-extracted/`。
- 如明确需要二维嵌套翻页，追加 `--engine reveal`。默认 `anchor` 模式自带：
  - **放映体验**：固定 1920×1080 舞台自动缩放、鼠标左键/空格/方向键步进翻页、跨页 `data-morph` 平滑飞入、`G` 幻灯片总览、`F` 全屏、打印 PDF；
  - **按 `E` 键进入帆页 Anchor Deck 中文可视化编辑器**：直接点选改字/字号/配色/拖拽定位/调动效/按 Alt 留批注/一键保存干净 HTML 或导出 PDF/PNG；
  - **按 `M` 键进入动效面板**：60fps 时间尺单帧定位、参数微调、文字动效预设预览、框选目标留帧批注并导出 `motion-notes.json`。

---

## 3. 平面美术与动效编排硬标准

1. **严守 1920×1080 固定舞台**：每页是 `<deck-stage id="deckStage" width="1920" height="1080">` 下的 `<section class="slide" data-label="页名">`，绝不按窗口宽度重排文本流。
2. **围绕主题组织信息**：选择合适的尺度、留白、色彩与图文关系；数据页突出比较与结论，避免所有内容套用相同卡片。检查中文字体覆盖和层级；浅色页面在 `section.slide` 显式设置 `color`、`background` 和字体，避免继承舞台默认白字。用 `assets/fonts.css` 离线打包实际使用的字体，禁止外网 CDN。
3. **动效为叙事服务**：先安排视线顺序和点击停顿，再决定是否动画。克制的稿件允许整页静止、仅关键数据变化，不额外堆粒子、震动、视差、解码或逐字。需要时用 `data-step` 配 `data-fx`（`fade`、`wipe`、`left`、`right`、`stamp`、`count`、`draw`、`zoom-bg` 或第 6 节文字预设）。保留原生文字节点与可读终态，按减少动态偏好简化动画。
   - **页间转场（V4.2）**：在 `deck-stage` 设默认 `data-transition`，在 `section` 设单次覆盖；每对相邻页以**页码靠后页**控制正反两个方向。`none` 直切且关闭 Morph（不禁用目标页自身开场）；`crossfade` 交叉淡化；`shutter` 光闸为兼容默认。按设计意图显式选用。仅配对有位置或尺寸变化的 `data-morph`，Morph 优先控制同节点位姿和透明度、独立字符保留。交叉淡化需整页实色不透明且旧页保持原内容，无法保持的源页加 `data-no-hold`。使用浅色光闸时设置 `--dad-shutter-bg`、`--dad-shutter-accent`、`--dad-shutter-edge`、`--dad-shutter-highlight` 与 `--dad-shutter-blend: normal`。
   - 仅给明确允许出血的背景与装饰标 `data-allow-bleed`，禁止用它掩盖正文溢出。
4. **视觉与编辑解耦**：所有正文、标题、标签保持原生 HTML 文本节点，确保按 `E` 进入可视化编辑器后可直接双击改字、拖动排版。

---

## 4. 必须跑本机 Edge 无头视觉验收（未验不算完工）

写完或每次大幅修改 `index.html` 后，必须执行真实浏览器验收：

```powershell
$DAD = 'D:\Agent公共项目\Deck-Art-Director'
python -X utf8 "$DAD\scripts\verify_deck.py" "<deck_dir>"
```

- 检查返回的 `verify-report.json`：`ok: true`、`consoleErrors: []`、无断图、无文字溢出/越界、`hasEditor: true`、`interaction.editorToggled: true`、`motion.ok: true`、`motion.clean: true`；
- **必须用 `read_file` 实看 `verify/contact-sheet.png` 与重点单页 PNG**，核查对齐、对比度、留白与字体真实生效；发现问题集中修完并复跑通过才交付。

### 重点动画与转场抽查

```powershell
$DAD = 'D:\Agent公共项目\Deck-Art-Director'
python -X utf8 "$DAD\scripts\verify_deck.py" "<deck_dir>" --out "$DAD\.tmp\review\run1" --segment 1:0 --transition 1:2 --frames 5 --reference "$DAD\.tmp\refs\first\manifest.json"
```

基础验收保留全部终态和分段 DOM 检查。按用户指出或本轮改动显式重复传 `--segment 页:步进`（开场为 0）和 `--transition 起页:止页`，不要默认全量截帧；无参考去掉 `--reference`。快速抽 5 帧，复杂段 12 帧。**必须用 `read_file` 看报告 `samples` 对应拼图**，确认中途无遮挡、无意外变暗、主次与节奏合理，并检查 `repeatablePixels` 与降级原因。未接入 `dad:frame` 的实时画面必须标明限制。旧稿只在副本中升级和验证，禁止直接覆盖正文或手调参数。

---

## 5. 动效面板与帧批注局部修改

- 默认 Anchor 工程保留脚手架的 `motion-studio.css`、`motion-engine.js`、`motion-studio.js` 与 `click-presenter.js` 顺序。按 `M` 调整开场或步进，`E` 仍可编辑正文，帧号从 0 开始，时间尺为每秒 60 帧。
- 使用 `data-fx-duration`、`data-fx-delay`、`data-fx-ease`、`data-fx-distance`、`data-fx-blur` 标明手调值，禁止用清理或重新生成覆盖已有参数。自定义 Canvas 按 README 接入 `dad:frame`，预览时暂停实时循环。
- 收到 `dad.motion.notes/1` 或 `motion-notes.json` 后，先按 `source`、`deck` 确认对应工程，再执行：
  ```powershell
  python -X utf8 "D:\Agent公共项目\Deck-Art-Director\scripts\verify_deck.py" "<deck_dir>" --cue "<批注文件>" --note-id "<id>" --out "D:\Agent公共项目\Deck-Art-Director\.tmp\cue-review"
  ```
  用 `read_file` 查看 `motion-cue.png`，核对 `cue.matches` 与目标范围；若目标不匹配先说明差异并定位版本。
- 若只需调参数，返回一条可直接粘贴到 M 面板「应用 AI 修改」的参数 JSON，例如 `{"id":"实际批注ID","changes":{"delay":0.3,"duration":0.86,"ease":"sine.out"}}`（仅返回改动字段、按绝对值设置、严守 `target.allowedEffects` 与合法范围）。若需重新绘制或改版，仅在授权范围内局部改源码、保留其他手调值并复跑验收。

---

## 6. 文字动效预设

用同一个 `data-fx` 字段选择预设：逐字破出 `split`、波浪错峰 `type-wave`、立体翻牌 `type-flip`、幕布揭字 `type-mask`、中心聚焦 `type-focus`、字符解码 `scramble`、终端扫描 `type-terminal`、故障切片 `type-glitch`、数码刷新 `type-digits`、翻转解码 `type-hybrid`。优先用在独立短标题或标签上，避开含交互控件或嵌套动效的父容器；数值累计继续用 `count`。
- 示例：`<h2 data-fx="type-hybrid" data-fx-delay="0.12">潮汐 Signal 07</h2>`（预览入口：`M` → 选择文字 → 文字预设；完整参数见 `runtime/motion-engine.js` 的 `textPresets`）。
- 从批注选取 `target.allowedEffects` 内的 `fx` 后，返回如 `{"id":"实际批注ID","changes":{"fx":"type-wave"}}`；需要保留的手调值一并放入 `changes`。

Deck Art Director 规范结束
