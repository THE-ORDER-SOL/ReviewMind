const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const zlib = require("node:zlib");
require("../model.js");
const {predict,normalize,byStars,parseFile,summarize,demo}=require("../core.js");
const html=path.join(__dirname,"../private/ReviewMind.html");

test("prediction is independent of rating; out-of-vocabulary texts abstain",()=>{
  assert.equal(predict("excellent sound quality and amazing bass"),"pos");
  assert.equal(predict("terrible sound quality and awful bass"),"neg");
  assert.equal(predict(""),"unk");
  assert.equal(normalize({rating:5,text:"非常失望 退货"}).sent,"neg");
  assert.equal(normalize({rating:10,text:"excellent"}),null);
});
test("Amazon alternative field names and multi-label topics",()=>{
  const r=normalize({sort_timestamp:1672531200000,asin:"A",parent_asin:"P",rating:2,text:"Bad quality and slow delivery"});
  assert.equal(r.date,"2023-01-01");assert.equal(r.product,"P");
  assert.equal(summarize([r]).counts.length,2);
  assert.equal(summarize([r]).low,1);
});
test("CSV handles BOM, line breaks, quoted commas and doubled quotes",async()=>{
  const f=new File(['\ufeffrating,text\r\n5,"love, ""nice""\nbox"\n9,bad\n'],"data.csv");
  const out=await parseFile(f);
  assert.equal(out.rows[0].text,'love, "nice"\nbox');
  assert.equal(out.skipped,1);
});
test("compressed JSONL skips malformed data and ignores identity fields",async()=>{
  const json='{"text":"nice","rating":4,"user_id":"U"}\nbroken\n{"rating":2,"text":"bad"}';
  const parsed=await parseFile(new File([zlib.gzipSync(json)],"data.jsonl.gz"));
  assert.equal(parsed.rows.length,2);assert.equal(parsed.skipped,1);
  assert.ok(!("user_id" in parsed.rows[0]));
});
test("demo aggregates reconcile",()=>{
  const rows=demo(),s=summarize(rows);
  assert.equal(s.months.reduce((a,b)=>a+b.n,0),s.n);
  assert.equal(Object.values(s.sentiments).reduce((a,b)=>a+b,0),s.n);
});
test("live analysis accepts text-only CSV and JSONL without weakening dashboard validation",async()=>{
  const csv=new File(['text\n"great, nice"\n'], "example.csv");
  assert.equal((await parseFile(csv,true)).rows[0].text,"great, nice");
  await assert.rejects(()=>parseFile(csv),/rating/);
  const file=new File(['{"text":"nice"}\n{"text":1}'], "example.jsonl");
  const parsed=await parseFile(file,true);
  assert.equal(parsed.rows.length,1);
  assert.equal(parsed.skipped,1);
});
test("browser inference reproduces the scikit-learn holdout matrix",{skip:!fs.existsSync(html)},()=>{
  const page=fs.readFileSync(html,"utf8").replaceAll("\r\n","\n");
  const model=JSON.parse(page.split("globalThis.MODEL=")[1].split(";\nglobalThis.AMAZON=")[0]);
  const rows=JSON.parse(page.split("globalThis.AMAZON=")[1].split(";\n</script>")[0]);
  assert.equal(rows.length,16216);
  const matrix=model.classes.map(()=>[0,0,0,0]);
  for(const id of model.report.test_ids){
    const row=rows[id];
    const pred=predict(row.text,model);
    const idx=[...model.classes,"unk"].indexOf(pred);
    assert.notEqual(idx,-1);
    matrix[model.classes.indexOf(byStars(row.rating))][idx]++;
  }
  assert.deepEqual(matrix,model.report.matrix);
});
