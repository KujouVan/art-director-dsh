# v0.2 首轮实施记录 · 2026-10-27

## 实际实现

- 本地 Web UI、三套可编辑风格定义、自定义风格、YAML 校验。
- 文件夹/网页导入参考图和可用素材、待整理目录、标签编辑、检索、可恢复移除。
- 原稿副本、风格快照、任务目录、真实封面登记与散列绑定的选择。
- 复用 PPT Master 6.7.2 导入与摘要；使用 PowerPoint COM 渲染。
- Codex CLI 后台执行及图片标注适配器，失败状态显式保留。尚未真实模型验收。
- 新 PPTX 包结构、页数、原稿散列与实际渲染验收入口；技术检查和语义/美术检查分开。
- 已安装 Skill 同步 v0.2：三种视觉角色不再限制三张图片；允许 Native/Raster/Hybrid。
- 旧 Skill 保存在 legacy-skill-backup/。未改动 PPT Master。

## 已运行的检查

1. 6 项单元测试通过：路径越界、YAML 安全/扩展、标签保留及换图失效、坏图片、未选封面的整套任务门禁、封面文件变化识别。
2. Python 编译、浏览器脚本语法检查通过，Skill 元数据验证通过。
3. 真实三页 PPT Master 初稿导入、文本提取、PowerPoint 三页渲染通过，项目 753765e0c66c。
4. 真实九页测试 PPTX（章节、正文、图像、原生图表、表格、对比、密集内容、结束页）导入并渲染九页通过，检测到一份原生 chart，项目 805259146ef3。该文件由测试脚本制造，仅用于输入覆盖，非产品制作引擎。
5. 复用前次真实 PPT Master 导出文件，验证新工作台的结果登记、原稿散列、三页输出渲染及原生对象摘要。没有冒充本轮重新生成结果。
6. 已打开浏览器查看风格工作台。项目预览来自实际 PowerPoint 输出。

## 尚未验收/尚未实现

- CLI 的真实模型调用、Image 工具在该执行上下文是否可用，尚未测试；不能据“已登录”声称生图链路可用。
- 尚未跑完 v0.2 要求的 8–12 页“新封面 → 用户选定 → 整套新设计 → 导出 → 语义及美术检查”验收。
- 项目打包与局部修改任务入口已实现；自动视觉返修、单页重设计的实际执行验收、页面素材替换仍待完成。
- 自动标签只实现接口，尚无用户图集可供真实标注验证。

因此本次是可运行的基础工作台与执行适配，不是完整 v0.2 产品已验收。
## 2026-11-01 P0 修复验证

- `python -m unittest discover -s tests`：29 项通过。
- 在临时空技能目录运行安装脚本，再直接调用该目录 art_audit.py 读取真实六页 PPTX：通过；未使用用户已安装的 art_audit.py。
- Windows 真实子进程测试：父进程先退出，Job Object 终止剩余子进程并等待退出：通过。
- 对外交付包白名单、内部任务排除、本机归档保留上下文、中断状态拒绝导出：测试通过。
- 仍未验证：真实 Image 可用性、完整美术重设计、视频播放、缺字体渲染、并发 COM；没有 CI 配置，不将本地测试称为 CI 验收。
## 2026-11-01 P1 修复验证

- 31 项自动测试通过，新增风格变更使排队任务/封面确认失效、项目锁互不阻塞的测试。
- 两个真实 PowerPoint 渲染任务同时提交，经共用命名互斥锁串行执行：4:3 输出 1280×960，竖版输出 960×1280，均成功。
- 渲染和嵌入脚本共用互斥锁，仅涵盖工作台自身的 COM 调用；用户手动操作或外部工具不受该锁控制。
- HTTP 项目操作按项目加锁，进度读取不等待项目操作。当前同一项目的验收阶段仍串行，停止请求可能等待该项目验收完成；此项不宣称即时取消已完成。

## 2026-11-01 P2 基础工具验证（0.2.1-dev）

- `python -m unittest discover -s tests`：33 项通过。新增编码传输预算与清理白名单测试。
- 启动预检实际检测到现有服务端口占用并返回可读提示。
- 清理工具仅预览：0 个到期条目，没有删除真实数据。
- Windows CI 配置已添加；尚未上传仓库或触发远端运行。
- 许可证未由所有者选定；jobs/previews 自动淘汰未启用；完整美术生成验收仍未完成。

## 2026-11-01 本机使用修复

- 35 项 unittest 通过，新增中断任务引用保护及已完成状态保留回归测试。
- bundled Skill 已 --replace 同步至本机安装目录，逐文件比对一致。
- PowerPoint 锁等待 180 秒；渲染/嵌入外层总预算 390 秒（排队、执行及清理）。未实际等待 180 秒做边界计时实验。

## 2026-11-02 默认美术流程

37 项测试通过。新增最终文件/页图绑定、漏页、重复页、路径越界和未解决问题的验收检查。Skill 已同步。未执行新版完整生图到 PPTX 实验，不能据此声称美术质量已验证。


## 2026-12-06 v0.3.0 双宿主插件架构与实机端到端验收

### 1. 自动化单元测试与环境检查
- `python -X utf8 -m unittest discover -s tests`：**74/74 全部通过**（含新增 `tests/test_dual_host_plugins.py` 6 项、宿主直驱 API 与多路径 `ppt-master` 探测单测、`register_asset.py` 的 `antigravity_session` 用例，以及修复 `tests/test_font_library.py` Windows `tmp.replace()` 短暂文件锁重试消除 `WinError 5` 偶发抖动）。
- `python -X utf8 scripts/check_environment.py --json`：`ready: true`，支持 `PAD_PPT_MASTER_DIR` → Plugin 内置 → `~/.gemini/config/skills/` → `~/.codex/skills/` 多路径探测。

### 2. 双宿主正式安装与体检
- `python -X utf8 scripts/install_skill.py upgrade --target all`：
  - **Codex Skill 版（`0.3.0`）** 已装配至 `%USERPROFILE%\.codex\skills\ppt-art-director`。
  - **Antigravity Plugin 版（`0.3.0`）** 已装配为正式插件 `%USERPROFILE%\.gemini\config\plugins\ppt-art-director`，内置 `ppt-master` v6.7.2 原样副本并通过 `attribution_guard.py` 校验，自动清理旧散装 `~/.gemini/config/skills/ppt-art-director`。
- `python -X utf8 scripts/install_skill.py doctor --target all --json`：`codex` 与 `antigravity` 均 `ok: true`、`issues: []`、`warnings: []`（含 `plugin.json` 严格 10 字段校验、版本号一致校验与跨宿主关键词隔离校验）。
- Antigravity Language Server `GetAllPlugins` 实测已实时发现全局插件 `ppt-art-director`（`disabled: false`，含 `ppt-art-director` 与 `ppt-master` 双技能）。

### 3. 双宿主真实生图 3 页端到端验收（同源 3 页《天空为什么是蓝的》）
- **Antigravity（Nano Banana）实机闭环 — 项目 `383e79084b69`（`mrfz-paper-editorial`）**：
  - 使用已安装 Antigravity Plugin 的 `pad_cli.py` 直驱命令完成全流程（零 `codex.exe` 调用）。
  - 封面：由 Antigravity 内置 `image-generator`（`gemini-3.1-flash-image` / Nano Banana，首次 503 后第 2 次重试成功）实生 16:9 纸面光学棱镜图 `covers/banana_cover_editorial.jpg`（`1376×768`，SHA-256 `d4da1e7f86b4d8e583cd9d3c2951ca15ed6c6723fd17e8f7240dbf80d55f3b6a`），登记 `host=antigravity`、`image_engine=nano-banana`；同步实测 `register_asset.py` 接受 `antigravity_session`。
  - 字体试排与组稿：运行 `scripts/font_library.py specimen` 实看试排图后，使用插件内置 `ppt-master` Quick Generate 通过 SVG 终检并导出 `sky_banana_v030.pptx`。
  - 统一门禁实测：`pad_cli.py submit-output` 自动修复 **3 页共 9 处 `<a:ea>` 东亚字槽**（`YouSheBiaoTiHei`、`Source Han Serif CN`），修后 SHA-256 `fc80c36065afe6ea6dd929dcbd9172293d9fccab33fa35f4262247eb476b6943`，宿主机 PowerPoint 实渲染 3 张 PNG。
  - 逐页看图复核并 `submit-review`：二次复查 `<a:ea>` 严格幂等（`modified: false`, `fixed_runs: 0`），哈希不变，状态升为 `static_reviewed`，`jobs/d4b4c9133259/request.json` 结单为 `complete`；`pad_cli.py deliver` 导出白名单 `delivery-d7f0e02ca489.zip`。
- **Codex（`image_gen`）实机闭环 — 项目 `a8ecab83703b`（`engineering-sci-fi`）**：
  - 使用已安装 Codex Skill（`0.3.0`）与 Codex 内置 `image_gen` 实生 1600×900 封面 `covers/anchor.png`（SHA-256 `12919261212fc7e9ac70aaa98828ad1dbd95f39df649cb1248985bd9c9d478b7`），登记 `codex / gpt-image`。
  - 成品 `output/天空为什么是蓝的.pptx`（SHA-256 `2d258fcfaa8320925d76516e7e91f4fbbd352d80c68b3b8db4849ff86e7e3cac`）经统一门禁自动修复 **3 页共 16 处 `<a:ea>` 东亚字槽**（`YouSheBiaoTiHei`、`Noto Sans SC`），逐页看 PowerPoint 实渲染 PNG 并修正第 2 页标注位置。
  - `submit-review` 幂等复查 0 次修复、哈希不变、`status=static_reviewed`、`jobs/45a31cda4147/request.json` 为 `complete`；`pad_cli.py deliver` 产出 `delivery-7764259a9dc5.zip`（ZIP CRC 与内含 PPTX 哈希核验通过）。

### 4. 本轮实测发现的边界与未封板项
- **主题占位符字体边界**：Codex 实测确认，若 PPT Master 导出中文 run 时使用主题占位符（如 `+mj-ea`/`+mn-ea`）而非显式字族名，`<a:ea>` 修复门禁无法推断原意图字体；制作端为中文 run 写入显式字族并移除主题占位后，门禁即可准确补齐 `<a:ea>`。
- **远端生图临时限流边界**：Antigravity 内置 Nano Banana 遇服务端临时 `HTTP 503` 时须明确提示或有限重试，严禁静默降级或伪造生图。
- **尚未封板项（非本轮阻断）**：8–12 页长篇正式对照实验（`fd2ef5d95de7`）、ComfyUI 动态视频真机嵌入播放验收、`library/fonts/overrides.json` 个人偏好字表配置，以及远端 GitHub Actions CI（当前仅为本地 Git 仓库）。


## 2026-12-07 v0.4.0 多轮打分自检优化、历史版本切换与灯箱圈选修改验收

### 1. 自动化测试与双版插件体检
- `python -X utf8 -m unittest discover -s tests`：**80/80 全部通过**（新增 `tests/test_quality_rounds.py` 6 项，覆盖 0~3 轮参数边界、P0 否决封顶 ≤59、5 维扣分决策早停/停滞止损/退化自动回滚最优轮、裁判总览图与低反差模拟图隔离不进 `delivery.zip`、红框选区渲染、未选页像素核验、定向修订强制 `change_verification`、`select-version` 历史版本切换以及 `pad_cli.py` 新子命令）。
- `node --check web/app.js web/design.js web/motion.js`：前端语法 0 报错。
- `python -X utf8 scripts/install_skill.py upgrade --target all && doctor --target all --json`：Codex Skill（`0.4.0`）与 Antigravity Plugin（`0.4.0`）均升级同步并通过体检（`ok: true`，`issues: []`）。

### 2. 宿主机 PowerPoint 实机端到端验收（项目 `383e79084b69`）
- **裁判辅助图自动生成**：`pad_cli.py resume 383e79084b69` 自动在 `previews/fc80c36065af/proofs/` 产出全套并排 `contact-sheet.png` 与 480px 灰阶低反差 `low-contrast-proof.png` 并归档基准版本 `v01-fc80c360`。
- **圈选定点修订 + 未选页零变动核验**：通过 `pad_cli.py prepare 383e79084b69 --stage revision --optimize-rounds 2 --target-score 86 --base-version v01-fc80c360 --pages 3 --op-type overlay_native --region 3:0.06,0.08,0.36,0.16` 生成红框引导图 `jobs/08ecbd47f78e/annotated-p003.png`；仅在第 3 页眉标下方叠加原生阶梯点线导出 `sky_banana_v040_rev.pptx`，经 `submit-output` 完成 9 处 `<a:ea>` 修复与宿主机 PowerPoint 实渲染，自动产出 `before-after-d71fd05ecae3.png` 且 **`unchanged_pages_check` 核验第 1、2 页 `MAE=0.0`（`exact_match: true`、`passed: true`）**。
- **5 维打分决策与结单交付**：`submit-score` 记录 91/100（`min_dim=17`, `vetoes=[]`）返回 `stop_passed` 达标早停；`submit-review` 校验 `change_verification` 通过（`<a:ea>` 二次复查幂等 0 修改，`status=static_reviewed`）；`deliver` 导出干净白名单 `delivery-5184902e550d.zip`（确认内部 `proofs/` 裁判图未泄漏）；`versions` 正常列出 `v01-fc80c360` 与 `v02-d71fd05e (★最优)`。

### 3. 浏览器实机 UI 验收（`http://127.0.0.1:8765/`）
- 使用内置浏览器实机打开“我的项目”、项目 `383e79084b69` 卡片、审稿灯箱与“项目设计”页：**0 控制台报错、0 页面异常、0 网络请求失败**。
- 实测确认：设计页 `自检优化轮次`（0/1/2/3）与折叠 `高级优化参数` 布局完整；卡片展示 `自检优化：2 轮`、`最新自检 91 分`、`未选页零变动`、历史版本切换条及 5 维评分条；灯箱内 `⬚ 圈选修改本页` 支持鼠标拖出红框与坐标读数，修复 `#editor-body .region-panel textarea` 高度（94.7px）后，选区、5 个操作级别胶囊、输入框与底部提交按钮同屏完整可见。

### 4. 实测边界说明
- `executor.py` 的 Codex 多轮 Critic/Builder 自动循环已通过架构重构与单测校验，但本轮未在后台实跑多轮真模型 Codex `exec` 循环（待后续完整多页任务实战时再记入真机后台耗时与轮次统计）。


## 2026-12-14 v0.4.0 收口封版验收（路径迁移、字体真名还原、原生动画门禁与单页可视化编辑）

### 1. 仓库迁移、自动化测试与双宿主同步
- 共享底座已完整迁移至 `D:\Agent公共项目\PPT-Art-Director`（含中文路径兼容实测），双宿主 `workbench.json`、项目档案与动态配置均已更新；本机 `styles/*/references/` 92.3 MB 精选参考图库保留在磁盘未写入 Git。
- `python -X utf8 -m unittest discover -s tests`：**89/89 全部通过**（含修复 `tests/test_workspace.py` 中 3 项内置参考图下标断言、新增 `tests/test_slide_editor.py` 6 项单页可视化编辑测试，以及 `tests/test_quality_rounds.py` 新增原生动画门禁与 `native` 策略直出交付核验测试）。
- `node --check web/app.js web/design.js web/motion.js web/slide-editor.js`：前端语法 0 报错。
- `python -X utf8 scripts/install_skill.py upgrade --target all && doctor --target all`：Codex Skill（`0.4.0`）与 Antigravity Plugin（`0.4.0`）全部同步并通过体检，核心 `SKILL.md`、`art_audit.py`、`pad_cli.py` 与仓库逐文件 SHA-256 一致。

### 2. 双宿主 6 页实战对照（《秽土转生·宇智波鼬》静态闭环）
- **Antigravity 组（项目 `d4bd06f642e7`）**：Round 0 80 分 → Round 1 94 分早停结单，完成宿主机 PowerPoint 6 页实渲染与白名单交付打包。
- **Codex 组（项目 `d0eafaa9f309`）**：Round 0 82 分 → Round 1 86 分 → Round 2 90 分早停结单，完成宿主机 PowerPoint 6 页实渲染与白名单交付打包（两轮未选页像素零变动）。
- 该轮对照实测促成了 3 项核心能力沉淀：`+mj/+mn` 主题占位符还原与 Windows GDI `nameID=1` 真名纠偏、4～5 层多字体编排与默认 `native` 原生动画规范、以及 `SKILL.md` 全文顺序防漏读规则。

### 3. 新规范端到端真机闭环（默认 `native` 原生动画 + 5 层字体，项目 `ee548febc109`）
- 使用已安装 Antigravity Plugin 的 `pad_cli.py import`（不显式传 `--strategy`），实测新项目默认即为 `motion_strategy: "native"`；复用项目 `383e79084b69` 的 Nano Banana 实生封面 `banana_cover_editorial.jpg` 作为锚点（本次未重新调用远端生图服务）。
- **原生动画硬门禁拦截实测**：故意使用 `--no-animations` 导出 0 动画 PPTX 并提交 `pad_cli.py submit-output`，被 `accept_output.py` 的 `_check_native_animation()` 准确拦截并报出明确错误（exit 1）。
- **5 层真实字体 + 12 条原生动画 + 3 页 Morph 全链导出实测**：编写 `animations.json` 并通过 `animation_config.py validate` 校验，导出 `output/sky_native_v10_r1.pptx`（SHA-256 `ba067f0c64f21d1ec824406c22e8502ec045736c93c7c1a2c1144ff490cd5c23`）：
  - `ea_font_fix` 自动发现 `art-direction.json`，修复 **3 页共 22 个 run**（`+mj-ea → YouSheBiaoTiHei`、`+mn-ea → Noto Sans SC`、`Microsoft YaHei → iekie-Weilaiti`、`Source Han Serif CN → Source Han Serif CN SemiBold`），宿主机 PowerPoint 实渲染 3 页 PNG 确认 5 层字族全部真实生效。
  - `native_animation_check` 实测确认 **3/3 页共写入 12 条原生 `<p:timing>` 对象动画**（P1 4 条、P2 5 条、P3 3 条）、**3/3 页均含 `<p:transition>`**，且 3 页 XML 均含 `!!prism-carrier` 跨页 Morph 强制配对。
  - Round 0 实看修复 3 处微碰撞后 Round 1 获 92 分早停，`submit-review` 二次复查 `<a:ea>` 严格幂等（`modified: false`, `fixed_runs: 0`），状态升为 `static_reviewed`。
- **修复并验通 `native` 直出交付缺陷**：实测暴露 `export_project(delivery=True)` 原先要求所有非 `static` 策略必须走二期 `motion_export` 导致直出原生动画稿被误拦；已在 `delivery_check.py` 新增 `audit_native()` 实时核验 PPTX 内原生 `<p:timing>` 动画并接入 `app.py`，复跑 `pad_cli.py deliver ee548febc109` 产出白名单 `delivery-56f3f4d59b7b.zip`（ZIP CRC 通过、包内 PPTX 散列匹配、零 `proofs/` 泄漏）。

### 4. 单页可视化编辑器真机浏览器验收（`http://127.0.0.1:8765/#projects`）
- 在真实浏览器打开项目 `ee548febc109` 审稿灯箱第 3 页并点击 **「编辑本页」**：全程 **0 控制台报错、0 网络请求失败**，`/api/slide-objects` 准确加载出 15 个真实页面对象。
- 选中「三页看完 · 谢谢」修改为「三页看完 · 谢谢观看」并下移上边距 +1.0%，`/api/slide-preview` 触发宿主机 PowerPoint 单页实时渲染并返回 `200 OK`，画面实时更新。
- 点击「保存」后 `/api/slide-save` 生成独立版本 `v03-fe29058d`（`手动版 1（修改第 3 页）`，`output/编辑第3页-fe29058d07a8.pptx`）；宿主机磁盘与 XML 实查确认：
  - 第 1、2 页 `unchanged_pages_check` 全部通过（`MAE=0.0`, `exact_match=true`）；
  - PowerPoint 渲染第 3 页 PNG 真实显示更新后的文字与字体样式；
  - 原有 **12 条原生 `<p:timing>` 动画与 3 页 `!!prism-carrier` Morph 配对 100% 完好保留**。

### 5. 明确划定的当前边界（非主版本阻断项）
- **PowerPoint 动态放映节奏**：XML `<p:timing>` 门禁与静态实渲染 PNG 均已通过，但最终动态放映的视觉流畅度仍须由用户在 PowerPoint 按 `F5` 实机观看确认。
- **ComfyUI AI 视频动态扩展**：保留为可选二期实验扩展（详见 `MOTION-INTEGRATION.md`），未列入当前 v0.4.0 主版本交付验收前置条件。
