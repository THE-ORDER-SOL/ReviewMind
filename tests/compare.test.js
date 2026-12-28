const test=require("node:test");
const assert=require("node:assert/strict");
const fs=require("node:fs");
const path=require("node:path");
const vm=require("node:vm");
const {compare,wilson,markdown,findings}=require("../compare.js");
const root=path.join(__dirname,"..");
const read=name=>fs.readFileSync(path.join(root,name),"utf8");

const catalog={topics:[{name:"价格",action:"核实售价"},{name:"配送",action:"核实配送"}],minimum:30};
const rows={A:{n:50,low:20,stars:110,counts:[15,2]},B:{n:100,low:20,stars:400,counts:[15,12]}};
test("compares normalized rates and exports selected topic",()=>{
  const model=compare(catalog,rows,["A","B"]);
  assert.equal(model.topics[0].diff,.15);
  assert.equal(model.pair[0].rate,.4);
  assert.equal(wilson(0,10),"0.0% – 27.8%");
  assert.equal(wilson(10,10),"72.2% – 100.0%");
  const text=markdown(model,"source",model.topics[1]);
  assert.match(text,/复核主题 · 配送/);
  assert.match(text,/优先复核 B/);
  assert.match(text,/\+20.0 个百分点/);
  assert.equal(compare(catalog,rows,["B","A"]).topics[0].diff,-.15);
});
test("annual comparisons preserve verification and exclude sparse years",()=>{
  const data={...catalog,groups:{"2020/any":rows,"2020/verified":{A:rows.B,B:rows.A},
    "2021/verified":{A:rows.B,B:{...rows.A,n:29}}}};
  const m=compare(data,rows,["A","B"],"all/verified");
  assert.equal(m.annual.length,1);
  assert.equal(m.annual[0].reversed,true);
  assert.equal(compare(data,rows,["A","B"],"2020/any").annual.length,0);
});
test("no false ranking for invalid or small samples",()=>{
  assert.equal(compare(catalog,rows,["B","B"]),null);
  assert.equal(compare(catalog,rows,["A","missing"]),null);
  const m=compare(catalog,{...rows,C:{n:2,stars:10,low:0,counts:[0,0]}},["C","A"]);
  assert.match(findings(m,m.topics[0]).next,/样本较少/);
});
function render(html,context={}){
  const ids={};
  const element=()=>({
    style:{},children:[],value:"",append(...args){this.children.push(...args);},
    replaceChildren(...args){this.children=args;},setAttribute(k,v){this[k]=v;},
    click(){context.clicked=this;}
  });
  for(const [,id] of html.matchAll(/id="([^"]+)"/g))ids[id]=element();
  context.document={createElement:element,getElementById:id=>ids[id]};
  context.URL={createObjectURL(blob){context.blob=blob;return "blob:mock";}};
  context.Blob=Blob;
  context.setTimeout=()=>{};
  vm.runInNewContext(context.PRODUCT_DATA?read("compare.js"):html.match(/<script>([\s\S]*?)<\/script>/)[1],context);
  return ids;
}
test("controls disable export on invalid filters and recover after swap",async()=>{
  const context={PRODUCT_DATA:[{...catalog,public:true,source:"demo",groups:{"all/any":rows}}]};
  const ui=render(read("compare.html"),context);
  assert.equal(ui.first.value,"B");
  ui.swap.onclick();
  assert.equal(ui.first.value,"A");
  ui.topics.children[1].onclick();
  ui.save.onclick();
  assert.match(await context.blob.text(),/复核主题 · 配送/);
  assert.equal(context.clicked.download,"ReviewMind-A-B-all-any.md");
  ui.first.value="B";
  ui.first.onchange();
  assert.ok(ui.save.disabled);
  ui.verified.checked=true;
  ui.verified.onchange();
  assert.ok(ui.report.hidden);
  ui.verified.checked=false;
  ui.verified.onchange();
  assert.equal(ui.report.hidden,false);
});
for(const [name,pub] of [["releases/V5/ReviewMind-v5-demo.html",true],["private/ReviewMind-Compare.html",false]]){
  test("self-contained snapshot "+name,{skip:!fs.existsSync(path.join(root,name))},async()=>{
    const html=read(name);
    assert.doesNotMatch(html,/<script src=|<link rel="stylesheet"/);
    const ctx={},ui=render(html,ctx);
    const data=ctx.PRODUCT_DATA[0];
    if(!data.source.startsWith("Amazon"))return;
    assert.equal(ui.first.children.length,pub?92:641);
    assert.equal(ui.focus.textContent,"规格与数量");
    assert.match(ui.gap.textContent,/187\/1771/);
    ui.save.onclick();
    const md=await ctx.blob.text();
    assert.match(md,/-5.9 个百分点/);
    assert.match(md,/\+4.3 个百分点/);
    assert.match(md,/2019、2020、2021 年/);
    if(pub){
      assert.equal(md.trim(),read("example-report.md").replaceAll("\r\n","\n").trim());
      assert.equal(Object.keys(data.evidence).length,0);
      for(const group of Object.values(data.groups))for(const item of Object.values(group)){
        assert.ok(item.n>=30);
        assert.deepEqual(Object.keys(item).sort(),["counts","low","n","stars"]);
      }
      ui.year.value="2023";
      ui.year.onchange();
      assert.ok(ui.report.hidden);
      ui.toggle.onclick();
      assert.match(ui.origin.textContent,/模拟/);
      assert.ok(ui.examples.children.length>=3);
      ui.toggle.onclick();
      assert.equal(ui.first.children.length,92);
    }else{
      assert.equal(ui.examples.children.length,5);
      assert.match(md,/R71/);
      assert.ok(!md.includes(data.evidence[71].text));
    }
  });
}
