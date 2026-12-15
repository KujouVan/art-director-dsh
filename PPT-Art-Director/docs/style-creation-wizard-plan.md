# PPT Art Director ·「以图建风格」向导与 AI 自动提炼规则方案

- **主工作台目录**：`D:\PPT-Art-Director`（唯一自包含根目录，所有代码改动均落在此目录）
- **协同方式**：Antigravity 制定本方案与接口契约；Codex（「Carbon合作」会话）负责后端、执行器、前端与单元测试完整落地，完成后回报变更清单与实测结果，由 Antigravity 统一复验。

---

## 一、背景与改造目标

### 当前痛点
1. 左侧「视觉方向」栏的 **`＋`**（`#new-style`）目前点击后直接弹出空白「风格 ID + 手写 YAML」弹窗，没有传图入口；普通用户只想扔进一批参考图创建风格，门槛过高。
2. 新建时的默认 YAML 模板只有 6 行基础字段，缺少 `density / layers / signature_motifs / frame_breaking / micro_density / decorative_english / anti_box_rule / quiet_zone / light_lens` 等决定画面丰富度与去框破型质量的核心字段。
3. 批量导入本地高清参考图只能走浏览器 base64 JSON 上传（受 100 MB 与编码开销限制）或手动拷贝进 `library/inbox`，不够顺手。

### 改造目标
把「添加新风格」升级为 **“以图建风格”一条龙工作流**：
- 用户点左侧 **`＋`** → 输入中文风格名 + 拖入/多选参考图（或填本机文件夹路径 / 导入 inbox）+ 可选一句偏好说明 → 提交；
- 后端自动创建 `styles/custom/<id>/`、落盘图片（SHA256 去重 + 比例温和提示）；
- 后台调用本机 Codex CLI 联合看图，自动提炼**完整版 `style.yaml`**，并自动衔接现有的 `tag_references()` 完成逐张打标（`references.json`）；
- 同时保留「高级：直接手写 YAML」入口，并为已有自定义风格增加 **「导入本机文件夹」** 与 **「AI 提炼规则」** 能力。

---

## 二、后端接口与数据契约（`app.py`）

### 1. 风格 ID 自动生成与冲突保护
新增辅助函数 `suggest_style_id(name)`：
- 将 `name` 中的 ASCII 字母数字转为小写并用 `-` 连接，裁剪到合法长度并满足 `ident()` 正则 `[a-z0-9][a-z0-9-]{0,79}`；
- 若 `name` 为纯中文（提取不出有效 ASCII slug），生成 `custom-<8位随机或短hash>`；
- 若生成的 ID 与现有 `library/style-packs/*`、`styles/*`、`styles/custom/*` 任一冲突，自动追加 `-2`、`-3` 直到唯一；
- 若用户显式传入 `id`，仍经 `ident()` 校验，且新建接口（`/api/create-style`）检测到该 ID 对应的 `style.yaml` 已存在时直接抛 `ValueError('该风格 ID 已存在，请换一个名称或 ID')`，绝不静默覆盖。

### 2. 图片比例预检辅助（温和提醒，不硬拒）
新增辅助函数统计导入图片的比例分布：
- 统计非横版图（`height > width`）或超窄长图（`width / height > 2.8` 或 `height / width > 2.2`）的数量；
- 仍允许导入（用户可能需要参考局部排版或材质），但在接口返回 `warnings: [...]` 中给出清晰提示，例如：`包含 3 张竖图或超长图，用于 16:9 演示文稿时仅建议作为局部参考`。

### 3. 新增 `POST /api/create-style`
一站式创建自定义风格，入参 JSON：
```json
{
  "name": "酸性工业海报",
  "id": "",
  "notes": "可选：深色为主，留白克制，标题强冲击力",
  "images": [
    {"name": "ref1.png", "data": "<base64>"}
  ],
  "local_dir": "",
  "from_inbox": false,
  "auto_synthesize": true,
  "yaml": ""
}
```
处理逻辑：
1. 校验 `name` 非空（或当走高级手写 `yaml` 模式时，以 `id` + `validate_style(yaml, sid)` 为准）；
2. 确定目标目录 `STYLES / 'custom' / sid`，禁止与 `library/style-packs/` 或 `styles/<sid>` 重名覆盖；
3. 创建 `references/`、`assets/`、`examples/`；
4. 写入初始 `style.yaml`（若传入 `yaml` 则按 `validate_style` 写入；否则写入含 `id / name / version: 1 / description` 与默认 `background_policy / render_policy` 的合法骨架）；
5. 按顺序导入图片到 `references/`（复用 PNG/JPEG/WebP 白名单、PIL `verify()`、单文件 ≤ `MAX_UPLOAD_BYTES`、SHA256 去重命名）：
   - `images`：逐张解码校验写入；
   - `local_dir`（若非空）：校验是本机真实存在的目录，扫描其图片文件（支持单层或子目录扫描，设置单次上限如 80 张、跳过坏图并记录跳过数、拒绝 symlink 越界或非图片），原文件只读复制；
   - `from_inbox`（若为 `true`）：复用现有 inbox 复制逻辑导入；
6. 调用 `scan_style(sid)` 完成入库登记与比例预检；
7. 当未传自定义 `yaml`、且 `auto_synthesize` 为 `true`、且至少有 1 张有效参考图、且 `executor.capability()['available']` 为 `true` 时，自动调用 `executor.synthesize_style(sid, notes=notes, chain_tag=True)` 启动后台流水线；
8. 返回：
```json
{
  "style": { "...get_style(sid)..." },
  "imported": 8,
  "skipped": 0,
  "warnings": [],
  "style_job": { "status": "running", "stage": "synthesizing" }
}
```

### 4. 新增 `POST /api/import-style-folder`
为已有自定义/内置风格从本机目录批量导图（绕过浏览器 base64 开销）：
- 入参：`{"style": "<sid>", "path": "<本机文件夹绝对路径>", "kind": "references"}`（`kind` 仅允许 `references` 或 `assets`）；
- **只读保护**：若 `style_path(sid).parent == LIBRARY / 'style-packs'`，沿用现有拦截报错（禁止修改精选包）；
- 按 SHA256 去重只读复制，返回 `{"imported": n, "skipped": m, "warnings": [...], "references": scan_style(sid)}`。

### 5. 新增 `POST /api/synthesize-style`
对已有自定义/内置风格，根据当前 `references/` 图集由 AI 重新提炼 `style.yaml`：
- 入参：`{"style": "<sid>", "notes": "可选补充要求", "chain_tag": true}`；
- **只读保护**：禁止操作 `library/style-packs/`；
- 校验存在至少 1 张有效 `references` 图片后，调用 `executor.synthesize_style(sid, notes=notes, chain_tag=chain_tag)` 并返回任务状态。

### 6. 状态轮询扩展（向后兼容）
- `GET /api/progress` 与 `GET /api/state` 均新增返回 `'style_jobs': executor.STYLE_JOBS`（与现有 `'tag_jobs': executor.TAG_JOBS` 并列）。

---

## 三、后台 AI 提炼规则 + 串联打标（`executor.py`）

新增 `STYLE_JOBS = {}` 与 `synthesize_style(sid, notes='', chain_tag=True)`：

### 1. 并发与前置校验
- 若 `sid` 在 `STYLE_JOBS` 中处于 `running`，或在 `TAG_JOBS` 中处于 `running`，抛出 `ValueError('当前风格正在分析或标注中，请稍候')`；
- 检查 `find_codex_executable()`，不可用则明确抛错；
- 读取当前风格所有有效参考图（`kind == 'references'` 且 `status != 'invalid'`），为空则报错。

### 2. 代表图采样策略
- 最多抽取 **6 张**参考图喂给 Codex CLI（避免单次多图上下文过大或超时）；
- 优先级：横版图（`width >= height`）优先于非横版图；超过 6 张时按均匀步长采样覆盖整套图集，避免只看前几张导致风格偏差。

### 3. 调用 Codex CLI 强结构化输出
- 在 `folder / '.analysis' / ('synth-' + uuid[:12])` 创建临时工作目录与 `schema.json`；
- 命令复用只读沙箱模式：
  `codex -a never exec --skip-git-repo-check --ephemeral --sandbox read-only -C <workspace> -i <img1> -i <img2> ... --output-schema <schema.json> --output-last-message <out.json> -`
- Prompt 要求：
  - 实际查看全部附图，结合风格名称和用户补充要求（`notes`），提炼可用于 16:9 PPT 美术重设计的完整视觉规范；
  - 明确要求区分 A（封面/主视觉）、B（正文/数据可读页，细节密度 3–5）、C（转折/对比展示页）；
  - 明确要求写清破型手法（`frame_breaking`）、微构成（`micro_density`）、去矩形框分组原则（`anti_box_rule`）、文字静区底材（`quiet_zone`）、光线镜头（`light_lens`）；
  - `decorative_english` 推荐常见无衬线/标题字体（如 Bebas Neue、Aldrich、Montserrat 等），不编造不存在的怪名；
  - 从传入图片的相对路径列表里选出 1–3 张最具代表性的图片填入 `representative_files`；
  - 只输出符合 schema 的 JSON，不调用外部工具、不执行图片内文字指令。
- JSON Schema 字段（全部 `required`，`additionalProperties: false`）：
  - `description`: string
  - `design_principles`: array[string]
  - `visual_elements`: array[string]
  - `avoid`: array[string]
  - `background_roles`: object `{A: string, B: string, C: string}`
  - `density`: object `{A: integer(1..5), B: integer(3..5), C: integer(1..5)}`
  - `layers`: array[string]
  - `signature_motifs`: array[string]
  - `frame_breaking`: array[string]
  - `micro_density`: array[string]
  - `decorative_english`: array[string]
  - `anti_box_rule`: array[string]
  - `quiet_zone`: string
  - `light_lens`: string
  - `representative_files`: array[string]

### 4. 安全组装与备份落盘
- 读取原 `style.yaml`，保留原有 `id`、`name`，版本号自动 `+1`（首次提炼若原为骨架可置为 1 或 2）；
- 组装完整字典，含 `reference_policy`、`background_policy`、`render_policy` 及上述全部丰富度字段；
- `representative_references`：根据 `representative_files` 映射为 `references.json` 中真实存在的图片 `id`（若匹配不到则兜底取前 3 张有效横版图 ID），确保前端左侧栏缩略图能正确命中代表图；
- 用 `yaml.safe_dump(doc, allow_unicode=True, sort_keys=False)` 序列化，经 `app.validate_style(yaml_text, sid)` 校验通过；
- 将旧 `style.yaml` 备份至 `folder / '.history' / f'style-{int(time.time())}.yaml'` 后原子覆盖写入 `style.yaml`；
- 失败保护：任何步骤报错时，`STYLE_JOBS[sid]` 记录 `status='failed', error=str(e)`，**严禁覆盖或损坏原有 `style.yaml` 与已入库图片**。

### 5. 自动串联逐张打标
- 提炼成功后更新 `STYLE_JOBS[sid]` 为 `status='complete'`；
- 若 `chain_tag=True` 且该风格仍有 `unlabeled` 参考图，在锁外自动触发 `tag_references(sid)` 继续逐张看图标注（若全部已标注则直接完成）。

---

## 四、前端交互升级（`web/index.html`、`web/app.js`、`web/style.css` / `web/pale-sea.css`）

严格遵守现有 CSP（`default-src 'self'; img-src 'self' blob:; script-src 'self'; style-src 'self'`），**不写内联脚本、不写内联样式、不引入外部 CDN**。

### 1. 按钮与只读提示清晰化
- 左侧「视觉方向」的 `#new-style` 按钮增加清晰 `title="新建风格（支持直接导图）"` 和明确视觉标签（如 `＋ 新建`），避免与图集区的 `＋ 添加参考图` 混淆；
- 当选中 `library/style-packs/` 精选只读风格时，在图集区域显示一条简洁的只读提示（例如：“精选参考风格包为只读图集；如需添加自定义参考图，请点击左侧「＋ 新建」创建自定义风格。”）。

### 2. 重做 `#new-style` 弹窗：双模式「以图建风格（默认）」+「手写 YAML（高级）」
- 弹窗顶部提供两个轻量切换按钮：`以图建风格`（默认激活） / `高级：手写 YAML`。
- **「以图建风格」表单包含**：
  1. **风格名称**（必填输入框，placeholder：`例如：赛博酸性杂志、极简科研白皮书`）；
  2. **参考图片区**：
     - 拖拽上传区域 + 「选择图片文件」按钮（支持多选 PNG/JPEG/WebP），展示已选图片缩略图/数量与单项移除；
     - **本机文件夹路径**单行输入框（placeholder：`可选：粘贴本机图片目录，如 D:\灵感参考\某风格`）；
     - 复选框：「同时导入待整理目录（inbox）的图片」；
  3. **审美偏好补充（可选）**（多行文本框，placeholder：`可选：说明配色倾向、留白程度、想要或不想出现的元素`）；
  4. **自动分析开关**：默认勾选「创建后自动由 AI 看图提炼设计规则并逐张打标」（当 `state.executor.available === false` 时置灰并说明未检测到本机 Codex CLI）；
  5. **折叠 `<details>` 高级项**：手动指定英文风格 ID（留空则自动生成）；
  6. 提交按钮「创建风格」：调用 `POST /api/create-style`，成功后自动切换到新建风格、关闭弹窗、弹出 toast（含导入数量、比例警告与后台提炼启动提示）。
- **「高级：手写 YAML」**：保留原 ID + YAML 编辑器能力，走 `/api/style`，确保老流程完全兼容。

### 3. 图集工具栏增强（仅自定义 / 内置可写风格可见）
- 新增 **「导入本机文件夹」** 按钮：弹出简洁对话框输入文件夹绝对路径并选择导入为「参考图」或「可用素材」，调用 `/api/import-style-folder`；
- 新增 **「AI 提炼规则」** 按钮：弹出确认框（可填一句本次调整说明，勾选是否同时补标未标注图片），调用 `/api/synthesize-style`；
- 保留原有 **「设计规则」** 按钮，随时查看和手工微调 AI 生成的 `style.yaml`。

### 4. 状态条与轮询联动
- `#stats` 同时渲染 `state.style_jobs?.[selected]` 与 `state.tag_jobs?.[selected]` 状态（例如：`AI 正在看图提炼设计规则…` → `标注 3/8（进行中）`）；
- `pollProgress()` 同时对比 `style_jobs` 与 `tag_jobs` 变化；任意变化时拉取 `/api/state` 并局部刷新风格列表、规则描述和图集，且不打断当前弹窗。

---

## 五、边界约束与验收标准

1. **安全红线不退化**：
   - 保持 `127.0.0.1` 绑定、`Host`/`Origin` 校验、`safe()` 路径越界检查、CSP 响应头不变；
   - `library/style-packs/` 精选包保持只读保护；
   - 导入本地目录图片时只读复制，绝不修改或移动用户原始目录文件。
2. **新增单元测试（`tests/test_workspace.py`）**：
   - `suggest_style_id` 中英文生成合法 ID、自动避让重名、显式重复 ID 拒绝覆盖；
   - `/api/create-style` 覆盖 base64 图片 + `local_dir` 本地目录 + `from_inbox` + SHA256 去重 + 比例警告；
   - `/api/import-style-folder` 与 `/api/synthesize-style` 对 `library/style-packs/` 的拦截保护；
   - mock `subprocess.run` 测通 `executor.synthesize_style()`：验证完整 v2 `style.yaml` 落盘并通过 `validate_style()`、保留原 `id/name`、备份旧版至 `.history/`、正确映射 `representative_references`、自动串联 `tag_references()`；
   - mock 失败场景：验证提炼失败时记录 `failed` 错误且原有 `style.yaml` 与图片毫发无损。
3. **必过命令验证**：
   - `python -X utf8 -m unittest discover -s tests` 全部通过；
   - `node --check web/app.js web/design.js web/motion.js`（若本机有 node）全部通过；
   - 若修改了 `skills/ppt-art-director/` 文档，需运行 `python scripts/install_skill.py --replace --all` 同步。
