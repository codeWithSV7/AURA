import {animate} from "./orb.js";
import {icon} from "./icons.js";
import {listen, read, cancelInput, stopAudio} from "./voice.js";

const $=selector=>document.querySelector(selector);
const zone=Intl.DateTimeFormat().resolvedOptions().timeZone || "Asia/Kolkata";
let state, page="Assistant", thread=null, selected=null, mode="join", busy=false, noticeTimer;
let preferences={};
const pages={Assistant:"chat",Memory:"memory",Planner:"calendar",Library:"files",Settings:"gear"};
const defaults={lang:"auto", speak:false, model:false, audio:false, notifications:false, automatic:false};
const prefKey=()=> "aura:"+state.name;
const notified=new Set();
function save(){localStorage.setItem(prefKey(),JSON.stringify(preferences));}
function notice(message){
  clearTimeout(noticeTimer);
  $("#notice").hidden=false; $("#notice").textContent=message;
  noticeTimer=setTimeout(()=>$("#notice").hidden=true,4700);
}
function node(tag,text,cls){
  const n=document.createElement(tag);
  if(text!==undefined)n.textContent=text;
  if(cls)n.className=cls;
  return n;
}
function button(text,fn,name,cls,title){
  const b=node("button",text,cls);
  b.type="button"; b.onclick=fn;
  if(name)b.prepend(icon(name));
  if(title){b.title=title;b.setAttribute("aria-label",title);}
  return b;
}
async function api(path,body,method=body?"POST":"GET"){
  const opts={method,headers:{"X-Aura":"1"}};
  if(body instanceof FormData) opts.body=body;
  else if(body){opts.headers["Content-Type"]="application/json";opts.body=JSON.stringify(body);}
  const response=await fetch("/api"+path,opts);
  if(response.ok && response.headers.get("content-type")?.startsWith("audio"))return response.blob();
  const result=await response.json();
  if(!response.ok){
    if(response.status===401 && state)location.reload();
    const msg=result.detail;
    throw new Error(Array.isArray(msg)?msg[0].msg:msg||"Please try again.");
  }
  return result;
}
window.addEventListener("unhandledrejection",e=>notice(e.reason?.message||"Request failed."));
function renderPrefs(){
  $("#language").value=preferences.lang;
  $("#speaker").replaceChildren(icon(preferences.speak?"sound":"mute"));
  $("#mode").textContent=preferences.model?"AI mode":"Local tools";
}
function speech(text,lang){
  return read(text,lang,preferences.audio&&state.config.tts,api,notice);
}
function updateVoice(active){
  document.body.classList.toggle("listening",active);
  $("#mic").replaceChildren(icon(active?"stop":"mic"));
  $("#status").textContent=active?"LISTENING · TAP TO STOP":"TAP THE ORB TO SPEAK";
  $("#caption").textContent=active?"Listening… tap again to finish.":"Review important answers and suggested actions.";
}
function dictate(){
  if(busy)return;
  listen(preferences.lang,preferences.audio&&state.config.stt,api,updateVoice,text=>{
    const box=$("#question");
    box.value=(box.value+" "+text).trim().slice(0,4000);
    fit(); box.focus();
    if(preferences.automatic && text.trim())send(box.value);
    else notice("Review the transcript, then send.");
  },notice);
}

async function refresh(){
  state=await api("/state");
  renderSidebar();
  updateContext();
}
function renderSidebar(){
  $("#user").textContent=state.name;
  $("#avatar").textContent=state.name[0].toUpperCase();
  $("#history").replaceChildren();
  if(!state.threads.length)$("#history").append(node("p","No conversations yet"));
  for(const t of state.threads){
    const entry=node("div");
    entry.append(button(t.title,()=>openThread(t.id),null,null,t.title),erase("threads",t.id));
    $("#history").append(entry);
  }
  $("#hello").textContent="Hello, "+state.name+".";
  const next=state.tasks.find(x=>!x.done && x.due && x.due<Date.now()/1000+86400);
  $("#suggestion").textContent=next?"Up next · "+next.title.slice(0,70):"What would you like to work on?";
}
function updateContext(){
  const context=$("#context");
  context.replaceChildren();
  const doc=state.docs.find(d=>d.id===selected);
  if(doc)context.append(button(doc.name,()=>{selected=null;updateContext();},"close","chip","Detach "+doc.name));
  else selected=null;
  for(const t of state.tasks.filter(t=>t.due && !t.done && t.due<=Date.now()/1000)){
    context.append(button("Due · "+t.title,()=>show("Planner"),"calendar","chip"));
    const key=t.id+":"+t.due;
    if(!notified.has(key) && preferences.notifications && window.Notification?.permission==="granted"){
      notified.add(key);
      try{new Notification("AURA reminder",{body:t.title});}catch{notice("Reminder due · "+t.title);}
    }
  }
}
function show(name){
  if(busy)return notice("Wait for the current reply.");
  stopAudio(); cancelInput(); updateVoice(false);
  document.body.classList.remove("open"); page=name;
  $("#pageTitle").textContent=name;
  for(const b of document.querySelectorAll("nav button"))b.classList.toggle("active",b.textContent===page);
  $("#chat").hidden=name!=="Assistant";
  $("#panel").hidden=name==="Assistant";
  if(name!=="Assistant")renderPanel();
  else $("#log").scrollTop=$("#log").scrollHeight;
}
function newChat(){
  if(busy)return;
  thread=null;selected=null;$("#question").value="";fit();
  $("#empty").hidden=false;$("#log").hidden=true;$("#log").replaceChildren();
  updateContext(); show("Assistant");
}
async function openThread(id){
  if(busy)return;
  selected=null;thread=id;updateContext();show("Assistant");
  $("#question").value="";fit();$("#log").replaceChildren();
  await loadMessages();
}
async function loadMessages(){
  const key=thread;
  const messages=await api("/threads/"+key);
  if(thread!==key)return;
  $("#empty").hidden=true;$("#log").hidden=false;
  $("#log").replaceChildren(...messages.map(message));
  $("#log").scrollTop=$("#log").scrollHeight;
}
function stamp(seconds){return new Date(seconds*1000).toLocaleString(undefined,{dateStyle:"medium",timeStyle:"short"});}
function message(m){
  const el=node("article",undefined,"message "+m.role);
  const body=node("div",m.body,"body");
  if(m.role==="user"){el.append(body);return el;}
  const t=m.trace;
  const by=node("div","AURA","byline");
  const mark=node("img");mark.src="/static/mark.svg";mark.alt="";by.prepend(mark);
  by.append(node("small",t.route));el.append(by);
  if(t.warning)el.append(node("p",t.warning));
  el.append(body);
  (t.sources||[]).forEach((s,i)=>{
    const a=node(s.url?"a":"span","["+(i+1)+"] "+s.name+(s.page?" · p. "+s.page:""),"citation");
    if(s.url){a.href=s.url;a.target="_blank";a.rel="noreferrer";}
    el.append(a);
  });
  for(const action of t.proposals||[]){
    const {type,...data}=action;
    const memory=type==="memory";
    const description=memory?data.label+" · "+data.value:data.title+(data.due?" · "+stamp(data.due):"");
    const box=node("div",undefined,"proposals");
    const already=memory?state.facts.some(f=>f.active&&f.label===data.label&&f.value===data.value):
      state.tasks.some(x=>x.title===data.title && x.kind===data.kind && (x.due||null)===(data.due||null));
    if(already){box.append(node("small","Saved · "+description));el.append(box);continue;}
    const accept=button((memory?"Remember · ":"Add "+data.kind+" · ")+description,async()=>{
      accept.disabled=true;
      try{
        await api(memory?"/facts":"/tasks",data);
        box.replaceChildren(node("small","Saved · "+description));await refresh();
      }finally{accept.disabled=false;}
    },"plus","proposal");
    box.append(accept,button("",()=>box.remove(),"close",null,"Hide suggestion"));el.append(box);
  }
  const tools=node("div",undefined,"tools");
  tools.append(button("",()=>speech(m.body,m.lang),"sound",null,"Read aloud"),
    button("",stopAudio,"stop",null,"Stop playback"));
  for(const score of [1,-1]){
    const rate=button("",async()=>{
      await api("/rate/"+m.id,{score:m.score===score?0:score});
      await loadMessages();
    },score===1?"good":"bad",m.score===score?"active":"",score===1?"Helpful":"Unhelpful");
    tools.append(rate);
  }
  el.append(tools);return el;
}
function fit(){
  const q=$("#question");
  q.rows=1; q.rows=Math.max(1,Math.min(5,Math.ceil((q.scrollHeight-18)/24)));
}
async function send(text){
  if(busy || !text.trim())return;
  stopAudio();cancelInput();updateVoice(false);
  busy=true;$("#send").disabled=true;
  const box=$("#question");box.value="";fit();
  $("#log").hidden=false;$("#empty").hidden=true;
  const draft=message({role:"user",body:text});
  const waiting=node("p","Thinking…");
  $("#log").append(draft,waiting);$("#log").scrollTop=$("#log").scrollHeight;
  let posted=false;
  try{
    const r=await api("/chat",{text,thread,doc:selected,zone,lang:preferences.lang,use_model:preferences.model});
    thread=r.thread;posted=true;
    await refresh();await loadMessages();
    if(preferences.speak)speech(r.answer,r.lang);
  }catch(e){
    waiting.remove();
    if(!posted){draft.remove();box.value=text;fit();}
    if(!thread){$("#log").hidden=true;$("#empty").hidden=false;}
    notice(posted?"Reply saved. Reopen this chat.":e.message);
  }finally{busy=false;$("#send").disabled=false;box.focus();}
}

function erase(group,id){
  return button("",async()=>{
    if(busy)return;
    const extra=group==="facts"?" The current fact includes its revisions. Existing chats are separate.":"";
    if(!confirm("Delete this item?"+extra))return;
    await api("/"+group+"/"+id,null,"DELETE");
    await refresh();
    if(group==="threads"&&thread===id)newChat();
    else if(page!=="Assistant")renderPanel();
  },"trash",null,"Delete");
}
function row(title,info,...actions){
  const el=node("div",undefined,"row"), copy=node("div");
  copy.append(node("b",title),node("p",info));el.append(copy,...actions);return el;
}
function field(form,label,name,options,placeholder=""){
  const wrapper=node("label",label);
  const input=node(Array.isArray(options)?"select":"input");
  if(Array.isArray(options))for(const opt of options)input.append(new Option(opt,opt));
  else{input.type=options;input.placeholder=placeholder;input.required=options==="text";}
  input.name=name;wrapper.append(input);form.append(wrapper);return input;
}
function submit(form,label,saveData){
  const b=node("button",label,"primary");form.append(b);
  form.onsubmit=async e=>{
    e.preventDefault();b.disabled=true;
    try{await saveData(Object.fromEntries(new FormData(form)));await refresh();renderPanel();}
    finally{b.disabled=false;}
  };
}
function renderPanel(){
  const panel=$("#panel"), heading=node("div",undefined,"heading");
  heading.append(node("h2",page));
  panel.replaceChildren(heading);panel.scrollTop=0;
  const form=node("form",undefined,"box");
  if(page==="Memory"){
    panel.append(node("p","Save facts you want AURA to use. Reusing a label replaces its current value."),form);
    const label=field(form,"Label","label","text","Goal");label.maxLength=50;
    const value=field(form,"Value","value","text","Learn Python");value.maxLength=400;
    submit(form,"Save",d=>api("/facts",d));
    for(const f of state.facts.filter(f=>f.active)){
      panel.append(row(f.label,f.value,button("Edit",()=>{
        label.value=f.label;value.value=f.value;value.focus();
      }),erase("facts",f.id)));
    }
    const previous=state.facts.filter(x=>!x.active);
    if(previous.length){
      const d=node("details",undefined,"box");d.append(node("summary","Earlier versions · "+previous.length));
      for(const f of previous)d.append(row(f.label,f.value+" · "+stamp(f.created),erase("facts",f.id)));
      panel.append(d);
    }
    panel.append(node("p","Deleting a current fact also clears its earlier versions. Delete related chats separately."));
  }else if(page==="Planner"){
    heading.append(button("Daily briefing",()=>{newChat();send("/brief");},"calendar","subtle"));
    panel.append(node("p","Dated items take priority. Keep AURA open for reminders. Times use "+zone+"."),form);
    const title=field(form,"Title","title","text","What do you want to do?");
    title.maxLength=220;title.parentNode.className="wide";
    field(form,"Type","kind",["task","goal","reminder"]);
    field(form,"Due locally","due","datetime-local");
    field(form,"Repeat","repeat",["none","daily","weekly"]);
    submit(form,"Add",d=>api("/tasks",{...d,due:d.due?Math.floor(new Date(d.due).getTime()/1000):null,zone}));
    const done=state.tasks.filter(x=>x.done).length;
    panel.append(node("h3",done+" of "+state.tasks.length+" completed"));
    for(const t of state.tasks){
      const check=node("input");check.type="checkbox";check.checked=!!t.done;
      check.setAttribute("aria-label","Complete "+t.title);
      check.onchange=async()=>{
        check.disabled=true;
        try{await api("/tasks/"+t.id,{done:check.checked},"PATCH");await refresh();}
        finally{renderPanel();}
      };
      const r=row(t.title,[t.kind,t.due?stamp(t.due):"",t.repeat==="none"?"":t.repeat].filter(Boolean).join(" · "),erase("tasks",t.id));
      r.prepend(check);r.classList.toggle("done",!!t.done);panel.append(r);
    }
  }else if(page==="Library"){
    heading.append(button("Upload file",()=>$("#file").click(),"plus","primary"));
    panel.append(node("p","Upload a text PDF, TXT or Markdown file up to 5 MB. Select Ask to focus a new chat on one file."));
    for(const d of state.docs)panel.append(row(d.name,stamp(d.created),button("Ask",()=>{
      newChat();selected=d.id;updateContext();$("#question").focus();
    },"chat","subtle"),erase("documents",d.id)));
  }else{
    const c=state.config;
    panel.append(node("p","Signed in as "+state.name+" · "+c.graph+" orchestration · "+(c.embedding?"Hybrid retrieval":"Keyword retrieval")));
    function setting(title,info,key,available=true){
      const input=node("input");input.type="checkbox";input.checked=!!preferences[key];
      input.disabled=!available;input.setAttribute("aria-label",title);
      input.onchange=async()=>{
        if(key==="notifications"&&input.checked){
          if(await Notification.requestPermission()!=="granted"){input.checked=false;notice("Notifications blocked.");}
        }
        preferences[key]=input.checked;save();renderPrefs();updateContext();
      };
      panel.append(row(title,info,input));
    }
    setting("AI answers",c.model?"Send messages, relevant memories, tasks, recent history and file excerpts to "+c.provider+" using "+c.model+".":"To enable, set AURA_BASE_URL and AURA_MODEL in .env, then restart.","model",!!c.model);
    setting("Speak replies","Use the speaker button to interrupt automatic playback.","speak");
    setting("Send dictation immediately","Skip transcript review after speaking. Suggested actions still require your approval.","automatic");
    setting("Server audio",c.stt||c.tts?"Use "+c.audio_provider+" for "+[c.stt?"recordings":"",c.tts?"spoken replies":""].filter(Boolean).join(" and ")+".":"Configure AURA_AUDIO_URL and speech models to use server audio.","audio",c.stt||c.tts);
    setting("Desktop reminders","Allow notifications for due items while this page stays open.","notifications","Notification" in window);
    const help=node("div",undefined,"box");
    help.append(node("h3","Voice & privacy"),
      node("p","Auto chooses the reply script from your text. For browser dictation, Auto listens in Indian English. Select Hindi or Telugu before speaking. Browser speech may contact your browser vendor."),
      node("p","Local tools use this server’s database. Keep private files on a trusted device. AI answers and audio have separate opt-ins."),
      node("p",c.wiki?"Use /wiki followed by a topic to send that search to Wikipedia.":"Wikipedia lookup is disabled on this server."));
    panel.append(help,button("Sign out",async()=>{
      cancelInput();stopAudio();await api("/logout",{});location.reload();
    },null,"subtle"));
  }
}
async function enter(data){
  state=data;
  preferences={...defaults,...JSON.parse(localStorage.getItem(prefKey())||"{}")};
  preferences.model=!!(preferences.model&&state.config.model);
  preferences.audio=!!(preferences.audio&&(state.config.tts||state.config.stt));
  $("#auth").hidden=true;$("#workspace").hidden=false;
  renderSidebar();renderPrefs();newChat();
}
for(const el of document.querySelectorAll("[data-icon]"))el.append(icon(el.dataset.icon));
for(const [name,glyph] of Object.entries(pages))$("nav").append(button(name,()=>show(name),glyph));
for(const b of document.querySelectorAll("[data-prompt]")){
  b.prepend(icon(b.dataset.tool)); b.onclick=()=>send(b.dataset.prompt);
}
animate($("#welcome"));animate($("#sphere"));
$("#switch").onclick=()=>{
  mode=mode==="join"?"login":"join";
  const join=mode==="join";
  $("#account .primary").textContent=join?"Create account":"Sign in";
  $("#joining").textContent=join?"Create your account":"Welcome back";
  $("#switch").textContent=join?"Already registered? Sign in":"New to AURA? Create account";
  $("#account input[type=password]").autocomplete=join?"new-password":"current-password";
};
$("#account").onsubmit=async e=>{
  e.preventDefault();const form=e.target;
  const action=$("#account .primary");action.disabled=true;
  try{
    await api("/auth/"+mode,Object.fromEntries(new FormData(form)));
    form.reset();await enter(await api("/state"));
  }finally{action.disabled=false;}
};
$("#newChat").onclick=newChat;
$("#profile").onclick=$("#mode").onclick=()=>show("Settings");
$("#menu").onclick=$("#scrim").onclick=()=>document.body.classList.toggle("open");
$("#language").onchange=e=>{preferences.lang=e.target.value;save();};
$("#speaker").onclick=()=>{
  preferences.speak=!preferences.speak;stopAudio();save();renderPrefs();
  notice(preferences.speak?"Spoken replies on":"Spoken replies off");
};
$("#orb").onclick=$("#mic").onclick=dictate;
$("#composer").onsubmit=e=>{e.preventDefault();send($("#question").value);};
$("#question").oninput=fit;
$("#question").onkeydown=e=>{
  if(e.key==="Enter"&&!e.shiftKey&&!e.isComposing){
    e.preventDefault();send(e.target.value);
  }
};
$("#attach").onclick=()=>$("#file").click();
$("#file").onchange=async e=>{
  const file=e.target.files[0];e.target.value="";
  if(!file||busy)return;
  if(file.size>5000000)return notice("Choose a file under 5 MB.");
  const data=new FormData();data.append("file",file);notice("Indexing…");
  const r=await api("/documents",data);await refresh();
  if(page==="Library")renderPanel();
  else{selected=r.id;updateContext();}
  notice("Indexed "+r.passages+" passages.");
};
setInterval(()=>{if(state)updateContext();},15000);
window.addEventListener("pagehide",()=>{cancelInput();stopAudio();});
try{ await enter(await api("/state")); }
catch(e){
  $("#auth").hidden=false;
  if(e.message!=="Please sign in.")notice(e.message);
}
