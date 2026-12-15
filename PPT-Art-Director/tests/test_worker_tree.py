import os,sys,tempfile,subprocess,time,unittest,ctypes
from pathlib import Path
from worker_tree import WorkerTree
class WorkerTreeTests(unittest.TestCase):
    @unittest.skipUnless(os.name=='nt','Windows ownership test')
    def test_child_stops_after_parent_exit(self):
        with tempfile.TemporaryDirectory() as tmp:
            marker=Path(tmp)/'child.pid'
            # Parent waits for input so ownership is assigned before child creation.
            code="import sys,subprocess; input(); p=subprocess.Popen([sys.executable,'-c','import time; time.sleep(60)']); open(sys.argv[1],'w').write(str(p.pid))"
            proc=subprocess.Popen([sys.executable,'-c',code,str(marker)],stdin=subprocess.PIPE)
            tree=WorkerTree(proc)
            try:
                proc.communicate(b'go\n',timeout=10)
                child=int(marker.read_text())
                tree.close()
                k=ctypes.WinDLL('kernel32');k.OpenProcess.restype=ctypes.c_void_p
                handle=k.OpenProcess(0x100000,False,child)
                if handle:
                    k.WaitForSingleObject.argtypes=[ctypes.c_void_p,ctypes.c_ulong];k.CloseHandle.argtypes=[ctypes.c_void_p]
                    try:self.assertEqual(k.WaitForSingleObject(handle,5000),0)
                    finally:k.CloseHandle(handle)
            finally:tree.close()
if __name__=='__main__':unittest.main()
