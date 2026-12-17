from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from threading import Thread
from pathlib import Path

server=None
def start(directory):
    global server
    if server: return 'Сервер уже запущен'
    if not directory.exists():
        directory.mkdir(parents=True)
        (directory/'index.html').write_text('<meta charset=utf-8><title>iPadDesktopSite</title><style>body{background:#11192a;color:white;font:22px system-ui;margin:10%}a{color:aquamarine}</style><h1>iPad Desktop</h1>Измените index.html в Documents/Projects/iPadDesktopSite<br><br><a href="https://github.com/">GitHub</a> · <a href="https://vercel.com/dashboard">Vercel</a>',encoding='utf8')
    class Handler(SimpleHTTPRequestHandler):
        def __init__(self,*args,**kw): super().__init__(*args,directory=str(directory),**kw)
        def send_head(self):
            p=Path(self.translate_path(self.path))
            if self.headers.get('Host') not in ('127.0.0.1:18766','localhost:18766') or not p.resolve().is_relative_to(directory.resolve()) or any(s.startswith('.') or ':' in s for s in p.relative_to(directory).parts):
                return self.send_error(403)
            if p.is_dir() and any((p/x).is_symlink() for x in ('index.html','index.htm')): return self.send_error(403)
            return super().send_head()
        def list_directory(self,path): return self.send_error(403)
        def log_message(self,*a): pass
    server=ThreadingHTTPServer(('127.0.0.1',18766),Handler)
    Thread(target=server.serve_forever,daemon=True).start()
    return 'Сервер запущен на 127.0.0.1:18766'

