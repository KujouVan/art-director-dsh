import tempfile,time,os,unittest
from pathlib import Path
from scripts.cleanup_storage import candidates,remove_expired
from version import MAX_UPLOAD_BYTES,MAX_JSON_BYTES
class ReleaseToolsTests(unittest.TestCase):
    def test_transfer_budget_covers_base64(self):
        self.assertGreater(MAX_JSON_BYTES,4*((MAX_UPLOAD_BYTES+2)//3))
    def test_cleanup_only_expired_exports_or_trash(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);folder=root/'projects/test';folder.mkdir(parents=True)
            old=folder/'delivery-old.zip';old.write_text('old');fresh=folder/'delivery-new.zip';fresh.write_text('new');source=folder/'source.pptx';source.write_text('keep')
            os.utime(old,(time.time()-40*86400,)*2)
            self.assertEqual(candidates(root),[old])
            for rel in ('projects/test/source.pptx','projects/test/delivery-new.zip','../outside'):
                with self.assertRaises(ValueError):remove_expired(root,rel)
            remove_expired(root,'projects/test/delivery-old.zip')
            self.assertTrue(source.exists());self.assertTrue(fresh.exists());self.assertFalse(old.exists())
if __name__=='__main__':unittest.main()
