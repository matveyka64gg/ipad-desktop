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
        def ready():
            button.config(state='normal')
            if any(processes(['server.py'])):
                status.set('Сервер запущен. Откройте адрес из окна с кодом.')
                launch('pair')
            else:
                status.set('Ошибка запуска. Проверьте адрес и порт 8744.')
        window.after(3500,ready)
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
        messagebox.showinfo('Custom API','Обновите Safari и выберите Custom API. Ключ задаётся отдельно для каждого адреса.')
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
    ttk.Label(frame,text='Подключение iPad',font=('Segoe UI',18,'bold')).pack(anchor='w')
    ttk.Label(frame,text='Домашняя сеть компьютера').pack(anchor='w',pady=(16,4))
    adapter = ttk.Combobox(frame,width=52,state='readonly',values=[f'{n}   {a}' for n,a in options])
    adapter.pack(fill='x')
    if options: adapter.current(next((i for i,(_,a) in enumerate(options) if str(a.ip)==cfg.get('ip')),0))
    ttk.Label(frame,text='IPv4 планшета   ·   Настройки → Wi-Fi → ⓘ').pack(anchor='w',pady=(14,4))
    entry = ttk.Entry(frame,font=('Segoe UI',13))
    entry.insert(0,cfg.get('ipad',''))
    entry.pack(fill='x')
    button = ttk.Button(frame,text='Запустить и показать код',command=start)
    button.pack(fill='x',pady=(16,6),ipady=5)
    status = tk.StringVar(value='Сервер запущен' if any(processes(['server.py'])) else 'Сервер остановлен')
    ttk.Button(frame,text='Остановить сервер',command=lambda:(stop(),status.set('Сервер остановлен'))).pack(fill='x')
    ttk.Label(frame,textvariable=status).pack(anchor='w',pady=(14,0))
    ttk.Button(frame,text='Адрес Custom API…',command=custom_api).pack(fill='x',pady=(10,0))
    window.mainloop()

