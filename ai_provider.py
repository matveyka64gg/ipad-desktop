"""OpenAI-compatible transport. Never expose upstream bodies or headers on failure."""
import asyncio
import json
import re

import httpx

BASE='https://api.deepseek.com'
DEFAULT='deepseek-flash'
VISION={'deepseek-flash','deepseek-v4-flash','deepseek-v4-flash-vision-exp'}
MODEL=re.compile(r'[A-Za-z0-9_][A-Za-z0-9_./:@+-]{0,191}')
ERRORS={
    400:'API отклонил формат запроса или модель. Обновите список моделей.',
    401:'Ключ API не принят. Проверьте ключ в настройках.',
    402:'Недостаточно средств на счёте API.',
    403:'Доступ к API запрещён.',
    404:'Модель или метод API недоступны.',
    422:'API не принял параметры запроса.',
    429:'Лимит запросов API. Повторите позже.',
}

class Failure(Exception):
    pass

PROVIDERS={
    'deepseek':(BASE,DEFAULT),
    'openrouter':('https://openrouter.ai/api/v1','openrouter/free'),
    'groq':('https://api.groq.com/openai/v1','llama-3.3-70b-versatile'),
    'custom':('http://127.0.0.1:11434/v1','llama3.2'),
}

def endpoint(value):
    from urllib.parse import urlsplit
    url=value.strip().rstrip('/')
    parts=urlsplit(url)
    local=parts.hostname in ('localhost','127.0.0.1','::1')
    if (not parts.hostname or parts.username is not None or parts.query or parts.fragment
        or not re.fullmatch(r'[a-zA-Z0-9.:/_[\]-]+',url) or parts.port==0
        or parts.scheme not in (('http','https') if local else ('https',))
        or url.endswith(('/chat/completions','/models'))):
        raise ValueError('Use an HTTPS base URL or HTTP on localhost')
    return url

def client(cfg):
    secret=cfg['key']
    headers={'Authorization':'Bearer '+secret} if secret else {}
    if cfg['provider']=='openrouter':
        headers['X-Title']='ipad desktop'

    return httpx.AsyncClient(base_url=cfg['base'],headers=headers,
                             timeout=httpx.Timeout(32,connect=8),trust_env=False,follow_redirects=False)

async def events(cfg,payload=None):
    """Retry temporary failures only before receiving the first delta."""
    if payload is not None:
        payload=dict(payload)
        if cfg['provider']!='deepseek': payload.pop('thinking',None)
        if not cfg['stream']: payload['stream']=False
    async with client(cfg) as api:
        for attempt in range(3):
            started=False
            try:
                method,path=('GET','/models') if payload is None else ('POST','/chat/completions')
                async with api.stream(method,path,**({} if payload is None else {'json':payload})) as response:
                    status=response.status_code
                    if status in (429,500,502,503,504) and attempt<2:
                        await asyncio.sleep(.65*(2**attempt))
                        continue
                    if status!=200: raise Failure(ERRORS.get(status,f'API недоступен (HTTP {status}).'))
                    if payload is None:
                        body=json.loads(await response.aread())
                        models=[row['id'] for row in body['data'] if MODEL.fullmatch(row['id'])]
                        if not models: raise Failure('API не вернул доступных моделей.')
                        yield models
                        return
                    if not cfg['stream'] or 'application/json' in response.headers.get('content-type',''):
                        body=json.loads(await response.aread())
                        yield body['choices'][0]['message']
                        return
                    async for line in response.aiter_lines():
                        if not line.startswith('data:'): continue
                        data=line[5:].strip()
                        if data=='[DONE]': return
                        chunk=json.loads(data)
                        if 'error' in chunk: raise Failure('API прервал генерацию.')
                        if not chunk.get('choices'): continue
                        started=True
                        choice=chunk['choices'][0]
                        if choice.get('finish_reason') in ('content_filter','insufficient_system_resource'):
                            raise Failure('API остановил ответ.')
                        yield choice.get('delta') or {}
                    raise Failure('Поток ответа прерван. Повторите запрос.')
            except (httpx.ConnectError,httpx.TimeoutException,httpx.ReadError,httpx.RemoteProtocolError) as err:
                if started or attempt==2:
                    raise Failure('Нет связи с API. Проверьте интернет и повторите запрос.') from None
                await asyncio.sleep(.65*(2**attempt))
    raise Failure('Не удалось подключиться к API.')

