"""Local tests. No account, screenshots, real commands or DeepSeek connection required."""
import asyncio
import base64
import io
import json
from pathlib import Path
import secrets
import tempfile
import time
import unittest
from unittest.mock import patch
import httpx
from PIL import Image
import server, pair
import assistant_ai as ai
import ai_provider as provider
import ai_tools as tools

class AssistantTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.enterContext(patch.object(ai,'DATA',self.root))
        self.enterContext(patch.object(ai,'ROOT',self.root))
        self.enterContext(patch.dict('os.environ',dict(DEEPSEEK_API_KEY='',AI_PROVIDER='deepseek',GROQ_API_KEY='',OPENROUTER_API_KEY='',AI_ENABLED='false',DEEPSEEK_MODEL='')))
        self.enterContext(patch.object(pair,'ticket',self.root/'ticket'))
        self.enterContext(patch('server.log'))
        self.execute=self.enterContext(patch('server.execute'))
        self.launch=self.enterContext(patch('deck.run'))
        server.attempts.clear()
        server.sessions.clear()
        server.assistant.used.clear()
        server.assistant.recent.clear()
        self.real_client=provider.client
        self.guard=self.enterContext(patch('ai_provider.client',side_effect=AssertionError('unexpected network')))
        self.key=secrets.token_hex(24)
        self.c=await self.enterAsyncContext(httpx.AsyncClient(base_url=pair.url,
            transport=httpx.ASGITransport(app=server.app,client=(server.C['ipad'],45890)),
            headers={'Origin':pair.url,'X-Panel':'1'}))
        for path in ('settings','history'):
            self.assertEqual((await self.c.get('/ai/'+path)).status_code,401)
        for path in ('chat','settings','test','screen','approve','stop','delete'):
            self.assertEqual((await self.post(path,{})).status_code,401)
        self.assertEqual((await self.c.post('/login',json={'pin':pair.issue()})).status_code,200)
        self.request=dict(id=secrets.token_hex(16),nonce=secrets.token_hex(16),query='test')

    async def post(self,path,data):
        return await self.c.post('/ai/'+path,json=data)

    async def enable(self,**extra):
        result=await self.post('settings',dict(enabled=True,key=self.key,**extra))
        self.assertEqual(result.status_code,200)
        self.assertNotIn(self.key,result.text)

    async def test_opt_in_secrets(self):
        self.assertFalse((await self.c.get('/ai/settings')).json()['enabled'])
        for path in ('chat','test','screen'):
            self.assertEqual((await self.post(path,self.request)).status_code,409)
        await self.post('settings',{'enabled':True})
        self.assertEqual((await self.post('chat',self.request)).status_code,409)
        await self.enable()
        self.assertNotIn(self.key.encode(),(self.root/'ai-settings.bin').read_bytes())
        self.assertNotIn(self.key,(await self.c.get('/ai/settings')).text)
        await self.post('settings',{'enabled':False})
        self.assertEqual((await self.post('chat',self.request)).status_code,409)
        self.assertEqual((await self.c.get('/snapshot')).status_code,200)
        self.guard.assert_not_called()

    async def test_environment(self):
        import os
        del os.environ['DEEPSEEK_API_KEY']
        del os.environ['AI_ENABLED']
        val=secrets.token_hex(24)
        (self.root/'.env').write_text('DEEPSEEK_API_KEY='+val+'\nAI_ENABLED=true\n')
        self.assertEqual(ai.require()['key'],val)
        await self.enable()
        self.assertEqual(ai.require()['key'],self.key)
        await self.post('settings',dict(deleteKey=True))
        self.assertEqual(ai.require()['key'],val)

    async def test_stream_tools_and_replay(self):
        await self.enable()
        async def fake(key,data):
            if data['messages'][-1]['role']=='user':
                for i,(name,params) in enumerate([
                        ('get_ram_stats','{}'),('power_control','{"command":"shutdown"}'),
                        ('power_control','{"command":"shutdown"}'),('launch_application','{"app":"powershell.exe"}'),
                        ('arbitrary','{}')]):
                    yield dict(tool_calls=[dict(index=i,id=str(i),function=dict(name=name,arguments=params[:1]))])
                    yield dict(tool_calls=[dict(index=i,function=dict(arguments=params[1:]))])
            else:
                yield {'content':'one'}
                yield {'content':'two'}
        with patch('ai_provider.events',fake):
            response=await self.post('chat',self.request)
            events=[json.loads(v) for v in response.text.splitlines()]
            self.assertEqual([e['type'] for e in events],['read','text','text','proposal','done'])
            self.assertEqual((await self.post('chat',self.request)).status_code,409)
            token=events[-2]['data']['token']
            self.assertEqual((await self.post('approve',dict(token='fake'))).status_code,409)
            self.assertEqual((await self.post('approve',dict(token=token))).json()['key'],'shutdown')
            self.assertEqual((await self.post('approve',dict(token=token))).status_code,409)
        self.execute.assert_not_called()
        self.launch.assert_not_called()
        self.assertNotIn(b'onetwo',(self.root/'ai-history.bin').read_bytes())
        history=(await self.c.get('/ai/history')).json()
        self.assertEqual(history[self.request['id']][0]['a'],'onetwo')
        await self.post('delete',dict(id=self.request['id']))
        self.assertFalse((await self.c.get('/ai/history')).json())


    async def test_exact_timer_request_proposes_on_first_turn(self):
        await self.enable()
        with patch('ai_provider.events',side_effect=AssertionError('no API call needed')):
            r=await self.post('chat',dict(self.request,query='Сбрось таймер'))
        events=[json.loads(line) for line in r.text.splitlines()]
        self.assertEqual([e['type'] for e in events],['text','proposal','done'])
        self.execute.assert_not_called()
        token=events[1]['data']['token']
        approved=await self.post('approve',dict(token=token))
        self.assertEqual(approved.json()['key'],'reset')
        self.assertEqual((await self.post('approve',dict(token=token))).status_code,409)
        self.execute.assert_not_called()
        self.execute.return_value='Таймер сброшен'
        r=await self.c.post('/action',json={'key':'reset','value':''})
        self.assertEqual(r.json()['message'],'Таймер сброшен')
        self.execute.assert_called_once_with('reset','')

    async def test_busy_action_has_no_success_receipt(self):
        self.execute.return_value='Уже выполняется'
        r=await self.c.post('/action',json={'key':'reset','value':''})
        self.assertEqual(r.status_code,409)
        self.assertNotIn('message',r.json())

    async def test_draft_only_event_has_no_approval_and_takes_no_action(self):
        await self.enable()
        draft={'name':'Учёба','steps':[{'kind':'study','value':None},{'kind':'volume','value':30},{'kind':'timer','value':25}]}
        async def fake(c,payload):
            self.assertEqual([x['function']['name'] for x in payload['tools']],['draft_panel_routine'])
            if payload['messages'][-1]['role']=='user':
                yield dict(tool_calls=[dict(index=0,id='draft',function=dict(name='draft_panel_routine',arguments=json.dumps(draft)))])
            else:
                self.assertIn('"executed": false',payload['messages'][-1]['content'])
                yield {'content':'Проверьте черновик.'}
        with patch('ai_provider.events',fake):
            r=await self.post('chat',dict(self.request,query='Сделай кнопку для учёбы'))
        events=[json.loads(line) for line in r.text.splitlines()]
        self.assertEqual([e['type'] for e in events],['text','draft','done'])
        self.assertEqual(events[1]['data'],draft)
        self.assertFalse(server.assistant.proposals)
        self.execute.assert_not_called()

    async def test_marks_are_authenticated_and_recording_only(self):
        from panel_extras import ObsMarks
        path=self.root/'marks.json'
        with patch.object(server,'obs_marks',ObsMarks(path,lambda:19760)):
            self.assertEqual((await self.c.post('/obs/marks',json={'seconds':'1'})).status_code,400)
            r=await self.c.post('/obs/marks',json={})
            self.assertEqual(r.json()['mark']['seconds'],19)
            self.assertEqual((await self.c.get('/obs/marks')).json()['marks'],[r.json()['mark']])
            async with httpx.AsyncClient(base_url=pair.url,
                transport=httpx.ASGITransport(app=server.app,client=(server.C['ipad'],45890)),
                headers={'Origin':pair.url,'X-Panel':'1'}) as guest:
                self.assertEqual((await guest.post('/obs/marks',json={})).status_code,401)
        def stopped(): raise ValueError('Сначала начните запись в OBS')
        with patch.object(server,'obs_marks',ObsMarks(path,stopped)):
            self.assertEqual((await self.c.post('/obs/marks',json={})).status_code,409)
        self.assertEqual(len(json.loads(path.read_text())),1)
        self.execute.assert_not_called()

    async def test_restricted_tools(self):
        for name,arg in [('set_audio_volume',{'percent':True}),('open_folder',{'folder':'C:\\'}),
                         ('set_audio_volume',{'percent':101}),('launch_application',{'app':'cmd.exe'}),
                         ('media_control',{'command':'play','args':'anything'}),('run',{})]:
            with self.assertRaises((ValueError,KeyError)): tools.proposal(name,arg)
        self.assertEqual(tools.proposal('set_dashboard_mode',{'mode':'Игры'})['page'],5)
        self.assertEqual(tools.proposal('set_audio_volume',{'percent':30})['value'],'30')
        self.assertIn('error',tools.stats('hardware',{}))
        s=tools.stats('gpu',dict(sample=time.time(),gpu=20,processes=['not for export']))
        self.assertIsNone(s['gtemp'])
        self.assertNotIn('processes',s)

    async def test_vision(self):
        await self.enable(model='deepseek-v4-pro')
        self.assertEqual((await self.post('screen',{})).status_code,409)
        buf=io.BytesIO()
        Image.new('RGB',(48,48)).save(buf,'PNG')
        self.request['image']=base64.b64encode(buf.getvalue()).decode()
        self.assertEqual((await self.post('chat',self.request)).status_code,409)
        await self.post('settings',dict(model='deepseek-flash'))
        calls=[]
        async def fake(k,payload):
            calls.append(payload)
            yield dict(content='image')
        with patch('ai_provider.events',fake):
            await self.post('chat',self.request)
        self.assertTrue(calls[0]['messages'][-1]['content'][1]['image_url']['url'].startswith('data:image/jpeg;base64,'))
        self.assertNotIn(self.request['image'],(await self.c.get('/ai/history')).text)

    async def test_stop_and_disable(self):
        await self.enable()
        started=asyncio.Event()
        async def fake(k,payload):
            started.set()
            await asyncio.sleep(8)
            yield dict(content='late')
        with patch('ai_provider.events',fake):
            for path in ('stop','settings'):
                started.clear()
                task=asyncio.create_task(self.post('chat',dict(self.request,nonce=secrets.token_hex(16))))
                await asyncio.wait_for(started.wait(),2)
                self.assertEqual((await self.post('chat',self.request)).status_code,409)
                await self.post(path,{'enabled':False})
                self.assertNotIn('late',(await asyncio.wait_for(task,2)).text)
        self.assertFalse((self.root/'ai-history.bin').exists())

    async def test_transport(self):
        await self.enable()
        calls=[]
        def handler(request):
            calls.append(request.url.path)
            if len(calls)==1:return httpx.Response(503)
            if request.url.path=='/models' and len(calls)==2:return httpx.Response(200,json={'data':[{'id':'deepseek-flash'}]})
            if len(calls)==3:
                return httpx.Response(200,text='data: {"choices":[{"delta":{"content":"ok"}}]}\n\ndata: [DONE]\n')
            return httpx.Response(401,text=self.key)
        def client(_):
            return httpx.AsyncClient(base_url=provider.BASE,transport=httpx.MockTransport(handler))
        with patch('ai_provider.client',client):
            r=await self.post('test',{})
            self.assertEqual(r.json()['models'],['deepseek-flash'])
            out=await self.post('chat',self.request)
            self.assertIn('done',out.text)
            self.assertEqual(calls,['/models','/models','/chat/completions'])
            r=await self.post('test',{})
            self.assertNotIn(self.key,r.text)
            self.assertEqual(r.status_code,502)

    async def test_account_isolation(self):
        await self.enable()
        ai.store('history',{'private':[]})
        for name in ('openrouter','groq','custom'):
            response=await self.post('settings',dict(provider=name))
            public=response.json()
            self.assertEqual(public['source'],'')
            self.assertFalse(public['tools'])
            self.assertNotIn('key',public)
            self.assertNotIn('accounts',public)
            self.assertFalse((await self.c.get('/ai/history')).json())
            self.assertEqual((await self.post('chat',self.request)).status_code,409)
            self.assertEqual((await self.post('settings',dict(key=self.key,scope='deepseek'))).status_code,409)
            other=secrets.token_hex(24)
            await self.post('settings',dict(key=other,scope=public['scope']))
            self.assertEqual(ai.require()['key'],other)
        (self.root/'custom-api.txt').write_text('https://example.com/v1')
        self.assertFalse(ai.config()['key'])
        await self.post('settings',dict(provider='deepseek'))
        self.assertEqual(ai.require()['key'],self.key)
        self.assertIn('private',(await self.c.get('/ai/history')).json())

    async def test_openai_compatible(self):
        await self.enable()
        for name in ('openrouter','groq','custom'):
            c=(await self.post('settings',dict(provider=name))).json()
            cfg=dict(scope=c['scope'],stream=False)
            if name!='custom': cfg['key']=secrets.token_hex(20)
            await self.post('settings',cfg)
            records=[]
            def handler(r):
                records.append(json.loads(r.content))
                return httpx.Response(200,json={'choices':[{'message':{'content':'ok'}}]})
            def client(c):
                return httpx.AsyncClient(base_url=c['base'],transport=httpx.MockTransport(handler))
            with patch('ai_provider.client',client):
                result=await self.post('chat',dict(self.request,scope=c['scope'],nonce=secrets.token_hex(16)))
                self.assertIn('done',result.text)
            self.assertNotIn('thinking',records[0])
            self.assertNotIn('tools',records[0])
            self.assertFalse(records[0]['stream'])

    async def test_provider_urls(self):
        for bad in ('http://example.org','https://x:pass@host','https://host/v1?token=x','file:///key','https://host/chat/completions'):
            with self.assertRaises(ValueError): provider.endpoint(bad)
        for name,(base,_) in provider.PROVIDERS.items():
            with patch('ai_provider.client',self.real_client):
                async with provider.client(dict(provider=name,base=base,key='')) as client:
                    r=client.build_request('GET','/models')
                    self.assertEqual(str(r.url),base+'/models')
                    self.assertNotIn('Authorization',r.headers)
                    self.assertFalse(client.follow_redirects)
