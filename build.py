"""Run with a clean Windows x64 Python 3.14 venv after installing requirements."""
import sys, shutil, subprocess, os
from pathlib import Path
from PIL import Image

root = Path(__file__).resolve().parent
os.chdir(root)
stage = root / 'build' / 'stage'
runtime = stage / 'runtime'
base = Path(sys.base_prefix)
assert sys.version_info[:2] == (3,14) and sys.prefix != sys.base_prefix
if stage.exists():
    raise SystemExit('Use a clean build directory')
runtime.mkdir(parents=True)
for name in ('python.exe','pythonw.exe','python314.dll','python3.dll','LICENSE.txt'):
    shutil.copy(base/name,runtime)
for f in base.glob('vcruntime*.dll'):
    shutil.copy(f,runtime)
ignore = shutil.ignore_patterns('__pycache__','*.pyc','test','tests','site-packages','idlelib','ensurepip','venv','turtledemo','pip','pip-*')
for d in ('Lib','DLLs','tcl'):
    shutil.copytree(base/d,runtime/d,ignore=ignore)
shutil.copytree(Path(sys.prefix)/'Lib/site-packages',runtime/'Lib/site-packages',ignore=ignore)
(runtime/'python314._pth').write_text('.\nLib\nDLLs\nLib\\site-packages\n..\nimport site\n')
(runtime/'sitecustomize.py').write_text('import sys\nsys.dont_write_bytecode=True\n')
shutil.copytree('assets',stage/'assets')
for pattern in ['*.py','*.css','*.js','index.html','*-LICENSE.txt','README.md','.env.example','Network.ps1','Stop.ps1','Autostart.ps1','preview.png','requirements.txt']:
    for f in root.glob(pattern):
        if f.name != 'build.py':
            shutil.copy(f,stage)
for name,mode in [('Start','server'),('Pair','pair')]:
    (stage/(name+'.cmd')).write_text('@echo off\nstart "" "%~dp0runtime\\pythonw.exe" "%~dp0launch.py" '+mode+'\n')
Image.open('assets/icon.png').convert('RGBA').save(stage/'app.ico')
files = sorted(stage.rglob('*'),reverse=True)
with open('build/remove.nsh','w',encoding='utf-8-sig') as out:
    for f in files:
        if f.is_file() and os.environ['USERPROFILE'].encode().lower() in f.read_bytes().lower():
            raise ValueError(f)
        cmd = 'RMDir' if f.is_dir() else 'Delete'
        print(cmd+' "$INSTDIR\\'+str(f.relative_to(stage)).replace('$','$$')+'"',file=out)
subprocess.run([sys.argv[1],'/V2','setup.nsi'],check=True)



