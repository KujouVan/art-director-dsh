import base64, io, json, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import app
from PIL import Image

class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.old=(app.DATA,app.STYLES,app.PROJECTS,app.LIBRARY)
        app.DATA=Path(self.tmp.name)
        app.STYLES,app.PROJECTS,app.LIBRARY=(app.DATA/n for n in ('styles','projects','library'))
        app.initialize()
    def tearDown(self):
        app.DATA,app.STYLES,app.PROJECTS,app.LIBRARY=self.old
        self.tmp.cleanup()
    def test_style_creation_sources_ids_and_warnings(self):
        from unittest.mock import patch
        source = app.DATA/'source'
        source.mkdir()
        duplicate = source/'duplicate.png'
        Image.new('RGB', (16, 9), 'red').save(duplicate)
        encoded = base64.b64encode(duplicate.read_bytes()).decode()
        Image.new('RGB', (9, 16), 'blue').save(app.LIBRARY/'inbox'/'portrait.png')
        (source/'bad.jpg').write_bytes(b'invalid')
        body = dict(name='Modern Paper', local_dir=str(source), from_inbox=True,
                    images=[dict(name='upload.png', data=encoded)], notes='复古纸张')
        with patch.object(app.executor, 'capability', return_value={'available': True}), patch.object(
                app.executor, 'synthesize_style', return_value={'status':'running'}) as synth:
            result = app.Handler.action(None, '/api/create-style', body)
        synth.assert_called_once_with('modern-paper', notes='复古纸张', chain_tag=True)
        self.assertEqual(result['style_job']['status'], 'running')
        self.assertEqual((result['imported'], result['skipped']), (2, 2))
        self.assertIn('1 张竖图', result['warnings'][0])
        self.assertEqual(len(result['style']['references']), 2)
        self.assertEqual(app.suggest_style_id('Modern Paper'), 'modern-paper-2')
        self.assertRegex(app.suggest_style_id('纸张'), r'^custom-[0-9a-f]{8}$')
        with self.assertRaisesRegex(ValueError, '已存在'):
            app.create_style(dict(name='duplicate', id='modern-paper'))
        folder_result = app.Handler.action(None, '/api/import-style-folder', dict(
            style='modern-paper', path=str(source), kind='assets'))
        self.assertEqual(folder_result['imported'], 1)
        self.assertEqual(base64.b64encode(duplicate.read_bytes()).decode(), encoded)
        with self.assertRaises(ValueError):
            app.create_style(dict(name='rollback', local_dir=str(source/'missing')))
        self.assertFalse(app.style_path('rollback').exists())

    def test_style_wizard_readonly(self):
        folder = app.LIBRARY/'style-packs'/'curated'
        folder.mkdir(parents=True)
        (folder/'style.yaml').write_text('id: curated\nname: Pack\n', encoding='utf8')
        self.assertTrue(app.get_style('curated')['read_only'])
        for route in ('/api/import-style-folder', '/api/synthesize-style'):
            with self.subTest(route=route), self.assertRaisesRegex(ValueError, '只读'):
                app.Handler.action(None, route, {'style':'curated'})
        self.assertEqual(app.suggest_style_id('curated'), 'curated-2')

    def test_synthesis_cli_backup_mapping_and_failure(self):
        from unittest.mock import patch, Mock
        import executor
        sid = 'constructivism'
        folder = app.style_path(sid)
        target = folder/'style.yaml'
        old = target.read_bytes()
        for i in range(9):
            Image.new('RGB', (9, 16) if i == 0 else (16, 9), (i, 0, 0)).save(folder/'references'/f'{i}.png')
        refs = app.scan_style(sid)
        before = {r['file']:(folder/r['file']).read_bytes() for r in refs}
        def cli(command, **kwargs):
            self.assertIn('read-only', command)
            names = [Path(command[i+1]).relative_to(folder).as_posix()
                     for i, arg in enumerate(command) if arg == '-i']
            self.assertEqual(len(names), 6)
            self.assertEqual((names[0], names[-1]), ('references/1.png','references/8.png'))
            result = {k:['规则'] if v['type']=='array' else '细节'
                      for k,v in executor.STYLE_SCHEMA['properties'].items()}
            result.update(background_roles=dict.fromkeys('ABC','纸张'), density=dict(A=5,B=3,C=4),
                          representative_files=names[-1:])
            app.write_json(Path(command[command.index('--output-last-message')+1]), result)
            return Mock(returncode=0)
        with patch.dict(executor.STYLE_JOBS,{},clear=True), patch.object(executor,'find_codex_executable',return_value='codex'), patch.object(
                executor.threading,'Thread') as thread, patch.object(executor, 'tag_references') as tag:
            def run_worker():
                args = thread.call_args.kwargs
                args['target'](*args['args'])
            executor.synthesize_style(sid)
            with self.assertRaisesRegex(ValueError, '正在'):
                executor.synthesize_style(sid)
            with patch.object(executor.subprocess,'run',side_effect=cli):
                run_worker()
            self.assertEqual(executor.STYLE_JOBS[sid]['status'],'complete',executor.STYLE_JOBS[sid])
            doc = app.validate_style(target.read_text(encoding='utf8'),sid)
            original = app.validate_style(old.decode('utf8'), sid)
            self.assertEqual((doc['version'],doc['name']), (original.get('version',1)+1,original['name']))
            self.assertEqual(doc['representative_references'],[refs[-1]['id']])
            self.assertEqual(next((folder/'.history').glob('*.yaml')).read_bytes(),old)
            tag.assert_called_once_with(sid)
            good = target.read_bytes()
            executor.synthesize_style(sid)
            with patch.object(executor.subprocess,'run',return_value=Mock(returncode=1)):
                run_worker()
            self.assertEqual(executor.style_job_state()['style_jobs'][sid]['status'],'failed')
            self.assertEqual(target.read_bytes(),good)
            self.assertEqual(before,{name:(folder/name).read_bytes() for name in before})

    def test_design_options_persist_and_snapshot(self):
        folder=app.PROJECTS/'design'
        (folder/'style').mkdir(parents=True)
        (folder/'jobs').mkdir()
        app.save_project({'id':'design','status':'ready','style_id':'constructivism','pages':1})
        app.write_json(app.LIBRARY/'fonts/catalog.json',{'fonts':[{'id':'fixture','family':'Test','full_name':'Test Bold','weight':700}]})
        options=dict(style_id='constructivism',title_font='fixture',body_font='',notes='保留数据',cover_count=3,motion_strategy='static')
        with self.assertRaisesRegex(ValueError,'安装到本机'):
            app.save_design('design', options)
        from unittest.mock import patch
        with patch.object(app.font_library,'is_entry_installed',return_value=True):
            app.save_design('design', options)
        result=app.create_job('design','cover',3)
        request=app.read_json(Path(result['task_path']).parent/'request.json')
        self.assertEqual(request['design_options']['title_font']['id'],'fixture')
        self.assertEqual(request['design_options']['notes'],'保留数据')
        self.assertEqual(request['motion']['strategy'],'static')
        self.assertTrue((Path(result['task_path']).parent/'style-snapshot.yaml').exists())
        with self.assertRaises(ValueError):app.save_design('design',{**options,'title_font':'missing'})

    def test_ai_selection_reaches_task(self):
        folder=app.PROJECTS/'ai-mode';(folder/'style').mkdir(parents=True);(folder/'jobs').mkdir()
        app.save_project(dict(id='ai-mode',status='ready',style_id='constructivism',pages=1))
        result=app.save_design('ai-mode',dict(selection_mode='ai',notes='适合科学课堂'))
        self.assertEqual(result['design_options']['selection_mode'],'ai')
        self.assertIsNone(result['design_options']['title_font'])
        job=app.create_job('ai-mode','cover')
        task=Path(job['task_path'])
        self.assertTrue(app.read_json(task.parent/'available-styles.json'))
        self.assertEqual(app.read_json(task.parent/'request.json')['design_options']['selection_mode'],'ai')
        with self.assertRaises(ValueError): app.save_design('ai-mode',dict(selection_mode='invalid'))

    def test_unchanged_scan_does_not_hash_or_write(self):
        from unittest.mock import patch
        folder=app.style_path('constructivism')
        Image.new('RGB',(20,20),'red').save(folder/'references/stable.png')
        app.scan_style('constructivism')
        before=(folder/'references.json').stat().st_mtime_ns
        with patch.object(app.hashlib,'sha256',side_effect=AssertionError('unexpected hash')), patch.object(app,'write_json',side_effect=AssertionError('unexpected write')):
            app.scan_style('constructivism')
        self.assertEqual(before,(folder/'references.json').stat().st_mtime_ns)

    def test_scan_observes_latest_labels_under_shared_lock(self):
        import threading
        folder=app.style_path('constructivism')
        Image.new('RGB',(20,20),'red').save(folder/'references/stable.png')
        app.scan_style('constructivism')
        started=threading.Event(); done=threading.Event()
        def scan():
            started.set(); app.scan_style('constructivism'); done.set()
        with app.LOCK:
            worker=threading.Thread(target=scan); worker.start(); started.wait(1)
            self.assertFalse(done.wait(.05))
            refs=app.read_json(folder/'references.json')
            refs['references/stable.png']['features']=['new label']
            app.write_json(folder/'references.json',refs)
        worker.join(2)
        self.assertTrue(done.is_set())
        by_file={r['file']:r for r in app.scan_style('constructivism')}
        self.assertEqual(by_file['references/stable.png']['features'],['new label'])

    def test_restart_reconciles_design_job_and_allows_retry(self):
        from unittest.mock import patch, MagicMock
        import executor
        folder=app.PROJECTS/'restart'; job=folder/'jobs'/'oldjob'
        job.mkdir(parents=True)
        (folder/'style').mkdir()
        (job/'task.md').write_text('test task',encoding='utf-8')
        app.save_project(dict(id='restart',status='running',active_job='oldjob',style_id='constructivism',pages=1,selected_cover={'id':'kept'},output='output/kept.pptx'))
        app.write_json(job/'request.json',dict(id='oldjob',stage='deck',status='running',count=1))
        app.write_json(job/'result.json',dict(status='complete',message='stale'))
        app.initialize()
        recovered=app.project('restart')
        self.assertEqual(recovered['status'],'execution_interrupted')
        self.assertIn('整套美术重设计',recovered['error'])
        self.assertNotIn('导入',recovered['error'])
        self.assertEqual(recovered['output'],'output/kept.pptx')
        self.assertEqual(app.read_json(job/'request.json')['status'],'interrupted')
        app.initialize()  # A second restart must not destroy the recoverable state.
        self.assertEqual(app.project('restart')['status'],'execution_interrupted')
        with patch.object(executor.shutil,'which',return_value='codex.exe'), patch.object(executor,'stop_previous_worker') as stop, patch.object(executor.subprocess,'Popen',return_value=MagicMock()), patch.object(executor.threading,'Thread'), patch.object(executor,'WorkerTree'), patch.object(app,'validate_selected_cover') as validate:
            try:
                result=app.Handler.action(None,'/api/run',{'project':'restart'})
                self.assertEqual(result['status'],'running')
                stop.assert_called_once_with(job)
                validate.assert_called_once()
                self.assertFalse((job/'result.json').exists())
                self.assertEqual(len(list(job.glob('result-previous-*.json'))),1)
                self.assertEqual(app.read_json(job/'request.json')['status'],'running')
            finally:
                executor.PROCESSES.pop('restart',None);executor.TREES.pop('restart',None)

    def test_restart_migrates_old_misclassification_but_preserves_intake(self):
        job=app.PROJECTS/'legacy'/'jobs'/'oldjob';job.mkdir(parents=True)
        app.save_project(dict(id='legacy',status='intake_failed',active_job='oldjob'))
        app.write_json(job/'request.json',dict(stage='cover',status='running'))
        app.save_project(dict(id='importing',status='analyzing'))
        app.save_project(dict(id='finished',status='verified'))
        app.initialize()
        self.assertEqual(app.project('legacy')['status'],'execution_interrupted')
        self.assertIn('封面生成',app.project('legacy')['error'])
        self.assertEqual(app.project('importing')['status'],'intake_failed')
        self.assertEqual(app.project('finished')['status'],'verified')

    def test_delivery_excludes_internal_workflows(self):
        folder=app.PROJECTS/'delivery'
        (folder/'entrance-test').mkdir(parents=True)
        (folder/'motion/tasks/one').mkdir(parents=True)
        app.save_project(dict(id='delivery',status='ready'))
        (folder/'entrance-test/workflow-api-no-colorlock.json').write_text('{}')
        (folder/'motion/tasks/one/workflow.json').write_text('{}')
        (folder/'motion/tasks/one/schema.json').write_text('{}')
        (folder/'keep.txt').write_text('keep')
        result=app.Handler.action(None,'/api/export-project',{'project':'delivery'})
        import zipfile
        with zipfile.ZipFile(app.DATA/result['file']) as archive:
            names=archive.namelist()
        self.assertIn('keep.txt',names)
        self.assertFalse(any('workflow' in n or n.endswith('schema.json') for n in names))

    def test_public_reference_omits_stat_cache(self):
        folder=app.style_path('constructivism')
        Image.new('RGB',(20,20),'red').save(folder/'references/public.png')
        rows=app.scan_style('constructivism')
        self.assertTrue(rows)
        self.assertTrue(all('_stat' not in r for r in rows))
        self.assertIn('_stat',app.read_json(folder/'references.json')['references/public.png'])

    def test_cancel_stops_real_worker_and_finish_preserves_cancelled(self):
        import executor, subprocess
        folder=app.PROJECTS/'canceltest';job=folder/'jobs'/'one';job.mkdir(parents=True)
        kept=folder/'keep.txt';kept.write_text('keep')
        app.save_project(dict(id='canceltest',status='running',active_job='one'))
        request=dict(stage='cover',status='running')
        app.write_json(job/'request.json',request)
        proc=subprocess.Popen([sys.executable,'-c','import time; time.sleep(60)'],stdin=subprocess.PIPE,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        executor.PROCESSES['canceltest']=proc
        try:
            result=app.Handler.action(None,'/api/cancel',{'project':'canceltest'})
            self.assertEqual(result['status'],'cancelled')
            self.assertIsNotNone(proc.poll())
            executor.finish('canceltest',proc,'',job,request)
            self.assertEqual(app.project('canceltest')['status'],'cancelled')
            self.assertEqual(app.read_json(job/'request.json')['status'],'cancelled')
            self.assertEqual(kept.read_text(),'keep')
            self.assertEqual(executor.cancel('canceltest')['status'],'cancelled')
        finally:
            if proc.poll() is None: proc.kill(); proc.wait()
            executor.PROCESSES.pop('canceltest',None)

    def test_delete_project_preserves_files_in_trash_and_blocks_active(self):
        app.save_project(dict(id='remove',status='running'))
        source=app.PROJECTS/'remove';(source/'keep.txt').write_text('preserved')
        with self.assertRaises(ValueError):app.delete_project('remove')
        self.assertTrue(source.exists())
        app.save_project(dict(id='remove',status='ready'))
        result=app.delete_project('remove')
        self.assertEqual(result['status'],'deleted')
        self.assertFalse(source.exists())
        kept=list((app.DATA/'.trash/projects').glob('remove-*/keep.txt'))
        self.assertEqual(len(kept),1)
        self.assertEqual(kept[0].read_text(),'preserved')
        with self.assertRaises(ValueError):app.delete_project('../outside')

    def test_delivery_contains_no_jobs_or_internal_metadata(self):
        folder=app.PROJECTS/'share';(folder/'output').mkdir(parents=True);(folder/'jobs/one').mkdir(parents=True)
        (folder/'output/result.pptx').write_bytes(b'fixture')
        (folder/'jobs/one/font-catalog.json').write_text('private local path')
        (folder/'jobs/one/task.md').write_text('private prompt')
        app.save_project(dict(id='share',status='verified',output='output/result.pptx'))
        delivery=app.export_project('share',True)
        archive=app.export_project('share',False)
        import zipfile
        with zipfile.ZipFile(app.DATA/delivery['file']) as z:self.assertEqual(z.namelist(),['output/result.pptx'])
        with zipfile.ZipFile(app.DATA/archive['file']) as z:self.assertIn('jobs/one/task.md',z.namelist())
        app.save_project(dict(id='share',status='execution_interrupted'))
        with self.assertRaises(ValueError):app.export_project('share',True)

    def test_style_change_invalidates_cover_and_pending_job(self):
        folder=app.PROJECTS/'stylechange';(folder/'style').mkdir(parents=True);(folder/'jobs/one').mkdir(parents=True)
        app.save_project(dict(id='stylechange',status='awaiting_codex',pages=1,style_id='constructivism',active_job='one',selected_cover={'id':'old'},cover_confirmation={'style_id':'constructivism'}))
        app.write_json(folder/'jobs/one/request.json',dict(status='awaiting_codex',stage='deck'))
        result=app.save_design('stylechange',dict(style_id='industrial-editorial'))
        self.assertIsNone(result['selected_cover'])
        self.assertNotIn('cover_confirmation',result)
        self.assertNotIn('active_job',result)
        self.assertEqual(app.read_json(folder/'jobs/one/request.json')['status'],'superseded')
        self.assertEqual(result['design_revision'],1)
        app.save_design('stylechange',dict(style_id='industrial-editorial'))
        self.assertEqual(app.project('stylechange')['design_revision'],1)

    def test_interrupted_design_preserves_worker_reference(self):
        folder=app.PROJECTS/'interrupted';(folder/'jobs/one').mkdir(parents=True)
        original=dict(id='interrupted',status='execution_interrupted',style_id='constructivism',active_job='one')
        app.save_project(original)
        app.write_json(folder/'jobs/one/request.json',dict(status='interrupted'))
        with self.assertRaisesRegex(ValueError,'停止任务'):
            app.save_design('interrupted',dict(style_id='industrial-editorial'))
        self.assertEqual(app.project('interrupted'),original)
        self.assertEqual(app.read_json(folder/'jobs/one/request.json')['status'],'interrupted')

    def test_design_preserves_completed_status_and_outputs(self):
        for status in ('verified','motion_plan_ready'):
            with self.subTest(status=status):
                pid=status.replace('_','-')
                folder=app.PROJECTS/pid;(folder/'style').mkdir(parents=True)
                app.save_project(dict(id=pid,status=status,pages=1,style_id='constructivism',output='output/result.pptx'))
                result=app.save_design(pid,dict(style_id='industrial-editorial',notes='新的设计'))
                self.assertEqual(result['status'],status)
                self.assertEqual(result['output'],'output/result.pptx')
                self.assertEqual(result['design_revision'],1)

    def test_project_lock_does_not_block_other_projects(self):
        import threading
        done=threading.Event()
        def other():
            with app.project_lock('second'): done.set()
        with app.project_lock('first'):
            worker=threading.Thread(target=other);worker.start()
            self.assertTrue(done.wait(1))
        worker.join()

    def test_path_escape(self):
        with self.assertRaises(ValueError):app.safe(app.DATA,'../outside')
        with self.assertRaises(ValueError):app.ident('../bad')
    def test_yaml_validation_and_extensions(self):
        value=app.validate_style('id: test\nname: Test\ncustom: yes','test')
        self.assertIn('custom',value)
        with self.assertRaises(ValueError):app.validate_style('id: wrong\nname: Test','test')
        with self.assertRaises(Exception):app.validate_style('!!python/object/apply:os.system [whoami]','test')
    def test_gallery_preserves_tags_until_pixels_change(self):
        sid='constructivism';folder=app.style_path(sid)
        file=folder/'references/sample.png'
        Image.new('RGB',(30,20),'red').save(file)
        refs={r['file']:r for r in app.scan_style(sid)}
        self.assertEqual(refs['references/sample.png']['status'],'unlabeled')
        data=app.read_json(folder/'references.json');data['references/sample.png']['features']=['contrast'];app.write_json(folder/'references.json',data)
        self.assertEqual({r['file']:r for r in app.scan_style(sid)}['references/sample.png']['features'],['contrast'])
        self.assertEqual(app.retrieve(sid,'contrast')[0]['file'],'references/sample.png')
        Image.new('RGB',(30,20),'blue').save(file)
        self.assertEqual({r['file']:r for r in app.scan_style(sid)}['references/sample.png']['features'],[])
    def test_invalid_image_not_silently_accepted(self):
        folder=app.style_path('constructivism');(folder/'references/broken.png').write_bytes(b'not png')
        self.assertEqual({r['file']:r for r in app.scan_style('constructivism')}['references/broken.png']['status'],'invalid')
    def test_deck_gate_requires_cover(self):
        app.save_project({'id':'test','status':'ready','selected_cover':None})
        with self.assertRaises(ValueError):app.create_job('test','deck')

    def test_legacy_cover_migration_preserves_other_styles(self):
        folder=app.PROJECTS/'old'
        (folder/'covers').mkdir(parents=True)
        Image.new('RGB',(20,20),'blue').save(folder/'covers/a.png')
        import hashlib
        cover=dict(id='a',file='covers/a.png',sha256=hashlib.sha256((folder/'covers/a.png').read_bytes()).hexdigest())
        app.save_project(dict(id='old',status='ready',style_id='constructivism',
            covers=[cover,dict(cover,style_id='other')],selected_cover=cover,cover_confirmation={'cover_id':'a'}))
        app.initialize()
        p=app.project('old')
        self.assertEqual([c['style_id'] for c in p['covers']],['constructivism','other'])
        self.assertEqual(app.validate_selected_cover(p)['style_id'],'constructivism')
        self.assertEqual(app.read_json(folder/'project.json')['cover_confirmation']['style_id'],'constructivism')

    def test_log_tail_is_bounded_and_project_scoped(self):
        app.save_project(dict(id='logs',status='running',active_job='sample'))
        job=app.PROJECTS/'logs/jobs/sample'
        app.write_json(job/'request.json',{'started_at':100,'finished_at':105})
        (job/'execution-1.log').write_bytes(b'x'*10000+b'\x00end')
        result=app.job_log('logs')
        self.assertEqual(result['elapsed_seconds'],5)
        self.assertLessEqual(len(result['tail'].encode()),8192)
        self.assertTrue(result['tail'].endswith('end'))
        self.assertNotIn('\x00',result['tail'])
        with self.assertRaises(ValueError):app.job_log('../logs')

    def test_job_receives_font_catalog(self):
        app.write_json(app.LIBRARY/'fonts/catalog.json',{'schema':1,'fonts':[{'id':'fixture','family':'Test Font'}],'errors':[]})
        app.save_project({'id':'test','status':'ready','style_id':'constructivism'})
        (app.PROJECTS/'test/jobs').mkdir()
        result=app.create_job('test','cover')
        task=Path(result['task_path'])
        fonts=app.read_json(task.parent/'font-catalog.json')
        self.assertEqual(fonts['fonts'][0]['family'],'Test Font')
        self.assertEqual(fonts['library_root'],str(app.LIBRARY/'fonts'))
        self.assertIn('font-catalog.json',task.read_text(encoding='utf-8'))
    def test_cover_hash_changes_rejected_by_api(self):
        folder=app.PROJECTS/'test';(folder/'covers').mkdir(parents=True)
        app.save_project({'id':'test','status':'ready','covers':[]})
        Image.new('RGB',(30,20),'red').save(folder/'covers/one.png')
        p=app.register_cover('test','one.png','test fixture')
        Image.new('RGB',(30,20),'blue').save(folder/'covers/one.png')
        with self.assertRaises(ValueError):app.Handler.action(None,'/api/select-cover',{'project':'test','cover':p['covers'][0]['id']})

    def test_confirmed_cover_rechecked_before_deck_job(self):
        folder=app.PROJECTS/'test';(folder/'covers').mkdir(parents=True)
        app.save_project({'id':'test','status':'ready','covers':[]})
        Image.new('RGB',(30,20),'red').save(folder/'covers/one.png')
        p=app.register_cover('test','one.png','test fixture')
        p.update(selected_cover=p['covers'][0],status='cover_confirmed');app.save_project(p)
        Image.new('RGB',(30,20),'blue').save(folder/'covers/one.png')
        with self.assertRaisesRegex(ValueError,'已改变'):
            app.create_job('test','deck')

    def test_blocked_executor_result_remains_blocked(self):
        import executor
        from unittest.mock import Mock
        folder=app.PROJECTS/'test';job=folder/'jobs'/'one';job.mkdir(parents=True)
        app.save_project({'id':'test','status':'running'})
        app.write_json(job/'result.json',{'status':'blocked','message':'Image tool unavailable'})
        proc=Mock();proc.returncode=0
        executor.finish('test',proc,'task',job,{'stage':'cover','status':'running'})
        self.assertEqual(app.project('test')['status'],'execution_blocked')
        self.assertEqual(app.read_json(job/'request.json')['status'],'blocked')

    def test_relative_external_reference_resolution(self):
        pack = app.LIBRARY / 'style-packs/mrfz-test'
        pack.mkdir(parents=True)
        (pack / 'style.yaml').write_text('id: mrfz-test\nname: 测试风格包\n', encoding='utf-8')
        img_dir = app.DATA / 'library/mrfz/01_精选参考/group'
        img_dir.mkdir(parents=True)
        Image.new('RGB', (40, 30), 'green').save(img_dir / 'sample.png')
        app.write_json(app.LIBRARY / 'mrfz-curated.json', {'root': 'library/mrfz'})
        app.write_json(pack / 'references.json', [{'id': 'C0001', 'path': 'library/mrfz/01_精选参考/group/sample.png'}])
        resolved = app.external_image('mrfz-test', 'C0001')
        self.assertTrue(resolved.is_file())
        app.write_json(pack / 'references.json', [{'id': 'C0002', 'path': 'library/mrfz/outside.png'}])
        Image.new('RGB', (40, 30), 'red').save(app.DATA / 'library/mrfz/outside.png')
        with self.assertRaises(ValueError):
            app.external_image('mrfz-test', 'C0002')

    def test_endfield_external_reference_resolution_and_boundary(self):
        pack = app.LIBRARY / 'style-packs/endfield-test'
        pack.mkdir(parents=True)
        allowed = 'library/endfield/01_精选参考/group/sample.png'
        outside = 'library/mrfz/01_精选参考/group/sample.png'
        app.write_json(app.LIBRARY / 'endfield-curated.json', {'root': 'library/endfield'})
        app.write_json(pack / 'references.json', [
            {'id': 'E0001', 'path': allowed},
            {'id': 'E0002', 'path': outside},
            {'id': 'E0003', 'path': 'library/endfield/01_精选参考/../outside.png'}
        ])
        self.assertEqual(app.external_image('endfield-test', 'E0001'), (app.DATA / allowed).resolve())
        for rid in ('E0002', 'E0003'):
            with self.subTest(rid=rid), self.assertRaises(ValueError):
                app.external_image('endfield-test', rid)

    def test_two_phase_host_render_triggers_on_ready_for_render(self):
        import hashlib
        import executor
        from unittest.mock import Mock, patch
        folder = app.PROJECTS / 'test'
        (folder / 'original').mkdir(parents=True)
        (folder / 'covers').mkdir(parents=True)
        (folder / 'output').mkdir(parents=True)
        src_bytes = b'fake-pptx'
        (folder / 'original/source.pptx').write_bytes(src_bytes)
        Image.new('RGB', (30, 20), 'white').save(folder / 'covers/c1.png')
        app.save_project({
            'id': 'test', 'style_id': 'industrial-editorial', 'status': 'running',
            'source_sha256': hashlib.sha256(src_bytes).hexdigest(), 'pages': 1, 'covers': [],
        })
        p = app.register_cover('test', 'c1.png', 'unit-test')
        cover = p['covers'][0]
        p.update(
            status='running', selected_cover=cover,
            cover_confirmation={'cover_id': cover['id'], 'sha256': cover['sha256'], 'style_id': 'industrial-editorial'},
        )
        app.save_project(p)
        job = folder / 'jobs/j1'
        job.mkdir(parents=True)
        (folder / 'output/deck.pptx').write_bytes(b'out-pptx')
        app.write_json(job / 'result.json', {
            'status': 'ready_for_render', 'message': 'exported', 'covers': [],
            'output': 'deck.pptx', 'visual_review': '', 'semantic_review': '',
        })
        req = {'stage': 'deck', 'status': 'running'}
        app.write_json(job / 'request.json', req)
        proc = Mock()
        proc.returncode = 0
        with patch.object(executor, '_host_render_and_visual_review', return_value='deck.pptx') as mocked:
            executor.finish('test', proc, 'prompt', job, req, executable='codex.exe', log_path=job / 'exec.log')
            mocked.assert_called_once()
        self.assertEqual(app.read_json(job / 'request.json')['status'], 'complete')

    def test_accept_reuses_existing_verified_previews_without_rerender(self):
        import hashlib
        from unittest.mock import patch
        from pptx import Presentation
        from scripts.accept_output import accept
        folder = app.PROJECTS / 'reuse'
        for d in ('original', 'output', 'previews'):
            (folder / d).mkdir(parents=True)
        prs_in = Presentation()
        prs_in.slides.add_slide(prs_in.slide_layouts[6])
        prs_in.slides.add_slide(prs_in.slide_layouts[6])
        deck_path = folder / 'original/source.pptx'
        prs_in.save(deck_path)
        src_bytes = deck_path.read_bytes()
        prs_out = Presentation()
        prs_out.slides.add_slide(prs_out.slide_layouts[6])
        prs_out.slides.add_slide(prs_out.slide_layouts[6])
        out_path = folder / 'output/final.pptx'
        prs_out.save(out_path)
        out_sha = hashlib.sha256(out_path.read_bytes()).hexdigest()
        ver = out_sha[:12]
        prev_dir = folder / 'previews' / ver
        prev_dir.mkdir(parents=True)
        for i in range(1, 3):
            Image.new('RGB', (160, 90), 'beige').save(prev_dir / f'{i:03}.png')
        (prev_dir / '幻灯片1.PNG').write_bytes(b'stale')
        app.save_project({
            'id': 'reuse', 'style_id': 'industrial-editorial', 'status': 'running',
            'source_sha256': hashlib.sha256(src_bytes).hexdigest(), 'pages': 2, 'covers': [],
        })
        with patch.object(app, 'render_pptx', side_effect=AssertionError('should not re-render')) as mock_render:
            report = accept('reuse', 'final.pptx')
            mock_render.assert_not_called()
        self.assertEqual(report['rendered_pages'], 2)
        self.assertFalse((prev_dir / '幻灯片1.PNG').exists())

class DualHostWorkspaceTests(unittest.TestCase):
    pid = 'dual-host'
    origin = {'host': 'antigravity', 'image_engine': 'nano-banana'}

    def setUp(self):
        from unittest.mock import patch
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        paths = patch.multiple(app, DATA=root, PROJECTS=root/'projects',
                               STYLES=root/'styles', LIBRARY=root/'library')
        paths.start()
        self.addCleanup(paths.stop)
        app.initialize()
        self.folder = app.PROJECTS/self.pid
        for name in ('covers', 'jobs', 'original', 'output'):
            (self.folder/name).mkdir(parents=True)
        app.save_project(dict(id=self.pid, status='ready', pages=2, covers=[],
                              style_id='constructivism', executor_mode='codex_cli'))

    def post(self, route, **body):
        return app.Handler.action(None, '/api/' + route, dict(project=self.pid, **body))

    def assert_job_package(self, result, stage):
        job = self.folder/'jobs'/result['id']
        self.assertEqual(Path(result['job_dir']), job)
        self.assertEqual(result['status'], 'awaiting_codex')
        self.assertEqual(app.project(self.pid)['active_job'], result['id'])
        for key, name in [('task_path', 'task.md'), ('font_catalog', 'font-catalog.json'),
                          ('style_snapshot', 'style-snapshot.yaml')]:
            self.assertEqual(Path(result[key]), job/name)
            self.assertTrue((job/name).is_file())
        request = app.read_json(job/'request.json')
        self.assertEqual((request['stage'], request['host']), (stage, self.origin['host']))
        return job

    def assert_completed(self, job):
        request = app.read_json(job/'request.json')
        self.assertEqual(request['status'], 'complete')
        self.assertTrue(request['completed_at'])
        for key, value in self.origin.items():
            self.assertEqual(request[key], value)

    def test_cover_job_register_and_select_without_executor(self):
        from unittest.mock import patch
        with patch.object(app.executor, 'start') as start:
            job = self.assert_job_package(self.post('job', stage='cover', host='antigravity'), 'cover')
            Image.new('RGB', (160, 90)).save(self.folder/'covers/one.png')
            self.post('register-cover', file='one.png', provenance='fixture', **self.origin)
            candidate, = app.project(self.pid)['covers']
            for key, value in self.origin.items():
                self.assertEqual(candidate[key], value)
            self.assert_completed(job)
            deck = self.post('select-cover', cover=candidate['id'], auto_run=False, host='antigravity')
            deck_job = self.assert_job_package(deck, 'deck')
            self.assertEqual(app.project(self.pid)['selected_cover']['id'], candidate['id'])
            self.post('register-cover', file='one.png', provenance='another candidate')
            self.assertEqual(app.read_json(deck_job/'request.json')['status'], 'awaiting_codex')
            start.assert_not_called()

    def test_select_cover_default_respects_executor_mode(self):
        from unittest.mock import patch
        Image.new('RGB', (160, 90)).save(self.folder/'covers/one.png')
        cover = self.post('register-cover', file='one.png', provenance='fixture')['covers'][0]
        for mode in ('manual', 'codex_cli'):
            with self.subTest(mode=mode), patch.object(app.executor, 'start') as start:
                app.save_project(dict(app.project(self.pid), executor_mode=mode))
                self.post('select-cover', cover=cover['id'])
                if mode == 'codex_cli':
                    start.assert_called_once_with(self.pid)
                else:
                    start.assert_not_called()

    def test_ppt_master_priority_and_missing_marker(self):
        import os
        from unittest.mock import patch
        from scripts import check_environment
        home = app.DATA/'home'
        locations = [home/'override', home/'.gemini/config/plugins/ppt-art-director/skills/ppt-master',
                     home/'.gemini/config/skills/ppt-master', home/'.codex/skills/ppt-master']
        for path in locations:
            path.mkdir(parents=True)
            (path/'SKILL.md').touch()
        with patch.object(Path, 'home', return_value=home), patch.dict(
                os.environ, PAD_PPT_MASTER_DIR=str(locations[0])):
            for expected in [*locations, None]:
                with self.subTest(expected=expected):
                    self.assertEqual(app.resolve_ppt_master(), expected)
                    self.assertEqual(check_environment.check()['ppt_master'], str(expected) if expected else None)
                if expected:
                    (expected/'SKILL.md').unlink()

    def test_environment_json_cli(self):
        import os, subprocess
        master = app.DATA/'override'
        master.mkdir()
        (master/'SKILL.md').touch()
        result = subprocess.run([sys.executable, '-B', '-X', 'utf8', str(app.ROOT/'scripts/check_environment.py'),
                                 '--json'], capture_output=True, encoding='utf8',
                                env=dict(os.environ, PAD_PPT_MASTER_DIR=str(master), PAD_PORT='0'))
        report = json.loads(result.stdout)
        self.assertEqual(report['ppt_master'], str(master))
        self.assertEqual(report['version'], app.VERSION)

    def test_version_get_reports_host_capabilities(self):
        import os
        from unittest.mock import Mock, patch
        master = app.DATA/'master'
        master.mkdir()
        (master/'SKILL.md').touch()
        for exe in ('codex.exe', None):
            with self.subTest(exe=exe), patch.dict(os.environ, PAD_PPT_MASTER_DIR=str(master)), patch.object(
                    app.executor, 'find_codex_executable', return_value=exe):
                handler = Mock(path='/api/version')
                app.Handler.do_GET(handler)
                data = handler.send.call_args.args[0]
                self.assertEqual(data['version'], app.VERSION)
                self.assertEqual(Path(data['root']), app.DATA)
                self.assertEqual(Path(data['ppt_master']), master)
                self.assertIs(data['codex_available'], bool(exe))

    def test_motion_workspace_override_and_discovery(self):
        import os
        from unittest.mock import patch
        home = app.DATA/'home'
        default = home/'.codex/skills/comfyui-manager/workspace'
        override = app.DATA/'override'
        default.mkdir(parents=True)
        override.mkdir()
        config = app.DATA/'motion.json'
        with patch.object(Path, 'home', return_value=home), patch.dict(os.environ, PAD_MOTION_CONFIG=str(config)):
            os.environ.pop('PAD_COMFYUI_WORKSPACE', None)
            app.write_json(config, {'workspace': ''})
            self.assertEqual(Path(app.motion.config()['workspace']), default)
            app.write_json(config, {'workspace': str(default)})
            os.environ['PAD_COMFYUI_WORKSPACE'] = str(override)
            self.assertEqual(Path(app.motion.config()['workspace']), override)

    @staticmethod
    def sha(path):
        import hashlib
        return hashlib.sha256(path.read_bytes()).hexdigest()

    def prepare_deck(self):
        from pptx import Presentation
        from pptx.util import Inches
        deck = Presentation()
        slide = deck.slides.add_slide(deck.slide_layouts[6])
        deck.slides.add_slide(deck.slide_layouts[6])
        source = self.folder/'original/source.pptx'
        deck.save(source)
        run = slide.shapes.add_textbox(0, 0, Inches(3), Inches(1)).text_frame.paragraphs[0].add_run()
        run.text = '中文标题'
        run.font.name = 'Fixture CJK'
        self.output = self.folder/'output/final.pptx'
        deck.save(self.output)
        self.job = self.folder/'jobs/review-job'
        app.write_json(self.job/'request.json', dict(stage='deck', status='awaiting_codex'))
        app.save_project(dict(app.project(self.pid), active_job=self.job.name, source_sha256=self.sha(source),
                              error='pending review', resume_output=self.output.name))

    def render_fixture(self, path, directory):
        directory.mkdir(parents=True, exist_ok=True)
        for i, color in enumerate(('red', 'blue'), 1):
            Image.new('RGB', (160, 90), color).save(directory/f'{i:03}.png')
        return 2

    def review_for(self, previews):
        return dict(output_sha256=self.sha(self.output), deck_review='标题与正文已逐页检查', unresolved=[],
                    pages=[dict(page=i, render=name, render_sha256=self.sha(self.folder/name), verdict='pass',
                                observation='文字清晰', anchor_relation='沿用封面配色', semantic_review='已核对原稿',
                                repairs=[]) for i, name in enumerate(previews, 1)])

    def assert_render_response(self, result, status):
        digest = self.sha(self.output)
        directory = 'previews/' + digest[:12]
        previews = [f'{directory}/{i:03}.png' for i in (1, 2)]
        self.assertEqual(result['status'], status)
        self.assertEqual(result['output'], 'output/final.pptx')
        self.assertEqual(result['output_preview'], directory)
        self.assertEqual(result['output_sha256'], digest)
        self.assertEqual(result['previews'], previews)
        self.assertEqual(result['active_job'], self.job.name)
        self.assertEqual(Path(result['job_dir']), self.job)
        technical = app.read_json(self.folder/'technical-check.json')
        for key in ('previews', 'output_sha256', 'ea_font_fix'):
            self.assertEqual(result[key], technical[key])
        project = app.project(self.pid)
        self.assertEqual(project['last_host'], self.origin['host'])
        self.assertEqual(project['last_image_engine'], self.origin['image_engine'])

    def test_resume_repairs_ea_before_render_and_submit_review_preserves_bytes(self):
        from unittest.mock import patch
        from zipfile import ZipFile
        from xml.etree import ElementTree
        self.prepare_deck()
        app.write_json(app.LIBRARY/'fonts/catalog.json', {'fonts': [{'family':'Fixture CJK', 'cjk_glyphs':900}]})
        initial = self.sha(self.output)

        def render(path, directory):
            with ZipFile(path) as archive:
                slide = ElementTree.fromstring(archive.read('ppt/slides/slide1.xml'))
            ea = slide.find('.//a:r/a:rPr/a:ea', {'a':'http://schemas.openxmlformats.org/drawingml/2006/main'})
            self.assertIsNotNone(ea, 'render received a run without its repaired East Asian font')
            self.assertEqual(ea.get('typeface'), 'Fixture CJK')
            self.assertEqual(directory.name, self.sha(path)[:12])
            return self.render_fixture(path, directory)

        with patch.object(app, 'render_pptx', side_effect=render) as renderer:
            first = self.post('resume-render', file=self.output.name, **self.origin)
            self.assert_render_response(first, 'technical_verified')
            self.assertTrue(first['ea_font_fix']['modified'])
            repaired = self.output.read_bytes()
            self.assertNotEqual(first['output_sha256'], initial)
            self.assertNotEqual(app.read_json(self.job/'request.json')['status'], 'complete')
            review = self.review_for(first['previews'])
            final = self.post('submit-review', review=review, **self.origin)
            renderer.assert_called_once()
        self.assertEqual(self.output.read_bytes(), repaired)
        self.assert_render_response(final, 'static_reviewed')
        self.assertFalse(final['ea_font_fix']['modified'])
        self.assertEqual(app.read_json(self.job/'visual-review.json'), review)
        self.assertEqual(app.read_json(self.folder/'visual-check.json'), review)
        self.assert_completed(self.job)
        for key in ('error', 'resume_output'):
            self.assertIsNone(app.project(self.pid).get(key))
        invalid = dict(review, pages=[dict(review['pages'][0], render_sha256='0'*64), review['pages'][1]])
        self.submit_over_http_handler(invalid)
        self.assertEqual(app.read_json(self.job/'visual-review.json'), review)
        self.assertEqual(app.read_json(self.folder/'visual-check.json'), review)
        self.assertEqual(app.project(self.pid)['status'], 'static_reviewed')
        self.assert_completed(self.job)

    def test_resume_render_completes_only_matching_review(self):
        from unittest.mock import patch
        self.prepare_deck()
        directory = 'previews/' + self.sha(self.output)[:12]
        self.render_fixture(self.output, self.folder/directory)
        review = self.review_for([f'{directory}/{i:03}.png' for i in (1, 2)])
        with patch.object(app, 'render_pptx', side_effect=AssertionError('unexpected rerender')):
            app.write_json(self.job/'visual-review.json', dict(review, output_sha256='0'*64))
            first = self.post('resume-render', **self.origin)
            self.assert_render_response(first, 'technical_verified')
            self.assertEqual(first['ea_font_fix'], {'skipped': True})
            self.assertNotEqual(app.read_json(self.job/'request.json')['status'], 'complete')
            app.write_json(self.job/'visual-review.json', review)
            self.assert_render_response(self.post('resume-render', **self.origin), 'static_reviewed')
            self.assert_completed(self.job)

    def submit_over_http_handler(self, review):
        from unittest.mock import Mock
        handler = object.__new__(app.Handler)
        body = json.dumps(dict(project=self.pid, review=review, file='final.pptx', **self.origin)).encode()
        handler.path = '/api/submit-review'
        handler.server = Mock(server_port=8765)
        handler.headers = {'Host':'localhost:8765', 'Content-Type':'application/json', 'Content-Length':str(len(body))}
        handler.rfile = io.BytesIO(body)
        handler.send = Mock()
        handler.do_POST()
        payload, status = handler.send.call_args.args
        self.assertEqual(status, 400, payload)
        return payload['error']

    def test_submit_review_requires_active_job(self):
        self.assertEqual(self.submit_over_http_handler({}), '当前项目没有活动任务，请先创建或选定任务')

    def test_submit_review_rejects_invalid_evidence(self):
        from copy import deepcopy
        self.prepare_deck()
        directory = 'previews/' + self.sha(self.output)[:12]
        self.render_fixture(self.output, self.folder/directory)
        valid = self.review_for([f'{directory}/{i:03}.png' for i in (1, 2)])
        broken = self.folder/'broken.png'
        broken.write_bytes(b'invalid PNG with matching digest')
        for case in ('output hash', 'render hash', 'missing page', 'missing image', 'broken PNG', 'unresolved'):
            with self.subTest(case=case):
                review = deepcopy(valid)
                page = review['pages'][1]
                if case == 'output hash':
                    review['output_sha256'] = '0'*64
                elif case == 'render hash':
                    page['render_sha256'] = '0'*64
                elif case == 'missing page':
                    review['pages'].pop()
                elif case == 'missing image':
                    page['render'] = 'missing.png'
                elif case == 'broken PNG':
                    page.update(render=broken.name, render_sha256=self.sha(broken))
                else:
                    review['unresolved'].append('标题被裁切')
                error = self.submit_over_http_handler(review)
                self.assertTrue(error)
                diagnostic = self.job/'visual-review.json'
                if diagnostic.exists():
                    self.assertEqual(app.read_json(diagnostic), review)
                self.assertNotEqual(app.project(self.pid)['status'], 'static_reviewed')
                self.assertNotEqual(app.read_json(self.job/'request.json')['status'], 'complete')
                self.assertFalse((self.folder/'visual-check.json').exists())


if __name__=='__main__':unittest.main()
