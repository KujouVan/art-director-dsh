# Deck Art Director

基于 Anchor Deck 与 GSAP 的 **HTML 美术导演演示工具箱**——不重复造轮子，用标准 PPT 点击翻页手感 + 浏览器内可视化编辑器替代封闭的 `.pptx` 链路。

## V4.2　从参考到可回放演示

打开 `decks/city-shade/index.html` 看三页《树荫下的一公里》，打开 `decks/quiet-hours/index.html` 看跨题材复用。两套演示使用模拟数据，原图形用内联 SVG 绘制。先点画面揭示信息，再点一下翻页。使用 Chrome 或 Edge，保留同目录的 assets 和 runtime。制作工具只在作者电脑上运行。

### 学习多个参考

在仓库根目录执行。新建分析输出放在 .tmp 内，避免覆盖上轮分析。Python 3.10+ 需要 Pillow 和 PyYAML。本地视频依赖 ffmpeg 和 ffprobe。浏览器抽帧复用 Node 24 和独立的无头 Edge 配置。

```powershell
python scripts/style_ref.py "visual=D:\参考\海报.png" "motion=D:\参考\开场.mp4" "structure=decks/city-shade" --out .tmp/refs/first
python scripts/style_ref.py "D:\参考\节奏.gif" --times 0.15,0.3,0.45,0.6 --out .tmp/refs/detail
python scripts/style_ref.py decks/city-shade --page 2 --step 1 --out .tmp/refs/route
```

- 单一输入可省略角色。多输入分别指定外观、运动和内容组织。静态图不推断动效。视频默认取片内五个时点，长片可用 `--start 3 --duration 2` 选择一段。FFmpeg 时间为请求采样点，若临近片尾无图会回退并记录实际请求。需要更密的采样用 `--count 12` 或一组递增的 `--times`。
- HTML 会运行页面脚本，仅用于可信的本地参考。资源根目录为 HTML 所在目录，抽帧时过滤站外请求。Deck 使用页、段、60 fps 定位。普通 HTML 优先调用全局 prepareFrame(seconds)，纯 CSS 使用浏览器动画时间。其余脚本为实时观察，会记录实际采样时刻，不保证任意跳转。
- 只在明确指定模板时用 `python scripts/style_ref.py "mh:模板ID或模板链接" --out .tmp/refs/hub`。使用本机 mh 已有会话完成在线预览。未登录、超时或没有权限时保留可用的本地分析，并返回失败状态与原因。不会自动登录或导入源码。
- Agent 先看 reference.png，再读 manifest.json 中的主色、帧差、定时方式和可读取的声明。由 Agent 完成 brief.md，分开记录来源、已观察事实、推测与本稿决策。不把相邻帧差换算成精确曲线。若用户已有明确选择，优先于分析建议。

### 放映转场与局部验收

```html
<deck-stage id="deckStage" width="1920" height="1080" data-transition="crossfade">
  <section class="slide active visible">第一页</section>
  <section class="slide">第二页</section>
  <section class="slide" data-transition="none">第三页</section>
</deck-stage>
```

相邻页之间由页码靠后的 section 指定转场，回退使用同一种。缺省继承舞台，未指定时沿用 shutter 光闸。none 直接切换，关闭跨页 Morph，目标页单独的开场仍然有效。crossfade 让上层逐渐出现，下层保持不透明。两页都应有实色背景。旧页在动画结束前需保留原内容，若自定义脚本切页时立即清空 Canvas、重置视频，请在旧页加 data-no-hold 以降级直切。旧页被 CSS 强制隐藏时也会降级。减少动态偏好下自动直切。

同一元素发生 Morph 时只接管位姿与透明度。逐字、模糊等独立效果继续工作。运行时 `ClickPresenter.transition.seek(1,2,0.5)` 进入指定进度，`ClickPresenter.transition.finish()` 清理并留在目标页。页码从 1 起，进度 0 到 1 对应转场和 Morph 中较长者，单独的开场可能延续更久。直接切换时按开场长度采样。此接口给验收脚本使用，M 面板继续按开场和步进编辑。进入编辑器、重播、连切或导出都会清理临时状态。

```powershell
python scripts/verify_deck.py decks/city-shade --out .tmp/review/city --segment 1:0 --segment 2:1 --transition 1:2 --transition 2:1 --frames 5
python scripts/verify_deck.py decks/quiet-hours --out .tmp/review/reading --segment 1:0 --frames 12 --reference .tmp/refs/route/manifest.json
node tests/transitions.mjs
```

基础验收仍逐页看终态，对开场及各点击段做 DOM 检查。不传采样选项就不额外抽帧。只对本轮要验收的片段重复指定 --segment 页:段 或 --transition 起页:止页。段 0 是开场。报告 samples 字段给出拼图和帧文件，转场另回拖到中间采样点做精确像素比对，失败输出差异图。参考和结果按各自时间显示，需看图判断取舍。任意实时脚本可能导致回拖失败，先排查未接入 dad:frame 的图层。

### 只收藏经过验证的风格

```powershell
python scripts/motion_library.py search "浅色 数据"
python scripts/motion_library.py collect my-style --review .tmp/review/city/verify-report.json --brief .tmp/refs/first/brief.md --segment 1:0 --title "自选案例" --tags "浅色,数据" --palette "#f6f5ec,#182d26,#0c7054,#eb693a" --usage "限本项目参考"
```

先完成分析记录并查看实帧。仅在明确要求收藏后运行 collect。该命令要求成功验收、已采样段、实际配色、使用范围和新 ID。目录 motion-library 下每个案例包括实际声明 style.yaml、分析 analysis.md、整稿缩略图 pages.png 和抽帧预览 preview.webp。预览为采样序列，不代表原片帧率。搜索直接读取这些目录，无需额外数据库。预览含原稿画面，入库前确认可留存。不自动上传，不保存源视频或执行模板代码。

大改既有稿件前将 HTML 另存到仓库 .history 下的同名目录。测试素材和运行时使用副本。这里没有自动版本管理或一键全量回滚。


## 复用的成熟开源上游

| 组件 | 上游项目 | 在本项目中的职责 |
| :--- | :--- | :--- |
| **舞台 + 中文可视化编辑器** | [wengzige/html-deck-editor](https://github.com/wengzige/html-deck-editor)（帆页 Anchor Deck v0.1.8，MIT） | `<deck-stage>` 1920×1080 舞台、按 `E` 键进入浏览器内可视化编辑（改字/改色/吸管/拖拽/12 种动效参数/AI 批注交接/保存干净 HTML/导 PDF & PNG ZIP） |
| **电影级 Web 动效引擎** | [GSAP](https://gsap.com/) v3.15.1（Standard No-Charge License，含 SplitText / Flip / DrawSVG / MorphSVG / ScrambleText / CustomEase） | 离线内置于 `runtime/gsap/`，提供 3D 逐字刀锋入场、工业字符解码、SVG 刀光描边、2.5D 景深视差、斜切光闸转场与物理冲击波 |
| **AI 视觉规范 + 34 套 Bold 模板 + PPTX 解包** | [zarazhangrui/frontend-slides](https://github.com/zarazhangrui/frontend-slides)（MIT） | 反 AI 廉价味规范、34 套精选模板、`scripts/extract-pptx.py` 旧 PPTX 提取 |
| **可选经典 HTML 演播底座** | [hakimel/reveal.js](https://github.com/hakimel/reveal.js) v6.0.2（MIT） | `vendor/reveal.js/` 离线备用，支持需要二维嵌套或 Reveal 插件的专项场景 |

## 本地运行时与制作工具

1. **`runtime/click-presenter.js`**：放映增强层（不改上游源码、按 `E` 进编辑器自动让位），补齐桌面端 **左键点击步进/翻页**、**页内 `data-step` 依次出场**、**跨页 `data-morph` FLIP 平滑过渡**、`G` 缩略图总览、`F` 全屏。
2. **共享美术资产与脚手架（`scripts/list_assets.py` / `scripts/scaffold_deck.py`）**：只读复用 `D:\Agent公共项目\PPT-Art-Director` 的平面风格图集与本地字体库，自动把用到的字体离线打包进每个演示目录的 `assets/fonts/`，双击 `index.html` 断网即可完美放映。
3. **零依赖本机 Edge 无头视觉验收（`scripts/verify_deck.py`）**：用 Node 24 原生 CDP 驱动本机 Edge 逐页截 1920×1080 高清图、拼 `contact-sheet.png` 接触表，自动查断图、文本溢出、越界、字体加载、JS 报错与 `E` 键编辑器拉起。

4. **动效面板** 由 `runtime/motion-engine.js` 统一驱动开场和各个步进，`runtime/motion-studio.js` 与 `runtime/motion-studio.css` 提供时间尺、参数、框选和批注交接。

## 在演示里精调动画

双击演示目录的 `index.html`，按 `M` 或点击右下角“动效”。上方选择页和步进，开场单独成段。点击画面选中当前段的元素，重叠和暂时隐藏的元素可以从右侧列表选择。

- 拖动下方时间尺，或用 `←`、`→` 单帧定位。`空格` 播放或暂停，`P` 重播，`Home` / `End` 跳至首尾，`PageUp` / `PageDown` 换页。编辑数值或文字时先点画面再用快捷键。
- “时长”以秒计，逐字和描边效果还会叠加各字或路径的间隔。蓝条标示所选目标的延迟与基础时长，橙线标示当前帧。按效果调整缓动、延迟、位移和模糊，修改后自动重播。撤销保留本次打开的最近 100 次修改。
- `M` / `Esc` 返回放映，保留本次调整。点“保存 HTML”下载一份含参数的网页，在原目录内打开。保留原有 `assets/` 和 `runtime/`，正式替换前先备份原稿。`E` 仍可编辑文字与版式。
- 时间尺按每秒 60 帧采样，与设备实际播放帧率无关。每页开场和每次点击分别计时。跨页过渡、鼠标视差和自由点击的交互状态不在时间尺内。

### 给 Agent 留帧批注

1. 停在想修改的帧，单击目标或拖拽框选，在右侧确认目标，填写意见并点“添加批注”。点击批注可回到对应画面。批注按演示路径和标题保存在当前浏览器本地，清理浏览器数据或移动文件之前请导出。批注不写入演示 HTML。
2. 点“复制给 AI”或“导出批注”，把内容给能访问项目的 Agent。文件包含路径、目标、参数、帧号、画布坐标和批注。不会自动发送内容。手动改过参数时，先保存并让 Agent 使用同一份 HTML。
3. Agent 在项目根目录执行以下命令，检查 `motion-cue.png` 与报告的 `cue.matches`。可追加 `--note-id` 选择一条，默认最后一条。如果目标不匹配，先核对文件和参数。

```powershell
python scripts/verify_deck.py decks/itachi-edo-tensei --cue "路径/motion-notes.json" --out ".tmp/cue-review"
```

4. 针对普通动效，Agent 只返回一条参数 JSON。将下例的 ID 换成实际批注 ID，粘贴到“应用 AI 修改”，点击“应用并重播”。参数按绝对值设置。目标或原参数有变化时，重新批注后再应用。

```json
{"id":"批注ID","changes":{"delay":0.38,"duration":0.86,"ease":"sine.out"}}
```

可改 `fx`、`ease`、`duration`、`delay`、`distance`、`blur`，范围和可选项见导出的批注。自定义绘制、文字与布局要由 Agent 在工程中局部修改并重新验收，面板不执行粘贴的代码。

### 文字动效预设

按 **M**，选择开场或某一步里的文字元素，点击右侧 **文字预设**。点选预设即在独立预览区播放。可以拖动时间尺、暂停、重播，按 Esc 放弃。点 **应用预设** 才会替换当前元素的效果并在原页面重播。可以撤销，定稿后用“保存 HTML”下载。

预览使用目标字体、字重和前 36 个字形，忽略入场前的等待时间。放映使用页面上的完整内容、原来的步进与延迟。切换效果沿用面板已有规则，时长、缓动、位移和模糊换成所选效果的默认值，之后可继续微调。选择图片、含交互控件或含其他动效的容器时，预设入口会隐藏。

| 预设 | `data-fx` | 适合的文字 |
| --- | --- | --- |
| 逐字破出 | `split` | 有纵深的片头主标题 |
| 波浪错峰 | `type-wave` | 节奏轻快的短句 |
| 立体翻牌 | `type-flip` | 编号或章节名 |
| 幕布揭字 | `type-mask` | 克制的副标题 |
| 中心聚焦 | `type-focus` | 需要强调的短标题 |
| 字符解码 | `scramble` | 英文副标 |
| 终端扫描 | `type-terminal` | 命令、状态、索引 |
| 故障切片 | `type-glitch` | 短促闪动的提示文字 |
| 数码刷新 | `type-digits` | 报表数字或技术标签 |
| 翻转解码 | `type-hybrid` | 同时需要空间运动和解码的短标题 |

Agent 可以在 HTML 中直接指定预设。普通静态文字要先标记 `data-fx` 或 `data-step` 才会出现在面板的本段目标列表里。用独立的标题或文本节点，避免拆开含链接、按钮等控件的容器。

```html
<h2 data-fx="type-hybrid" data-fx-delay="0.12">潮汐 Signal 07</h2>
<p data-step="1" data-fx="type-terminal">信号已接入</p>
```

在已有批注上使用 `{"id":"实际批注ID","changes":{"fx":"type-wave"}}`。先查看 `target.allowedEffects`。可在页面中用 `window.DeckMotion.textPresets` 读取预设名称、时长、缓动、位移、模糊和说明。

新解码预设使用 SplitText 拆字，用 ScrambleTextPlugin 的单字符占位序列控制还原进度。未揭开的字符按时间和位置计算，方便回拖。原来的 `scramble` 保留其时间驱动的字符算法。

### 编写可回放的效果

用 `data-fx` 指定效果，`data-fx-duration`、`data-fx-delay`、`data-fx-ease`、`data-fx-distance`、`data-fx-blur` 覆盖默认值。子元素跟随最近的 `data-step`。外部 Canvas 和自写脚本可监听 `dad:duration` 延长段落时长，监听 `dad:frame`，用 `detail.time`（秒）、`frame`、`fps`、`slideIndex`（从 0 开始）、`step`（0 表示开场）重建画面。在舞台有 `data-dad-preview` 时暂停原有实时循环，随机粒子使用固定种子。样例已接入上述事件。普通放映继续使用 `dad:step`。

验收报告的 `motion.checks` 对各段比较起点、40%、终点和返回 40% 时的 DOM 样式与文字。自定义 Canvas 的画面和视觉质量还需看截图。`interaction.morphPlaying` 只记录首个切页瞬间是否观察到迁移，相同位置或单页时可以为假。

旧工程保留自己的运行时。只在副本升级，手工升级时一起复制 `click-presenter.css`、 `click-presenter.js`、`motion-engine.js`、`motion-studio.js` 和 `motion-studio.css`。在原有放映样式之后引入新样式，在 GSAP 之后依次加载引擎、面板和放映脚本。请勿用脚手架的 `--force` 升级已有正文。

## 放映与编辑快捷键

* **`M`**：动效面板、逐帧预览、画面批注与参数修改（`Esc` 退出）
* **左键点击画面 / `Space` / `→` / `PageDown`**：推进页内步进（`data-step`），步进完自动翻下一页（触发 `data-morph` 跨页过渡）
* **点击左边缘 / `←` / `PageUp`**：回退步进或上一页
* **`P`**：重播当前页开场与首段电影级动效
* **`G`**：打开/关闭幻灯片总览网格
* **`F`**：进入/退出全屏放映
* **`E`**：进入/退出 **帆页 Anchor Deck 中文可视化编辑器**（可直接改字、调色、拖拽、调动效、导出 PDF/PNG 或保存 HTML）
* **`R`**：回到第 1 页

## 常用命令

```powershell
# 1. 查看共享风格库与中英文字体
python scripts/list_assets.py styles
python scripts/list_assets.py fonts --cjk --limit 20

# 2. 初始化新演示工程（自动打包离线 runtime 与指定字体）
python scripts/scaffold_deck.py "my-deck" --title "我的演示" --fonts "Source Han Serif CN,Noto Sans SC,Bebas Neue"

# 3. 本机 Edge 无头逐页视觉验收与拼接触表
python scripts/verify_deck.py "decks/my-deck"

# 4. 安装或检查 Antigravity + Codex 双宿主技能
python scripts/install_skill.py install --target all
python scripts/install_skill.py doctor
```
