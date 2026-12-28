"use strict";
const pct = value => (value*100).toFixed(1)+"%";
const delta = value => {
  const rounded = +(value*100).toFixed(1);
  return (rounded>0?"+":"")+rounded.toFixed(1)+" 个百分点";
};
function wilson(k,n){
  const z=1.96, p=k/n, d=1+z*z/n;
  const center=(p+z*z/(2*n))/d;
  const half=z*Math.sqrt((p*(1-p)+z*z/(4*n))/n)/d;
  return pct(Math.max(0,center-half))+" – "+pct(Math.min(1,center+half));
}
function compare(data,bucket,ids,scope="all/any"){
  if(ids[0]===ids[1] || !ids.every(id=>bucket[id]?.n))return null;
  const pair=ids.map((id,i)=>{
    const item=bucket[id];
    return {...item,id,label:i?"B":"A",avg:(item.stars/item.n).toFixed(2),
      rate:item.low/item.n,interval:wilson(item.low,item.n)};
  });
  const topics=data.topics.map((t,i)=>{
    const rates=pair.map(p=>p.counts[i]/p.n);
    return {...t,i,rates,diff:rates[0]-rates[1]};
  }).sort((a,b)=>Math.abs(b.diff)-Math.abs(a.diff)||b.rates[0]-a.rates[0]);
  const warning=pair.some(p=>p.n<data.minimum)?"至少一款商品少于 "+data.minimum+" 条有效评论，样本较少，先补充数据再判断。":"";
  const annual=[];
  const overall=pair[0].rate-pair[1].rate;
  if(scope.startsWith("all/")){
    for(const key of Object.keys(data.groups||{}).sort()){
      if(!/^\d{4}\//.test(key)||key.split("/")[1]!==scope.split("/")[1])continue;
      const rows=ids.map(id=>data.groups[key][id]);
      if(!rows.every(p=>p?.n>=data.minimum))continue;
      const diff=rows[0].low/rows[0].n-rows[1].low/rows[1].n;
      annual.push({year:key.slice(0,4),values:rows.map(p=>p.low+"/"+p.n+" ("+pct(p.low/p.n)+")"),
        diff:delta(diff),reversed:overall*diff<0});
    }
  }
  const years=annual.filter(r=>r.reversed).map(r=>r.year).join("、");
  const variation="只列出两款商品各有至少 "+data.minimum+" 条有效评论的年份。"+
    (years?years+" 年的低星率高低顺序与全部年份相反。请结合各年样本量解读。":"");
  return {pair,topics,warning,annual,variation,scale:Math.max(0.01,...topics.flatMap(t=>t.rates))};
}
const method="只计入有正文的评论，保留重复记录。低星为 1–2 星，主题提及率为命中该主题的低星评论数除以全部有效评论数。主题按关键词匹配，可重叠，不能据此判断差评原因。按未舍入比例计算差值。低星率的 95% Wilson 区间只反映独立抽样假设下的不确定性，无法消除自选择偏差。";
function findings(model,t){
  const counts=model.pair.map((p,i)=>p.label+" "+p.counts[t.i]+"/"+p.n+"（"+pct(t.rates[i])+"）").join("，");
  const gap=counts+"，相差 "+delta(t.diff)+"（A − B）。";
  const next=model.warning || (Math.abs(t.diff)<0.0005?"该主题没有明显的数值差异，建议检查其他主题。":
    "优先复核 "+(t.diff>0?"A":"B")+" 的相关评论。"+t.action);
  return {gap,next};
}
function markdown(model,title,focus){
  const [a,b]=model.pair;
  const {gap,next}=findings(model,focus);
  const lines=["# ReviewMind 商品对比报告","",title,"",
    "| 商品 | 有效评论 | 平均星级 | 低星数 | 低星率 | 95% Wilson 区间 |",
    "| --- | ---: | ---: | ---: | ---: | --- |",
    ...model.pair.map(p=>["",p.label+" · "+p.id,p.n,p.avg,p.low,pct(p.rate),p.interval,""].join(" | ")),
    "","低星率差值（A − B）为 "+delta(a.rate-b.rate)+"。","",
    "## 复核主题 · "+focus.name,"",gap,"",next,"",
    "| 低星主题 | A 数量及占比 | B 数量及占比 | A − B |","| --- | ---: | ---: | ---: |"];
  for(const t of model.topics){
    lines.push(["",t.name,...model.pair.map((p,i)=>p.counts[t.i]+" · "+pct(t.rates[i])),delta(t.diff),""].join(" | "));
  }
  if(model.annual.length){
    lines.push("","## 各年低星率","",model.variation,"",
      "| 年份 | A 低星 / 有效评论 | B 低星 / 有效评论 | A − B |","| --- | ---: | ---: | ---: |");
    for(const row of model.annual)lines.push(["",row.year,...row.values,row.diff,""].join(" | "));
  }
  if(a.refs){
    lines.push("","## 原始行号（不含正文）","");
    for(const p of model.pair)lines.push("- "+p.label+" · "+(p.refs[focus.i].map(r=>"R"+r).join("、")||"无匹配"));
  }
  return [...lines,"","## 统计说明","",method,""].map(s=>s.trim()).join("\n");
}

function start(dataSets){
  const $=id=>document.getElementById(id);
  const node=(tag,text="",cls="")=>{
    const el=document.createElement(tag);
    el.className=cls; el.textContent=text;
    return el;
  };
  let data,model,focus,title;
  const selects=[$("first"),$("second")];
  const choices=(select,items,selected)=>{
    select.replaceChildren(...items.map(([value,label])=>Object.assign(node("option",label),{value})));
    select.value=selected||"";
  };
  function load(index){
    data=dataSets[index];
    $("toggle").hidden=dataSets.length<2;
    $("toggle").textContent=index?"返回真实汇总":"查看模拟原文";
    $("toggle").onclick=()=>load(index?0:1);
    $("verified").checked=false;
    const years=Object.keys(data.groups).filter(k=>k.endsWith("/any")&&k!=="all/any")
      .map(k=>k.split("/")[0]).sort().reverse();
    choices($("year"),[["all","全部年份"],...years.map(y=>[y,y+" 年"])],"all");
    filter(false);
  }
  const scope=()=>$("year").value+"/"+($("verified").checked?"verified":"any");
  function filter(preserve=true){
    const bucket=data.groups[scope()]||{};
    const ids=Object.keys(bucket).sort((a,b)=>bucket[b].n-bucket[a].n||a.localeCompare(b));
    const options=ids.map(id=>[id,id+" · "+bucket[id].n+" 条"]);
    const selected=selects.map(el=>preserve&&ids.includes(el.value)?el.value:null);
    const changed=preserve&&selected.some(id=>!id);
    selects.forEach((el,i)=>{
      if(!selected[i])selected[i]=ids.find(id=>!selected.includes(id));
      choices(el,options,selected[i]);
    });
    $("coverage").textContent=ids.length+" 款可选商品"+(data.public?" · 每款在当前范围至少 "+data.minimum+" 条":"");
    title=data.source+" · "+($("year").value==="all"?"全部年份":$("year").value+" 年")+
      ($("verified").checked?" · 仅已验证购买":" · 全部购买状态")+(data.public?" · 公开汇总":"");
    $("origin").textContent=title;
    draw(changed?"原选择在当前范围内不可用，已按评论量补选。":"");
  }
  function draw(message=""){
    const bucket=data.groups[scope()]||{};
    model=compare(data,bucket,selects.map(el=>el.value),scope());
    $("report").hidden=$("save").disabled=$("print").disabled=!model;
    if(!model){
      $("notice").textContent=Object.keys(bucket).length<2?"当前范围可比较的商品不足两款，请更换年份或取消筛选。":"请选择两款不同的商品。";
      return;
    }
    $("notice").textContent=message+model.warning;
    $("metrics").replaceChildren(...model.pair.map(p=>{
      const card=node("article","","card summary"), left=node("div"), right=node("div");
      const name=node("h2");
      name.append(node("b",p.label),node("span",p.id));
      left.append(name,node("p",p.n+" 条 · 均分 "+p.avg+" 星"));
      right.append(node("small",p.low+" 条低星"),node("strong",pct(p.rate)),node("small","95% 区间 "+p.interval));
      card.append(left,right);
      return card;
    }));
    const [a,b]=model.pair;
    $("method").textContent=method;
    $("history").hidden=!model.annual.length;
    $("variation").textContent=model.variation;
    $("annual").replaceChildren(...model.annual.map(row=>{
      const tr=node("tr","",row.reversed?"reversed":"");
      tr.append(...[row.year,...row.values,row.diff].map(value=>node("td",value)));
      return tr;
    }));
    $("topics").replaceChildren(...model.topics.map(t=>{
      const el=node("button","","topicRow"), bars=node("div");
      t.rates.forEach((rate,i)=>{
        const line=node("div","","rate"), track=node("div","","track"), bar=node("span");
        bar.style.width=pct(rate/model.scale);
        track.append(bar); line.append(node("span",i?"B":"A"),track,node("span",pct(rate)));bars.append(line);
      });
      el.append(node("span",t.name),bars,node("strong",delta(t.diff).replace(" 个百分点"," pp")));
      el.onclick=()=>show(t);
      return el;
    }));
    $("metrics").append(node("p","低星率差值（A − B）为 "+delta(a.rate-b.rate)+"。下方按主题提及率差值的绝对值排列，pp 表示百分点。","difference"));
    show(model.topics[0]);
  }
  function show(t){
    focus=t;
    Array.from($("topics").children).forEach((el,i)=>el.setAttribute("aria-pressed",String(t===model.topics[i])));
    $("badge").textContent=t===model.topics[0]?"绝对差值最大（含并列）":"当前选择";
    $("focus").textContent=t.name;
    const {gap,next}=findings(model,t);
    $("gap").textContent=gap;
    $("action").textContent=next;
    const list=$("examples");
    list.replaceChildren();
    if(data.public){
      list.append(node("p","公开版仅展示汇总数据。点击上方「查看模拟原文」体验证据核对，真实原文可在本机完整版查看。"));
      return;
    }
    list.append(node("p","每款最多展示两条不同正文，按源文件顺序选取。打印将包含这些原文。"));
    for(const p of model.pair){
      if(!p.refs[t.i].length)list.append(node("p",p.label+" · 没有匹配的低星评论。"));
      for(const ref of p.refs[t.i]){
        const e=data.evidence[ref], box=node("article");
        box.append(node("small",p.label+" · R"+ref+" · "+e.date+" · "+e.rating+" 星"),node("p",e.text));
        list.append(box);
      }
    }
  }
  $("year").onchange=$("verified").onchange=()=>filter();
  for(const el of selects)el.onchange=()=>draw();
  $("swap").onclick=()=>{
    const [a,b]=selects;
    [a.value,b.value]=[b.value,a.value];
    draw();
  };
  $("print").onclick=()=>window.print();
  $("save").onclick=()=>{
    const blob=new Blob([markdown(model,title,focus)],{type:"text/markdown;charset=utf-8"});
    const link=node("a");
    link.href=URL.createObjectURL(blob);
    link.download="ReviewMind-"+model.pair.map(p=>p.id).join("-")+"-"+scope().replace("/","-")+".md";
    link.click();
    setTimeout(()=>URL.revokeObjectURL(link.href),1000);
  };
  load(0);
}
if(typeof module!=="undefined" && module.exports)module.exports={compare,wilson,markdown,findings};
else if(globalThis.PRODUCT_DATA)start(globalThis.PRODUCT_DATA);
else fetch("/api/benchmarks").then(r=>{
  if(!r.ok)throw Error();
  return r.json();
}).then(data=>start([data])).catch(()=>{
  document.getElementById("origin").textContent="读取失败，请检查数据文件和本机服务后刷新。";
});
