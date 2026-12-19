"""Read selected telemetry, or create proposals. No command execution here."""
import time
import psutil
import control as pc
import deck

PAGES = ['Главная','Разработка','ИИ-агенты','Система','Файлы','Игры','Учёба','Сценарии','Кнопки','Пульт']
FIELDS = {
    'cpu': ['processor','cores','cpu','ctemp'],
    'gpu': ['gpuName','gpu','gtemp','vused','vtotal'],
    'ram': ['memory','used','ram'],
    'disk': ['disks'],
    'network': ['network'],
    'audio': ['audio'],
}
READ = {'get_'+k+'_stats':k for k in FIELDS}
READ.update(get_system_info='hardware',get_running_processes='processes',
            get_installed_applications='apps')
NAMES = dict(steam='Steam',obs='OBS',discord='Discord',calc='Калькулятор',
             code='VS Code',browser='Браузер',tasks='Диспетчер задач',gptWeb='ChatGPT Web')
FOLDERS = dict(projects='Проекты',downloads='Загрузки',desktop='Рабочий стол',
               study='Учёба',recordings='Записи',inbox='Inbox',outbox='Outbox')
MEDIA = dict(play='Пуск / пауза',prev='Предыдущий трек',next='Следующий трек',mute='Переключить звук')
POWER = dict(shutdown='Выключить ПК',restart='Перезагрузить ПК',lock='Заблокировать ПК')
LABELS = dict(hardware='Показатели ПК',processes='Топ по памяти',apps='Каталог приложений',
              cpu='CPU',gpu='GPU',ram='RAM',disk='Накопители',network='Скорость сети',audio='Аудио')

def apps():
    found = {k:v for k,v in NAMES.items() if k not in pc.APPS or pc.APPS[k].is_file()}
    found.update(deck.available_apps())
    for i,name in enumerate(pc.C['games']):
        if 'game'+str(i) in pc.GAMES:
            found['game'+str(i)] = name
    return found

def memory_users():
    rows=[]
    for p in psutil.process_iter(['name','memory_info']):
        m=p.info['memory_info']
        if m and p.info['name']:
            rows.append((p.info['name'],round(m.rss/1048576,1)))
    return {'top_processes_MiB': sorted(rows,key=lambda row:-row[1])[:8]}

def stats(kind,state):
    if kind=='processes': return memory_users()
    if kind=='apps': return apps()
    if not state.get('sample') or time.time()-state['sample']>15:
        return {'error':'Нет свежих данных мониторинга'}
    groups=['cpu','gpu','ram','disk','network'] if kind=='hardware' else [kind]
    result={k:state.get(k) for group in groups for k in FIELDS[group]}
    if 'ram' in groups:
        result['available_GiB']=round(psutil.virtual_memory().available/2**30,2)
    if 'audio' in groups:
        result['audio']={k:(state.get('audio') or {}).get(k) for k in ('volume','muted')}
    return result

# Every mutation has one argument. The model never supplies a path, executable or shell string.
FOCUS = {
    'start_5':('pomo','5','Таймер на 5 минут'),
    'start_15':('pomo','15','Таймер на 15 минут'),
    'start_25':('pomo','25','Таймер на 25 минут'),
    'start_45':('pomo','45','Таймер на 45 минут'),
    'start_60':('pomo','60','Таймер на 60 минут'),
    'pause':('pause','','Приостановить или продолжить таймер'),
    'reset':('reset','','Сбросить таймер'),
}
COMMANDS = {
    'control_focus_timer':('timer_command','Управлять таймером фокуса',FOCUS),
    'launch_application':('app','Открыть приложение по ID из get_installed_applications или по точному названию',None),
    'open_folder':('folder','Открыть папку',FOLDERS),
    'set_audio_volume':('percent','Установить громкость Windows',None),
    'media_control':('command','Управлять музыкой',MEDIA),
    'set_dashboard_mode':('mode','Открыть раздел панели, игровой режим = Игры',PAGES),
    'power_control':('command','Питание Windows, только по явной просьбе',POWER),
}

def schema():
    for name in [*READ,*COMMANDS]:
        props={}
        if name in READ:
            desc=LABELS[READ[name]]
        else:
            arg,desc,choices=COMMANDS[name]
            props[arg]=({'type':'integer','minimum':0,'maximum':100} if arg=='percent'
                        else {'type':'string'})
            if choices: props[arg]['enum']=list(choices)
            desc+=' (только предложить, пользователь подтверждает на панели)'
        yield {'type':'function','function':{'name':name,'description':desc,
               'parameters':dict(type='object',properties=props,required=list(props),additionalProperties=False)}}

def proposal(name,args):
    arg,_,choices=COMMANDS[name]
    if not isinstance(args,dict) or set(args)!={arg}: raise ValueError
    val=args[arg]
    if arg=='percent':
        if type(val) is not int or not 0<=val<=100: raise ValueError
        return dict(key='volume',value=str(val),label=f'Громкость Windows · {val}%')
    if type(val) is not str or not val or len(val)>96: raise ValueError
    if arg=='app':
        choices=apps()
        val=next((k for k,v in choices.items() if val.casefold() in (v.casefold(),k.casefold())),None)
    if val not in choices: raise ValueError
    if arg=='mode': return dict(page=PAGES.index(val),label='Раздел · '+val)
    if arg=='timer_command':
        key,value,label=FOCUS[val]
        return dict(key=key,value=value,label=label)
    label={'folder':'Папка · ','app':'Запустить · '}.get(arg,'')+choices[val]
    return dict(key=val,label=label)

