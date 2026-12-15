from pathlib import Path
import hashlib,zipfile,posixpath
from xml.etree import ElementTree as ET

P='{http://schemas.openxmlformats.org/presentationml/2006/main}'
def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def audit(path,plan):
    if not plan.get('accepted'):
        raise ValueError('逐页动态方案尚未确认')
    rows=[]
    with zipfile.ZipFile(path) as z:
        presentation=ET.fromstring(z.read('ppt/presentation.xml'))
        rels=ET.fromstring(z.read('ppt/_rels/presentation.xml.rels'))
        targets={r.get('Id'):r.get('Target') for r in rels}
        ids=presentation.find(P+'sldIdLst')
        files=[]
        for entry in ids:
            target=targets[entry.attrib['{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id']]
            files.append(target.lstrip('/') if target.startswith('/') else posixpath.normpath(posixpath.join('ppt',target)))
        pages=sorted(plan['pages'],key=lambda r:r['page_index'])
        if [r['page_index'] for r in pages]!=list(range(len(files))): raise ValueError('逐页动态方案与文件页数不符')
        for file,row in zip(files,pages):
            root=ET.fromstring(z.read(file))
            effects=[n for n in root.iter(P+'cTn') if n.get('presetClass') in ('entr','exit','emph','path')]
            video=any(n.tag.rsplit('}',1)[-1]=='videoFile' for n in root.iter())
            kind=row['motion_type']
            ok={'native_animation':bool(effects),'comfyui_video':video,'static':not effects and not video,'none':not effects and not video}.get(kind,False)
            if not ok: raise ValueError(f"第 {len(rows)+1} 页方案 {kind} 与文件不符：{len(effects)} 个动画，视频 {video}")
            rows.append(dict(page=len(rows)+1,decision=kind,purpose=row.get('purpose',''),effects=len(effects),video=video))
    return dict(sha256=digest(path),pages=rows,playback='未验证实际放映')


def audit_native(path):
    """Verify a direct-authored native-animation PPTX carries real OOXML <p:timing> effects."""
    rows = []
    total_effects = 0
    with zipfile.ZipFile(path) as z:
        presentation = ET.fromstring(z.read('ppt/presentation.xml'))
        rels = ET.fromstring(z.read('ppt/_rels/presentation.xml.rels'))
        targets = {r.get('Id'): r.get('Target') for r in rels}
        ids = presentation.find(P + 'sldIdLst')
        for idx, entry in enumerate(ids, 1):
            target = targets[entry.attrib['{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id']]
            slide_part = target.lstrip('/') if target.startswith('/') else posixpath.normpath(posixpath.join('ppt', target))
            root = ET.fromstring(z.read(slide_part))
            effects = [n for n in root.iter(P + 'cTn') if n.get('presetClass') in ('entr', 'exit', 'emph', 'path')]
            has_transition = any(n.tag == P + 'transition' for n in root.iter())
            video = any(n.tag.rsplit('}', 1)[-1] == 'videoFile' for n in root.iter())
            if video:
                raise ValueError(f'第 {idx} 页在 native 策略下包含未核验的视频对象')
            total_effects += len(effects)
            rows.append(dict(page=idx, decision='native_animation' if effects else 'static',
                             effects=len(effects), transition=has_transition, video=False))
    if total_effects == 0:
        raise ValueError('当前基础稿未检测到任何原生对象动画，无法按 native 策略交付')
    return dict(sha256=digest(path), total_effects=total_effects, pages=rows, playback='未验证实际放映')
