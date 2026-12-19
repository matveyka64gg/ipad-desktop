import asyncio, hashlib, threading, socket, secrets,time,json
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, WebSocket,HTTPException
from fastapi.responses import FileResponse,JSONResponse
import uvicorn
from control import C,ROOT,ALLOWED,POWER,execute,log,metrics,DIR,unavailable,DATA,obs_recording_offset
from panel_extras import BuildStatus,ObsMarks
from transfer import files
import pair,enhance,deck
from assistant_ai import Assistant
from collections import deque
history=deque(maxlen=45)
build_status=BuildStatus(ROOT)
obs_marks=ObsMarks(DATA/"obs-marks.json",obs_recording_offset)

sessions={}
pending={}
attempts=[]
state={}
ASSETS=('dusk.webp','latin550.woff2','latin720.woff2','cyrillic550.woff2','cyrillic720.woff2','icon.png')
THEME_NAMES='neko snow rtx mini'.split()
ASSETS+=tuple(name+'.webp' for name in THEME_NAMES)
PUBLIC={'/ai.js','/ai-markdown.js','/ai.css','/','/studio.js','/skins.css','/login','/ui.js','/ui.css'}|{'/assets/'+s for s in ASSETS}
async def sample():
    while True:
        try:
            values=await asyncio.to_thread(metrics)
            values['track']=enhance.playback()
            history.append([values[k] for k in ('cpu','gpu','ram')])
            state.update(values,series=list(history),sample=time.time())
        except Exception as e: log.error('metrics %s',type(e).__name__)
        await asyncio.sleep(2)

@asynccontextmanager
async def lifespan(app):
    threading.Thread(target=enhance.watch_player,daemon=True).start()
    worker=asyncio.create_task(sample())
    yield
    worker.cancel()

app=FastAPI(lifespan=lifespan,docs_url=None,redoc_url=None,openapi_url=None)
app.mount('/files',files)
def sid(r):
    return hashlib.sha256(r.cookies.get('__Host-idp','').encode()).digest()
def valid(r):
    ip,exp=sessions.get(sid(r),(None,0))
    return ip==r.client.host and exp>time.time()
def local(r):
    return r.client.host in (C['ipad'],C['ip']) and r.headers.get('host')==pair.url[8:]
def origin(r):
    return r.headers.get('origin')==pair.url

@app.middleware('http')
async def protect(r:Request,next_call):
    if not local(r) or (r.method!='GET' and (not origin(r) or r.headers.get('x-panel')!='1')):
        return JSONResponse({'detail':'Доступ закрыт'},403)
    if r.url.path not in PUBLIC and not valid(r):
        return JSONResponse({'detail':'Введите код с ПК'},401)
    response=await next_call(r)
    response.headers['Cache-Control']='no-store'
    response.headers['X-Content-Type-Options']='nosniff'
    response.headers['Referrer-Policy']='no-referrer'
    response.headers.setdefault('Content-Security-Policy',"default-src 'self'; img-src 'self' blob:; connect-src 'self' wss://"+pair.url[8:]+"; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'")
    return response

@app.get('/assets/{name}')
def asset(name:str):
    if name not in ASSETS: raise HTTPException(404)
    return FileResponse(ROOT/'assets'/name)

assistant=Assistant(state,sid,valid)
assistant.register(app)

@app.get('/ai.js')
def ai_script(): return FileResponse(ROOT/'ai.js',media_type='application/javascript')

@app.get('/ai-markdown.js')
def ai_markdown(): return FileResponse(ROOT/'ai-markdown.js',media_type='application/javascript')

@app.get('/ai.css')
def ai_styles(): return FileResponse(ROOT/'ai.css',media_type='text/css')

@app.get('/mixer')
def mixer():
    try: return enhance.mixer()
    except Exception: raise HTTPException(409,'Нет доступного устройства вывода')

@app.get('/')
def home(): return FileResponse(ROOT/'index.html')
@app.get('/ui.css')
def css(): return FileResponse(ROOT/'ui.css',media_type='text/css')
@app.get('/studio.js')
def studio(): return FileResponse(ROOT/'studio.js',media_type='application/javascript')
@app.get('/skins.css')
def skins(): return FileResponse(ROOT/'skins.css',media_type='text/css')
@app.get('/ui.js')
def js(): return FileResponse(ROOT/'ui.js',media_type='application/javascript')

async def body(r):
    data=bytearray()
    async for b in r.stream():
        data.extend(b)
        if len(data)>70000: raise HTTPException(413,'Слишком длинный запрос')
    try:
        obj=json.loads(data)
        if isinstance(obj,dict) and all(isinstance(x,str) for x in obj.values()): return obj
    except ValueError: pass
    raise HTTPException(400,'Некорректный запрос')

@app.post('/login')
async def login(r:Request):
    pin=(await body(r)).get('pin','')
    now=time.time()
    attempts[:]=[x for x in attempts if now-x<60]
    if len(attempts)>=5: raise HTTPException(429,'Повторите через минуту')
    attempts.append(now)
    try: expected,exp=json.loads(pair.plain(pair.ticket))
    except Exception: raise HTTPException(403,'Запустите Pair.cmd на ПК')
    if now>exp or not secrets.compare_digest(expected.encode(),pin.encode()): raise HTTPException(403,'Неверный или просроченный код')
    pair.ticket.unlink()
    deck.revoke()
    assistant.reset()
    sessions.clear()
    token=secrets.token_urlsafe(32)
    sessions[hashlib.sha256(token.encode()).digest()]=(r.client.host,now+86400)
    result=JSONResponse({'ok':True})
    result.set_cookie('__Host-idp',token,secure=True,httponly=True,samesite='strict',max_age=86400)
    log.info('paired %s',r.client.host)
    return result

@app.post('/logout')
async def logout(r:Request):
    deck.revoke()
    assistant.reset()
    sessions.pop(sid(r),None)
    return {'ok':True}

@app.get('/snapshot')
def snapshot(): return {**state,**enhance.focus.read(),'build':build_status.public()}

@app.get('/obs/marks')
async def get_obs_marks():
    try: return {'marks':await asyncio.to_thread(obs_marks.list)}
    except (OSError,ValueError) as e: raise HTTPException(409,'Не удалось прочитать метки') from e

@app.post('/obs/marks')
async def add_obs_mark(r:Request):
    if await body(r) != {}: raise HTTPException(400,'Метка не принимает параметры')
    try: return {'mark':await asyncio.to_thread(obs_marks.add)}
    except ValueError as e: raise HTTPException(409,str(e)) from e
    except Exception as e: raise HTTPException(409,'Не удалось получить время записи OBS') from e

@app.get('/config')
def config():
    return dict(disabled=unavailable(),games=list(C['games']),pdf=any(DIR['study'].rglob('*.pdf')) or any(DIR['downloads'].glob('*.pdf')))

@app.get('/deck')
def directory(r:Request):
    return dict(apps=deck.available_apps(),buttons=deck.public(),icons=deck.ICONS,colors=deck.COLORS,seconds=deck.remaining(sid(r)))

@app.post('/buttons')
async def buttons(r:Request):
    data=await body(r)
    try:
        key=await asyncio.to_thread(deck.change,data)
        return dict(id=key,buttons=deck.public())
    except ValueError as e: raise HTTPException(400,str(e))
    except Exception: raise HTTPException(409,'Проверьте выбор на ПК или повторите запрос')

@app.post('/pad')
async def pad(r:Request):
    data=await body(r)
    session=sid(r)
    try:
        if data.get('op')=='enable':
            await asyncio.to_thread(deck.permit,session)
            if not valid(r):
                deck.revoke()
                raise HTTPException(401,'Войдите снова')
        else: deck.pointer(data,session)
        return dict(seconds=deck.remaining(session))
    except (KeyError,ValueError) as e: raise HTTPException(400,str(e))
    except OSError: raise HTTPException(409,'Мышь недоступна')

def protected(k):
    if not deck.physical.acquire(False): raise ValueError('Завершите текущий запрос на ПК')
    try:
        deck.revoke()
        return execute(k)
    finally: deck.physical.release()

@app.post('/action')
async def action(r:Request):
    data=await body(r)
    k=data.get('key','')
    if k=='chatgpt' and k not in deck.catalog:k='gptWeb'
    if k in deck.catalog or (k.startswith('own') and len(k)==19):
        try: return {'message':await asyncio.to_thread(deck.run,k)}
        except ValueError as e: raise HTTPException(400,str(e))
        except Exception: raise HTTPException(409,'Не удалось открыть. Проверьте путь на ПК')
    if k in ('present','backSlide','forwardSlide','darkSlide','endSlide'):
        try: return {'message':await asyncio.to_thread(deck.slide,k)}
        except ValueError as e: raise HTTPException(400,str(e))
        except Exception: raise HTTPException(409,'Проверьте активное окно PowerPoint')
    if k not in ALLOWED: raise HTTPException(400,'Команда запрещена')
    if k in POWER:
        key=(sid(r),k)
        if 'confirm' not in data:
            nonce=secrets.token_hex(16)
            pending[key]=(nonce,time.monotonic()+25)
            return {'challenge':nonce}
        expected,until=pending.pop(key,('',0))
        if time.monotonic()>until or data['confirm']!=expected: raise HTTPException(403,'Подтверждение истекло')
    try:
        if k in POWER or k=='lock':
            return {'message':await asyncio.to_thread(protected,k)}
        result={'message':await asyncio.to_thread(execute,k,data.get('value',''))}
        if result['message']=='Уже выполняется':
            raise HTTPException(409,'Команда уже выполняется; новое действие не запущено')
        if k in ('pomo','pause','reset'): result.update(enhance.focus.read())
        if k in ('volume','mute','louder','quieter'):
            try: result['audio']=await asyncio.to_thread(enhance.audio)
            except Exception: pass
        return result
    except HTTPException: raise
    except ValueError as e: raise HTTPException(400,str(e))
    except Exception as e: raise HTTPException(409,'Проверьте приложение или путь · '+type(e).__name__)

@app.websocket('/live')
async def live(ws:WebSocket):
    if not (local(ws) and origin(ws) and valid(ws)): return await ws.close()
    await ws.accept()
    try:
        while valid(ws):
            await ws.send_json(snapshot())
            await asyncio.sleep(2)
        await ws.close()
    except Exception: pass

def wait_for_network(ip):
    """Wait for the configured IPv4 after sign-in, without opening a listener."""
    deadline = time.monotonic() + 180
    while True:
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
                probe.bind((ip, 0))
            return
        except OSError as exc:
            if exc.errno != 10049:  # Windows WSAEADDRNOTAVAIL
                raise
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                log.error('IPv4 %s unavailable after 180s. Check the network adapter and restart.', ip)
                raise
            time.sleep(min(2, remaining))


if __name__=='__main__':
    import sys
    if sys.stderr is None:
        sys.stdout=sys.stderr=open(DIR['logs']/'runtime.log','a',encoding='utf8')
    wait_for_network(C['ip'])
    pwd=pair.tls()
    log.info('starting %s',pair.url)
    uvicorn.run(app,host=C['ip'],port=C['port'],proxy_headers=False,ssl_keyfile=str(pair.key),
                ssl_keyfile_password=pwd,ssl_certfile=str(pair.cert),access_log=False,ws_max_size=4096,log_level='warning')


