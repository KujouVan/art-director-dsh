# Deck Art Director（Antigravity Plugin 版）

本插件是 `Deck Art Director`（V4.2）的 **Antigravity（Gemini）专属正式插件版**，连接本机唯一主仓库 `D:\Agent公共项目\Deck-Art-Director`，并只读复用 `D:\Agent公共项目\PPT-Art-Director` 的平面美术风格与 228 款本地字体库。

## 核心特点

- **统一共享工作台接入（`http://127.0.0.1:8765/#new`）**：可直接在 `PPT-Art-Director` 启动的统一工作台选择生成 **HTML（`.zip`）**，支持本机快速排版或复制到 Antigravity 聊天完成 `concept`（方案 + Nano Banana 封面）与 `author`（整稿 + Edge 验收 + `review.json`）双阶段交接，一键放映与下载离线包；同时只读发现主仓库 `decks/` 下的既有演示工程。
- **Antigravity 原生协作链路**：看图复核走 `read_file`，定制主视觉与配图直接调用 Antigravity 内置 `image-generator`（Nano Banana）并落盘到演示目录 `assets/images/`，双击 `index.html` 完全离线可播。
- **成熟开源底座 + GSAP 动效运行时**：复用帆页 Anchor Deck 可视化编辑器（按 `E` 改字/改色/拖拽/导出 PDF & PNG）、GSAP v3.15.1、动效面板（按 `M` 60fps 时间尺/文字预设/帧批注交接）以及 V4.2 页间转场与跨页 `data-morph`。
- **参考学习与无头实渲染门禁**：支持图片/视频/GIF/本地 HTML 与显式 MotionHarness 模板参考采样（`style_ref.py`）、本机无头 Edge 逐页与分段/转场像素回拖验收（`verify_deck.py`）以及显式收藏已验证动效风格（`motion_library.py`）。

## 升级、体检与卸载

在主仓库 `D:\Agent公共项目\Deck-Art-Director` 执行：

```powershell
# 同时安装或升级 Codex Skill 版与 Antigravity Plugin 版
python -X utf8 scripts/install_skill.py upgrade --target all

# 仅升级 Antigravity Plugin 版（自动清理旧散装 ~/.gemini/config/skills/deck-art-director）
python -X utf8 scripts/install_skill.py upgrade --target antigravity

# 运行双端同步、plugin.json 合规与环境依赖体检
python -X utf8 scripts/install_skill.py doctor --target all

# 仅卸载插件壳（不删除主仓库中的演示工程、动效库与运行时）
python -X utf8 scripts/install_skill.py uninstall --target antigravity
```
