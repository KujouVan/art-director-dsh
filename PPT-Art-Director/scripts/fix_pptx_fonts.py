"""Repair PPTX East Asian (<a:ea>) font slots and theme placeholders without modifying PPT Master.

Fixes four common PowerPoint rendering bugs in SVG->PPTX exports:
1. ASCII-named CJK fonts (e.g. YouSheBiaoTiHei, HYWenHei, Noto Serif SC, Smiley Sans)
   written into <a:latin> while <a:ea> falls back to Microsoft YaHei / SimSun / missing.
2. Pure Latin-only fonts (cjk_glyphs == 0, e.g. Bebas Neue, Abril Fatface) written into
   <a:ea> — or paired with YaHei fallback — on runs that actually contain CJK ideographs.
3. Flat-mode theme placeholders (+mj-lt/+mj-ea, +mn-lt/+mn-ea) emitted by SVG->PPTX
   exporters when art-direction.json or explicit major/minor CJK fonts are supplied:
   materializes both ppt/theme/theme1.xml and slide runs to real installed families,
   stripping artificial faux bold (b="1") on inherently heavy faces (SemiBold/Bold/Heavy/85W).
4. Windows PowerPoint GDI nameID=1 mismatch (e.g. Typographic family "Source Han Serif CN"
   or "HYWenHei" vs Windows GDI nameID=1 "Source Han Serif CN SemiBold" / "HYWenHei-85W").

Strictly idempotent: if zero XML nodes change, the PPTX file is untouched (preserving SHA-256).
"""
from __future__ import annotations

import argparse
import json
import re
import zipfile
from pathlib import Path
from lxml import etree

A_NS = 'http://schemas.openxmlformats.org/drawingml/2006/main'
TAG_R = f'{{{A_NS}}}r'
TAG_RPR = f'{{{A_NS}}}rPr'
TAG_DEFRPR = f'{{{A_NS}}}defRPr'
TAG_ENDPARARPR = f'{{{A_NS}}}endParaRPr'
TAG_T = f'{{{A_NS}}}t'
TAG_LATIN = f'{{{A_NS}}}latin'
TAG_EA = f'{{{A_NS}}}ea'
TAG_CS = f'{{{A_NS}}}cs'
TAG_MAJOR_FONT = f'{{{A_NS}}}majorFont'
TAG_MINOR_FONT = f'{{{A_NS}}}minorFont'
TAG_FONT = f'{{{A_NS}}}font'

THEME_MAJOR_TOKENS = {'+mj-lt', '+mj-ea', '+mj-cs'}
THEME_MINOR_TOKENS = {'+mn-lt', '+mn-ea', '+mn-cs'}

FALLBACK_EA_NAMES = {
    '',
    'microsoft yahei',
    'microsoft yahei ui',
    '微软雅黑',
    'simsun',
    '宋体',
    'nsimsun',
    '新宋体',
    'simhei',
    '黑体',
    'dengxian',
    '等线',
    'dengxian light',
    '+mj-ea',
    '+mn-ea',
}

KNOWN_ASCII_CJK_FAMILIES = {
    'youshebiaotihei',
    'hywenhei',
    'hywenhei-85w',
    'noto sans sc',
    'noto serif sc',
    'source han sans',
    'source han sans sc',
    'source han serif',
    'source han serif cn',
    'source han serif cn semibold',
    'source han serif sc',
    'unbounded sans',
    'stzhongsong',
    'stkaiti',
    'stsong',
    'stfangsong',
    'fzshuti',
    'fzyaoti',
    'fzlantinghei-l-gbk',
    'smiley sans',
    'harmonyos sans sc',
    'misans',
    'alibaba puhuiti',
    'alibaba puhuiti 2.0',
    'alibaba puhuiti 3.0',
    'zcool kuhei',
    'zcool kuaile',
    'zcool qingke huangyou',
    'zcool xiaowei',
    'lxgw wenkai',
    'pingfang sc',
    'pangmenzhengdao',
    'sarasa gothic sc',
}

HEAVY_STYLE_RE = re.compile(r'(?:semi\s*bold|bold|heavy|black|85w|95w|特黑|粗黑|重黑)', re.IGNORECASE)
CJK_CHAR_RE = re.compile(r'[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]')

_WIN_NAME_CACHE: dict[tuple[str, int], str] = {}


def _has_cjk(text: str) -> bool:
    return bool(text and CJK_CHAR_RE.search(text))


def _is_inherently_heavy(name: str, weight: int = 400) -> bool:
    return weight >= 550 or bool(HEAVY_STYLE_RE.search(name or ''))


def _read_windows_name_id1(font_file: Path, ttc_index: int = 0) -> str:
    key = (str(font_file), int(ttc_index or 0))
    if key in _WIN_NAME_CACHE:
        return _WIN_NAME_CACHE[key]
    result = ''
    try:
        from fontTools.ttLib import TTFont

        with TTFont(str(font_file), fontNumber=key[1], lazy=True) as tt:
            fallback_any = ''
            for rec in tt['name'].names:
                if rec.nameID == 1 and rec.platformID == 3:
                    val = rec.toUnicode().strip()
                    if not val:
                        continue
                    if rec.langID == 0x409:
                        result = val
                        break
                    if not fallback_any:
                        fallback_any = val
            if not result:
                result = fallback_any
    except Exception:
        result = ''
    _WIN_NAME_CACHE[key] = result
    return result


def _load_font_index(catalog_path: Path | None) -> dict:
    cjk_names = set(KNOWN_ASCII_CJK_FAMILIES)
    latin_only_names: set[str] = set()
    preferred_cjk = ''
    preferred_candidates: list[tuple[int, str]] = []
    # Maps lowercased id / family / full_name / postscript_name -> (windows_name, weight, is_heavy, glyphs)
    alias_meta: dict[str, tuple[str, int, bool, int]] = {}
    # Maps lowercased typographic family -> windows nameID=1 when they intentionally differ
    gdi_remap: dict[str, str] = {}

    if catalog_path and catalog_path.is_file():
        fonts_root = catalog_path.parent
        try:
            data = json.loads(catalog_path.read_text(encoding='utf-8'))
            for entry in data.get('fonts', []):
                fid = (entry.get('id') or '').strip()
                family = (entry.get('family') or '').strip()
                full_name = (entry.get('full_name') or '').strip()
                ps_name = (entry.get('postscript_name') or '').strip()
                subfamily = (entry.get('subfamily') or '').strip()
                glyphs = int(entry.get('cjk_glyphs') or 0)
                weight = int(entry.get('weight') or 400)

                win_name = family
                rel_file = (entry.get('file') or '').strip()
                if rel_file:
                    fp = fonts_root / rel_file
                    if fp.is_file():
                        n1 = _read_windows_name_id1(fp, int(entry.get('ttc_index') or 0))
                        if n1:
                            win_name = n1
                elif family and subfamily and subfamily.lower() not in ('regular', 'italic', 'bold', 'bold italic'):
                    if full_name and full_name.lower().startswith(family.lower()):
                        win_name = full_name

                heavy = _is_inherently_heavy(win_name or full_name or subfamily, weight)
                all_names = {n.lower() for n in (family, full_name, ps_name, win_name) if n}
                meta = (win_name or family, weight, heavy, glyphs)

                if fid:
                    alias_meta[fid.lower()] = meta
                for nm in all_names:
                    prev = alias_meta.get(nm)
                    # Keep the higher-coverage / readable representative if duplicate family keys exist
                    if prev is None or glyphs > prev[3]:
                        alias_meta[nm] = meta

                if glyphs >= 500:
                    cjk_names.update(all_names)
                    if family and win_name and win_name.lower() != family.lower():
                        gdi_remap[family.lower()] = win_name
                    if entry.get('installed', True) and (win_name or family):
                        weight_penalty = abs(weight - 400)
                        if weight < 300:
                            weight_penalty += 500
                        score = weight_penalty - min(glyphs, 22000) // 100
                        preferred_candidates.append((score, win_name or family))
                elif glyphs == 0:
                    latin_only_names.update(all_names)
        except Exception:
            pass

    latin_only_names -= cjk_names
    if preferred_candidates:
        preferred_candidates.sort(key=lambda item: (item[0], item[1]))
        preferred_cjk = preferred_candidates[0][1]

    return {
        'cjk_names': cjk_names,
        'latin_only_names': latin_only_names,
        'preferred_cjk': preferred_cjk,
        'alias_meta': alias_meta,
        'gdi_remap': gdi_remap,
    }


def _resolve_target_font(spec: str, font_index: dict) -> tuple[str, bool]:
    raw = (spec or '').strip()
    if not raw:
        return '', False
    meta = font_index['alias_meta'].get(raw.lower())
    if meta:
        return meta[0], meta[2]
    remapped = font_index['gdi_remap'].get(raw.lower(), raw)
    return remapped, _is_inherently_heavy(remapped)


def extract_fonts_from_art_direction(art_direction_path: Path | str | None) -> tuple[str, str]:
    """Extract (major_title_font, minor_body_font) hints from art-direction.json."""
    if not art_direction_path:
        return '', ''
    p = Path(art_direction_path)
    if not p.is_file():
        return '', ''
    try:
        data = json.loads(p.read_text(encoding='utf-8'))
    except Exception:
        return '', ''

    typo = data.get('typography') or data.get('fonts') or {}
    major = ''
    minor = ''

    def _pick_spec(item) -> str:
        if isinstance(item, str):
            return item.strip()
        if isinstance(item, dict):
            return (item.get('id') or item.get('windows_name') or item.get('full_name') or item.get('family') or '').strip()
        return ''

    if isinstance(typo, list):
        by_role: dict[str, str] = {}
        for item in typo:
            if not isinstance(item, dict):
                continue
            role = (item.get('role') or '').strip().lower()
            spec = _pick_spec(item)
            if role and spec and role not in by_role:
                by_role[role] = spec
        for key in ('hero_title', 'title', 'section_subhead', 'heading'):
            if by_role.get(key):
                major = by_role[key]
                break
        for key in ('body_reading', 'body', 'paragraph'):
            if by_role.get(key):
                minor = by_role[key]
                break
    elif isinstance(typo, dict):
        for key in ('hero_title', 'title', 'title_font', 'section_subhead', 'heading'):
            spec = _pick_spec(typo.get(key))
            if spec:
                major = spec
                break
        for key in ('body_reading', 'body', 'body_font', 'paragraph'):
            spec = _pick_spec(typo.get(key))
            if spec:
                minor = spec
                break

    if not major and isinstance(data.get('title_font'), str):
        major = data['title_font'].strip()
    if not minor and isinstance(data.get('body_font'), str):
        minor = data['body_font'].strip()
    return major, minor


def _is_cjk_font(name: str, cjk_names: set[str]) -> bool:
    low = (name or '').strip().lower()
    if not low or low in FALLBACK_EA_NAMES or low in THEME_MAJOR_TOKENS or low in THEME_MINOR_TOKENS:
        return False
    if _has_cjk(name):
        return True
    if low in cjk_names:
        return True
    return any(low.startswith(prefix) for prefix in (
        'noto sans sc', 'noto serif sc', 'source han ', 'hywenhei',
        'youshe', 'smiley sans', 'harmonyos sans', 'alibaba puhuiti',
        'zcool', 'lxgw', 'misans', 'fz', 'stzhongsong', 'stkaiti',
    ))


def _insert_ea(rpr: etree._Element, typeface: str) -> None:
    ea = etree.Element(TAG_EA)
    ea.set('typeface', typeface)
    latin = rpr.find(TAG_LATIN)
    if latin is not None:
        idx = list(rpr).index(latin) + 1
        rpr.insert(idx, ea)
    else:
        cs = rpr.find(TAG_CS)
        if cs is not None:
            rpr.insert(list(rpr).index(cs), ea)
        else:
            rpr.append(ea)


def _patch_theme_xml(raw: bytes, major_face: str, minor_face: str, parser: etree.XMLParser) -> tuple[bytes, bool]:
    if not major_face and not minor_face:
        return raw, False
    root = etree.fromstring(raw, parser=parser)
    changed = False
    for block_tag, face in ((TAG_MAJOR_FONT, major_face), (TAG_MINOR_FONT, minor_face)):
        if not face:
            continue
        node = root.find(f'.//{block_tag}')
        if node is None:
            continue
        for child_tag in (TAG_LATIN, TAG_EA, TAG_CS):
            el = node.find(child_tag)
            if el is not None and (el.get('typeface') or '').strip() != face:
                el.set('typeface', face)
                changed = True
        for f_el in node.findall(TAG_FONT):
            if f_el.get('script') in ('Hans', 'Hant') and (f_el.get('typeface') or '').strip() != face:
                f_el.set('typeface', face)
                changed = True
    if not changed:
        return raw, False
    return etree.tostring(root, xml_declaration=True, encoding='UTF-8', standalone=True), True


def _patch_rpr(
    rpr: etree._Element,
    run_text: str,
    font_index: dict,
    fallback_cjk: str,
    major_face: str = '',
    major_heavy: bool = False,
    minor_face: str = '',
    minor_heavy: bool = False,
) -> tuple[int, list[str]]:
    cjk_names = font_index['cjk_names']
    latin_only_names = font_index['latin_only_names']
    gdi_remap = font_index['gdi_remap']

    latin = rpr.find(TAG_LATIN)
    ea = rpr.find(TAG_EA)
    cs = rpr.find(TAG_CS)
    latin_face = (latin.get('typeface') or '').strip() if latin is not None else ''
    ea_face = (ea.get('typeface') or '').strip() if ea is not None else ''
    latin_low = latin_face.lower()
    ea_low = ea_face.lower()

    # Case 0: Materialize Flat PPTX theme placeholders (+mj-*/+mn-*) to real installed faces.
    if major_face and (latin_low in THEME_MAJOR_TOKENS or ea_low in THEME_MAJOR_TOKENS):
        changed = False
        if major_heavy and rpr.get('b') == '1':
            rpr.set('b', '0')
            changed = True
        if latin is not None and latin_low in THEME_MAJOR_TOKENS:
            latin.set('typeface', major_face)
            changed = True
        if ea is None:
            _insert_ea(rpr, major_face)
            changed = True
        elif ea_low in THEME_MAJOR_TOKENS or ea_low in FALLBACK_EA_NAMES:
            ea.set('typeface', major_face)
            changed = True
        if cs is not None and (cs.get('typeface') or '').strip().lower() in THEME_MAJOR_TOKENS:
            cs.set('typeface', major_face)
            changed = True
        if changed:
            return 1, [f'{ea_face or latin_face} (theme major) -> {major_face}']

    if minor_face and (latin_low in THEME_MINOR_TOKENS or ea_low in THEME_MINOR_TOKENS):
        changed = False
        if minor_heavy and rpr.get('b') == '1':
            rpr.set('b', '0')
            changed = True
        if latin is not None and latin_low in THEME_MINOR_TOKENS:
            latin.set('typeface', minor_face)
            changed = True
        if ea is None:
            _insert_ea(rpr, minor_face)
            changed = True
        elif ea_low in THEME_MINOR_TOKENS or ea_low in FALLBACK_EA_NAMES:
            ea.set('typeface', minor_face)
            changed = True
        if cs is not None and (cs.get('typeface') or '').strip().lower() in THEME_MINOR_TOKENS:
            cs.set('typeface', minor_face)
            changed = True
        if changed:
            return 1, [f'{ea_face or latin_face} (theme minor) -> {minor_face}']

    # Case 1: Remap CJK typographic family (nameID=16) to Windows GDI nameID=1 when needed,
    # and sync <a:ea> when <a:latin> carries an intentional CJK font while <a:ea> fell back.
    if latin_face and _is_cjk_font(latin_face, cjk_names):
        target_face = gdi_remap.get(latin_low, latin_face)
        changed = False
        notes = []
        if target_face != latin_face:
            latin.set('typeface', target_face)
            changed = True
            notes.append(f'{latin_face} (gdi) -> {target_face}')
            if _is_inherently_heavy(target_face) and rpr.get('b') == '1':
                rpr.set('b', '0')
        if ea is None:
            _insert_ea(rpr, target_face)
            changed = True
            notes.append(f'<missing> -> {target_face}')
        elif ea_low in FALLBACK_EA_NAMES or (ea_low in gdi_remap and gdi_remap[ea_low] != ea_face):
            ea.set('typeface', target_face)
            changed = True
            notes.append(f'{ea_face} -> {target_face}')
        if changed:
            return 1, notes

    # Case 1b: <a:ea> itself holds a CJK typographic name needing Windows GDI nameID=1 remap.
    if ea is not None and ea_low in gdi_remap and gdi_remap[ea_low] != ea_face:
        target_face = gdi_remap[ea_low]
        ea.set('typeface', target_face)
        if _is_inherently_heavy(target_face) and rpr.get('b') == '1':
            rpr.set('b', '0')
        return 1, [f'{ea_face} (ea gdi) -> {target_face}']

    # Case 2: Run contains CJK text, yet <a:ea> is set to a pure Latin-only font (0 CJK glyphs),
    # or <a:latin> is a Latin display font while <a:ea> fell back to Microsoft YaHei / SimSun.
    if _has_cjk(run_text):
        sz = int(rpr.get('sz') or 0)
        latin_display_target = (
            major_face if (major_face and sz >= 1800) else (minor_face or major_face or fallback_cjk)
        )
        if ea is not None and ea_low in latin_only_names and (minor_face or major_face or fallback_cjk):
            chosen = minor_face or fallback_cjk or major_face
            if sz >= 2200 and major_face:
                chosen = major_face
            ea.set('typeface', chosen)
            return 1, [f'{ea_face} (latin-only on CJK) -> {chosen}']
        if latin_face and latin_low in latin_only_names and (ea is None or ea_low in FALLBACK_EA_NAMES) and latin_display_target:
            if ea is None:
                _insert_ea(rpr, latin_display_target)
            else:
                ea.set('typeface', latin_display_target)
            return 1, [f'{ea_face or "<missing>"} (mixed latin+CJK) -> {latin_display_target}']

    return 0, []


def repair_pptx_east_asian_fonts(
    pptx_path: Path | str,
    catalog_path: Path | str | None = None,
    fallback_cjk: str = '',
    major_cjk: str = '',
    minor_cjk: str = '',
    art_direction_path: Path | str | None = None,
) -> dict:
    """Repair <a:ea> font slots and theme placeholders inside a PPTX package in-place when needed."""
    path = Path(pptx_path)
    cat_p = Path(catalog_path) if catalog_path else (Path(__file__).resolve().parents[1] / 'library/fonts/catalog.json')
    font_index = _load_font_index(cat_p)
    effective_fallback = (fallback_cjk or '').strip() or font_index['preferred_cjk']

    ad_major, ad_minor = extract_fonts_from_art_direction(art_direction_path)
    raw_major = (major_cjk or '').strip() or ad_major
    raw_minor = (minor_cjk or '').strip() or ad_minor
    resolved_major, major_heavy = _resolve_target_font(raw_major, font_index)
    resolved_minor, minor_heavy = _resolve_target_font(raw_minor, font_index)

    patched_parts: dict[str, bytes] = {}
    patched_slide_count = 0
    patched_theme = False
    fixed_runs = 0
    changes_sample: list[str] = []

    parser = etree.XMLParser(remove_blank_text=False)
    with zipfile.ZipFile(path, 'r') as zin:
        entries = zin.infolist()
        for info in entries:
            name = info.filename
            if name == 'ppt/theme/theme1.xml' and (resolved_major or resolved_minor):
                raw = zin.read(name)
                new_theme, theme_changed = _patch_theme_xml(raw, resolved_major, resolved_minor, parser)
                if theme_changed:
                    patched_parts[name] = new_theme
                    patched_theme = True
                continue
            if not (name.startswith('ppt/slides/slide') and name.endswith('.xml')):
                continue
            raw = zin.read(name)
            root = etree.fromstring(raw, parser=parser)
            slide_fixes = 0

            for r_el in root.iter(TAG_R):
                rpr = r_el.find(TAG_RPR)
                if rpr is None:
                    continue
                t_el = r_el.find(TAG_T)
                text = t_el.text if (t_el is not None and t_el.text) else ''
                n_fix, notes = _patch_rpr(
                    rpr, text, font_index, effective_fallback,
                    major_face=resolved_major, major_heavy=major_heavy,
                    minor_face=resolved_minor, minor_heavy=minor_heavy,
                )
                if n_fix:
                    slide_fixes += n_fix
                    if len(changes_sample) < 12:
                        changes_sample.extend(notes)

            for extra_tag in (TAG_DEFRPR, TAG_ENDPARARPR):
                for rpr in root.iter(extra_tag):
                    n_fix, notes = _patch_rpr(
                        rpr, '', font_index, effective_fallback,
                        major_face=resolved_major, major_heavy=major_heavy,
                        minor_face=resolved_minor, minor_heavy=minor_heavy,
                    )
                    if n_fix:
                        slide_fixes += n_fix
                        if len(changes_sample) < 12:
                            changes_sample.extend(notes)

            if slide_fixes:
                fixed_runs += slide_fixes
                patched_slide_count += 1
                patched_parts[name] = etree.tostring(root, xml_declaration=True, encoding='UTF-8', standalone=True)

        if not patched_parts:
            return {
                'modified': False,
                'fixed_runs': 0,
                'patched_slides': 0,
                'patched_theme': False,
                'resolved_major': resolved_major,
                'resolved_minor': resolved_minor,
                'sample': [],
            }

        tmp = path.with_suffix('.fontfix.tmp')
        try:
            with zipfile.ZipFile(tmp, 'w', compression=zipfile.ZIP_DEFLATED) as zout:
                for info in entries:
                    data = patched_parts.get(info.filename, zin.read(info.filename))
                    zout.writestr(info, data)
        except Exception:
            if tmp.exists():
                tmp.unlink()
            raise

    tmp.replace(path)
    return {
        'modified': True,
        'fixed_runs': fixed_runs,
        'patched_slides': patched_slide_count,
        'patched_theme': patched_theme,
        'resolved_major': resolved_major,
        'resolved_minor': resolved_minor,
        'sample': changes_sample,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description='修复 PPTX 中被误写为微软雅黑、主题占位符或纯英文字体的东亚字槽 <a:ea>')
    parser.add_argument('pptx', help='待检查/修复的 PPTX 文件路径')
    parser.add_argument('--catalog', default='', help='可选：字体目录 catalog.json 路径')
    parser.add_argument('--fallback-cjk', default='', help='可选：纯英文字体误入中文槽位时的回退中文字体名')
    parser.add_argument('--major-cjk', default='', help='可选：将 +mj-lt/+mj-ea 主题标题占位符还原为指定中文字体')
    parser.add_argument('--minor-cjk', default='', help='可选：将 +mn-lt/+mn-ea 主题正文字体占位符还原为指定中文字体')
    parser.add_argument('--art-direction', default='', help='可选：art-direction.json 路径，自动读取标题与正文锁定字体')
    args = parser.parse_args()
    report = repair_pptx_east_asian_fonts(
        args.pptx,
        args.catalog or None,
        args.fallback_cjk,
        major_cjk=args.major_cjk,
        minor_cjk=args.minor_cjk,
        art_direction_path=args.art_direction or None,
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
