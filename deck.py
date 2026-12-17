"""ipad desktop • trusted app catalogue, user shortcuts, and a local touchpad."""
import ctypes, hashlib, json, os, re, secrets, subprocess, sys, threading, time
from pathlib import Path
from urllib.parse import urlsplit
import pythoncom, win32com.client, win32api, win32gui, win32con, win32process, psutil
from fastapi import HTTPException
from control import DATA, ROOT, DIR, log
import pair

catalog={}
for row in json.loads((DATA/'startapps.json').read_text('utf-8-sig')):
    title=row['Name']
    code='chatgpt' if title=='ChatGPT' else 'pc'+hashlib.sha256(title.encode()).hexdigest()[:12]
    catalog[code]=(title,row['AppID'])

def apps_folder():
    return win32com.client.Dispatch('Shell.Application').NameSpace('shell:AppsFolder')

# Use the local allowlist here. Shell.Application can block indefinitely.
def available_apps():
    return {code:name for code,(name,_) in catalog.items()}

_launch_lock=threading.Lock()
LAUNCH_TIMEOUT=8

def launch(code):
    name,appid=catalog[code]
    if not _launch_lock.acquire(False):
        raise ValueError('Меню «Пуск» занято. Попробуйте позже.')
    deadline=time.monotonic()+LAUNCH_TIMEOUT
    result=[]
    done=threading.Event()
    def worker():
        try:
            pythoncom.CoInitializeEx(pythoncom.COINIT_APARTMENTTHREADED)
            try:
                item=apps_folder().ParseName(appid)
                if not item or item.Path.lower()!=appid.lower():
                    raise ValueError('Приложение не найдено в меню «Пуск»')
                if time.monotonic()>=deadline: return
                item.InvokeVerb()
                result.append('Открываю '+name)
            finally:
                item=None
                pythoncom.CoUninitialize()
        except Exception as exc:
            result.append(exc)
        finally:
            _launch_lock.release()
            done.set()
    try: threading.Thread(target=worker,daemon=True,name='start-menu').start()
    except Exception:
        _launch_lock.release()
        raise
    if not done.wait(LAUNCH_TIMEOUT) or not result:
        raise ValueError('Меню «Пуск» не отвечает. Проверьте приложение на ПК.')
    if isinstance(result[0],Exception): raise result[0]
    return result[0]

file=DATA/'shortcuts.bin'
mutex=threading.Lock()
physical=threading.Lock()
owner=None
expires=0
ICONS='globe folder gamepad-2 star heart music video code-xml monitor image book-open sparkles messages-square briefcase-business headphones zap rocket palette coffee'.split()
COLORS='violet blue sky mint gold silver orange indigo pink red'.split()

def read():
    if not file.exists(): return {}
    return json.loads(pair.plain(file))

def save(items):
    temp=file.with_suffix('.new')
    temp.write_bytes(pair.secure(json.dumps(items).encode()))
    temp.replace(file)

def public():
    with mutex:
        return {k:{n:x[n] for n in ('name','icon','color','type')} for k,x in read().items()}

def site(text):
    try: u=urlsplit(text)
    except ValueError: raise ValueError('Проверьте адрес сайта')
    if (len(text)>1700 or u.scheme!='https' or not u.hostname or u.username is not None
        or u.password is not None or not re.fullmatch(r'[a-zA-Z0-9.-]+(?::[0-9]{1,5})?',u.netloc)
        or any(c.isspace() or ord(c)<32 or c in '"<>\\|' for c in text)):
        raise ValueError('Нужен адрес HTTPS без пароля, пробелов и специальных символов')
    if u.port==0: raise ValueError('Проверьте порт')
    return text

def local_target(kind,path):
    if not re.match(r'^[A-Za-z]:\\',path) or ':' in path[2:]:
        raise ValueError('Выберите локальный путь')
    p=Path(path).resolve(strict=True)
    if not re.match(r'^[A-Za-z]:\\',str(p)) or ctypes.windll.kernel32.GetDriveTypeW(p.anchor)!=3:
        raise ValueError('Выберите файл на локальном диске')
    if kind=='folder' and p.is_dir(): return p
    if kind=='exe' and p.is_file() and p.suffix.casefold()=='.exe':
        if not any(p.is_relative_to(DIR[d].resolve()) for d in ['inbox','outbox']): return p
    raise ValueError('Выберите установленное приложение вне папок обмена')

def choose(kind):
    """The destination is selected only on Windows, never supplied by the iPad."""
    if not physical.acquire(False): raise ValueError('На ПК уже открыто окно подтверждения')
    try:
        revoke()
        out=subprocess.run([str(Path(sys.executable).with_name('python.exe')), str(ROOT/'choose.py'),kind],capture_output=True,
                           creationflags=subprocess.CREATE_NO_WINDOW,timeout=140,check=True)
        path=out.stdout.decode('utf8')
        if not path: raise ValueError('Выбор отменён на ПК')
        return str(local_target(kind,path))
    finally: physical.release()

def change(data):
    op=data.get('op')
    key=data.get('id','')
    if op not in ('add','edit','delete'): raise ValueError('Неизвестное действие')
    if op=='delete':
        with mutex:
            items=read()
            if key not in items: raise ValueError('Кнопка уже удалена')
            del items[key]
            save(items)
        log.info('shortcut removed')
        return
    name=data.get('name','').strip()
    icon,color=data.get('icon'),data.get('color')
    if not 1<=len(name)<=26 or not name.isprintable() or icon not in ICONS or color not in COLORS:
        raise ValueError('Проверьте название, цвет и значок')
    if op=='add':
        kind=data.get('type')
        if kind=='web': dest=site(data.get('url',''))
        elif kind=='app' and data.get('app') in catalog: dest=data['app']
        elif kind in ('exe','folder'): dest=choose(kind)
        else: raise ValueError('Выберите тип кнопки')
    with mutex:
        items=read()
        if op=='add':
            if len(items)>=80: raise ValueError('Достигнут лимит 80 кнопок')
            key='own'+secrets.token_hex(8)
            items[key]=dict(type=kind,dest=dest)
        elif key not in items: raise ValueError('Кнопка не найдена')
        if op=='edit' and items[key]['type']=='web' and data.get('url'):
            items[key]['dest']=site(data['url'])
        items[key].update(name=name,icon=icon,color=color)
        save(items)
    log.info('shortcut %s',op)
    return key

def run(key):
    if key in catalog: result=launch(key)
    else:
        with mutex: x=read().get(key)
        if not x: raise ValueError('Такой кнопки нет')
        kind=x['type']
        if kind=='web': os.startfile(site(x['dest']))
        elif kind=='app': launch(x['dest'])
        else:
            path=local_target(kind,x['dest'])
            if kind=='folder': os.startfile(path)
            else: subprocess.Popen([str(path)],cwd=path.parent,shell=False)
        result='Открываю '+x['name']
    log.info('launcher %s',key)
    return result

def revoke():
    global owner,expires
    owner=None
    expires=0

def permit(session):
    global owner,expires
    if not physical.acquire(False): raise ValueError('Ожидается ответ на ПК')
    try:
        revoke()
        yes=win32gui.MessageBox(0,'Разрешить подключённому iPad управлять мышью на 10 минут?\\nПодтверждайте только по своему запросу.'.replace('\\n','\n'),'ipad desktop • Трекпад',0x10124)
        if yes!=6: raise ValueError('Управление не разрешено')
        owner=session
        expires=time.monotonic()+600
        log.info('touchpad enabled')
    finally: physical.release()

def remaining(session):
    return max(0,int(expires-time.monotonic())) if owner==session else 0

def pointer(data,session):
    op=data.get('op')
    if op=='stop':
        revoke()
        return
    if physical.locked() or not remaining(session):
        raise HTTPException(403,'Включите трекпад с подтверждением на ПК')
    if op=='move':
        dx,dy=int(data['x']),int(data['y'])
        if abs(dx)>420 or abs(dy)>420: raise ValueError('Слишком большой шаг')
        x,y=win32api.GetCursorPos()
        win32api.SetCursorPos((x+dx,y+dy))
    elif op in ('left','right'):
        flags=(2,4) if op=='left' else (8,16)
        for flag in flags: win32api.mouse_event(flag,0,0,0,0)
    elif op in ('up','down'): win32api.mouse_event(2048,0,0,120 if op=='up' else -120,0)
    else: raise ValueError('Недоступная команда мыши')

def slide(key):
    hwnd=win32gui.GetForegroundWindow()
    if psutil.Process(win32process.GetWindowThreadProcessId(hwnd)[1]).name().lower()!='powerpnt.exe':
        raise ValueError('Сделайте PowerPoint активным окном на ПК')
    vk={'present':116,'forwardSlide':34,'backSlide':33,'darkSlide':66,'endSlide':27}[key]
    if key!='present' and win32gui.GetClassName(hwnd) not in ('screenClass','PPTSlideShowClass'):
        raise ValueError('Сначала запустите показ слайдов')
    win32api.keybd_event(vk,0,0,0)
    win32api.keybd_event(vk,0,2,0)
    return 'PowerPoint'

