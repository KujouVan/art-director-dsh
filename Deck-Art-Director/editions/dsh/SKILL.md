---
name: deck-art-director
description: DeepSeek Harness（DSH）版 HTML 美术导演演示技能：从图片、视频、GIF、HTML 参考学习画面与动效，制作可离线双击点击翻页、带 GSAP 动效与跨页 Morph、按 E 键改字按 M 键调动效，并经本机 Edge 无头实渲染验收的高审美 HTML 演示稿。
---

# Deck Art Director（DeepSeek Harness 版）

主仓库位于 `{{DAD_ROOT}}`（下文记作 `$DAD`），共享工作台位于 `{{PAD_ROOT}}`（下文记作 `$PAD`）。底层放映与浏览器可视化编辑直接复用成熟 MIT 开源上游（**帆页 Anchor Deck `html-deck-editor` v0.1.8**、**`frontend-slides`**、可选 **`Reveal.js` v6.0.2**）与离线 **GSAP v3.15.1**；平面美术风格与字体库只读共享 `$PAD`。

## 使用前先读完整规范

从本节顺序读到文件末行的「Deck Art Director 规范结束」，再决定命令和参数。Windows PowerShell 中执行脚本一律使用完整绝对路径并加 `python -X utf8`，严禁把 `.tmp/` 临时分析文件放进最终交付目录。

## DeepSeek Harness 宿主能力边界（实事求是，禁止编造）

- **看图验收与参考读图**：若当前 DSH 会话具备视觉能力（多模态模型或 `dsh-multimodal`/`modlens` 视觉插件），**必须实看** `reference.png`、`verify/contact-sheet.png`、分段/转场拼图与 `motion-cue.png`。若为**纯文本模型且无视觉插件**，运行完脚本后必须把生成的图片路径和本地预览方式交给用户肉眼确认，严禁编造视觉观察结论。
- **配图与视觉资产**：HTML 演示完全支持**零 AI 生图的高审美路线**——优先用内联 SVG 矢量图、数据可视化、几何排版与离线字体打造高级感（参考内置示例 `decks/city-shade` 与 `decks/quiet-hours`）；若需要定制插画/主视觉且 DSH 已装生图插件，可直接生成并落盘到演示目录 `assets/images/`，或请用户提供图片素材。严禁使用外链图片或外部字体 CDN。
- **无头实渲染门禁**：所有结构、断图、文本溢出/越界、字体加载、JS 报错、动效可回放性与 `E`/`M` 面板挂载均由本机无头 Edge 脚本 `verify_deck.py` 自动实测（不依赖模型视觉即可拦截绝大多数技术缺陷）。

---

## 统一美术工作台交接（`http://127.0.0.1:8765/#new`）

统一工作台由 `$PAD\start.ps1` 启动。先确认生成格式：PPTX 交给 `ppt-art-director`，HTML 用本技能。

工作台交来的 `task.md` 以同目录 `brief.json` 为准，按当前阶段交付，不改 `record.json`，不递归启动工作台：
- **`concept` 阶段**：在 `work/` 输出 `plan.md`（页序、核心结论、素材分工、配色字体建议）与指定数量的 16:9 横版封面实图 `cover-1.png`～`cover-N.png`（有生图插件用生图；无生图插件可编写 HTML 封面并通过无头 Edge 截成 1920×1080 PNG 实图），完成后停止等待用户在工作台选封面。
- **`author` 阶段**：按 `plan.md`、已选 `cover-<selected>.png` 与 `style-context.json` 在 `work/deck/index.html` 完成整套 HTML，运行 `verify_deck.py` 验通静态终态与分段抽帧，最后在 `work/review.json` 写入 5 维自评（`dimensions`）、`issues` 与 `vetoes: []`。完成后提醒用户回到「我的项目」点击 **「检查并接收」**。

---

## 1. 查风格、字体与参考学习

```powershell
$DAD = '{{DAD_ROOT}}'
python -X utf8 "$DAD\scripts\list_assets.py" styles
python -X utf8 "$DAD\scripts\list_assets.py" fonts --cjk --limit 30
python -X utf8 "$DAD\scripts\motion_library.py" search
```

如用户提供了图片、视频、GIF 或本地 HTML 参考，先运行参考采样（输出到独立 `.tmp` 目录）：

```powershell
$DAD = '{{DAD_ROOT}}'
python -X utf8 "$DAD\scripts\style_ref.py" "visual=D:\参考\版式.png" "motion=D:\参考\片头.mp4" --out "$DAD\.tmp\refs\first"
```

读取 `manifest.json`（有视觉能力时实看 `reference.png`），在 `brief.md` 分开记录实测事实、推测与本稿决策。大改既有工程前，先将原 `index.html` 按时间戳备份到 `$DAD\.history\<项目名>\`。

---

## 2. 初始化离线演示工程

```powershell
$DAD = '{{DAD_ROOT}}'
python -X utf8 "$DAD\scripts\scaffold_deck.py" "<项目名>" `
  --title "<标题>" `
  --fonts "Noto Sans SC"
```

- 自定义输出目录加 `--out "<目标目录>"`；从旧 `.pptx` 迁移加 `--from-pptx "<绝对路径.pptx>"`；需要二维嵌套翻页加 `--engine reveal`。
- 默认 `anchor` 模式自带：1920×1080 固定舞台自动缩放、左键/空格/方向键步进翻页、跨页 `data-morph` 平滑飞入、`G` 总览、`F` 全屏、按 **`E`** 进入可视化编辑器改字改色拖拽导出、按 **`M`** 进入 60fps 动效面板调参与留帧批注。

---

## 3. 平面美术与动效编排硬标准

1. **严守 1920×1080 固定舞台**：每页是 `<deck-stage id="deckStage" width="1920" height="1080">` 下的 `<section class="slide" data-label="页名">`，绝不按窗口宽度重排文本流。
2. **围绕主题组织信息**：明确视觉主次、留白、对比度与图文关系；浅色页面在 `section.slide` 显式设置 `color`、`background` 与字体，避免继承默认白字。
3. **动效为叙事服务**：按需用 `data-step` 配 `data-fx`（`fade`、`wipe`、`left`、`right`、`stamp`、`count`、`draw`、`zoom-bg` 或文字预设：`split`、`type-wave`、`type-flip`、`type-mask`、`type-focus`、`scramble`、`type-terminal`、`type-glitch`、`type-digits`、`type-hybrid`）。
   - **页间转场**：在 `deck-stage` 设默认 `data-transition`（`crossfade` / `none` / `shutter`），在页码靠后的 `section` 覆盖单次转场；仅配对有位置/尺寸变化的 `data-morph`。
   - 仅给明确允许出血的背景与装饰标 `data-allow-bleed`，严禁掩盖正文溢出。
4. **视觉与编辑解耦**：所有正文、标题、标签保持原生 HTML 文本节点，确保按 `E` 后可直接编辑。

---

## 4. 必须跑本机无头 Edge 验收（未验不算完工）

```powershell
$DAD = '{{DAD_ROOT}}'
python -X utf8 "$DAD\scripts\verify_deck.py" "<deck_dir>" --out "$DAD\.tmp\review\run1" --segment 1:0 --transition 1:2 --frames 5
```

- 必须核实 `verify-report.json` 中 `ok: true`、`consoleErrors: []`、无断图/溢出/越界、`hasEditor: true`、`interaction.editorToggled: true`、`motion.ok: true`、`motion.clean: true` 以及采样 `repeatablePixels: true`。
- 收到用户在 `M` 面板导出的 `motion-notes.json` 帧批注时，执行 `verify_deck.py "<deck_dir>" --cue "<批注文件>" --out "$DAD\.tmp\cue-review"` 核对目标匹配；若只需调参数，直接返回可粘贴进 M 面板的 JSON（如 `{"id":"批注ID","changes":{"delay":0.3,"duration":0.86,"ease":"sine.out"}}`）。

Deck Art Director 规范结束
