# 本地字体资源与排版美学规范

工作台 `<工作台根目录>/library/fonts/catalog.json`（及任务目录 `font-catalog.json`）已将本地已安装字体通过 `mark_representatives` 折叠冗余相近字重后，提供**两大主用途（`usage_tier`）索引**，每个代表字面另有可多选的 `roles` 与 `traits`：

### 主用途 A：`usage_tier = "ppt_content"`（写 PPT 用字 · 可读信息层）
用于承载实际页面内容、中英文标题、正文与数据说明（对应 `content_font_ids` 代表字池）：
- `hero_title`（**封面大标 / 章节主视觉**）：仅用于 2–10 字中文强冲击主标题，严禁用来排大段正文
- `english_title`（**英文标题**）：用于封面英文标题、章节名与节目字标（如 `Bebas Neue`、`Abril Fatface`、`Aldrich`、`Posterama2001W04-Bold`、`Montserrat` Bold/Black 等）
- `section_subhead`（**内页小标题 / 栏目标签**）：内页标题、分栏抬头、重点卡片锚点
- `body_reading`（**正文阅读 / 数据说明**）：中英文段落正文、要点列表、图表与等宽参数说明（含中文兰亭细黑/古体仿宋，以及英文 `Open Baskerville`、`Montserrat`/`Outfit` Regular、`Ubuntu Mono` 等）
- `quote_editorial`（**中文引文 / 轻叙事批注**）：中文引文块、文化注释与轻手写眉批

### 主用途 B：`usage_tier = "decor_only"`（装饰专用字 · 视觉构成层）
**不承担正文与核心事实阅读**，仅用于破型、堆料、机能微标与氛围点缀（对应 `decor_font_ids` 代表字池）：
- `metric_index`（**大号编号 / 英文机能眉标**）：短编号、像素/镂空科技风标签与局部机能强调（如 `Machine56 DB02`、`SirinStencil`、`VP Pixel` 等）
- `latin_display_decor`（**英文古典副标 / 刊物残印**）：哥特/复古副标、铭文与上虚下实底图残字（如 `Ancient`、`Chomsky`、`Tragicastle` 等）
- `decor_accent`（**破型残字 / 签名与特效**）：极细背景残影（Thin/ExtraLight）、手写英文签名、二次元贴纸或暗黑主题特效短词

## 四步选字与多字体戏剧化编排（拒绝两款保守字打到底）

本地字库拥有 200+ 款风格迥异的中英文实装字体，**严禁全套 PPT 偷懒只用「1 款常规宋体/黑体 + 1 款细黑」包打天下**。在保证正文清爽易读的前提下，同一套作品应主动按 **4～5 层角色矩阵**组合 3～5 款具备视觉反差的库内字体，让字体本身成为平面构成的主角：

| 视觉字层 | 承担对象 | 选字策略（按题材从库内主动选锋芒字） |
| :--- | :--- | :--- |
| **① 魂字 / 情绪大标** | 封面主名、核心招式/章节短词、终幕金句（2～10 字） | 大胆启用手书书法、潮酷重磅或锐利特型字制造第一眼张力（如 `HYShangWeiShouShuW` 尚魏手书、`HYGuoQiangXingShuW` 国强行书、`AaJianHaoTi` 剑豪体、`zihun24hao-zhenhunshoushu` 镇魂手书、`Slidefont-Boom`、`HYWenHei`、`CKTKingkong`） |
| **② 结构标题 / 栏目抬头** | 内页主标题、分栏小标（与魂字形成动静反差） | 高反差衬线、修长宋体或凝练粗黑（如 `Source Han Serif CN`、`HYXiaoSongJiLangTi`、`STZhongsong`、`FZLanTingHeiS-B-GB`、`iekie-Weilaiti`） |
| **③ 引文 / 眉批 / 战术口诀** | 金句批注、文化短注、收束点评 | 轻盈小楷、行楷或书卷仿宋（如 `HYLiZhengEnXiaoKaiW` 萤火虫小楷、`STKaiti`、`MF QingShu (Noncommercial)`、`WenyueType GutiFangsong (Non-Commercial Use)`） |
| **④ 破型装饰英文 / 大编号** | 跨界背景残字、竖排侧标、剧场铭文、巨型 `01/02` 序号 | 放开调动哥特/复古/机能拉丁展示体把字做成图形（如 `Chomsky`、`Ancient`、`Tragicastle`、`Almendra`、`Abril Fatface`、`Open Baskerville 0.0.53`、`Bebas Neue`、`Machine56 DB02`、`SirinStencil`、`Posterama2001W04-Bold`） |
| **⑤ 正文阅读与数据** | 长段说明、要点清单、数值表格 | 严守清爽易读（优先 `FZLanTingHei-L-GBK` 等均衡细黑/常规体），绝不拿花哨特效字排大段正文 |

执行四步核验：
1. 先拆解本套 PPT 的 4～5 个文字角色，结合主题从 `roles` 与 `traits` 中跨类挑选**有明确笔锋反差**的候选（核对 `installed` 与 `render_ok` 均为 true）。单页内允许主标采用“魂字手书 + 衬线/小楷副标 + 超尺度哥特/机能英文残影”的异体碰撞。
2. 对封面主名、核心短标、引文与装饰英文各选 2～4 款，用原句、真实字号比例、真底色和字色运行 `font_library.py specimen` 出同屏试排图并实看对比，防止选字阶段滑回平庸组合。
3. 锁定完整多角色字表（含每层字体 `id`、真实 `family`、字重与用途）写入任务目录 `art-direction.json`，并在 SVG 中为不同角色显式指定对应 `font-family`（不要把全套标题合并成同一个泛用字族）。
4. 导出后经工作台 `submit-output`（内置 `fix_pptx_fonts.py`）自动完成 `+mj/+mn` 主题占位符还原、Windows GDI `nameID=1` 真名纠偏与中英混排 `<a:ea>` 修复，并在 PowerPoint 实渲染中核验每一层字体均真实生效。

在工作台根目录运行：

```powershell
python -X utf8 scripts/font_library.py specimen --text "按下战技，开播" --roles hero_title,section_subhead --bg "#1b1924" --fg "#fff6e8" --size 58 --limit 4 --out specimen.png
```

使用 `--fonts id1,id2` 可按指定顺序比稿，也接受家族或显示名称。`--root` 是全局选项，应放在 `specimen` 子命令之前。

## 一、 字体审美红线（告别死板 PPT 字）

1. **默认禁用平庸办公体做标题**：除非用户点名要求，**严禁拿 `Microsoft YaHei`（微软雅黑）、`DengXian`（等线）或老旧点阵感的 `SimSun`（中易宋体）充当封面与页面主标题**！
2. **中西文字和数字按角色选字**：优先用同家族的字重和比例建立层级；英文或大号数字需要独立的视觉作用时再引入其他字族。以下为风格候选，使用前核对本机目录与实际字重：
   - **复古纸张 / 出版刊物 / 暗调古典 / 学术人文**（`mrfz-paper-editorial`、`mrfz-dark-classical` 等）：
     - 中文主标题：`Source Han Serif CN`（思源宋体 SemiBold，20971 字）、`HYXiaoSongJiLangTi`（汉仪小宋）、`STZhongsong` 或 `WenyueType GutiFangsong (Non-Commercial Use)`（古体仿宋，20941 字）
     - 大号数字 / 英文引文：`Abril Fatface`、`Open Baskerville 0.0.53`、`Almendra` 或 `Georgia`
     - 中文正文：`FZLanTingHei-L-GBK`（兰亭细黑 GBK，20902 字，清爽易读）或 `WenyueType GutiFangsong (Non-Commercial Use)`
   - **明日方舟工业 / 终末地科幻 / 遥测 / 构成主义 / 蓝白斜切**（`mrfz-industrial`、`mrfz-tech-telemetry`、`mrfz-blue-angular`、`endfield-industrial-grid`、`endfield-protocol-telemetry`、`engineering-sci-fi`、`constructivism`）：
     - 中文主标题：`HYWenHei`（汉仪文黑 85W，全字库 20902 字）、`FZLanTingHeiS-HC-GB`（兰亭特黑扁简）、`FZZhengHeiS-B-GB`（方正正粗黑）、`FZLanTingHeiS-B-GB`（兰亭粗黑简）、`iekie-Weilaiti`（义启未来体）、`CKTKingkong` 或 `YouSheBiaoTiHei`
     - 机能编号 / 英文副标：`Bebas Neue`、`Posterama2001W04-Bold`、`Montserrat`（Bold/Black）、`Machine56 DB02`、`Aldrich`
     - 中文正文：`FZLanTingHei-L-GBK`（优先，常规易读，避免误用仅有 Thin 字重的 `Noto Sans SC`）或 `Unbounded Sans`
   - **夏日街头拼贴 / 潮流二次元 / 纪实海报 / 复古唱片 / 浅色编辑**（`mrfz-summer-collage`、`mrfz-retro-poster`、`mrfz-light-editorial`、`endfield-editorial-dossier`）：
     - 中文主标题：`Slidefont-Boom`（潮酷重磅大标）、`FZYiHei-M20S`（方正艺黑）、`baotuxiaobaiti`（包图小白体）、`QTxiaotu`（千图小兔体）、`ElmerFont`（日系豆豆体，12204 字）、`YouSheBiaoTiHei`、`HYWenHei` 或 `Source Han Serif CN`
     - 英文展示与数字：`Coolvetica`、`Bebas Neue`、`Montserrat Black`、`Abril Fatface` 或手写签名体（仅限极短英文装饰词）
     - 中文正文：`FZLanTingHei-L-GBK` 或 `Unbounded Sans`
   - **国风几何与山水 / 霸气戏剧书法**（`mrfz-chinese-landscape`、`mrfz-dark-classical` 书法变体）：
     - 中文主标题：`HYShangWeiShouShuW`（汉仪尚魏手书，9169 字）、`HYGuoQiangXingShuW`（汉仪国强行书）、`AaJianHaoTi`（剑豪体）、`zihun24hao-zhenhunshoushu`、`Source Han Serif CN`、`STKaiti` 或 `FZShuTi`
     - 中文正文：`FZLanTingHei-L-GBK`、`WenyueType GutiFangsong (Non-Commercial Use)` 或 `HYLiZhengEnXiaoKaiW`（萤火虫小楷）

## 二、 缺字检查与交接纪律

1. **逐字检查缺字**：选定字体后，必须运行 `python scripts/font_library.py check <字体id> "实际拟用标题或正文"` 验证 `covered: true`（退出码 `0`）。例如 `YouSheBiaoTiHei` 含 6763 常用汉字，若标题含生僻字报错缺字，立即切换为 `HYWenHei`、`Unbounded Sans` 或 `Noto Serif SC`。
2. **严禁拿纯英文字体排中文**：`cjk_glyphs == 0` 的拉丁展示体仅用于英文单词、缩写、大号序号与数据数字，防止 PowerPoint 自动回退成难看的默认黑体。选字前核对 `font-catalog.json` 实际字重（例如避免误拿只有 Thin/ExtraLight 的字体排高对比正文）。
3. **东亚字槽（`<a:ea>`）、主题占位符（`+mj-ea/+mn-ea`）与 Windows GDI 真名强制修正**：PowerPoint 渲染汉字看的是 XML 中的 `<a:ea typeface="...">` 与 Windows `nameID=1` 真名（例如 `Source Han Serif CN SemiBold`、`HYWenHei-85W`），而非 `<a:latin>` 或 `nameID=16`。SVG 转 Flat PPTX 时标题与正文常被写入 `+mj-ea`/`+mn-ea` 主题占位符而回退为 `Microsoft YaHei`。只要在任务目录保存锁定角色字表的 `art-direction.json`（或在工作台指定 `title_font`/`body_font`），宿主机 `submit-output` 门禁在渲染前会自动调用 `scripts/fix_pptx_fonts.py`，同步还原 `theme1.xml` 与逐页 `<a:latin>/<a:ea>`、纠偏 Windows `nameID=1` 家族名、去掉重字重伪粗体 `b="1"` 并修复中英混排 `<a:ea>`，严格幂等。手动校验可运行 `python -X utf8 scripts/fix_pptx_fonts.py <output.pptx> --art-direction <art-direction.json>`。
4. **交接与记录**：向 PPT Master 的 `text_measure.py calibrate` 传入真实 `family` 与字号，并在项目生产记录中如实保存 `font id`、`family`、`weight`、用途及缺字核验结果。长段正文与数据保持原生可编辑；封面及核心页 ≤8 字风格化破型主标（Caption）可按 [图片制作](image-production.md) 走 Image 艺术字并逐字核验笔画。
