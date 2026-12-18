"""Isolated tests. No real clicks, keystrokes, program launches or power actions."""
from unittest.mock import patch
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import httpx
import server, deck, pair


def success_worker(pipe, appid, fallback):
    pipe.send('ready')
    if pipe.recv() == 'go':
        pipe.send('ok')


def stalled_worker(pipe, appid, fallback):
    import os, time
    if not fallback:
        Path(appid).write_text(str(os.getpid())+'\n')
        time.sleep(60)
        return
    pipe.send('ready')
    if pipe.recv()=='go':
        with Path(appid).open('a') as f: f.write('fallback\n')
        pipe.send('ok')


def submitted_worker(pipe, appid, fallback):
    import os, time
    pipe.send('ready')
    if pipe.recv()=='go':
        with Path(appid).open('a') as f: f.write(str(os.getpid())+'\n')
        time.sleep(60)


class Studio(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        td=TemporaryDirectory()
        self.addCleanup(td.cleanup)
        tmp=Path(td.name)
        self.enterContext(patch.object(pair,'ticket',tmp/'pair.bin'))
        self.enterContext(patch.object(deck,'file',tmp/'shortcuts.bin'))
        self.enterContext(patch('server.log'))
        self.enterContext(patch('deck.log'))
        self.enterContext(patch('control.log'))
        self.enterContext(patch.dict(deck.catalog,{'chatgpt':('ChatGPT','Test.App')}))
        server.sessions.clear()
        server.attempts.clear()
        deck.revoke()
        self.c=await self.enterAsyncContext(httpx.AsyncClient(
            transport=httpx.ASGITransport(app=server.app,client=(server.C['ipad'],45321)),
            base_url=pair.url,headers={'Origin':pair.url,'X-Panel':'1'}))
        for path in ('/buttons','/pad','/action'):
            self.assertEqual((await self.c.post(path,json={})).status_code,401)
        self.assertEqual((await self.c.get('/deck')).status_code,401)
        self.assertEqual((await self.c.post('/login',json={'pin':pair.issue()})).status_code,200)

    async def test_catalog(self):
        with patch('menu_launch.launch') as menu:
            d=(await self.c.get('/deck')).json()
            menu.assert_not_called()
        self.assertEqual(d['apps']['chatgpt'],'ChatGPT')
        self.assertEqual(len(d['apps']),len(deck.catalog))
        with patch('menu_launch.launch',return_value='OK') as start:
            r=await self.c.post('/action',json={'key':'chatgpt'})
            self.assertEqual(r.status_code,200)
            start.assert_called_once_with(*deck.catalog['chatgpt'])
        for name in server.ASSETS:
            self.assertEqual((await self.c.get('/assets/'+name)).status_code,200)
        for k in ['cmd','powershell','C:\\test.exe','own0123456789012345']:
            self.assertEqual((await self.c.post('/action',json={'key':k})).status_code,400)

    async def test_stalled_start_menu(self):
        import asyncio
        import menu_launch as menu
        import psutil
        import time
        with TemporaryDirectory() as tmp:
            marker = Path(tmp)/'events'
            with patch.dict(deck.catalog, {'chatgpt':('ChatGPT', str(marker))}), \
                    patch.object(menu, 'worker', stalled_worker), \
                    patch.object(menu, 'LOOKUP_TIMEOUT', 2.5), \
                    patch.object(menu, 'TIMEOUT', 5):
                task=asyncio.create_task(self.c.post('/action',json={'key':'chatgpt'}))
                for _ in range(100):
                    if marker.exists() and marker.stat().st_size: break
                    await asyncio.sleep(.02)
                pid=int(marker.read_text().splitlines()[0])
                self.assertTrue(psutil.pid_exists(pid))
                again=await self.c.post('/action',json={'key':'chatgpt'})
                self.assertEqual(again.status_code,400)
                for path in ('/deck','/config','/snapshot'):
                    self.assertEqual((await self.c.get(path)).status_code,200)
                response=await asyncio.wait_for(task,7)
                self.assertEqual(response.status_code,200)
                self.assertFalse(psutil.pid_exists(pid))
                self.assertEqual(marker.read_text().splitlines()[1:],['fallback'])
                self.assertFalse(menu._busy)

    async def test_timeout_after_submission(self):
        import menu_launch as menu
        import psutil
        with TemporaryDirectory() as tmp:
            marker = Path(tmp)/'events'
            with patch.dict(deck.catalog, {'chatgpt':('ChatGPT', str(marker))}), \
                    patch.object(menu,'worker',submitted_worker), \
                    patch.object(menu,'TIMEOUT',2.5),patch.object(menu,'COOLDOWN',0):
                r=await self.c.post('/action',json={'key':'chatgpt'})
                self.assertEqual(r.status_code,400)
                events=marker.read_text().splitlines()
                self.assertEqual(len(events),1)
                self.assertFalse(psutil.pid_exists(int(events[0])))
                self.assertFalse(menu._busy)
            with patch.object(menu,'worker',success_worker):
                result=await self.c.post('/action',json={'key':'chatgpt'})
                self.assertEqual(result.status_code,200)
                duplicate=await self.c.post('/action',json={'key':'chatgpt'})
                self.assertEqual(duplicate.status_code,400)

    async def test_catalog_identity(self):
        import menu_launch as menu
        from win32com.shell import shell
        with patch.object(shell,'SHParseDisplayName',return_value=([],0)), \
                patch.object(shell,'SHGetNameFromIDList',return_value='other'), \
                patch.object(shell,'ShellExecuteEx') as start:
            with self.assertRaises(LookupError):
                menu.resolve('approved',False)
            start.assert_not_called()
        with patch('win32com.client.Dispatch') as dispatch:
            item=dispatch.return_value.NameSpace.return_value.ParseName.return_value
            item.Path='approved'
            call=menu.resolve('approved',True)
            item.InvokeVerb.assert_not_called()
            call()
            item.InvokeVerb.assert_called_once_with()


    async def test_buttons(self):
        base=dict(op='add',type='web',name='Тест',color='mint',icon='star')
        for url in ['http://example.com','file:///C:/', 'https://user:pass@example.com','javascript:x','https://example.com\\cmd']:
            self.assertEqual((await self.c.post('/buttons',json=dict(base,url=url))).status_code,400)
        url='https://example.com/path'
        r=(await self.c.post('/buttons',json=dict(base,url=url))).json()
        key=r['id']
        self.assertNotIn(url,repr(r))
        self.assertNotIn(b'example.com',deck.file.read_bytes())
        self.assertEqual(deck.read()[key]['dest'],url)
        with patch('os.startfile') as opened:
            await self.c.post('/action',json={'key':key})
            opened.assert_called_once_with(url)
        await self.c.post('/buttons',json=dict(base,op='edit',id=key,name='Изменено'))
        self.assertEqual(deck.read()[key]['name'],'Изменено')
        await self.c.post('/buttons',json={'op':'delete','id':key})
        self.assertEqual(deck.read(),{})
        self.assertEqual((await self.c.post('/buttons',json=dict(base,type='app',app='bad'))).status_code,400)
        alias=(await self.c.post('/buttons',json=dict(base,type='app',app='chatgpt'))).json()['id']
        with patch('deck.launch') as go:
            await self.c.post('/action',json={'key':alias,'value':'untrusted'})
            go.assert_called_once_with('chatgpt')
        with patch('deck.choose',return_value=str(deck.ROOT)) as picker:
            self.assertEqual((await self.c.post('/buttons',json=dict(base,type='folder',dest='ignored'))).status_code,200)
            picker.assert_called_once_with('folder')

    async def test_pad(self):
        async def pad(op,**args):
            return await self.c.post('/pad',json=dict(op=op,**args))
        self.assertEqual((await pad('left')).status_code,403)
        with patch('win32gui.MessageBox',return_value=7):
            self.assertEqual((await pad('enable')).status_code,400)
        with patch('win32gui.MessageBox',return_value=6):
            self.assertEqual((await pad('enable')).status_code,200)
        with patch('win32api.SetCursorPos') as move,patch('win32api.GetCursorPos',return_value=(100,120)),patch('win32api.mouse_event') as click:
            self.assertEqual((await pad('move',x='12',y='-5')).status_code,200)
            move.assert_called_once_with((112,115))
            self.assertEqual((await pad('move',x='9999',y='0')).status_code,400)
            self.assertEqual((await pad('right')).status_code,200)
            self.assertEqual(click.call_count,2)
            self.assertEqual((await pad('cmd')).status_code,400)
            with patch('control.confirm',return_value=False),patch('control.sp.run') as power:
                r=(await self.c.post('/action',json=dict(key='shutdown'))).json()
                await self.c.post('/action',json=dict(key='shutdown',confirm=r['challenge']))
                power.assert_not_called()
            self.assertEqual((await pad('left')).status_code,403)

if __name__=='__main__': unittest.main()
