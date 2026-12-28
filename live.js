"use strict";
(()=>{
const $=id=>document.getElementById(id);
const examples=["I love the quality and would order again.","It was okay, somewhat disappointing but still useful.","Not a great starter box\nA great starter box"];
const colors={pos:"#0aa684",neu:"#7586a5",neg:"#ee7650"};
const keys=["pos","neu","neg"];
const percent=n=>(100*n).toFixed(2)+"%";
let ready=false, busy=false, user=null, saved=[], next=null, rows=[], register=false, historyRequest=0;
const el=(tag,cls="",text="")=>{
  const node=document.createElement(tag);
  node.className=cls;node.textContent=text;return node;
};
function button(title,fn){
  const b=el("button","link",title);b.onclick=fn;return b;
}
async function api(url,payload,method){
  const opts=payload?{method:method||"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(payload)}:{};
  const r=await fetch("/api/"+url,opts);
  if(r.status===204)return null;
  const data=await r.json().catch(()=>({}));
  if(!r.ok){
    if(r.status===401&&!data.error)setUser(null);
    throw Error(data.error||({401:"登录已过期，请重新登录",413:"请求过大，请缩短评论"}[r.status]||"服务不可用，请重新启动 ReviewMind。"));
  }
  return data;
}
const lines=()=>$("texts").value.split(/\r?\n/).map(x=>x.trim()).filter(Boolean);
function idle(){
  $("reading").innerHTML='<div class="idle"><svg viewBox="0 0 150 95" aria-hidden="true"><circle cx="75" cy="48" r="46" fill="#f1f4ff"/><rect x="23" y="18" width="104" height="60" rx="12" fill="white" stroke="#d1dbfa" stroke-width="2"/><path d="M39 35h49M39 48h27M39 61h69" fill="none" stroke-width="7" stroke-linecap="round" stroke="#6d8af6"/><circle cx="118" cy="20" r="15" fill="#22b899"/><path d="m112 20 4 4 8-8" fill="none" stroke="white" stroke-width="3"/></svg><h3>等待分析</h3><p>选择「否定句对照」，看看一个 not 如何影响判断。</p></div>';
}
function resetOutput(){
  rows=[];$("feedback").textContent="";$("batch").hidden=true;$("records").replaceChildren();idle();
  $("count").textContent=lines().length+" / 200 条";
}
function lock(active){
  busy=active;
  for(const node of document.querySelectorAll("#studio button,#studio textarea,header button"))node.disabled=active;
  $("run").disabled=active||!ready;$("save").disabled=active||!user;
  $("run").textContent=active?"处理中…":"开始分析 →";
}
function setUser(name){
  user=name;$("account").textContent=name||"登录 / 注册";
  $("save").disabled=busy||!name;$("save").checked=false;
  historyRequest++;saved=[];next=null;$("past").replaceChildren();$("more").hidden=true;
}
function show(r,index){
  const headline=el("div","row");
  const title=el("b","headline",label[r.label]+"情感");
  title.style.color=colors[r.label];
  headline.append(title,el("small","",index==null?"已保存的结果":"第 "+(index+1)+" 条 / 共 "+rows.length+" 条"));
  const panel=$("reading");panel.replaceChildren(headline,el("div","quote",r.text));
  for(const k of keys){
    const scale=el("div","scale"),track=el("div","track"),fill=el("div","fill");
    fill.style.width=100*r.scores[k]+"%";fill.style.background=colors[k];
    track.append(fill);scale.append(el("span","",label[k]),track,el("b","",percent(r.scores[k])));panel.append(scale);
  }
  if(r.scores[r.label]<0.6)panel.append(el("small","warn","最高得分低于 60%，建议结合原文复核。"));
  document.querySelectorAll("#records .entry").forEach((node,i)=>node.classList.toggle("selected",i===index));
}
function renderEntry(r,idx,history){
  const line=el("div","row entry"),body=el("div","words",r.text);
  const caption=(history?new Date(r.created).toLocaleString()+" · ":"")+keys.map(k=>label[k]+" "+percent(r.scores[k])).join("   /   ");
  body.append(el("small","",caption));line.append(body,el("span","tag "+r.label,label[r.label]));
  line.append(button(history?"重新填入":"查看",()=>{
    if(history){switchTab(false);$("texts").value=r.text;resetOutput();show(r,null);}
    else show(r,idx);
    $("reading").scrollIntoView({block:"center",behavior:"smooth"});
  }));
  if(history)line.append(button("删除",async()=>{
    if(!confirm("确认从当前账号删除这条记录？"))return;
    try{await api("history/"+r.id,{},"DELETE");await getHistory();}
    catch(e){$("historyStatus").textContent=e.message;}
  }));
  return line;
}
function renderBatch(){
  $("batch").hidden=!rows.length;
  $("records").replaceChildren(...rows.map((r,i)=>renderEntry(r,i,false)));
  $("summary").replaceChildren(...keys.map(k=>el("span","tag "+k,label[k]+" "+rows.filter(r=>r.label===k).length+" 条")));
  if(rows.length)show(rows[0],0);
}
$("run").onclick=async()=>{
  if(busy||!ready)return;
  const texts=lines(),save=$("save").checked;
  const bad=texts.findIndex(t=>t.length>4000||!/[a-zA-Z]/.test(t));
  if(!texts.length||texts.length>200){$("feedback").textContent="请输入 1–200 条评论。";return;}
  if(bad!==-1){$("feedback").textContent="第 "+(bad+1)+" 条需包含英文且不超过 4,000 字符。";return;}
  resetOutput();lock(true);
  const start=performance.now();
  try{
    for(let i=0;i<texts.length;i+=16){
      $("reading").replaceChildren(el("h3","","正在分析 "+i+" / "+texts.length),el("p","","首次运行需要加载本地模型，请稍候。"));
      const data=await api("predict",{texts:texts.slice(i,i+16),save});
      rows.push(...data.results);
    }
    $("feedback").textContent="已完成 "+rows.length+" 条 · "+((performance.now()-start)/1000).toFixed(2)+" 秒"+(save?" · 已保存":" · 未保存");
  }catch(e){
    $("feedback").textContent=e.message+(rows.length?" 已完成 "+rows.length+" 条"+(save?"并保存。":"。"):"");
    if(!rows.length)idle();
  }finally{renderBatch();lock(false);}
};
$("texts").oninput=resetOutput;
$("clear").onclick=()=>{$("texts").value="";resetOutput();$("texts").focus();};
document.querySelectorAll("[data-example]").forEach(b=>b.onclick=()=>{$("texts").value=examples[b.dataset.example];resetOutput();});
$("upload").onclick=()=>$("file").click();
$("file").onchange=async e=>{
  const f=e.target.files[0];if(!f)return;
  lock(true);
  try{
    const parsed=await parseFile(f,true);
    const valid=parsed.rows.map(r=>r.text.replace(/[\r\n]+/g," ").trim()).filter(t=>/[a-zA-Z]/.test(t)&&t.length<=4000);
    if(!valid.length)throw Error("没有可用于英文模型的评论");
    $("texts").value=valid.slice(0,200).join("\n");resetOutput();
    $("feedback").textContent="读入 "+lines().length+" 条。"+(valid.length>200||parsed.limited?"只保留前 200 条合格评论。":"")+
      "跳过 "+(parsed.skipped+parsed.rows.length-valid.length)+" 条无效或超长记录。";
  }catch(err){$("feedback").textContent=err.message;}
  finally{e.target.value="";lock(false);}
};
$("download").onclick=()=>{
  const url=URL.createObjectURL(new Blob([JSON.stringify(rows,null,2)],{type:"application/json"}));
  const a=el("a");a.href=url;a.download="ReviewMind-results.json";a.click();setTimeout(()=>URL.revokeObjectURL(url),500);
};
function auth(mode=false){
  register=mode;$("authTitle").textContent=user||(mode?"创建本地账号":"登录本地账号");
  $("credentials").hidden=!!user;$("profile").hidden=!user;
  $("authInfo").textContent="仅用于本机历史记录，请使用新密码。";
  $("submit").textContent=mode?"创建并登录":"登录";$("switch").textContent=mode?"已有账号，去登录":"创建账号";
  $("password").autocomplete=mode?"new-password":"current-password";
  if(!$("auth").open)$("auth").showModal();
}
$("account").onclick=()=>auth();$("switch").onclick=()=>auth(!register);
$("close").onclick=()=>$("auth").close();
$("auth").onclose=()=>{$("password").value="";};
$("credentials").onsubmit=async e=>{
  e.preventDefault();$("submit").disabled=true;
  try{
    const data=await api(register?"register":"login",{name:$("username").value.trim(),password:$("password").value});
    setUser(data.user);$("auth").close();if(!$("history").hidden)getHistory();
  }catch(err){$("authInfo").textContent=err.message;}
  finally{$("submit").disabled=false;}
};
$("logout").onclick=async()=>{
  try{await api("logout",{});setUser(null);$("auth").close();$("texts").value="";resetOutput();switchTab(false);}
  catch(err){alert(err.message);}
};
async function getHistory(append=false){
  if(!user){$("historyStatus").textContent="登录后可以查看保存的评论。";auth();return;}
  const ticket=++historyRequest;
  $("historyStatus").textContent="加载中…";$("more").hidden=true;
  try{
    const page=await api("history"+(append&&next?"?before="+next:""));
    if(ticket!==historyRequest)return;
    saved=append?saved.concat(page.items):page.items;next=page.next;
    $("past").replaceChildren(...saved.map((r,i)=>renderEntry(r,i,true)));
    $("more").hidden=!next;$("historyStatus").textContent=saved.length?"已显示 "+saved.length+" 条":"暂无保存记录。分析前勾选「保存到我的历史」即可。";
  }catch(err){$("historyStatus").textContent=err.message;}
}
function switchTab(history){
  $("studio").hidden=history;$("history").hidden=!history;
  $("analyzeTab").classList.toggle("on",!history);$("historyTab").classList.toggle("on",history);
  if(history)getHistory();
}
$("historyTab").onclick=()=>switchTab(true);$("analyzeTab").onclick=()=>switchTab(false);
$("more").onclick=()=>getHistory(true);$("reload").onclick=()=>getHistory();
resetOutput();
api("status").then(data=>{
  ready=data.ready;setUser(data.user);$("run").disabled=!ready;
  $("noModel").hidden=ready;
  $("status").textContent=ready?"●  本地模型可用":"未找到微调权重，请先完成 V2 训练";
  $("status").classList.toggle("off",!ready);
}).catch(()=>{$("status").textContent="服务未连接，请运行启动脚本";$("status").classList.add("off");});
})();
