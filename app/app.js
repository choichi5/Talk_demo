const $ = id => document.getElementById(id);
const state = {messages: [], session: null, busy: false, config: {mode:'demo', endpoint:'', configured:false}, searchMatches:[], matchIndex:0};
const examples = {
  tree: '서울 용두동에 가로수가 쓰러져 있어요. 어디에 알려야 해요?',
  road: '집 앞 보도블록이 깨져서 유모차가 못 지나가요. 도로 종류는 잘 모르겠어요.',
  noise: '옆 공사장에서 밤마다 시끄럽고 먼지도 창문으로 들어와요. 둘 다 확인해 달라고 하고 싶어요.',
  reply: '보도 파손 때문에 민원을 넣었는데 시청에서 “우리 소관이 아니니 다른 기관에 문의하세요”라고 답이 왔어요.',
  supplement: '가로수 민원을 넣었는데 정확한 위치와 사진을 추가로 제출하래요. 아직 사진은 못 찍었는데 뭐라고 답하면 될까요?'
};
let toastTimer, searchTimer, composing = false, pendingStarted = 0, waitTimer;
const time = date => new Intl.DateTimeFormat('ko-KR',{hour:'numeric',minute:'2-digit'}).format(date);
const icon = name => {const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');svg.setAttribute('class','icon');svg.setAttribute('aria-hidden','true');const use=document.createElementNS(svg.namespaceURI,'use');use.setAttribute('href','#i-'+name);svg.append(use);return svg;};
function el(tag, cls, text) {const node=document.createElement(tag); if(cls)node.className=cls; if(text!==undefined)node.textContent=text;return node;}
function toast(text) {clearTimeout(toastTimer);$('toast').textContent=text;$('toast').hidden=false;toastTimer=setTimeout(()=>$('toast').hidden=true,3300);}
function bottom() {$('transcript').scrollTop=$('transcript').scrollHeight;}
function closeTrays() {$('example-tray').hidden=true;$('emoji-tray').hidden=true;}
function toggleMenu(open=!$('room-menu').hidden) {
  $('room-menu').hidden=open;
  $('menu-toggle').setAttribute('aria-expanded',String(!open));
}
async function request(path,data) {
  const response=await fetch(path,data===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data),signal:AbortSignal.timeout(195000)});
  const result=await response.json();
  if(!response.ok)throw new Error(result.error||'요청을 처리하지 못했습니다.');
  return result;
}
function updateMode() {
  const live=state.config.mode==='live';
  $('mode-badge').replaceChildren(el('i'),document.createTextNode(live?'실제 API':'로컬 데모'));
  $('mode-badge').classList.toggle('live',live);
  $('demo-notice').replaceChildren(el('span','notice-dot'),el('span','',live?'배포 에이전트 연결 모드':'데모 대화 · 실제 에이전트 미연결'));
  $('sidebar-status').textContent=live?'배포 에이전트 연결 준비':'편하게 체험해 보세요';
  document.querySelector('.sidebar-foot p').textContent=live?'입력한 내용은 배포 에이전트로 전송됩니다. 내용을 확인한 뒤 직접 제출해 주세요.':'현재는 예시 답변을 보여주는 데모입니다. 실제 기관에 접수되지 않습니다.';
}
function drawMessage(message) {
  const row=el('article','message '+message.role);
  row.dataset.id=message.id;
  if(message.role==='assistant') {
    const avatar=el('img','avatar');avatar.src='/avatar.svg';avatar.alt='';row.append(avatar);
  }
  const main=el('div','message-main');
  if(message.role==='assistant')main.append(el('div','sender-name','민원 핑퐁 종결자'));
  const line=el('div','message-line');
  const bubble=el('div','bubble',message.text);
  const meta=el('div','message-meta');
  if(message.status==='sending')meta.append(el('span','unread','1'));
  meta.append(document.createTextNode(time(message.at)));
  line.append(bubble,meta);main.append(line);
  if(message.role==='assistant'){
    const foot=el('div','bubble-footer');
    foot.append(el('span','',message.source==='demo'?'데모 응답':message.source==='live'?'에이전트 응답':'안내'));
    const copy=el('button','copy-button');copy.type='button';copy.setAttribute('aria-label','답변 원문 복사');copy.append(icon('copy'),document.createTextNode('복사'));
    copy.addEventListener('click',async()=>{try{await navigator.clipboard.writeText(message.text);toast('답변을 복사했어요.');}catch{toast('복사하지 못했습니다. 답변을 선택해 복사해 주세요.');}});
    foot.append(copy);main.append(foot);
  }
  if(message.error){
    const error=el('p','error-note',message.error);error.setAttribute('role','alert');main.append(error);
    const retry=el('button','retry-btn','다시 보내기');retry.disabled=state.busy;retry.onclick=()=>send(message.text,message.id);main.append(retry);
  }
  row.append(main);return row;
}
function render() {
  const transcript=$('transcript');
  const wasNear=transcript.scrollHeight-transcript.scrollTop-transcript.clientHeight<100;
  const date=el('div','date-separator');
  date.append(el('span','',new Intl.DateTimeFormat('ko-KR',{year:'numeric',month:'long',day:'numeric',weekday:'long'}).format(new Date())));
  transcript.replaceChildren(date,...state.messages.map(drawMessage));
  if(state.busy){
    const waiting=el('article','message typing');
    waiting.setAttribute('aria-label','답변을 기다리고 있어요');
    const avatar=el('img','avatar');avatar.src='/avatar.svg';avatar.alt='';
    const main=el('div','message-main');main.append(el('div','sender-name','민원 핑퐁 종결자'));
    const bubble=el('div','bubble');bubble.append(el('i'),el('i'),el('i'));main.append(bubble);waiting.append(avatar,main);transcript.append(waiting);
  }
  const last=state.messages.at(-1);
  $('contact-preview').textContent=last?.text||'어디에, 무엇을 요청할지 함께 정리해요.';
  $('contact-time').textContent=last?time(last.at):'지금';
  if(wasNear||state.busy)requestAnimationFrame(bottom);
  if($('message-search').value)highlight();
}
function updateInput() {
  const input=$('message-input');
  $('send-button').disabled=state.busy||!input.value.trim();
  $('char-count').hidden=input.value.length<8000;
  $('char-count').textContent=input.value.length.toLocaleString()+' / 10,000';
  input.rows=3;
}
function setDraft(text) {
  $('message-input').value=text;updateInput();closeTrays();$('message-input').focus();
}
async function send(text=$('message-input').value,retryId=null){
  if(state.busy||!text.trim())return;
  if(text.length>10000){toast('메시지는 10,000자 이내로 입력해 주세요.');return;}
  state.busy=true;closeTrays();toggleMenu(true);
  const id=retryId||crypto.randomUUID();
  if(retryId){const item=state.messages.find(m=>m.id===id);item.error=null;item.status='sending';}
  else {state.messages.push({id,role:'user',text,at:new Date(),status:'sending'});$('message-input').value='';}
  updateInput();render();bottom();
  pendingStarted=Date.now();
  waitTimer=setInterval(()=>{$('composer-hint').textContent=Math.floor((Date.now()-pendingStarted)/1000)+'초 · 답변을 기다리고 있어요';},1000);
  try{
    const result=await request('/api/chat',{message:text,session_id:state.session});
    // Demo timing is presentation only. Live replies are shown as soon as returned.
    if(result.source==='demo')await new Promise(resolve=>setTimeout(resolve,650));
    state.session=result.session_id;
    state.messages.find(m=>m.id===id).status='sent';
    state.messages.push({id:crypto.randomUUID(),role:'assistant',text:result.reply,at:new Date(),source:result.source});
    if(result.source==='live')$('sidebar-status').textContent='실제 에이전트 응답 확인';
  }catch(error){
    const item=state.messages.find(m=>m.id===id);item.status='error';item.error=error.name==='TimeoutError'?'응답 시간이 초과됐습니다. 빌더 호출 기록을 확인한 뒤 다시 보내 주세요.':error.message;
  }finally{
    clearInterval(waitTimer);state.busy=false;$('composer-hint').textContent='Enter 전송 · Shift+Enter 줄바꿈';updateInput();render();bottom();$('message-input').focus();
  }
}
function startConversation() {
  state.messages=[{id:crypto.randomUUID(),role:'assistant',text:'안녕하세요, 민원 핑퐁 종결자예요.\n불편한 상황이나 기관에서 받은 답변을 알려주세요.',at:new Date(),source:'welcome'}];
  state.session=null;$('message-input').value='';$('message-search').value='';$('message-search-wrap').hidden=true;updateInput();render();bottom();
}
function askReset(){
  if(state.busy){toast('답변이 끝난 뒤 새 대화를 시작해 주세요.');return;}
  toggleMenu(true);closeTrays();
  if(state.messages.length<=1){$('message-input').value='';updateInput();$('message-input').focus();return;}
  $('reset-dialog').showModal();
}
function exportChat(){
  const transcript=state.messages.map(m=>'['+(m.role==='user'?'나':'민원 핑퐁 종결자')+' · '+time(m.at)+(m.source==='demo'?' · 데모 응답':'')+']\n'+m.text+(m.error?'\n[오류] '+m.error:'')).join('\n\n');
  const content='민원 핑퐁 종결자 — '+(state.config.mode==='demo'?'로컬 데모 대화':'에이전트 대화')+'\n\n'+transcript;
  const url=URL.createObjectURL(new Blob([content],{type:'text/plain;charset=utf-8'}));
  const anchor=el('a');anchor.href=url;anchor.download='민원핑퐁-대화.txt';document.body.append(anchor);anchor.click();anchor.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);toast('대화를 텍스트 파일로 저장했어요.');
}
async function openSettings(){
  if(state.busy){toast('답변이 끝난 뒤 설정을 변경해 주세요.');return;}
  toggleMenu(true);$('settings-error').textContent='';$('api-key').value='';
  try {state.config=await request('/api/status');}catch(error){$('settings-error').textContent=error.message;}
  $('mode').value=state.config.mode;$('endpoint').value=state.config.endpoint||'';
  $('api-key').placeholder=state.config.configured?'비워 두면 현재 키 유지':'배포 후 입력';
  $('settings-dialog').showModal();
}
$('settings-form').addEventListener('submit',async event=>{
  event.preventDefault();$('settings-save').disabled=true;$('settings-error').textContent='';
  try{
    const oldMode=state.config.mode,oldEndpoint=state.config.endpoint;
    state.config=await request('/api/settings',{mode:$('mode').value,endpoint:$('endpoint').value,api_key:$('api-key').value,timeout_seconds:150});
    $('api-key').value='';$('settings-dialog').close();updateMode();
    if(oldMode!==state.config.mode||oldEndpoint!==state.config.endpoint)startConversation();
    toast('이 PC의 연결 설정을 저장했어요.');
  }catch(error){$('settings-error').textContent=error.message;}finally{$('settings-save').disabled=false;}
});
$('settings-dialog').addEventListener('close',()=>{$('api-key').value='';});
document.querySelectorAll('[data-close]').forEach(button=>button.addEventListener('click',()=>$(button.dataset.close).close()));
for(const id of ['settings-top','nav-settings','menu-settings'])$(id).onclick=openSettings;
for(const id of ['nav-download','menu-save'])$(id).onclick=exportChat;
for(const id of ['nav-new','list-new','menu-new'])$(id).onclick=askReset;
$('confirm-reset').onclick=()=>{$('reset-dialog').close();startConversation();$('message-input').focus();};
$('composer').addEventListener('submit',event=>{event.preventDefault();send();});
$('message-input').addEventListener('input',updateInput);
$('message-input').addEventListener('compositionstart',()=>composing=true);
$('message-input').addEventListener('compositionend',()=>{composing=false;updateInput();});
$('message-input').addEventListener('keydown',event=>{if(event.key==='Enter'&&!event.shiftKey&&!event.isComposing&&!composing&&event.keyCode!==229){event.preventDefault();send();}});
document.querySelectorAll('[data-example]').forEach(button=>button.onclick=()=>setDraft(examples[button.dataset.example]));
$('examples-toggle').onclick=()=>{const open=$('example-tray').hidden;closeTrays();$('example-tray').hidden=!open;};
$('emoji-toggle').onclick=()=>{const open=$('emoji-tray').hidden;closeTrays();$('emoji-tray').hidden=!open;};
for(const emoji of ['🙂','😊','😄','👍','🙏','💛','✅','🙌','🌳','🏡','🚶','📝','📍','📷','💬','✨','🤔','😅','😮','👏','❤️','🌱','☀️','🌙']){
  const button=el('button','',emoji);button.type='button';button.setAttribute('aria-label',emoji+' 넣기');button.onclick=()=>{const input=$('message-input');const start=input.selectionStart,end=input.selectionEnd;input.value=input.value.slice(0,start)+emoji+input.value.slice(end);updateInput();input.focus();input.setSelectionRange(start+emoji.length,start+emoji.length);closeTrays();};$('emoji-tray').append(button);
}
$('favorite').onclick=()=>{const value=$('favorite').getAttribute('aria-pressed')!=='true';$('favorite').setAttribute('aria-pressed',String(value));toast(value?'즐겨찾기에 추가했어요.':'즐겨찾기를 해제했어요.');};
$('menu-toggle').onclick=()=>toggleMenu();
$('menu-close').onclick=()=>toggleMenu(true);
$('menu-font').onclick=()=>{const large=document.querySelector('.chat-room').classList.toggle('large-text');$('font-label').textContent=large?'기본 글자 크기':'글자 크게 보기';};
$('view-toggle').onclick=()=>{const phone=document.body.classList.toggle('phone-view');$('view-toggle').replaceChildren(icon(phone?'desktop':'phone'),el('span','',phone?'PC 보기':'모바일 보기'));$('view-toggle').title=phone?'PC 보기':'모바일 보기';requestAnimationFrame(bottom);};
function setTab(profile){$('list-title').textContent=profile?'친구':'채팅';$('nav-profile').classList.toggle('selected',profile);$('nav-chat').classList.toggle('selected',!profile);document.querySelector('.sidebar-examples').hidden=profile;}
$('nav-profile').onclick=()=>setTab(true);
$('nav-chat').onclick=()=>{setTab(false);$('message-input').focus();};
$('contact-row').onclick=()=>{toggleMenu(true);$('message-input').focus();};
$('contact-row').onkeydown=event=>{if(event.key==='Enter')$('message-input').focus();};
$('list-search-toggle').onclick=()=>{$('list-search-wrap').hidden=!$('list-search-wrap').hidden;if(!$('list-search-wrap').hidden)$('list-search').focus();};
$('list-search').oninput=()=>{const show='민원 핑퐁 종결자 생활민원'.replaceAll(' ','').includes($('list-search').value.replaceAll(' ',''));$('contact-row').hidden=!show;$('no-contact').hidden=show;};
function closeSearch(){$('message-search-wrap').hidden=true;$('message-search').value='';highlight();}
$('message-search-toggle').onclick=()=>{if(!$('message-search-wrap').hidden)closeSearch();else{$('message-search-wrap').hidden=false;$('message-search').focus();}};
$('search-close').onclick=closeSearch;
function highlight(){
  const query=$('message-search').value.toLowerCase();state.searchMatches=[];
  document.querySelectorAll('.message').forEach(row=>{
    const bubble=row.querySelector('.bubble');const msg=state.messages.find(m=>m.id===row.dataset.id);if(!msg||!bubble)return;
    bubble.replaceChildren();const text=msg.text;let offset=0,index=query?text.toLowerCase().indexOf(query): -1;
    while(index!==-1){bubble.append(document.createTextNode(text.slice(offset,index)));const mark=el('mark','',text.slice(index,index+query.length));bubble.append(mark);state.searchMatches.push(mark);offset=index+query.length;index=text.toLowerCase().indexOf(query,offset);}
    bubble.append(document.createTextNode(text.slice(offset)));
  });
  state.matchIndex=0;$('search-count').textContent=query?state.searchMatches.length+'개':'';
  if(query&&state.searchMatches.length)moveMatch(0);
}
function moveMatch(delta){
  const matches=state.searchMatches;if(!matches.length)return;matches.forEach(m=>m.classList.remove('active-match'));state.matchIndex=(state.matchIndex+delta+matches.length)%matches.length;
  matches[state.matchIndex].classList.add('active-match');matches[state.matchIndex].scrollIntoView({block:'center',behavior:'smooth'});$('search-count').textContent=(state.matchIndex+1)+' / '+matches.length;
}
$('message-search').oninput=()=>{clearTimeout(searchTimer);searchTimer=setTimeout(highlight,130);};
$('message-search').onkeydown=event=>{if(event.key==='Enter'){event.preventDefault();moveMatch(event.shiftKey?-1:1);}if(event.key==='Escape')closeSearch();};
$('search-prev').onclick=()=>moveMatch(-1);$('search-next').onclick=()=>moveMatch(1);
$('transcript').onscroll=()=>{$('scroll-bottom').hidden=$('transcript').scrollHeight-$('transcript').scrollTop-$('transcript').clientHeight<120;};
$('scroll-bottom').onclick=bottom;
document.addEventListener('keydown',event=>{if(event.key==='Escape'){closeTrays();toggleMenu(true);}});
document.addEventListener('pointerdown',event=>{if(!event.target.closest('.tray,.composer-tools'))closeTrays();});
request('/api/status').then(config=>{state.config=config;updateMode();}).catch(error=>toast(error.message));
startConversation();
