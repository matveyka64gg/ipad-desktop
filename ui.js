'use strict'
const $=(sel,ctx=document)=>ctx.querySelector(sel)
const all=(sel,ctx=document)=>Array.from(ctx.querySelectorAll(sel))
const svg=id=>'<svg aria-hidden="true"><use href="#i-'+id+'"></use></svg>'
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))
const pad=n=>String(n).padStart(2,'0')
const fmt=t=>pad(Math.floor(t/60))+':'+pad(t%60)
const set=(s,v)=>{let el=$(s);if(el&&el.textContent!==String(v))el.textContent=v}
const label=(name,attrs,text)=>'<button '+attrs+'>'+svg(name)+'<span>'+esc(text)+'</span></button>'
const pages=[
 ['layout-dashboard','Главная',''],
 ['code-xml','Разработка','codex claude code terminal github vercel browser projects server localhost switch shot'],
 ['sparkles','ИИ-агенты','codex claude aiTerminal processes orchestrator logs configs'],
 ['sliders-horizontal','Система','mixer quieter louder mute prev play next overview leftWin maximize rightWin desktopShow tasks settings shot snip screen lock restart shutdown'],
 ['folder-closed','Файлы','explorer downloads desktop projects clip note inbox outbox'],
 ['gamepad-2','Игры','steam discord obs recordings record stopRecord'],
 ['graduation-cap','Учёба','study calc education school pdf note clip'],
 ['layers-3','Сценарии',''],['grid-2x2','Кнопки',''],['touchpad','Пульт','']
]
const dict={
 code:['code-xml','VS Code','blue'],terminal:['terminal','Терминал','silver'],aiTerminal:['square-terminal','Терминал ИИ','violet'],
 codex:['box','Codex CLI','sky'],claude:['asterisk','Claude Code','orange'],github:['git-branch','GitHub','silver'],vercel:['triangle','Vercel','silver'],
 projects:['folder-code','Проекты','gold'],browser:['globe','Браузер','blue'],server:['server','Старт сервера','mint'],localhost:['monitor','Localhost','sky'],
 switch:['panels-top-left','Сменить окно'],shot:['camera','Скриншот','pink'],orchestrator:['folder-open','Оркестратор','gold'],logs:['scroll-text','Журнал','mint'],
 configs:['settings-2','Конфигурации','sky'],processes:['activity','Процессы','mint'],louder:['volume-2','Громче'],quieter:['volume-1','Тише'],mute:['volume-x','Без звука','orange'],
 play:['play','Пуск / пауза','mint'],prev:['skip-back','Предыдущий'],next:['skip-forward','Следующий'],lock:['lock','Блокировка','orange'],
 screen:['monitor-off','Экран выкл.','violet'],restart:['rotate-cw','Перезагрузка','red'],shutdown:['power','Выключение','red'],tasks:['chart-no-axes-combined','Диспетчер задач','mint'],
 settings:['settings','Параметры ПК','silver'],desktopShow:['app-window','Свернуть окна','sky'],snip:['scissors','Фрагмент','pink'],explorer:['folder-open','Проводник','gold'],
 downloads:['download','Загрузки','mint'],desktop:['monitor','Рабочий стол','blue'],clip:['clipboard','В буфер ПК','mint'],inbox:['inbox','Открыть Inbox','blue'],
 outbox:['send','Открыть Outbox','pink'],steam:['gamepad-2','Steam','sky'],discord:['headphones','Discord','indigo'],obs:['aperture','OBS Studio','silver'],
 record:['circle-dot','Начать запись','red'],stopRecord:['square','Стоп записи','orange'],recordings:['clapperboard','Записи','gold'],
 study:['book-open','Материалы','gold'],calc:['calculator','Калькулятор','orange'],education:['graduation-cap','ФИПИ · ОГЭ','mint'],
 school:['school','РЭШ','sky'],pdf:['file-text','Последний PDF','red'],timer:['timer','Таймер','mint'],mixer:['sliders-vertical','Микшер','pink'],
 note:['notebook-pen','Заметка на ПК','gold'],overview:['panels-top-left','Все окна','blue'],maximize:['maximize','Развернуть','blue'],
 leftWin:['panel-left','Окно влево','sky'],rightWin:['panel-right','Окно вправо','sky']
}
const defaults=['explorer','browser','projects','shot','downloads','mixer','timer','screen']

let page=0,conf={},state={},alive=false,connected=false,ws,retry,toastTimeout,lastSeen=0,session=0
let panel='',wanted=[],recentAudio=0,queuedVolume=null,sending=false,freezeTimer=0
let finish=0,paused=0,hadTimer=false,mode=25,confirmFn,uploadBusy=false
const busy=new Set()
const get=(k,d)=>{try{return JSON.parse(localStorage.getItem('idp.'+k))??d}catch{return d}}
const save=(k,v)=>{try{localStorage.setItem('idp.'+k,JSON.stringify(v))}catch{toast('Браузер не сохранил настройки')}}
let favorites=get('favorites',defaults)
let routines=get('routines',[
 {name:'Программирование',steps:['code','terminal','projects']},
 {name:'Учёба',steps:['study','education','pomo']},
 {name:'Игровой вечер',steps:['steam','discord']}
])
const brand='<svg viewBox="0 0 42 36"><rect x="2" y="3" width="38" height="27" rx="7" stroke="currentColor" stroke-width="3" fill="none"/><path d="M15 24h12" stroke="currentColor" stroke-width="3"/></svg><div>IPAD<small>DESKTOP</small></div>'
all('.brand').forEach(b=>b.innerHTML=brand)

$('nav').innerHTML=[0,8,9,1,2,3,4,5,6,7].map(i=>{const [ico,text]=pages[i];return label(ico,'data-page="'+i+'" aria-label="'+text+'" title="'+text+'"',text)}).join('')
$('#settings').innerHTML=svg('settings')+'<span>Настройки</span>'
$('#lock').innerHTML=svg('lock')
$('#find').innerHTML=svg('search')
$('#close').innerHTML=svg('x')
function toast(msg){
 set('#toast',msg);$('#toast').hidden=false
 clearTimeout(toastTimeout);toastTimeout=setTimeout(()=>$('#toast').hidden=true,3600)
}
function show(name,title,body){
 panel=name;$('#sheet').dataset.kind=name;set('#sheetTitle',title);$('#inside').innerHTML=body
 if(!$('#sheet').open)$('#sheet').showModal()
 $('#inside').scrollTop=0
}
function closeSheet(){panel='';$('#sheet').close()}
$('#close').onclick=closeSheet
$('#sheet').oncancel=()=>{panel=''}
$('#sheet').onclick=e=>{if(e.target===$('#sheet')){const box=e.target.getBoundingClientRect();if(e.clientX<box.left||e.clientX>box.right||e.clientY<box.top||e.clientY>box.bottom)closeSheet()}}
function ask(title,desc,fn,action='Подтвердить',danger=false){
 confirmFn=fn
 show('ask',title,'<p>'+esc(desc)+'</p><div class="actions"><button data-do="cancel">Отмена</button><button class="primary '+(danger?'red':'')+'" data-do="confirm">'+esc(action)+'</button></div>')
}
function disconnect(){
 window.panelAI?.reset()
 alive=false;session++;clearTimeout(retry);ws?.close();ws=null;connected=false;state={};finish=paused=0;hadTimer=false
 setNav(false);closeSheet();$('main').hidden=true;$('#view').replaceChildren();$('#gate').hidden=false
}
async function api(path,data,file=false){
 const args=data===undefined?{}:{method:file?'PUT':'POST',headers:{'X-Panel':'1'},body:file?data:JSON.stringify(data)}
 const seq=session
 const limited=['/login','/config','/deck','/snapshot'].includes(path)
 const controller=new AbortController()
 const timeout=limited?setTimeout(()=>controller.abort(),7000):null
 try{
  const r=await fetch(path,{...args,signal:controller.signal,cache:'no-store',credentials:'same-origin'})
  if(r.status===401){if(seq===session)disconnect();throw Error('Введите код с ПК')}
  if(!r.ok){let msg=await r.json().catch(()=>({}));throw Error(msg.detail||'Ошибка '+r.status)}
  return await r.json()
 }catch(e){
  if(controller.signal.aborted)throw Error('ПК долго не отвечает. Обновите страницу.')
  throw e
 }finally{clearTimeout(timeout)}
}
function status(up){
 connected=up
 $('#status').classList.toggle('ok',up)
 const needsRestart=up&&state.build?.restartNeeded
 $('#status').classList.toggle('restart-needed',!!needsRestart)
 set('#status',needsRestart?'Нужен перезапуск':up?'ПК подключён':'Нет связи')
}
function receive(s){
 const redraw=page===5&&state.obs!==s.obs
 if(Date.now()<recentAudio&&state.audio)s.audio=state.audio
 if(Date.now()<freezeTimer)for(const k of ['duration','timer','paused'])s[k]=state[k]
 if(!s.sample&&!s.clock)return
 state=s;lastSeen=Date.now();status(true)
 syncTimer(s)
 if(redraw)draw(page);else refresh()
}
function connect(){
 if(!alive)return
 const seq=session
 clearTimeout(retry)
 let current
 async function fallback(){
  if(seq!==session||!alive)return
  try{let s=await api('/snapshot');if(seq===session)receive(s)}
  catch{if(alive)status(false)}
  if(seq===session&&alive)retry=setTimeout(connect,2300)
 }
 try{current=new WebSocket('wss://'+location.host+'/live')}catch{return fallback()}
 ws=current
 current.onmessage=e=>{if(current===ws&&seq===session)receive(JSON.parse(e.data))}
 current.onclose=()=>{if(current===ws)fallback()}
}
async function boot(afterLogin=false){
 try{
  conf=await api('/config')
  conf.games.forEach((name,j)=>dict['game'+j]=['gamepad-2',name,['blue','orange','mint','pink'][j%4]])
  pages[5][2]='steam discord obs recordings record stopRecord '+conf.games.map((_,i)=>'game'+i).join(' ')
  if(!Array.isArray(favorites)||favorites.length!==8)favorites=defaults.slice()
  routines=Array.isArray(routines)?routines.filter(r=>Array.isArray(r?.steps)):[]
  routines=routines.filter(r=>r.steps.length)
  session++;alive=true
  $('#gate').hidden=true;$('#loginError').textContent='';$('main').hidden=false;$('#toast').hidden=true
  draw(0);connect();window.panelAI?.init()
  const seq=session
  loadDeck(seq).then(()=>{
   if(!alive||session!==seq)return
   favorites=visibleFavorites()
   for(const r of routines)r.steps=r.steps.filter(k=>available(k)||k==='pomo')
   routines=routines.filter(r=>r.steps.length)
   if([0,2,6,7,8].includes(page))draw(page)
  }).catch(()=>{if(alive&&session===seq)toast('Список приложений недоступен. Обновите страницу, чтобы повторить.')})
  api('/snapshot').then(first=>{
   if(session===seq&&alive&&first.sample&&!state.sample)receive(first)
  }).catch(()=>{})
 }catch(e){
  disconnect()
  set('#loginError',e.message==='Введите код с ПК'?(afterLogin?'Код принят, но браузер не сохранил сеанс. Проверьте настройки cookie.':''):e.message)
 }
}
$('#login').onsubmit=async e=>{
 e.preventDefault();const b=$('#login button');b.disabled=true
 b.textContent='Подключение…';set('#loginError','')
 try{await api('/login',{pin:$('#pin').value});$('#pin').value='';await boot(true)}
 catch(e){set('#loginError',e.message)}finally{b.disabled=false;b.textContent='Подключить'}
}
function glyph(k){
 const [id,,tone]=dict[k]
 if(k==='chatgpt')return '<i class="glyph mint">'+knot+'</i>'
 const custom={
 code:'<svg class="vscode" viewBox="0 0 32 32"><path fill="#339ee7" d="M23 1 30 4v24l-7 3L2 10v-2l4-2 17 14z"/><path fill="#67c8ff" d="M23 1 2 22v2l4 2 17-14v19l7-3V4z"/></svg>',
 claude:'<svg viewBox="0 0 32 32">'+Array.from({length:12},(_,i)=>'<path d="M16 16V2" stroke-width="3" transform="rotate('+i*30+' 16 16)"/>').join('')+'</svg>',
 steam:'<svg viewBox="0 0 32 32"><circle cx="16" cy="16" r="15" fill="currentColor" stroke="none"/><g stroke="#132a4b" stroke-width="2.5"><circle cx="21" cy="11" r="5"/><circle cx="11" cy="22" r="3.6"/><path d="M2 18 11 22m3-2 6-4m-8 3 4-8"/></g></svg>',
 discord:'<svg viewBox="0 0 32 32"><path fill="currentColor" stroke="none" d="M4 7Q8 4 12 4L13 6Q16 5 19 6L20 4Q24 4 28 7Q32 15 31 24L24 28 21 24 24 22Q16 26 8 22L11 24 8 28 1 24Q0 16 4 7Z"/><g fill="#282445" stroke="none"><ellipse cx="11" cy="16" rx="2.7" ry="3.6"/><ellipse cx="21" cy="16" rx="2.7" ry="3.6"/></g></svg>',
 projects:'<svg viewBox="0 0 32 32" stroke="none" class="folderArt"><path fill="#eba33f" d="M2 7q0-3 3-3h8l3 3h11q3 0 3 3v15H2Z"/><rect x="4" y="9" width="24" height="13" rx="2" fill="#fff1b8"/><rect x="1" y="11" width="30" height="17" rx="3" fill="currentColor"/></svg>'
 }
 return '<i class="glyph '+(tone||'violet')+'">'+(custom[k]||svg(id))+'</i>'
}
function available(k){return !!dict[k]&&!conf.disabled?.includes(k)&&(!['record','stopRecord'].includes(k)||state.obs)&&(k!=='pdf'||conf.pdf)}
function tile(k){
 return '<button class="tile panel" data-key="'+k+'" '+(available(k)?'':'disabled')+'>'+glyph(k)+'<span>'+esc(dict[k][1])+'</span><i class="live"></i></button>'
}
const grid=keys=>'<div class="grid">'+keys.map(tile).join('')+'</div>'
function graph(k){
 return '<button class="metric panel '+k+'" data-do="stats"><div class="line">'+svg({cpu:'cpu',gpu:'circuit-board',ram:'memory-stick'}[k])+k.toUpperCase()+'<small></small></div><b>—</b><svg class="plot" aria-hidden="true" viewBox="0 0 280 52" preserveAspectRatio="none"><defs><linearGradient id="fade-'+k+'" x1="0" y1="0" x2="0" y2="1"><stop stop-color="currentColor" stop-opacity=".32"/><stop offset="1" stop-color="currentColor" stop-opacity=".025"/></linearGradient></defs><path class="fill" fill="url(#fade-'+k+')"/><path class="stroke"/></svg></button>'
}
function range(volume,name=''){
 return '<input type="range" data-app="'+esc(name)+'" aria-label="Громкость '+esc(name||'Windows')+'" min="0" max="100" value="'+volume+'" style="--level:'+volume+'%">'
}
function player(){
 return '<div class="player panel"><div class="line track"><div class="cover"><i></i></div><div class="song"><strong id="song">Медиаплеер</strong><small id="artist">Звук Windows</small></div><button class="icon" aria-label="Открыть микшер" data-do="mixer">'+svg('sliders-vertical')+'</button></div>'+
 '<div class="controls">'+[['prev','skip-back','Предыдущий'],['play','play','Пуск / пауза'],['next','skip-forward','Следующий']].map(([k,i,n])=>'<button class="icon" data-key="'+k+'" aria-label="'+n+'">'+svg(i)+'</button>').join('')+'</div>'+
 '<div class="line volume"><button class="icon" data-key="mute" aria-label="Переключить звук">'+svg('volume-2')+'</button>'+range(0)+'<small>—</small></div></div>'
}
// Preserve saved shortcuts while the optional catalog is still loading.
function visibleFavorites(){
 const visible=favorites.map(k=>Object.hasOwn(dict,k)&&available(k)?k:null)
 for(let i=0;i<visible.length;i++)if(!visible[i])visible[i]=defaults.find(k=>!visible.includes(k))
 return visible
}
function home(){
 return '<div class="pair"><div class="panel land hero"><div id="today"></div><div id="clock">--:--</div><button data-do="stats" class="net">'+svg('arrow-down')+'<b id="down">—</b>'+svg('arrow-up')+'<b id="up">—</b> Мбит/с</button></div>'+player()+'</div>'+
 '<div class="meters">'+['cpu','gpu','ram'].map(graph).join('')+'</div>'+
 '<div class="line caption"><h2>Быстрый доступ</h2>'+label('pencil','data-do="edit"','Изменить')+'</div>'+grid(visibleFavorites())
}
function banner(id,title,text,act='',btn=''){
 return '<div class="banner panel line">'+svg(id)+'<div><strong>'+esc(title)+'</strong><small>'+esc(text)+'</small></div>'+(act?'<button class="soft" data-do="'+act+'">'+esc(btn)+'</button>':'')+'</div>'
}
function timerCard(){
 return '<div class="panel focus land"><div><small id="focusLabel">Фокус</small><strong id="remaining">25:00</strong><div class="presets">'+[5,15,25,45,60].map(v=>'<button data-min="'+v+'">'+v+'</button>').join('')+'</div></div><div class="focusbuttons"><button class="primary" data-do="start">Начать</button><button class="soft" data-key="reset">Сбросить</button></div></div>'
}
function files(){
 return '<div class="panel transfer"><div class="line"><h2>Обмен файлами</h2><button class="icon" aria-label="Обновить файлы" data-do="refresh">'+svg('refresh-cw')+'</button></div><label class="send">'+svg('upload')+'Отправить на ПК <small>до 512 МБ</small><input id="upload" hidden type="file" multiple></label><div id="progress"></div><div id="list"></div></div>'
}
const navToggle=$('#navToggle'), navShell=$('aside')
const compactNav=matchMedia('(max-width: 715px), (max-width: 950px) and (max-height: 500px)')
function setNav(open, focus=false){
 navToggle.setAttribute('aria-expanded',String(open))
 navShell.classList.toggle('sections-open',open)
 if(focus){
  const next=open?$('#sections button[aria-current=page]')||$('#sections button'):navToggle
  next?.focus()
 }
}
navToggle.onclick=()=>setNav(!navShell.classList.contains('sections-open'),true)
document.addEventListener('pointerdown',e=>{
 if(navShell.classList.contains('sections-open')&&!navShell.contains(e.target))setNav(false)
})
document.addEventListener('keydown',e=>{
 if(e.key==='Escape'&&navShell.classList.contains('sections-open'))setNav(false,true)
})
compactNav.addEventListener('change',()=>setNav(false))
function draw(i){
 if(navShell.classList.contains('sections-open'))setNav(false,navShell.contains(document.activeElement))
 navToggle.textContent='Разделы · '+pages[i][1]
 const previous=page
 page=i;set('#title',pages[i][1])
 all('nav button').forEach(b=>b.setAttribute('aria-current',i===Number(b.dataset.page)?'page':'false'))
 if(i===10)return window.panelAI.enter(previous)
 const view=$('#view')
 view.className=i?(i===3?'other system':'other'):'home'
 let lead='',after=''
 if(i===1)lead=banner('server','Локальный сервер','127.0.0.1:18766','scenes','Сценарии')
 if(i===2)lead=banner('sparkles','ИИ-инструменты','Проверка активных агентов…','details','Подробнее')

 if(i===4)after=files()
 if(i===5)lead=state.obs?banner('video','OBS подключён','Доступно управление записью'):banner('video','OBS WebSocket выключен','Запись появится после подключения','obsHelp','Как включить')
 if(i===5)after='<div class="panel mcFeature"><div class="line"><h2>Метки OBS</h2>'+
  label('circle-dot','data-do="obsMark" class="primary"','Момент!')+label('refresh-cw','data-do="obsMarks"','Обновить')+
  '</div><div id="obsMarks" aria-live="polite">Загрузка меток…</div></div>'
 if(i===6)lead=timerCard()
 view.innerHTML=i===0?home():i===7?scenes():i===8?library():i===9?remote():i===3?systemPage():lead+grid(pages[i][2].split(' ').filter(available))+after
 if(i===9&&remoteTab===0)bindPad()
 if(i===5)loadObsMarks()
 if(i===0)skinHome()
 if(i===4){list();$('#upload').onchange=upload}
 if(i===0)all('.volume input').forEach(bindVolume)
 $('#workspace').scrollTop=0
 if(!matchMedia('(prefers-reduced-motion:reduce)').matches)view.animate([{opacity:.3,transform:'translateY(5px)'},{opacity:1,transform:'none'}],{duration:200})
 refresh()
}

function trend(k,i){
 const m=$('.metric.'+k)
 if(!m)return
 const v=state[k]
 $('b',m).innerHTML=v==null?'—':Math.round(v)+'<span>%</span>'
 const temp=k==='gpu'?state.gtemp:state.ctemp
 $('small',m).textContent=k==='ram'?(state.used?state.used+' ГБ':''):(temp==null?(state.cores?state.cores+' потоков':''):temp+' °C')
 const data=(state.series||[]).map(s=>s[i]).filter(n=>n!=null)
 if(!data.length)return
 if(data.length===1)data.unshift(data[0])
 const hi=Math.max(...data),lo=Math.min(...data),spread=Math.max(hi-lo,12)
 let d='',start=0
 data.forEach((n,j)=>{
  let x=280*j/(data.length-1),y=26-38*(n-(lo+hi)/2)/spread
  if(!j){start=x;d='M'+x+' '+y}
  else if(document.body.dataset.plot==='steps')d+=' H'+x+' V'+y
  else d+=' L'+x+' '+y
 })
 $('.stroke',m).setAttribute('d',d)
 $('.fill',m).setAttribute('d',d+' V52 H'+start+' Z')
}
function timeText(){
 if(state.date){
  const date=new Date(state.date+'T12:00:00')
  let str=date.toLocaleDateString('ru-RU',{weekday:'long',day:'numeric',month:'long'})
  set('#today',str[0].toUpperCase()+str.slice(1))
 }
 set('#clock',state.clock||'--:--')
 for(const [i,k] of ['down','up'].entries()){
  const n=state.network?.[i];set('#'+k,n==null?'—':n.toFixed(n<10?1:0))
 }
}
function syncTimer(s){
 if(s.timer>0){
  hadTimer=true;mode=(s.duration||1500)/60;paused=s.paused?s.timer:0
  finish=s.paused?0:Date.now()+s.timer*1000
 }else{
  if(hadTimer&&finish&&Date.now()>=finish-1100)toast('Время вышло. Сделайте перерыв!')
  hadTimer=false;paused=finish=0
 }
 tick()
}
function tick(){
 const n=paused||Math.max(0,Math.ceil((finish-Date.now())/1000))
 $('#ticker').hidden=!n
 set('#ticker',(paused?'Ⅱ  ':'◷  ')+fmt(n))
 if(page===9)padTime()
 if(page===6){
  set('#focusLabel',paused?'Пауза':n?'Осталось':'Таймер · минуты')
  set('#remaining',fmt(n||mode*60))
  set('.focusbuttons .primary',paused?'Продолжить':n?'Пауза':'Начать')
  all('[data-min]').forEach(b=>{b.disabled=!!n;b.classList.toggle('active',Number(b.dataset.min)===mode)})
 }
}
function refresh(){
 window.panelAI?.readings()
 tick()
 if(page===9)padTime()
 if(!page){
  timeText();['cpu','gpu','ram'].forEach(trend)
  const t=state.track||{},a=state.audio||{}
  set('#song',t.title||'Медиаплеер')
  set('#artist',t.artist||a.device?.split(' (')[0]||'Звук Windows')
  $('.cover').classList.toggle('spinning',!!t.playing)
  $('.controls [data-key="play"]').innerHTML=svg(t.playing?'pause':'play')
  $('.volume button').innerHTML=svg(a.muted?'volume-x':'volume-2')
  $('.volume').classList.toggle('muted',!!a.muted)
 }
 if(Date.now()>recentAudio){
  for(let r of all('input[data-app=""]')){
   const n=state.audio?.volume
   r.disabled=n==null
   if(n!=null&&r!==dragging)paint(r,n)
  }
 }
 const run=state.processes||[]
 all('.tile').forEach(b=>{
  const k=b.dataset.key
  b.classList.toggle('running',run.includes(k==='obs'?'obs64':k)||(k==='server'&&state.site))
 })
 if(page===1)set('.banner small','127.0.0.1:18766  ·  '+(state.site?'Сервер работает':'Сервер остановлен'))
 if(page===2)set('.banner small',['codex','claude'].filter(available).map(k=>dict[k][1]+(run.includes(k)?' запущен':' не запущен')).join('  ·  ')||'Доступны приложения и веб-сервисы')
 if(page===3)set('.systemInfo small',(state.gpuName||'Графика')+'  ·  '+(state.memory||'—')+' ГБ RAM')
 if(panel==='stats')$('#inside').innerHTML=statBody()
}
function statBody(){
 const s=state,t=s.up||0
 const row=(key,value)=>'<div class="datum"><span>'+esc(key)+'</span><strong>'+esc(value)+'</strong></div>'
 const build=s.build
 return (window.panelAI?.stats()||'')+(build?row('Запущенная сборка',build.running)+
  row('Сборка на диске',build.onDisk)+(build.restartNeeded?'<p class="mcWarn">Файлы изменились после запуска. Перезапустите iPad Desktop.</p>':''):'')+row('Время работы',Math.floor(t/86400)+' д '+Math.floor(t/3600)%24+' ч '+Math.floor(t/60)%60+' мин')+
 row('Процессор',s.processor||'—')+row('Видеокарта',s.gpuName||'—')+
 row('Видеопамять',s.vtotal?s.vused+' / '+s.vtotal+' МБ':'—')+row('Память',s.memory?s.used+' / '+s.memory+' ГБ':'—')+
 (s.disks||[]).map(d=>'<div class="disk '+(d.used>90?'warn':'')+'">'+row('Диск '+d.name,'Свободно '+d.free+' из '+d.total+' ГБ')+'<div><i style="width:'+d.used+'%"></i></div></div>').join('')+
 '<p>Графики показывают последние 45 замеров. Масштаб по вертикали подстраивается под нагрузку каждого компонента.</p>'
}
async function send(key,value='',extra={}){
 if(!connected)throw Error('Подождите подключения к ПК')
 if(key==='lock'||extra.confirm)padUntil=0
 const result=await api('/action',{key,value,...extra})
 if(result.audio){state.audio=result.audio;recentAudio=0;refresh()}
 if(result.timer!=null){
  freezeTimer=Date.now()+1200
  if(key==='reset')hadTimer=false
  Object.assign(state,result);syncTimer(result)
 }
 return result
}
async function act(k,value=''){
 if(busy.has(k))return
 if(k==='timer'){draw(6);return}
 
 if(k==='padView'){draw(9);return}
 if(k==='library'){draw(8);return}
 if(k==='mixer')return mixer()
 if(['note','clip'].includes(k))return writeText(k)
 if(k==='processes')return details()
 if(['lock','screen'].includes(k))return ask(dict[k][1],k==='lock'?'Для разблокировки потребуется войти в Windows на ПК.':'Экран погаснет. Разбудите его мышью или клавиатурой.',()=>runAction(k))
 if(['restart','shutdown'].includes(k))return ask(dict[k][1]+' ПК','Сохраните документы. Следующее подтверждение появится на компьютере.',async()=>{
  const {challenge}=await send(k)
  toast('Подтвердите действие на ПК')
  await runAction(k,'',{confirm:challenge})
 },'Продолжить',true)
 await runAction(k,value)
}
async function runAction(k,value='',extra={}){
 if(busy.has(k))throw Error('Команда уже выполняется; повтор не запущен')
 busy.add(k)
 all('[data-key="'+k+'"]').forEach(b=>b.classList.add('busy'))
 try{
  const r=await send(k,value,extra)
  if(r.message==='Уже выполняется')throw Error('Команда уже выполняется; повтор не запущен')
  if(!['play','prev','next','mute','louder','quieter'].includes(k))toast(r.message==='Готово'?(dict[k]?.[1]||'Действие')+' · готово':r.message)
  return r
 }finally{
  busy.delete(k);all('[data-key="'+k+'"]').forEach(b=>b.classList.remove('busy'))
 }
}
async function details(){
 const r=await send('processes')
 show('details','Процессы и службы',r.message.split(', ').map(n=>{
  const a=n.split(' ')
  return '<div class="datum">'+esc(a[0])+'<span class="'+(!a[1]||a[1]==='running'?'green':'')+'">'+(a[1]==='stopped'?'Остановлено':!a[1]||a[1]==='running'?'Работает':esc(a[1]))+'</span></div>'
 }).join(''))
}
let dragging=null
function paint(r,n){
 r.value=n;r.style.setProperty('--level',n+'%');r.nextElementSibling.textContent=n+'%'
}
function bindVolume(r){
 paint(r,r.value)
 function at(x){
  const box=r.getBoundingClientRect()
  paint(r,Math.round(100*Math.min(1,Math.max(0,(x-box.left-8)/(box.width-16)))))
  recentAudio=Date.now()+2800
 }
 r.onpointerdown=e=>{
  if(!e.isPrimary||r.disabled)return
  e.preventDefault()
  dragging=r
  r.setPointerCapture?.(e.pointerId)
  at(e.clientX)
 }
 r.onpointermove=e=>{if(dragging===r&&e.isPrimary)at(e.clientX)}
 r.onpointerup=e=>{
  if(dragging!==r||!e.isPrimary)return
  e.preventDefault()
  at(e.clientX)
  r.onchange()
 }
 r.onpointercancel=()=>{dragging=null;recentAudio=0}
 r.oninput=()=>{paint(r,r.value);recentAudio=Date.now()+2800}
 r.onchange=async()=>{
  dragging=null
  const app=r.dataset.app
  if(app){
   try{await send('appVolume',app+':'+r.value)}catch(e){closeSheet();toast(e.message)}
  }else{
   queuedVolume=r.value
   if(sending)return
   sending=true
   try{
    while(queuedVolume!==null){
     const val=queuedVolume;queuedVolume=null
     await send('volume',val)
    }
   }catch(e){toast(e.message)}finally{sending=false;recentAudio=Date.now()+1800}
  }
 }
}
async function mixer(){
 const data=await api('/mixer')
 const item=(name,level,app='')=>'<div class="channel"><strong>'+esc(name)+'</strong><div class="line">'+range(level,app)+'<small></small></div></div>'
 show('mixer','Микшер Windows',item(data.master.device,data.master.volume)+
 (data.apps.length?data.apps.map(([n,v])=>item(n,v,n)).join(''):'<p>Запустите приложение со звуком на ПК.</p>')+label('refresh-cw','data-do="mixer" class="soft"','Обновить список'))
 all('#inside input').forEach(bindVolume)
}
function writeText(k){
 const note=k==='note'
 show(k,dict[k][1],'<p>'+(note?'Текст сохранится отдельным файлом .txt в Inbox на ПК.':'Текст заменит содержимое буфера Windows.')+'</p><textarea id="text" rows="6" maxlength="16000" placeholder="Введите или вставьте текст"></textarea><button class="primary wide" data-do="write">'+(note?'Сохранить':'Скопировать')+'</button><p id="formError"></p>')
 $('#text').focus()
}
async function write(){
 const text=$('#text').value
 if(!text.trim())return set('#formError','Введите текст')
 try{
  if(panel==='clip')await send('clip',text)
  else await api('/files/send?name=Note-'+Date.now()+'.txt',new Blob([text],{type:'text/plain'}),true)
  const note=panel==='note'
  closeSheet();toast(note?'Заметка сохранена в Inbox':'Текст скопирован на ПК')
 }catch(e){set('#formError',e.message)}
}
async function list(){
 try{
  const rows=await api('/files/list')
  if(page!==4)return
  $('#list').innerHTML=rows.length?rows.map(([n,v])=>'<a class="line" download href="/files/get?name='+encodeURIComponent(n)+'">'+svg('download')+'<span>'+esc(n)+'</span><small>'+(v/1048576).toFixed(2)+' МБ</small></a>').join(''):'<p>Для скачивания на iPad положите файл в Outbox на ПК.</p>'
 }catch(e){toast(e.message)}
}
async function upload(e){
 const input=e.target
 if(uploadBusy||!input.files.length)return
 uploadBusy=true;input.disabled=true
 try{
  const files=Array.from(input.files)
  for(const [i,f] of files.entries()){
   set('#progress',(i+1)+' из '+files.length+' · '+f.name)
   if(f.size>512*1024**2)throw Error('Файл больше 512 МБ')
   await api('/files/send?name='+encodeURIComponent(f.name),f,true)
  }
  toast('Отправлено в Inbox · '+files.length)
 }catch(e){toast(e.message)}
 finally{set('#progress','');uploadBusy=false;input.value='';input.disabled=false}
}

const allowedSteps=['code','terminal','projects','github','vercel','browser','server','localhost','steam','discord','obs','recordings','study','calc','education','school','pomo']
const stepName=k=>k==='pomo'?'Фокус 25 мин':dict[k]?.[1]||''
function scenes(){
 return '<div class="routines">'+assistantScenarioCards()+routines.map((r,i)=>'<div class="routine panel">'+
 '<div class="line">'+svg(['code-xml','book-open','gamepad-2','layers-3'][i%4])+'<h2>'+esc(r.name)+'</h2><button class="icon" aria-label="Изменить сценарий" data-mod="'+i+'">'+svg('pencil')+'</button></div>'+
 '<div class="steps">'+r.steps.map(k=>'<span>'+esc(stepName(k))+'</span>').join(svg('chevron-right'))+'</div>'+
 label('play','class="soft" data-run="'+i+'"','Запустить')+'</div>').join('')+
 (routines.length<8?label('plus','class="new panel" data-mod="'+routines.length+'"','Новый сценарий'):'')+'</div>'
}
// Chat drafts are separate from legacy scenarios. Only three fixed step types
// are accepted here, including when restored from browser storage.
const draftTimes=[5,15,25,45,60]
let editingDraft=null,draftIndex=-1,markSaving=false
function safeScenario(raw){
 if(typeof raw?.name!=='string'||!raw.name.trim()||raw.name.trim().length>32||
    !Array.isArray(raw.steps)||!raw.steps.length||raw.steps.length>3)return null
 const steps=[]
 for(const s of raw.steps){
  if(steps.some(x=>x.kind===s?.kind))return null
  if(!(s?.kind==='study'&&s.value===null||s?.kind==='timer'&&draftTimes.includes(s.value)||
       s?.kind==='volume'&&Number.isInteger(s.value)&&s.value>=0&&s.value<=100))return null
  steps.push({kind:s.kind,value:s.value})
 }
 return {name:raw.name.trim(),steps}
}
function storedScenarios(){
 const items=get('aiRoutines',[])
 return Array.isArray(items)?items.map(safeScenario).filter(Boolean).slice(0,8):[]
}
function draftStep(s){
 return s.kind==='study'?'Раздел «Учёба»':s.kind==='timer'?'Таймер · '+s.value+' мин':'Громкость · '+s.value+'%'
}
function assistantScenarioCards(){
 return storedScenarios().map((r,i)=>'<div class="routine panel"><div class="line">'+svg('sparkles')+
  '<h2>'+esc(r.name)+'</h2>'+label('pencil','data-aimod="'+i+'" aria-label="Изменить кнопку"','Изменить')+'</div>'+
  '<div class="steps">'+r.steps.map(s=>'<span>'+esc(draftStep(s))+'</span>').join(svg('chevron-right'))+'</div>'+
  label('play','class="soft" data-airun="'+i+'"','Запустить')+'</div>').join('')
}
function editAssistantScenario(raw,i=-1){
 const clean=safeScenario(raw)
 if(!clean)throw Error('Черновик недоступен')
 editingDraft=clean;draftIndex=i
 drawDraft()
}
function drawDraft(){
 show('aiScene','Черновик кнопки',
 '<label>Название<input id="draftName" maxlength="32" value="'+esc(editingDraft.name)+'"></label>'+
 '<p>Проверьте шаги. Сохранение ничего не запускает.</p><div id="mcDraftSteps"></div>'+
 '<div class="actions">'+(draftIndex>=0?'<button data-do="deleteAiScene">Удалить</button>':'')+
 '<button data-do="cancel">Отмена</button><button class="primary" data-do="saveAiScene">Сохранить</button></div>')
 draftControls()
}
function draftControls(){
 const box=$('#mcDraftSteps')
 if(!box||!editingDraft)return
 box.innerHTML=editingDraft.steps.map((s,i)=>{
  const input=s.kind==='volume'?'<input aria-label="Громкость, проценты" data-draftvalue="'+i+'" type="number" min="0" max="100" value="'+s.value+'">':
    s.kind==='timer'?'<select aria-label="Длительность таймера" data-draftvalue="'+i+'">'+
     draftTimes.map(n=>'<option value="'+n+'" '+(n===s.value?'selected':'')+'>'+n+' мин</option>').join('')+'</select>':''
  return '<div class="mcDraftStep"><span>'+esc(draftStep(s))+'</span>'+input+
   '<button data-draftmove="'+i+'" '+(i===0?'disabled':'')+' aria-label="Выше">↑</button>'+
   '<button data-draftremove="'+i+'" aria-label="Убрать шаг">×</button></div>'
 }).join('')||'<p>В кнопке должен быть хотя бы один шаг.</p>'
}
function readDraft(){
 editingDraft.name=$('#draftName').value
 for(const node of all('[data-draftvalue]'))editingDraft.steps[+node.dataset.draftvalue].value=node.value===''?NaN:Number(node.value)
}
function saveAiScene(){
 readDraft()
 const clean=safeScenario(editingDraft),items=storedScenarios()
 if(!clean)throw Error('Укажите название и проверьте параметры шагов')
 if(draftIndex<0&&items.length>=8)throw Error('Уже есть 8 кнопок. Удалите одну перед сохранением.')
 if(draftIndex>=0)items[draftIndex]=clean;else items.push(clean)
 localStorage.setItem('idp.aiRoutines',JSON.stringify(items))
 closeSheet();draw(7);toast('Кнопка сохранена · ничего не запущено')
}
function deleteAiScene(){
 const i=draftIndex
 return ask('Удалить кнопку?',editingDraft.name,()=>{
  const items=storedScenarios();items.splice(i,1)
  localStorage.setItem('idp.aiRoutines',JSON.stringify(items));draw(7)
 },'Удалить',true)
}
function runAssistantScenario(i){
 if(executing)return
 const scene=storedScenarios()[i]
 if(!scene)throw Error('Кнопка недоступна')
 return ask('Запустить «'+scene.name+'»?',scene.steps.map(draftStep).join(' → ')+
   (hadTimer&&scene.steps.some(s=>s.kind==='timer')?' · Текущий таймер заменится.':''),async()=>{
  if(executing)return
  executing=true
  let count=0
  try{
   for(const step of scene.steps){
    if(step.kind==='study')draw(6)
    else {
     const result=await send(step.kind==='timer'?'pomo':'volume',String(step.value))
     if(!result?.message)throw Error('Панель не подтвердила действие')
    }
    count++
   }
   toast(scene.name+' · выполнено '+count+' из '+scene.steps.length)
  }catch(e){toast('Выполнено '+count+' из '+scene.steps.length+' · '+e.message)}
  finally{executing=false}
 },'Запустить',true)
}
function obsTime(seconds){
 const s=Number(seconds)
 if(!Number.isInteger(s)||s<0)return '—'
 return (s>=3600?pad(Math.floor(s/3600))+':':'')+pad(Math.floor(s/60)%60)+':'+pad(s%60)
}
async function loadObsMarks(){
 const node=$('#obsMarks')
 if(!node)return
 try{
  const {marks}=await api('/obs/marks')
  if(!node.isConnected)return
  node.innerHTML=marks.length?marks.slice().reverse().map(m=>'<div class="datum"><strong>'+esc(obsTime(m.seconds))+
   '</strong><span>'+esc(new Date(m.created*1000).toLocaleString('ru-RU'))+'</span></div>').join(''):'<p>Меток пока нет.</p>'
 }catch(e){if(node.isConnected)node.textContent=e.message}
}
async function markObs(){
 if(markSaving)return
 markSaving=true
 const button=$('[data-do="obsMark"]')
 if(button)button.disabled=true
 try{
  const {mark}=await api('/obs/marks',{})
  toast('Метка записи · '+obsTime(mark.seconds))
  await loadObsMarks()
 }finally{markSaving=false;if(button)button.disabled=false}
}

let editId=0
function editScene(i){
 editId=i
 const r=routines[i]||{name:'',steps:[]}
 wanted=r.steps.slice()
 show('sceneEdit','Настройка сценария','<input id="name" maxlength="32" placeholder="Название" value="'+esc(r.name)+'"><p>Выберите до 5 действий в порядке запуска.</p><div id="choices"></div><div class="actions">'+(routines[i]?'<button data-do="remove">Удалить</button>':'')+'<button data-do="saveScene" class="primary">Сохранить</button></div>')
 choices()
}
function choices(){
 const editing=panel==='sceneEdit',limit=editing?5:8
 const keys=editing?[...allowedSteps,...launchKeys()].filter(k=>available(k)||k==='pomo'):Object.keys(dict).filter(k=>available(k)&&!['shutdown','restart','record','stopRecord','pdf'].includes(k))
 $('#choices').innerHTML=keys.map(k=>{
  const n=wanted.indexOf(k)
  return '<button class="'+(n>=0?'active':'')+'" data-pick="'+k+'" '+(wanted.length===limit&&n<0?'disabled':'')+'>'+svg(k==='pomo'?'timer':dict[k][0])+'<span>'+esc(stepName(k))+'</span><b>'+(n>=0?n+1:'')+'</b></button>'
 }).join('')
 const b=$('#inside .primary')
 b.disabled=editing?!wanted.length:wanted.length!==limit
 if(!editing)b.textContent='Сохранить · '+wanted.length+' / 8'
}
function editFavorites(){
 wanted=visibleFavorites()
 show('fav','Быстрый доступ','<p>Снимите выбор, затем добавьте новую кнопку. Цифры задают порядок на главной.</p><div id="choices"></div><div class="actions"><button data-do="default">По умолчанию</button><button class="primary" data-do="saveFav">Сохранить</button></div>')
 choices()
}
let executing=false
async function runScene(i){
 if(executing)return
 const scene=routines[i]
 if(!scene?.steps.length||scene.steps.length>5||scene.steps.some(k=>!allowedSteps.includes(k)&&!launchKeys().includes(k)))throw Error('Проверьте действия сценария')
 const run=async()=>{
  executing=true
  let count=0
  try{
   for(const k of scene.steps){
    toast(stepName(k)+' · '+(count+1)+' из '+scene.steps.length)
    await send(k);count++
    await new Promise(resolve=>setTimeout(resolve,400))
   }
   toast(scene.name+' · выполнено')
  }catch(e){toast('Выполнено '+count+' из '+scene.steps.length+' · '+e.message)}
  finally{executing=false}
 }
 if(hadTimer&&scene.steps.includes('pomo'))ask('Перезапустить таймер?','В сценарии есть новый таймер на 25 минут.',run)
 else await run()
}
function settings(){
 show('settings','Настройки',label('palette','class="soft wide" data-do="themes"','Темы · '+skinList[skinKey][0])+
 '<div class="options">'+(window.panelAI?.settings()||'')+label('layout-grid','data-do="edit"','Быстрый доступ')+label('activity','data-do="stats"','Сведения о ПК')+label('layers-3','data-do="scenes"','Сценарии')+label('log-out','data-do="exit"','Выйти из панели')+'</div><p>ipad desktop &nbsp; / &nbsp; 1.3.0-beta.1 · Темы и раскладка хранятся в этом браузере.</p>')
}
function search(){
 show('search','Найти команду','<input id="query" placeholder="Например, скриншот" type="search"><div class="results"></div>')
 const q=$('#query')
 q.oninput=()=>{
  const term=q.value.toLowerCase().trim()
  $('.results').innerHTML=Object.entries(dict).filter(([k,[,name]])=>available(k)&&(k+' '+name).toLowerCase().includes(term)).map(([k,[,name]])=>'<button data-key="'+k+'">'+glyph(k)+esc(name)+'</button>').join('')||'<p>Такой команды нет</p>'
 }
 q.oninput();q.focus()
}
const ops={
 obsMark:markObs,obsMarks:loadObsMarks,saveAiScene,deleteAiScene,
 cancel:closeSheet,confirm:()=>{const fn=confirmFn;closeSheet();return fn()},
 stats:()=>show('stats','Сведения о ПК',statBody()),mixer,edit:editFavorites,details,refresh:list,write,
 scenes:()=>{closeSheet();draw(7)},
 obsHelp:()=>show('obs','Запись в OBS','<p>На ПК откройте OBS Studio → Сервис → Настройки сервера WebSocket. Включите сервер и аутентификацию с паролем. Пароль в браузере вводить не нужно.</p><p>Панель обращается к OBS через 127.0.0.1. Оставьте внешние подключения к порту OBS закрытыми. Кнопки появятся после подключения.</p>'),
 start:()=>act(hadTimer?'pause':'pomo',String(mode)),
 default:()=>{wanted=defaults.slice();choices()},
 saveFav:()=>{favorites=wanted.slice();save('favorites',favorites);closeSheet();draw(0)},
 saveScene:()=>{
  const name=$('#name').value.trim()
  if(!name){$('#name').focus();return}
  routines[editId]={name,steps:wanted.slice()};save('routines',routines);closeSheet();draw(7)
 },
 remove:()=>ask('Удалить сценарий?',routines[editId].name,()=>{routines.splice(editId,1);save('routines',routines);draw(7)},'Удалить',true),
 exit:()=>ask('Выйти из панели?','Для нового входа понадобится код с ПК.',async()=>{await api('/logout',{});disconnect()},'Выйти')
}
$('#find').onclick=search
$('#lock').onclick=()=>act('lock')
$('#settings').onclick=settings
$('#ticker').onclick=()=>draw(6)
$('#status').onclick=ops.stats
document.addEventListener('click',async e=>{
 const b=e.target.closest('button')
 if(!b||b.disabled)return
 const d=b.dataset
 try{
  if(await studioClick(b,d))return
  if(d.page!==undefined)draw(+d.page)
  if(d.key){if(panel==='search')closeSheet();await act(d.key)}
  if(d.do)await ops[d.do]()
  if(d.min){mode=+d.min;tick()}
  if(d.theme){setTheme(d.theme);closeSheet();draw(page)}
  if(d.mod!==undefined)editScene(+d.mod)
  if(d.run!==undefined)await runScene(+d.run)
  if(d.aimod!==undefined)editAssistantScenario(storedScenarios()[+d.aimod],+d.aimod)
  if(d.airun!==undefined)runAssistantScenario(+d.airun)
  if((d.draftremove!==undefined||d.draftmove!==undefined)&&editingDraft&&panel==='aiScene'){
   readDraft()
   if(d.draftremove!==undefined)editingDraft.steps.splice(+d.draftremove,1)
   else {
    const i=+d.draftmove
    if(i>0&&i<editingDraft.steps.length)[editingDraft.steps[i-1],editingDraft.steps[i]]=[editingDraft.steps[i],editingDraft.steps[i-1]]
   }
   draftControls()
  }
  if(d.pick){
   const k=d.pick
   if(wanted.includes(k))wanted=wanted.filter(x=>x!==k)
   else wanted.push(k)
   choices()
  }
 }catch(err){if(panel)closeSheet();toast(err.message)}
})
setInterval(()=>{
 if(!alive)return
 tick()
 if(lastSeen&&Date.now()-lastSeen>10000&&connected){status(false);ws?.close()}
},500)
document.addEventListener('visibilitychange',()=>{
 if(!document.hidden&&alive){
  ws?.close()
  api('/config').then(c=>{conf=c;if(page===6)draw(6)}).catch(()=>{})
 }
})

