# 本机明日方舟与终末地视觉风格库

工作台：`<工作台根目录>`。

已配置的知识包位于工作台 `library/style-packs/`，入口 `index.json`。原图直接引用 `<用户配置的参考图根目录>`，没有复制到 Skill。

## 使用

1. 用户选定风格后读取该组 `style.yaml`，包括子方向、正文适配、代表图和三种视觉变体策略。
2. 从该组 `references.json` 按当前页的信息关系检索：页型、主次、对比、流程、图文比例等；不要只搜颜色。也可运行工作台的 `scripts/find_style_references.py --style <id> --query "正文 对比" --limit 4`。
3. 查看检索返回的实际横版原图，结合 `notes` 与 `adaptation` 做判断。标注不能替代看图；使用前核对相关区域细节，不假设图中装饰小字已经逐字校对。
4. `supplemental` 仅补充局部信息组织；`material_reference` 仅提供材质、景深或背景关系，不能独自定义该风格。`direct_asset_use: false` 表示未认定为可直接使用的干净素材，不代表禁止用户另行授权使用。
5. 保留内容与信息关系，重新设计位置。图中角色、游戏按钮、数值、标志、二维码及英文小字不自动继承。实际演示文稿内容决定是否采用相关主体。

写 Image 提示词时，按 density 选 A/B/C 的 1–5 档细节密度，B 底线为 3。用 layers 组织四层，从 signature_motifs 挑与内容有关的小母题，用 quiet_zone 描述文字区底材，再用 light_lens 指定光线与镜头。旧风格缺字段时，结合代表图按 [图片制作](image-production.md) 提炼。

四个补充字段对应具体制作决策。`frame_breaking` 指定谁跨哪条边、由谁遮挡，以及残影的强弱方向。`micro_density` 指定点线圈的形态、密度终点与安静区域。`decorative_english` 提供真实词源、落点和推荐字族，使用前核验字体。`anti_box_rule` 提供适合该风格的开放分组方式。选定子方向后再使用这些字段，具体技法见 [页面设计](art-direction.md)，最终以 [实渲染检查](quality-review.md) 验收。

可用 ID：

- `mrfz-industrial`：工业信息与警示色
- `mrfz-light-editorial`：浅色编辑与技术图文
- `mrfz-paper-editorial`：纸张复古与刊物
- `mrfz-summer-collage`：夏日街头与彩色拼贴
- `mrfz-blue-angular`：蓝白斜切与动势
- `mrfz-chinese-landscape`：国风几何与山水
- `mrfz-dark-classical`：暗调古典与剧场
- `mrfz-tech-telemetry`：精密遥测与终端档案
- `mrfz-retro-poster`：摩登复古与唱片海报

- `endfield-industrial-grid`：白灰明黄工业网格，20 张
- `endfield-protocol-telemetry`：暗场协议遥测，22 张
- `endfield-editorial-dossier`：纪实档案与斜向拼版，33 张

终末地参考使用 `E0xxx` 编号，由工作台的 `library/endfield-curated.json` 登记；离线浏览入口为 `library/endfield/图集预览.html`。

同组可能含多个子方向，封面设计前选出与内容匹配的方向。用户确认封面后，用其视觉语言推导 A 主视觉、B 内容、C 变化展示；不要把整组所有配色与装饰混用。

这些 YAML 是本 Skill 的长期美术参考，不是 PPT Master 的设计锁，也不是逐页坐标规格。不要将它们写入 Quick 制作工程作为替代设计计划。该库的逐图标注及检索已建立；它不等于实际 PPTX 的美术效果已验收。
