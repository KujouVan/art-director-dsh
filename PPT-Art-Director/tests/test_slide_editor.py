"""单页编辑的对象定位、保存、失败回退与历史版本检查。"""
import base64
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from PIL import Image
from pptx import Presentation
from pptx.util import Inches

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app
from delivery_check import digest


class SlideEditorTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        replace = patch.object(app, 'PROJECTS', root)
        replace.start()
        self.addCleanup(replace.stop)
        self.pid = 'test-slide'
        self.folder = root / self.pid
        self.source = self.folder / 'original/source.pptx'
        self.preview = self.folder / 'previews/original'
        for subdir in [self.source.parent, self.preview, self.folder / 'output']:
            subdir.mkdir(parents=True)
        deck = Presentation()
        cover = deck.slides.add_slide(deck.slide_layouts[0])
        cover.shapes.title.text = '母版标题'
        slide = deck.slides.add_slide(deck.slide_layouts[6])
        group = slide.shapes.add_group_shape()
        obj = group.shapes.add_textbox(Inches(1), Inches(1), Inches(2), Inches(1))
        group.width = Inches(4)
        group.left = Inches(2)
        p = obj.text_frame.paragraphs[0]
        for label, bold in [('保留', True), ('原文', False), ('结尾', True)]:
            run = p.add_run()
            run.text = label
            run.font.bold = bold
        p.add_line_break()
        p.add_run().text = '第二行'
        deck.save(self.source)
        self.sha = digest(self.source)
        self.ink = 'white'
        self.render(self.source, self.preview)
        self.project = dict(id=self.pid, pages=2, source_sha256=self.sha, status='ready')
        app.save_project(self.project)
        render = patch.object(app, 'render_pptx', side_effect=self.render)
        self.renderer = render.start()
        self.addCleanup(render.stop)

    def render(self, source, target, *, page=None):
        target.mkdir(exist_ok=True)
        for n in range(1, 2 if page else 3):
            Image.new('RGB', (128, 72), self.ink).save(target / f'{n:03}.png')
        return 1 if page else 2

    def action(self, name, body):
        return app.Handler.action(None, '/api/slide-' + name, body)

    def load(self, page=2, version='original'):
        body = dict(project=self.pid, version_id=version, page=page)
        info = self.action('objects', body)
        item = next(x for x in info['objects'] if x['text'])
        body.update(revision=info['revision'], changes={item['id']: {'x': .3}})
        return body, item

    def test_preview_only_renders_one_page(self):
        body, item = self.load()
        self.assertAlmostEqual(item['x'], .2)
        self.assertAlmostEqual(item['width'], .4)
        self.assertEqual(item['text'], '保留原文结尾\n第二行')
        result = self.action('preview', body)
        self.assertEqual(self.renderer.call_args.kwargs, {'page': 2})
        self.assertTrue(base64.b64decode(result['png']).startswith(b'\x89PNG'))
        self.assertEqual(app.project(self.pid), self.project)
        self.assertEqual(list((self.folder / 'output').iterdir()), [])
        self.assertFalse(list(self.folder.glob('.slide-edit-*')))

    def test_save_typography_position_and_idempotency(self):
        body, item = self.load()
        body['changes'][item['id']].update(text='保留新正文结尾\n第二行')
        saved = self.action('save', body)
        self.assertEqual(saved, self.action('save', body))
        self.renderer.assert_called_once()
        out = self.folder / saved['output']
        self.assertEqual(digest(self.source), self.sha)
        self.assertTrue((self.folder / saved['contact_sheet']).is_file())
        self.assertEqual(saved['status'], 'technical_verified')
        self.assertEqual(saved['unchanged_pages_check']['checked_pages'], [1])
        with ZipFile(self.source) as before, ZipFile(out) as after:
            self.assertEqual(before.namelist(), after.namelist())
            self.assertEqual([k for k in before.namelist() if before.read(k) != after.read(k)],
                             ['ppt/slides/slide2.xml'])
        obj = Presentation(out).slides[1].shapes[0].shapes[0]
        self.assertEqual(obj.left, Inches(1.5))
        self.assertEqual(obj.text, '保留新正文结尾\v第二行')
        runs = obj.text_frame.paragraphs[0].runs
        self.assertEqual([(r.text, r.font.bold) for r in runs[:3]],
                         [('保留', True), ('新正文', False), ('结尾', True)])
        _, reopened = self.load(version=saved['active_version_id'])
        self.assertAlmostEqual(reopened['x'], .3)

    def test_title_with_inherited_geometry(self):
        body, item = self.load(page=1)
        body['changes'][item['id']].update(text='新标题', y=.1)
        saved = self.action('save', body)
        out = Presentation(self.folder / saved['output'])
        title = out.slides[0].shapes.title
        self.assertEqual(title.text, '新标题')
        self.assertEqual(title.left, int(out.slide_width * .3))
        self.assertEqual(title.top, int(out.slide_height * .1))
        self.assertEqual(digest(self.source), self.sha)

    def test_historical_review_and_stale_retry(self):
        old = self.folder / 'output/old.pptx'
        shutil.copy2(self.source, old)
        shutil.copytree(self.preview, self.folder / 'previews/old')
        self.project.update(output='output/old.pptx', output_preview='previews/old',
                            status='static_reviewed', latest_scorecard={'total': 92})
        app.save_project(self.project)
        app.write_json(self.folder / 'visual-check.json', dict(output_sha256=self.sha, unresolved=[]))
        version = app.list_versions(self.pid)['active_version_id']
        body, _ = self.load(version=version)
        saved = self.action('save', body)
        self.assertEqual(len(saved['versions']), 2)
        self.assertNotIn('latest_scorecard', saved)
        self.assertEqual(digest(old), self.sha)
        self.assertEqual(app.select_version(self.pid, version)['status'], 'static_reviewed')
        with self.assertRaisesRegex(ValueError, '已有更新'):
            self.action('save', body)
        new = app.select_version(self.pid, saved['active_version_id'])
        self.assertEqual(new['status'], 'technical_verified')
        self.assertEqual(new['output'], saved['output'])

    def test_invalid_input_and_invalid_revision(self):
        body, item = self.load()
        for changes in [{}, {'missing': {'x': .4}}, {item['id']: {'y': 2}},
                        {item['id']: {'x': float('nan')}}, {item['id']: {'file': 'a'}}]:
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.action('save', dict(body, changes=changes))
        with self.assertRaises(ValueError):
            self.action('save', dict(body, page=0))
        with self.assertRaisesRegex(ValueError, '已有更新'):
            self.action('save', dict(body, revision=[]))
        self.renderer.assert_not_called()

    def test_unselected_page_drift_and_publish_failure(self):
        body, _ = self.load()
        self.ink = 'black'
        with self.assertRaisesRegex(ValueError, '其他页'):
            self.action('save', body)
        self.ink = 'white'
        with patch.object(app, 'save_project', side_effect=OSError('磁盘写入失败')):
            with self.assertRaises(OSError):
                self.action('save', body)
        self.assertFalse((self.folder / 'versions.json').exists())
        self.assertEqual(list((self.folder / 'output').iterdir()), [])
        self.assertEqual(list((self.folder / 'previews').iterdir()), [self.preview])
        self.assertEqual(app.project(self.pid), self.project)
        self.assertEqual(digest(self.source), self.sha)

