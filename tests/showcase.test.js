const test=require("node:test");
const assert=require("node:assert/strict");
const fs=require("node:fs");
const path=require("node:path");
const vm=require("node:vm");
const html=fs.readFileSync(path.join(__dirname,"..","docs","demo.html"),"utf8");
function render(){
  const els={};
  const node=()=>({style:{},children:[],append(...xs){this.children.push(...xs);},
    replaceChildren(...xs){this.children=xs;},setAttribute(k,v){this[k]=v;},click(){this.onclick();}});
  for(const [,id] of html.matchAll(/id="([^"]+)"/g))els[id]=node();
  els.payload.textContent=html.match(/id="payload">(.+?)<\/script>/)[1];
  const document={getElementById:id=>els[id],createElement:node};
  vm.runInNewContext(html.match(/<script>([\s\S]*?)<\/script>/)[1],{document});
  return els;
}
test("showcase uses embedded assets and updates each product scope",()=>{
  assert.doesNotMatch(html,/<script src=|<link |fetch\(|https?:/);
  const ui=render();
  for(const [i,side] of ["B","B","A","B"].entries()){
    ui.scopes.children[i].click();
    assert.equal(ui.bars.children.length,2);
    assert.equal(ui.lead.textContent[0],side);
    assert.doesNotMatch(ui.details.textContent,/NaN|undefined/);
  }
  ui.scopes.children[0].click();
  assert.match(ui.lead.textContent,/5\.94/);
  assert.match(ui.topic.textContent,/规格与数量/);
});
test("five authored examples, negation contrast, and both test matrices",()=>{
  const ui=render();
  ui.tabs.children[1].click();
  assert.ok(ui.compare.hidden&&!ui.classify.hidden);
  for(const [i,label] of ["正面","负面","中性","正面","负面"].entries()){
    ui.phrases.children[i].click();
    assert.equal(ui.scores.children.length,3);
    assert.ok(ui.verdict.textContent.includes(label));
  }
  ui.tabs.children[2].click();
  for(const [i,score] of ["0.6415","0.6900"].entries()){
    ui.models.children[i].click();
    assert.ok(ui.performance.textContent.includes(score));
    const total=ui.matrix.children.flatMap(r=>r.children.slice(1)).reduce((s,c)=>s+Number(c.textContent),0);
    assert.equal(total,3143);
  }
});
