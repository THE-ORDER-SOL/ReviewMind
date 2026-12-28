const test=require("node:test");
const assert=require("node:assert/strict");
const fs=require("node:fs");
const path=require("node:path");
const vm=require("node:vm");
const root=path.join(__dirname,"..");
const read=name=>fs.readFileSync(path.join(root,name),"utf8");

// Minimal output sinks to unit test generated markup, without a browser.
function renderScripts(code){
  const elements={};
  function element(id){
    return elements[id]??={value:"",innerHTML:"",insertAdjacentHTML(){}};
  }
  const scope=vm.createContext({window:{scrollTo(){}},document:{
    getElementById:element,querySelectorAll:()=>[],addEventListener(){}
  }});
  code.forEach(s=>vm.runInContext(s,scope));
  return {element,run:expr=>vm.runInContext(expr,scope)};
}
test("sample dashboard renders, filters and escapes user input",()=>{
  const {run,element}=renderScripts(["model.js","core.js","comparison.js","app.js"].map(read));
  run("go('compare')");
  assert.match(element("view").innerHTML,/DistilBERT/);
  assert.ok(run("BENCHMARK.test===3143 && !BENCHMARK.predictions && !BENCHMARK.test_ids"));
  run("go('home')");
  assert.match(element("view").innerHTML,/评论趋势/);
  run("go('reviews','low','产品质量')");
  assert.match(element("results").innerHTML,/Poor quality/);
  run("loadData([normalize({rating:1,text:'<img onerror=bad>',product:'<b>X</b>'})],'test');go('reviews')");
  assert.doesNotMatch(element("results").innerHTML,/<img|<b>X/);
  assert.match(element("results").innerHTML,/&lt;img/);
  run("go('metrics')");
  assert.match(element("view").innerHTML,/演示模型/);
});
test("generated local views use real data and expose holdout errors",{
  skip:!fs.existsSync(path.join(root,"private/ReviewMind.html"))
},()=>{
  const scripts=Array.from(read("private/ReviewMind.html").matchAll(/<script>([\s\S]*?)<\/script>/g),m=>m[1]);
  assert.equal(scripts.length,3);
  const {run,element}=renderScripts(scripts);
  assert.equal(run("summary.n"),16216);
  assert.equal(run("summary.low"),4067);
  assert.match(element("view").innerHTML,/16,216/);
  run("$('period').value='2021';render()");
  assert.equal(run("summary.n"),3674);
  run("go('metrics')");
  assert.match(element("view").innerHTML,/0.6343/);
  run("go('reviews','error')");
  assert.match(element("results").innerHTML,/677 条匹配/);
  if(run("!!MODEL.paired")){
    run("go('compare')");
    assert.match(element("view").innerHTML,/仅深度模型命中/);
    for(const mode of ["improved","regressed","bothWrong"]){
      run("go('reviews','"+mode+"')");
      const count=run("builtIn.filter(r=>pairMatches(r,mode)).length");
      assert.ok(element("results").innerHTML.includes(count.toLocaleString("en-US")+" 条匹配"));
      assert.match(element("results").innerHTML,/DistilBERT/);
    }
  }
});
