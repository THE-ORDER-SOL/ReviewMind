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
