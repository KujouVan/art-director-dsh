"""Unit tests for v0.4.0 multi-round scoring self-check, Best-So-Far rollback, proof sheets,
unchanged-page verification, region-pinned revision, version switching, and pad_cli commands.
"""
import base64
import hashlib
import io
import json
import sys
import tempfile
import unittest
import zipfile
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from PIL import Image
from pptx import Presentation

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import app
from scripts import accept_output, quality_rounds, visual_review

SKILL_SCRIPTS = ROOT / 'skills/ppt-art-director/scripts'
if str(SKILL_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SKILL_SCRIPTS))
import pad_cli


def _make_pptx(path: Path, texts):
    prs = Presentation()
    blank = prs.slide_layouts[6]
    for txt in texts:
        slide = prs.slides.add_slide(blank)
        tb = slide.shapes.add_textbox(500000, 500000, 5000000, 1000000)
        tb.text_frame.text = txt
    prs.save(path)


def _write_slides(preview_dir: Path, colors):
    preview_dir.mkdir(parents=True, exist_ok=True)
    for idx, color in enumerate(colors, 1):
        Image.new('RGB', (320, 180), color).save(preview_dir / f'{idx:03}.png')


def _scorecard(round_idx, dims, vetoes=None, issues=None, page_scores=None):
    return {
        'round': round_idx,
        'dimensions': dims,
        'vetoes': vetoes or [],
        'issues': issues if issues is not None else [
            {'page': 2, 'area': '左半区', 'dimension': 'figure_ground_continuity', 'deduction': 4, 'op_type': 'restructure', 'fix': '重构第 2 页横贯光路'}
        ],
        'page_scores': page_scores or [
            {'page': 1, 'score': 88, 'op_type': 'overlay_native', 'summary': '封面清晰'},
            {'page': 2, 'score': 70, 'op_type': 'restructure', 'summary': '第 2 页左静右满'},
            {'page': 3, 'score': 82, 'op_type': 'overlay_native', 'summary': '第 3 页缺局部点线'},
        ],
        'summary': f'Round {round_idx} 评审摘要',
    }


class QualityRoundsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old_projects = app.PROJECTS
        app.PROJECTS = Path(self.tmp.name) / 'projects'
        app.PROJECTS.mkdir()

    def tearDown(self):
        app.PROJECTS = self.old_projects
        self.tmp.cleanup()

    def test_normalize_optimize_options_bounds(self):
        cfg = quality_rounds.normalize_optimize_options({'optimize_rounds': 2, 'target_score': 88, 'force_all_rounds': True, 'allow_repair_regen': False})
        self.assertEqual(cfg, {'optimize_rounds': 2, 'target_score': 88, 'force_all_rounds': True, 'allow_repair_regen': False})
        with self.assertRaises(ValueError):
            quality_rounds.normalize_optimize_options({'optimize_rounds': 5})
        with self.assertRaises(ValueError):
            quality_rounds.normalize_optimize_options({'target_score': 60})

    def test_scorecard_validation_and_p0_veto_cap(self):
        dims = {k: 18 for k in quality_rounds.DIMENSION_KEYS}  # raw = 90
        # Missing issues when raw < 100 must fail
        with self.assertRaisesRegex(ValueError, 'issues'):
            quality_rounds.validate_scorecard({'round': 0, 'dimensions': dims, 'vetoes': [], 'issues': []}, page_count=3)
        # P0 veto caps effective total at 59
        sc = quality_rounds.validate_scorecard(
            _scorecard(0, dims, vetoes=[{'code': 'missing_fact', 'page': 2, 'area': '标题', 'detail': '漏掉原稿前缀'}]),
            page_count=3,
        )
        self.assertEqual(sc['raw_total'], 90)
        self.assertEqual(sc['total'], 59)
        self.assertEqual(sc['weakest_pages'], [2, 3])

    def test_decision_engine_continue_early_stop_stalled_and_rollback(self):
        sc0 = quality_rounds.validate_scorecard(_scorecard(0, {
            'semantics_hierarchy': 17, 'figure_ground_continuity': 14,
            'typography_editability': 18, 'deck_rhythm_anti_clone': 14, 'craft_restraint': 15,
        }), page_count=3)  # 78
        e0 = {'round': 0, 'version_id': 'v01', 'output': 'output/r0.pptx', 'scorecard': sc0}

        # Round 0 (78 < 85, budget 2) -> continue_repair focusing weakest pages
        d0 = quality_rounds.decide_next_step([], e0, optimize_rounds=2, target_score=85)
        self.assertEqual(d0['action'], 'continue_repair')
        self.assertEqual(d0['focus_pages'], [2, 3])
        self.assertTrue(d0['allow_restructure'])

        # Round 1 jumps to 88 (>= 85, min_dim >= 16) -> stop_passed early stop
        sc1_good = quality_rounds.validate_scorecard(_scorecard(1, {
            'semantics_hierarchy': 18, 'figure_ground_continuity': 17,
            'typography_editability': 18, 'deck_rhythm_anti_clone': 18, 'craft_restraint': 17,
        }), page_count=3)  # 88
        e1_good = {'round': 1, 'version_id': 'v02', 'output': 'output/r1.pptx', 'scorecard': sc1_good}
        d1_stop = quality_rounds.decide_next_step([e0], e1_good, optimize_rounds=2, target_score=85, force_all_rounds=False)
        self.assertEqual(d1_stop['action'], 'stop_passed')

        # With force_all_rounds=True, Round 1 (88) continues to Round 2 with narrowed ops (no restructure without P0)
        d1_force = quality_rounds.decide_next_step([e0], e1_good, optimize_rounds=2, target_score=85, force_all_rounds=True)
        self.assertEqual(d1_force['action'], 'continue_repair')
        self.assertFalse(d1_force['allow_restructure'])
        self.assertEqual(d1_force['recommended_ops'].get(2), 'overlay_native')

        # Stalled improvement (+1 point < 3) stops early
        sc1_stall = quality_rounds.validate_scorecard(_scorecard(1, {
            'semantics_hierarchy': 17, 'figure_ground_continuity': 15,
            'typography_editability': 18, 'deck_rhythm_anti_clone': 14, 'craft_restraint': 15,
        }), page_count=3)  # 79
        e1_stall = {'round': 1, 'version_id': 'v02s', 'output': 'output/r1s.pptx', 'scorecard': sc1_stall}
        d1_stall = quality_rounds.decide_next_step([e0], e1_stall, optimize_rounds=2, target_score=85)
        self.assertEqual(d1_stall['action'], 'stop_stalled')

        # Round 2 regresses below Round 1 (88 -> 80) -> rollback_to_best!
        sc2_reg = quality_rounds.validate_scorecard(_scorecard(2, {
            'semantics_hierarchy': 16, 'figure_ground_continuity': 16,
            'typography_editability': 16, 'deck_rhythm_anti_clone': 16, 'craft_restraint': 16,
        }), page_count=3)  # 80
        e2_reg = {'round': 2, 'version_id': 'v03', 'output': 'output/r2.pptx', 'scorecard': sc2_reg}
        d2_rb = quality_rounds.decide_next_step([e0, e1_good], e2_reg, optimize_rounds=2, target_score=85)
        self.assertEqual(d2_rb['action'], 'rollback_to_best')
        self.assertTrue(d2_rb['rollback_recommended'])
        self.assertEqual(d2_rb['best_round'], 1)
        self.assertEqual(d2_rb['best_version_id'], 'v02')

    def test_proof_sheets_regions_and_unchanged_pages_guard(self):
        base_dir = Path(self.tmp.name) / 'p_base'
        new_dir_ok = Path(self.tmp.name) / 'p_new_ok'
        new_dir_bad = Path(self.tmp.name) / 'p_new_bad'
        _write_slides(base_dir, ['#EAEAEA', '#F4EFE6', '#102A54'])
        _write_slides(new_dir_ok, ['#EAEAEA', '#F4EFE6', '#1B5AA8'])  # Only page 3 changed
        _write_slides(new_dir_bad, ['#EAEAEA', '#111111', '#1B5AA8'])  # Page 2 unexpectedly changed

        proofs = quality_rounds.build_proof_sheets(base_dir, 3)
        self.assertTrue(proofs['contact_sheet'].is_file())
        self.assertTrue(proofs['low_contrast_proof'].is_file())
        self.assertEqual(proofs['contact_sheet'].parent.name, 'proofs')

        ba = quality_rounds.build_before_after_sheet(base_dir, new_dir_ok, 3, Path(self.tmp.name) / 'ba.png', pages=[3])
        self.assertTrue(ba.is_file())

        regs = quality_rounds.validate_regions([{'page': 3, 'x': 0.05, 'y': 0.08, 'w': 0.35, 'h': 0.22, 'note': '左上加点线'}], 3)
        ann = quality_rounds.render_annotated_regions(base_dir, regs, Path(self.tmp.name) / 'ann')
        self.assertEqual(len(ann), 1)
        self.assertTrue(Path(ann[0]['path']).is_file())

        chk_ok = quality_rounds.check_unchanged_pages(base_dir, new_dir_ok, 3, target_pages=[3])
        self.assertTrue(chk_ok['passed'])
        self.assertEqual(chk_ok['checked_pages'], [1, 2])
        self.assertEqual(chk_ok['changed_unexpected'], [])

        chk_bad = quality_rounds.check_unchanged_pages(base_dir, new_dir_bad, 3, target_pages=[3])
        self.assertFalse(chk_bad['passed'])
        self.assertEqual(chk_bad['changed_unexpected'], [2])

    def test_end_to_end_scoring_rollback_region_revision_and_version_switching(self):
        pid = 'e2ev04'
        folder = app.PROJECTS / pid
        for sub in ('original', 'style', 'covers', 'backgrounds', 'assets', 'previews/original', 'output', 'jobs'):
            (folder / sub).mkdir(parents=True, exist_ok=True)
        src_pptx = folder / 'original/source.pptx'
        _make_pptx(src_pptx, ['封面', '原理', '收尾'])
        _write_slides(folder / 'previews/original', ['#EEEEEE', '#F5F5F0', '#122645'])
        src_sha = hashlib.sha256(src_pptx.read_bytes()).hexdigest()
        app.save_project({
            'id': pid, 'name': 'source.pptx', 'style_id': 'engineering-sci-fi',
            'status': 'ready', 'pages': 3, 'source_sha256': src_sha,
            'covers': [], 'selected_cover': None, 'motion_strategy': 'static',
        })
        # Save v0.4 optimization budget
        p_saved = app.save_design(pid, {'style_id': 'engineering-sci-fi', 'optimize_rounds': 2, 'target_score': 88, 'motion_strategy': 'static'})
        self.assertEqual(p_saved['design_options']['optimize_rounds'], 2)
        self.assertEqual(p_saved['design_options']['target_score'], 88)

        # Register & confirm cover, then create deck job
        cov_path = folder / 'covers/c1.png'
        Image.new('RGB', (320, 180), '#152840').save(cov_path)
        p_cov = app.register_cover(pid, 'c1.png', 'test cover', host='antigravity', image_engine='nano-banana')
        cid = p_cov['covers'][0]['id']
        p_cov.update(selected_cover=p_cov['covers'][0], status='cover_confirmed',
                     cover_confirmation={'cover_id': cid, 'sha256': p_cov['covers'][0]['sha256'], 'style_id': 'engineering-sci-fi'})
        app.save_project(p_cov)
        app.create_job(pid, 'deck', host='antigravity')

        # Round 0 output & accept (mock PowerPoint render with real PIL PNGs)
        out0 = folder / 'output/deck_r0.pptx'
        _make_pptx(out0, ['封面 r0', '原理 r0', '收尾 r0'])
        out1 = folder / 'output/deck_r1.pptx'
        _make_pptx(out1, ['封面 r1', '原理 r1', '收尾 r1'])

        def fake_render(pptx_path, preview_dir):
            colors = ['#EAEAEA', '#F4EFE6', '#102A54'] if pptx_path.name == 'deck_r0.pptx' else ['#EAEAEA', '#F4EFE6', '#1B5AA8']
            _write_slides(preview_dir, colors)
            return 3

        with mock.patch.object(app, 'render_pptx', side_effect=fake_render):
            rep0 = accept_output.accept(pid, 'deck_r0.pptx', host='antigravity', image_engine='nano-banana', round_index=0)
            self.assertTrue((folder / rep0['contact_sheet']).is_file())
            self.assertTrue((folder / rep0['low_contrast_proof']).is_file())
            vid0 = rep0['version_id']

            # Submit Round 0 score = 84 (< 88) -> continue_repair
            s0 = app.submit_score(pid, _scorecard(0, {
                'semantics_hierarchy': 17, 'figure_ground_continuity': 17,
                'typography_editability': 17, 'deck_rhythm_anti_clone': 16, 'craft_restraint': 17,
            }), file='deck_r0.pptx', host='antigravity', image_engine='nano-banana')
            self.assertEqual(s0['decision']['action'], 'continue_repair')

            # Submit Round 1 output + score = 76 (regressed!) -> automatic rollback to Round 0!
            rep1 = accept_output.accept(pid, 'deck_r1.pptx', host='antigravity', image_engine='nano-banana', round_index=1)
            s1 = app.submit_score(pid, _scorecard(1, {
                'semantics_hierarchy': 15, 'figure_ground_continuity': 15,
                'typography_editability': 16, 'deck_rhythm_anti_clone': 15, 'craft_restraint': 15,
            }), file='deck_r1.pptx', host='antigravity', image_engine='nano-banana')
            self.assertEqual(s1['decision']['action'], 'rollback_to_best')
            # Confirm project auto-rolled back to Round 0!
            p_after_rb = app.project(pid)
            self.assertEqual(p_after_rb['active_version_id'], vid0)
            self.assertEqual(p_after_rb['output'], 'output/deck_r0.pptx')

            # Create region-pinned revision on page 3 referencing vid0 + screenshot
            buf = io.BytesIO()
            Image.new('RGB', (40, 40), '#FF0000').save(buf, format='PNG')
            shot_b64 = base64.b64encode(buf.getvalue()).decode('ascii')
            rev_job = app.create_job(
                pid, 'revision', instruction='第 3 页左上补一组细点线', host='antigravity',
                revision_spec={
                    'base_version_id': vid0,
                    'target_pages': [3],
                    'op_type': 'overlay_native',
                    'regions': [{'page': 3, 'x': 0.05, 'y': 0.06, 'w': 0.30, 'h': 0.20, 'note': '左上点线'}],
                    'reference_image_data': shot_b64,
                },
            )
            self.assertIn('revision_target', rev_job)
            self.assertEqual(len(rev_job['revision_target']['annotated_images']), 1)
            self.assertTrue(Path(rev_job['revision_target']['annotated_images'][0]['path']).is_file())
            self.assertTrue(Path(rev_job['revision_target']['reference_screenshot']).is_file())

            # Accept revised PPTX (deck_r1.pptx changes only page 3) -> unchanged_pages_check passes for pages 1 & 2!
            rep_rev = accept_output.accept(pid, 'deck_r1.pptx', host='antigravity', image_engine='nano-banana')
            self.assertTrue(rep_rev['unchanged_pages_check']['passed'])
            self.assertEqual(rep_rev['unchanged_pages_check']['checked_pages'], [1, 2])
            self.assertTrue((folder / rep_rev['before_after']).is_file())

            # Review WITHOUT change_verification must be rejected for targeted revision
            rev_dir = folder / 'jobs' / rev_job['id']
            prev_dir = folder / rep_rev['output_preview'] if 'output_preview' in rep_rev else folder / app.project(pid)['output_preview']
            pages_ev = [
                {
                    'page': i,
                    'render': f"{app.project(pid)['output_preview']}/{i:03}.png",
                    'render_sha256': hashlib.sha256((prev_dir / f'{i:03}.png').read_bytes()).hexdigest(),
                    'observation': f'第 {i} 页正常', 'anchor_relation': '延续封面', 'semantic_review': '完整', 'repairs': [], 'verdict': 'pass',
                }
                for i in range(1, 4)
            ]
            bad_review = rev_dir / 'visual-review.json'
            app.write_json(bad_review, {'output_sha256': rep_rev['output_sha256'], 'deck_review': '整套通过', 'unresolved': [], 'pages': pages_ev})
            with self.assertRaisesRegex(ValueError, 'change_verification'):
                accept_output.accept(pid, 'deck_r1.pptx', bad_review)

            # With change_verification -> accepted as static_reviewed, and delivery.zip excludes proofs/!
            app.write_json(bad_review, {
                'output_sha256': rep_rev['output_sha256'],
                'deck_review': '整套通过',
                'unresolved': [],
                'pages': pages_ev,
                'change_verification': '第 3 页左上眉标旁已叠加细点线，第 1、2 页像素零变动',
                'scorecard': _scorecard(1, {k: 18 for k in quality_rounds.DIMENSION_KEYS}),
            })
            accept_output.accept(pid, 'deck_r1.pptx', bad_review)
            self.assertEqual(app.project(pid)['status'], 'static_reviewed')

            # Export delivery.zip and verify NO proofs/contact-sheet.png leaked into delivery package
            deliv = app.export_project(pid, delivery=True)
            zip_file = app.PROJECTS.parent / deliv['file']
            with zipfile.ZipFile(zip_file, 'r') as zf:
                names = zf.namelist()
            self.assertFalse(any('proofs/' in n or 'contact-sheet' in n or 'low-contrast' in n for n in names), f'Proof leaked into delivery.zip: {names}')

            # Switch active version back to vid0 and back to revised version
            vlist = app.list_versions(pid)['versions']
            self.assertGreaterEqual(len(vlist), 2)
            sw = app.select_version(pid, vid0)
            self.assertEqual(sw['output'], 'output/deck_r0.pptx')

    def test_pad_cli_v04_subcommands(self):
        fake_root = Path(self.tmp.name) / 'wb'
        (fake_root / 'projects/p1/output').mkdir(parents=True)
        score_file = Path(self.tmp.name) / 'score.json'
        score_file.write_text(json.dumps(_scorecard(0, {k: 18 for k in quality_rounds.DIMENSION_KEYS})), encoding='utf-8')
        shot = Path(self.tmp.name) / 'shot.png'
        Image.new('RGB', (32, 32), '#123456').save(shot)
        calls = []

        def fake_http(url, path, data=None, timeout=60):
            calls.append((path, data))
            if path == '/api/progress':
                return {'projects': [{'id': 'p1', 'name': 'a.pptx', 'status': 'ready', 'style_id': 'engineering-sci-fi', 'design_options': {'cover_count': 1}}]}
            if path == '/api/design-options':
                return {'id': 'p1'}
            if path == '/api/job':
                return {'id': 'j9', 'stage': data['stage'], 'status': 'awaiting_codex', 'task_path': str(fake_root / 'projects/p1/jobs/j9/task.md'), 'job_dir': str(fake_root / 'projects/p1/jobs/j9'), 'revision_target': data.get('revision_spec')}
            if path == '/api/submit-score':
                return {'project': 'p1', 'round': 0, 'decision': {'action': 'stop_passed'}}
            if path == '/api/versions/p1':
                return {'project': 'p1', 'active_version_id': 'v01', 'versions': [{'id': 'v01', 'label': 'Round 0'}]}
            if path == '/api/select-version':
                return {'project': 'p1', 'selected': {'id': data['version_id']}}
            raise AssertionError(path)

        fake_meta = {'root': fake_root, 'url': 'http://127.0.0.1:8765/', 'edition': 'antigravity', 'version': '0.4.0'}
        fake_srv = {'status': 'online', 'root': str(fake_root), 'url': 'http://127.0.0.1:8765/', 'version': '0.4.0', 'edition': 'antigravity'}
        with mock.patch.object(pad_cli, '_load_workbench_meta', return_value=fake_meta), \
             mock.patch.object(pad_cli, 'ensure_server', return_value=fake_srv), \
             mock.patch.object(pad_cli, '_http', side_effect=fake_http):

            def run_cmd(argv):
                buf = io.StringIO()
                with redirect_stdout(buf):
                    pad_cli.main(argv)
                return json.loads(buf.getvalue())

            r1 = run_cmd([
                'prepare', 'p1', '--stage', 'revision', '--optimize-rounds', '2', '--target-score', '88',
                '--base-version', 'v01', '--pages', '3', '--op-type', 'overlay_native',
                '--region', '3:0.1,0.1,0.3,0.2', '--screenshot', str(shot), '--instruction', '加点线',
            ])
            self.assertEqual(r1['job_id'], 'j9')
            r2 = run_cmd(['submit-score', 'p1', '--score-file', str(score_file)])
            self.assertEqual(r2['decision']['action'], 'stop_passed')
            r3 = run_cmd(['versions', 'p1'])
            self.assertEqual(r3['active_version_id'], 'v01')
            r4 = run_cmd(['select-version', 'p1', '--version', 'v01'])
            self.assertEqual(r4['selected']['id'], 'v01')

        design_call = next(d for p, d in calls if p == '/api/design-options')
        self.assertEqual(design_call['optimize_rounds'], 2)
        self.assertEqual(design_call['target_score'], 88)
        job_call = next(d for p, d in calls if p == '/api/job')
        self.assertEqual(job_call['revision_spec']['op_type'], 'overlay_native')
        self.assertEqual(job_call['revision_spec']['regions'][0]['page'], 3)

    def test_native_strategy_requires_real_pptx_timing_animations(self):
        from lxml import etree

        pid = 'native-gate'
        folder = app.PROJECTS / pid
        for sub in ('original', 'style', 'covers', 'backgrounds', 'assets', 'previews/original', 'output', 'jobs'):
            (folder / sub).mkdir(parents=True, exist_ok=True)
        src_pptx = folder / 'original/source.pptx'
        _make_pptx(src_pptx, ['封面', '机制'])
        src_sha = hashlib.sha256(src_pptx.read_bytes()).hexdigest()
        app.save_project({
            'id': pid, 'name': 'source.pptx', 'style_id': 'engineering-sci-fi',
            'status': 'ready', 'pages': 2, 'source_sha256': src_sha,
            'covers': [], 'selected_cover': None, 'motion_strategy': 'native',
        })

        # 1) Static (0-animation) deck must be rejected when strategy == 'native'
        no_anim = folder / 'output/no_anim.pptx'
        _make_pptx(no_anim, ['封面新', '机制新'])
        with mock.patch.object(app, 'render_pptx', side_effect=lambda p, d: (_write_slides(d, ['#111111', '#222222']) or 2)):
            with self.assertRaisesRegex(ValueError, '原生对象动画'):
                accept_output.accept(pid, 'no_anim.pptx')

        # 2) Deck with real OOXML <p:transition> and <p:timing> on slide 1 passes and reports accurate coverage
        with_anim = folder / 'output/with_anim.pptx'
        _make_pptx(with_anim, ['封面动效', '机制静态'])
        buf = io.BytesIO()
        with zipfile.ZipFile(with_anim, 'r') as zin, zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as zout:
            for item in zin.infolist():
                data = zin.read(item.filename)
                if item.filename == 'ppt/slides/slide1.xml':
                    root = etree.fromstring(data)
                    p_ns = '{http://schemas.openxmlformats.org/presentationml/2006/main}'
                    tr = etree.Element(p_ns + 'transition')
                    etree.SubElement(tr, p_ns + 'fade')
                    root.append(tr)
                    timing = etree.Element(p_ns + 'timing')
                    tn_lst = etree.SubElement(timing, p_ns + 'tnLst')
                    par = etree.SubElement(tn_lst, p_ns + 'par')
                    etree.SubElement(par, p_ns + 'cTn', id='1', dur='indefinite', nodeType='tmRoot')
                    eff_par = etree.SubElement(tn_lst, p_ns + 'par')
                    etree.SubElement(eff_par, p_ns + 'cTn', id='2', presetID='10', presetClass='entr', presetSubtype='0')
                    root.append(timing)
                    data = etree.tostring(root, xml_declaration=True, encoding='UTF-8', standalone=True)
                zout.writestr(item, data)
        with_anim.write_bytes(buf.getvalue())

        with mock.patch.object(app, 'render_pptx', side_effect=lambda p, d: (_write_slides(d, ['#111111', '#222222']) or 2)):
            rep = accept_output.accept(pid, 'with_anim.pptx')
        chk = rep['native_animation_check']
        self.assertTrue(chk['required'])
        self.assertTrue(chk['passed'])
        self.assertEqual(chk['total_effects'], 1)
        self.assertEqual(chk['animated_pages'], [1])
        self.assertEqual(chk['transition_pages'], [1])
        self.assertEqual(chk['missing_animation_pages'], [2])
        self.assertEqual(len(chk['warnings']), 1)

        # 2b) Direct-authored native deck can be reviewed & delivered without legacy motion_export pass
        prev_dir = folder / app.project(pid)['output_preview']
        rev_path = folder / 'jobs/rev.json'
        rev_path.parent.mkdir(parents=True, exist_ok=True)
        app.write_json(rev_path, {
            'output_sha256': rep['output_sha256'],
            'deck_review': '原生动画直出复核通过',
            'unresolved': [],
            'pages': [
                {
                    'page': i,
                    'render': f"{app.project(pid)['output_preview']}/{i:03}.png",
                    'render_sha256': hashlib.sha256((prev_dir / f'{i:03}.png').read_bytes()).hexdigest(),
                    'observation': f'第 {i} 页正常', 'anchor_relation': '延续封面', 'semantic_review': '完整', 'repairs': [], 'verdict': 'pass',
                }
                for i in range(1, 3)
            ],
        })
        with mock.patch.object(app, 'render_pptx', side_effect=AssertionError('should reuse preview')):
            accept_output.accept(pid, 'with_anim.pptx', rev_path)
        deliv = app.export_project(pid, delivery=True)
        with zipfile.ZipFile(app.PROJECTS.parent / deliv['file']) as zf:
            self.assertIn('output/with_anim.pptx', zf.namelist())

        # 3) Explicit strategy == 'static' allows 0-animation decks
        p_cur = app.project(pid)
        p_cur['motion_strategy'] = 'static'
        app.save_project(p_cur)
        with mock.patch.object(app, 'render_pptx', side_effect=lambda p, d: (_write_slides(d, ['#111111', '#222222']) or 2)):
            rep_static = accept_output.accept(pid, 'no_anim.pptx')
        self.assertFalse(rep_static['native_animation_check']['required'])
        self.assertTrue(rep_static['native_animation_check']['passed'])
        self.assertEqual(rep_static['native_animation_check']['total_effects'], 0)


if __name__ == '__main__':
    unittest.main()
