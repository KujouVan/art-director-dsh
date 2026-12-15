"""Unit tests for v0.3.0 dual-host plugin packaging, lifecycle CLI, version drift, and pad_cli direct commands."""
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts import install_skill
from version import VERSION

SKILL_SCRIPTS = ROOT / 'skills/ppt-art-director/scripts'
if str(SKILL_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SKILL_SCRIPTS))
import open_workbench
import pad_cli


def _make_stub_ppt_master(base_dir: Path, exit_code: int = 0) -> Path:
    pm = base_dir / 'stub-ppt-master'
    (pm / 'scripts').mkdir(parents=True, exist_ok=True)
    (pm / 'SKILL.md').write_text('---\nname: ppt-master\n---\n# Stub\n', encoding='utf-8')
    (pm / 'LICENSE').write_text('MIT\n', encoding='utf-8')
    (pm / 'scripts/attribution_guard.py').write_text(
        f'import sys\nsys.exit({exit_code})\n',
        encoding='utf-8',
    )
    return pm


class DualHostPluginTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name) / 'home'
        self.home.mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def test_antigravity_install_doctor_upgrade_uninstall_and_legacy_cleanup(self):
        # Seed legacy loose skill to verify automatic cleanup
        legacy = self.home / '.gemini/config/skills/ppt-art-director'
        legacy.mkdir(parents=True)
        (legacy / 'SKILL.md').write_text('old loose skill', encoding='utf-8')

        pm_src = _make_stub_ppt_master(Path(self.tmp.name), exit_code=0)
        res = install_skill.install_antigravity(
            home=self.home,
            ppt_master_source=pm_src,
            cleanup_legacy=True,
        )
        dest = Path(res['destination'])
        self.assertEqual(dest, (self.home / '.gemini/config/plugins/ppt-art-director').resolve())
        self.assertFalse(legacy.exists(), 'Legacy loose skill directory must be removed on plugin install')
        self.assertTrue((dest / 'plugin.json').is_file())
        self.assertTrue((dest / 'assets/logo.svg').is_file())
        self.assertTrue((dest / 'skills/ppt-art-director/SKILL.md').is_file())
        self.assertTrue((dest / 'skills/ppt-art-director/scripts/pad_cli.py').is_file())
        self.assertTrue((dest / 'skills/ppt-art-director/references/art-direction.md').is_file())
        self.assertTrue((dest / 'skills/ppt-master/SKILL.md').is_file())
        self.assertFalse((dest / 'skills/ppt-art-director/agents/openai.yaml').exists())

        wb = json.loads((dest / 'skills/ppt-art-director/workbench.json').read_text(encoding='utf-8'))
        self.assertEqual(wb['edition'], 'antigravity')
        self.assertEqual(wb['version'], VERSION)
        self.assertEqual(Path(wb['root']).resolve(), ROOT.resolve())

        doc = install_skill.doctor_target('antigravity', home=self.home, skip_env=True)
        self.assertTrue(doc['ok'], f"Expected clean doctor, got issues: {doc['issues']}")

        # Tamper installed version to verify drift detection in doctor
        wb['version'] = '0.1.0'
        (dest / 'skills/ppt-art-director/workbench.json').write_text(json.dumps(wb), encoding='utf-8')
        doc_drift = install_skill.doctor_target('antigravity', home=self.home, skip_env=True)
        self.assertFalse(doc_drift['ok'])
        self.assertTrue(any('版本漂移' in i for i in doc_drift['issues']))

        # Upgrade repairs version drift
        install_skill.install_antigravity(home=self.home, replace=True, ppt_master_source=pm_src)
        doc_after = install_skill.doctor_target('antigravity', home=self.home, skip_env=True)
        self.assertTrue(doc_after['ok'], f"Upgrade should fix drift: {doc_after['issues']}")

        # Uninstall removes plugin dir only, never touches repo
        un = install_skill.uninstall_target('antigravity', home=self.home)
        self.assertTrue(un['removed'])
        self.assertFalse(dest.exists())
        self.assertTrue((ROOT / 'app.py').is_file())

    def test_antigravity_rejects_broken_ppt_master_guard(self):
        bad_pm = _make_stub_ppt_master(Path(self.tmp.name), exit_code=78)
        with self.assertRaisesRegex(RuntimeError, 'attribution_guard'):
            install_skill.install_antigravity(home=self.home, ppt_master_source=bad_pm)

    def test_codex_install_conflict_doctor_and_uninstall(self):
        # Provide stub ppt-master in temp codex home so doctor can verify it
        codex_pm = self.home / '.codex/skills/ppt-master'
        stub = _make_stub_ppt_master(Path(self.tmp.name), exit_code=0)
        install_skill.sync_ppt_master(stub, codex_pm)

        res = install_skill.install_codex(home=self.home)
        dest = Path(res['destination'])
        self.assertEqual(dest, (self.home / '.codex/skills/ppt-art-director').resolve())
        wb = json.loads((dest / 'workbench.json').read_text(encoding='utf-8'))
        self.assertEqual(wb['edition'], 'codex')
        self.assertEqual(wb['version'], VERSION)

        # Modify a file to confirm replace=False blocks silent overwrite
        (dest / 'SKILL.md').write_text('modified locally', encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'upgrade|--replace'):
            install_skill.install_codex(home=self.home, replace=False)

        install_skill.install_codex(home=self.home, replace=True)
        doc = install_skill.doctor_target('codex', home=self.home, skip_env=True)
        self.assertTrue(doc['ok'], f"Expected clean codex doctor, got issues: {doc['issues']}")

        un = install_skill.uninstall_target('codex', home=self.home)
        self.assertTrue(un['removed'])
        self.assertFalse(dest.exists())

    def test_plugin_manifest_validation_guardrails(self):
        pdir = Path(self.tmp.name) / 'bad-plugin'
        pdir.mkdir()
        (pdir / 'plugin.json').write_text(json.dumps({
            'name': 'Bad_Name',
            'version': '0.0.1',
            'logo': 'https://example.com/logo.svg',
            'suggestedPrompts': ['a', 'b', 'c', 'd'],
            'customUnknownField': True,
        }), encoding='utf-8')
        errs = install_skill.validate_plugin_manifest(pdir, expected_version=VERSION)
        joined = '\n'.join(errs)
        self.assertIn('未定义顶层字段', joined)
        self.assertIn('kebab-case', joined)
        self.assertIn('相对路径', joined)
        self.assertIn('1~3', joined)
        self.assertIn('版本', joined)

    def test_version_drift_warnings_on_cli_and_workbench(self):
        err_buf = io.StringIO()
        with redirect_stderr(err_buf):
            mismatch = pad_cli._check_version_drift(
                {'root': ROOT, 'edition': 'antigravity', 'version': '0.2.1-dev'},
                VERSION,
            )
        self.assertTrue(mismatch)
        self.assertIn('upgrade --target antigravity', err_buf.getvalue())

        err_buf2 = io.StringIO()
        with redirect_stderr(err_buf2):
            open_workbench._warn_version_drift(
                {'edition': 'antigravity', 'version': '0.2.1-dev'},
                VERSION,
                ROOT,
            )
        self.assertIn('upgrade --target antigravity', err_buf2.getvalue())

    def test_pad_cli_host_direct_commands(self):
        fake_root = Path(self.tmp.name) / 'wb'
        (fake_root / 'projects/p1/covers').mkdir(parents=True)
        (fake_root / 'projects/p1/output').mkdir(parents=True)
        (fake_root / 'projects/p1/previews/abc123456789').mkdir(parents=True)
        (fake_root / 'projects/p1/previews/abc123456789/001.png').write_bytes(b'png')

        src_cover = Path(self.tmp.name) / 'banana_cover.png'
        Image.new('RGB', (64, 36), '#223344').save(src_cover)
        src_pptx = Path(self.tmp.name) / 'redesign.pptx'
        src_pptx.write_bytes(b'PK\x03\x04fake')
        review_file = Path(self.tmp.name) / 'visual-review.json'
        review_file.write_text(json.dumps({'output_sha256': 'abc', 'unresolved': [], 'pages': []}), encoding='utf-8')
        yaml_file = Path(self.tmp.name) / 'style.yaml'
        yaml_file.write_text('id: demo\nname: Demo\n', encoding='utf-8')
        tags_file = Path(self.tmp.name) / 'tags.json'
        tags_file.write_text(json.dumps({'page_type': ['cover'], 'features': ['clean']}), encoding='utf-8')

        calls = []

        def fake_http(url, path, data=None, timeout=60):
            calls.append((path, data))
            if path == '/api/progress':
                return {'projects': [{
                    'id': 'p1', 'name': 'demo.pptx', 'status': 'ready', 'style_id': 'constructivism',
                    'motion_strategy': 'native', 'design_options': {'cover_count': 1},
                    'covers': [{'id': 'c1', 'style_id': 'constructivism', 'file': 'covers/banana_cover.png'}],
                }]}
            if path == '/api/design-options':
                return {'id': 'p1'}
            if path == '/api/job':
                return {
                    'id': 'j1', 'stage': data['stage'], 'status': 'awaiting_codex',
                    'task_path': str(fake_root / 'projects/p1/jobs/j1/task.md'),
                    'job_dir': str(fake_root / 'projects/p1/jobs/j1'),
                    'references': [],
                }
            if path == '/api/register-cover':
                return {'id': 'p1', 'status': 'choose_cover', 'covers': [{'id': 'c1', 'file': 'covers/' + data['file'], 'host': data['host'], 'image_engine': data['image_engine']}]}
            if path == '/api/select-cover':
                return {'id': 'j2', 'status': 'awaiting_codex', 'task_path': str(fake_root / 'projects/p1/jobs/j2/task.md'), 'job_dir': str(fake_root / 'projects/p1/jobs/j2')}
            if path == '/api/resume-render':
                return {
                    'status': 'technical_verified', 'output': 'output/' + data['file'],
                    'output_preview': 'previews/abc123456789', 'output_sha256': 'abc123456789' * 5,
                    'previews': ['previews/abc123456789/001.png'], 'ea_font_fix': {'fixed_runs': 1},
                    'active_job': 'j2', 'job_dir': str(fake_root / 'projects/p1/jobs/j2'),
                }
            if path == '/api/submit-review':
                return {'status': 'static_reviewed', 'output': 'output/redesign.pptx', 'output_sha256': 'abc'}
            if path == '/api/style':
                return {'id': data['id']}
            if path == '/api/tags':
                return {'status': 'reviewed', **data['tags']}
            raise AssertionError(f'Unexpected path: {path}')

        fake_meta = {'root': fake_root, 'url': 'http://127.0.0.1:8765/', 'edition': 'antigravity', 'version': VERSION}
        fake_srv = {'status': 'online', 'root': str(fake_root), 'url': 'http://127.0.0.1:8765/', 'version': VERSION, 'edition': 'antigravity'}

        with mock.patch.object(pad_cli, '_load_workbench_meta', return_value=fake_meta), \
             mock.patch.object(pad_cli, 'ensure_server', return_value=fake_srv), \
             mock.patch.object(pad_cli, '_http', side_effect=fake_http):

            def run_cmd(argv):
                buf = io.StringIO()
                with redirect_stdout(buf):
                    pad_cli.main(argv)
                return json.loads(buf.getvalue())

            r_prep = run_cmd(['prepare', 'p1', '--stage', 'cover', '--style', 'constructivism', '--count', '1', '--notes', 'test'])
            self.assertEqual(r_prep['job_id'], 'j1')
            self.assertEqual(r_prep['host'], 'antigravity')

            r_cov = run_cmd(['register-cover', 'p1', str(src_cover), '--provenance', 'banana cover'])
            self.assertEqual(r_cov['status'], 'choose_cover')
            self.assertTrue((fake_root / 'projects/p1/covers/banana_cover.png').is_file())

            r_sel = run_cmd(['select-cover', 'p1', '--cover', 'first', '--no-run'])
            self.assertFalse(r_sel['auto_run'])
            self.assertEqual(r_sel['job_id'], 'j2')

            r_out = run_cmd(['submit-output', 'p1', str(src_pptx)])
            self.assertEqual(r_out['status'], 'technical_verified')
            self.assertEqual(r_out['ea_font_fix']['fixed_runs'], 1)
            self.assertTrue((fake_root / 'projects/p1/output/redesign.pptx').is_file())
            self.assertEqual(len(r_out['preview_paths']), 1)

            r_rev = run_cmd(['submit-review', 'p1', '--review-file', str(review_file)])
            self.assertEqual(r_rev['status'], 'static_reviewed')

            r_style = run_cmd(['style-save', 'demo', '--yaml-file', str(yaml_file), '--create'])
            self.assertTrue(r_style['saved'])

            r_tags = run_cmd(['tags-save', 'demo', 'references/a.png', '--tags-file', str(tags_file)])
            self.assertTrue(r_tags['saved'])

        # Verify select-cover passed auto_run=False and never called /api/run or /api/start-design
        called_paths = [p for p, _ in calls]
        self.assertNotIn('/api/start-design', called_paths)
        self.assertNotIn('/api/run', called_paths)
        sel_payload = next(d for p, d in calls if p == '/api/select-cover')
        self.assertIs(sel_payload['auto_run'], False)


if __name__ == '__main__':
    unittest.main()
