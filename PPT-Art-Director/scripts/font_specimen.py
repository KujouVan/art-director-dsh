"""Render a comparison of cataloged fonts on the slide's actual colors."""

import argparse
import json
import os
import sys
from pathlib import Path

from fontTools.ttLib import TTLibError
from PIL import Image, ImageChops, ImageColor, ImageDraw, ImageFont

if __package__ in (None, ''):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pad_fonts

DEFAULT_ROOT = Path(__file__).resolve().parents[1] / 'library/fonts'


def _parts(value):
    if isinstance(value, str):
        value = value.split(',')
    return [part.strip() for part in value or () if part.strip()]


def _select(fonts, queries, roles):
    if not queries:
        return [
            font for font in fonts
            if font.get('installed') is True
            and font.get('representative_id', font['id']) == font['id']
            and (not roles or roles.intersection(font.get('roles') or [font.get('role')]))
        ]

    chosen = {}
    for query in queries:
        needle = query.casefold()
        matches = []
        for font in fonts:
            names = [str(font.get(key) or '').casefold() for key in ('family', 'display_name')]
            if font['id'] == query:
                matches = [font]
                break
            if any(needle in name for name in names):
                matches.append(font)
        if not matches:
            raise ValueError(f'未找到字体：{query}')
        match = min(matches, key=lambda font: (
            needle not in [str(font.get(key) or '').casefold() for key in ('family', 'display_name')],
            font.get('render_ok', True) is not True,
            font.get('installed') is not True,
            font.get('representative_id', font['id']) != font['id'],
        ))
        chosen.setdefault(match['id'], match)
    return list(chosen.values())


def _sample(root, entry, text, size, bg, fg):
    font = ImageFont.truetype(str(pad_fonts.font_path(root, entry)), size, index=entry.get('face_index', 0))
    bounds = ImageDraw.Draw(Image.new('L', (1, 1))).multiline_textbbox((0, 0), text, font=font)
    left, top, right, bottom = bounds
    image = Image.new('RGB', (max(1, right - left) + 48, max(1, bottom - top) + 40), bg)
    ImageDraw.Draw(image).multiline_text((24 - left, 20 - top), text, font=font, fill=fg)
    return image if ImageChops.difference(image, Image.new('RGB', image.size, bg)).getbbox() else None


def _label_font():
    path = Path(os.environ.get('WINDIR', 'C:/Windows')) / 'Fonts/msyh.ttc'
    if path.is_file():
        return ImageFont.truetype(str(path), 18)
    return ImageFont.load_default()


def render_specimen(root, text, font_ids_or_queries=None, roles=None, bg='#181a20',
                    fg='#f4f3ee', size=56, limit=4, out_path=None):
    """Write a PNG and return the selected faces and rejected-sample reasons."""
    if not isinstance(text, str) or not text.strip():
        raise ValueError('请提供非空原句')
    if not isinstance(size, int) or size < 1:
        raise ValueError('字号必须为正整数')
    if not isinstance(limit, int) or not 1 <= limit <= 8:
        raise ValueError('比稿数量须在 1 到 8 之间')
    background = ImageColor.getcolor(bg, 'RGB')
    foreground = ImageColor.getcolor(fg, 'RGB')
    root = Path(root)
    output = Path(out_path) if out_path is not None else Path('specimen.png')
    fonts = pad_fonts.catalog(root)['fonts']
    candidates = _select(fonts, _parts(font_ids_or_queries), set(_parts(roles)))
    result = dict(output=str(output), text=text, bg=bg, fg=fg,
                  rendered=[], skipped_missing=[], skipped_blank=[])
    samples = []
    for entry in candidates:
        if len(samples) == limit:
            break
        family = entry['family']
        item = dict(id=entry['id'], family=family, display_name=entry.get('display_name') or family,
                    weight=entry.get('weight'), traits=entry.get('traits') or [],
                    roles=entry.get('roles') or ([entry['role']] if entry.get('role') else []))
        if entry.get('render_ok', True) is not True:
            result['skipped_blank'].append({**item, 'reason': entry.get('render_note') or 'render_ok=False'})
            continue
        try:
            coverage = pad_fonts.check_text(root, entry['id'], text)
            if not coverage['covered']:
                result['skipped_missing'].append({**item, 'missing': coverage['missing']})
                continue
            sample = _sample(root, entry, text, size, background, foreground)
        except (OSError, ValueError, TTLibError) as exc:
            result['skipped_blank'].append({**item, 'reason': str(exc)})
            continue
        if sample is None:
            result['skipped_blank'].append({**item, 'reason': '无非底色像素'})
            continue
        result['rendered'].append(item)
        samples.append((item, sample))

    info_font = _label_font()
    labels = [
        f"{item['display_name']}  /  {item['family']}  /  {item['weight'] or '—'}\n"
        + (' · '.join(item['traits']) or '—')
        for item, _ in samples
    ]
    ruler = ImageDraw.Draw(Image.new('L', (1, 1)))
    label_width = max((ruler.multiline_textbbox((0, 0), label, font=info_font)[2] for label in labels), default=0)
    width = max(600, label_width + 48, *(sample.width for _, sample in samples))
    label_height = 66
    height = sum(label_height + sample.height for _, sample in samples) or 84
    board = Image.new('RGB', (width, height), background)
    draw = ImageDraw.Draw(board)
    y = 0
    for label, (_, sample) in zip(labels, samples):
        draw.rectangle((0, y, width - 1, y + label_height - 1), fill='#eae8e3')
        draw.multiline_text((24, y + 9), label, fill='#20232a', font=info_font)
        board.paste(sample, (0, y + label_height))
        y += label_height + sample.height
    if not samples:
        draw.rectangle((0, 0, width - 1, height - 1), fill='#eae8e3')
        draw.text((24, 26), 'No renderable candidates. See the JSON result.', fill='#20232a', font=info_font)
    output.parent.mkdir(parents=True, exist_ok=True)
    board.save(output, format='PNG')
    return result


def add_specimen_arguments(parser):
    parser.add_argument('--text', required=True)
    parser.add_argument('--fonts', help='逗号分隔的字体 ID、家族或显示名称')
    parser.add_argument('--roles', help='逗号分隔的用途 ID')
    parser.add_argument('--bg', default='#181a20')
    parser.add_argument('--fg', default='#f4f3ee')
    parser.add_argument('--size', type=int, default=56)
    parser.add_argument('--limit', type=int, choices=range(1, 9), default=4)
    parser.add_argument('--out', type=Path, default=Path('specimen.png'))


def print_specimen(args, parser):
    try:
        result = render_specimen(args.root, args.text, args.fonts, args.roles,
                                 args.bg, args.fg, args.size, args.limit, args.out)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=DEFAULT_ROOT)
    add_specimen_arguments(parser)
    print_specimen(parser.parse_args(), parser)

