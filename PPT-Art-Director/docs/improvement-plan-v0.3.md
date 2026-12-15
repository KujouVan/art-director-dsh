# PPT Art Director v0.3 结构化改进任务单

- **项目目录**：`%USERPROFILE%\Documents\ChatGPT\PPT-Art-Director 3`
- **已安装 Skill 目录**：`%USERPROFILE%\.codex\skills\ppt-art-director`
- **Agent 公共资料库**：`D:\Agent公共资料库\`（本机全盘资料与跨盘引用路径已整理在 `D:\Agent公共资料库\PPT-Art-Director资料路径地图.md`，可直接查阅）
- **协同方式**：Antigravity 主脑已完成底层字体检测与用户级安装模块（见下方“已完成前置工作”），其余主程序接口、历史兼容修复、前端可读化与交互升级由 Codex 接力完成，完成后回复 Antigravity 统一验收。

---

## 零、 已完成前置工作（Antigravity 已落地并测通，请直接复用）

1. **`pad_fonts.py` 已升级**：
   - `catalog(root)` 返回的每个字体字典已动态包含布尔字段 `'installed': True/False`（扫描 Windows 系统级与当前用户级 `Fonts` 目录及注册表，带目录时间戳缓存）。
   - `check_text(root, fid, text)` 现返回真实的 `'installed'` 与 `'installed_verified'` 状态（不再硬编码 `False`）。
   - 新增 `install_font(root, fid)` 与 `install_all_fonts(root)`：无需管理员权限，将库内字体安全复制到 `%LOCALAPPDATA%\Microsoft\Windows\Fonts`、写入 `HKCU\Software\Microsoft\Windows NT\CurrentVersion\Fonts`，并调用 `AddFontResourceW` + `WM_FONTCHANGE` 实时通知系统与 PowerPoint。
2. **`scripts/font_library.py` 与 `tests/test_font_library.py` 已更新**：
   - CLI 新增 `install <id>` 与 `list --installed-only`。
   - 现有 38 项单元测试全部通过。
   - **实测重要发现**：当前 `library/fonts/catalog.json` 中的 90 款第三方字体（来自 `F:\edge download\ttf合集`）在本机 Windows 系统中已安装数为 **0 款**！这就是此前任务一选库内字体就必报 `blocked` 的根本原因。

---

## 一、 本轮待执行任务清单（请 Codex 逐项落实）

### 任务 1（P0）：打通字体“已安装状态”门禁、系统字体安全回退与网页一键安装
- **问题背景**：此前项目 `366fca01814a` 在未手动指定字体的情况下，后台 AI 从 `font-catalog.json` 选中了本机未安装的字体（`Unbounded Sans`、`HYWenHei`），而沙箱无权装字体，直接触发 `execution_blocked`。且实测库内 90 款字体目前在系统中安装了 0 款。
- **改造要求**：
  1. **后端接口（`app.py`）**：
     - 新增 `POST /api/install-font`（支持 `{"font": "<fid>"}` 单装，或 `{"all": true}` 调用 `font_library.install_all_fonts(LIBRARY / 'fonts')` 批量安装未装字体），完成用户级字体安装并返回结果。
     - 在 `create_job()` 生成任务快照 `font-catalog.json` 与 `task.md` 时明确约束：
       - **当用户未显式指定某角色的字体（或处于 AI 判断模式）时，仅允许从 `font-catalog.json` 中 `installed == true` 的已安装字体中选择；若库内无合适的 `installed == true` 字体（例如全部尚未安装到系统），则直接选用本机 Windows 已安装的系统字体（如 Microsoft YaHei / DengXian / SimSun / Segoe UI / Bahnschrift / Georgia 等，可通过注册表或 PowerPoint 实际支持确认），严禁挑 `installed == false` 的未安装字体再报 `blocked` 停工！**
       - 若用户在手动模式下显式选择了 `installed == false` 的库内字体，在 `save_design` 或 `start-design` 时自动调用 `font_library.install_font` 为当前用户安装（或在前端醒目提示一键安装后再启动）。
  2. **前端交互（`web/design.js`）**：
     - 在“字体库”顶部工具栏展示已安装统计（如 `已安装 X / 90`）及 **“一键安装全部未装字体到本机”** 按钮；
     - 在每张字体卡片及“项目设计”字体下拉框中清晰标注 `已安装` / `未安装`；对 `installed == false` 的卡片提供 **“安装到本机”** 按钮，点击调用 `/api/install-font` 并刷新状态。
  3. **Skill 同步**：
     - 更新 `skills/ppt-art-director/references/font-library.md`（必要时含 `SKILL.md`）中关于 `installed` 字段与 `font_library.py list --installed-only` 的说明，随后运行 `python scripts/install_skill.py --replace` 同步至本机 `.codex/skills/ppt-art-director`。

### 任务 2（P0）：修复存量项目封面缺失 `style_id` 导致的锁死 Bug
- **问题背景**：`app.py` 的 `validate_selected_cover()` 和前端 `app.js` 校验 `c.style_id === p.style_id`，但早期生成的项目（如 `projects/366fca01814a/project.json`）中的 `covers` 条目和 `cover_confirmation` 尚未记录 `style_id`（值为 `None`/`undefined`），导致已有封面按钮被误判为 `历史风格封面 · 请生成新方案` 而永久置灰锁死。
- **改造要求**：
  1. 在 `app.py` 的启动恢复 `initialize()`（以及读取兜底）中做无损向后兼容迁移：
     - 若项目 `covers` 列表中的候选缺少 `style_id`，回填当前 `p['style_id']`；
     - 若项目已有 `selected_cover` 且 `cover_confirmation` 缺少 `style_id`，回填当前 `p['style_id']` 并持久化。
  2. 在 `tests/test_workspace.py` 新增针对无 `style_id` 历史封面迁移与选用的回归测试。

### 任务 3（P0/P1）：后台任务执行耗时与实时日志面板
- **问题背景**：`executor.py` 调用 `codex exec` 后台执行时间较长，前端目前仅显示静态文案 `正在生成…`，无法判断当前进度或卡死原因。
- **改造要求**：
  1. **后端接口（`app.py` / `executor.py`）**：
     - 新增只读接口 `GET /api/job-log/<pid>`（严格校验 `ident(pid)` 与任务目录边界），返回当前 `active_job` 的状态、`started_at`、已运行秒数 `elapsed_seconds`，以及最新 `execution-*.log` 尾部最多 8KB 的 UTF-8 文本（自动过滤不可打印控制字符；若无日志则返回空字符串）。
  2. **前端展示**：
     - 项目处于 `running` 时显示已运行时间（如 `已运行 01:25`）；
     - 项目存在 `active_job` 且处于 `running`、`execution_failed`、`execution_blocked`、`execution_interrupted` 状态时，在项目卡片提供可展开的 `<details>` **“查看执行日志”** 面板，展开时拉取并展示 `/api/job-log/<pid>` 尾部输出（运行中每轮询周期自动刷新已展开的日志面板）。

### 任务 4（P1）：前端源码格式化可读化 & 消除猴子补丁与轮询闪退
- **问题背景**：`web/index.html`、`web/app.js`、`web/design.js`、`web/style.css` 等目前被压缩在几十行超长单行内，极难定位报错与维护；`web/motion.js` 末尾通过重写全局 `drawProjects` 注入按钮；且 7 秒轮询每次触发 `replaceChildren()` 会把用户正打开的 `<details>` 菜单重置关闭。
- **改造要求**：
  1. 将 `web/` 下所有 `.html`、`.js`、`.css` 整理为结构清晰、标准多行缩进的可读源码（严守现有 CSP：`default-src 'self'; script-src 'self'; style-src 'self'`，不引入内联脚本/内联样式或外部 CDN）。
  2. 移除 `motion.js` 对 `drawProjects` 的覆盖式猴子补丁，改为清晰的模块化函数调用或统一卡片渲染扩展点。
  3. 优化 `drawProjects()` 更新体验：重绘项目列表时保留已展开的 `<details>` 状态（如项目操作菜单、执行日志折叠面板）及横向预览条滚动位置，避免轮询闪烁打断用户操作。

### 任务 5（P2）：核心美术工作台体验打磨（高清对比灯箱 + 可视化标签表单）
- **改造要求**：
  1. **原稿 vs 新稿高清对比灯箱（Lightbox）**：
     - 点击项目卡片里的任意原稿缩略图或新稿缩略图时，在弹窗中打开高清大图预览；
     - 支持“上一页 / 下一页”（及键盘左右方向键）翻页；
     - 当该项目已有 `output_preview` 时，弹窗内支持 **“原稿 / 新稿并排对比”**（或一键切换视图），并提供一个 **“局部修改本页”** 按钮（点击直接打开局部修改弹窗并预填 `第 X 页：`）。
  2. **参考图标注可视化编辑器**：
     - 改造 `editRef()`，不再让用户直接编辑原始 JSON 文本框；
     - 改为直观的表单控件：
       - `page_type`：`cover / section / content / chart / comparison / showcase / ending` 多选复选框或可点击切换胶囊；
       - `composition.density`：`low / medium / high`（及空值未定）下拉选择；
       - `composition.focal_point`：单行文本输入；
       - `features`：逗号分隔标签输入（保存时拆分为字符串数组）；
       - `notes` 与 `source`：文本输入框；
     - 提交时组装为符合 `/api/tags` 契约的 JSON，保留“移出图集”功能。

---

## 二、 边界约束与验收标准

1. **安全与架构红线不退化**：
   - 保持 `127.0.0.1` 绑定、`Host`/`Origin` 校验、`safe()` 路径边界检查、CSP 响应头、Windows Job Object 进程树清理与 PowerPoint 命名互斥锁不变。
   - 不改动用户原稿文件与 `ppt-master` 上游文件。
2. **自动化检查必过**：
   - `python -X utf8 -m unittest discover -s tests` 全部通过（含本次新增测试）；
   - 若本机有 `node`，对 `web/*.js` 运行 `node --check` 全部通过；
   - 运行 `python scripts/install_skill.py --replace` 确保 `.codex/skills/ppt-art-director` 与仓库内 `skills/ppt-art-director` 完全一致。
3. **整理 README 结构（顺手优化）**：
   - 将 `README.md` 中大段历史迭代验收免责声明拆入 `docs/acceptance-boundaries.md`（保留链接），让 `README.md` 聚焦清晰的“三步快速上手 + 目录结构 + 核心功能说明”。
