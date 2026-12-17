"""Run the application with reduced privileges, even from an elevated desktop."""
import sys,os,subprocess,ctypes
from pathlib import Path
import win32process,win32security as w,win32api as a,win32con,win32gui

def main():
    root=Path(__file__).resolve().parent
    target=sys.argv[1]
    if target not in ('server','control','pair'): raise ValueError(target)
    args=[sys.executable,str(root/(target+'.py')),*sys.argv[2:]]
    if not ctypes.windll.shell32.IsUserAnAdmin():
        subprocess.Popen(args,cwd=root)
        return

    token=w.OpenProcessToken(a.GetCurrentProcess(),0xF01FF)
    drop=[(luid,0) for luid,attr in w.GetTokenInformation(token,3) if w.LookupPrivilegeName(None,luid) not in ('SeChangeNotifyPrivilege','SeShutdownPrivilege')]
    restricted=w.CreateRestrictedToken(token,0,[],drop,[])

    
    si=win32process.STARTUPINFO()
    si.lpDesktop=None
    h=win32process.CreateProcessAsUser(restricted,None,subprocess.list2cmdline(args),None,None,False,
                                    win32con.CREATE_NO_WINDOW,None,str(root),si)
if __name__=='__main__':
    try: main()
    except Exception as e:
        if sys.executable.endswith('pythonw.exe'): win32gui.MessageBox(0,str(e),'ipad desktop',16)
        else: raise











