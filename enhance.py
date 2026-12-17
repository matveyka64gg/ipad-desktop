"""Read-only system snapshots, audio controls and a shared focus timer."""
import asyncio, math, time, threading, os, winreg
from contextlib import contextmanager
from datetime import datetime
import pythoncom, psutil
from pycaw.pycaw import AudioUtilities
from winrt.windows.media.control import GlobalSystemMediaTransportControlsSessionManager as Media

@contextmanager
def com():
    pythoncom.CoInitialize()
    try:
        yield
    finally:
        pythoncom.CoUninitialize()

def audio():
    with com():
        device=AudioUtilities.GetSpeakers()
        endpoint=device.EndpointVolume
        return dict(device=device.FriendlyName,volume=round(endpoint.GetMasterVolumeLevelScalar()*100),
                    muted=bool(endpoint.GetMute()))

def audio_sessions():
    for session in AudioUtilities.GetAllSessions():
        try:
            if session.Process:
                name=session.Process.name().removesuffix('.exe')
                yield name,session.SimpleAudioVolume
        except (OSError,psutil.Error):
            continue

def mixer():
    with com():
        values={}
        for name,level in audio_sessions():
            values[name]=round(level.GetMasterVolume()*100)
        return dict(master=audio(),apps=sorted(values.items(),key=lambda item:item[0].lower()))

def set_level(value,app=None):
    if not value.isascii() or not value.isdecimal() or len(value)>3 or int(value)>100:
        raise ValueError('Укажите громкость от 0 до 100')
    level=int(value)/100
    with com():
        if app is None:
            endpoint=AudioUtilities.GetSpeakers().EndpointVolume
            endpoint.SetMasterVolumeLevelScalar(level,None)
        else:
            matched=False
            for name,channel in audio_sessions():
                if app==name:
                    channel.SetMasterVolume(level,None)
                    matched=True
            if not matched: raise ValueError('Приложение больше не воспроизводит звук')
    return 'Громкость · '+value+'%'

def media_result(op):
    until=time.monotonic()+3
    while int(op.status)==0:
        if time.monotonic()>until:
            op.cancel()
            raise TimeoutError()
        time.sleep(.05)
    return op.get_results()

def watch_player():
    """Poll WinRT independently. A hung media session cannot stall metrics."""
    global track,track_time
    pythoncom.CoInitializeEx(0)
    manager=None
    while True:
        try:
            if manager is None: manager=media_result(Media.request_async())
            session=manager.get_current_session()
            if session:
                meta=media_result(session.try_get_media_properties_async())
                track=dict(title=(meta.title or '')[:150],artist=(meta.artist or '')[:100],
                           playing=int(session.get_playback_info().playback_status)==4)
            else: track={}
            track_time=time.monotonic()
            time.sleep(3)
        except Exception:
            manager=None
            track={}
            time.sleep(12)

track={}
track_time=0
def playback():
    return track if time.monotonic()-track_time<12 else {}

class Focus:
    def __init__(self):
        self.lock=threading.Lock()
        self.end=0
        self.left=0
        self.total=1500

    def read(self):
        with self.lock:
            remaining=self.left or max(0,math.ceil(self.end-time.monotonic()))
            return dict(timer=remaining,paused=bool(self.left),duration=self.total)

    def change(self,k,value):
        with self.lock:
            if k=='reset':
                self.end=self.left=0
                return 'Таймер сброшен'
            if k=='pause':
                if self.left:
                    self.end=time.monotonic()+self.left
                    self.left=0
                    return 'Таймер продолжен'
                self.left=max(0,math.ceil(self.end-time.monotonic()))
                if not self.left: raise ValueError('Сначала запустите таймер')
                return 'Таймер на паузе'
            if value not in ('','5','15','25','45','60'): raise ValueError('Выберите длительность')
            self.total=int(value or 25)*60
            self.left=0
            self.end=time.monotonic()+self.total
            return 'Запущен таймер на '+str(self.total//60)+' мин'

focus=Focus()
boot=psutil.boot_time()
try:
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,r'HARDWARE\DESCRIPTION\System\CentralProcessor\0') as key:
        processor=winreg.QueryValueEx(key,'ProcessorNameString')[0].strip().replace('(R)','').replace('(TM)','')
except OSError:
    processor='CPU'

def system_details():
    disks=[]
    for drive in [p.mountpoint for p in psutil.disk_partitions() if 'fixed' in p.opts]:
        try:
            d=psutil.disk_usage(drive)
            disks.append(dict(name=drive[:2],free=round(d.free/2**30,1),total=round(d.total/2**30,1),used=d.percent))
        except OSError: continue
    mem=psutil.virtual_memory()
    return dict(up=int(time.time()-boot),processor=processor,cores=psutil.cpu_count(),disks=disks,
                memory=round(mem.total/2**30,1),used=round((mem.total-mem.available)/2**30,1),
                date=datetime.now().strftime('%Y-%m-%d'),**focus.read())

class NetRate:
    def __init__(self):
        self.last=None

    def read(self):
        from control import C
        net=psutil.net_io_counters(pernic=True).get(C['adapter'])
        if not net: return None
        now=time.monotonic()
        last=self.last
        self.last=(now,net)
        if not last: return None
        sec=max(.01,now-last[0])
        return [round(max(0,getattr(net,k)-getattr(last[1],k))*8/1e6/sec,2) for k in ['bytes_recv','bytes_sent']]

rate=NetRate()

