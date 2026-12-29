"use strict";
// Keep only filters. A previous question never becomes part of the next model request.
const ReviewTurns=(()=>{
  const bands={low:"低星",middle:"三星",high:"高星",all:"全部星级"};
  const prompts=["低星里多少条提到退款？","只看 2022 年呢？","只看已验证购买","换成配送呢？"];
  function resolve(input,config,previous={}){
    let rest=input.trim().toLowerCase().replace(/\s+/g,"");
    if(!rest||rest.length>250)throw Error("请输入 1–250 个字符。");
    if(/为什么|原因|怎么办|预测|趋势|对比|比较|相比|增长|减少|最多|最少|排名|分别|除了|不含|未验证|不包括|至今|去年|今年|上年|前一年|最近|多久|时间多长|几天/.test(rest))
      throw Error("这里只查询含词的评论数量。请指定一个主题和筛选范围。");
    let changed=false;
    function choose(rules,prior,name){
      let choice;
      for(const [pattern,value] of rules){
        if(!pattern.test(rest))continue;
        if(choice!==undefined)throw Error("一次只能查一个"+name+"。");
        choice=value;changed=true;
        rest=rest.replace(pattern,"");
      }
      return choice??prior;
    }
    const years=Array.from(rest.matchAll(/(?:19|20)\d{2}/g),m=>m[0]);
    if(years.length>1)throw Error("一次只能查一个年份。");
    if(years.length&&!config.years.includes(years[0]))throw Error("可查年份为 "+config.years.join("、")+"。");
    const year=choose([[/全部年份|所有年份|不限年份|历年|全年份/,""],[/(?:19|20)\d{2}年?/,years[0]]],previous.year??"","年份");
    const scope=choose([[/差评|低星|负面|一二星|1[-~–至]2星/,"low"],[/三星|3星|中评|中性/,"middle"],
      [/好评|高星|正面|四五星|4[-~–至]5星/,"high"],[/全部星级|不限星级|所有星级|全部评分/,"all"]],previous.scope??"all","星级组");
    if(/[1245一二四五]星/.test(rest))throw Error("请选择低星（1–2 星）、三星或高星（4–5 星）。");
    const product=choose([[/(?:商品|产品|换成|只看)[aａ]|a款/,config.pair[0]??null],
      [/(?:商品|产品|换成|只看)[bｂ]|b款/,config.pair[1]??null],
      [/全部商品|所有商品|不限商品|全库/,""]],previous.product??"","商品");
    const verified=choose([[/不限购买状态|不限购买|不限验证|全部购买|取消验证|取消购买筛选/,false],
      [/已验证购买|已验证|验证购买|已核实/,true]],previous.verified??false,"购买范围");
    let topics=config.intents.filter(([,pattern])=>new RegExp(pattern.replace(/ /g,""),"i").test(rest));
    if(topics.some(([t])=>["延误","漏液","破损","缺件"].includes(t)))
      topics=topics.filter(([t])=>!["配送","包装"].includes(t));
    if(topics.length>1)throw Error("请分开查："+topics.map(t=>t[0]).join("、"));
    if(!topics.length){
      rest=rest.replace(/那|只看|换成|改成|换到|看看|改为|如果|呢|的|有多少条|多少|条|评论|里|中|再|就|吗|[?？。，,！!]/g,"");
      if(!changed||!previous.topic||rest)throw Error("请明确一个主题，如退款、配送、价格或质量。");
    }
    const topic=topics[0]?.[0]??previous.topic;
    const index=config.intents.findIndex(t=>t[0]===topic);
    if(index<0)throw Error("请重新选择主题。");
    const keywords=config.intents[index][2];
    const summary=[topic,year?year+" 年":"全部年份",bands[scope],product||"全部商品",
      verified?"已验证购买":"不限购买状态"].join(" · ");
    return {topic,index,keywords,scope,year,product,verified,summary};
  }
  function lookup(state,report){
    const id=[state.year,state.scope,state.product,Number(state.verified)].join("/");
    const group=report.groups[id];
    if(!group)return null;
    const hits=group.hits[state.index];
    return {hits,total:group.n,rate:(100*hits/group.n).toFixed(2)+"%"};
  }
  return {resolve,lookup,prompts};
})();
if(typeof module!=="undefined")module.exports=ReviewTurns;
