"""Windows ownership boundary: close/terminate a job to stop all worker descendants."""
import os, time
if os.name=='nt':
    import ctypes
    from ctypes import wintypes as w
    k=ctypes.WinDLL('kernel32',use_last_error=True)
    class Basic(ctypes.Structure):
        _fields_=[('ProcessTime',ctypes.c_longlong),('JobTime',ctypes.c_longlong),('Flags',w.DWORD),('Min',ctypes.c_size_t),('Max',ctypes.c_size_t),('Active',w.DWORD),('Affinity',ctypes.c_size_t),('Priority',w.DWORD),('Scheduling',w.DWORD)]
    class IO(ctypes.Structure):
        _fields_=[(name,ctypes.c_ulonglong) for name in ('ReadOps','WriteOps','OtherOps','ReadBytes','WriteBytes','OtherBytes')]
    class Extended(ctypes.Structure):
        _fields_=[('Basic',Basic),('IO',IO),('ProcessMemory',ctypes.c_size_t),('JobMemory',ctypes.c_size_t),('PeakProcess',ctypes.c_size_t),('PeakJob',ctypes.c_size_t)]
    k.CreateJobObjectW.argtypes=[ctypes.c_void_p,w.LPCWSTR];k.CreateJobObjectW.restype=w.HANDLE
    k.SetInformationJobObject.argtypes=[w.HANDLE,ctypes.c_int,ctypes.c_void_p,w.DWORD]
    k.AssignProcessToJobObject.argtypes=[w.HANDLE,w.HANDLE]
    k.TerminateJobObject.argtypes=[w.HANDLE,w.UINT]
    k.CloseHandle.argtypes=[w.HANDLE]
    k.QueryInformationJobObject.argtypes=[w.HANDLE,ctypes.c_int,ctypes.c_void_p,w.DWORD,ctypes.c_void_p]
    class Accounting(ctypes.Structure):
        _fields_=[('User',ctypes.c_longlong),('Kernel',ctypes.c_longlong),('PeriodUser',ctypes.c_longlong),('PeriodKernel',ctypes.c_longlong),('Faults',w.DWORD),('Total',w.DWORD),('Active',w.DWORD),('Terminated',w.DWORD)]

class WorkerTree:
    def __init__(self,proc):
        self.handle=None
        if os.name!='nt': return
        handle=k.CreateJobObjectW(None,None)
        if not handle: raise ctypes.WinError(ctypes.get_last_error())
        info=Extended();info.Basic.Flags=0x2000  # KILL_ON_JOB_CLOSE
        if not k.SetInformationJobObject(handle,9,ctypes.byref(info),ctypes.sizeof(info)) or not k.AssignProcessToJobObject(handle,int(proc._handle)):
            error=ctypes.get_last_error();k.CloseHandle(handle);raise ctypes.WinError(error)
        self.handle=handle
    def close(self):
        if self.handle:
            if not k.TerminateJobObject(self.handle,1): raise ctypes.WinError(ctypes.get_last_error())
            deadline=time.monotonic()+10
            while True:
                stats=Accounting()
                if not k.QueryInformationJobObject(self.handle,1,ctypes.byref(stats),ctypes.sizeof(stats),None): raise ctypes.WinError(ctypes.get_last_error())
                if stats.Active==0: break
                if time.monotonic()>deadline: raise RuntimeError('进程树尚未完全退出')
                time.sleep(.05)
            k.CloseHandle(self.handle);self.handle=None
