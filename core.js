"use strict";
const topics = [
  ["价格与价值", /price|money|worth|expensive|value|overpaid|cost|价格|太贵|性价比/i, "按商品核对单件成本与标称价值，列出盒内商品的规格和数量，再测试不同定价。"],
  ["选品与重复", /duplicate|same (?:thing|item|product|stuff|box)|variety|repeat|selection|assortment|重复|选品/i, "检查相邻月份的商品清单，标记重复款，给老用户增加换款选项。"],
  ["包装与配送", /packag|shipping|shipment|deliver|arrived|leak|damag|物流|包装|漏液/i, "核查到货时间和破损记录，分别统计延误与包装问题，抽查易损品的封装。"],
  ["规格与数量", /tiny|small|size|missing|sample|only \d|too few|数量|小样|缺件/i, "核对页面描述与实物规格，标明正装和小样数量，复查缺件订单。"],
  ["产品质量", /quality|broke|defect|expired|cheap|stale|poorly|质量|坏了|过期/i, "按商品及批次复核质量反馈，优先抽检提及破损或过期的订单。"],
  ["续订与售后", /cancel|refund|charg(?:e|ed|ing)|renew|customer service|return|退款|续订|客服/i, "走查取消续订和退款流程，确认扣费前提醒与用户操作记录一致。"],
  ["口味与气味", /flavor|taste|smell|scent|stink|香味|味道/i, "按口味或香型拆分反馈，评估增加偏好选择和替换选项。"],
  ["其他", /$^/, "人工复核未归类评论，补充漏掉的主题词。"]
];
const label = {neg:"负面", neu:"中性", pos:"正面", unk:"未识别"};
const byStars = r => r<=2 ? "neg" : r===3 ? "neu" : "pos";

// Same tokenization, bigrams, IDF and L2 normalization as ml/train.py.
function predict(text, model=globalThis.MODEL) {
  const tokens=text.toLowerCase().match(/[a-z0-9]+|[\u3400-\u9fff]/g)||[];
  const counts=new Map();
  function add(k){
    if(Object.hasOwn(model.terms,k)) counts.set(k,(counts.get(k)||0)+1);
  }
  tokens.forEach((t,i)=>{ add(t); if(i) add(tokens[i-1]+" "+t); });
  if (!counts.size) return "unk";
  const scores=model.bias.map(()=>0);
  let norm=0;
  for(const [k,count] of counts){
    const w=model.terms[k], x=w[0]*count;
    norm+=x*x;
    scores.forEach((_,i)=>scores[i]+=x*w[i+1]);
  }
  const logits=scores.map((s,i)=>s/Math.sqrt(norm)+model.bias[i]);
  return model.classes[logits.indexOf(Math.max(...logits))];
}
function normalize(r){
  if(!r||![1,2,3,4,5].includes(+r.rating))return null;
  const text=typeof r.text==="string"?r.text.trim():"";
  const stamp=r.timestamp||r.sort_timestamp||r.date;
  let date="";
  if(stamp){
    const d=new Date(/^\d+$/.test(stamp)?Number(stamp)*(Number(stamp)<1e11?1000:1):stamp);
    if(!Number.isNaN(+d)) date=d.toISOString().slice(0,10);
  }
  const product=String(r.parent_asin||r.asin||r.product||"未命名商品");
  const tags=topics.slice(0,-1).filter(t=>t[1].test(text)).map(t=>t[0]);
  return {text,product,date,rating:+r.rating,verified:String(r.verified_purchase)==="true",
    tags:tags.length?tags:["其他"],sent:predict(text)};
}

function csvRows(s,textOnly=false){
  const rows=[];
  let cells=[],v="",quoted=false;
  for(let i=0;i<=s.length;i++){
    const c=s[i]??"\n";
    if(c==='"'){
      if(quoted&&s[i+1]==='"'){v+='"';i++;}
      else quoted=!quoted;
    }else if(!quoted&&(c===","||c==="\n")){
      cells.push(v.trim());v="";
      if(c==="\n"){
        if(cells.some(Boolean))rows.push(cells);
        cells=[];
      }
    }else if(c!=="\r") v+=c;
  }
  if(quoted)throw Error("CSV 存在未闭合的引号");
  const headers=rows.shift()||[];
  if(!headers.includes("text")||(!textOnly&&!headers.includes("rating")))throw Error(textOnly?"CSV 需要 text 列":"CSV 需要 rating 和 text 列");
  return rows.map(row=>Object.fromEntries(headers.map((h,i)=>[h,row[i]])));
}

async function parseFile(file,textOnly=false){
  const csv=/\.csv$/i.test(file.name);
  if(!csv&&!/\.jsonl(\.gz)?$/i.test(file.name))throw Error("请选择 CSV、JSONL 或 JSONL.GZ");
  let stream=file.stream();
  if(/\.gz$/i.test(file.name))stream=stream.pipeThrough(new DecompressionStream("gzip"));
  const reader=stream.pipeThrough(new TextDecoderStream()).getReader();
  let raw="",rows=[],bad=0,limited=false;
  function parseLine(line){
    if(!line.trim())return;
    try{
      const obj=JSON.parse(line);
      if(!obj||typeof obj.text!=="string"||(!textOnly&&![1,2,3,4,5].includes(+obj.rating)))bad++;
      else rows.push(obj);
    }catch{bad++;}
  }
  while(true){
    const {value,done}=await reader.read();
    if(done)break;
    raw+=value;
    if(raw.length>20000000){await reader.cancel();throw Error("CSV 或单行过大，请先拆分至 20 MB 以内");}
    if(!csv){
      const lines=raw.split("\n");raw=lines.pop();
      for(const line of lines){
        if(rows.length>=20000){limited=true;break;}
        parseLine(line);
      }
      if(limited){await reader.cancel();break;}
    }
  }
  if(csv){rows=csvRows(raw,textOnly);limited=rows.length>20000;rows=rows.slice(0,20000);}
  else if(!limited&&raw.trim()){
    if(rows.length<20000)parseLine(raw);else limited=true;
  }
  const valid=textOnly?rows.filter(r=>typeof r.text==="string"&&r.text.trim()):rows.map(normalize).filter(Boolean);
  if(!valid.length)throw Error(textOnly?"未找到有效评论，请检查 text 字段":"未找到有效评论，请检查 text 和 rating（1–5 星）");
  return {rows:valid,skipped:bad+rows.length-valid.length,limited};
}

function summarize(rows){
  const low=rows.filter(r=>r.rating<=2);
  const counts=topics.map(([name,,action])=>({name,action,n:low.filter(r=>r.tags.includes(name)).length}))
    .filter(t=>t.n).sort((a,b)=>b.n-a.n);
  const bins=new Map();
  const sentiments={pos:0,neg:0,neu:0,unk:0};
  let total=0;
  for(const r of rows){
    total+=r.rating;sentiments[r.sent]++;
    if(!r.date)continue;
    const m=r.date.slice(0,7);
    if(!bins.has(m))bins.set(m,{m,n:0,low:0});
    const b=bins.get(m);b.n++;if(r.rating<=2)b.low++;
  }
  return {n:rows.length,mean:rows.length?total/rows.length:0,low:low.length,counts,sentiments,
    months:Array.from(bins.values()).sort((a,b)=>a.m.localeCompare(b.m))};
}
function demo(){
  const products=["Glow Box","Tea Club","Snack Studio","Paper & Co."];
  const examples=[
    ["Terrible value and too expensive for the money.","Disappointed with the tiny sample size.","Broken on arrival. Poor packaging.","Same items every month. Waste of money.","Poor quality, everything feels cheap.","Slow delivery and missing items.","I cannot cancel my renewal. Bad customer service."],
    ["Average selection, nothing special.","Just okay for the price.","Standard quality and normal packaging."],
    ["Great price and excellent selection!","Perfect gift. I love it!","Great value for money, highly recommend.","Fast delivery and everything was in great condition.","Excellent quality and a nice variety.","Amazing products, very happy with this box."]];
  let seed=23;
  function rand(){seed=(Math.imul(seed,1664525)+1013904223)>>>0;return seed/4294967296;}
  const rows=[];
  for(let i=0;i<24;i++){
    const count=Math.round(42+i*2.8+rand()*35+18*Math.sin(i*1.7));
    for(let j=0;j<count;j++){
      const p=Math.floor(rand()*products.length),num=rand();
      const k=num<.11+p*.034+i*.002?0:num<.3?1:2;
      const group=examples[k];
      rows.push(normalize({parent_asin:products[p],text:group[Math.floor(rand()*group.length)],
        rating:k===1?3:k===0?1+Math.round(rand()):4+Math.round(rand()),
        timestamp:Date.UTC(2022,i,1+Math.floor(rand()*28)),verified_purchase:rand()>.15}));
    }
  }
  return rows;
}
if(typeof module!=="undefined") module.exports={predict,byStars,normalize,parseFile,summarize,demo};
