---
name: ppt-art-director
description: >
  DeepSeek Harness（DSH）版平面美术重设计技能：接入本地统一双格式（PPTX/HTML）美术工作台，调用随包内置 PPT Master 对已有 PPTX 或多源文档初稿做视觉升维、多字体编排与 PowerPoint 原生分层动画导出，并经宿主机 PowerPoint 实渲染与质量门禁核验后交付。
---

# PPT Art Director（DeepSeek Harness 版）

PPT Master 做 PPT，本技能做平面美术。先读完整初稿与实际页面，再设计。保留原文事实与信息关系，输出新工程/新版本，不修改 `ppt-master` 安装文件。

## 使用前先读完整规范

从本节顺序读到文件末行的「PPT Art Director 规范结束」，再决定命令和参数。Windows PowerShell 中执行 Python 脚本请加 `-X utf8`。

## DeepSeek Harness 宿主能力边界（实事求是，禁止编造）

1. **视觉看图（Vision）**：
   - 若当前 DSH 会话接有多模态视觉模型或视觉插件（如 `dsh-multimodal` / `modlens`），**必须真实查看**每一张原稿图、参考图、宿主机 PowerPoint 渲染 PNG（`preview_paths`）、`contact-sheet.png` 与 `low-contrast-proof.png` 后再写 `visual-review.json`。
   - 若当前 DSH 会话为**纯文本模型且无视觉插件**：**严禁伪造“已看图通过”的观察记录**！执行完 `submit-output` 拿到渲染图路径与 `http://127.0.0.1:8765/#projects` 链接后，必须向用户如实汇报渲染结果路径，请用户在浏览器工作台肉眼确认并给出具体修改意见或书面确认，再继续下一步。
2. **生图与视觉素材（Image）**：
   - 优先级：**① 若当前 DSH 已安装生图插件（如 `generate_image` / `dsh-image-gen`）** → 直接调用工具出图并落盘本地；**② 若已配置外部生图 API Key** → 调用 `ppt-master/scripts/image_gen.py`（Path A）出图；**③ 若两者均未配置** → 优先采用高水准纯矢量几何、SVG 构图、信息图表与用户自带图片素材完成设计，如实告知用户未启用 AI 生图，严禁伪造图片或引用失效外链。
3. **本机依赖路径**：
   - 共享工作台根目录登记在同目录 `workbench.json` 的 `root` 字段中；**严禁复制或克隆工作台仓库到临时目录**。
   - `ppt-master` 位于相邻技能目录 `../ppt-master`（即 `~/.dsh/skills/ppt-master`）或工作台内 `vendor/ppt-master`。执行前先运行 `python -X utf8 "<PM>/scripts/attribution_guard.py"`，失败立即停止。

---

## 入口一：统一美术工作台交接（`http://127.0.0.1:8765/#new` · `studio-projects`）

当用户从统一工作台「新建项目」复制来 `studio-projects/w-*/work/task.md` 时，先读同目录 `brief.json` 确认 `output_format`：
- 若 `output_format == "html"`：改按 `deck-art-director` 技能规范执行，不走 PPTX 链路；
- 若 `output_format == "pptx"`：直接用 `ppt-master` 在当前 `work/` 目录写出可编辑 `draft.pptx`（保留全部原文事实与结构，不改 `record.json`，不递归启动工作台），完成后提醒用户回工作台「我的项目」点击 **「检查并接收」**，再点 **「进入 PPTX 重设计」** 转入下方的经典重设计闭环。

## 入口二：PPTX 美术重设计标准流水线（`pad_cli.py` 直驱）

将 `$SkillDir` 设为本 `SKILL.md` 所在目录，所有工作台交互通过 `scripts/pad_cli.py` 完成：

1. **查看风格与导入原稿**：
   ```powershell
   python -X utf8 "$SkillDir\scripts\pad_cli.py" styles
   python -X utf8 "$SkillDir\scripts\pad_cli.py" import "<PPTX 绝对路径>" --style <style_id> --strategy native
   ```
2. **创建封面任务包（不拉起外部后台进程）**：
   ```powershell
   python -X utf8 "$SkillDir\scripts\pad_cli.py" prepare <project_id> --stage cover --style <style_id> --mode manual --count <1|3> --notes "<用户需求>" --host dsh
   ```
   读取 `task_path`、`style_snapshot` 与 `font_catalog`。按上述生图优先级制作 16:9 封面 PNG（或使用用户提供的封面素材 / 高水准 SVG 渲染封面图），登记回工作台并让用户确认（不得未经授权代选封面）：
   ```powershell
   python -X utf8 "$SkillDir\scripts\pad_cli.py" register-cover <project_id> "<封面 PNG 路径>" --provenance "<实际制作来源说明>" --host dsh --engine dsh-host
   ```
3. **确认封面并领取整套任务包**：
   ```powershell
   python -X utf8 "$SkillDir\scripts\pad_cli.py" select-cover <project_id> --cover <cover_id|first> --no-run --host dsh
   ```
4. **多字体编排 + `ppt-master` 组稿 + 默认 `native` 原生文字动画导出**：
   - 按 [references/art-direction.md](references/art-direction.md)、[references/font-library.md](references/font-library.md) 与 [references/integration.md](references/integration.md) 选定已安装的展示体/副标题体/正文体/英文数字体，并在 `art-direction.json` 中记录字表。
   - SVG 须按阅读动线切分独立顶层 `<g id>`；除非用户显式要求 `--strategy static`，默认策略为 `native`，终检通过后必须运行 `animation_config.py list-groups` → 编写 `animations.json` → `animation_config.py validate` → `svg_to_pptx.py --quick-generate --no-notes` 导出（0 动画稿会被门禁拦截）。
5. **提交 PPTX 走宿主机统一质量门禁（字体修复 + 原生动画校验 + PowerPoint 实渲染）**：
   ```powershell
   python -X utf8 "$SkillDir\scripts\pad_cli.py" submit-output <project_id> "<导出 PPTX 路径>" --host dsh --engine dsh-host
   ```
   后端自动完成 `+mj/+mn` 主题占位还原、Windows GDI 真名与 `<a:ea>` 修复、`native` 策略 `<p:timing>` 硬校验、宿主机 PowerPoint 实渲染，并产出 `contact-sheet.png` 与 `low-contrast-proof.png`。
6. **视觉复核结单与交付打包**：
   - 有视觉能力时实看全部渲染图，纯文本模型须经用户审阅确认后再写入 `visual-review.json`（绑定最终 `output_sha256` 与每页 `render_sha256`），执行：
   ```powershell
   python -X utf8 "$SkillDir\scripts\pad_cli.py" submit-review <project_id> --review-file "<visual-review.json>" --host dsh --engine dsh-host
   python -X utf8 "$SkillDir\scripts\pad_cli.py" deliver <project_id> --copy-to "<导出目录>"
   ```
   - 审稿灯箱内支持 **「编辑本页」** 单页可视化改字/调位置、**「⬚ 圈选修改本页」** 定向修订与历史版本切换。

## 核心美术与信息底线

- 保留全部原文事实、数据、术语与逻辑关系；可以重排构图、标题表达和层级，不可编造或遗漏事实。
- 避免连续页机械重复与白底死板卡片堆砌；正文与数据图表保持原生可编辑矢量，不谎称图片内文字可编辑。
- 必需工具缺失、图像生成失败或无视觉能力时，直接说明阻塞项，绝不静默降级或伪造复核证据。

PPT Art Director 规范结束
