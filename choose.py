"""Native Windows selector. No command text or destination is accepted remotely."""
import sys, tkinter as tk
from tkinter import filedialog, messagebox
if __name__=='__main__':
    mode=sys.argv[1]
    if mode not in ('folder','exe'): raise SystemExit(2)
    root=tk.Tk()
    root.withdraw()
    root.attributes('-topmost',True)
    title='ipad desktop • Выберите '+('папку' if mode=='folder' else 'приложение')
    if mode=='folder':
        target=filedialog.askdirectory(parent=root,title=title,mustexist=True)
    else:
        target=filedialog.askopenfilename(parent=root,title=title,filetypes=[('Приложение','*.exe')])
    if target and messagebox.askyesno('ipad desktop','Разрешить открывать с iPad?\n\n'+target,parent=root,default='no'):
        sys.stdout.buffer.write(target.replace('/','\\').encode('utf8'))
    root.destroy()

