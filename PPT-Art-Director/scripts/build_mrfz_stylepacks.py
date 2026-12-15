"""Publish authored visual observations and style guidance; never infer tags from filenames."""
from pathlib import Path
import csv, json, html
import yaml
from PIL import Image

BASE=Path(__file__).resolve().parents[1]
SOURCE=Path(__file__).resolve().parents[1]/'library/mrfz'
OUT=BASE/'library/style-packs'
SPECS=[
 ('mrfz-industrial','工业信息与警示色',
  ['中性底与单一警示色形成主次；黄黑、紫黄、蓝粉是可选子方向，不在一页混用全部配色', '用字级差、编号和明确的对齐轴组织信息，标识只对应真实内容', '大字、斜线与箭头可形成视觉重心，但不能遮挡必要标题'],
  ['大编号','直线与折线','高对比色块','窄体或粗体短标题'],
  ['技术说明','产品展示','项目里程碑'],
  ['正文回到水平网格；警示色只落在小节头、数据重点或当前步骤', '流程用原生连线和编号，长图中的每一节按实际语义重组', '给图表保留平静底色，不以装饰刻度冒充数据'],
  ['C0032','C0129','C0140'],
  {'警示标签':['C0012','C0029','C0032','R1598'],'像素几何':['C0127','C0131','C0136','R0730'],'技术档案':['R0104','R1156','R1394']},
  ['满页警示斜纹','伪造参数或英文小字','把卡片按钮和菜单导航复制到PPT']),
 ('mrfz-light-editorial','浅色编辑与技术图文',
  ['白灰留白建立结构，细线负责归组，少量强调色标记重点', '主图与标题可以非对称平衡，正文仍沿可辨识的对齐轴', '装饰大字降低对比或限制在无正文的区域'],
  ['细网格','大字与小索引','局部裁切','浅色底','轻线框'],
  ['产品介绍','研究报告','案例分析'],
  ['信息页先分清概览与详情，按图左文右或上图下文等关系自主重构', '细线只划分真实信息组，不为每个元素加框', '背景细节集中到边缘或图片区；正文区保持清楚的明暗对比'],
  ['C0025','C0089','R0294'],
  {'技术编辑':['C0015','C0080','R0925'],'轻报告':['C0181','C0183','R0294'],'浅色图像展示':['C0085','C0191','R0337']},
  ['灰字过浅','大图遮住必要标题','用细框填满整页']),
 ('mrfz-paper-editorial','纸张复古与刊物',
  ['纸色与栏线表达刊物气质，信息秩序比做旧效果更重要', '衬线或窄体用于短标题，正文选择可读的常规字体', '区分报纸档案、奶油几何和轻旅行子方向，不把它们当成同一套模板'],
  ['纸色','栏线','票据标签','短衬线标题','印刷色块'],
  ['文化叙事','档案介绍','过程记录'],
  ['优先借鉴列表与段落编排，纹理降到不会影响文字的程度', '用编号、图注和引文块改变阅读节奏，而非每页重复纸页拼贴', '密集长图拆为与内容匹配的若干信息组，不照抄海报字密度'],
  ['C0041','R0528','R0679'],
  {'报纸档案':['C0041','R0399','R1396'],'奶油几何':['R0439','R0442','R0450'],'轻旅行刊物':['R0470','R0471','R0477']},
  ['每页烧焦纸边','正文过度花体','为复古感降低对比或缩小字']),
 ('mrfz-summer-collage','夏日街头与彩色拼贴',
  ['先选明亮夏日或暗色漫画子方向，再决定色彩，不把所有鲜艳颜色平均铺开', '用一个主视觉块统领贴纸、涂鸦与小图，次要元素围绕内容组织', '标题可有节奏和裁切；信息正文保持顺畅的阅读方向'],
  ['粗体短标题','贴纸色块','图像裁切','局部涂鸦','明亮配色'],
  ['活动介绍','年轻品牌','作品展示'],
  ['正文页转为白底配一个强调色，保留同款标题或标签语汇即可', '案例集合通过大小和分组表达主次，不按装饰需求增加无关图片', '图表维持清晰的数据编码；涂鸦留在图表之外'],
  ['C0051','C0055','R1876'],
  {'明亮夏日':['C0047','C0051','R1751'],'街头漫画':['C0187','C0194','R0760'],'字群与拼贴':['R1853','R1856','R1864']},
  ['每个角落都放贴纸','旋转整段正文','为了热闹加入无关角色']),
 ('mrfz-blue-angular','蓝白斜切与动势',
  ['蓝白大色面先建立方向，黑色短标题提供重量，点缀色保持少量', '斜切发生在背景与视觉块，正文和数据标签无需跟着倾斜', '体育条带与蓝黑卡牌是两个子方向，选择后保持母题连续'],
  ['蓝白色面','斜向裁切','粗短标题','大数字','方向线'],
  ['成果展示','进度汇报','主题活动'],
  ['正文用白底或深蓝纯色块，保留一条方向线即可延续风格', '对比图以等宽容器保障公平比较；动势不能改变内容权重', '关键数值页允许大留白，解释页恢复水平信息层级'],
  ['C0229','C0264','C0236'],
  {'体育条带':['C0208','C0215','C0227'],'蓝黑卡牌':['C0230','C0241','C0242'],'蓝白编辑':['C0229','C0262','C0265']},
  ['所有段落斜排','每页满幅碎片','把装饰钟面当作数据图表']),
 ('mrfz-chinese-landscape','国风几何与山水',
  ['山水轮廓与圆形或八角形承担围合，中心留白或浅色区域承托信息', '粉青亮色和红绿暗色是情绪变体，不强行在一页同时使用', '书法只用于短标题；正文、数据和图表保持准确可读'],
  ['层叠山形','圆窗框景','八角图形','冷暖对照','边缘景物'],
  ['文化主题','叙事章节','空间与关系概念'],
  ['内容页以浅底为主，把山形放在边缘或底部，避免正文压在复杂景物上', '关系图借鉴节点与分支结构，用原生形状重建真实关系', '同组灰色游戏界面只提供结构参考，不能代替山水风格依据'],
  ['R1170','R1067','R1087'],
  {'粉青山水':['R1042','R1066','R1087'],'圆窗景深':['R1055','R1059','R1096'],'国风几何展示':['R1044','R1515','R1538']},
  ['长段竖排或书法正文','每页同一座建筑','将带游戏文字的截图当干净背景']),
]
TYPES={
 'cover':(['封面','展示'],'整体构图','低至中','让主视觉与短标题形成明确主次；正文页重新安排信息'),
 'title':(['章节','结尾'],'标题与留白','低','用于短标题或单一结论；不扩展为长段正文模板'),
 'content':(['正文','说明'],'信息分区','中至高','提取段落、图注和分栏关系，按实际内容重建原生文字'),
 'comparison':(['对比','案例'],'并列关系','中','保留比较维度和对应关系，容器大小服从信息权重'),
 'flow':(['流程','进度'],'顺序与关系','中','用真实步骤与原生节点连线重建；省略按钮、菜单和领取状态'),
 'metric':(['数据','结论'],'指标层级','低至中','只借鉴数值与解释的层级，数据及含义使用用户原稿'),
 'gallery':(['集合','案例'],'分组与主次','中','以分组和尺度区分主项与次项，添加与主题相关的说明'),
 'texture':(['背景','材质'],'局部视觉语言','不适用','只参考配色、轮廓或材质；是否能直接使用要另行检查文字、清晰度和授权'),
}
SUPPORT={'R0366','R0298','R0479','R0586','R0655','R0844','R1074','R1085','R1091'}

def main():
    rows=json.loads((BASE/'library/mrfz-review/detail/order.json').read_text(encoding='utf8'))
    with (BASE/'library/mrfz-review/visual-notes.tsv').open(encoding='utf8') as f:
        authored=list(csv.DictReader(f,delimiter='\t'))
    notes={r['id']:r for r in authored}
    assert len(notes)==len(authored)==len(rows)==218
    assert set(notes)=={r['review_id'] for r in rows}
    OUT.mkdir(exist_ok=True,parents=True)
    index=[]
    for number,spec in enumerate(SPECS,1):
        sid,name,principles,elements,suitable,body,anchors,substyles,avoid=spec
        folder=OUT/sid;folder.mkdir(exist_ok=True)
        refs=[]
        for r in rows:
            if not r['group'].startswith(f'{number:02}_'):continue
            note=notes[r['review_id']];typ=note['type']
            pages,focus,density,adapt=TYPES[typ]
            p=Path(r['current_path']);assert p.is_file()
            with Image.open(p) as im: w,h=im.size
            region='完整画面缩放观察' if h<=w*2 else '全图结构及顶部、中部、下部局部放大；未逐字校对全部长图'
            landscape = ('长图只取与当前页有关的信息分区；在16:9画布重新安排标题、图和正文，不整条缩小。' if h>w*2 else
                         '竖版只参考层级和视觉语言；横版可将主体与文字分区重组，不拉伸、不机械照搬上下位置。' if h>w else
                         '横图仍需核对实际比例；优先重排或留边，裁切前检查主体、标题和必要信息，不拉伸。')
            if typ=='texture': landscape+=' 背景须按16:9重新生成或适配，检查清晰度、残留文字和正文留白。'
            refs.append({'id':r['review_id'],'path':str(p),'sha256':r['sha256'],
                'width':w,'height':h,'page_type':pages,'features':[focus,typ],
                'composition':{'focus':focus,'density':density,'observed':note['observation']},
                'notes':note['observation'],'adaptation':adapt,
                'landscape_adaptation':landscape,
                'reference_scope':'supplemental' if r['review_id'] in SUPPORT else ('material_reference' if typ=='texture' else 'design_reference'),
                'status':'visually_reviewed','review':{'method':'模型逐图查看放大预览及长图采样区域','regions':region,'ocr_verified':False},
                'direct_asset_use':False,'source':'用户本地明日方舟图集','original_path':r['original_path']})
        config={'id':sid,'name':name,'version':1,'description':principles[0],
            'design_principles':principles,'visual_elements':elements,'suitable_for':suitable,
            'content_page_adaptation':body,'avoid':avoid,'substyles':substyles,
            'canvas_policy':{'target':'读取实际PPT页面尺寸；本项目常用16:9','reference_ratio':'参考图比例不限制最终构图','portrait':'重新组织横向图文关系，不拉伸','long_image':'只取相关信息片段，不整条缩小','cover':'封面候选匹配目标页面比例','background':'按目标比例生成或适配，核验裁切、清晰度和文字留白'},
            'representative_references':anchors,'reference_catalog':'references.json',
            'reference_policy':{'selection':'先匹配信息关系与页型，再匹配子风格；每页读取少量相关原图',
              'role':'图片和标注是参考依据，不是固定版式或自动可用素材',
              'supplemental':'补充图只提供局部结构，不决定整套风格',
              'layout':'原稿位置不构成约束；保留内容与信息关系，允许重新组织表现结构'},
            'cover_anchor':{'before':'从子风格和参考图提取初步视觉语言','after':'用户确认封面后，继承配色、字级、材质与母题，不复制构图'},
            'background_policy':{'variants':3,'roles':{'A':'封面与关键展示，允许强视觉','B':'正文与数据，低干扰且可读','C':'案例与过渡，变化构图或色彩比例'},'mandatory_fullpage':False},
            'render_policy':{'default':'hybrid','editable_priority':['主要文字','数据','关系图'],'raster_for':['复杂纹理','插画','不可合理拆分的美术'],'full_page_image':'按内容主动选择，不作为工具失败的默认降级'},
            'handoff':'属于 ppt-art-director 外层美术知识；不写入 PPT Master Quick 工程作为替代设计计划'}
        (folder/'style.yaml').write_text(yaml.safe_dump(config,allow_unicode=True,sort_keys=False),encoding='utf8')
        (folder/'references.json').write_text(json.dumps(refs,ensure_ascii=False,indent=2),encoding='utf8')
        index.append({'id':sid,'name':name,'count':len(refs),'style':str(folder/'style.yaml'),'catalog':str(folder/'references.json')})
    (OUT/'index.json').write_text(json.dumps(index,ensure_ascii=False,indent=2),encoding='utf8')
    page=['<!doctype html><meta charset="utf-8"><title>设计参考与逐图笔记</title><style>body{font:16px sans-serif;background:#efede6;color:#252525;margin:32px}article{background:#fff;padding:20px;margin:18px 0;display:flex;gap:24px}img{width:280px;height:240px;object-fit:contain}p{max-width:900px;line-height:1.7}small{color:#666}nav{line-height:2}a{color:#245a7c}</style><h1>六组视觉语言 · 逐图设计笔记</h1><p>218 张已逐图查看放大预览。长图观察了整体和采样区域，未逐字校对。参考构图不等于复制位置；素材可用性另行检查。</p><nav>']
    page.extend(f'<a href="#{s[0]}">{s[1]}</a>　' for s in SPECS);page.append('</nav>')
    for entry in index:
        sid=entry['id'];refs=json.loads(Path(entry['catalog']).read_text(encoding='utf8'))
        page.append(f'<h2 id="{sid}">{entry["name"]} · {len(refs)} 张</h2><a href="{sid}/style.yaml">风格 YAML</a>')
        for ref in refs:
            thumb=SOURCE/'预览缩略图'/(ref['id']+'.jpg')
            page.append(f'<article><a href="{Path(ref["path"]).as_uri()}"><img loading="lazy" src="{thumb.as_uri()}"></a><div><b>{ref["id"]} · {" / ".join(ref["page_type"])}</b><p>{html.escape(ref["notes"])}</p><p>{html.escape(ref["adaptation"])}</p><small>{ref["reference_scope"]} · {ref["review"]["regions"]}</small></div></article>')
    (OUT/'图集设计笔记.html').write_text('\n'.join(page),encoding='utf8')
    print(json.dumps(index,ensure_ascii=False))

if __name__=='__main__':main()
