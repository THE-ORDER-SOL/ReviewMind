"use strict";
const $=id=>document.getElementById(id);
const fmt=n=>n.toLocaleString("en-US");
const pct=(n,d=1)=>d?(100*n/d).toFixed(1)+"%":"—";
const escapeText=s=>String(s).replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;").replaceAll('"',"&quot;");
const icon=path=>'<svg class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="'+path+'"/></svg>';
const paths=[
  "M5 4h14a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H9l-6 4V6a2 2 0 0 1 2-2ZM8 9h8M8 13h5",
  "M12 2l3 6.6 7 .9-5.1 5 1.3 7-6.2-3.4-6.2 3.4 1.3-7-5.1-5 7-.9Z",
  "M3 10h4v11H3zM7 10l5-7a2 2 0 0 1 3 2l-1 4h5a2 2 0 0 1 2 2l-2 8q0 2-3 2H7",
  "M12 3a9 9 0 1 1 0 18 9 9 0 0 1 0-18M12 8v5M12 16v.3"
];
$("import").insertAdjacentHTML("afterbegin",icon("M12 16V3m-5 5 5-5 5 5M4 15v5h16v-5"));
$("export").insertAdjacentHTML("afterbegin",icon("M12 3v13m-5-5 5 5 5-5M4 15v5h16v-5"));
const colors=["#3455ec","#f1a120","#0ba684","#f47952"];
const titles={home:"评论概览",reviews:"评论检索",metrics:"基线评估",compare:"模型对比"};
const report=MODEL.report;
const builtIn=globalThis.AMAZON?AMAZON.map(normalize):demo();
if(report&&globalThis.AMAZON)report.test_ids.forEach((id,i)=>{
  builtIn[id].test=true;
  if(MODEL.paired)builtIn[id].pair=[MODEL.paired.baseline[i],MODEL.paired.distilbert[i]];
});
const initial=globalThis.AMAZON?"Amazon Reviews 2023  ·  Subscription Boxes":"模拟数据  ·  订阅盒样例";
let rows,source,page="home",pageNum=0,subset=[],summary,topic="",mode="",query="",sent="";
function options(id,items){
  $(id).innerHTML=items.map(([value,name])=>'<option value="'+escapeText(value)+'">'+escapeText(name)+'</option>').join("");
}
function loadData(data,name){
  rows=data;source=name;
  rows.sort((a,b)=>b.date.localeCompare(a.date));
  const catalog=new Map();
  for(const r of rows)catalog.set(r.product,(catalog.get(r.product)||0)+1);
  options("product",[["","全部商品 ("+fmt(catalog.size)+")"],...Array.from(catalog).sort((a,b)=>b[1]-a[1]).map(([p,n])=>[p,p+" ("+n+")"])]);
  options("period",[["","全部时间"],...Array.from(new Set(rows.map(r=>r.date.slice(0,4)).filter(Boolean))).map(y=>[y,y+" 年"])]);
  $("verified").checked=false;
  go("home");
}
function statCards(values){
  return '<div class="stats">'+values.map(([title,value,note],i)=>'<div class="card stat" style="--hue:'+colors[i]+';--pale:'+colors[i]+'17"><div><span>'+title+'</span><b>'+value+'</b><small>'+note+'</small></div>'+icon(paths[i])+'</div>').join("")+'</div>';
}
function trend(months){
  if(!months.length)return '<div class="empty">没有可用的日期信息</div>';
  const bins=new Map();
  const annual=months.length>36;
  for(const m of months){
    const k=annual?m.m.slice(0,4)+" Q"+(Math.ceil(Number(m.m.slice(-2))/3)):m.m;
    const b=bins.get(k)||{k,n:0,low:0};
    b.n+=m.n;b.low+=m.low;bins.set(k,b);
  }
  const data=Array.from(bins.values()),mx=Math.max(...data.map(b=>b.n));
  const tick=Math.pow(10,Math.floor(Math.log10(mx)))/2;
  const max=Math.ceil(mx/4/tick)*tick*4;
  const step=585/data.length,w=Math.min(50,step*.57);
  let bars="",points=[],labels="";
  for(let i=0;i<=4;i++){
    const y=192-43*i;
    bars+='<path d="M44 '+y+'h585" stroke="#e3e9f4" stroke-dasharray="3 4"/><text x="36" y="'+(y+4)+'" text-anchor="end">'+(i*max/4)+'</text>';
  }
  data.forEach(({k,n,low},i)=>{
    const x=44+step*(i+.5),h=172*n/max,y=192-172*low/max;
    bars+='<rect class="bar" rx="3" x="'+(x-w/2)+'" y="'+(192-h)+'" width="'+w+'" height="'+h+'" fill="#5475f8"><title>'+k+' · '+n+' 条评论 · '+low+' 条低星</title></rect>';
    points.push(x+","+y);
    if(i%Math.ceil(data.length/6)===0)labels+='<text x="'+x+'" y="218" text-anchor="middle">'+k+'</text>';
  });
  return '<svg role="img" aria-label="按'+(annual?"季度":"月")+'统计评论数量与低星评论数量" class="chart" viewBox="0 0 650 226">'+bars+'<polyline points="'+points.join(" ")+'" stroke="#fa8056" stroke-linejoin="round" stroke-width="3" fill="none"/>'+points.map(s=>{
    const [x,y]=s.split(",");return '<circle cx="'+x+'" cy="'+y+'" r="3.3" fill="#fa8056" stroke="white"/>';
  }).join("")+labels+'</svg>';
}
function breakdown(s){
  let key="",edges=[],offset=0;
  for(const [k,c] of [["pos","#3455ec"],["neu","#20baa5"],["neg","#fa8056"],["unk","#a7b2c6"]]){
    const n=s.sentiments[k],next=offset+n/s.n*100;
    if(!n&&k==="unk")continue;
    edges.push(c+" "+offset+"% "+next+"%");
    offset=next;
    key+='<div class="row"><span><i style="background:'+c+'"></i>'+label[k]+'</span><b>'+fmt(n)+'</b><small>'+pct(n,s.n)+'</small></div>';
  }
  return '<div class="ring"><div class="donut" style="background:conic-gradient('+edges.join(",")+')"><div class="hole"><b>'+pct(s.sentiments.pos,s.n)+'</b><small>正面占比</small></div></div><div class="breakdown">'+key+'</div></div>';
}
function home(){
  const s=summary;
  if(!s.n)return '<div class="card empty">此条件下没有评论，请重置筛选。</div>';
  const good=subset.filter(r=>r.rating>=4).length;
  const stats=statCards([["评论总数",fmt(s.n),fmt(new Set(subset.map(r=>r.product)).size)+" 个商品"],
    ["平均星级",s.mean.toFixed(2),"满分 5 星"],["好评率",pct(good,s.n),fmt(good)+" 条 · 4–5 星"],["低星率",pct(s.low,s.n),fmt(s.low)+" 条 · 1–2 星"]]);
  const links=s.counts.map(({name,n})=>'<button class="topic" data-topic="'+name+'"><span>'+name+'</span><span class="track"><span class="fill" style="width:'+n/s.low*100+'%"></span></span><b>'+fmt(n)+'</b><small>'+pct(n,s.low)+'</small></button>').join("");
  const advice=s.counts.filter(t=>t.name!=="其他").slice(0,3).map(t=>'<div class="advice"><div class="row"><h3>'+t.name+'</h3><button class="link" data-topic="'+t.name+'">'+fmt(t.n)+' 条原文 →</button></div><p>'+t.action+'</p></div>').join("");
  return stats+'<div class="grid"><section class="card"><div class="row"><h2>评论趋势</h2><div class="legend"><span><i style="background:#5475f8"></i>全部评论</span><span><i style="background:#fa8056"></i>低星评论</span></div></div>'+trend(s.months)+'<p class="note">按'+(s.months.length>36?"季度":"月")+'统计有日期的评论，仅显示有记录的时段。</p></section>'+
    '<section class="card"><div class="row"><h2>文本情感分布</h2><span class="tag">模型预测</span></div>'+breakdown(s)+'<p class="note">只分析正文，未命中词表时标记为未识别。'+(MODEL.demo?"当前为演示模型。":"含训练样本，效果请查看独立测试集。")+'</p></section></div>'+
    '<div class="grid"><section class="card"><div class="row"><h2>低星评论主题</h2><button class="link" data-mode="low">查看全部 →</button></div>'+(links||'<p>没有低星评论。</p>')+'<p class="note">按关键词匹配，分母为全部低星评论。一条可涉及多个主题，点击查看原文。</p></section>'+
    '<section class="card"><div class="row"><h2>改进建议</h2><small>按提及量排序</small></div>'+(advice||'<p>暂无明确主题，请查阅原文。</p>')+'</section></div>';
}
function metrics(){
  if(!report)return '<section class="card"><h2>演示模型 · '+MODEL.samples+' 条手写样例</h2><p>运行 python build.py 可加载 Amazon Reviews 2023，训练真实模型并生成独立测试报告。导入评论只做预测。</p></section>';
  const a=report.scores,classes=MODEL.classes;
  const stats=statCards([["训练集",fmt(MODEL.samples),"去重后分层抽样 80%"],["测试集",fmt(report.size),"分层留出 20%"],["准确率",pct(a.accuracy),"多数类基线 "+pct(report.majority)],["Macro-F1",a["macro avg"]["f1-score"].toFixed(4),"三个类别等权平均"]]);
  const table=classes.map(k=>'<tr><td>'+label[k]+'</td>'+["precision","recall","f1-score"].map(m=>'<td>'+a[k][m].toFixed(3)+'</td>').join("")+'<td>'+a[k].support+'</td></tr>').join("");
  const matrix=report.matrix.map((line,i)=>'<tr><td>'+label[classes[i]]+'</td>'+line.map((n,j)=>'<td class="'+(i===j?"diag":"")+'">'+n+'</td>').join("")+'</tr>').join("");
  return stats+'<div class="grid"><section class="card"><h2>各类预测表现</h2><table><tr><th>星级标签</th><th>精确率</th><th>召回率</th><th>F1</th><th>条数</th></tr>'+table+'</table><p>未识别按错误计入总数。3 星可能包含褒贬混合的评价。建议优先复核中性样本。</p></section><section class="card"><h2>混淆矩阵</h2><table><tr><th>标签 / 预测</th><th>负面</th><th>中性</th><th>正面</th><th>未识别</th></tr>'+matrix+'</table>'+(rows===builtIn?'<button class="link" data-mode="error">查看测试集分歧样本 →</button>':'<p>恢复内置数据后可查看分歧样本。</p>')+'</section></div>'+
    '<section class="card"><h2>实验口径</h2><p>Amazon Reviews 2023 · Subscription Boxes。按清洗后的文本去重，用星级作为近似标签。1–2 星为负面，3 星为中性，4–5 星为正面。仅使用正文训练 TF-IDF + 逻辑回归，随机种子 42。</p><p>测试集与训练集可包含相同商品或用户。这里的指标不代表跨商品、跨时间或其他品类的泛化能力。报告固定对应内置模型，与筛选和外部文件无关。</p></section>';
}
function compare(){
  const b=globalThis.BENCHMARK;
  if(!b)return '<div class="card empty">尚未加载对比结果</div>';
  const lr=b.baseline,deep=b.distilbert;
  const delta=(x,y)=>((x-y)>0?"+":"")+((x-y)*100).toFixed(2)+" 个百分点";
  const stats=statCards([["DistilBERT 准确率",(deep.accuracy*100).toFixed(2)+"%",delta(deep.accuracy,lr.accuracy)],
    ["Macro-F1",deep.macro.toFixed(4),"逻辑回归 "+lr.macro.toFixed(4)],
    ["中性 F1",deep.classes.neu["f1-score"].toFixed(4),"逻辑回归 "+lr.classes.neu["f1-score"].toFixed(4)],
    ["测试集",fmt(b.test),"两个模型共享样本"]]);
  const groups=[["准确率",lr.accuracy,deep.accuracy],["Macro-F1",lr.macro,deep.macro],
    ...["neg","neu","pos"].map(k=>[label[k]+" F1",lr.classes[k]["f1-score"],deep.classes[k]["f1-score"]])];
  const bars=groups.map(([name,l,d])=>'<div class="paired"><b>'+name+'</b><div>'+
    [l,d].map((v,i)=>'<div class="line"><span class="track"><span class="fill" style="width:'+v*100+'%;background:'+(i?"#3557eb":"#98b5c7")+'"></span></span>'+v.toFixed(4)+'</div>').join("")+'</div></div>').join("");
  const history=b.history.map(h=>'<tr class="'+(h.epoch===b.best_epoch?"diag":"")+'"><td>'+h.epoch+'</td><td>'+h.train_loss.toFixed(3)+'</td><td>'+pct(h.val_accuracy)+'</td><td>'+h.val_macro.toFixed(4)+'</td></tr>').join("");
  const matrix=deep.matrix.map((line,i)=>'<tr><td>'+["负面","中性","正面"][i]+'</td>'+line.slice(0,3).map((n,j)=>'<td class="'+(i===j?"diag":"")+'">'+n+'</td>').join("")+'</tr>').join("");
  const canInspect=MODEL.paired&&rows===builtIn;
  return stats+'<div class="grid"><section class="card"><div class="row"><h2>同一测试集上的表现</h2><div class="legend"><span><i style="background:#98b5c7"></i>逻辑回归</span><span><i></i>DistilBERT</span></div></div>'+bars+'</section>'+
    '<section class="card"><h2>验证集选模</h2><table><tr><th>轮次</th><th>训练损失</th><th>准确率</th><th>Macro-F1</th></tr>'+history+'</table><p>按验证集 Macro-F1 最高值选择第 '+b.best_epoch+' 轮，再用选定权重评估测试集。</p><p>训练 '+fmt(b.train)+' 条，验证 '+fmt(b.val)+' 条。最长 '+b.max_length+' 个 token，每批 '+b.batch+' 条。</p></section></div>'+
    '<div class="grid"><section class="card"><h2>DistilBERT 混淆矩阵</h2><table><tr><th>星级标签 / 预测</th><th>负面</th><th>中性</th><th>正面</th></tr>'+matrix+'</table>'+
    (canInspect?'<div class="actions"><button data-mode="improved">仅深度模型命中</button><button data-mode="regressed">仅基线命中</button><button data-mode="bothWrong">两者均未命中</button></div>':'<p>逐条预测仅在本地训练后生成的内置数据中可查。</p>')+'</section>'+
    '<section class="card"><h2>如何理解这些数字</h2><p>实验固定使用订阅盒英文评论，按正文去重并分层划分。星级是近似情感标签，模型只读正文。训练集和测试集可能包含同一商品或用户。</p><p>为留出验证集，这里重新训练了逻辑回归。首页、外部导入及基线评估仍使用第一版模型。此页展示独立实验，切换文件不会改变指标。</p></section></div>';
}
function pairMatches(r,filter){
  if(!r.pair)return false;
  const actual=byStars(r.rating),left=r.pair[0]===actual,right=r.pair[1]===actual;
  return filter==="improved"?!left&&right:filter==="regressed"?left&&!right:!left&&!right;
}
const pairModes=[["improved","仅深度模型命中"],["regressed","仅基线命中"],["bothWrong","两者均未命中"]];
function isPair(){return pairModes.some(([k])=>k===mode);}
function searchPanel(){
  return '<section class="card"><div class="actions"><input class="search" id="query" placeholder="搜索评论或商品编号" aria-label="搜索评论或商品编号"><select id="mode" aria-label="筛选评论"></select><select id="sent" aria-label="筛选预测结果"></select><select id="topic" aria-label="筛选主题"></select></div><div id="results"></div></section>';
}
function results(){
  const key=query.toLowerCase();
  const paired=isPair();
  const found=subset.filter(r=>(!sent||(paired?r.pair?.[1]:r.sent)===sent)&&(!topic||r.tags.includes(topic))&&
    (!mode||(paired?pairMatches(r,mode):mode==="low"?r.rating<=2:mode==="error"?r.test&&r.sent!==byStars(r.rating):r.sent!=="unk"&&r.sent!==byStars(r.rating)))&&
    (!key||r.text.toLowerCase().includes(key)||r.product.toLowerCase().includes(key)));
  const pages=Math.max(1,Math.ceil(found.length/10));
  pageNum=Math.max(0,Math.min(pageNum,pages-1));
  const badge=(title,k)=>'<span class="tag '+k+'">'+title+' · '+label[k]+'</span>';
  const list=found.slice(pageNum*10,pageNum*10+10).map(r=>{
    const predictions=paired?badge("星级标签",byStars(r.rating))+badge("逻辑回归",r.pair[0])+badge("DistilBERT",r.pair[1]):badge("预测",r.sent);
    return '<article class="review"><div class="row"><div class="line"><b>'+escapeText(r.product)+'</b><span class="stars">'+"★".repeat(r.rating)+"☆".repeat(5-r.rating)+'</span><small>'+r.date+(r.verified?" · 已验证购买":"")+'</small></div><div class="compare-badges">'+predictions+'</div></div><p>'+escapeText(r.text||"（无正文）")+'</p><small>'+r.tags.join(" / ")+(r.test?" · 测试集":"")+'</small></article>';
  }).join("");
  $("sent").setAttribute?.("aria-label",paired?"筛选 DistilBERT 预测":"筛选基线预测");
  if($("sent").options)$("sent").options[0].textContent=paired?"DistilBERT 情感":"全部情感";
  $("results").innerHTML='<div class="row pager"><b>'+fmt(found.length)+' 条匹配</b><div class="actions"><button id="prev" '+(pageNum?"":"disabled")+'>上一页</button><small>'+(pageNum+1)+' / '+pages+'</small><button id="next" '+(pageNum+1>=pages?"disabled":"")+'>下一页</button></div></div>'+(list||'<div class="empty">没有匹配的评论，请调整筛选条件。</div>');
  $("prev").onclick=()=>{pageNum--;results();};$("next").onclick=()=>{pageNum++;results();};
}
function clearFilters(){
  $("product").value=$("period").value="";
  $("verified").checked=false;
}
function go(next,filter="",tag=""){
  page=next;mode=filter;topic=tag;query=sent="";pageNum=0;
  if(mode==="error"||isPair())clearFilters();
  render();window.scrollTo(0,0);
}
function render(){
  subset=rows.filter(r=>(!$("product").value||r.product===$("product").value)&&r.date.startsWith($("period").value)&&(!$("verified").checked||r.verified));
  summary=summarize(subset);
  document.querySelectorAll("nav button").forEach(b=>b.classList.toggle("on",b.dataset.view===page));
  $("filters").hidden=page==="metrics"||page==="compare";
  $("title").textContent=titles[page];
  $("source").textContent=page==="metrics"?"TF-IDF + Logistic Regression  ·  三分类":source+"  ·  "+(MODEL.demo?"样例模型":"英文订阅盒模型");
  if(page==="compare")$("source").textContent="Amazon Reviews 2023  ·  Subscription Boxes  /  V2 实验";
  $("view").innerHTML=page==="home"?home():page==="metrics"?metrics():page==="compare"?compare():searchPanel();
  if(page==="reviews"){
    options("mode",[["","全部星级"],["low","仅低星评论"],["diff","预测与星级不一致"],...(report&&rows===builtIn?[["error","测试集分歧"]]:[]),...(MODEL.paired&&rows===builtIn?pairModes:[])]);
    options("sent",[["","全部情感"],...Object.entries(label)]);
    options("topic",[["","全部主题"],...topics.map(([t])=>[t,t])]);
    for(const [k,v] of Object.entries({mode,sent,topic,query})){
      $(k).value=v;
      $(k).oninput=()=>{mode=$("mode").value;sent=$("sent").value;topic=$("topic").value;query=$("query").value;pageNum=0;results();};
    }
    results();
  }
}
document.addEventListener("click",e=>{
  const b=e.target.closest("button");if(!b)return;
  if(b.dataset.view)go(b.dataset.view);
  if(b.dataset.topic)go("reviews","low",b.dataset.topic);
  if(b.dataset.mode)go("reviews",b.dataset.mode);
});
for(const id of ["product","period","verified"])$(id).onchange=()=>{pageNum=0;render();};
$("reset").onclick=()=>{clearFilters();go(page);};
$("export").onclick=()=>window.print();
$("import").onclick=()=>{$("message").textContent="";$("dialog").showModal();};
$("close").onclick=()=>$("dialog").close();
$("restore").onclick=()=>{loadData(builtIn,initial);$("dialog").close();};
$("choose").onclick=()=>$("file").click();
$("file").onchange=async e=>{
  const file=e.target.files[0];if(!file)return;
  $("choose").disabled=true;$("message").textContent="正在本地解析…";
  try{
    const data=await parseFile(file);
    loadData(data.rows,file.name+(data.limited?" · 已截取前 20,000 条":"")+(data.skipped?" · 跳过 "+data.skipped+" 条":""));
    $("dialog").close();
  }catch(err){$("message").textContent="导入失败。"+err.message;}
  finally{e.target.value="";$("choose").disabled=false;}
};
loadData(builtIn,initial);
if(globalThis.location?.hash==="#compare")go("compare");
