// Reuse the offline dashboard's tokenization, prediction and topic matching.
"use strict";
const {normalize,summarize,byStars}=require("../core.js");
const fs=require("node:fs");
const {model,rows}=JSON.parse(fs.readFileSync(0,"utf8"));
globalThis.MODEL=model;
const all=rows.map(normalize);
const dates=all.map(r=>r.date).sort();
const years=[...new Set(dates.map(d=>d.slice(0,4)))];
const groups={};
for(const year of ["all",...years]){
  for(const scope of ["any","verified"]){
    const sample=all.filter(r=>(year==="all"||r.date.startsWith(year))&&(scope==="any"||r.verified));
    const {n,counts,sentiments,months}=summarize(sample);
    const stars=[1,2,3,4,5].map(k=>sample.filter(r=>r.rating===k).length);
    const products=new Set(sample.map(r=>r.product)).size;
    const disagreements=sample.filter(r=>r.sent!=="unk"&&r.sent!==byStars(r.rating)).length;
    groups[year+"/"+scope]={n,stars,products,sentiments,disagreements,
      topics:counts.map(({name,n})=>[name,n]),
      months:year==="all"?[]:months.map(({m,n,low})=>[m,n,low])};
  }
}
process.stdout.write(JSON.stringify({years,groups,start:dates[0],end:dates.at(-1)}));
