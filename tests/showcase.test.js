const test=require("node:test");
const assert=require("node:assert/strict");
const fs=require("node:fs");
const path=require("node:path");
const vm=require("node:vm");
const html=fs.readFileSync(path.join(__dirname,"..","docs","demo.html"),"utf8");
function render(hash=""){
  const els={};
  const node=()=>({style:{},children:[],append(...xs){this.children.push(...xs);},
    replaceChildren(...xs){this.children=xs;},setAttribute(k,v){this[k]=v;},click(){this.onclick();}});
  for(const [,id] of html.matchAll(/id="([^"]+)"/g))els[id]=node();
  els.payload.textContent=html.match(/id="payload">(.+?)<\/script>/)[1];
  els.retrieval.textContent=html.match(/id="retrieval">(.+?)<\/script>/)[1];
  els.productReport.textContent=html.match(/id="productReport">(.+?)<\/script>/)[1];
  els.datasetReport.textContent=html.match(/id="datasetReport">(.+?)<\/script>/)[1];
  els.dialogue.textContent=html.match(/id="dialogue">(.+?)<\/script>/)[1];
  els.direct.textContent=html.match(/id="direct">(.+?)<\/script>/)[1];
  els.ragReport.textContent=html.match(/id="ragReport">(.+?)<\/script>/)[1];
  const document={getElementById:id=>els[id],createElement:node};
  vm.runInNewContext(html.match(/<script>([\s\S]*?)<\/script>/)[1],{document,location:{hash}});
  return els;
}
test("retrieval demo covers both splits, overlap groups and every cutoff",()=>{
  const ui=render();
  ui.tabs.children[4].click();
  assert.ok(!ui.retrieve.hidden&&ui.evaluate.hidden);
  const report=JSON.parse(fs.readFileSync(path.join(__dirname,"..","docs","retrieval.json"),"utf8"));
  assert.deepEqual(JSON.parse(ui.retrieval.textContent),report);
  for(const [i,s] of [report.test,report.test_slices.shared,report.test_slices.disjoint,report.dev].entries()){
    ui.samples.children[i].click();
    for(const [j,k] of [5,1,10].entries()){
      ui.cuts.children[j].click();
      const hits=Object.values(s.scores).map(v=>v["hit"+k]).sort((a,b)=>b-a);
      assert.equal(ui.results.children.length,6);
      ui.results.children.forEach((row,n)=>{
        assert.equal(row.children[2].textContent,hits[n]+" 次命中 / "+s.queries+" 次查询");
      });
      assert.ok(ui.winner.textContent.includes("找回 "+hits[0]+" 篇"));
    }
  }
});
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
  ui.tabs.children[2].click();
  assert.ok(ui.compare.hidden&&!ui.classify.hidden);
  for(const [i,label] of ["正面","负面","中性","正面","负面"].entries()){
    ui.phrases.children[i].click();
    assert.equal(ui.scores.children.length,3);
    assert.ok(ui.verdict.textContent.includes(label));
  }
  ui.tabs.children[3].click();
  for(const [i,score] of ["0.6415","0.6900"].entries()){
    ui.models.children[i].click();
    assert.ok(ui.performance.textContent.includes(score));
    const total=ui.matrix.children.flatMap(r=>r.children.slice(1)).reduce((s,c)=>s+Number(c.textContent),0);
    assert.equal(total,3143);
  }
});
test("product-disjoint evaluation displays the exported counts and both models",()=>{
  const ui=render();
  const report=JSON.parse(fs.readFileSync(path.join(__dirname,"..","docs","product.json"),"utf8"));
  assert.deepEqual(JSON.parse(ui.productReport.textContent),report);
  ui.splits.children[1].click();
  for(const [i,method] of ["baseline","distilbert"].entries()){
    ui.models.children[i].click();
    assert.ok(ui.performance.textContent.includes(report[method].macro.toFixed(4)));
    assert.ok(ui.performance.textContent.includes(String(report.test)));
    assert.ok(ui.splitNote.textContent.includes(String(report.product_counts[2])));
    assert.equal(ui.matrix.children[1].children[2].textContent,String(report[method].matrix[1][1]));
  }
  ui.splits.children[0].click();
  assert.ok(ui.performance.textContent.includes("3143"));
});

test("RAG replay shows saved answers, provenance and the no-hit branch",()=>{
  const ui=render();
  ui.tabs.children[5].click();
  assert.ok(!ui.rag.hidden&&ui.retrieve.hidden);
  const report=JSON.parse(fs.readFileSync(path.join(__dirname,"..","docs","rag.json"),"utf8"));
  assert.deepEqual(JSON.parse(ui.ragReport.textContent),report);
  for(const [i,r] of report.cases.entries()){
    ui.cases.children[i].click();
    assert.equal(ui.rq.textContent,r.question);
    assert.equal(Boolean(ui.reviewNote.textContent),i===0||i===4);
    if(r.points.length){
      assert.equal(ui.excerpt.textContent,r.points[0].quote);
      assert.equal(ui.ra.textContent,r.points[0].text);
      assert.equal(ui.reference.textContent,"评论 R"+r.expected);
    }else if(r.status==="rejected"){
      assert.equal(ui.excerpt.textContent,report.excerpts[r.expected]);
      assert.match(ui.ra.textContent,/没有获得合格回答/);
    }else{
      assert.equal(ui.excerpt.textContent,"");
      assert.match(ui.context.textContent,/没有调用模型/);
    }
  }
});

test("direct generation failures keep the review visible",()=>{
  const ui=render();
  const direct=JSON.parse(fs.readFileSync(path.join(__dirname,"..","docs","rag-direct.json"),"utf8"));
  assert.deepEqual(JSON.parse(ui.direct.textContent),direct);
  ui.ragModes.children[1].click();
  for(const i of [2,3]){
    ui.cases.children[i].click();
    assert.match(ui.ra.textContent,/没有获得合格回答/);
    assert.match(ui.excerpt.textContent,/two bottles/);
  }
  ui.ragModes.children[0].click();
  assert.equal(ui.ra.textContent,JSON.parse(ui.ragReport.textContent).cases[3].points[0].text);
});

test("interactive counts preserve filters and reset history",()=>{
  const ui=render();
  ui.tabs.children[6].click();
  assert.equal(ui.chat.hidden,false);
  const ask=q=>{ui.chatInput.value=q;ui.chatForm.onsubmit({preventDefault(){}});};
  assert.match(ui.chatFraction.textContent,/85 条命中 .*4067/);
  ui.prompts.children[1].click();
  assert.match(ui.chatFraction.textContent,/14 条命中 .*544/);
  ask("只看已验证购买");
  assert.match(ui.chatFraction.textContent,/8 条命中 .*414/);
  ask("那配送呢？");
  assert.match(ui.chatFraction.textContent,/35 条命中 .*414/);
  assert.match(ui.chatFilters.textContent,/配送.*2022.*低星.*已验证/);
  ask("那电池续航呢？");
  assert.ok(ui.chatError.textContent);
  assert.equal(ui.chatStats.textContent,"");
  ask("2021年");
  assert.match(ui.chatFraction.textContent,/57 条命中 .*835/);
  ask("全部年份");ask("全部星级");ask("商品 A");ask("商品 B");
  assert.equal(ui.threadList.children.length,6);
  assert.match(ui.chatFilters.textContent,/B07DNLTBG7/);
  ui.clearTurns.click();
  assert.equal(ui.threadList.children.length,0);
  ask("那好评呢？");
  assert.ok(ui.chatError.textContent);
  assert.equal(ui.chatStats.textContent,"");
  ask("2022 年差评里有多少条提到质量？");
  assert.match(ui.chatFraction.textContent,/103 条命中 .*544/);
  ask("商品 B");
  assert.equal(ui.chatStats.textContent,"样本不足");
});
test("published resolver and table match the local project",()=>{
  const lf=text=>text.replace(/\r\n/g,"\n").trim();
  assert.ok(lf(html).includes(lf(fs.readFileSync(path.join(__dirname,"..","turns.js"),"utf8"))));
  assert.deepEqual(JSON.parse(render().dialogue.textContent),
    JSON.parse(fs.readFileSync(path.join(__dirname,"..","docs","dialogue.json"),"utf8")));
});

test("dataset dashboard matches source aggregates in all 16 views",()=>{
  const ui=render(), report=JSON.parse(ui.datasetReport.textContent);
  assert.deepEqual(report,JSON.parse(fs.readFileSync(path.join(__dirname,"..","docs","dataset.json"),"utf8")));
  assert.ok(!ui.dataset.hidden&&ui.compare.hidden);
  assert.equal(render("#chat").chat.hidden,false);
  assert.equal(render("#rag").rag.hidden,false);
  const {groups,years,samples}=report, base=groups["all/any"];
  const sum=xs=>xs.reduce((a,b)=>a+b,0);
  assert.deepEqual(base.stars,[2576,1491,1752,1663,8734]);
  assert.equal(base.products,641);
  assert.equal(samples.bodies,16205);
  assert.equal(base.n-samples.noTokens-samples.duplicates,sum(samples.split));
  assert.equal(sum(Object.values(samples.labels)),15713);
  assert.deepEqual(samples.split,[10998,1572,3143]);
  assert.equal(ui.summaryGrid.children[3].children[1].textContent,"25.08%");
  for(const [j,scope] of ["any","verified"].entries()){
    ui.purchasePick.children[j].click();
    assert.equal(sum(years.map(y=>groups[y+"/"+scope].n)),groups["all/"+scope].n);
    for(const [i,y] of ["all",...years].entries()){
      ui.yearPick.children[i].click();
      const g=groups[y+"/"+scope];
      assert.equal(ui.summaryGrid.children[0].children[1].textContent,g.n.toLocaleString("en-US"));
      assert.equal(sum(g.stars),g.n);
      assert.equal(sum(Object.values(g.sentiments)),g.n);
      assert.ok(g.disagreements<=g.n-g.sentiments.unk);
      assert.equal(ui.trendChart.children.length,i?g.months.length:years.length);
      if(i){
        assert.equal(sum(g.months.map(m=>m[1])),g.n);
        assert.equal(sum(g.months.map(m=>m[2])),g.stars[0]+g.stars[1]);
        ui.trendChart.children[0].click();
        assert.ok(ui.trendRead.textContent.startsWith(g.months[0][0]));
      }
    }
  }
});
