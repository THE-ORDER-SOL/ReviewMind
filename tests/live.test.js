const test=require("node:test");
const assert=require("node:assert/strict");
const fs=require("node:fs");
const vm=require("node:vm");
const path=require("node:path");
const read=file=>fs.readFileSync(path.join(__dirname,"..",file),"utf8");

// Simulate the DOM output sinks and HTTP boundary. No model or network is needed.
async function setup(ready){
  const nodes={},requests=[];
  function make(){
    return {style:{},dataset:{},value:"",children:[],classList:{toggle(){}},
      append(...values){this.children.push(...values);},
      replaceChildren(...values){this.children=values;}};
  }
  for (const [,id] of read("live.html").matchAll(/id="([^"]+)"/g))nodes[id]=make();
  const document={getElementById:id=>nodes[id],querySelectorAll:()=>[],createElement:make};
  async function fetch(url,opts){
    let data;
    if(url==="/api/status")data={ready,user:null};
    else {
      assert.equal(url,"/api/predict");
      const {texts,save}=JSON.parse(opts.body);
      assert.equal(save,false);
      requests.push(texts);
      data={results:texts.map(text=>({text,label:"neg",scores:{neg:.52,neu:.41,pos:.07}}))};
    }
    return {ok:true,status:200,json:async()=>data};
  }
  const scope=vm.createContext({document,performance,fetch});
  for(const file of ["core.js","live.js"])vm.runInContext(read(file),scope);
  await new Promise(resolve=>setImmediate(resolve));
  return {nodes,requests};
}
test("live form keeps input order across batches and displays API scores",async()=>{
  const {nodes,requests}=await setup(true);
  const lines=Array.from({length:33},(_,i)=>"Sample "+i);
  nodes.texts.value=lines.join("\n");
  await nodes.run.onclick();
  assert.deepEqual(requests.map(chunk=>chunk.length),[16,16,1]);
  assert.deepEqual(requests.flat(),lines);
  assert.equal(nodes.records.children.length,33);
  assert.equal(nodes.reading.children[1].textContent,"Sample 0");
  assert.ok(nodes.reading.children.some(group=>group.children.some(x=>x.textContent==="52.00%")));
  assert.equal(nodes.save.disabled,true);
});
test("no checkpoint keeps prediction unavailable without substituting demo scores",async()=>{
  const {nodes,requests}=await setup(false);
  assert.equal(nodes.run.disabled,true);
  assert.match(nodes.status.textContent,/微调权重/);
  nodes.texts.value="Amazing service";
  await nodes.run.onclick();
  assert.equal(requests.length,0);
});
