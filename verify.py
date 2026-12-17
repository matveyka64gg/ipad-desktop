"""Local integration test. Invalidates existing panel sessions."""
import ssl,secrets, json, time
from unittest.mock import patch,MagicMock
import httpx
from websockets.sync.client import connect
import pair,control as c
def verify():
    context=ssl.create_default_context(cafile=str(pair.cert))
    headers={'Origin':pair.url,'X-Panel':'1'}
    with httpx.Client(base_url=pair.url,verify=context,trust_env=False,headers=headers,timeout=8) as h:
        assert h.get('/config').status_code==401
        assert h.post('/login',headers={'Origin':'https://example.net'},json={}).status_code==403
        assert h.post('/login',json={'pin':pair.issue()}).status_code==200
        assert h.get('/config').is_success
        deck=h.get('/deck').json()
        assert isinstance(deck['apps'],dict)
        assert h.post('/pad',json={'op':'move','x':'0','y':'0'}).status_code==403
        print('Apps:',len(deck['apps']))
        mix=h.get('/mixer').json()
        if 'master' in mix: assert 0<=mix['master']['volume']<=100
        print('Mixer OK. Sessions:',len(mix.get('apps',[])))
        for path in ['/', '/ui.css?v=3','/ui.js?v=3','/studio.js?v=3','/skins.css?v=3','/assets/snow.webp','/assets/mini.webp','/assets/latin550.woff2','/assets/dusk.webp']:
            assert h.get(path).is_success,path
        assert h.post('/action',json={'key':'cmd.exe'}).status_code==400
        for k in c.POWER:
            assert 'challenge' in h.post('/action',json={'key':k}).json()
            assert h.post('/action',json={'key':k,'confirm':'incorrect'}).status_code==403
        print('Auth, origin, allowlist, power gates OK')
        with connect(pair.url.replace('https:','wss:')+'/live',ssl=context,origin=pair.url,proxy=None,
                     additional_headers={'Cookie':'__Host-idp='+h.cookies['__Host-idp']}) as ws:
            data=json.loads(ws.recv(timeout=6))
            assert 'series' in data and 'audio' in data and 'disks' in data
            print('Live telemetry OK')
            assert 'cpu' in json.loads(ws.recv(timeout=6))
        name='проверка '+secrets.token_hex(6)+'.txt'
        a,b=(c.DIR[k]/name for k in ('inbox','outbox'))
        try:
            for bad in ['../test','C:\\temp\\file','aux.txt','test.txt:ads','test.','test.exe','..\\x','/x','test.png/../foo']:
                assert h.put('/files/send',params={'name':bad},content=b'x').status_code in (400,403),bad
            assert h.put('/files/send',params={'name':name},content=b'sample').is_success
            assert h.put('/files/send',params={'name':name},content=b'other').status_code==409
            assert a.read_bytes()==b'sample'
            b.write_bytes(a.read_bytes())
            assert [name,6] in h.get('/files/list').json()
            assert h.get('/files/get',params={'name':name}).content==b'sample'
            assert h.get('/files/get',params={'name':'../dpapi.bin'}).status_code==400
        finally:
            a.unlink(missing_ok=True)
            b.unlink(missing_ok=True)
        print('Files OK')
        for k in ('processes','server','pomo','pause','pause','reset'):
            r=h.post('/action',json={'key':k})
            assert r.is_success,r.text
            print(k,r.json())
        assert httpx.get(c.URL['localhost'],trust_env=False).is_success
        h.post('/logout',json={})
        assert h.get('/snapshot').status_code==401
    print('Live checks OK')
if __name__=='__main__':verify()


