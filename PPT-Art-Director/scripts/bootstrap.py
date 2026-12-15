"""Create editable initial design knowledge, never bundled game imagery."""
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parents[1]
packs = [
 ('industrial-editorial','明日方舟式工业编辑','以编辑排版组织复杂信息，用大尺度文字、裁切图像和功能性标识建立清晰主次。',
  ['先确定标题、主体图像与正文的尺度关系，再添加辅助线和标识','允许非对称构图，让留白和图像裁切形成张力','编号、标识必须对应真实内容，不编造技术说明','内容页延续字体与形态语言，降低装饰密度'],
  ['大标题与小型索引的尺度对比','局部工业质感','克制的警示色','图文交叠但保证阅读']),
 ('engineering-sci-fi','终末地式工程科幻','以工程信息组织、模块关系和清爽的空间秩序表达内容，强调功能而非满屏科技装饰。',
  ['用网格协调阅读，但根据内容改变区块尺寸和图文比例','连接线、坐标和框架必须解释关系','明亮基底承载正文，强调色用于重点或状态','展示页可扩大主体，数据页减少纹理与装饰'],
  ['工程图式标注','大面积浅色空间','细线与实体块面的对照','低饱和基底与有限强调色']),
 ('constructivism','构成主义','通过文字、几何与图像的尺度、方向和对比组织视觉力量；让构成服务于页面论点。',
  ['为每页选择一个主要方向或重心，避免所有元素争夺注意力','斜向构成可组织节奏，正文仍保持易读','用大小、正负形和疏密建立层级','对比、因果与顺序可以采用新的空间表达，但不能改变信息含义'],
  ['强烈的几何块面','文字参与构图','图像拼贴与裁切','有限色彩与黑白对比'])]
for sid,name,description,principles,elements in packs:
    folder=ROOT/'styles'/sid
    for child in ('references','assets','examples'):
        (folder/child).mkdir(parents=True,exist_ok=True)
    path=folder/'style.yaml'
    if path.exists(): continue
    data=dict(id=sid,name=name,version=1,description=description,design_principles=principles,visual_elements=elements,
              avoid=['每页复制相同构图','为装饰编造小字和数据','牺牲正文可读性','仅凭风格名称套用表面符号'],
              reference_policy=dict(selection='按页型、信息密度和构图需求选少量参考',imitation='理解设计规律，不直接复制',priority='内容与阅读关系'),
              background_policy=dict(variants=3,roles=['primary','content','variation'],mandatory_fullpage=False),
              render_policy=dict(default='hybrid',allow_raster=True,allow_native=True,allow_fullpage_image=True))
    path.write_text(yaml.safe_dump(data,allow_unicode=True,sort_keys=False),encoding='utf-8')
(ROOT/'library/inbox').mkdir(parents=True,exist_ok=True)
