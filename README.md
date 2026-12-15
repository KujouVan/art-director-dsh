# Art Director Suite（DeepSeek Harness / 多宿主离线演示与 PPT 美术工作台）

一套面向 **Windows** 的双格式演示制作与平面美术重设计工具箱，将 **PPT Art Director（PowerPoint 原生可编辑 + 原生分层动画）** 与 **Deck Art Director（离线 HTML 点击演示 + GSAP 动效 + 浏览器内可视化编辑）** 整合进同一个本地网页工作台（`http://127.0.0.1:8765/#new`），开箱适配 **DeepSeek Harness（`dsh`）**，同时也保留对 **Antigravity** 与 **Codex** 的支持。

> 仓库内仅包含干净代码、开源上游运行库与原创轻量示例（《树荫下的一公里》《闭馆前的九十分钟》），不含私人历史项目或受版权限制的商用字体/游戏图库。

---

## 一、环境要求（Windows 10 / 11）

| 能力模块 | 必需依赖 | 说明 |
| :--- | :--- | :--- |
| **核心与统一工作台** | Python 3.10+ | 运行 `install-dsh.ps1` 会自动安装 `Pillow`、`PyYAML`、`python-pptx`、`fonttools`、`jsonschema`、`PyMuPDF` |
| **HTML 离线演示（强烈推荐先玩这个）** | Node.js 22+ & Microsoft Edge | Windows 自带 Edge；自带离线 GSAP v3.15.1、Anchor Deck 可视化编辑器与两套原创示例 |
| **PowerPoint（`.pptx`）重设计与实渲染** | Microsoft PowerPoint 桌面版 | 使用本机 PowerPoint COM 逐页实渲染与单页预览（WPS 暂不兼容 COM）；内置开源 `ppt-master` 无需另装 |
| **视频 / GIF 参考学习（可选）** | FFmpeg | 需要分析参考视频/GIF 时安装：`winget install Gyan.FFmpeg` |

---

## 二、3 步上手（DeepSeek Harness 用户）

### 第 1 步：克隆仓库到任意目录（支持 C/D/E 任意盘）
```powershell
git clone https://github.com/KujouVan/art-director-dsh.git
cd art-director-dsh
```

### 第 2 步：一键安装依赖并注册 DSH 技能
```powershell
powershell -ExecutionPolicy Bypass -File .\install-dsh.ps1
```
脚本会自动把 3 个技能注册到 `~/.dsh/skills/`（并自动写入你电脑上的真实绝对路径，无需手改配置）：
- `ppt-art-director`（PPT 美术重设计、多字体编排与 PowerPoint 原生分层动画）
- `ppt-master`（随包内置原样 MIT 开源 PPTX 构建与原生动画引擎）
- `deck-art-director`（HTML 离线点击演示、按 `E` 改字、按 `M` 调动效与 Edge 无头验收）

> 如需卸载技能壳（不删源码）：运行 `.\uninstall-dsh.ps1`。

### 第 3 步：启动统一双格式工作台并配合 DSH 使用
```powershell
.\start.ps1
```
浏览器打开 **http://127.0.0.1:8765/#new** ：
1. 选择交付格式：**HTML（离线 `.zip`）** 或 **PowerPoint（`.pptx`）**；
2. 可以直接用 **本机快速排版**（零模型额度，支持正文/Markdown/TXT/DOCX/PDF/PPTX 自动分页），也可以选 **AI 创作 → 当前聊天**；
3. 点「复制制作任务」粘贴进 **DeepSeek Harness** 聊天窗，等它做好后回到网页「我的项目」点击 **「检查并接收」** 即可自动验收、放映与下载离线包！

---

## 三、给 DeepSeek Harness 用户的两个重要提示

DeepSeek Harness 默认裸装不像商业 IDE 自带内置看图/生图，建议按需选配：

1. **先玩「零生图成本」路线（推荐）**：
   - 先用 **`deck-art-director`** 做离线 HTML 演示（内联 SVG 矢量图 + 数据可视化 + GSAP 动效 + 开源字体，双击 `Deck-Art-Director\decks\city-shade\index.html` 可直接看示例效果，按 `E` 改字、按 `M` 调动效），完全不需要配生图 API！
2. **如果要用 AI 生图与自动看图复核**：
   - **生图**：可在 DSH 安装社区生图插件（如 `dsh-image-gen` 接 OpenAI 兼容端点或本机 ComfyUI），或按 `PPT-Art-Director\vendor\ppt-master\references\image-generator.md` 配置生图 API Key；
   - **看图**：如果 DSH 接的是多模态视觉模型或视觉插件（如 `dsh-multimodal` / `modlens`），Agent 可自动看渲染图复核；如果接的是**纯文本模型**，技能规范已约束 Agent **不得伪造看图结果**——由你在工作台网页里肉眼看校样并提修改意见即可。

---

## 四、目录结构与开源组件归属

```text
art-director-dsh/
├── install-dsh.ps1            # Windows 一键安装与 DSH 技能注册脚本
├── uninstall-dsh.ps1          # 一键清理 ~/.dsh/skills/ 技能
├── start.ps1                  # 启动统一双格式工作台（http://127.0.0.1:8765/#new）
├── PPT-Art-Director/          # 统一工作台后端/前端 + PPTX 美术重设计、字体修复、原生动画门禁与单页可视化编辑器
│   ├── vendor/ppt-master/     # 原样开源 PPT Master 6.7.2（MIT License）
│   └── editions/dsh/          # DeepSeek Harness 专属技能版
└── Deck-Art-Director/         # HTML 离线点击演示引擎、参考采样、Edge 无头分段验收与动效库
    ├── decks/city-shade/      # 原创示例《树荫下的一公里》（SIL OFL Noto Sans SC）
    ├── decks/quiet-hours/     # 原创示例《闭馆前的九十分钟》（SIL OFL Noto Sans SC）
    ├── runtime/               # Anchor Deck v0.1.8（MIT）+ GSAP v3.15.1（Standard No-Charge License）+ 动效面板
    ├── upstream/              # frontend-slides（MIT）视觉规范与 34 套模板索引
    ├── vendor/reveal.js/      # Reveal.js v6.0.2（MIT）可选演播底座
    └── editions/dsh/          # DeepSeek Harness 专属技能版模板
```

### 致谢与许可
- **PPT Master**：MIT License（完整保留 `PPT-Art-Director/vendor/ppt-master/LICENSE` 与 `attribution_guard.py`）
- **Anchor Deck (`wengzige/html-deck-editor`)**：MIT License
- **frontend-slides (`zarazhangrui/frontend-slides`)**：MIT License
- **Reveal.js (`hakimel/reveal.js`)**：MIT License
- **GSAP**：Standard No-Charge License
- **示例字体 (`Noto Sans SC`)**：SIL Open Font License 1.1（见 `runtime/FONT-LICENSES.md`）
