import tempfile
import unittest
import hashlib
import sys
import time
from pathlib import Path
from unittest.mock import patch
from PIL import Image
from pptx import Presentation
import app
from scripts import accept_output
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
import pad_fonts as fl


def replace_fixture(source, target):
    for delay in (0.1, 0.2, 0.4, None):
        try:
            return source.replace(target)
        except OSError as exc:
            if delay is None or getattr(exc, 'winerror', None) not in (5, 32, 33):
                raise
            time.sleep(delay)


class FontLibraryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.source = self.base / 'source'
        self.source.mkdir()
        self.root = self.base / 'library'
        fb = FontBuilder(1000, isTTF=True)
        fb.setupGlyphOrder(['.notdef', 'A'])
        fb.setupCharacterMap({65: 'A'})
        glyph = TTGlyphPen(None).glyph()
        fb.setupGlyf({'.notdef': glyph, 'A': glyph})
        fb.setupHorizontalMetrics({'.notdef': (600, 0), 'A': (600, 0)})
        fb.setupHorizontalHeader(ascent=800, descent=-200)
        fb.setupNameTable({
            'familyName': 'TestUniqueFace99',
            'styleName': 'Regular',
            'uniqueFontIdentifier': 'test',
            'fullName': 'TestUniqueFace99 Regular',
            'psName': 'TestUniqueFace99-Regular',
        })
        fb.setupOS2()
        fb.setupPost()
        fb.save(self.source / 'font.ttf')

    def test_dedup_and_missing_glyph(self):
        (self.source / 'duplicate.ttf').write_bytes((self.source / 'font.ttf').read_bytes())
        result = fl.import_fonts(self.source, self.root)
        self.assertEqual(len(result['fonts']), 1)
        entry = result['fonts'][0]
        self.assertEqual(len(entry['sources']), 2)
        self.assertTrue(fl.check_text(self.root, entry['id'], 'A')['covered'])
        self.assertEqual(fl.check_text(self.root, entry['id'], 'A米')['missing'], '米')
        self.assertEqual(len(fl.import_fonts(self.source, self.root)['fonts']), 1)

    def test_tampered_and_traversal_rejected(self):
        entry = fl.import_fonts(self.source, self.root)['fonts'][0]
        with self.assertRaises(ValueError):
            fl.font_path(self.root, {**entry, 'file': '../source/font.ttf'})
        (self.root / entry['file']).write_bytes(b'changed')
        with self.assertRaises(ValueError):
            fl.check_text(self.root, entry['id'], 'A')

    def test_bad_font_is_reported(self):
        (self.source / 'bad.ttf').write_bytes(b'bad')
        result = fl.import_fonts(self.source, self.root)
        self.assertEqual(len(result['fonts']), 1)
        self.assertEqual(len(result['errors']), 1)

    def test_installed_detection_and_user_install(self):
        sys_fonts = self.base / 'sys_fonts'
        sys_fonts.mkdir()
        entry = fl.import_fonts(self.source, self.root)['fonts'][0]

        cat_before = fl.catalog(self.root, font_dirs=[sys_fonts], reg_names=set())
        self.assertFalse(cat_before['fonts'][0]['installed'])
        chk_before = fl.check_text(self.root, entry['id'], 'A', font_dirs=[sys_fonts], reg_names=set())
        self.assertFalse(chk_before['installed_verified'])

        installed = fl.install_font(self.root, entry['id'], user_fonts_dir=sys_fonts, register_system=False)
        self.assertTrue(installed['installed'])
        self.assertTrue(Path(installed['installed_path']).is_file())

        cat_after = fl.catalog(self.root, font_dirs=[sys_fonts], reg_names=set())
        self.assertTrue(cat_after['fonts'][0]['installed'])
        chk_after = fl.check_text(self.root, entry['id'], 'A', font_dirs=[sys_fonts], reg_names=set())
        self.assertTrue(chk_after['installed_verified'])

    def test_pptx_east_asian_font_slot_repair_and_idempotency(self):
        import hashlib
        import json
        import zipfile
        from lxml import etree
        from pptx import Presentation
        from scripts.fix_pptx_fonts import repair_pptx_east_asian_fonts, A_NS

        cat_file = self.base / 'catalog.json'
        cat_file.write_text(json.dumps({
            'fonts': [
                {'family': 'YouSheBiaoTiHei', 'full_name': 'YouSheBiaoTiHei', 'postscript_name': 'YouSheBiaoTiHei', 'cjk_glyphs': 6763, 'weight': 400, 'installed': True},
                {'family': 'Unbounded Sans', 'full_name': 'Unbounded Sans', 'postscript_name': 'UnboundedSans', 'cjk_glyphs': 10723, 'weight': 400, 'installed': True},
                {'family': 'Bebas Neue', 'full_name': 'Bebas Neue', 'postscript_name': 'BebasNeue', 'cjk_glyphs': 0, 'weight': 400, 'installed': True},
            ]
        }, ensure_ascii=False), encoding='utf-8')

        prs = Presentation()
        slide = prs.slides.add_slide(prs.slide_layouts[6])
        tb = slide.shapes.add_textbox(100000, 100000, 5000000, 1000000)
        p1 = tb.text_frame.paragraphs[0]
        r1 = p1.add_run(); r1.text = '火花开播了'
        r2 = p1.add_run(); r2.text = 'ON AIR 01'
        r3 = p1.add_run(); r3.text = '中文混排'
        pptx_file = self.base / 'sample.pptx'
        prs.save(pptx_file)

        # Inject the exact SVG->PPTX bug XML patterns:
        # r1: latin=YouSheBiaoTiHei, ea=Microsoft YaHei
        # r2: latin=Bebas Neue, ea=Bebas Neue (pure English run -> must remain Bebas Neue)
        # r3: latin=Bebas Neue, ea=Bebas Neue on CJK text -> ea must switch to Unbounded Sans while latin stays Bebas Neue
        with zipfile.ZipFile(pptx_file, 'r') as zin:
            entries = zin.infolist()
            raw = zin.read('ppt/slides/slide1.xml')
            root = etree.fromstring(raw)
            runs = list(root.iter(f'{{{A_NS}}}r'))
            specs = [
                ('YouSheBiaoTiHei', 'Microsoft YaHei'),
                ('Bebas Neue', 'Bebas Neue'),
                ('Bebas Neue', 'Bebas Neue'),
            ]
            for r_el, (lat, ea) in zip(runs, specs):
                rpr = r_el.find(f'{{{A_NS}}}rPr')
                if rpr is None:
                    rpr = etree.Element(f'{{{A_NS}}}rPr')
                    r_el.insert(0, rpr)
                el_lat = etree.SubElement(rpr, f'{{{A_NS}}}latin'); el_lat.set('typeface', lat)
                el_ea = etree.SubElement(rpr, f'{{{A_NS}}}ea'); el_ea.set('typeface', ea)
            patched_xml = etree.tostring(root, xml_declaration=True, encoding='UTF-8', standalone=True)
            tmp = self.base / 'sample_bug.pptx'
            with zipfile.ZipFile(tmp, 'w', compression=zipfile.ZIP_DEFLATED) as zout:
                for info in entries:
                    zout.writestr(info, patched_xml if info.filename == 'ppt/slides/slide1.xml' else zin.read(info.filename))
        replace_fixture(tmp, pptx_file)

        res1 = repair_pptx_east_asian_fonts(pptx_file, cat_file)
        self.assertTrue(res1['modified'])
        self.assertEqual(res1['fixed_runs'], 2)

        with zipfile.ZipFile(pptx_file, 'r') as zin:
            root = etree.fromstring(zin.read('ppt/slides/slide1.xml'))
            runs = list(root.iter(f'{{{A_NS}}}r'))
            faces = [
                (r.find(f'{{{A_NS}}}rPr/{{{A_NS}}}latin').get('typeface'), r.find(f'{{{A_NS}}}rPr/{{{A_NS}}}ea').get('typeface'))
                for r in runs
            ]
        self.assertEqual(faces, [
            ('YouSheBiaoTiHei', 'YouSheBiaoTiHei'),
            ('Bebas Neue', 'Bebas Neue'),
            ('Bebas Neue', 'Unbounded Sans'),
        ])

        # Second pass must be a strict no-op preserving exact SHA-256
        sha_before = hashlib.sha256(pptx_file.read_bytes()).hexdigest()
        res2 = repair_pptx_east_asian_fonts(pptx_file, cat_file)
        self.assertFalse(res2['modified'])
        self.assertEqual(res2['fixed_runs'], 0)
        self.assertEqual(hashlib.sha256(pptx_file.read_bytes()).hexdigest(), sha_before)

    @unittest.skipUnless(sys.platform == 'win32', 'requires Windows file sharing semantics')
    def test_fixture_replace_retries_locked_destination(self):
        target = self.base / 'sample.pptx'
        source = self.base / 'sample_bug.pptx'
        target.write_bytes(b'original')
        source.write_bytes(b'patched')
        with target.open('rb') as reader:
            with patch.object(time, 'sleep', side_effect=lambda delay: reader.close()) as wait:
                replace_fixture(source, target)
        wait.assert_called_once_with(0.1)
        self.assertEqual(target.read_bytes(), b'patched')
        self.assertFalse(source.exists())

    def test_font_classification_categories_and_aliases(self):
        c_serif = fl.classify_font({'family': 'Source Han Serif CN', 'full_name': 'Source Han Serif CN SemiBold', 'cjk_glyphs': 20971, 'weight': 600, 'sources': ['思源宋体-SemiBold.otf']})
        self.assertEqual(c_serif['usage_tier'], 'ppt_content')
        self.assertEqual(c_serif['role'], 'hero_title')
        self.assertIn('思源宋体', c_serif['display_name'])

        c_body = fl.classify_font({'family': 'FZLanTingHei-L-GBK', 'full_name': 'FZLanTingHei-L-GBK', 'cjk_glyphs': 20902, 'weight': 400, 'sources': ['兰亭细黑 GBK.TTF.ttf']})
        self.assertEqual(c_body['usage_tier'], 'ppt_content')
        self.assertEqual(c_body['role'], 'body_reading')

        c_en_title = fl.classify_font({'family': 'Bebas Neue', 'full_name': 'Bebas Neue Regular', 'cjk_glyphs': 0, 'weight': 400, 'sources': []})
        self.assertEqual(c_en_title['usage_tier'], 'ppt_content')
        self.assertEqual(c_en_title['role'], 'english_title')

        c_en_body = fl.classify_font({'family': 'Open Baskerville 0.0.53', 'full_name': 'Open Baskerville 0.0.53', 'cjk_glyphs': 0, 'weight': 400, 'sources': []})
        self.assertEqual(c_en_body['usage_tier'], 'ppt_content')
        self.assertEqual(c_en_body['role'], 'body_reading')

        c_metric = fl.classify_font({'family': 'Machine56 DB02', 'full_name': 'Machine56 DB02', 'cjk_glyphs': 0, 'weight': 400, 'sources': []})
        self.assertEqual(c_metric['usage_tier'], 'decor_only')
        self.assertEqual(c_metric['role'], 'metric_index')

        c_decor = fl.classify_font({'family': 'Ancient', 'full_name': 'Ancient', 'cjk_glyphs': 0, 'weight': 400, 'sources': []})
        self.assertEqual(c_decor['usage_tier'], 'decor_only')
        self.assertEqual(c_decor['role'], 'latin_display_decor')

        c_thin = fl.classify_font({'family': 'Noto Sans SC', 'full_name': 'Noto Sans SC Thin', 'cjk_glyphs': 20976, 'weight': 100, 'sources': []})
        self.assertEqual(c_thin['usage_tier'], 'decor_only')
        self.assertEqual(c_thin['role'], 'decor_accent')

        # Representative deduplication collapses adjacent Montserrat weights
        sample_group = [
            {'id': 'm400', 'family': 'Montserrat', 'subfamily': 'Regular', 'weight': 400, 'installed': True},
            {'id': 'm500', 'family': 'Montserrat', 'subfamily': 'Medium', 'weight': 500, 'installed': True},
        ]
        fl.mark_representatives(sample_group)
        self.assertEqual(sample_group[0]['representative_id'], 'm400')
        self.assertEqual(sample_group[1]['representative_id'], 'm400')

        # Multi-role tags, visual traits, override persistence, and render health check
        c_nz = fl.classify_font({'family': 'inpin nanzhengbeizhanNZBZti', 'full_name': 'inpin nanzhengbeizhanNZBZti', 'cjk_glyphs': 6781, 'weight': 400, 'sources': ['印品南征北战体NZBZ.ttf']})
        self.assertIn('hero_title', c_nz['roles'])
        self.assertIn('section_subhead', c_nz['roles'])
        self.assertIn('粗重', c_nz['traits'])

        imported = fl.import_fonts(self.source, self.root)['fonts'][0]
        ov = fl.save_font_override(self.root, imported['id'], roles=['hero_title', 'section_subhead'], traits=['硬朗', '切角'])
        self.assertEqual(ov['roles'], ['hero_title', 'section_subhead'])
        self.assertEqual(ov['traits'], ['硬朗', '切角'])
        self.assertTrue(ov['user_overridden'])


class AcceptanceTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        paths = patch.multiple(app, PROJECTS=root/'projects', LIBRARY=root/'library')
        paths.start()
        self.addCleanup(paths.stop)
        self.folder = app.PROJECTS/'test'
        self.path = self.folder/'output/deck.pptx'
        self.path.parent.mkdir(parents=True)
        prs = Presentation()
        for title in ('第一页', '第二页'):
            slide = prs.slides.add_slide(prs.slide_layouts[6])
            run = slide.shapes.add_textbox(0, 0, 1000000, 500000).text_frame.paragraphs[0].add_run()
            run.text = title
            run.font.name = 'YouSheBiaoTiHei'
        prs.save(self.path)
        source = self.folder/'original/source.pptx'
        source.parent.mkdir()
        source.write_bytes(self.path.read_bytes())
        self.source_digest = hashlib.sha256(source.read_bytes()).hexdigest()
        app.save_project({'id': 'test', 'pages': 2, 'source_sha256': self.source_digest})
        self.catalog = app.LIBRARY/'fonts/catalog.json'

    def render(self, path, previews):
        self.assertEqual(previews.name, hashlib.sha256(path.read_bytes()).hexdigest()[:12])
        previews.mkdir(parents=True)
        for i, color in enumerate(('red', 'blue'), 1):
            Image.new('RGB', (32, 18), color).save(previews/f'{i:03}.png')
        return 2

    def test_repair_render_review_and_rejected_resubmissions(self):
        app.write_json(self.catalog, {'fonts': []})
        with patch.object(app, 'render_pptx', side_effect=self.render) as render:
            first = accept_output.accept('test', 'deck.pptx')
        render.assert_called_once()
        digest = hashlib.sha256(self.path.read_bytes()).hexdigest()
        self.assertNotEqual(digest, self.source_digest)
        self.assertEqual(first['output_sha256'], digest)
        self.assertEqual(first['ea_font_fix']['fixed_runs'], 2)
        self.assertEqual(first['previews'], [f'previews/{digest[:12]}/{i:03}.png' for i in (1, 2)])
        self.assertEqual(app.read_json(self.folder/'technical-check.json'), first)

        pages = []
        for i, name in enumerate(first['previews'], 1):
            data = (self.folder/name).read_bytes()
            backup = (self.folder/name).with_name(f'backup-{i}.png')
            backup.write_bytes(data)
            pages.append(dict(page=i, render=backup.relative_to(self.folder).as_posix(),
                              render_sha256=hashlib.sha256(data).hexdigest(), verdict='pass',
                              observation='checked', anchor_relation='checked', semantic_review='checked', repairs=[]))
        review = dict(output_sha256=digest, deck_review='checked', unresolved=[], pages=pages[::-1])
        review_path = self.folder/'review.json'
        app.write_json(review_path, review)
        second = accept_output.accept('test', 'deck.pptx', review_path)
        self.assertFalse(second['ea_font_fix']['modified'])
        self.assertEqual(second['output_sha256'], digest)
        self.assertEqual(app.project('test')['status'], 'static_reviewed')
        self.assertEqual(app.read_json(self.folder/'visual-check.json'), review)

        saved = {name: (self.folder/name).read_bytes() for name in
                 ('technical-check.json', 'visual-check.json', 'project.json')}
        old = self.folder/'old.png'
        Image.new('RGB', (32, 18), 'green').save(old)
        swapped = [{**p, 'page': 3-p['page']} for p in pages]
        stale = [{**pages[0], 'render': old.name, 'render_sha256': hashlib.sha256(old.read_bytes()).hexdigest()}, pages[1]]
        for change in ({'pages': swapped}, {'pages': stale}, {'unresolved': ['pending']}, {'output_sha256': 'wrong'}):
            with self.subTest(change=change):
                app.write_json(review_path, {**review, **change})
                with self.assertRaises(ValueError):
                    accept_output.accept('test', 'deck.pptx', review_path)
                for name, data in saved.items():
                    self.assertEqual((self.folder/name).read_bytes(), data)

    def test_catalog_missing(self):
        with patch.object(app, 'render_pptx', side_effect=self.render):
            report = accept_output.accept('test', 'deck.pptx')
        self.assertEqual(report['ea_font_fix'], {'skipped': True})
        self.assertEqual(report['output_sha256'], self.source_digest)

    def test_windows_font_repair_lock_retries(self):
        app.write_json(self.catalog, {'fonts': []})
        for code, failures, succeeds in ((32, 1, True), (33, 4, False), (5, 1, False)):
            with self.subTest(code=code):
                error = PermissionError('locked')
                error.winerror = code
                effects = [error] * failures + [{'modified': True}]
                with patch.object(accept_output, 'repair_pptx_east_asian_fonts', side_effect=effects) as repair, \
                     patch.object(accept_output.time, 'sleep') as sleep:
                    if succeeds:
                        self.assertTrue(accept_output._repair_fonts(self.path, self.catalog)['modified'])
                    else:
                        with self.assertRaises(PermissionError) as caught:
                            accept_output._repair_fonts(self.path, self.catalog)
                        self.assertIs(caught.exception, error)
                    self.assertEqual(repair.call_count, failures + int(succeeds))
                    self.assertEqual(sleep.call_count, repair.call_count - 1)

    @unittest.skipUnless(sys.platform == 'win32', 'requires Windows file sharing semantics')
    def test_repair_after_windows_reader_releases_file(self):
        app.write_json(self.catalog, {'fonts': []})
        with self.path.open('rb') as reader:
            with patch.object(accept_output.time, 'sleep', side_effect=lambda delay: reader.close()) as wait:
                result = accept_output._repair_fonts(self.path, self.catalog)
        wait.assert_called_once()
        self.assertEqual(result['fixed_runs'], 2)

    def test_theme_placeholders_art_direction_and_mixed_latin_repair(self):
        import zipfile
        from lxml import etree
        from scripts.fix_pptx_fonts import repair_pptx_east_asian_fonts, A_NS

        work = self.folder.parent
        cat_file = work / 'catalog_theme.json'
        app.write_json(cat_file, {
            'fonts': [
                {
                    'id': 'serif-id',
                    'family': 'Source Han Serif CN',
                    'full_name': 'Source Han Serif CN SemiBold',
                    'subfamily': 'SemiBold',
                    'postscript_name': 'SourceHanSerifCN-SemiBold',
                    'cjk_glyphs': 20971,
                    'weight': 600,
                    'installed': True,
                },
                {
                    'id': 'body-id',
                    'family': 'FZLanTingHei-L-GBK',
                    'full_name': 'FZLanTingHei-L-GBK',
                    'subfamily': 'Regular',
                    'postscript_name': 'FZLTXHK',
                    'cjk_glyphs': 20902,
                    'weight': 400,
                    'installed': True,
                },
                {
                    'id': 'abril-id',
                    'family': 'Abril Fatface',
                    'full_name': 'Abril Fatface',
                    'subfamily': 'Regular',
                    'postscript_name': 'AbrilFatface-Regular',
                    'cjk_glyphs': 0,
                    'weight': 400,
                    'installed': True,
                },
            ]
        })
        art_dir_file = work / 'art-direction.json'
        app.write_json(art_dir_file, {
            'typography': [
                {'role': 'hero_title', 'id': 'serif-id', 'family': 'Source Han Serif CN'},
                {'role': 'body_reading', 'id': 'body-id', 'family': 'FZLanTingHei-L-GBK'},
            ]
        })

        prs = Presentation()
        slide = prs.slides.add_slide(prs.slide_layouts[6])
        tb = slide.shapes.add_textbox(100000, 100000, 6000000, 1200000)
        p = tb.text_frame.paragraphs[0]
        r_title = p.add_run(); r_title.text = '宇智波鼬'
        r_body = p.add_run(); r_body.text = '化鸦无敌帧'
        r_mixed = p.add_run(); r_mixed.text = '01 释放 +1 格'
        r_latin = p.add_run(); r_latin.text = 'ACT 01'
        pptx_file = work / 'theme_bug.pptx'
        prs.save(pptx_file)

        # Inject flat-mode +mj/+mn theme placeholders + faux bold on title + YaHei on mixed Abril Fatface run
        with zipfile.ZipFile(pptx_file, 'r') as zin:
            entries = zin.infolist()
            root = etree.fromstring(zin.read('ppt/slides/slide1.xml'))
            runs = list(root.iter(f'{{{A_NS}}}r'))
            specs = [
                ('+mj-lt', '+mj-ea', '1', '4800'),
                ('+mn-lt', '+mn-ea', '0', '1600'),
                ('Abril Fatface', 'Microsoft YaHei', '0', '2000'),
                ('Abril Fatface', 'Abril Fatface', '0', '1600'),
            ]
            for r_el, (lat, ea, bold, sz) in zip(runs, specs):
                rpr = r_el.find(f'{{{A_NS}}}rPr')
                if rpr is None:
                    rpr = etree.Element(f'{{{A_NS}}}rPr')
                    r_el.insert(0, rpr)
                rpr.set('b', bold)
                rpr.set('sz', sz)
                for tag in ('latin', 'ea', 'cs'):
                    old = rpr.find(f'{{{A_NS}}}{tag}')
                    if old is not None:
                        rpr.remove(old)
                el_lat = etree.SubElement(rpr, f'{{{A_NS}}}latin'); el_lat.set('typeface', lat)
                el_ea = etree.SubElement(rpr, f'{{{A_NS}}}ea'); el_ea.set('typeface', ea)
            patched_slide = etree.tostring(root, xml_declaration=True, encoding='UTF-8', standalone=True)
            tmp = work / 'theme_bug_injected.pptx'
            with zipfile.ZipFile(tmp, 'w', compression=zipfile.ZIP_DEFLATED) as zout:
                for info in entries:
                    zout.writestr(info, patched_slide if info.filename == 'ppt/slides/slide1.xml' else zin.read(info.filename))
        replace_fixture(tmp, pptx_file)

        res1 = repair_pptx_east_asian_fonts(pptx_file, cat_file, art_direction_path=art_dir_file)
        self.assertTrue(res1['modified'])
        self.assertTrue(res1['patched_theme'])
        self.assertEqual(res1['resolved_major'], 'Source Han Serif CN SemiBold')
        self.assertEqual(res1['resolved_minor'], 'FZLanTingHei-L-GBK')
        self.assertEqual(res1['fixed_runs'], 3)

        with zipfile.ZipFile(pptx_file, 'r') as zin:
            root = etree.fromstring(zin.read('ppt/slides/slide1.xml'))
            runs = list(root.iter(f'{{{A_NS}}}r'))
            observed = [
                (
                    r.find(f'{{{A_NS}}}rPr').get('b'),
                    r.find(f'{{{A_NS}}}rPr/{{{A_NS}}}latin').get('typeface'),
                    r.find(f'{{{A_NS}}}rPr/{{{A_NS}}}ea').get('typeface'),
                )
                for r in runs
            ]
            theme_xml = zin.read('ppt/theme/theme1.xml').decode('utf-8')
        self.assertEqual(observed, [
            ('0', 'Source Han Serif CN SemiBold', 'Source Han Serif CN SemiBold'),
            ('0', 'FZLanTingHei-L-GBK', 'FZLanTingHei-L-GBK'),
            ('0', 'Abril Fatface', 'Source Han Serif CN SemiBold'),
            ('0', 'Abril Fatface', 'Abril Fatface'),
        ])
        self.assertIn('Source Han Serif CN SemiBold', theme_xml)
        self.assertIn('FZLanTingHei-L-GBK', theme_xml)

        # Strict idempotency on second pass
        sha_before = hashlib.sha256(pptx_file.read_bytes()).hexdigest()
        res2 = repair_pptx_east_asian_fonts(pptx_file, cat_file, art_direction_path=art_dir_file)
        self.assertFalse(res2['modified'])
        self.assertEqual(res2['fixed_runs'], 0)
        self.assertFalse(res2['patched_theme'])
        self.assertEqual(hashlib.sha256(pptx_file.read_bytes()).hexdigest(), sha_before)

    def test_accept_output_auto_discovers_art_direction_fonts(self):
        import zipfile
        from lxml import etree
        from scripts.fix_pptx_fonts import A_NS

        app.write_json(self.catalog, {
            'fonts': [
                {'id': 's1', 'family': 'Source Han Serif CN', 'full_name': 'Source Han Serif CN SemiBold', 'subfamily': 'SemiBold', 'cjk_glyphs': 20971, 'weight': 600, 'installed': True},
                {'id': 'b1', 'family': 'FZLanTingHei-L-GBK', 'full_name': 'FZLanTingHei-L-GBK', 'subfamily': 'Regular', 'cjk_glyphs': 20902, 'weight': 400, 'installed': True},
            ]
        })
        job_dir = self.folder / 'jobs' / 'job-font-test'
        job_dir.mkdir(parents=True, exist_ok=True)
        app.write_json(job_dir / 'request.json', {'stage': 'deck', 'design_options': {}})
        app.write_json(job_dir / 'art-direction.json', {
            'typography': [
                {'role': 'hero_title', 'id': 's1', 'family': 'Source Han Serif CN'},
                {'role': 'body_reading', 'id': 'b1', 'family': 'FZLanTingHei-L-GBK'},
            ]
        })
        proj = app.project('test')
        proj['active_job'] = 'job-font-test'
        app.save_project(proj)

        # Rewrite deck.pptx slide1 to use +mj-lt/+mj-ea
        with zipfile.ZipFile(self.path, 'r') as zin:
            entries = zin.infolist()
            root = etree.fromstring(zin.read('ppt/slides/slide1.xml'))
            for r_el in root.iter(f'{{{A_NS}}}r'):
                rpr = r_el.find(f'{{{A_NS}}}rPr')
                if rpr is not None:
                    lat = rpr.find(f'{{{A_NS}}}latin')
                    ea = rpr.find(f'{{{A_NS}}}ea')
                    if lat is not None:
                        lat.set('typeface', '+mj-lt')
                    if ea is not None:
                        ea.set('typeface', '+mj-ea')
            patched = etree.tostring(root, xml_declaration=True, encoding='UTF-8', standalone=True)
            tmp = self.folder.parent / 'deck_theme.pptx'
            with zipfile.ZipFile(tmp, 'w', compression=zipfile.ZIP_DEFLATED) as zout:
                for info in entries:
                    zout.writestr(info, patched if info.filename == 'ppt/slides/slide1.xml' else zin.read(info.filename))
        replace_fixture(tmp, self.path)

        with patch.object(app, 'render_pptx', side_effect=self.render):
            report = accept_output.accept('test', 'deck.pptx')
        self.assertTrue(report['ea_font_fix']['modified'])
        self.assertEqual(report['ea_font_fix']['resolved_major'], 'Source Han Serif CN SemiBold')
        self.assertEqual(report['ea_font_fix']['resolved_minor'], 'FZLanTingHei-L-GBK')
        self.assertGreaterEqual(report['ea_font_fix']['fixed_runs'], 1)


if __name__ == '__main__':
    unittest.main()
