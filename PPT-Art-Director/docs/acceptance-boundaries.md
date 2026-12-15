# 工作台操作说明与验收边界

在 PowerShell 中运行 `./start.ps1`，打开 http://127.0.0.1:8765 。依赖：Python、Pillow、PyYAML、python-pptx；初稿渲染需要本机 PowerPoint，导入复用已安装的 PPT Master。

## 图集放哪里

- `library/inbox/`：还没有决定风格的图片。界面“导入待整理图片”将它们复制进当前风格，原文件保留。
- `styles/industrial-editorial/references/`：明日方舟式工业编辑参考。
- `styles/engineering-sci-fi/references/`：终末地式工程科幻参考。
- `styles/constructivism/references/`：构成主义参考。
- 各风格 `assets/`：明确允许实际放进 PPT 的素材。`references/` 默认仅供学习设计。
- 自建风格在 `styles/custom/<id>/`。

可以直接复制 PNG、JPEG、WebP 到目录，界面刷新自动索引，也可以从页面上传。暂不支持 SVG/PDF 直接作为图集图片。没有默认打包游戏官方图片。

用户只需大致分风格，无需逐张打标。AI 必须实际看图才能填写页型、构图、留白、密度等标签；程序只自动填写尺寸、散列值，不伪造视觉标签。标注保存在风格目录 `references.json`，界面允许人工修正。已实现“AI 看图标注”的 Codex CLI 适配器，逐张传入实际图片，不覆盖用户修正或已换图的标签。该模型调用链尚未进行真实运行验收；也可交给当前 Codex 会话分批看图填写。手工管理及标签检索已测试。

## 已实现与执行边界

已有可运行的风格库、YAML 编辑、自建风格、图集管理、可恢复移除、标签检索、PPTX 上传、PPT Master 导入、PowerPoint 原稿预览、封面登记与真实选择、任务交接、项目状态持久化。原稿保存在新项目 `original/source.pptx`。

网页与当前 Codex 会话不是同一个执行进程。内置 Image 工具没有已验证的网页调用接口；已增加本机 Codex CLI 执行适配器，保持用户已有模型配置与登录，在独立项目目录运行，不使用绕过权限的参数。点击“执行当前设计任务”后会实际启动 CLI；执行器尚未做真实模型端到端验收。若 CLI 无法获得所需 Image 工具，必须返回具体受阻原因。也保留 **Codex 会话交接**，不把准备任务说成自动生成。界面生成 `projects/<id>/jobs/<id>/task.md` 后，将文件位置交给 Codex 执行。用户确认封面会准备整套任务，不会代替用户选择。

本版本还不是 v0.2 全部验收通过的自动产品。后台执行的真实接口验收、自动看图标注的真实模型验收、完整自动重设计、自动视觉返修以及 8–12 页端到端验收仍须完成。不要将库管理和导入测试当作美术生成验收。

## Codex 执行与产物登记

1. 读取任务、输入摘要、原稿实际预览、风格规则及少量参考图。保留信息关系，自由改变版式。
2. 封面放进项目 `covers/`，通过页面“登记已有封面”填写文件名与真实来源。候选必须实际生成，不能只输出提示词。
3. 用户在 UI 选择后，`project.json.selected_cover` 记录文件及散列，准备批量任务。不得更换其锚点。
4. 设计判断由 ppt-art-director 执行。PPT Master 负责自身路由、构建、检查和导出；不能把 Skill 当成接受任意 JSON 的渲染 API，也不能向 Quick 工程写入替代设计计划。
5. v0.2 全局 art_direction、背景角色、渲染策略、来源记录放在外层项目；执行工程独立。Quick 如不满足持续规划/预览的使用条件，应按真实 routing 选择合适路线，不伪造确认，不混用规范。
6. 新 PPTX 放 `output/`，用 `scripts/accept_output.py <project-id> <file.pptx>` 执行包结构、原稿散列、页数和 PowerPoint 渲染核验。此检查不能代替语义和美术检查；证据记录为技术验证，不自动宣称美术合格。

## 六页对照实验（进行中）

当前实验项目：`projects/fd2ef5d95de7`。用户确认采用折纸原稿第 1、2、3、4、6、7 页；图表验收待真实数据补充。冻结规则在 `experiment/protocol.json`，不能将之前探索性成品冒充四组隔离实验。

素材采用“复用 → 编辑已有素材 → 必要时新生成”的选择顺序，均以页面用途和实际视觉检查为准。`scripts/register_asset.py <project-id> <项目内任务JSON>` 登记真实产物、提示词、参考散列、父任务、执行环境与未知参数；不会自动批准素材。任务需要 `task_id/purpose/prompt/execution_environment/actual_files/reference_files/output_requirements`，可填 `parent_task_id/model/parameters`。生成、视觉检查和用户确认是不同状态。

封面现在会在批量任务准备、CLI开始及结果登记时重查散列；缺失能力的 `blocked` 与运行错误的 `failed` 分开显示。完整输出散列和渲染后复核已加入产物登记。

独立分层测试位于 `experiment/smoke-layers_ppt169_20261028`。它复用本会话真实图像生成的探索素材，已实际导出并通过 PowerPoint 渲染；只验证技术链路，不属于正式实验，也不是美术评分。

## 本地字体库

`library/fonts/files/` 保存用户提供的本地字体，`catalog.json` 记录真实 family、字重、字形覆盖、嵌入标志、自带许可文本及原路径。文件按完整 SHA256 去重；同字体的不同格式/字重保留。来源为 `F:\edge download\ttf合集`，用户已明确允许在本地插件中使用。无需用户手工打标。

工作台顶部“字体库”显示真实字形预览，可搜索字体并直接为指定项目选择标题、正文字体。新建封面、整套设计和修改任务都会包含 `font-catalog.json`；执行者依照内容选择，而不是固定使用一套字体。

```powershell
python scripts/font_library.py import 'F:\edge download\ttf合集'
python scripts/font_library.py list
python scripts/font_library.py check <字体id> '实际标题与正文'
```

字体文件已入库不代表已安装进 Windows。执行者使用前需确认 PowerPoint 可调用实际字体，检查全部文字缺字并实际渲染；缺字应换字体/合理分配中英字体，不把正文转成图片掩盖问题。库不会自动批量安装或修改系统字体，不自动把原始字体附带在公开插件包中。字体自带嵌入标志不能证明商业授权。当前字体库为本地资源接入，未声称全部 90 个字体均通过 PowerPoint 导出验收。

## 动态设计扩展

项目提供静态、原生动画、智能混合（默认）和 AI 动态视觉优先四种策略。Art Director 负责规划并准备首尾图，内部复用已有入场视频工作流，再交给 PPT 制作与导出链路。普通用户无需填写文件路径、上传工作流或配置节点。详细分工和尚待实际验收的边界见 [MOTION-INTEGRATION.md](MOTION-INTEGRATION.md)。当前为代码接入阶段，未宣称真实端到端验收完成。

## 本地数据边界说明

只监听 127.0.0.1，限制 Host/Origin 和上传大小，路径限定在项目或风格目录；YAML 使用安全解析。图片移出图集会放进本风格 `.trash`。不读取或返回 API 密钥。请不要将此开发服务器代理到公网。

`PAD_PORT` 可改端口；`PAD_DATA` 可指定独立数据目录。服务中断后未完成导入会明确显示失败，已有文件保留。生产中的秘密不应写入图集描述或任务文档。

## 图集刷新与动态适配边界

页面每 7 秒只读取项目和标注进度，不重新扫描图集。首次加载、资源操作及标注进度变化时刷新图集；扫描通过文件大小、纳秒修改时间与创建/变更时间识别变化，未变文件不重算散列，目录内容未变不回写。外部修改如刻意保持所有这些文件属性，需移除目录条目的 `_stat` 后重新扫描以强制核验。扫描与标注写回使用同一进程内锁；不支持多个服务进程共同写入同一数据目录。

入场适配器限定为已验证的节点结构，散列与节点类型/输入字段均检查；它不是任意工作流导入器。首尾图以原格式逐字节复制，保留 ICC 和位深，旧任务的 first.png/last.png 仍兼容。最终模型如何读取颜色和位深属于生成后端能力，不保证输出与输入完全一致。

服务启动可在内部配置指定 `service_python` 和 `service_root`，与视频检查使用的 `decoder` 分开。两项应成对设置；未设置时兼容原有 `.venv/Scripts/python.exe` 布局，不自动猜测其他安装路径。

## 制作任务重启恢复

导入中断与制作中断分别报告。重启时项目和活动任务同步标记为制作中断，兼容修复旧版本将制作误标成导入失败的记录。用户可重新执行原任务，或修改设计选项创建新任务；不会自动重新生图。重新执行是重跑当前阶段，不是断点续作。Windows 上显式重试前会按该任务的完整输出规格路径查找并停止残留的本地 Codex 进程树；旧结果文件另存，避免误登记为新结果。已经向外部生成服务提交的请求不保证随本地进程停止而取消。

## 从仓库安装（Windows）

1. 安装 Python 和 Microsoft PowerPoint 桌面版，运行 `python -m pip install -r requirements.txt`。
2. 按 PPT Master 上游 https://github.com/hugohe3/ppt-master 的说明安装 `ppt-master` Skill 到用户技能目录。此仓库不捆绑或替代 PPT Master。
3. 在仓库根目录运行 `python scripts/install_skill.py`，安装随仓库维护的 `skills/ppt-art-director/`。已有不同版本时脚本会拒绝覆盖；核对后可显式加 `--replace` 更新对应文件。无需旧的 `legacy-skill-backup/`。
4. 运行 `./start.ps1`。导入审查直接使用仓库内的 `skills/ppt-art-director/scripts/art_audit.py`；生成阶段仍需要 Codex CLI、已安装的技能和可用的 Image 工具。ComfyUI 不属于静态流程依赖。安装完成不代表模型制作链路通过验收。

## 交付成品与本机工程归档

“交付成品”仅收集登记的 PPTX/PDF/MP4 成品及 PNG 输出预览，不包含原稿、任务书、字体目录、设计参数、日志或内部工作流。“本机工程归档”保留这些编辑上下文（排除工作流与部分运行日志），可能含个人路径和提示词，仅供自用，不应直接分享。两类文件均使用唯一名称，不覆盖浏览器可能仍占用的旧 ZIP。旧版已生成的 delivery.zip 不会自动净化，请重新导出；旧包仍需用户自行处理。成品自身的嵌入元数据不在本轮清洗范围内。

## 本轮 P0 验证边界

生成进程在 Windows Job Object 中运行，服务退出时托管子进程随之终止；失败与取消共用进程树清理。重启中断状态或清理未确认时禁止归档/删除；旧版残留 Codex 通过完整任务路径检查。旧版本已经脱离父进程的 PowerPoint 实例无法安全归属，不能靠新代码宣称已全部清理。核心美术端到端、COM 并发和长锁问题仍待后续验证/修复。

## 项目一致性与 PowerPoint 串行执行

工作台渲染与视频嵌入使用会话级命名互斥锁，保留原稿宽高比。项目操作按项目锁串行，进度接口读取原子写入的状态文件，不等待 COM 操作。风格变更会清除旧封面确认并使排队任务失效；其他设计选项变更也会使旧排队任务失效，需创建新任务。历史封面文件保留，但不跨风格直接复用确认。

## 版本、启动与上传限制

当前代码版本 `0.2.1-dev`，统一定义于 version.py；`GET /api/version` 返回版本及上传限制。start.ps1 会检查 Python、依赖、PPT Master、PowerPoint 注册及端口，发现缺项后给出处理提示，不自动安装软件。直接运行 app.py 属于开发入口。

单个上传文件最多 100 MB（十进制）；JSON 请求预算已包含 base64 膨胀与额外字段。PPTX 解压总量另限 600 MB，两者分别限制传输体积与解压资源，不能互相替代。网页在读取并编码文件前检查大小。

## 磁盘清理

`python scripts/cleanup_storage.py` 仅列出超过 30 天的回收项目与带唯一名称的旧导出 ZIP；`--days N` 调整期限。确认列表后，`--delete <列表中的相对路径>` 才永久删除单个指定条目。原稿、jobs 与 previews 不自动清理；需保留多少历史版本尚未定案。本工具不是系统回收站，永久删除后无法通过工作台恢复。

## 自动测试与发布边界

`.github/workflows/tests.yml` 已配置 Windows/Python 3.11 的 unittest 与 JavaScript 语法检查，不需要模型或 PowerPoint。配置存在不等于远端 CI 已运行；本项目尚未上传。真实 Office 渲染及生成链路仍需本机验收。

尚未指定开源许可证，本仓库没有授予公开再分发的开源许可。发布前需由项目所有者选择许可证；不要据此把字体、参考图、第三方依赖也视为同一授权。

### 首次生成的美术检查

新建整套/修改任务默认要求逐页确定视觉表达，按内容使用 Image 与原生元素；最终实际看图、整套比较并集中修复一轮。visual-review.json 保存在外层任务目录，绑定最终 PPTX 与逐页渲染图。技术渲染成功仅为 technical_verified；检查证据完整且无未解决问题才能登记 verified。程序不评审美好坏，不以素材数量或每页生图作为标准。已有任务书不会自动改写，须新建任务采用新合约。


## v0.3.0 双宿主插件架构与验收边界更新（2026-12-06）

- **版本号与共享底座**：当前版本升至 `0.3.0`（见 `version.py`），本目录为共享本地底座，不再绑定单一客户端。完整契约见 `docs/dual-host-contract-v0.3.md`。
- **双宿主安装形态**：
  - Codex 版通过 `scripts/install_skill.py upgrade --target codex` 安装至 `~/.codex/skills/ppt-art-director/`，使用 Codex 内置 `image_gen` 与可选 `codex.exe` 后台通道。
  - Antigravity 版通过 `scripts/install_skill.py upgrade --target antigravity` 安装为正式 Plugin `~/.gemini/config/plugins/ppt-art-director/`（内置原样 `ppt-master` v6.7.2 并经 `attribution_guard.py` 校验，自动清理旧散装 `~/.gemini/config/skills/ppt-art-director`），在聊天窗使用 Antigravity 内置 `image-generator`（Nano Banana）直驱并回写本地工作台，零 Codex 依赖。
  - 统一生命周期命令：`install / upgrade / doctor / uninstall`；`workbench.json` 同步记录 `edition` 与 `version`，启动时校验版本漂移。
- **统一后端质量门禁与多路径探测**：
  - `app.py` 与 `scripts/check_environment.py` 已解除对 `~/.codex/skills/ppt-master` 的硬编码，改为按 `PAD_PPT_MASTER_DIR` → Plugin 内置 → `~/.gemini/config/skills/ppt-master` → `~/.codex/skills/ppt-master` 自动探测；`config/motion/motion.json` 同步解除 `.codex` 唯一路径假设。
  - `scripts/accept_output.py`（`/api/resume-render` 与 `/api/submit-review` 共用）在计算最终 SHA-256 与 PowerPoint 渲染前自动执行幂等的 `<a:ea>` 东亚字槽修复；`scripts/register_asset.py` 白名单已扩展支持 `antigravity_session` 与 `gemini_session`。
  - 已知边界：当 PPTX 文本 run 使用主题字体占位符（未写入显式字族）时，`<a:ea>` 修复无法自动推断目标展示字体，须由制作端写入显式字族。
- **本地字体库与实战状态更新**：
  - 字体库已扩充至 **228 款已安装字体**（52 中 + 176 英），支持多用途 `roles` 标签、实画像素自检门禁（拦截 `HYPXiaoQHJF` 等空白异常字体）与 `scripts/font_library.py specimen` 原句实色试排。
  - 双宿主（Antigravity Nano Banana 项目 `383e79084b69`、Codex `image_gen` 项目 `a8ecab83703b`）均已完成 3 页真实 PPTX 端到端闭环验收；8–12 页长篇对照实验与 ComfyUI 视频真机播放仍待后续专项封板。


## v0.4.0 多轮自检优化、版本保优与圈选修改边界（2026-12-07）

- **可配置自检优化轮次（`0~3` 轮）**：在项目设计选项与 `pad_cli.py prepare` 中支持设定 `optimize_rounds`（默认 `1`，范围 `0~3`）、`target_score`（默认 `85`，范围 `70~98`）、`force_all_rounds`（默认 `false`）及 `allow_repair_regen`（默认 `true`）。
- **防自夸与防退化保优**：裁判辅助图（`previews/<sha12>/proofs/contact-sheet.png` 与 `low-contrast-proof.png`）放在 `proofs/` 子目录，不混入对外 `delivery.zip`；`scripts/quality_rounds.py` 强制 5 维总分 `<100` 必须附具体扣分位置，命中 P0 否决封顶 `≤59`，并在退化或超轮次时自动回滚锁定历史最高分轮次（Best-So-Far）；用户可随时通过网页灯箱或 `POST /api/select-version` 切回任意历史版本采用。
- **定向圈选修订与未选页保护**：网页审稿灯箱「⬚ 圈选修改本页」与 `pad_cli.py prepare --stage revision --region` 自动生成带红框坐标的 `annotated-pXX.png`，支持区分 `overlay_native` / `edit_image` / `replace_bg` / `restructure` 四级操作，渲染后自动执行未选页像素核验（`MAE ≤ 1.8`）并要求 `visual-review.json` 填写对应用户原话的 `change_verification`。
