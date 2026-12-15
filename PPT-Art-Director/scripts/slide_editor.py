"""在选定的 PPTX 版本上编辑一页，保存成独立的工作台版本。"""
import base64
from copy import deepcopy
from dataclasses import dataclass
import hashlib
import json
import math
from pathlib import Path
import posixpath
import tempfile
import zipfile

from lxml import etree

import app
from delivery_check import digest
from scripts.quality_rounds import build_proof_sheets, check_unchanged_pages, record_project_version


P = '{http://schemas.openxmlformats.org/presentationml/2006/main}'
A = '{http://schemas.openxmlformats.org/drawingml/2006/main}'
R = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}'


def _xml(deck, part):
    return etree.fromstring(deck.read(part), etree.XMLParser(resolve_entities=False, no_network=True))


def _slide_part(deck, page, count):
    # 幻灯片顺序取自演示文稿的关系表，文件编号不一定等于当前页码。
    presentation = _xml(deck, 'ppt/presentation.xml')
    slides = presentation.findall(f'{P}sldIdLst/{P}sldId')
    if len(slides) != count:
        raise ValueError('文稿页数已改变，请重新打开项目')
    rels = _xml(deck, 'ppt/_rels/presentation.xml.rels')
    targets = {r.get('Id'): r.get('Target') for r in rels if r.get('Type', '').endswith('/slide')}
    target = targets[slides[page - 1].get(R + 'id')]
    part = posixpath.normpath(posixpath.join('ppt', target)).lstrip('/')
    size = presentation.find(P + 'sldSz')
    return part, (int(size.get('cx')), int(size.get('cy')))


def _related_part(deck, part, kind):
    folder, name = posixpath.split(part)
    path = posixpath.join(folder, '_rels', name + '.rels')
    if path not in deck.namelist():
        return None
    for rel in _xml(deck, path):
        if rel.get('Type', '').endswith('/' + kind) and rel.get('TargetMode') != 'External':
            return posixpath.normpath(posixpath.join(folder, rel.get('Target'))).lstrip('/')
    return None


def _placeholder_positions(deck, part):
    # PowerPoint 的标题和正文常从版式或母版继承位置。只为移动过的对象写入本页坐标。
    layout = _related_part(deck, part, 'slideLayout')
    if not layout:
        return {}
    master = _related_part(deck, layout, 'slideMaster')
    inherited = {}
    positions = {}
    for source in (master, layout):
        if not source:
            continue
        for shape in _xml(deck, source).iter(P + 'sp'):
            ph = shape.find(f'{P}nvSpPr/{P}nvPr/{P}ph')
            if ph is None:
                continue
            transform = shape.find(f'{P}spPr/{A}xfrm')
            kind = ph.get('type', 'obj')
            if source == master:
                inherited[kind] = transform
            else:
                if transform is None:
                    parent = {'ctrTitle': 'title', 'subTitle': 'body', 'obj': 'body'}.get(kind, kind)
                    transform = inherited.get(parent)
                if transform is not None:
                    positions[ph.get('idx', '0')] = transform
    return positions


def _text_lines(body):
    """按段落和软换行分行，同时保留各行的原生文字片段。"""
    lines = []
    for paragraph in body.findall(A + 'p'):
        runs = []
        lines.append((paragraph, runs))
        for node in paragraph:
            if node.tag == A + 'br':
                runs = []
                lines.append((paragraph, runs))
            elif node.tag == A + 'r' and node.find(A + 't') is not None:
                runs.append(node.find(A + 't'))
    return lines


def _line_text(runs):
    return ''.join(t.text or '' for t in runs)


def _replace_line(paragraph, runs, text):
    # 只替换变化区间，前后缀仍属于原来的字体、超链接和字号片段。
    old = _line_text(runs)
    if text == old:
        return
    if not runs:
        run = etree.Element(A + 'r')
        etree.SubElement(run, A + 't').text = text
        end = paragraph.find(A + 'endParaRPr')
        if end is None:
            paragraph.append(run)
        else:
            end.addprevious(run)
        return
    start = 0
    while start < min(len(old), len(text)) and old[start] == text[start]:
        start += 1
    end = len(old)
    new_end = len(text)
    while end > start and new_end > start and old[end - 1] == text[new_end - 1]:
        end -= 1
        new_end -= 1
    cursor = 0
    inserted = False
    for run in runs:
        value = run.text or ''
        following = cursor + len(value)
        prefix = value[:max(0, start - cursor)]
        suffix = value[max(0, end - cursor):]
        middle = ''
        if not inserted and (following > start or run is runs[-1]):
            middle = text[start:new_end]
            inserted = True
        run.text = prefix + middle + suffix
        cursor = following


def _replace_text(body, text):
    lines = _text_lines(body)
    new_lines = text.split('\n')
    # 新增或删去换行时，仍沿用原有段落样式。行数相同时保留软换行。
    if len(lines) != len(new_lines) or any(not runs for _, runs in lines):
        paragraphs = body.findall(A + 'p')
        for paragraph in paragraphs:
            body.remove(paragraph)
        for i, line in enumerate(new_lines):
            source, runs = lines[min(i, len(lines) - 1)]
            paragraph = etree.SubElement(body, A + 'p')
            props = source.find(A + 'pPr')
            if props is not None:
                paragraph.append(deepcopy(props))
            for run in runs:
                paragraph.append(deepcopy(run.getparent()))
            end = source.find(A + 'endParaRPr')
            if end is not None:
                paragraph.append(deepcopy(end))
            _replace_line(paragraph, paragraph.findall(f'{A}r/{A}t'), line)
        return
    for (paragraph, runs), line in zip(lines, new_lines):
        _replace_line(paragraph, runs, line)


@dataclass
class SlideObject:
    info: dict
    offset: etree._Element
    body: etree._Element | None
    scale: tuple
    inherit_into: etree._Element | None = None

    def apply(self, patch):
        if not isinstance(patch, dict) or set(patch) - {'x', 'y', 'text'}:
            raise ValueError('对象修改格式无效')
        changed = False
        if 'text' in patch:
            text = patch['text']
            if self.body is None or not isinstance(text, str) or len(text) > 20000 or text.count('\n') > 500:
                raise ValueError('此对象不支持该文字修改')
            text = text.replace('\r\n', '\n').replace('\r', '\n')
            if text != self.info['text']:
                _replace_text(self.body, text)
                changed = True
        for axis, size, scale in zip(('x', 'y'), ('width', 'height'), self.scale):
            if axis not in patch:
                continue
            value = patch[axis]
            if type(value) not in (int, float) or not math.isfinite(value) or not -self.info[size] < value < 1:
                raise ValueError('对象需要保留在幻灯片范围内')
            delta = round((value - self.info[axis]) / scale)
            if delta:
                if self.inherit_into is not None:
                    self.inherit_into.insert(0, self.offset.getparent())
                    self.inherit_into = None
                self.offset.set(axis, str(int(self.offset.get(axis)) + delta))
                changed = True
        return changed


def _objects(container, origin, scale, positions=None):
    for shape in container:
        if shape.tag not in (P + 'sp', P + 'pic', P + 'grpSp'):
            continue
        props = shape.find(f'*/{P}cNvPr')
        transform = shape.find(f'*/{A}xfrm')
        inherit_into = None
        if transform is None and positions:
            ph = shape.find(f'{P}nvSpPr/{P}nvPr/{P}ph')
            if ph is not None:
                transform = deepcopy(positions.get(ph.get('idx', '0')))
                inherit_into = shape.find(P + 'spPr')
                if inherit_into is None:
                    continue
        if props is None or transform is None or props.get('hidden') in ('1', 'true'):
            continue
        off = transform.find(A + 'off')
        ext = transform.find(A + 'ext')
        if off is None or ext is None:
            continue
        x, y = [origin[i] + int(off.get(key)) * scale[i] for i, key in enumerate(('x', 'y'))]
        w, h = [int(ext.get(key)) * scale[i] for i, key in enumerate(('cx', 'cy'))]
        if w <= 0 or h <= 0:
            continue
        if shape.tag == P + 'grpSp':
            child_off = transform.find(A + 'chOff')
            child_ext = transform.find(A + 'chExt')
            if child_off is None or child_ext is None or int(transform.get('rot', '0')) % 21600000:
                continue
            if any(transform.get(k) in ('1', 'true') for k in ('flipH', 'flipV')):
                continue
            cw, ch = int(child_ext.get('cx')), int(child_ext.get('cy'))
            if cw <= 0 or ch <= 0:
                continue
            sx, sy = w / cw, h / ch
            child_origin = (x - int(child_off.get('x')) * sx, y - int(child_off.get('y')) * sy)
            yield from _objects(shape, child_origin, (sx, sy))
            continue
        body = shape.find(P + 'txBody')
        text = None
        if body is not None and body.find('.//' + A + 'fld') is None:
            text = '\n'.join(_line_text(runs) for _, runs in _text_lines(body))
        if not text or not text.strip():
            text = None
            body = None
            if w >= 0.98 and h >= 0.98:
                continue
        kind = '文字' if text is not None else '图片' if shape.tag == P + 'pic' else '形状'
        info = dict(id=props.get('id'), name=props.get('name'), kind=kind, text=text,
                    x=x, y=y, width=w, height=h, rotation=int(transform.get('rot', '0')) / 60000)
        yield SlideObject(info, off, body, scale, inherit_into)


def _open_page(deck, page, count):
    part, (width, height) = _slide_part(deck, page, count)
    slide = _xml(deck, part)
    tree = slide.find(f'{P}cSld/{P}spTree')
    items = {}
    positions = _placeholder_positions(deck, part) if tree.find('.//' + P + 'ph') is not None else {}
    for item in _objects(tree, (0, 0), (1 / width, 1 / height), positions):
        key = item.info['id']
        if not key or key in items:
            raise ValueError('本页的对象编号重复或缺失，无法安全定位')
        items[key] = item
    return part, slide, items


def _write_edit(deck, part, slide, items, patches, output):
    if not isinstance(patches, dict) or not patches or not patches.keys() <= items.keys():
        raise ValueError('请选择本页的可编辑对象')
    changed = False
    for key, patch in patches.items():
        changed |= items[key].apply(patch)
    if not changed:
        raise ValueError('本页没有改动')
    xml = etree.tostring(slide, encoding='UTF-8', xml_declaration=True, standalone=True)
    with zipfile.ZipFile(output, 'w') as result:
        for member in deck.infolist():
            data = xml if member.filename == part else deck.read(member)
            result.writestr(member, data)


def _base(project, version_id):
    folder = app.PROJECTS / project['id']
    if version_id == 'original':
        return folder / 'original/source.pptx', folder / 'previews/original', project['source_sha256']
    versions = app.list_versions(project['id'])['versions']
    version = next((v for v in versions if v['id'] == version_id), None)
    if not version:
        raise ValueError('找不到选定版本，请重新打开页面')
    source = app.safe(folder, version['output'])
    if source.suffix.lower() != '.pptx' or source.parent != (folder / 'output').resolve():
        raise ValueError('只能编辑当前项目的 PPTX')
    return source, app.safe(folder, version['output_preview']), version['output_sha256']


def _publish(project, page, edited, render, baseline, ticket, source, source_sha):
    pid = project['id']
    folder = app.PROJECTS / pid
    count = project['pages']
    if app.render_pptx(edited, render) != count:
        raise ValueError('实际渲染页数与原稿不一致')
    check = check_unchanged_pages(baseline, render, count, [page])
    if not check['passed']:
        raise ValueError('其他页渲染出现变化，已保留原版本。请检查第 ' +
                         '、'.join(map(str, check['changed_unexpected'])) + ' 页的字体或媒体')
    build_proof_sheets(render, count)
    sha = digest(edited)
    target = folder / 'output' / f'编辑第{page}页-{sha[:12]}.pptx'
    previews = folder / 'previews' / sha[:12]
    if digest(folder / 'original/source.pptx') != project['source_sha256']:
        raise ValueError('原稿已发生变化，请重新打开项目')
    if source.parent.name == 'output' and digest(source) != source_sha:
        raise ValueError('编辑中的版本已变化，请重新打开项目')
    if target.exists() and digest(target) != sha:
        raise ValueError('同名输出文件已变化，请重新打开项目')
    if previews.exists() and any(not (previews / f'{i:03}.png').is_file() for i in range(1, count + 1)):
        raise ValueError('已有同版预览不完整，请先重新渲染')
    saved_versions = folder / 'versions.json'
    previous = app.read_json(saved_versions, None)
    new_deck = not target.exists()
    new_previews = not previews.exists()
    existing = previous or app.list_versions(pid)['versions']
    number = 1 + sum(item.get('stage') == 'manual' for item in existing)
    entry = dict(label=f'手动版 {number}（修改第 {page} 页）', stage='manual', job_id=None,
                 output=target.relative_to(folder).as_posix(), output_sha256=sha,
                 output_preview=previews.relative_to(folder).as_posix(),
                 contact_sheet=f'previews/{sha[:12]}/proofs/contact-sheet.png',
                 low_contrast_proof=f'previews/{sha[:12]}/proofs/low-contrast-proof.png',
                 review_status='已保存手动修改，等待逐页复核', unchanged_pages_check=check)
    try:
        if new_deck:
            edited.replace(target)
        if new_previews:
            render.replace(previews)
        if not previous and existing:
            app.write_json(saved_versions, existing)
        vid, versions = record_project_version(folder, project, entry)
        for key in ('latest_scorecard', 'latest_change_verification', 'motion_export', 'resume_output'):
            project.pop(key, None)
        project.update(output=entry['output'], output_preview=entry['output_preview'],
                       review_status=entry['review_status'], contact_sheet=entry['contact_sheet'],
                       low_contrast_proof=entry['low_contrast_proof'], unchanged_pages_check=check,
                       status='technical_verified', active_version_id=vid, versions=versions,
                       error=None, last_slide_edit={'ticket': ticket, 'version': vid, 'sha': sha})
        app.save_project(project)
    except Exception:
        if previous is None:
            saved_versions.unlink(missing_ok=True)
        else:
            app.write_json(saved_versions, previous)
        if new_deck:
            target.unlink(missing_ok=True)
        if new_previews and previews.exists():
            previews.replace(render)
        raise
    return project


def edit_slide(route, body):
    # HTTP 入口已按项目加锁，保存与切换版本不能互相覆盖。
    pid = app.ident(body['project'])
    project = app.project(pid)
    page = body.get('page')
    if type(page) is not int or not 1 <= page <= project['pages']:
        raise ValueError('请选择有效页码')
    source, baseline, sha = _base(project, body.get('version_id'))
    saving = route == '/api/slide-save'
    ticket = hashlib.sha256(json.dumps(body, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    if digest(source) != sha:
        raise ValueError('文稿内容已变化，请重新打开项目')
    last = project.get('last_slide_edit') or {}
    if (saving and last.get('ticket') == ticket and last.get('version') == project.get('active_version_id')
            and project.get('output') and digest(app.safe(app.PROJECTS / pid, project['output'])) == last.get('sha')):
        return project
    revision = [sha, project.get('active_version_id'), project.get('output'), project.get('updated_at')]
    if route != '/api/slide-objects' and body.get('revision') != revision:
        raise ValueError('项目已有更新。请保留本次文字，重新打开当前版本后再编辑。')
    if saving:
        app.executor.ensure_quiescent(pid)
        if (project.get('motion_pipeline', {}).get('status') in ('running', 'exporting')
                or project.get('motion_export', {}).get('status') in ('running', 'exporting')
                or any(t['status'] in app.motion.ACTIVE for t in app.motion.tasks(pid))):
            raise ValueError('动态任务正在写入，请稍后保存')
    with tempfile.TemporaryDirectory(dir=source.parent.parent, prefix='.slide-edit-') as temp:
        edited = Path(temp) / 'edit.pptx'
        render = Path(temp) / 'render'
        with zipfile.ZipFile(source) as deck:
            part, slide, items = _open_page(deck, page, project['pages'])
            if route == '/api/slide-objects':
                return {'objects': [o.info for o in items.values()], 'revision': revision,
                        'preview': (baseline / f'{page:03}.png').relative_to(app.PROJECTS / pid).as_posix()}
            _write_edit(deck, part, slide, items, body.get('changes'), edited)
        if saving:
            return _publish(project, page, edited, render, baseline, ticket, source, sha)
        if app.render_pptx(edited, render, page=page) != 1:
            raise ValueError('PowerPoint 没有返回单页预览')
        return {'png': base64.b64encode((render / '001.png').read_bytes()).decode('ascii')}
