import sys, tempfile, unittest
from pathlib import Path
from PIL import Image
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import app
from register_asset import register

class RegistryTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(); self.old=app.PROJECTS
        app.PROJECTS=Path(self.temp.name);self.p=app.PROJECTS/'test'
        app.save_project({'id':'test','status':'ready'})
        self.task={'task_id':'image-one','purpose':'test','prompt':'test prompt',
                   'execution_environment':'codex_session','actual_files':['asset.png'],
                   'reference_files':[],'output_requirements':{'transparent':True}}
    def tearDown(self):
        app.PROJECTS=self.old;self.temp.cleanup()
    def run_register(self):
        app.write_json(self.p/'task.json',self.task);return register('test','task.json')
    def test_missing_or_corrupt_file_not_registered(self):
        with self.assertRaises(FileNotFoundError):self.run_register()
        (self.p/'asset.png').write_bytes(b'invalid')
        with self.assertRaises(Exception):self.run_register()
        self.assertFalse((self.p/'assets/registry.json').exists())
    def test_opaque_file_rejected_when_alpha_required(self):
        Image.new('RGB',(20,20),'white').save(self.p/'asset.png')
        with self.assertRaisesRegex(ValueError,'透明'):self.run_register()
    def test_generated_is_not_approved(self):
        im=Image.new('RGBA',(20,20),(255,255,255,255));im.putpixel((0,0),(0,0,0,0));im.save(self.p/'asset.png')
        result=self.run_register()
        self.assertEqual(result['status'],'generated');self.assertIsNone(result['approval'])
        self.assertEqual(result['model'],'unknown')
        with self.assertRaises(ValueError):self.run_register()

    def test_execution_environment_whitelist(self):
        Image.new('RGBA', (20, 20)).save(self.p/'asset.png')
        for env in ('codex_session', 'codex_cli', 'chatgpt_frontend', 'antigravity_session', 'gemini_session'):
            with self.subTest(env=env):
                self.task.update(task_id=env, execution_environment=env)
                self.assertEqual(self.run_register()['execution_environment'], env)
        registry = self.p/'assets/registry.json'
        before = registry.read_bytes()
        for env in ('gemini_cli', '', None):
            with self.subTest(env=env):
                self.task.update(task_id='rejected', execution_environment=env)
                with self.assertRaisesRegex(ValueError, '执行环境'):
                    self.run_register()
        self.assertEqual(registry.read_bytes(), before)

if __name__=='__main__':unittest.main()
