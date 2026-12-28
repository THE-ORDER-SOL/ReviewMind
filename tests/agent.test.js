const test=require("node:test");
const assert=require("node:assert/strict");
const vm=require("node:vm");
const fs=require("node:fs");
const path=require("node:path");
const root=path.join(__dirname,"..");
const read=file=>fs.readFileSync(path.join(root,file),"utf8");
const demo="releases/V6/ReviewMind-v6-demo.html";
const result={title:"低星率排行",source:"demo",scope:"2022 年",year:"2022",verified:true,topic:"配送",
  summary:"summary",task:"rank",action:"action",warning:"",note:"检索",
  rows:["A","B"].map((product,i)=>({product,n:40,low:10,hits:5,refs:[i+1]})),
  trace:[{tool:"核对",detail:"两款"}],
  evidence:["A","B"].map((product,i)=>({id:i+1,product,rating:2,text:"<b>raw</b>",date:"2022"}))};

function view(html,ctx={}){
  const ids={};
  function element(){
    return {style:{},children:[],className:"",value:"",checked:false,
      append(...items){this.children.push(...items);},replaceChildren(...items){this.children=items;},
      click(){if(this.onclick)this.onclick();},focus(){},requestSubmit(){ctx.submit=this.onsubmit({preventDefault(){}});}};
  }
  for(const [,id] of html.matchAll(/id="([^"]+)"/g))ids[id]=element();
  ids.command.elements=[ids.run,ids.model,ids.instruction];
  ctx.document={getElementById:id=>ids[id],createElement:element};
  ctx.URL={createObjectURL(blob){ctx.blob=blob;return "blob:demo";}};
  ctx.Blob=Blob;ctx.setTimeout=()=>{};
  vm.runInNewContext(html.match(/<script>([\s\S]+?)<\/script>/)?.[1]||read("agent.js"),ctx);
  return ids;
}
test("cites evidence as text and exports no review content",async()=>{
  const ctx={AGENT_CASES:[{label:"离线",question:"demo",data:result}]};
  const v=view(read("agent.html"),ctx);
  assert.equal(v.quotes.children[0].children[1].textContent,"<b>raw</b>");
  assert.equal(v.metrics.children[0].children[0].children[1].href,"#r1");
  assert.equal(v.quotes.children[0].id,"r1");
  v.save.click();
  const md=await ctx.blob.text();
  assert.match(md,/R1/);assert.doesNotMatch(md,/raw/);
  assert.equal(v.next.children.length,0);
});

test("follow-up preserves filters, consumes consent once and clears stale exports on failure",async()=>{
  const queries=[];
  const ctx={fetch:async(url,o)=>{
    if(!o)return {ok:true,json:async()=>({chat:true})};
    queries.push(JSON.parse(o.body));
    return {ok:queries.length<3,json:async()=>queries.length<3?result:{error:"无结果"}};
  }};
  const v=view(read("agent.html"),ctx);
  await new Promise(resolve=>setImmediate(resolve));
  v.instruction.value="2022年已验证购买低星率前三";
  v.model.checked=true;
  v.command.requestSubmit();await ctx.submit;
  assert.equal(queries[0].use_model,true);
  assert.equal(v.model.checked,false);
  v.next.children[0].click();await ctx.submit;
  assert.deepEqual(queries[1],{question:"2022年只看已验证购买，对比 A 和 B",use_model:false});
  v.command.requestSubmit();await ctx.submit;
  assert.equal(v.message.textContent,"无结果");
  assert.ok(v.result.hidden&&v.save.disabled);
});
test("published snapshot has four aggregate cases and a separate synthetic case",
  {skip:!fs.existsSync(path.join(root,demo))},async()=>{
    const html=read(demo),ctx={};
    assert.doesNotMatch(html,/<script src=|<link rel="stylesheet"/);
    const v=view(html,ctx);
    assert.equal(ctx.AGENT_CASES.length,5);
    for(const [i,entry] of ctx.AGENT_CASES.entries()){
      v.examples.children[i].click();
      assert.equal(v.steps.children.length,5);
      assert.equal(v.metrics.children.length,entry.data.rows.length);
      if(i===4){
        assert.ok(entry.data.evidence.length);
        assert.ok(entry.data.evidence.every(e=>e.product.startsWith("Sample-")));
      }else{
        assert.equal(entry.data.evidence.length,0);
        assert.ok(entry.data.rows.every(r=>r.n>=30&&r.refs.length===0));
      }
      v.save.click();
      assert.match(await ctx.blob.text(),/执行记录/);
    }
  });
