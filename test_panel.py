"""Integration tests with a separate in-process session and temporary transfer directories."""
import asyncio
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import httpx
import server
import pair
import enhance
import manager
from unittest.mock import Mock, call


class StartupTests(unittest.TestCase):
    def setUp(self):
        self.bind = self.enterContext(patch('server.socket.socket')).return_value.__enter__.return_value.bind
        self.sleep = self.enterContext(patch('server.time.sleep'))
        self.ip = '192.0.2.1'

    def test_ready_network(self):
        server.wait_for_network(self.ip)
        self.bind.assert_called_once_with((self.ip, 0))
        self.sleep.assert_not_called()

    def test_delayed_address(self):
        self.bind.side_effect = [OSError(10049, 'not ready'), None]
        server.wait_for_network(self.ip)
        self.assertEqual(self.bind.call_args_list, [call((self.ip, 0))] * 2)
        self.sleep.assert_called_once_with(2)

    def test_deadline(self):
        self.bind.side_effect = OSError(10049, 'not ready')
        with patch('server.time.monotonic', side_effect=[0, 179, 180]), patch('server.log') as log:
            with self.assertRaises(OSError):
                server.wait_for_network(self.ip)
            log.error.assert_called_once()
        self.sleep.assert_called_once_with(1)

    def test_other_errors_fail_immediately(self):
        self.bind.side_effect = OSError(10013, 'denied')
        with self.assertRaises(OSError):
            server.wait_for_network(self.ip)
        self.sleep.assert_not_called()

    def test_wait_for_server_listener(self):
        p = Mock()
        p.children.return_value = []
        with patch.object(manager, 'processes', return_value=[p]):
            p.net_connections.return_value = []
            self.assertEqual(manager.server_status(), manager.WAITING)
            listener = Mock(status='LISTEN')
            listener.laddr.port = 8744
            p.net_connections.return_value = [listener]
            self.assertEqual(manager.server_status(), manager.READY)
            child = Mock()
            p.children.return_value = [child]
            p.net_connections.return_value = []
            child.net_connections.return_value = [listener]
            child.cmdline.return_value = ['python', 'other.py']
            self.assertEqual(manager.server_status(), manager.WAITING)
            child.cmdline.return_value = ['python', str(manager.ROOT/'server.py')]
            self.assertEqual(manager.server_status(), manager.READY)

    def test_stop_cancels_pairing(self):
        with patch.multiple(manager, window=Mock(), status=Mock(), button=Mock(), create=True), \
                patch.object(manager, 'server_status', return_value=manager.WAITING), \
                patch.object(manager, 'stop'), patch.object(manager, 'launch') as launch:
            manager.check_start(True, 1)
            manager.stop_panel()
            manager.window.after_cancel.assert_called_once_with(manager.window.after.return_value)
            launch.assert_not_called()


class PanelTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.enterContext(patch('control.log'))
        self.enterContext(patch('transfer.log'))
        self.enterContext(patch('server.log'))
        data=tempfile.TemporaryDirectory()
        self.addCleanup(data.cleanup)
        root=Path(data.name)
        self.enterContext(patch.object(pair,'ticket',root/'pair.tmp'))
        paths={name:root/name for name in ('inbox','outbox')}
        for path in paths.values(): path.mkdir()
        self.enterContext(patch.dict(server.DIR,paths))
        self.client=await self.enterAsyncContext(httpx.AsyncClient(
            transport=httpx.ASGITransport(app=server.app,client=(server.C['ipad'],34567)),
            base_url=pair.url,headers={'Origin':pair.url,'X-Panel':'1'}))
        server.attempts.clear()
        server.sessions.clear()
        enhance.focus.change('reset','')
        for path in ['/config','/mixer','/snapshot','/files/list']:
            self.assertEqual((await self.client.get(path)).status_code,401)
        pin=pair.issue()
        self.assertEqual((await self.client.post('/login',json={'pin':pin})).status_code,200)
        self.assertEqual((await self.client.post('/login',json={'pin':pin})).status_code,403)

    async def post(self,key,value='',status=200):
        r=await self.client.post('/action',json={'key':key,'value':value})
        self.assertEqual(r.status_code,status,r.text)
        return r.json()

    async def test_windows(self):
        data=await asyncio.to_thread(server.metrics)
        self.assertTrue(data['memory']>0)
        self.assertTrue(data['disks'])
        master=(await self.client.get('/mixer')).json()
        self.assertIn('volume',master['master'])
        print('Audio sessions:',len(master['apps']))
        for val in ['101','NaN','-1','0.2','+100','0;cmd']:
            await self.post('volume',val,400)
        await self.post('appVolume','NoSuchiPadDesktopApp:80',400)
        with patch('enhance.set_level',return_value='OK') as set_level:
            await self.post('appVolume','Discord:70')
            set_level.assert_called_with('70','Discord')
            await self.post('volume','12')
            set_level.assert_called_with('12')
        for key in ('leftWin','rightWin','overview','maximize'):
            with patch('win32api.keybd_event') as keys:
                await self.post(key)
                self.assertEqual(keys.call_count,4)

    async def test_timer(self):
        await self.post('pomo','999',400)
        for length in ['5','15','25','45','60']:
            r=await self.post('pomo',length)
            self.assertEqual(int(length)*60,r['duration'])
            self.assertTrue((await self.post('pause'))['paused'])
            self.assertFalse((await self.post('pause'))['paused'])
            self.assertEqual((await self.post('reset'))['timer'],0)
        await self.post('pause','',400)

    async def test_protection(self):
        await self.post('arbitrary','',400)
        for key in ['shutdown','restart']:
            gate=await self.post(key)
            self.assertIn('challenge',gate)
            with patch('control.confirm',return_value=False),patch('control.sp.run') as run:
                data={'key':key,'confirm':gate['challenge']}
                r=await self.client.post('/action',json=data)
                self.assertIn('Отменено',r.json()['message'])
                self.assertEqual((await self.client.post('/action',json=data)).status_code,403)
                run.assert_not_called()
        self.assertEqual((await self.client.post('/action',headers={'Origin':'https://example.net'},json={'key':'pomo'})).status_code,403)
        self.assertEqual((await self.client.post('/logout')).status_code,200)
        self.assertEqual((await self.client.get('/snapshot')).status_code,401)

    async def test_files(self):
        for name in ['..\\outside.txt','./bad','test.cmd','file.txt:x','x.lnk','CON','..']:
            r=await self.client.put('/files/send',params={'name':name},content=b'x')
            self.assertEqual(r.status_code,400)
        text='Заметка с iPad'
        path='/files/send?name=Note-1.txt'
        self.assertEqual((await self.client.put(path,content=text.encode())).status_code,200)
        self.assertEqual((server.DIR['inbox']/'Note-1.txt').read_text('utf8'),text)
        self.assertEqual((await self.client.put(path,content=b'2')).status_code,409)
        self.assertEqual((await self.client.get('/files/list')).json(),[])

if __name__=='__main__':
    unittest.main()

