"""Local interactive setup. No network listeners or firewall changes."""
import ipaddress, json, os, socket
from pathlib import Path
import psutil, win32com.client

DATA=Path(os.environ['LOCALAPPDATA'])/'iPadDesktop'
PRIVATE=[ipaddress.ip_network(n) for n in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16')]
NAMES={'chatgpt','paint','notepad','блокнот','часы','clock','excel','word','powerpoint','telegram desktop','discord','blender','spotify','яндекс музыка','visual studio code','google chrome','microsoft edge','firefox','obs studio','steam','github desktop','cursor','claude','perplexity','opencode','unity hub','vlc media player','capcut','obsidian','calculator','калькулятор'}
def devices():
    for name,items in psutil.net_if_addrs().items():
        for item in items:
            if item.family!=socket.AF_INET or not item.netmask: continue
            addr=ipaddress.ip_interface(f'{item.address}/{item.netmask}')
            if any(addr.network.subnet_of(n) for n in PRIVATE):
                yield name,addr

def configure(name,addr,tablet):
    if tablet not in addr.network or tablet in (addr.ip,addr.network.broadcast_address,addr.network.network_address):
        raise ValueError('Нужен другой IPv4 в той же домашней сети')
    DATA.mkdir(parents=True,exist_ok=True)
    path=DATA/'config.json'
    cfg=json.loads(path.read_text('utf-8-sig')) if path.exists() else dict(
        projects='~/Documents/Projects',orchestrator='~/Documents/Projects',
        logs='%LOCALAPPDATA%/iPadDesktop/logs',configs='%LOCALAPPDATA%/iPadDesktop',
        study='~/Documents/Study',recordings='~/Videos',site='~/Documents/Projects/Preview',games={})
    cfg.update(ip=str(addr.ip),ipad=str(tablet),network=str(addr.network),adapter=name,port=8744)
    rows=[]
    folder=win32com.client.Dispatch('Shell.Application').NameSpace('shell:AppsFolder')
    for app in folder.Items():
        try:
            title,identifier=app.Name,app.Path
            if title.casefold() in NAMES and identifier and not identifier.lower().startswith(('http:', 'https:')):
                rows.append(dict(Name=title,AppID=identifier))
        except Exception: continue
    (DATA/'startapps.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),'utf8')
    path.write_text(json.dumps(cfg,ensure_ascii=False,indent=2),'utf8')
    print('Настройки сохранены в',path)

if __name__=='__main__':
    options=list(devices())
    if not options: raise SystemExit('Подключите ПК к домашней сети IPv4.')
    for i,(name,addr) in enumerate(options,1): print(i,name,addr)
    try:
        i=int(input('Номер Wi-Fi или Ethernet (не VPN): '))
        if not 1<=i<=len(options): raise ValueError('Неверный номер')
        configure(*options[i-1],ipaddress.IPv4Address(input('IPv4 устройства в домашней сети: ').strip()))
    except ValueError as e: raise SystemExit(str(e))

