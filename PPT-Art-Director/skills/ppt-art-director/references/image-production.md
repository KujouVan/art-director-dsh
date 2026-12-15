# 封面、三背景与独立素材

本文件只负责美术意图与交接；实际调用遵循当前宿主版 references/integration.md 与 PPT Master 当前图片接口（host-native 原生生图）。主流程使用宿主内置 Image 能力，不把 Anima tag、ComfyUI 视频参数或 API 凭据要求引入普通平面生图。

## 封面方案

快速模式生成一张；候选模式分别生成约三张可单独选择的方案，不把三案拼在一张图片里。候选应围绕相同主题和事实，改变真正有意义的设计变量，例如形象切入、主次比例、媒介或构图，不只是换颜色。用户已指定的品牌/角色/产品身份在全部候选中保持。

封面视觉方案可包含参考性标题排版，最终按 Native / Raster / Hybrid 策略实现，正文和数据优先保留可编辑性。若选图阶段用户需要判断图文关系，用真实标题做原生预览覆盖，或明确生成图上的字仅是视觉参考；不要让用户只看无字背景却声称整张封面已经定稿。

显示候选并以短语说明差异。用户选“第二张”“用第一张构图配第三张色调”时，解析为具体资产及其作用，必要时先做组合后的封面。未选择前不要生成全套背景和页面；已有选定方案则继续，不重复问。

## 参考图职责

每次调用明确哪些图片提供风格，哪些提供不能改变的身份，哪张是编辑对象。风格参考不能覆盖产品比例或角色身份；身份参考不要求复制背景和镜头。

使用工具支持的实际参考字段传图，不仅在 prompt 中写文件名。先查看本地参考；生成后核实文件真实存在，再复制到工程。每次只针对已观察到的偏差修正，保留已经成立的其他设计。

## 三种基础视觉变体

选定封面后建立 A 主视觉、B 内容阅读、C 变化展示。角色共享色彩和形态语言，构图按页面调整。可用原生纯色、渐变、几何、纹理图、插画或混合；无需各生成一张大图，允许更多独立背景素材。已选封面无需为了凑数量被重做。

可编辑性按实际使用价值判断。复杂画面可以保留图片，适当页面可整页栅格化；必须如实记录策略、内容保留情况，并检查真实 PPTX 的清晰度。工具故障不能成为未说明的降级理由。

## 先画满，再压暗

使用 Image 时，封面和 A、C 背景先生成满版、构图完整、细节有主次的图，再按实际排版用图像编辑压暗或提亮文字区，减少局部细节，必要时略微柔化。B 同样先建立完整底材，降低细节密度，保留阅读所需对比。编辑后核对底材连续、主体清晰和原生文字可读性。

### 选择纯色留白或贯通底图

完整纯色底可以支撑有意的对比构图。左侧排文字、右侧集中表现时，使用原生纯色铺底，点线或主视觉需要复杂组合时可用 Image 生成局部素材。纯色留白由对侧的图形层次、文字位置和阅读方向支撑，按页面的节奏决定。

正文要用 Image 制作层次底图时，先标出标题、正文、段间和语义图的区域，再在提示词中描述一个贯穿这些区域的大形及其走势。色面、淡笔刷的主干、云气和纸纹可以从主体进入文字区。接近笔画时适当减饱和、收软硬边，保留足够明度层次看得出同一形体。高反差刻度和锐利网点放在画边、形体交叠处或实际段间空隙。细线压字时先移动或减弱该处细节，避免整块刷成同色。

把原生文字和图叠上去看整页。若画面仍可按一条明显边界切成文字区和图区，优先重新安排形体走势。相邻页也出现相同的分区时，按内容改画面重心，例如让因果图横贯页面，文字跟随对应节点。科学图的箭头、刻度和颜色须有明确含义，装饰纹理避开会被读成数据标记的位置。

## 四层提示词

每张素材单独写提示词，按用途交代镜头、构图和层次。校样、档案、练习册等局部图各写各的。

1. 远景／底子写材质与大明暗。透明素材写清画布和主体自身的底层材质。
2. 中景／主体写 2–3 个主物件或形体及其位置、叠压或遮挡关系。
3. 前景／点缀写 3–5 个与内容有关的小物件或形体，聚在需要引导视线的位置。
4. 微细节从风格包 signature_motifs 选取，说明细节落点。

交代光线方向与软硬、镜头角度与景深，明确大、中、小三个尺度。书写文字区时使用 calm low-contrast zone，并列出实有内容，如同材质纹理、淡栏线、约 6% 的淡字形或数字轮廓、细小套准标记。仅在设计选择底图穿过文字区时，在提示词里明确需要继续可见的材质。设计选择纯色时可以把文字区保留为真正的纯色。图像反向约束按需收敛到 no readable text, logos or watermarks，其余改写为所需画面。

封面示例（完整底图生成后，编辑左侧文字区）：

> Full-bleed 16:9 proofreading editorial still life on warm ivory uncoated stock. Soft raking light from upper left, 45° overhead, moderate depth of field across the proof edges. Two proof sheets overlap a dark olive printed block; a translucent tracing sheet crosses the top proof. Place a red pencil, brass clip, perforated paper strip and tape tab along the near edge. Add faint registration arcs, staple holes and dry ink edges. Read the scene at three scales: broad paper planes, medium tools, fine print marks. After the first pass, edit the left 45% into a calm low-contrast zone with continuous paper fibers, faint ruled columns and tiny registration crosses confined to the outermost 4% of the corners. No readable text, logos or watermarks.

透明局部素材示例：

> Isolated proofreading vignette on a transparent canvas, with full silhouette and a narrow safety margin. Warm ivory paper backing with a soft shadow between the sheets; an angled proof overlaps a folded tracing sheet. Cluster a red pencil, clip and torn ticket tab at the lower edge. Place dry red correction marks and tiny staple holes on the proof. Soft side light from upper left, 45° close-up, moderate depth of field with the print marks in focus. Large sheet silhouette, medium overlaps, fine print marks. No readable text, logos or watermarks.

## 风格化破型主标（Stylized Frame-Breaking Caption）

当原稿文案已定稿时，封面主标题、章节页大标题与核心展示页的 **≤ 8 字短主标或短英文词组（Caption）** 不必强行退化成扁平原生文本框，可主动用 Image 制作风格化破型艺术字：

1. **两种落位方式**：
   - **主视觉融合式（封面 / 章节过渡页）**：在生图或二次编辑阶段，直接把精准指定文字融进画面中景，让文字跨越色带边界或被前景主体/拱券/等轴物件局部遮挡，做出上虚下实、半调消融、干箔缺墨或喷漆颗粒等原生字体无法实现的平面效果。
   - **独立透明 PNG 艺术字贴片（重点展示 / 正文页主标）**：生成带真实 Alpha 透明底的独立风格化艺术字图块（命名 `PAD_CAPTION_...`）叠加在页首或侧轴，同时把完整标题文字写入该页备注（Speaker Notes），万一后续需改字，删除该图块即可直接补打原生文字，不毁坏整页背景。
2. **硬性边界与逐字验字**：
   - 仅限 **≤ 8 个汉字或短英文展示词**；严禁对超过 15 字的段落、要点列表、精确数字表格使用 Image 渲染文字。
   - 生成与实渲染复核阶段必须把艺术字区域**放大逐字检查笔画**（核对多笔、少笔、偏旁畸形、缺字或错词），只要存在一处错字立即重绘或回退原生中文字体。

## 破型残印、异形素材与套准十字

用 Image 生成满版底图时，在明确的页边或分区交界融入超尺度字形、编号或符号残影。提示词写清材质与叠压：同一张底纸的纤维穿过墨层，上半部点蚀、掉墨或柔化到几乎消失，下半部保留较清楚的笔画和干墨边，局部越出版口。编辑已有底图时用原图和实际参考图，锁住主体与光线，集中调整残影范围和上浅下深的差值。需要独立叠图时导出带真实 Alpha 的异形素材，使用撕裂边、裁口、交叠轮廓或软消融边。把图放回页面确认边缘没有四方硬边，且颜色与底材一致。

静区中的套准十字只落在四角最外缘 4% 内。以画幅宽、高分别量取，整个十字应位于角部范围内。版心分栏线、正文基线与图表轴附近留空，避免十字看起来像正文分割线或数据标记。实渲染确认残影正常观看可辨、正文仍清楚。

## 文件与状态交接

沿用 PPT Master `images/image_prompts.json` 的必需字段。保存实际 prompt、用途、尺寸、真实参考来源与状态；候选/参考可放独立准备目录，只有被页面引用的最终素材进入使用清单。生成完成不等于已安装到工程：文件复制并验证后才写 `Generated`。

视觉变体关系放 `images/art_backgrounds.json`，使用 variants 字段，每种角色声明 kind（native/raster/hybrid）、assets 列表、description。纯原生角色允许空 assets。衍生图指回 A/B/C；同名替换必须更新受影响页面的检查结果。已存在文件优先使用新的版本名，避免误覆盖别的页正在使用的素材。

按当前工具的限定重试；持续失败时保留具体错误与未完成项，不假造图片，不自动改成满页截图或取消用户指定的图像。用户不需要看到后台清单字段或每一次技术步骤。
