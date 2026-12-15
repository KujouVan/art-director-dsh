import json, hashlib, html
from pathlib import Path
from collections import Counter
from PIL import Image, ImageOps

BASE = Path(__file__).resolve().parents[1]
REVIEW = BASE / 'library/mrfz-review'
ROOT = (Path(__file__).resolve().parents[1] / 'library/mrfz').resolve()
GROUPS = {
 '01_工业信息与警示色': ('黑白底、警示色、巨大字级、编号与网格；学习信息层级，避免复制无意义技术小字。', [12,29,30,32,34,37,102,103,107,114,115,118,120,121,127,128,129,131,133,136,140,141], [51,104,145,241,727,730,736,739,741,1156,1173,1257,1266,1394,1596,1598,1624]),
 '02_浅色编辑与技术图文': ('浅色底、细线框、局部强调色、大小字级对比；内容页优先保持阅读空间。', [2,6,15,18,25,70,73,75,80,82,83,85,86,88,89,94,96,97,172,181,183,191], [194,229,294,337,574,586,820,824,842,913,925,964,972,1480,1637,1658,1671]),
 '03_纸张复古与刊物': ('纸色、衬线字、栏线、标签和编排节奏；纹理保持克制，正文不照搬海报密度。', [41,42,43], [77,298,366,368,399,402,406,407,439,441,442,450,470,471,473,477,479,489,493,506,511,514,516,528,531,534,600,666,675,677,679,684,690,1396,1471,1493]),
 '04_夏日街头与彩色拼贴': ('明亮配色、错位字体、贴纸和图像裁切；保留不同构图，不把人物本身当成版式。', [47,49,51,54,55,58,59,60,61,65,68,69,76,77,187,194,222,251,252], [35,154,277,369,655,760,844,1201,1212,1751,1752,1853,1856,1858,1861,1864,1868,1876,1883,1892,1919]),
 '05_蓝白斜切与动势': ('蓝白强对比、斜向切割、大尺度标题与方向线；正文页降低倾斜和重叠。', [208,209,214,215,216,221,224,227,229,230,233,236,237,240,241,242,245,246,249,254,260,262,264,265,266,269,274,291,292], []),
 '06_国风几何与山水': ('粉青蓝色关系、山水轮廓、圆形与折线几何；分别学习留白、章节标题和关系图。', [], [1031,1034,1039,1042,1043,1044,1046,1049,1053,1055,1057,1059,1062,1063,1066,1067,1069,1072,1073,1074,1085,1087,1091,1096,1128,1138,1143,1158,1170,1513,1515,1538]),
}

def read(p): return json.loads(p.read_text(encoding='utf-8-sig'))
def write(p,v): p.write_text(json.dumps(v,ensure_ascii=False,indent=2),encoding='utf-8')
def digest(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''): h.update(b)
    return h.hexdigest()
def inside(p):
    p=p.resolve()
    if not p.is_relative_to(ROOT) or p==ROOT: raise ValueError(str(p))
    return p

def main():
    manifest=ROOT/'筛选清单.json'
    if manifest.exists(): raise RuntimeError('已有清单，停止重复整理')
    c=read(REVIEW/'candidates.json'); r=read(REVIEW/'remaining.json')
    selections={}
    for name,(principle,cs,rs) in GROUPS.items():
        for prefix,ids,rows in [('C',cs,c),('R',rs,r)]:
            for n in ids:
                source=rows[n]['source']
                assert source not in selections
                selections[source]=(name,f'{prefix}{n:04d}',principle)
    originals=[Path(p) for g in read(REVIEW/'index.json') for p in g['files']]
    assert len(originals)==2358 and len(set(originals))==2358
    records=[]; hashes=set()
    for src in originals:
        src=inside(src); assert src.is_file()
        sha=digest(src)
        picked=selections.get(str(src))
        if picked and sha in hashes: picked=None
        if picked: hashes.add(sha)
        if picked:
            group,rid,principle=picked
            dst=ROOT/'01_精选参考'/group/(src.parent.name+'__'+src.name)
            with Image.open(src) as im: w,h=im.size
            role='局部信息编排参考' if h>w*2 else '整体构图参考'
            if rid in {'R1043','R1069','R1087','R1096','R1128','R1138','R1143'}: role='背景与图形素材参考'
        else:
            group=rid=principle=role=''
            dst=ROOT/'02_未入选保留'/src.relative_to(ROOT)
        dst=inside(dst); assert not dst.exists()
        records.append(dict(original_path=str(src),current_path=str(dst),selected=bool(picked),group=group,review_id=rid,role=role,design_note=principle,sha256=sha,bytes=src.stat().st_size,review_level='视觉缩略图筛选；未做逐字校对'))
    assert len({x['current_path'] for x in records})==len(records)
    write(manifest,dict(status='moving',items=records))
    for item in records:
        src=inside(Path(item['original_path'])); dst=inside(Path(item['current_path']))
        dst.parent.mkdir(parents=True,exist_ok=True)
        src.rename(dst)
    for item in records:
        dst=Path(item['current_path'])
        assert dst.stat().st_size==item['bytes'] and digest(dst)==item['sha256']
    mapping={x['original_path']:x['current_path'] for x in records}
    for name in ['candidates.json','remaining.json']:
        rows=read(REVIEW/name)
        for row in rows:
            row['original_source']=row['source']; row['source']=mapping[row['source']]
        write(REVIEW/name,rows)
    rows=read(REVIEW/'index.json')
    for row in rows:
        row['original_files']=row['files']; row['files']=[mapping[p] for p in row['files']]
    write(REVIEW/'index.json',rows)
    counts=Counter(x['group'] for x in records if x['selected'])
    write(manifest,dict(status='verified',total=len(records),selected=sum(counts.values()),groups=dict(counts),items=records))
    preview=ROOT/'图集预览.html'; thumbs=ROOT/'预览缩略图'; thumbs.mkdir(exist_ok=True)
    body=['<!doctype html><meta charset="utf-8"><title>明日方舟 · 精选设计参考</title><style>body{background:#eeeae3;color:#222;font:16px sans-serif;margin:40px}section{display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:16px}article{background:white;padding:12px}img{width:100%;height:220px;object-fit:contain}h2{margin-top:50px}small{color:#666}</style><h1>明日方舟 · 精选设计参考</h1><p>按设计用途筛选。点击图片查看原图。长图用于局部编排参考；未入选原图全部保留。</p>']
    for group,(principle,_,__) in GROUPS.items():
        body.append(f'<h2>{group} · {counts[group]} 张</h2><p>{principle}</p><section>')
        for item in records:
            if item['group']!=group:continue
            src=Path(item['current_path']); thumb=thumbs/(item['review_id']+'.jpg')
            with Image.open(src) as im:
                im=ImageOps.exif_transpose(im).convert('RGB'); im.thumbnail((480,800));im.save(thumb,quality=85)
            rel=src.relative_to(ROOT).as_posix()
            body.append(f'<article><a href="{html.escape(rel,quote=True)}"><img loading="lazy" src="预览缩略图/{thumb.name}"></a><p>{item["review_id"]} · {item["role"]}</p><small>{html.escape(src.name)}</small></article>')
        body.append('</section>')
    preview.write_text('\n'.join(body),encoding='utf-8')
    (ROOT/'整理说明.md').write_text('# 明日方舟设计参考库\n\n精选图按风格移动到 01_精选参考；其余原图移动到 02_未入选保留，保留原日期目录。未删除原图，未复制原图备份。预览缩略图仅为浏览衍生物。\n\n清单保存全部原路径、新路径、SHA256 和精选用途。2358 张原图均逐文件验证移动前后内容一致。\n\n筛选依据为构图、字级、图文关系、信息分区、配色及系列重复程度。未入选不代表图片无价值。长图未进行逐字校对，使用前应查看原图相关区域。\n\n风格分组是参考来源，不是固定模板；不按配额凑数。复杂纹理允许保留图片，正文与数据的可编辑性另由制作流程处理。\n',encoding='utf-8')
    write(BASE/'library/mrfz-curated.json',dict(root=str(ROOT),manifest=str(manifest),preview=str(preview),groups=dict(counts)))
    print(json.dumps(dict(total=len(records),selected=sum(counts.values()),groups=dict(counts),preview=str(preview)),ensure_ascii=False))

if __name__=='__main__': main()
