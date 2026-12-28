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
  const {run,element}=renderScripts(["model.js","core.js","app.js"].map(read));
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
  console.log(run("JSON.stringify(summary.counts.map(t=>[t.name,t.n]))"));
  run("$('period').value='2021';render()");
  assert.equal(run("summary.n"),3674);
  run("go('metrics')");
  assert.match(element("view").innerHTML,/0.6343/);
  run("go('reviews','error')");
  assert.match(element("results").innerHTML,/677 条匹配/);
});
