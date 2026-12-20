"""Desktop controls for the bundled edition."""
import ipaddress, json, subprocess, sys, tkinter as tk
from tkinter import ttk, messagebox
from pathlib import Path
import psutil
import configure

ROOT = Path(__file__).resolve().parent
CONFIG = configure.DATA / 'config.json'

def processes(names):
    for p in psutil.process_iter(['exe','cmdline']):
        args = p.info['cmdline'] or []
        if (p.pid != os.getpid() and p.info['exe'] and Path(p.info['exe']) == Path(sys.executable)
                and len(args)>1 and Path(args[1]) in [ROOT/n for n in names]):
            yield p

def stop(all_windows=False):
    names = ['server.py','pair.py']
    if all_windows:
        names += ['manager.py','choose.py','launch.py']
    found = list(processes(names))
    for p in found:
        try: p.terminate()
        except psutil.NoSuchProcess: pass
    psutil.wait_procs(found,timeout=4)

def launch(mode):
    subprocess.Popen([sys.executable,str(ROOT/'launch.py'),mode],cwd=ROOT)

READY = 'Сервер запущен'
WAITING = 'Ожидание сети или запуск сервера…'
STOPPED = 'Сервер остановлен'
pending_check = None


def server_status():
    for process in processes(['server.py']):
        try:
            # Under a Windows venv the launcher delegates to a child interpreter.
            for owner in [process, *process.children()]:
                if owner != process and owner.cmdline()[1:2] != [str(ROOT/'server.py')]:
                    continue
                if any(c.status == psutil.CONN_LISTEN and c.laddr.port == 8744
                       for c in owner.net_connections(kind='tcp4')):
                    return READY
            return WAITING
        except psutil.NoSuchProcess:
            continue
        except psutil.AccessDenied:
            return 'Не удалось проверить порт сервера'
    return STOPPED


def schedule_check(delay, show_code, retries=190):
    global pending_check
    if pending_check is not None:
        window.after_cancel(pending_check)
    pending_check = window.after(delay, check_start, show_code, retries)


def check_start(show_code, retries):
    global pending_check
    pending_check = None
    state = server_status()
    if state == WAITING and retries:
        status.set(state)
        schedule_check(1000, show_code, retries - 1)
        return
    button.config(state='normal')
    if state == READY and show_code:
        status.set('Сервер запущен. Откройте адрес из окна с кодом.')
        launch('pair')
    elif state in (STOPPED, WAITING):
        status.set('Ошибка запуска. Проверьте адрес и порт 8744.')
    else:
        status.set(state)


def stop_panel():
    global pending_check
    if pending_check is not None:
        window.after_cancel(pending_check)
        pending_check = None
    stop()
    status.set(STOPPED)
    button.config(state='normal')


def start():
    try:
        if not options: raise ValueError('Подключите ПК к домашней сети и откройте окно заново.')
        tablet = ipaddress.IPv4Address(entry.get().strip())
        name,addr = options[adapter.current()]
        configure.configure(name,addr,tablet)
        stop()
        launch('server')
        status.set('Запуск…')
        button.config(state='disabled')
        schedule_check(3500, True)
    except Exception as error:
        messagebox.showerror('Проверьте настройки',str(error))

def custom_api():
    from tkinter import simpledialog
    from ai_provider import endpoint,PROVIDERS
    target=configure.DATA/'custom-api.txt'
    old=target.read_text('utf8') if target.exists() else PROVIDERS['custom'][0]
    raw=simpledialog.askstring('Custom API','Base URL без ключа и /chat/completions',initialvalue=old,parent=window)
    if raw is None: return
    try:
        url=endpoint(raw)
        target.parent.mkdir(exist_ok=True,parents=True)
        target.write_text(url,'utf8')
        messagebox.showinfo('Custom API','Обновите вкладку браузера и выберите Custom API. Ключ задаётся отдельно для каждого адреса.')
    except (ValueError,OSError):
        messagebox.showerror('Custom API','Укажите HTTPS Base URL без пароля, параметров и токена. HTTP допустим только на localhost.')

import os
if __name__ == '__main__':
    if '--stop' in sys.argv:
        stop(True)
        sys.exit()
    window = tk.Tk()
    window.title('ipad desktop')
    window.iconbitmap(str(ROOT/'app.ico'))
    frame = ttk.Frame(window,padding=24)
    frame.pack(fill='both',expand=True)
    options = list(configure.devices())
    cfg = json.loads(CONFIG.read_text('utf-8-sig')) if CONFIG.exists() else {}
    ttk.Label(frame,text='Подключение устройства',font=('Segoe UI',18,'bold')).pack(anchor='w')
    ttk.Label(frame,text='Домашняя сеть компьютера').pack(anchor='w',pady=(16,4))
    adapter = ttk.Combobox(frame,width=52,state='readonly',values=[f'{n}   {a}' for n,a in options])
    adapter.pack(fill='x')
    if options: adapter.current(next((i for i,(_,a) in enumerate(options) if str(a.ip)==cfg.get('ip')),0))
    ttk.Label(frame,text='IPv4 телефона, планшета или второго компьютера').pack(anchor='w',pady=(14,4))
    entry = ttk.Entry(frame,font=('Segoe UI',13))
    entry.insert(0,cfg.get('ipad',''))
    entry.pack(fill='x')
    button = ttk.Button(frame,text='Запустить и показать код',command=start)
    button.pack(fill='x',pady=(16,6),ipady=5)
    status = tk.StringVar(value=server_status())
    ttk.Button(frame,text='Остановить сервер',command=stop_panel).pack(fill='x')
    ttk.Label(frame,textvariable=status).pack(anchor='w',pady=(14,0))
    ttk.Button(frame,text='Адрес Custom API…',command=custom_api).pack(fill='x',pady=(10,0))
    if status.get() == WAITING:
        schedule_check(1000, False)
    window.mainloop()

