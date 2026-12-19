import ctypes, json, logging, os, shutil, socket, subprocess as sp, threading, time
from pathlib import Path
from datetime import datetime
from logging.handlers import RotatingFileHandler
import psutil, win32api, win32event, win32gui, win32clipboard, win32con
from win32com.shell import shell, shellcon

ROOT = Path(__file__).resolve().parent
C = json.loads((Path(os.environ['LOCALAPPDATA'])/'iPadDesktop'/'config.json').read_text('utf-8-sig'))
HOME = Path.home()
LOCAL = Path(os.environ['LOCALAPPDATA'])
DATA = LOCAL/'iPadDesktop'
OBS = Path(os.environ['APPDATA'])/'obs-studio/plugin_config/obs-websocket/config.json'
DIR = {k:Path(os.path.expandvars(C[k])).expanduser() for k in ('projects','orchestrator','logs','configs','study','site','recordings')}
try: desktop_path=Path(shell.SHGetFolderPath(0,shellcon.CSIDL_DESKTOPDIRECTORY,None,0))
except Exception: desktop_path=HOME/'Desktop'
DIR.update(downloads=HOME/'Downloads',desktop=desktop_path,explorer=HOME,
           inbox=DATA/'Inbox',outbox=DATA/'Outbox')
for d in ('projects','orchestrator','recordings','study','logs','inbox','outbox'):
    DIR[d].mkdir(parents=True,exist_ok=True)
log = logging.getLogger('ipaddesktop')
log.setLevel(logging.INFO)
handler = RotatingFileHandler(DIR['logs']/'actions.log',maxBytes=1000000,backupCount=3,encoding='utf8')
handler.setFormatter(logging.Formatter('%(asctime)s %(message)s'))
log.addHandler(handler)
SYS = Path(os.environ['SystemRoot'])/'System32'
STEAM = Path(os.environ['ProgramFiles(x86)'])/'Steam'
KEYS = dict(prevDesk=[91,17,37],nextDesk=[91,17,39],newDesk=[91,17,68],
            notifications=[91,78],quickSettings=[91,65],emoji=[91,190],magnify=[91,107],
            zoomOut=[91,109],zoomOff=[91,27],cast=[91,75],projectDisplay=[91,80],
            louder=[175],quieter=[174],mute=[173],play=[179],next=[176],prev=[177],
            leftWin=[91,37],rightWin=[91,39],maximize=[91,38],overview=[91,9],switch=[18,9],desktopShow=[91,68],snip=[91,16,83])
URL = dict(wifi='ms-settings:network-wifi',bluetooth='ms-settings:bluetooth',display='ms-settings:display',
           sound='ms-settings:sound',storage='ms-settings:storagesense',networkPanel='ms-settings:network-status',
           updates='ms-settings:windowsupdate',appsPanel='ms-settings:appsfeatures',background='ms-settings:personalization-background',
           gptWeb='https://chatgpt.com/',translate='https://translate.google.com/',drive='https://drive.google.com/',
           github='https://github.com/',vercel='https://vercel.com/dashboard',browser='https://www.google.com/',
           education='https://fipi.ru/oge',school='https://resh.edu.ru/',settings='ms-settings:',localhost='http://127.0.0.1:18766/')
APPS = dict(code=LOCAL/'Programs/Microsoft VS Code/Code.exe',calc=SYS/'calc.exe',tasks=SYS/'Taskmgr.exe',
            steam=STEAM/'steam.exe',obs=STEAM/'steamapps/common/OBS Studio/bin/64bit/obs64.exe',
            discord=max((LOCAL/'Discord').glob('app-*/Discord.exe'),default=LOCAL/'Discord/Discord.exe'))
AGENTS = ('codex','claude')
GAMES = {'game'+str(i):v for i,v in enumerate(C['games'].values()) if type(v)==int and v>0}
POWER = ('shutdown','restart')
QUICK = ('code','terminal','projects','snip','prev','play','next','mute')
ALLOWED = set(KEYS)|set(URL)|set(APPS)|set(AGENTS)|set(GAMES)|set(POWER)|set(DIR)-{'site'}|{
    'terminal','aiTerminal','lock','screen','shot','server','processes','clip','pdf','volume','appVolume','pause','pomo','reset','record','stopRecord'}
if not APPS['obs'].exists(): APPS['obs']=Path(os.environ['ProgramFiles'])/'obs-studio/bin/64bit/obs64.exe'
if not APPS['code'].exists(): APPS['code']=Path(os.environ['ProgramFiles'])/'Microsoft VS Code/Code.exe'
def unavailable():
    missing=[k for k,v in APPS.items() if not v.is_file()]
    if not (LOCAL/'Microsoft/WindowsApps/wt.exe').exists(): missing+=['terminal','aiTerminal',*AGENTS]
    for k in AGENTS:
        if not shutil.which(k+'.exe') and not (HOME/'.local/bin'/f'{k}.exe').exists(): missing.append(k)
    return missing

def running():
    found=set()
    for p in psutil.process_iter(['name']):
        n=(p.info['name'] or '').lower().removesuffix('.exe')
        if n in AGENTS:
            try:
                if p.parent() and p.parent().name().lower()=="chatgpt.exe": continue
                args=p.cmdline()[1:]
                if any(a in args for a in ('app-server','mcp-server','--version','--help')): continue
            except psutil.Error: pass
        if n in (*AGENTS,'chatgpt','obs64','touchportal','steam','discord','code'): found.add(n)
    return found

def listening(port):
    try:
        with socket.create_connection(('127.0.0.1',port),.25): return True
    except OSError: return False

def obs_config():
    return json.loads(OBS.read_text('utf-8-sig')) if OBS.exists() else {}

def obs_ready():
    o=obs_config()
    return bool(o.get('server_enabled') and o.get('auth_required') and o.get('server_password') and listening(o['server_port']))

def record(start):
    import obsws_python as obs
    o=obs_config()
    if not obs_ready(): raise ValueError('Включите OBS WebSocket с паролем')
    client=obs.ReqClient(host='127.0.0.1',port=o['server_port'],password=o['server_password'],timeout=3)
    try:
        if client.get_record_status().output_active != start:
            (client.start_record if start else client.stop_record)()
        return 'Идёт запись' if start else 'Запись остановлена'
    finally: client.disconnect()

def obs_recording_offset():
    """Read duration only; never start or stop an OBS recording."""
    import obsws_python as obs
    o=obs_config()
    if not obs_ready(): raise ValueError('Подключите OBS WebSocket на ПК')
    client=obs.ReqClient(host='127.0.0.1',port=o['server_port'],password=o['server_password'],timeout=3)
    try:
        status=client.get_record_status()
        if not status.output_active: raise ValueError('Сначала начните запись в OBS')
        return status.output_duration
    finally: client.disconnect()

def sensor():
    try:
        s=sp.check_output([SYS/'nvidia-smi.exe','--query-gpu=utilization.gpu,temperature.gpu,name,memory.used,memory.total','--format=csv,noheader,nounits'],
                          creationflags=sp.CREATE_NO_WINDOW,timeout=3,text=True)
        gpu,temp,name,used,total=s.splitlines()[0].split(',')
        return int(gpu),int(temp),name.strip(),int(used),int(total)
    except Exception: return [None]*5

def cpu_temp():
    import pythoncom,win32com.client
    pythoncom.CoInitialize()
    try:
        for ns in ('LibreHardwareMonitor','OpenHardwareMonitor'):
            try:
                sensors=win32com.client.GetObject('winmgmts:root\\'+ns).ExecQuery("SELECT * FROM Sensor WHERE SensorType='Temperature'")
                for s in sensors:
                    if 'CPU Package' in s.Name: return round(s.Value)
            except Exception: continue
    finally: pythoncom.CoUninitialize()

_sensor_time=0
_sensor_value=None
_sensor_thread=None

def cached_cpu_temp():
    # Broken WMI providers must never stall the main telemetry loop.
    global _sensor_thread,_sensor_time
    def update():
        global _sensor_value,_sensor_time
        try:
            _sensor_value=cpu_temp()
        except Exception:
            _sensor_value=None
        _sensor_time=time.monotonic()
    now=time.monotonic()
    age=now-_sensor_time
    if (_sensor_thread is None or not _sensor_thread.is_alive()) and (
            not _sensor_time or age>(10 if _sensor_value is not None else 90)):
        _sensor_thread=threading.Thread(target=update,daemon=True,name='cpu-temperature')
        _sensor_thread.start()
    return _sensor_value if age<30 else None

def metrics():
    import enhance
    gpu,temp,name,vused,vtotal=sensor()
    try: audio=enhance.audio()
    except Exception: audio={}
    return_data=enhance.system_details()
    return dict(cpu=psutil.cpu_percent(),ram=psutil.virtual_memory().percent,gpu=gpu,gtemp=temp,ctemp=cached_cpu_temp(),
                clock=datetime.now().strftime('%H:%M'),obs=obs_ready(),gpuName=name,vused=vused,vtotal=vtotal,
                network=enhance.rate.read(),audio=audio,**return_data,
                site=listening(18766),processes=sorted(running()))

def terminal(kind):
    ai=kind!='terminal'
    cwd=DIR['orchestrator' if ai else 'projects']
    cmd=[str(LOCAL/'Microsoft/WindowsApps/wt.exe'),'-d',str(cwd)]
    if kind in AGENTS:
        if kind in running(): return 'Уже запущен — '+kind
        exe=shutil.which(kind+'.exe') or str(HOME/'.local/bin'/f'{kind}.exe')
        if not Path(exe).is_file(): raise FileNotFoundError(kind)
        cmd.append(exe)
    sp.Popen(cmd,cwd=cwd)
    return 'Запущено'

def confirm(kind):
    title='Выключить компьютер?' if kind=='shutdown' else 'Перезагрузить компьютер?'
    return win32gui.MessageBox(0,title+'\nСохраните открытые документы.','ipad desktop',0x10000|0x124)==6

def dispatch(k,value=''):
    if k in KEYS:
        for vk in KEYS[k]: win32api.keybd_event(vk,0,0,0)
        for vk in reversed(KEYS[k]): win32api.keybd_event(vk,0,2,0)
    elif k in URL:
        if k=='localhost' and not listening(18766): dispatch('server')
        os.startfile(URL[k])
    elif k in DIR: os.startfile(DIR[k])
    elif k in APPS:
        p=APPS[k]
        if k in ('obs','discord','steam') and p.stem.lower() in running(): return 'Уже запущено'
        sp.Popen([str(p)],cwd=p.parent)
    elif k in GAMES: os.startfile('steam://rungameid/'+str(GAMES[k]))
    elif k in (*AGENTS,'terminal','aiTerminal'): return terminal(k)
    elif k=='lock':
        if not ctypes.windll.user32.LockWorkStation(): raise OSError()
    elif k=='screen': win32gui.PostMessage(65535,274,0xF170,2)
    elif k in POWER:
        if not confirm(k): return 'Отменено на ПК'
        sp.run([SYS/'shutdown.exe','/s' if k=='shutdown' else '/r','/t','0'],check=True,creationflags=sp.CREATE_NO_WINDOW)
    elif k=='processes':
        services=[]
        for name in ('Audiosrv','Spooler','W32Time'):
            try: services.append(name+' '+psutil.win_service_get(name).status())
            except psutil.Error: pass
        return ', '.join(sorted(running())+services)
    elif k=='shot':
        from PIL import ImageGrab
        dest=HOME/'Pictures/iPadDesktop'
        dest.mkdir(parents=True,exist_ok=True)
        ImageGrab.grab(all_screens=True).save(dest/datetime.now().strftime('%Y%m%d-%H%M%S-%f.png'))
        return 'Сохранено в Pictures / iPadDesktop'
    elif k=='server':
        from preview import start
        return start(DIR['site'])
    elif k=='clip':
        if not value or len(value)>16000 or '\0' in value: raise ValueError('Введите до 16 000 символов')
        win32clipboard.OpenClipboard()
        try:
            win32clipboard.EmptyClipboard()
            win32clipboard.SetClipboardText(value,13)
        finally: win32clipboard.CloseClipboard()
    elif k=='pdf':
        files=list(DIR['study'].rglob('*.pdf')) or list(DIR['downloads'].glob('*.pdf'))
        if not files: raise ValueError('Поместите PDF в папку Study')
        os.startfile(max(files,key=lambda p:p.stat().st_mtime))
    elif k in ('pomo','reset','pause'):
        from enhance import focus
        return focus.change(k,value)
    elif k in ('volume','appVolume'):
        from enhance import set_level
        if k=='volume': return set_level(value)
        name,sep,level=value.rpartition(':')
        if not name or not sep: raise ValueError('Укажите сеанс микшера')
        return set_level(level,name)
    elif k in ('record','stopRecord'): return record(k=='record')
    else: raise ValueError('Неизвестная команда')
    return 'Готово'

def execute(k,value=''):
    if k not in ALLOWED: raise ValueError('Недоступная команда')
    mutex=win32event.CreateMutex(None,True,'Local\\iPadDesktopAction_'+k)
    if win32api.GetLastError()==183: return 'Уже выполняется'
    try:
        result=dispatch(k,value)
        log.info('%s %s',k,'cancel' if result.startswith('Отменено') else 'ok')
        if k in AGENTS: time.sleep(2)
        return result
    except Exception as e:
        log.warning('%s failed %s',k,type(e).__name__)
        raise
    finally: mutex.Close()

