"use strict";
(()=>{
  const $=id=>document.getElementById(id);
  const scopes={low:"1–2 星",middle:"3 星",high:"4–5 星",all:"全部星级"};
  const fmt=n=>n.toLocaleString("zh-CN");
  let last=null,config=null,context=null;
  const history=[];
  function reset(){
    last=null;context=null;history.length=0;
    $("history").replaceChildren();$("verified").checked=false;
    $("generate").checked=false;$("output").hidden=true;$("export").disabled=true;
  }
  function remember(turn,question,data){
    context=turn;
    $("year").value=turn.year;$("scope").value=turn.scope;
    $("product").value=turn.product;$("verified").checked=turn.verified;
    history.push({question,filters:turn.summary,terms:turn.keywords,total:data.total,matches:data.matches});
    if(history.length>6)history.shift();
    $("history").replaceChildren(...history.slice().reverse().map(item=>{
      const card=node("div","turn");
      card.append(node("strong","",item.question+"　"+item.matches+" / "+item.total+" 条"),
        node("p","",item.filters),node("small","","检索词 · "+item.terms));
      return card;
    }));
  }
  function node(tag,cls="",text=""){
    const n=document.createElement(tag);n.className=cls;n.textContent=text;return n;
  }
  function refs(parent,ids){
    for(const id of ids){
      const a=node("a","cite","R"+id);a.href="#r"+id;parent.append(a);
    }
  }
  function render(query,data){
    $("output").hidden=false;
    $("asked").textContent=query.question;
    $("method").textContent=data.mode==="generated"?(data.generator||"生成摘要")+" + 引用":"本地统计与检索";
    $("range").textContent=[query.product||"全部商品",query.year||"全部年份",scopes[data.scope],
      fmt(data.total)+" 条含正文的评论",data.method,query.verified?"已验证购买":"",query.keywords].filter(Boolean).join(" · ");
    $("findings").replaceChildren();$("evidence").replaceChildren();$("summary").replaceChildren();
    $("quantity").textContent=data.evidence.length+" 条示例";
    $("caution").textContent=[data.warning,data.message].filter(Boolean).join(" ");
    if(!data.evidence.length)$("evidence").append(node("p","","当前查询没有可引用的评论。"));
    for(const f of data.findings){
      const item=node("section","finding"),title=node("div","row");
      const percent=(100*f.count/data.total).toFixed(1);
      title.append(node("h3","",f.topic),node("b","",fmt(f.count)+" 条 · "+percent+"%"));
      const track=node("div","track"),fill=node("span","fill");fill.style.width=percent+"%";track.append(fill);
      item.append(title,track);
      if(f.action)item.append(node("p","","建议核查 · "+f.action));
      refs(item,f.refs);$("findings").append(item);
    }
    if(data.points?.length){
      $("summary").append(node("h3","","模型摘要 · 引文已逐字匹配，请复核中文含义"));
      for(const p of data.points){
        const text=node("p","",p.text+" ");refs(text,p.refs);$("summary").append(text);
        if(p.quote)$("summary").append(node("blockquote","excerpt",p.quote));
      }
    }
    for(const e of data.evidence){
      const item=node("article","quote-card");item.id="r"+e.id;item.tabIndex=-1;
      const top=node("div","row");
      top.append(node("span","tag","R"+e.id+" · "+e.rating+" 星"),node("small","",e.product+" · "+e.date));
      item.append(top,node("blockquote","",e.text.slice(0,280)+(e.text.length>280?"…":"")));
      if(e.text.length>280){
        const detail=node("details");detail.append(node("summary","","查看完整评论"),node("blockquote","",e.text));
        item.append(detail);
      }
      $("evidence").append(item);
    }
  }
  async function submit(e){
    e.preventDefault();
    const query={question:$("question").value.trim(), scope:$("scope").value,
      product:$("product").value,year:$("year").value,strategy:$("strategy").value,generate:$("generate").checked};
    if(query.strategy==="bm25")query.keywords=$("keywords").value.trim();
    if(!query.question)return;
    let turn=null;
    const original=query.question;
    if(query.strategy==="follow"){
      try{
        turn=ReviewTurns.resolve(original,config,{topic:context?.topic,year:query.year,product:query.product,
          scope:query.scope==="auto"?"all":query.scope,verified:$("verified").checked});
      }catch(error){
        $("notice").textContent=error.message;$("generate").checked=false;
        $("output").hidden=true;$("export").disabled=true;return;
      }
      Object.assign(query,{strategy:"bm25",keywords:turn.keywords,product:turn.product,scope:turn.scope,
        year:turn.year,verified:turn.verified,question:"【"+turn.topic+"】"+original.slice(0,240)});
    }
    $("export").disabled=true;$("output").hidden=true;
    $("notice").textContent="正在查找相关评论…";
    const controls=[...$("ask").elements];controls.forEach(n=>n.disabled=true);
    try{
      const r=await fetch("/api/ask",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(query)});
      const data=await r.json();
      if(!r.ok)throw Error(data.error||"检索失败。");
      if(turn){
        remember(turn,original,data);
        $("question").value="";
      }
      render(query,data);
      last=turn?{history:[...history],query,data}:{query,data};
      $("export").disabled=false;
      $("notice").textContent=turn?"继续追问，或点击清空对话切换范围。":"";
    }catch(err){$("notice").textContent="无法完成查询。"+err.message;}
    finally{controls.forEach(n=>n.disabled=false);$("generate").checked=false;}
  }
  const offline=globalThis.QA_SNAPSHOT;
  $("ask").onsubmit=submit;
  $("export").onclick=()=>{
    if(!last)return;
    const url=URL.createObjectURL(new Blob([JSON.stringify(last,null,2)],{type:"application/json"}));
    const a=node("a");a.href=url;a.download="ReviewMind-evidence.json";a.click();setTimeout(()=>URL.revokeObjectURL(url),500);
  };
  const examples=document.querySelectorAll(".examples button");
  for(const b of examples)b.onclick=()=>{
    if(offline){
      for(const item of examples)item.classList.toggle("primary",item===b);
      const data=offline.answers[b.textContent],query={question:b.textContent};
      render(query,data);last={query,data};$("export").disabled=false;
    }else{
      $("keywords").value="";
      $("question").value=b.textContent;
      if(!$("submit").disabled&&!$("generate").checked)$("ask").requestSubmit();
    }
  };
  async function start(){
    if(offline){
      $("engine").textContent="离线演示";
      $("source").textContent=offline.source+" · "+fmt(offline.total)+" 条评分 · "+fmt(offline.valid)+" 条正文";
      $("notice").textContent="以下为四个预先检索的示例。自定义问题请启动本地服务。";
      examples[0].click();return;
    }
    const r=await fetch("/api/corpus");
    if(!r.ok)throw Error("corpus");
    const m=await r.json();
    if(m.local_qwen)$("optLabel").textContent="使用本机 Qwen 生成摘要并核对引文";
    $("keywords").value="";
    $("strategy").value="topics";
    config=m.dialogue;
    $("restart").onclick=()=>{
      reset();$("scope").value="auto";$("year").value="";$("product").value="";
      $("question").value="";$("notice").textContent="已清空，请先问一个主题。";
    };
    const questions=Array.from(examples,b=>b.textContent);
    const keywords=["damaged package","missing items","cancel refund","excellent quality"];
    let wasFollow=false;
    $("strategy").onchange=()=>{
      const keyword=$("strategy").value==="bm25", follow=$("strategy").value==="follow";
      reset();
      if(wasFollow&&!follow){
        $("scope").value="auto";$("year").value="";$("product").value="";
      }
      wasFollow=follow;
      $("thread").hidden=!follow;
      $("keywordBox").hidden=!keyword;
      $("keywords").value="";
      const previous=Array.from(examples,b=>b.textContent).indexOf($("question").value);
      examples.forEach((b,i)=>b.textContent=(follow?ReviewTurns.prompts:keyword?keywords:questions)[i]);
      if(previous!==-1)$("question").value=examples[previous].textContent;
      $("scope").options[0].textContent=(keyword||follow)?"不限星级":"自动识别星级";
      $("question").placeholder=keyword?"输入英文检索词":"输入问题或英文关键词";
      $("notice").textContent=keyword?"搜索至少包含一个有效英文检索词的评论。":"";
      if(follow){
        $("question").placeholder="例如，低星里多少条提到退款？";$("question").value="";
        $("notice").textContent="先选择一个主题，后续可直接换年份、星级、商品或购买状态。";
      }
      $("generate").checked=false;
      $("output").hidden=true;$("export").disabled=true;
    };
    $("source").textContent=m.source+" · "+fmt(m.total)+" 条评分 · "+fmt(m.valid)+" 条正文 · "+m.products.length+" 个商品";
    $("engine").textContent=m.hybrid?"本地混合检索":"本地关键词检索";
    if(m.deepseek){
      $("engine").textContent=m.deepseek_check?"DeepSeek · 模型列表已验证":"DeepSeek · 自检未通过";
      $("optLabel").textContent="本次将问题和最多 6 条评论片段发送至 DeepSeek 生成摘要（按量计费）";
    }
    for(const [id,n] of m.products)$("product").add(new Option(id+" ("+n+")",id));
    for(const y of m.years)$("year").add(new Option(y+" 年",y));
    $("opt").hidden=!m.chat;$("generate").checked=false;$("submit").disabled=false;
    $("ask").requestSubmit();
  }
  start().catch(()=>{$("notice").textContent="读取评论库失败，请检查本地服务与索引。";});
})();
