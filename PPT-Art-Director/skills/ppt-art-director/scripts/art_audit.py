"""Read-only art-resource and editable-object evidence; no renderer or PPT engine."""
import argparse
import hashlib
import json
import posixpath
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

NS = {'a': 'http://schemas.openxmlformats.org/drawingml/2006/main',
      'p': 'http://schemas.openxmlformats.org/presentationml/2006/main',
      'r': 'http://schemas.openxmlformats.org/officeDocument/2006/relationships',
      's': 'http://www.w3.org/2000/svg'}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def pptx_inventory(path):
    pages = []
    with zipfile.ZipFile(path) as z:
        bad = z.testzip()
        if bad:
            raise ValueError(f'Corrupt package part: {bad}')
        rels = ET.fromstring(z.read('ppt/_rels/presentation.xml.rels'))
        targets = {r.attrib['Id']: r.attrib['Target'] for r in rels}
        pres = ET.fromstring(z.read('ppt/presentation.xml'))
        p_ns = '{' + NS['p'] + '}'
        total_effects = 0
        animated_pages = []
        transition_pages = []
        missing_animation_pages = []
        for i, slide in enumerate(pres.findall('p:sldIdLst/p:sldId', NS), 1):
            target = targets[slide.attrib['{' + NS['r'] + '}id']]
            name = target.lstrip('/') if target.startswith('/') else posixpath.normpath('ppt/' + target)
            root = ET.fromstring(z.read(name))
            texts = [''.join(p.itertext()) for p in root.findall('.//a:t', NS)]
            anim_effects = sum(
                1 for n in root.iter(p_ns + 'cTn')
                if n.get('presetClass') in ('entr', 'exit', 'emph', 'path')
            )
            has_timing = any(n.tag == p_ns + 'timing' for n in root.iter())
            has_transition = any(n.tag == p_ns + 'transition' for n in root.iter())
            total_effects += anim_effects
            if anim_effects > 0:
                animated_pages.append(i)
            else:
                missing_animation_pages.append(i)
            if has_transition:
                transition_pages.append(i)
            pages.append({'page': i, 'part': name, 'text': texts,
                          'text_runs': len(texts),
                          'shapes': len(root.findall('.//p:sp', NS)),
                          'pictures': len(root.findall('.//p:pic', NS)),
                          'graphic_frames': len(root.findall('.//p:graphicFrame', NS)),
                          'animation_effects': anim_effects,
                          'has_timing': has_timing,
                          'has_transition': has_transition})
        return {'kind': 'pptx', 'path': str(path), 'sha256': digest(path), 'pages': pages,
                'chart_parts': len([n for n in z.namelist() if n.startswith('ppt/charts/chart') and n.endswith('.xml')]),
                'animation_summary': {
                    'total_effects': total_effects,
                    'animated_pages': animated_pages,
                    'transition_pages': transition_pages,
                    'missing_animation_pages': missing_animation_pages,
                },
                'limits': 'Visible slide text/object/XML-timing evidence only; inspect notes, relationships, embedded data and actual slideshow playback separately.'}


def inspect(path):
    if path.is_file() and path.suffix.lower() == '.pptx':
        return pptx_inventory(path)
    source = path / 'svg_output'
    files = sorted(source.glob('*.svg'))
    if not files:
        raise ValueError('Expected PPTX or project with nonempty svg_output/')
    pages = []
    for file in files:
        root = ET.parse(file).getroot()
        pages.append({'file': file.name, 'sha256': digest(file), 'viewBox': root.get('viewBox'),
                      'text': [''.join(n.itertext()) for n in root.findall('.//s:text', NS)],
                      'images': [n.get('href') or n.get('{http://www.w3.org/1999/xlink}href')
                                 for n in root.findall('.//s:image', NS)]})
    return {'kind': 'project', 'path': str(path), 'pages': pages,
            'design_spec': (path / 'design_spec.md').is_file(),
            'spec_lock': (path / 'spec_lock.md').is_file(),
            'limits': 'Source inventory only; render every page and review source content/notes.'}


def local_asset(project, filename):
    if not isinstance(filename, str) or not filename:
        raise ValueError('Asset filename must be a nonempty string')
    path = (project / 'images' / filename).resolve()
    if not path.is_relative_to((project / 'images').resolve()):
        raise ValueError(f'Asset escapes images/: {filename}')
    if not path.is_file():
        raise ValueError(f'Missing asset: {filename}')
    return path


def image_evidence(path):
    try:
        from PIL import Image
    except ImportError as exc:
        raise ValueError('Image validation requires Pillow in the selected Python runtime') from exc
    with Image.open(path) as im:
        size, fmt = im.size, im.format
        im.verify()
    # verify validates container structure; load also exercises pixel decoding.
    with Image.open(path) as im:
        im.load()
    return {'file': path.name, 'width': size[0], 'height': size[1], 'format': fmt,
            'sha256': digest(path)}


def verify(project, pptx):
    data = inspect(project)
    errors = []
    resource = json.loads((project / 'images/art_backgrounds.json').read_text(encoding='utf-8-sig'))
    # Legacy bases are accepted; v0.2 describes visual roles, not a raster quota.
    variants = resource.get('variants')
    if variants is None:
        variants = {k: {'kind': 'raster', 'assets': [v]} for k, v in resource.get('bases', {}).items()}
    if not isinstance(variants, dict) or set(variants) != {'A', 'B', 'C'}:
        raise ValueError('variants must declare A/B/C visual roles')
    bases = variants
    images = []
    for key, variant in variants.items():
        if not isinstance(variant, dict) or variant.get('kind') not in ('native', 'raster', 'hybrid'):
            raise ValueError(f'Invalid implementation for role {key}')
        assets = variant.get('assets', [])
        if not isinstance(assets, list) or not all(isinstance(v, str) for v in assets):
            raise ValueError('assets must be a filename list')
        if variant['kind'] == 'raster' and not assets:
            errors.append(f'Raster role {key} has no assets')
        images.extend(image_evidence(local_asset(project, v)) for v in assets)
    deriv = resource.get('derivatives', {})
    if not isinstance(deriv, dict):
        raise ValueError('derivatives must map filenames to A/B/C')
    for filename, parent in deriv.items():
        image_evidence(local_asset(project, filename))
        if parent not in variants:
            errors.append(f'Invalid derivative lineage: {filename}')
    pages = {p['file']: p for p in data['pages']}
    usage = resource.get('usage', {})
    if not isinstance(usage, dict):
        raise ValueError('usage must map page filenames to A/B/C')
    for filename, base in usage.items():
        if filename not in pages or base not in variants:
            errors.append(f'Invalid page/base usage: {filename}: {base}')
            continue
        allowed = set(variants[base].get('assets', [])) | {f for f, b in deriv.items() if b == base}
        refs = {Path(h).name for h in pages[filename]['images'] if h}
        if variants[base]['kind'] == 'raster' and not refs.intersection({Path(f).name for f in allowed}):
            errors.append(f'Page does not reference its declared raster role: {filename}')
    for p in data['pages']:
        for href in p['images']:
            if not href or href.startswith('data:'):
                continue
            if '://' in href:
                errors.append(f'External image dependency: {p["file"]}: {href}')
                continue
            resolved = (project / 'svg_output' / href).resolve()
            if not resolved.is_relative_to(project) or not resolved.is_file():
                errors.append(f'Nonportable or missing image: {p["file"]}: {href}')
    output = pptx_inventory(pptx)
    if len(output['pages']) != len(pages):
        errors.append('Exported page count differs from SVG roster')
    for src, dst in zip(data['pages'], output['pages']):
        if src['text'] and not dst['text_runs']:
            errors.append(f'Native text missing on output page {dst["page"]}')
    manifest_path = project / 'images/image_prompts.json'
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding='utf-8-sig'))
        for item in manifest.get('items', []):
            filename = item.get('filename')
            if item.get('status') != 'Generated':
                errors.append(f'Unresolved image generation item: {filename}')
            elif filename:
                image_evidence(local_asset(project, filename))
    return {'passed': not errors, 'errors': errors, 'backgrounds': bases, 'image_evidence': images,
            'output': output, 'limits': 'Does not prove semantic fidelity, background role, crop quality or PowerPoint rendering.'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['inspect', 'verify'])
    parser.add_argument('input', type=Path)
    parser.add_argument('--pptx', type=Path)
    parser.add_argument('--out', type=Path, help='New evidence JSON file; refuses overwrite')
    args = parser.parse_args()
    try:
        if args.command == 'verify' and args.pptx is None:
            parser.error('verify requires --pptx')
        result = inspect(args.input.resolve()) if args.command == 'inspect' else verify(args.input.resolve(), args.pptx.resolve())
        value = json.dumps(result, ensure_ascii=False, indent=2)
        if args.out:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            with args.out.open('x', encoding='utf-8') as f:
                f.write(value + '\n')
        print(value)
        return 0 if result.get('passed', True) else 1
    except (OSError, ValueError, KeyError, TypeError, ET.ParseError, zipfile.BadZipFile) as exc:
        print(f'ERROR: {exc}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
