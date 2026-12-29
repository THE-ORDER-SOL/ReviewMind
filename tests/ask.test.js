const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const root = path.join(__dirname,"..");
const read = name => fs.readFileSync(path.join(root,name),"utf8");

function view(html){
  const elements = {};
  const element = () => ({
    classList:{toggle(){}},style:{},children:[],textContent:"",
    append(...args){this.children.push(...args);},
    replaceChildren(...args){this.children=args;},
    click(){this.onclick();}
  });
  for(const [,id] of html.matchAll(/id="([^"]+)"/g))elements[id]=element();
  const buttons=Array.from(html.matchAll(/<button type="button">([^<]+)<\/button>/g),
    m=>Object.assign(element(),{textContent:m[1]}));
  const document={getElementById:id=>elements[id],createElement:element,querySelectorAll:()=>buttons};
  return {elements,buttons,document};
}
test("offline question selector renders clickable citations for each snapshot",()=>{
  const {elements,buttons,document}=view(read("ask.html"));
  const result={scope:"all",total:4,findings:[{topic:"价格",count:1,refs:[1]}],
    evidence:[{id:1,text:"<span>Not worth the money</span>",product:"A",date:"2020",rating:1}]};
  const QA_SNAPSHOT={source:"demo",total:4,valid:4,
    answers:Object.fromEntries(buttons.map(b=>[b.textContent,result]))};
  vm.runInNewContext(read("ask.js"),{document,QA_SNAPSHOT});
  assert.equal(buttons.length,4);
  for(const button of buttons){
    button.click();
    assert.equal(elements.asked.textContent,button.textContent);
    assert.equal(elements.findings.children[0].children.at(-1).href,"#r1");
    assert.equal(elements.evidence.children[0].id,"r1");
    assert.equal(elements.evidence.children[0].children[1].textContent,result.evidence[0].text);
  }
});
const offline="private/ReviewMind-QA.html";
test("local snapshot works with no HTTP or file dependencies",
 {skip:!fs.existsSync(path.join(root,offline))},()=>{
  const html=read(offline);
  assert.doesNotMatch(html,/<script src=|<link rel="stylesheet"/);
  const {elements,buttons,document}=view(html);
  vm.runInNewContext(html.match(/<script>([\s\S]*?)<\/script>/)[1],{document});
  for(const b of buttons){
    b.click();
    assert.equal(elements.asked.textContent,b.textContent);
    assert.ok(elements.evidence.children.length);
    const ids=elements.evidence.children.map(e=>"#"+e.id);
    for(const f of elements.findings.children)for(const ref of f.children.filter(n=>n.href)){
      assert.ok(ids.includes(ref.href));
    }
  }
});

test("live search switches examples and sends BM25 without automatic generation",async()=>{
  const {elements:ui,buttons,document}=view(read("ask.html"));
  ui.ask.elements=Object.values(ui);
  ui.scope.options=[{}];
  ui.scope.value="auto";
  ui.question.value=buttons[0].textContent;
  ui.ask.requestSubmit=()=>{};
  let request;
  const fetch=async(url,options)=>{
    if(url==="/api/corpus")return {ok:true,json:async()=>({
      source:"demo",total:2,valid:2,products:[],years:[],chat:true,local_qwen:true
    })};
    request=JSON.parse(options.body);
    return {ok:true,json:async()=>({total:2,method:"BM25",scope:"all",findings:[],evidence:[]})};
  };
  vm.runInNewContext(read("ask.js"),{document,fetch});
  await new Promise(resolve=>setImmediate(resolve));
  ui.generate.checked=true;
  ui.strategy.value="bm25";
  ui.strategy.onchange();
  assert.equal(ui.generate.checked,false);
  assert.equal(ui.question.value,"damaged package");
  assert.equal(ui.scope.options[0].textContent,"不限星级");
  await ui.ask.onsubmit({preventDefault(){}});
  assert.equal(request.strategy,"bm25");
  assert.equal(request.generate,false);
  assert.match(ui.range.textContent,/BM25/);
  assert.equal(ui.keywordBox.hidden,false);
  assert.match(ui.optLabel.textContent,/本机 Qwen/);
  ui.keywords.value="jar broken";
  ui.generate.checked=true;
  await ui.ask.onsubmit({preventDefault(){}});
  assert.equal(request.generate,true);
  assert.equal(request.keywords,"jar broken");
  assert.equal(ui.generate.checked,false);
  ui.strategy.value="topics";
  ui.strategy.onchange();
  assert.equal(ui.question.value,"差评主要在抱怨什么？");
  assert.equal(ui.output.hidden,true);
  assert.equal(ui.keywordBox.hidden,true);
  assert.equal(ui.keywords.value,"");
});

test("follow-ups preserve filters without sending prior messages",async()=>{
  const {elements:ui,document}=view(read("ask.html"));
  ui.ask.elements=Object.values(ui);
  ui.scope.options=[{}];
  ui.ask.requestSubmit=()=>{};
  ui.year.value=ui.product.value=ui.question.value="";
  ui.scope.value="auto";
  const requests=[];
  const fetch=async(url,options)=>{
    if(url==="/api/corpus")return {ok:true,json:async()=>({source:"demo",total:2,valid:2,products:[],
        years:[],chat:true,dialogue:JSON.parse(read("docs/dialogue.json")).config})};
    requests.push(JSON.parse(options.body));
    return {ok:true,json:async()=>({total:2,matches:1,scope:"low",findings:[],evidence:[]})};
  };
  vm.runInNewContext(read("turns.js")+"\n"+read("ask.js"),{document,fetch});
  await new Promise(resolve=>setImmediate(resolve));
  ui.strategy.value="follow";ui.strategy.onchange();
  async function submit(q){ui.question.value=q;await ui.ask.onsubmit({preventDefault(){}});}
  await submit("退款差评有多少条？");
  await submit("2022年呢");
  await submit("只看已验证购买");
  assert.equal(requests[2].verified,true);
  assert.equal(requests[2].year,"2022");
  assert.equal(requests[2].scope,"low");
  assert.match(requests[2].keywords,/refund/);
  assert.ok(!JSON.stringify(requests[2]).includes("退款差评有多少条"));
  assert.equal(ui.history.children.length,3);
  ui.generate.checked=true;
  await submit("电池续航");
  assert.equal(requests.length,3);
  assert.equal(ui.generate.checked,false);
  ui.restart.click();
  assert.equal(ui.history.children.length,0);
  await submit("只看好评");
  assert.equal(requests.length,3);
});
