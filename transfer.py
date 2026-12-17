import os, re, stat, secrets
from pathlib import Path
from fastapi import FastAPI, Request,HTTPException
from fastapi.responses import FileResponse
from control import DIR,log
files=FastAPI(docs_url=None,redoc_url=None,openapi_url=None)
MAX=512*1024**2

def safe(folder,name):
    base=DIR[folder]
    if not name or len(name)>155 or name.startswith('.') or name.strip(' .')!=name or os.path.isreserved(name) or re.search(r'[\\/:"*?<>|\x00-\x1f]',name):
        raise HTTPException(400,'Недопустимое имя файла')
    p=base/name
    if base.is_junction() or base.is_symlink() or base.resolve()!=base or p.resolve().parent!=base or p.is_symlink() or p.is_junction():
        raise HTTPException(403,'Ссылки запрещены')
    if p.exists():
        st=p.stat()
        if st.st_nlink!=1 or not stat.S_ISREG(st.st_mode) or st.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise HTTPException(403,'Только обычные файлы')
    return p

@files.get('/list')
def listing():
    result=[]
    for f in DIR['outbox'].iterdir():
        try: result.append([f.name,safe('outbox',f.name).stat().st_size])
        except (OSError,HTTPException): pass
    return sorted(result)

@files.get('/get')
def download(name:str):
    f=safe('outbox',name)
    if not f.is_file(): raise HTTPException(404,'Файл не найден')
    log.info('download %s bytes',f.stat().st_size)
    return FileResponse(f,filename=name,media_type='application/octet-stream',headers={'Content-Security-Policy':"sandbox"})

@files.put('/send')
async def upload(request:Request,name:str):
    dest=safe('inbox',name)
    if dest.exists(): raise HTTPException(409,'Файл уже существует. Измените имя')
    if dest.suffix.lower() in {'.lnk','.url','.scf','.exe','.msi','.ps1','.cmd','.bat','.scr','.hta','.vbs','.js','.reg','.com','.dll','.cpl','.pif','.library-ms','.search-ms'}:
        raise HTTPException(400,'Исполняемые файлы и ярлыки запрещены')
    if int(request.headers.get('content-length',0))>MAX: raise HTTPException(413,'Лимит 512 МБ')
    temp=safe('inbox',secrets.token_hex(20)+'.part')
    size=0
    try:
        with temp.open('xb') as out:
            async for block in request.stream():
                size+=len(block)
                if size>MAX: raise HTTPException(413,'Лимит 512 МБ')
                out.write(block)
        temp.rename(safe('inbox',name)) # Windows refuses replacement
    except FileExistsError: raise HTTPException(409,'Файл уже существует')
    finally: temp.unlink(missing_ok=True)
    log.info('upload %d bytes',size)
    return {'message':'Сохранено в Inbox'}

