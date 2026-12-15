# PPT Art Director v0.3.0 双宿主插件架构与接口契约

> 状态：已与用户通过 `/grilling` 达成全部 12 项共识（2026-12-06）。本文档作为 **Antigravity（Gemini）** 与 **Codex** 并行协同改造的唯一权威契约。

## 1. 架构总原则

1. **共享本地底座（唯一存储于工作台根目录，例如 `D:\PPT-Art-Director`）**
   - 图库（`library/mrfz`、`library/endfield`、`library/style-packs`）、字体库（`library/fonts`）、风格（`styles/`）、项目档案（`projects/`）、本地服务与工具（`app.py`、`scripts/`、`web/`）只保留一份。
   - 不硬编码盘符和用户名；`ppt-master`、ComfyUI workspace 均支持多路径自动探测与环境变量覆盖。
2. **双宿主独立装配壳（互不污染对方指令与工具名）**
   - 共享脚本与共享纯美术规范保留在 `skills/ppt-art-director/{scripts,references}`（保持 `app.SKILL` 兼容）。
   - **Codex 版源目录**：`editions/codex/`（含 `SKILL.md`、`agents/openai.yaml`、`references/integration.md`），装配安装至 `~/.codex/skills/ppt-art-director/`，走 Codex 内置 `image_gen`（`imagegen` Skill）与可选 `executor.py`（`codex.exe`）。
   - **Antigravity 版源目录**：`editions/antigravity/`（含规范 `plugin.json`、`README.md`、`assets/logo.svg`、`skills/ppt-art-director/{SKILL.md, references/integration.md}`），装配安装为正式 Antigravity Plugin `~/.gemini/config/plugins/ppt-art-director/`，内含 `ppt-master` v6.7.2 原样完整副本（保留 MIT 归属与 `attribution_guard`），走 Antigravity 内置 `image-generator`（Nano Banana）与直驱 CLI，零 Codex 依赖；安装时清理旧散装 `~/.gemini/config/skills/ppt-art-director/`。
3. **双版平等并存与同库互通**
   - 两端通过各自安装目录下的 `workbench.json` 指向同一个本地底座与 `http://127.0.0.1:8765/`；封面、成品与任务记录产出宿主（`host`）和生图引擎（`image_engine`）。
   - 无论通过 Codex 后台还是 Antigravity 直驱，成品均走同一套后端质量门禁（`<a:ea>` 修复 → PowerPoint 实渲染 → `visual-review.json` 逐页证据核验 → 白名单交付）。

---

## 2. 统一 `workbench.json` 契约

安装脚本写入安装目录的 `workbench.json`：

```json
{
  "root": "D:\\PPT-Art-Director",
  "url": "http://127.0.0.1:8765/",
  "edition": "antigravity",
  "version": "0.3.0"
}
```

- `edition` 取值：`"codex"` 或 `"antigravity"`。
- `version` 与 `version.py` 的 `VERSION`（`"0.3.0"`）对齐。
- `open_workbench.py` 与 `pad_cli.py` 启动时比对 `workbench.json.version` 与底座 `/api/version`（或 `version.py`），不一致时向 `stderr` 输出升级提示（不阻断紧急只读查询，`doctor` 判为需升级）。

---

## 3. 底座后端与脚本契约（Codex 负责实现）

### 3.1 `ppt-master` 多路径自动探测（`app.py`、`scripts/check_environment.py`）
- 新增辅助函数 `resolve_ppt_master()`，探测顺序（首个包含 `SKILL.md` 的目录命中）：
  1. 环境变量 `PAD_PPT_MASTER_DIR`
  2. `Path.home() / '.gemini/config/plugins/ppt-art-director/skills/ppt-master'`
  3. `Path.home() / '.gemini/config/skills/ppt-master'`
  4. `Path.home() / '.codex/skills/ppt-master'`
- `app.py` 保留 `PM` 变量兼容（默认取 `resolve_ppt_master()`，找不到时回退到 `Path.home() / '.codex/skills/ppt-master'`，运行时需用到时再动态解析或提示缺失）。
- `scripts/check_environment.py`：
  - 使用同样顺序探测 `ppt-master`；
  - 返回结构新增 `'ppt_master': str(found) if found else None`；
  - 支持 `--json` 命令行开关输出纯 JSON，供插件 `doctor` 命令调用。

### 3.2 `GET /api/version`（`app.py`）
保持已有 `version`、`root` 字段，新增：
```json
{
  "version": "0.3.0",
  "root": "D:\\PPT-Art-Director",
  "ppt_master": "C:\\...\\ppt-master",
  "codex_available": true
}
```

### 3.3 宿主直驱 API 契约（`app.py` + `scripts/accept_output.py`）
1. **`POST /api/job`**
   - 请求体在现有 `{project, stage, count?, instruction?}` 基础上可选接受 `host`（如 `"antigravity"` / `"codex"`），记录到 `jobs/<jid>/request.json`。
   - 响应体在原有字段基础上增加 `job_dir`（任务绝对目录字符串）、`font_catalog`（`font-catalog.json` 绝对路径）、`style_snapshot`（`style-snapshot.yaml` 绝对路径）。
   - 保持 `status: "awaiting_codex"` 向下兼容旧项目/单测（界面文案去单边化）。

2. **`POST /api/register-cover`**
   - 请求体在现有 `{project, file, provenance}` 基础上可选接受 `host`（如 `"antigravity"` / `"codex"`）与 `image_engine`（如 `"nano-banana"` / `"gpt-image"`）。
   - 写入 `candidate` 的 `host` 与 `image_engine` 字段（未传时省略或置空，不影响旧单测）。
   - 若项目存在处于活动状态的 `cover` 阶段任务（`active_job` 且 `request.stage == 'cover'`），同步将该 `jobs/<active_job>/request.json` 更新为 `status='complete'`、`completed_at`、`host`、`image_engine`。

3. **`POST /api/select-cover`**
   - 请求体在现有 `{project, cover}` 基础上可选接受 `auto_run`（bool）与 `host`（str）：
     - 当 `auto_run` 显式为 `False` 时，**绝不调用 `executor.start`**，只确认封面、创建 `deck` 任务包并返回包含 `id`、`status`、`task_path`、`job_dir`、`font_catalog`、`style_snapshot` 的 JSON；
     - 未传 `auto_run` 时保持原有行为（仅 `p.get('executor_mode') == 'codex_cli'` 才自动 `executor.start`）。

4. **`scripts/accept_output.py: accept(pid, filename, review_path=None)`**
   - 在计算最终 `digest` 和 PowerPoint 渲染**之前**，若 `(app.LIBRARY / 'fonts/catalog.json').is_file()`，自动调用 `scripts.fix_pptx_fonts.repair_pptx_east_asian_fonts(path, app.LIBRARY / 'fonts/catalog.json')`（该修复具备幂等性，第二轮带 `review_path` 复验时不会改写字节与 SHA-256）。
   - `report` 写入 `technical-check.json` 时新增字段：`ea_font_fix`（修复结果字典或 `{'skipped': True}`）与 `previews`（`[f'previews/{version}/{i:03}.png', ...]`）。
   - 若 `review_path` 通过校验，除写 `visual-check.json` 和置项目 `status='static_reviewed'` 外，保持向后兼容。

5. **`POST /api/resume-render`**
   - 请求体可选接受 `file`、`host`、`image_engine`。
   - 调用升级后的 `accept(pid, filename, review if matching else None)`；若传入 `host` / `image_engine`，记录到项目 `last_host` / `last_image_engine`。
   - 若本次带 `matching` 复核通过且存在 `active_job`，同步把 `jobs/<active_job>/request.json` 更新为 `status='complete'`、`completed_at`、`host`、`image_engine`。
   - 响应体在原有 `{status, output, output_preview}` 基础上新增：
     - `output_sha256`
     - `previews`（相对项目根目录的 PNG 路径列表）
     - `ea_font_fix`
     - `active_job`
     - `job_dir`

6. **`POST /api/submit-review`（新增）**
   - 请求体：`{"project": pid, "review": { ...visual-review.json 完整对象... }, "file": "可选文件名", "host": "可选", "image_engine": "可选"}`。
   - 校验：项目必须存在 `active_job`（否则抛 400 `ValueError('当前项目没有活动任务，请先创建或选定任务')`）；定位目标 `output/*.pptx`（同 `/api/resume-render` 逻辑）；将 `review` 写入 `projects/<pid>/jobs/<active_job>/visual-review.json`。
   - 执行 `accept(pid, filename, review_path)`（由 `scripts/visual_review.py:validate_review()` 严格校验证据链、每页截图存在、PNG 有效与 `output_sha256`/`render_sha256` 匹配、`unresolved == []`）。
   - 校验通过后：将 `jobs/<active_job>/request.json` 置 `status='complete'`（写 `completed_at`、`host`、`image_engine`），项目置 `error=None, resume_output=None` 并记录 `last_host` / `last_image_engine`。
   - 响应体同 `/api/resume-render`（含 `status: 'static_reviewed'`、`output`、`output_preview`、`output_sha256`、`previews`、`ea_font_fix`、`active_job`、`job_dir`）。

### 3.4 `scripts/register_asset.py` 白名单扩展
- `execution_environment` 白名单扩展为：`('codex_session', 'codex_cli', 'chatgpt_frontend', 'antigravity_session', 'gemini_session')`。

### 3.5 `config/motion/motion.json` 与 `motion_health.py` / `motion.py`
- 不再硬假设 `workspace` 必须位于 `~/.codex/skills/comfyui-manager/workspace`：支持 `PAD_COMFYUI_WORKSPACE` 环境变量优先覆盖，配置为空时按常见路径自动探测，保持本机现有配置兼容。

### 3.6 `web/` 界面去单边化
- `web/app.js` / `web/index.html`：
  - `awaiting_codex` 显示标签改为 `"等待 Agent 执行"`；
  - 顶部状态栏与辅助 AI 按钮（以图建风格提炼、参考图打标、动态规划）在未检测到 `codex.exe` 时不报“缺失 Codex”错误式阻断，改为友好提示：“Codex 后台通道未就绪；可直接通过 Antigravity / Codex 聊天窗执行并回写工作台”；
  - 封面卡片与项目列表若有 `host` / `image_engine`，展示来源徽标（如 `Antigravity · Nano Banana` / `Codex · GPT Image`）；
  - `app.py` L790 只读风格包提示改为中立表述（去掉硬写 `Codex`）。

---

## 4. Antigravity 侧与统一安装器契约（Antigravity 负责实现）

1. **`skills/ppt-art-director/scripts/pad_cli.py`**（共享 CLI 扩展，兼容已有 10 个子命令）：
   - `prepare <project> --stage cover|deck|revision|motion [--style ...] [--mode manual|ai] [--count 1] [--strategy ...] [--title-font ...] [--body-font ...] [--notes ...] [--instruction ...] [--host antigravity]`：保存设计选项（若提供）并调 `POST /api/job`，不启动 `codex.exe`。
   - `register-cover <project> <image_path> --provenance <text> [--host antigravity] [--engine nano-banana]`：若图片尚不在 `projects/<pid>/covers/` 下则先安全复制过去，再调 `POST /api/register-cover`。
   - `select-cover <project> --cover <id|first> [--no-run] [--host antigravity]`：调 `POST /api/select-cover`，传 `--no-run` 时带 `auto_run: false`。
   - `submit-output <project> <pptx_path> [--host antigravity] [--engine nano-banana]`：若 PPTX 尚不在 `projects/<pid>/output/` 下则先复制到 `output/`，再调 `POST /api/resume-render`，返回 `output_sha256`、渲染 PNG 绝对路径列表、`ea_font_fix`、`active_job`、`job_dir`。
   - `submit-review <project> --review-file <json_path> [--file <pptx_name>] [--host antigravity] [--engine nano-banana]`：读取 JSON 调 `POST /api/submit-review`。
   - 启动时比对 `workbench.json` 中的 `version` 与底座 `/api/version`，漂移时向 `stderr` 输出升级提醒。
2. **`skills/ppt-art-director/scripts/open_workbench.py`**：同步加入版本漂移提醒。
3. **`skills/ppt-art-director/references/image-production.md`**：L3 去除 `imagegen` 硬写，改为宿主中立表述（遵循当前宿主版 `integration.md` 指定的原生生图工具）。
4. **`editions/antigravity/`**：
   - `plugin.json`：仅用规范顶层字段（`name: "ppt-art-director"`, `displayName`, `description`, `version: "0.3.0"`, `logo: "assets/logo.svg"`, `suggestedPrompts` 3 条）。
   - `assets/logo.svg`：正方形透明底 SVG 图标。
   - `README.md`：用户说明。
   - `skills/ppt-art-director/SKILL.md` 与 `references/integration.md`：纯 Antigravity 协议（走内置 `image-generator` Nano Banana + 插件内置 `ppt-master` + `pad_cli.py` 直驱命令，含以图建风格/参考图打标会话直做回写流程，零 Codex 术语与依赖）。
5. **`scripts/install_skill.py`**：
   - 支持子命令/动作：`install`（默认）、`upgrade`、`doctor`、`uninstall`；
   - 支持 `--target codex|antigravity|all`（并向下兼容旧 `--replace`、`--all`、`--destination` 参数）；
   - 安装 Antigravity 版时：装配到 `~/.gemini/config/plugins/ppt-art-director/`，自动复制并经 `attribution_guard.py` 校验 `ppt-master` 副本到 `skills/ppt-master/`，自动清理旧散装 `~/.gemini/config/skills/ppt-art-director/`；
   - 安装 Codex 版时：装配到 `~/.codex/skills/ppt-art-director/`（由 `skills/ppt-art-director` 共享层 + `editions/codex/` 覆写组成）；
   - `doctor` 检查：目录、版本一致、旧散装冲突、`plugin.json` 规范、`ppt-master` 完整性（`attribution_guard.py`）、跨宿主关键词隔离、`check_environment.py`。

---

## 5. 严格文件所有权边界（避免双 Agent 并行踩踏）

- **Antigravity 独占修改**：`docs/dual-host-contract-v0.3.md`、`version.py`、`skills/ppt-art-director/references/image-production.md`、`skills/ppt-art-director/scripts/open_workbench.py`、`skills/ppt-art-director/scripts/pad_cli.py`、`editions/antigravity/**`、`scripts/install_skill.py`、`tests/test_dual_host_plugins.py`。
- **Codex 独占修改**：`app.py`、`scripts/accept_output.py`、`scripts/register_asset.py`、`scripts/check_environment.py`、`config/motion/motion.json`（及 `motion_health.py`/`motion.py` 若涉及路径解耦）、`web/**`、`editions/codex/**`、`skills/ppt-art-director/SKILL.md`、`skills/ppt-art-director/references/integration.md`、`tests/test_font_library.py`、`tests/test_asset_registry.py`、`tests/test_workspace.py`。
- **联调后收口更新**：`README.md`、`TEST-REPORT.md`、`docs/acceptance-boundaries.md`（等双宿主全量单测与端到端跑通后统一更新）。
