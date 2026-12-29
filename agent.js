"use strict";
(()=>{
  const $=id=>document.getElementById(id);
  const offline=globalThis.AGENT_CASES;
  const fmt=n=>n.toLocaleString("zh-CN");
  const pct=(k,n)=>(100*k/n).toFixed(2)+"%";
  const method="低星为 1–2 星。两个占比均以有正文的全部评论为分母，主题数只计命中所选关键词的低星评论。保留重复记录，建议需核对原文。";
  const node=(tag,text="",cls="")=>{
    const n=document.createElement(tag);n.textContent=text;n.className=cls;return n;
  };
  let last;
  function report(d){
    const lines=["# ReviewMind · "+d.title,"",d.source+" · "+d.scope,"",
      "## "+d.topic,"",d.summary,"",d.action,"",
      "| 商品 | 有效评论 | 低星数及占比 | 主题数及占比 | 引用行号 |",
      "| --- | ---: | ---: | ---: | --- |"];
    for(const r of d.rows)lines.push(["",r.product,r.n,r.low+" · "+pct(r.low,r.n),
      r.hits+" · "+pct(r.hits,r.n),r.refs.map(n=>"R"+n).join("、")||"—",""].join(" | ").trim());
    lines.push("","## 执行记录","",...d.trace.map(s=>"- "+s.tool+" · "+s.detail),"",method);
    if(d.warning)lines.push("",d.warning);
    return lines.join("\n")+"\n";
  }
  function cell(k,n){
    const el=node("td",fmt(k)+" · "+pct(k,n));
    const meter=node("div","","meter"), fill=node("span");
    fill.style.width=pct(k,n);meter.append(fill);el.append(meter);
    return el;
  }
  function followUps(d){
    const target=$("next");
    target.replaceChildren();
    if(offline)return;
    const scope=(d.year==="all"?"":d.year+"年")+(d.verified?"只看已验证购买，":"");
    const add=(label,instruction)=>{
      const b=node("button",label);b.type="button";
      b.onclick=()=>{
        $("instruction").value=scope+instruction;
        if(!$("model").checked)$("command").requestSubmit();
        else $("instruction").focus();
      };
      target.append(b);
    };
    if(d.task==="rank"&&d.rows.length>1)
      add("对比前两款","对比 "+d.rows[0].product+" 和 "+d.rows[1].product);
    if(d.rows.length>1)for(const row of d.rows)
      add("查看 "+row.product,"分析 "+row.product+" 的主要差评");
  }
  function render(d){
    last=d;$("result").hidden=false;$("save").disabled=false;
    $("message").textContent=d.warning;
    $("title").textContent=d.title;
    $("topic").textContent=d.topic;
    $("context").textContent=d.source+" · "+d.scope;
    $("answer").textContent=d.summary;
    $("action").textContent=d.action;
    followUps(d);
    $("method").textContent=method;
    $("source").textContent=d.note;
    $("steps").replaceChildren(...d.trace.map(s=>{
      const item=node("li");item.append(node("b",s.tool),node("p",s.detail));return item;
    }));
    $("metrics").replaceChildren(...d.rows.map(r=>{
      const tr=node("tr"), name=node("td",r.product);
      if(r.refs.length)name.append(node("br"));
      for(const id of r.refs){
        const link=node("a","R"+id,"cite"); link.href="#r"+id;name.append(link);
      }
      tr.append(name,node("td",fmt(r.n)),cell(r.low,r.n),cell(r.hits,r.n));return tr;
    }));
    $("quotes").replaceChildren(...d.evidence.map(e=>{
      const box=node("article","","quote-card");box.id="r"+e.id;box.tabIndex=-1;
      box.append(node("small","R"+e.id+" · "+e.product+" · "+e.date+" · "+e.rating+" 星"),
        node("blockquote",e.text.length>260?e.text.slice(0,260)+"…":e.text));
      if(e.text.length>260){
        const full=node("details");full.append(node("summary","查看完整评论"),node("blockquote",e.text));box.append(full);
      }
      return box;
    }));
    if(!d.evidence.length)$("quotes").append(node("p",offline?
      "真实案例只展示汇总。选择「模拟原文」可体验引用核对，本机服务可检索真实原文。":"当前范围没有可引用的原文。"));
  }
  $("save").onclick=()=>{
    if(!last)return;
    const url=URL.createObjectURL(new Blob([report(last)],{type:"text/markdown;charset=utf-8"}));
    const a=node("a");a.href=url;a.download="ReviewMind-"+last.task+".md";a.click();
    setTimeout(()=>URL.revokeObjectURL(url),1000);
  };
  $("command").onsubmit=async e=>{
    e.preventDefault();
    const question=$("instruction").value.trim();
    if(offline||!question||$("run").disabled)return;
    last=null;$("save").disabled=true;$("result").hidden=true;
    $("message").textContent="正在核对统计与原文。首次加载本地模型可能需要几十秒。";
    const controls=Array.from($("command").elements);
    const use_model=$("model").checked;
    $("model").checked=false;
    controls.forEach(el=>el.disabled=true);
    try{
      const response=await fetch("/api/agent",{method:"POST",headers:{"Content-Type":"application/json"},
        body:JSON.stringify({question,use_model})});
      const data=await response.json();
      if(!response.ok)throw Error(data.error||"本地服务暂时不可用。");
      render(data);
    }catch(err){$("message").textContent=err.message;}
    finally{controls.forEach(el=>el.disabled=false);}
  };
  function examples(items){
    const buttons=items.map(({label,question,data})=>{
      const b=node("button",label);b.type="button";b.title=question;
      b.onclick=()=>{
        $("instruction").value=question;
        if(offline){
          buttons.forEach(el=>el.className=el===b?"primary":"");
          $("subtitle").textContent="预计算示例 · "+question;
          render(data);
        }else if(!$("model").checked)$("command").requestSubmit();
      };
      return b;
    });
    $("examples").replaceChildren(...buttons);
    if(offline)buttons[0].click();
  }
  async function start(){
    if(offline){
      $("mode").textContent="离线案例";
      $("prompt").hidden=true;
      examples(offline);
      return;
    }
    const r=await fetch("/api/agent");
    if(!r.ok)throw Error();
    const info=await r.json();
    $("consent").hidden=!info.chat;$("model").checked=false;
    $("mode").textContent=info.sample?"模拟评论":"本地评论库";
    if(info.deepseek)$("mode").textContent+=" · 可选 DeepSeek（按量计费）";
    $("run").disabled=false;
    const items=[{label:"两款对比",question:$("instruction").value},
      {label:"配送分析",question:"分析低星评论中的包装与配送问题"},
      {label:"指定商品",question:info.sample?"分析 Sample-A 的价格问题":"分析 B07N1572VL 的价格问题"}];
    if(!info.sample)items.push({label:"低星率排行",question:"2022年只看已验证购买，找出低星率前三的商品"});
    examples(items);
  }
  start().catch(()=>{$("message").textContent="未连接到服务，请启动本地工作台，或使用离线演示。";});
})();
