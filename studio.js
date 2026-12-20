'use strict'
// name, emblem, primary / secondary / tertiary, surface, page, shape, chart
const skinList={
 neko:['Neko Night','cat','#c7a2ff','#63e7fc','#ff91d6','#201b39','#100e21',23,'wave'],
 snow:['Снежные ушки','snowflake','#a8dbff','#ffe0a3','#b5c1ff','#192e47','#0d1b30',26,'wave'],
 rtx:['Chibi RTX','cpu','#b1f951','#82f6c7','#d8ed86','#1b2218','#090d09',8,'equal'],
 mini:['Мини-Codex','bot','#96c6ff','#8ef4ff','#bdb0ff','#182849','#0b1532',24,'wave'],
 dusk:['Закат','sunset','#baa5ff','#6fe0c0','#78b8ff','#1b1b24','#101016',21,'line'],
 lagoon:['Лагуна','waves','#7ee2da','#b5d0ff','#93b9ff','#17292b','#0a161b',21,'wave'],
 rose:['Сакура','flower-2','#ffb1cd','#c6a0ef','#ffca8a','#2c1b29','#160f16',21,'wave']
}
const knot='<svg viewBox="0 0 36 36" style="stroke:currentColor;fill:none;stroke-width:2.2">'+Array.from({length:6},(_,i)=>'<path transform="rotate('+i*60+' 18 18)" d="M12.4 21.2V10a7 7 0 0 1 13.3-3.3M12.4 14.8 22.3 9"/>').join('')+'</svg>'
const cols=['--accent','--second','--third','--panel','--bg']
const wallpaper=k=>'/assets/'+(['rose','lagoon'].includes(k)?'dusk':k)+'.webp'
let skinKey='neko'
function setTheme(k,persist=true){
 if(!Object.hasOwn(skinList,k))k='neko'
 skinKey=k
 personal=false;document.body.classList.remove('hasPhoto')
 const info=skinList[k],body=document.body
 body.dataset.theme=k
 body.dataset.plot=info[8]
 body.classList.toggle('light',['xp','portal','google'].includes(k))
 body.style.setProperty('--art','url('+wallpaper(k)+')')
 cols.forEach((prop,i)=>body.style.setProperty(prop,info[2+i]))
 body.style.setProperty('--round',info[7]+'px')
 body.style.setProperty('--wash',info[2]+'20')
 body.style.setProperty('--atmo',info[2]+'17')
 body.style.setProperty('--hue',k==='lagoon'?'-86deg':k==='rose'?'48deg':'0deg')
 $('meta[name=theme-color]').content=info[6]
 $('#wardrobe').innerHTML=svg('palette')+'<span>Темы</span><i></i>'
 if(persist)save('theme',k)
}
function skinHome(){
 const [title,ico]=skinList[skinKey]
 const badge=label(ico,'class="badge" data-do="themes"',personal?'Своя тема':title)
 $('.hero').insertAdjacentHTML('beforeend',badge)
 $('.cover').innerHTML=svg(ico)
 $('.player').insertAdjacentHTML('beforeend','<div class="spectrum" aria-hidden="true">'+Array.from({length:34},(_,i)=>'<i style="height:'+Math.round(15+70*Math.abs(Math.sin(i*.31)*Math.cos(i*.74)))+'%"></i>').join('')+'</div>')
}
function themesDialog(){
 show('themes','Темы','<div class="myLine">'+label('palette','class="soft" data-do="personal"',customSkin?'Настроить свою тему':'Создать свою тему')+(customSkin?label('check','data-do="applyPersonal"','Применить свою'):'')+'</div><div class="gallery">'+Object.entries(skinList).map(([key,[n,ic,c,d,t]])=>
  '<button data-theme="'+key+'" class="sample '+(!personal&&key===skinKey?'chosen':'')+'" style="--s1:'+c+';--s2:'+d+';--s3:'+t+'"><img src="'+wallpaper(key)+'" alt=""><span>'+svg(ic)+esc(n)+'</span><i></i>'+(!personal&&key===skinKey?'<b>'+svg('check')+'</b>':'')+'</button>'
 ).join('')+'</div>')
}
const builtins={
 chatgpt:['sparkles','ChatGPT','mint'],gptWeb:['globe','ChatGPT Web','mint'],library:['grid-2x2','Мои кнопки','blue'],padView:['touchpad','Пульт','sky'],
 translate:['languages','Переводчик','blue'],drive:['cloud','Google Диск','gold'],
 prevDesk:['panel-left','Стол влево','sky'],nextDesk:['panel-right','Стол вправо','sky'],newDesk:['square-plus','Новый стол','mint'],
 notifications:['bell','Уведомления','gold'],quickSettings:['sliders-horizontal','Быстрая панель','blue'],emoji:['smile','Эмодзи','gold'],
 magnify:['zoom-in','Лупа +','mint'],zoomOut:['zoom-out','Лупа −','orange'],zoomOff:['scan','Выкл. лупу','pink'],cast:['cast','Трансляция','blue'],projectDisplay:['monitor-up','Второй экран','sky'],
 bluetooth:['bluetooth','Bluetooth','blue'],display:['monitor','Дисплей','sky'],sound:['volume-2','Устройства звука','pink'],
 storage:['hard-drive','Хранилище','gold'],networkPanel:['network','Сеть','sky'],updates:['refresh-cw','Обновления','mint'],appsPanel:['blocks','Приложения','orange'],background:['image','Обои Windows','indigo'],
 present:['presentation','Начать показ','mint'],forwardSlide:['arrow-right','Далее','sky'],backSlide:['arrow-left','Назад','sky'],endSlide:['square','Завершить','red'],darkSlide:['moon','Чёрный экран','silver']
}
Object.assign(dict,builtins)
const appStyle={
 'Блокнот':['notebook-text','sky'],'Камера':['camera','pink'],'Часы':['clock','silver'],'Яндекс Музыка':['music','gold'],
 'CapCut':['clapperboard','silver'],'Claude':['asterisk','orange'],'Cursor':['box','silver'],'Epic Games Launcher':['gamepad-2','silver'],
 'Excel':['table-2','mint'],'FL Studio 2025':['audio-lines','orange'],'GitHub Desktop':['git-branch','violet'],'Google Chrome':['globe','blue'],
 'NVIDIA App':['circuit-board','mint'],'Ollama':['bot','silver'],'OpenCode':['terminal','silver'],'Paint':['palette','gold'],'Perplexity':['sparkles','sky'],
 'PowerPoint':['presentation','orange'],'Roblox':['gamepad-2','blue'],'Telegram Desktop':['send','sky'],'Unity Hub':['box','silver'],'Word':['file-text','blue'],'Blender':['orbit','orange']
}
let deck={apps:{},buttons:{},icons:[],colors:[]},libTab=0,remoteTab=0,systemTab=0,padUntil=0,form={},savingButton=false
let launchKeys=()=>[...Object.keys(deck.apps),'gptWeb',...Object.keys(deck.buttons)]
function fillButtons(buttons){
 for(const k in deck.buttons)delete dict[k]
 deck.buttons=buttons
 for(const [k,b] of Object.entries(buttons))dict[k]=[b.icon||'star',b.name,b.color]
}
function appKey(name){return Object.keys(deck.apps).find(k=>deck.apps[k]===name)}
async function loadDeck(seq=session){
 const next=await api('/deck')
 if(!alive||seq!==session)return
 deck=next
 padUntil=Date.now()+1000*deck.seconds
 for(const [k,n] of Object.entries(deck.apps)){
  if(k==='chatgpt')continue
  let [ico,color]=appStyle[n]||['app-window','violet']
  dict[k]=[ico,n.replace(' Desktop','').replace(' 2026.3.0.1',''),color]
 }
 fillButtons(deck.buttons)
 if(!deck.apps.chatgpt){$('#openChat').title='ChatGPT Web';dict.chatgpt[1]='ChatGPT · веб'}
 pages[2][2]=['chatgpt',deck.apps.chatgpt?'gptWeb':null,'codex','claude',...['Claude','Perplexity','Ollama','OpenCode','Cursor'].map(appKey),'aiTerminal','processes','orchestrator','logs','configs'].filter(Boolean).join(' ')
 pages[6][2]='study calc education school pdf note clip translate drive'
}
const segmented=(name,list,index)=>'<div class="segments">'+list.map((v,i)=>'<button data-'+name+'="'+i+'" class="'+(i===index?'active':'')+'">'+v+'</button>').join('')+'</div>'
function library(){
 const keys=libTab===0?Object.keys(deck.buttons):libTab===1?Object.keys(deck.apps):Object.keys(dict).filter(k=>!launchKeys().includes(k)&&available(k))
 const content=keys.length?'<div class="grid catalog">'+keys.map(k=>'<div class="holder">'+tile(k)+'<button class="more icon" data-inspect="'+k+'" aria-label="Настроить '+esc(dict[k][1])+'">'+svg('ellipsis')+'</button></div>').join('')+'</div>':
 '<div class="empty panel"><div class="bigmark">'+svg('grid-2x2-plus')+'</div><h2>Добавь первую кнопку</h2><p>Открывай приложение, сайт или папку одним касанием.</p><div class="types">'+types.map(([id,icon,text])=>label(icon,'data-type="'+id+'"',text)).join('')+'</div></div>'
 return '<div class="line split">'+segmented('lib',['Мои · '+Object.keys(deck.buttons).length,'Пуск · '+Object.keys(deck.apps).length,'Команды'],libTab)+label('plus','class="primary" data-do="add"','Создать')+'</div>'+content
}
function inspect(k){
 const custom=deck.buttons[k]
 show('inspect',dict[k][1],'<div class="options">'+label('arrow-up-right','data-open="'+k+'"','Открыть')+
 (!['restart','shutdown','record','stopRecord','pdf'].includes(k)?label('pin','data-pin="'+k+'"',favorites.includes(k)?'Переместить на главной':'На главную'):'')+
 (custom?label('pencil','data-edit="'+k+'"','Изменить кнопку')+label('trash-2','data-del="'+k+'"','Удалить кнопку'):deck.apps[k]?label('copy-plus','data-alias="'+k+'"','Создать свою кнопку'):'')+'</div>')
}
let newPin=''
function pinMenu(k){
 newPin=k
 show('pin','Место на главной','<p>Коснись кнопки, которую заменит «'+esc(dict[k][1])+'». Прежняя команда останется в каталоге.</p><div class="results">'+favorites.map((key,i)=>'<button data-slot="'+i+'">'+glyph(key)+esc(dict[key][1])+'</button>').join('')+'</div>')
}
function pinTo(i){
 const old=favorites.indexOf(newPin)
 if(old>=0)favorites[old]=favorites[i]
 favorites[i]=newPin
 save('favorites',favorites);closeSheet();draw(0)
}
const types=[['app','grid-2x2','Из «Пуска»'],['web','globe','Сайт'],['folder','folder-open','Папка'],['exe','app-window','EXE на ПК']]
function addButton(){
 if(savingButton){toast('Завершите выбор на ПК');return}
 show('add','Новая кнопка','<div class="options">'+types.map(([id,icon,text])=>label(icon,'data-type="'+id+'"',text)).join('')+'</div><p>Программы из меню «Пуск» уже доступны. Другой EXE или папку выбираешь в окне на компьютере.</p>')
}
const swatches=['Сиреневый','Синий','Голубой','Мятный','Золотой','Серебряный','Оранжевый','Индиго','Розовый','Красный']
function editButton(type,key='',target=''){
 const old=deck.buttons[key]
 if(old)type=old.type
 form={id:key,type,op:key?'edit':'add',icon:old?.icon||({folder:'folder',exe:'monitor',app:'star',web:'globe'}[type]),color:old?.color||'violet'}
 const local=!key&&['folder','exe'].includes(type)
 const options=type==='app'&&!key?'<select id="destination" aria-label="Программа">'+Object.entries(deck.apps).map(([k,n])=>'<option value="'+k+'" '+(target===k?'selected':'')+'>'+esc(n)+'</option>').join('')+'</select>':''
 const url=type==='web'?'<input type="url" id="address" placeholder="'+(key?'Новый HTTPS-адрес, если нужен':'https://example.com')+'" autocapitalize="off">':''
 show('editor',key?'Изменить кнопку':types.find(x=>x[0]===type)[2],'<div class="editFields">'+options+url+
 '<input id="caption" placeholder="Название кнопки" maxlength="26" autocomplete="off" value="'+esc(old?.name||'')+'">'+
 '<div class="colorrow">'+deck.colors.map((c,i)=>'<button class="swatch '+c+'" data-color="'+c+'" aria-label="'+swatches[i]+'"></button>').join('')+'</div>'+
 '<div class="iconrow">'+deck.icons.map(ic=>'<button data-symbol="'+ic+'" aria-label="'+ic+'">'+svg(ic)+'</button>').join('')+'</div>'+
 '<p id="tip">'+(local?'Путь выбирается и подтверждается на ПК. Трекпад отключится.':type==='web'?'Используйте обычную ссылку HTTPS без паролей и токенов.':'')+'</p>'+
 '<button class="primary wide" data-do="saveButton">'+(local?'Выбрать на ПК':'Сохранить')+'</button></div>')
 if(options){
  const appChanged=()=>{$('#caption').value=deck.apps[$('#destination').value].slice(0,26)}
  $('#destination').onchange=appChanged;appChanged()
 }
 styleButton()
}
function styleButton(){
 all('[data-color]').forEach(b=>b.innerHTML=b.dataset.color===form.color?svg('check'):'')
 all('[data-symbol]').forEach(b=>b.className=b.dataset.symbol===form.icon?'selected '+form.color:'')
}
async function submitButton(){
 if(savingButton)return
 const data={...form,name:$('#caption').value.trim(),app:$('#destination')?.value||'',url:$('#address')?.value.trim()||''}
 if(!data.name){set('#tip','Введите название');return}
 if(data.type==='web'&&data.url&&!data.url.includes('://'))data.url='https://'+data.url
 const b=$('[data-do=saveButton]')
 savingButton=b.disabled=true
 if(data.op==='add'&&['exe','folder'].includes(data.type)){padUntil=0;set('#tip','Ожидаю выбор на компьютере…')}
 try{
  const res=await api('/buttons',data)
  fillButtons(res.buttons);libTab=0
  if(panel==='editor'){closeSheet();draw(8);inspect(res.id)}
  else{if(page===8)draw(8);toast('Кнопка сохранена')}
 }catch(e){if(panel==='editor')set('#tip',e.message);else toast(e.message)}
 finally{savingButton=b.disabled=false}
}
async function removeButton(k){
 const result=await api('/buttons',{op:'delete',id:k})
 fillButtons(result.buttons)
 const slot=favorites.indexOf(k)
 if(slot>=0)favorites[slot]=defaults.find(x=>!favorites.includes(x))
 save('favorites',favorites)
 routines=routines.map(r=>({...r,steps:r.steps.filter(a=>a!==k)})).filter(r=>r.steps.length)
 save('routines',routines)
 draw(8);toast('Кнопка удалена')
}
const systems=[pages[3][2],'prevDesk newDesk nextDesk overview leftWin maximize rightWin switch desktopShow notifications quickSettings emoji magnify zoomOut zoomOff','display sound bluetooth networkPanel storage appsPanel updates background cast projectDisplay tasks settings']
function systemPage(){
 return '<div class="line split">'+segmented('sys',['Управление','Рабочие столы','Параметры'],systemTab)+label('activity','class="soft" data-do="stats"','Сведения о ПК')+'</div>'+grid(systems[systemTab].split(' ').filter(available))
}

function remote(){
 const deckTab=segmented('remote',['Трекпад','Презентация','Медиа'],remoteTab)
 if(remoteTab===1&&!appKey('PowerPoint'))return deckTab+banner('presentation','PowerPoint','Для показа слайдов установите PowerPoint и обновите каталог.')
 if(remoteTab===1)return deckTab+banner('presentation','PowerPoint','Откройте презентацию на ПК и сделайте окно активным.')+grid([appKey('PowerPoint'),'present','darkSlide','endSlide','backSlide','forwardSlide','projectDisplay','cast'].filter(Boolean))
 if(remoteTab===2)return deckTab+grid(['prev','play','next','mute','quieter','louder','mixer',appKey('Яндекс Музыка'),'screen','sound','projectDisplay','browser'].filter(Boolean))
 return deckTab+'<div class="padWrap"><div class="panel touch"><div id="track">'+svg('mouse-pointer-2')+'<strong id="padTitle"></strong><small>Веди пальцем по полю · Касание — клик</small></div><div class="mouseRow">'+label('mouse-left','data-click="left"','Левая')+label('mouse-right','data-click="right"','Правая')+'</div></div>'+
 '<div class="sidepad"><button id="permission" class="primary" data-do="permission">Включить</button>'+label('chevrons-up','class="panel" data-click="up"','Вверх')+label('chevrons-down','class="panel" data-click="down"','Вниз')+label('panels-top-left','class="panel" data-key="switch"','Сменить окно')+'</div></div><p>На 10 минут с подтверждением на ПК. Скриншоты и содержимое экрана не передаются.</p>'
}
let px=0,py=0,moving=false,moveTick=0
function padTime(){
 if(!$('#track'))return
 const s=Math.max(0,Math.floor((padUntil-Date.now())/1000))
 set('#permission',s?'Отключить':'Включить')
 set('#padTitle',s?'Трекпад · '+fmt(s):'Трекпад выключен')
 $('#track').classList.toggle('enabled',!!s)
 all('[data-click]').forEach(b=>b.disabled=!s)
}
async function padCommand(op,values={}){
 const data=await api('/pad',{op,...values})
 padUntil=Date.now()+1000*data.seconds
 padTime()
}
async function permission(){
 if(padUntil>Date.now())return padCommand('stop')
 const b=$('#permission')
 b.disabled=true;toast('Подтвердите управление мышью на компьютере')
 try{await padCommand('enable');toast('Трекпад включён')}
 finally{b.disabled=false}
}
async function move(){
 if(moving||padUntil<=Date.now())return
 moving=true
 try{
  while((px||py)&&Date.now()<padUntil){
   const delta=n=>String(Math.min(420,Math.max(-420,Math.round(n))))
   const x=delta(px),y=delta(py);px=py=0
   await padCommand('move',{x,y})
  }
 }catch(e){padUntil=0;toast(e.message);padTime()}finally{moving=false}
}
function bindPad(){
 const el=$('#track')
 let point=null
 el.onpointerdown=e=>{
  if(padUntil<=Date.now()||!e.isPrimary||e.button!==0)return
  el.setPointerCapture(e.pointerId)
  point={id:e.pointerId,x:e.clientX,y:e.clientY,length:0,time:Date.now()}
 }
 el.onpointermove=e=>{
  if(!point||e.pointerId!==point.id)return
  const dx=e.clientX-point.x,dy=e.clientY-point.y
  point.x=e.clientX;point.y=e.clientY;point.length+=Math.hypot(dx,dy)
  if(point.length<3)return
  const speed=Math.min(3.4,1.2+Math.hypot(dx,dy)*.11)
  px+=dx*speed;py+=dy*speed
  if(!moveTick)moveTick=requestAnimationFrame(()=>{moveTick=0;move()})
 }
 el.onpointerup=e=>{
  if(!point||e.pointerId!==point.id)return
  if(point.length<4&&Date.now()-point.time<420)padCommand('left').catch(e=>toast(e.message))
  point=null
 }
 el.onpointercancel=el.onlostpointercapture=e=>{if(point?.id===e.pointerId){point=null;px=py=0}}
 padTime()
}
async function studioClick(b,d){
 if(d.tint){$('#tint').value=d.tint;$('#tint').oninput()}
 else if(d.lib!=null){libTab=+d.lib;draw(8)}
 else if(d.sys!=null){systemTab=+d.sys;draw(3)}
 else if(d.remote!=null){remoteTab=+d.remote;draw(9)}
 else if(d.click)await padCommand(d.click)
 else if(d.inspect)inspect(d.inspect)
 else if(d.type)editButton(d.type)
 else if(d.open){closeSheet();await act(d.open)}
 else if(d.pin)pinMenu(d.pin)
 else if(d.slot!=null)pinTo(+d.slot)
 else if(d.edit)editButton('',d.edit)
 else if(d.alias)editButton('app','',d.alias)
 else if(d.del)ask('Удалить кнопку?','Приложение и файлы на ПК останутся на месте. Шаг будет убран из сценариев.',()=>removeButton(d.del),'Удалить',true)
 else if(d.color){form.color=d.color;styleButton()}
 else if(d.symbol){form.icon=d.symbol;styleButton()}
 else if(d.do==='add')addButton()
 else if(d.do==='themes')themesDialog()
 else if(d.do==='personal')personalize()
 else if(d.do==='applyPersonal'){usePersonal();closeSheet();draw(page)}
 else if(d.do==='keepSkin')await keepSkin()
 else if(d.do==='removeSkin')removeSkin()
 else if(d.do==='noPhoto')return true
 else if(d.do==='saveButton')await submitButton()
 else if(d.do==='permission')await permission()
 else return false
 return true
}
$('#wardrobe').onclick=themesDialog
$('#add').innerHTML=svg('plus')
$('#add').onclick=addButton
$('#openChat').innerHTML=knot+'<span>ChatGPT</span>'
let customSkin=null,personal=false,photoUrl='',draftImage=null,previewUrl=''
function skinDb(mode,value){
 return new Promise((resolve,reject)=>{
  const request=indexedDB.open('ipaddesktopStudio',1)
  request.onupgradeneeded=()=>request.result.createObjectStore('settings')
  request.onerror=()=>reject(request.error)
  request.onsuccess=()=>{
   const db=request.result
   const tx=db.transaction('settings',mode==='read'?'readonly':'readwrite')
   const store=tx.objectStore('settings')
   const op=mode==='read'?store.get('skin'):mode==='remove'?store.delete('skin'):store.put(value,'skin')
   tx.oncomplete=()=>{db.close();resolve(op.result)}
   tx.onabort=()=>{db.close();reject(tx.error)}
  }
 })
}
function localImage(photo){
 return photo?URL.createObjectURL(new Blob([photo.bytes],{type:photo.type})):''
}
function usePersonal(){
 if(!customSkin)return
 const {base,color,photo}=customSkin
 setTheme(base,false)
 personal=true
 if(photoUrl)URL.revokeObjectURL(photoUrl)
 photoUrl=localImage(photo)
 if(photoUrl){
  document.body.style.setProperty('--art','url("'+photoUrl+'")')
  document.body.style.setProperty('--hue','0deg')
  document.body.classList.add('hasPhoto')
 }
 document.body.style.setProperty('--accent',color)
 document.body.style.setProperty('--wash',color+'23')
 document.body.style.setProperty('--atmo',color+'1c')
 save('theme','personal')
}
function personalize(){
 draftImage=customSkin?.photo||null
 const base=customSkin?.base||skinKey
 show('custom','Своя тема','<div class="editFields"><div id="localPreview"></div><label>Стиль интерфейса<select id="styleBase">'+Object.entries(skinList).map(([id,[title]])=>'<option value="'+id+'" '+(id===base?'selected':'')+'>'+title+'</option>').join('')+'</select></label><label class="line" for="tint">Акцент <input id="tint" type="color" value="'+(customSkin?.color||skinList[base][2])+'"></label><label class="soft choosePhoto">'+svg('image')+'Выбрать фото с iPad<input type="file" id="photo" accept="image/jpeg,image/png,image/webp" hidden></label><button data-do="noPhoto" id="noPhoto">Использовать иллюстрацию темы</button><small id="photoTip">JPG, PNG или WebP до 12 МБ. Фото сохраняется только в этом браузере.</small><div class="actions">'+(customSkin?'<button data-do="removeSkin">Удалить</button>':'')+'<button data-do="keepSkin" class="primary">Сохранить</button></div></div>')
 function preview(){
  if(previewUrl)URL.revokeObjectURL(previewUrl)
  previewUrl=localImage(draftImage)
  $('#localPreview').style.backgroundImage='url("'+(previewUrl||wallpaper($('#styleBase').value))+'")'
  $('#localPreview').style.borderColor=$('#tint').value
  $('#noPhoto').hidden=!draftImage
 }
 $('#styleBase').onchange=()=>{$('#tint').value=skinList[$('#styleBase').value][2];preview()}
 $('#tint').oninput=()=>{$('#localPreview').style.borderColor=$('#tint').value}
 $('#tint').parentElement.insertAdjacentHTML('beforeend','<div class="tints">'+['#ae9aff','#ff8ba9','#8bd5ff','#66e3cf','#f4cb64','#2a60bc','#bc2461'].map(c=>'<button aria-label="'+c+'" style="--dot:'+c+'" data-tint="'+c+'"></button>').join('')+'</div>')
 $('#noPhoto').onclick=()=>{draftImage=null;$('#photo').value='';preview()}
 $('#photo').onchange=async e=>{
  const f=e.target.files[0];if(!f)return
  if(f.size>12582912)return set('#photoTip','Выберите изображение до 12 МБ')
  const bytes=await f.arrayBuffer()
  const header=String.fromCharCode(...new Uint8Array(bytes.slice(0,12)))
  const type=header.startsWith('RIFF')&&header.slice(8)==='WEBP'?'image/webp':header.startsWith('\x89PNG')?'image/png':header.startsWith('\xff\xd8\xff')?'image/jpeg':null
  if(!type)return set('#photoTip','Выберите JPG, PNG или WebP')
  const tmp=localImage({bytes,type})
  try{
   let probe=new Image();await new Promise((ok,fail)=>{probe.onload=ok;probe.onerror=fail;probe.src=tmp})
   draftImage={bytes,type}
   if(panel==='custom'){preview();set('#photoTip','Фото останется на этом устройстве')}
  }catch{set('#photoTip','Не получилось прочитать фото')}
  finally{URL.revokeObjectURL(tmp)}
 }
 preview()
}
async function keepSkin(){
 const obj={base:$('#styleBase').value,color:$('#tint').value,photo:draftImage}
 if(!/^#[a-f0-9]{6}$/i.test(obj.color))return set('#photoTip','Выберите цвет из палитры')
 try{await skinDb('write',obj)}catch{return set('#photoTip','Нет места в хранилище браузера. Попробуйте фото меньшего размера.')}
 customSkin=obj;usePersonal();closeSheet();draw(page)
}
function removeSkin(){
 ask('Удалить свою тему?','Сохранённое оформление и копия фото будут удалены из браузера. Оригинал останется на устройстве.',async()=>{
  await skinDb('remove');customSkin=draftImage=null
  if(previewUrl)URL.revokeObjectURL(previewUrl)
  if(photoUrl)URL.revokeObjectURL(photoUrl)
  if(personal){setTheme(skinKey);draw(page)}
 },'Удалить',true)
}
async function setupStudio(){
 const selected=get('theme','dusk')
 setTheme(selected==='personal'?'neko':selected,false)
 try{
  customSkin=await skinDb('read')
  if(selected==='personal'&&customSkin)usePersonal()
 }catch{}
}


setupStudio().finally(boot)

