import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from PIL import Image

import pad_fonts
from scripts.font_specimen import render_specimen


class FontSpecimenTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.root = self.base / 'catalog'
        source = self.base / 'source'
        source.mkdir()
        self._build_font(source / 'visible.ttf', 'Specimen Visible', True)
        self._build_font(source / 'blank.ttf', 'Specimen Blank', False)
        fonts = pad_fonts.import_fonts(source, self.root)['fonts']
        self.visible = next(font for font in fonts if font['family'] == 'Specimen Visible')
        self.blank = next(font for font in fonts if font['family'] == 'Specimen Blank')

    @staticmethod
    def _build_font(path, family, visible):
        builder = FontBuilder(1000, isTTF=True)
        builder.setupGlyphOrder(['.notdef', 'A'])
        builder.setupCharacterMap({65: 'A'})
        pen = TTGlyphPen(None)
        if visible:
            pen.moveTo((60, 0))
            pen.lineTo((540, 0))
            pen.lineTo((540, 650))
            pen.lineTo((60, 650))
            pen.closePath()
        builder.setupGlyf({'.notdef': TTGlyphPen(None).glyph(), 'A': pen.glyph()})
        builder.setupHorizontalMetrics({'.notdef': (600, 0), 'A': (600, 60 if visible else 0)})
        builder.setupHorizontalHeader(ascent=800, descent=-200)
        builder.setupNameTable({
            'familyName': family,
            'styleName': 'Regular',
            'uniqueFontIdentifier': family,
            'fullName': family,
            'psName': family.replace(' ', '-'),
        })
        builder.setupOS2()
        builder.setupPost()
        builder.save(path)

    def _assert_colors(self, path):
        with Image.open(path) as image:
            self.assertEqual(image.format, 'PNG')
            colors = {color for _, color in image.convert('RGB').getcolors(image.width * image.height)}
        self.assertIn((27, 25, 36), colors)
        self.assertIn((255, 246, 232), colors)

    def test_custom_colors_and_missing_character(self):
        output = self.base / 'specimen.png'
        result = render_specimen(self.root, 'A', ['specimen visible'], bg='#1b1924',
                                 fg='#fff6e8', out_path=output)
        self.assertEqual([row['id'] for row in result['rendered']], [self.visible['id']])
        self._assert_colors(output)
        missing = render_specimen(self.root, 'A米', [self.visible['id']], out_path=output)
        self.assertEqual(missing['rendered'], [])
        self.assertEqual(missing['skipped_missing'][0]['missing'], '米')

    def test_roles_and_bad_pixel_candidates(self):
        visible = {**self.visible, 'installed': True, 'render_ok': True,
                   'roles': ['section_subhead', 'hero_title'], 'traits': ['Bold']}
        flagged = {**self.blank, 'id': 'flagged', 'representative_id': 'flagged', 'installed': True, 'render_ok': False,
                   'render_note': 'broken head', 'roles': ['hero_title']}
        blank = {**self.blank, 'installed': True, 'render_ok': True, 'roles': ['hero_title']}
        ignored = {**visible, 'id': 'other-variant', 'representative_id': visible['id']}
        with patch.object(pad_fonts, 'catalog', return_value={'fonts': [flagged, blank, ignored, visible]}):
            result = render_specimen(self.root, 'A', roles=['hero_title'], out_path=self.base / 'roles.png')
        self.assertEqual([row['id'] for row in result['rendered']], [visible['id']])
        self.assertEqual([row['id'] for row in result['skipped_blank']], ['flagged', blank['id']])
        self.assertEqual(result['skipped_blank'][0]['reason'], 'broken head')
        self.assertEqual(result['skipped_blank'][1]['reason'], '无非底色像素')

    def test_both_cli_entry_points(self):
        scripts = Path(__file__).resolve().parents[1] / 'scripts'
        for command in (['font_library.py', 'specimen'], ['font_specimen.py']):
            with self.subTest(command=command):
                output = self.base / f"{command[0]}.png"
                args = [str(scripts / command[0]), '--root', str(self.root), *command[1:]]
                run = subprocess.run(
                    [sys.executable, '-X', 'utf8', *args, '--text', 'A',
                     '--fonts', self.visible['id'], '--bg', '#1b1924', '--fg', '#fff6e8',
                     '--out', str(output)],
                    capture_output=True, encoding='utf-8', check=True,
                )
                self.assertEqual(json.loads(run.stdout)['output'], str(output))
                self._assert_colors(output)

