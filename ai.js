'use strict';
window.panelAI=(()=>{
 const id=()=>Array.from(crypto.getRandomValues(new Uint8Array(16)),v=>v.toString(16).padStart(2,'0')).join('')
 const ico=(i,k,title)=>'<button class="aiIcon" data-ai="'+k+'" aria-label="'+esc(title)+'" title="'+esc(title)+'">'+svg(i)+'</button>'
 const btn=(key,text)=>'<button class="soft" data-ai="'+key+'">'+esc(text)+'</button>'
 let cfg=null,models=[],history={},thread=id(),mode=0,active=null,draft='',image=null,url='',tested=false
 let listReady=false,error='',lastAlert=0,audio=null,epoch=0
 const profile=()=>cfg.profiles[cfg.profile]
 const providers={deepseek:'DeepSeek',openrouter:'OpenRouter',groq:'Groq',custom:'Custom API'}
 const ready=()=>cfg?.enabled&&(cfg.source||cfg.provider==='custom')
 const current=()=>history[thread]||[]
 const promptStats='Почему компьютер может тормозить? Проверь нагрузку, температуры, память, диски и сеть. Отдели наблюдения от предположений.'
 pages[10]=['sparkles','Ассистент','']
 $('nav button').insertAdjacentHTML('afterend',label('bot','data-page="10" id="aiNav" aria-label="Ассистент"','Ассистент'))
 const nav=$('#aiNav')
 function detach(){
  if(url)URL.revokeObjectURL(url)
  url='';image=null
 }
 function reset(){
  ++epoch
  active?.controller.abort();active=null
  detach();cfg=null;tested=false;models=[];history={};thread=id();draft='';listReady=false;error=''
  nav.classList.remove('aiOn','aiBusy')
 }
 async function init(){
  const version=++epoch
  try{
   const data=await api('/ai/settings')
   if(version!==epoch||!alive)return
   cfg=data;nav.classList.toggle('aiOn',cfg.enabled)
   if(page===10)render()
  }catch(e){if(version===epoch&&page===10)set('#aiNotice',e.message)}
 }
 function badge(p){
  return '<span class="aiAvatar '+p.motion+'" style="--person:'+p.color+'">'+esc(p.avatar)+'</span>'
 }
 function prefs(){
  if(!cfg){init();return toast('Подождите загрузки настроек AI')}
  const options=[...new Set([cfg.model,...models,...(cfg.provider==='deepseek'?['deepseek-flash','deepseek-v4-pro']:cfg.provider==='openrouter'?['openrouter/free']:[])])]
  const source=cfg.source==='panel'?'защищён на ПК':cfg.source==='env'?'из окружения ПК':'нет ключа'
  const toggle=(key,on,text)=>'<button class="aiSwitch" role="switch" aria-checked="'+on+'" data-ai="'+key+'">'+text+'<span></span></button>'
  show('aiPrefs','Настройки AI','<div class="aiPrefs">'+toggle('enabled',cfg.enabled,'AI MODE · '+(cfg.enabled?'Enabled':'Disabled'))+
   '<label>Провайдер<select id="aiProvider">'+Object.entries(providers).map(([id,name])=>'<option value="'+id+'" '+(cfg.provider===id?'selected':'')+'>'+name+'</option>').join('')+'</select></label>'+
   (cfg.provider==='custom'?'<small>Адрес задаётся на ПК в «Адрес Custom API…». Для локального сервера ключ необязателен.</small>':cfg.provider==='openrouter'?'<small>openrouter/free выбирает бесплатную модель. Действуют лимиты сервиса.</small>':'')+
   '<p>Выбранный сервер получает ваши сообщения и запрошенные данные ПК. Запросы могут стоить денег. При выключенном AI панель работает локально.</p>'+
   '<label>Ключ API · '+source+'<input type="password" id="aiKey" autocomplete="off" placeholder="'+(cfg.source?'••••••••••••••••':'Введите API-ключ')+'" maxlength="256" spellcheck="false" autocapitalize="none"></label>'+
   '<div class="aiRow">'+btn('key','Сохранить ключ')+(cfg.source==='panel'?btn('erase','Удалить'):'')+'</div>'+
   '<label>Модель<select id="aiModel">'+options.map(k=>'<option>'+esc(k)+'</option>').join('')+'</select></label>'+
   '<div class="aiRow"><input id="aiManual" aria-label="ID модели" placeholder="ID модели вручную" autocapitalize="none" spellcheck="false">'+btn('manual','Применить')+'</div>'+
   toggle('tools',cfg.tools,'Доступ к инструментам ПК')+
   toggle('stream',cfg.stream,'Потоковый ответ')+
   (cfg.provider==='deepseek'?'<small>'+(cfg.vision?'Поддерживает снимки экрана':'Для снимков выберите deepseek-flash')+'</small>':toggle('vision',cfg.vision,'Модель принимает изображения'))+
   '<button class="primary wide" data-ai="test" '+(!ready()?'disabled':'')+'>Проверить подключение</button>'+
   '<div id="aiResult" role="status">'+(!cfg.enabled?'AI выключен':!cfg.source?'Добавьте ключ для начала работы':tested?'Соединение проверено':'Проверка обновит список моделей')+'</div>'+
   '<label>Контекст диалога<select id="aiDepth">'+[2,6,12].map(n=>'<option value="'+n+'" '+(cfg.context===n?'selected':'')+'>'+n+' пар сообщений</option>').join('')+'</select></label>'+
   toggle('alerts',cfg.alerts,'Подсказки о нагрузке')+toggle('sound',cfg.sound,'Звук ответа')+
   '<p>Подсказки локальные. История защищена на ПК. Ключ из настроек имеет приоритет над .env.</p></div>')
  $('#aiProvider').onchange=e=>update({provider:e.target.value})
  $('#aiModel').onchange=e=>update({model:e.target.value})
  $('#aiDepth').onchange=e=>update({context:+e.target.value})
 }
 async function update(obj,returnToPrefs=true){
  try{
   const seq=session
   const previous=cfg
   const data=await api('/ai/settings',obj.provider?obj:{...obj,scope:previous.scope})
   if(seq!==session)return
   active?.controller.abort();active=null;epoch++
   cfg=data;nav.classList.toggle('aiOn',cfg.enabled);nav.classList.remove('aiBusy')
   if('key' in obj||obj.deleteKey||!cfg.enabled||cfg.scope!==previous.scope){tested=false;models=[]}
   if(!cfg.enabled||cfg.scope!==previous.scope){detach();history={};thread=id();listReady=false;draft=''}
   if(!cfg.vision||!cfg.enabled)detach()
   for(const turns of Object.values(history))for(const turn of turns)delete turn.actions
   if(page===10)render()
   if(returnToPrefs&&panel==='aiPrefs')prefs()
  }catch(e){toast(e.message);set('#aiResult',e.message)}
 }
 function profiles(){
  show('aiProfiles','Стиль общения',Object.entries(cfg.profiles).map(([key,p])=>'<button class="aiPerson" data-ai="person" data-id="'+key+'">'+badge(p)+'<span>'+esc(p.name)+'<small>'+esc(p.style)+'</small></span>'+(cfg.profile===key?svg('check'):'')+'</button>').join(''))
 }
 function library(){
  show('aiHistory','Диалоги',btn('new','＋ Новый диалог')+
   (Object.entries(history).reverse().map(([key,turns])=>'<div class="aiRow aiHist"><button data-ai="pick" data-id="'+key+'">'+esc(turns[0].q.slice(0,66))+'</button><button class="aiIcon" data-ai="delete" data-id="'+key+'" aria-label="Удалить">'+svg('trash-2')+'</button></div>').join('')||'<p>Диалогов пока нет</p>'))
 }
 async function load(){
  if(!cfg?.enabled||listReady)return
  const v=epoch
  listReady=true
  try{
   const data=await api('/ai/history')
   if(epoch!==v)return
   history={...data,...history}
   if(page===10)render()
  }catch(e){if(epoch===v){listReady=false;toast(e.message)}}
 }
 function open(text=''){
  if(text)draft=text
  if($('#sheet').open)closeSheet()
  draw(10)
  if(text)$('#aiInput')?.focus()
 }
 function enter(previous){
  if(previous!==10)mode=previous
  const view=$('#view')
  view.className='aiView'
  $('#workspace').scrollTop=0
  render()
 }
 function chips(){
  const pct=k=>state[k]==null?'—':Math.round(state[k])+'%'
  for(const k of ['cpu','gpu','ram'])set('#ai-'+k,pct(k))
 }
 function readings(){
  chips()
  if(!cfg?.enabled||!cfg.alerts||Date.now()-lastAlert<180000)return
  const hit=[['ctemp',90,'CPU','°C'],['gtemp',85,'GPU','°C'],['ram',92,'RAM','%']].find(([k,v])=>state[k]>=v)
  if(hit){
   lastAlert=Date.now()
   toast(profile().avatar+' '+profile().alert+' · '+hit[2]+' '+state[hit[0]]+hit[3])
  }
 }
 function render(){
  if(page!==10||!alive)return
  const view=$('#view')
  if(!cfg){view.innerHTML='<p id="aiNotice">Загружаю настройки…</p>';return}
  const p=profile()
  if(!ready()){
   view.innerHTML='<div class="aiEmpty panel">'+badge(p)+'<h2>'+(cfg.enabled?'Подключи AI':'Ассистент выключен')+'</h2><p>'+(cfg.enabled?'Добавь свой API-ключ в настройках AI.':'Можно включить AI для анализа ПК и управления через чат. Обычные кнопки работают без AI.')+'</p><button class="primary" data-ai="prefs">Настроить AI</button></div>'
   return
  }
  const status=active?'Отвечает…':tested?'На связи':cfg.source?'Ключ задан':'Без ключа'
  view.innerHTML='<div class="aiHead"><button data-ai="profiles" class="aiWho">'+badge(p)+'<span>'+esc(p.name)+'<small>'+providers[cfg.provider]+' · '+status+'</small></span>'+svg('chevron-right')+'</button>'+
    ico('clock','history','Диалоги')+ico('plus','new','Новый диалог')+ico('settings','prefs','Настройки AI')+'</div>'+
   '<section id="aiFeed" role="log"></section><div class="aiCompose panel"><div id="aiAttach"></div><div class="aiRow">'+ico('image','image','Добавить изображение')+
   '<textarea id="aiInput" rows="1" maxlength="6000" placeholder="Спроси о ПК или дай команду…" aria-label="Сообщение"></textarea>'+
   '<button id="aiSend" data-ai="'+(active?'stop':'send')+'" aria-label="'+(active?'Остановить':'Отправить')+'">'+svg(active?'square':'arrow-up')+'</button></div></div>'
  const input=$('#aiInput')
  input.value=draft
  input.oninput=()=>{draft=input.value;input.style.height='auto';input.style.height=Math.min(120,input.scrollHeight)+'px'}
  input.onkeydown=e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing){e.preventDefault();if(!active)sendChat().catch(e=>toast(e.message))}}
  if(url)$('#aiAttach').innerHTML='<img src="'+url+'" alt="Снимок"><small>Будет отправлен с сообщением</small>'+ico('x','detach','Убрать')
  paint();chips();load()
 }
 function paint(){
  const el=$('#aiFeed')
  if(!el)return
  const p=profile(),turns=current()
  const welcome='<section class="aiHero"><div class="aiAura">'+badge(p)+'</div><h2>Чем помочь?</h2><p>'+(cfg.tools?'Могу проверить нагрузку или подготовить ПК к игре.':'Обычный чат · инструменты ПК выключены')+'</p>'+
   '<div class="aiMeters">'+['cpu','gpu','ram'].map(k=>'<button data-ai="analyze" data-id="'+k+'">'+k.toUpperCase()+' <b id="ai-'+k+'">—</b></button>').join('')+'</div></section>'+
   '<div class="aiSuggestions">'+[['activity','Почему тормозит ПК?'],['gamepad-2','Подготовь ПК к игре'],['folder','Открой проекты'],['volume-2','Громкость 30%']].map(([ic,v],i)=>label(ic,'data-ai="prompt" data-id="'+i+'"',v)).join('')+'</div>'
  el.classList.toggle('noTools',!cfg.tools)
  el.innerHTML=turns.length?turns.map((t,i)=>{
   const who=cfg.profiles[t.profile]||p
   return '<div class="aiQ">'+(t.image?'▧  ':'')+esc(t.q)+'</div><article class="aiReply">'+badge(who)+'<div class="aiBody"><b>'+esc(who.name)+'</b>'+
    '<div class="aiReads">'+esc((t.reads||[]).join(' · '))+'</div><div class="aiText">'+(t.live?esc(t.a):window.aiMarkdown(t.a))+'</div>'+
    (t.live?'<div class="aiDots"><i></i><i></i><i></i></div>':'')+
    (t.error?'<p class="aiWarn">'+esc(t.error)+'</p>':'')+
    (t.draft?label('layers-3','class="aiProposal" data-ai="editDraft" data-id="'+i+'"','Посмотреть черновик: '+t.draft.name):'')+
    (!t.live&&!t.draft&&!(t.actions||[]).length&&t.a?'<div class="aiReads">Ответ текстом · выполнение не подтверждено</div>':'')+
    (t.actions||[]).map((a,j)=>'<button class="aiProposal" data-ai="review" data-id="'+i+'-'+j+'" '+(a.used?'disabled':'')+'>'+svg('check')+esc(a.label)+(a.used?' · закрыто':' →')+'</button>'+
     (a.receipt?'<div class="aiReads" role="status">'+esc(a.receipt)+'</div>':'')).join('')+
    (t.live?'':'<div class="aiTools" data-turn="'+i+'">'+(t.a?ico('clipboard','copy','Копировать'):'')+ico('refresh-cw','retry','Повторить')+'</div>')+'</div></article>'
  }).join(''):welcome
  el.scrollTop=el.scrollHeight
 }
 function sound(){
  if(!audio||!cfg?.sound)return
  const o=audio.createOscillator(),g=audio.createGain(),t=audio.currentTime
  o.frequency.value=profile().tone;g.gain.setValueAtTime(.035,t);g.gain.exponentialRampToValueAtTime(.0001,t+.25)
  o.connect(g);g.connect(audio.destination);o.start();o.stop(t+.3)
 }
 function syncLive(t){
  const feed=$('#aiFeed'),last=feed?.lastElementChild
  if(!last||page!==10)return
  const follow=feed.scrollHeight-feed.scrollTop-feed.clientHeight<100
  $('.aiText',last).textContent=t.a
  $('.aiReads',last).textContent=t.reads.join(' · ')
  if(follow)feed.scrollTop=feed.scrollHeight
 }
 async function sendChat(){
  const query=draft.trim()
  if(active||!query||!ready())return
  if(cfg.sound&&window.AudioContext){audio??=new AudioContext();audio.resume().catch(()=>{})}
  const job={controller:new AbortController()}
  active=job
  const t={q:query,a:'',profile:cfg.profile,reads:[],actions:[],live:true,image:!!image}
  const file=image
  const previous=current()
  for(const turns of Object.values(history))for(const item of turns)delete item.actions
  delete history[thread]
  history[thread]=[...previous.slice(-29),t]
  draft='';detach();nav.classList.add('aiBusy');render()
  try{
   const payload={scope:cfg.scope,query,id:thread,nonce:id(),page:mode}
   if(file)payload.image=await new Promise((ok,no)=>{
    const reader=new FileReader();reader.onload=()=>ok(reader.result.split(',')[1]);reader.onerror=()=>no(Error('Ошибка чтения снимка'));reader.readAsDataURL(file)
   })
   const r=await fetch('/ai/chat',{method:'POST',headers:{'X-Panel':'1'},body:JSON.stringify(payload),signal:job.controller.signal,cache:'no-store'})
   if(r.status===401){disconnect();return}
   if(!r.ok)throw Error((await r.json()).detail||'Ошибка запроса')
   const reader=r.body.getReader(),decoder=new TextDecoder()
   let buffer='',done=false,scheduled=false
   for(;;){
    const part=await reader.read()
    if(part.done)break
    buffer+=decoder.decode(part.value,{stream:true})
    const rows=buffer.split('\n');buffer=rows.pop()
    for(const row of rows){
     if(!row)continue
     const {type,data}=JSON.parse(row)
     if(type==='text')t.a+=data
     if(type==='read'&&!t.reads.includes(data))t.reads.push(data)
     if(type==='proposal')t.actions.push(data)
     if(type==='draft')t.draft=data
     if(type==='error')throw Error(data)
     if(type==='done')done=true
    }
    if(!scheduled){scheduled=true;requestAnimationFrame(()=>{scheduled=false;if(active===job)syncLive(t)})}
   }
   if(!done)throw Error('Ответ остановлен.')
   if(active===job){tested=true;sound()}
  }catch(e){t.error=job.controller.signal.aborted?'Ответ остановлен.':e.message;t.actions=[];delete t.draft}
  finally{
   t.live=false
   if(active===job){
    active=null;nav.classList.remove('aiBusy')
    if(page===10)render();else if(alive)toast(t.error||'Ответ ассистента готов')
   }
  }
 }
 function attach(file){
  if(!file)return
  if(!['image/jpeg','image/png','image/webp'].includes(file.type)||file.size>4*1024*1024)return toast('Нужен JPEG, WebP или PNG до 4 МБ')
  detach();image=file;url=URL.createObjectURL(file);closeSheet()
  if(!draft)draft='Объясни, что видно на снимке.'
  render()
 }
 function images(){
  if(!cfg.vision)return show('aiImage','Анализ изображений','<p>Для этой модели поддержка изображений не подтверждена. Проверьте модель и настройки AI.</p>'+btn('prefs','Настройки AI'))
  show('aiImage','Прикрепить снимок','<p>Проверьте, что в кадре нет личных данных. Снимок отправится на выбранный сервер только после нажатия стрелки. В истории фото не хранится.</p><div class="aiRow">'+btn('screen','Снять экран ПК')+btn('file','Выбрать файл')+'</div><input type="file" hidden id="aiFile" accept="image/png,image/jpeg,image/webp">')
  $('#aiFile').onchange=e=>attach(e.target.files[0])
 }
 async function click(b){
  const k=b.dataset.ai,ref=b.dataset.id
  if(k==='prefs')return prefs()
  if(k==='stop'){
   if(active){active.controller.abort();await api('/ai/stop',{})}
   return
  }
  if(k==='manual')return update({model:$('#aiManual').value.trim()})
  if(['enabled','alerts','sound','tools','vision','stream'].includes(k))return update({[k]:!cfg[k]})
  if(k==='key'){
   const key=$('#aiKey').value.trim();$('#aiKey').value=''
   if(!key)return set('#aiResult','Введите ключ.')
   return update({key})
  }
  if(k==='erase')return update({deleteKey:true})
  if(k==='test'){
   b.disabled=true;set('#aiResult','Подключение…')
   try{
    const r=await api('/ai/test',{})
    models=r.models;tested=true;prefs()
    set('#aiResult',models.includes(cfg.model)?'Подключено · моделей '+models.length:'Подключено. Выберите доступную модель.')
    if(page===10)render()
   }catch(e){tested=false;set('#aiResult',e.message)}finally{b.disabled=false}
   return
  }
  if(active)return toast('Сначала остановите ответ')
  if(k==='analyze')return open(ref?'Проверь '+ref.toUpperCase()+' и объясни текущую нагрузку.':promptStats)
  if(k==='profiles')return profiles()
  if(k==='person'){closeSheet();return update({profile:ref},false)}
  if(k==='history')return library()
  if(k==='new'||k==='pick'){
   thread=ref||id();draft='';detach();closeSheet();render();return
  }
  if(k==='delete')return ask('Удалить диалог?','История этого чата будет удалена с ПК.',async()=>{
   await api('/ai/delete',{id:ref});delete history[ref];if(thread===ref){thread=id();draft='';detach()}render()
  },'Удалить',true)
  if(k==='prompt')return open([promptStats,'Подготовь ПК к игре. Предложи игровой режим и запуск Steam, проверь температуры.','Открой папку проектов','Установи громкость Windows на 30%'][+ref])
  if(k==='image')return images()
  if(k==='file')return $('#aiFile').click()
  if(k==='screen'){
   b.disabled=true
   try{
    const r=await fetch('/ai/screen',{method:'POST',headers:{'X-Panel':'1'}})
    if(!r.ok)throw Error((await r.json()).detail)
    if(alive&&panel==='aiImage')attach(await r.blob())
   }finally{b.disabled=false}
   return
  }
  if(k==='detach'){detach();render();return}
  if(k==='send')return sendChat()
  if(k==='copy'||k==='retry'){
   const t=current()[+b.parentElement.dataset.turn]
   if(k==='copy'){await navigator.clipboard.writeText(t.a);return toast('Ответ скопирован')}
   draft=t.q;render()
   if(t.image)return toast('Снова прикрепите снимок или отправьте текст')
   return sendChat()
  }
  if(k==='editDraft')return editAssistantScenario(current()[+ref]?.draft)
  if(k==='review'){
   const [i,j]=ref.split('-').map(Number),item=current()[i].actions[j]
   if(item.used)return
   return ask('Подтвердить действие?',item.label,async()=>{
    if(item.used)return
    item.used=true;b.disabled=true
    try{
     const cmd=await api('/ai/approve',{token:item.token})
     if(cmd.page!==undefined){draw(cmd.page);item.receipt='Раздел открыт'}
     else if(['lock','screen','shutdown','restart'].includes(cmd.key)){
      await act(cmd.key,cmd.value||'')
      item.receipt='Действие не выполнено: требуется отдельное подтверждение'
     }else{
      const result=await runAction(cmd.key,cmd.value||'')
      if(typeof result?.message!=='string'||!result.message)throw Error('Панель не подтвердила выполнение')
      item.receipt=result.message
     }
    }catch(error){item.receipt='Выполнение не подтверждено: '+error.message}
    if(page===10)render()
   },'Подтвердить',true)
  }
 }
 document.addEventListener('click',e=>{
  const b=e.target.closest('button[data-ai]')
  if(b&&!b.disabled)click(b).catch(e=>toast(e.message))
 })
 return {enter,init,reset,readings,stats:()=>ready()&&cfg.tools?btn('analyze','Разобрать с AI'):'',
  settings:()=>label('bot','data-ai="prefs"','AI · Провайдер'+(cfg?.enabled?' · ON':' · OFF'))}
})()

