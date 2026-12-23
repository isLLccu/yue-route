"use strict";
const $ = id => document.getElementById(id);
const pct = n => (100*n).toFixed(1) + "%";
const esc = s => String(s).replace(/[&<>"']/g, c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
let w=3, counter=0, names={}, last=null;
async function api(path, body){
  const options=body?{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)}:{};
  const res=await fetch(path, options), data=await res.json();
  if(!res.ok) throw Error(data.error||"数据不可用");
  return data;
}
function rail(route){
  const stops=[], lines=[], changes=new Set();
  for(const seg of route.segments){
    if(stops.length) changes.add(stops.length-1);
    else stops.push(seg.stations[0]);
    for(const name of seg.stations.slice(1)){
      lines.push(seg);
      stops.push(name);
    }
  }
  if(!stops.length) return '<div class="gain">起点和终点相同，无须乘车。</div>';
  const last=stops.length-1, span=Math.max(770,last*48+114), x=i=>57+(span-114)*i/last;
  let svg='<svg viewBox="0 0 '+span+' 147" role="img" aria-label="沿途车站示意图" style="min-width:'+Math.round(span*.78)+'px">';
  lines.forEach((l,i)=>{
    svg+='<line x1="'+x(i)+'" x2="'+x(i+1)+'" y1="73" y2="73" stroke="'+l.color+'" stroke-width="8" '+(l.kind==="walk"?'stroke-dasharray="6 7"':'')+'/>';
  });
  stops.forEach((name,i)=>{
    const bold=changes.has(i)||i===0||i===last;
    const col=changes.has(i)?"#193b3a":(lines[i]||lines[last-1]).color;
    svg+='<g transform="translate('+x(i)+' 73)" text-anchor="middle"><circle r="'+(bold?10:6.5)+'" stroke="'+col+'" stroke-width="'+(bold?4:3)+'" fill="white"/>';
    if(bold)svg+='<circle r="4" fill="'+col+'"/>';
    svg+='<text y="'+(i%2?-25:37)+'" font-size="'+(bold?17:15)+'" font-weight="'+(bold?700:500)+'" fill="'+(bold?"#132e30":"#48635f")+'">'+esc(name)+'</text>';
    if(changes.has(i))svg+='<text y="'+(i%2?-46:57)+'" fill="#50726b" font-size="12">换乘</text>';
    svg+='</g>';
  });
  return '<div class="map">'+svg+'</svg></div>';
}
function proof(d){
  let rows="";
  for(const [k,label] of [["from","起"],["to","终"]]){
    const a=d[k], line=a.repair?"字序或重字复核":a.exact?"词典命中":a.accepted?"近似匹配":"请确认站名";
    rows+='<div class="evidence"><span class="code">'+label+'</span><div class="data"><b>'+esc(a.accepted?a.name:a.token)+'</b><small>'+line+(a.exact?'':' · '+esc(a.token))+'</small></div><span class="confvalue">'+(a.repair?"复核":pct(a.confidence))+'</span></div>';
  }
  $("confidence").innerHTML='<div class="title"><h2>站名识别</h2><span class="badge">阈值 '+d.threshold.toFixed(2)+'</span></div>'+rows+
    '<div class="hint">百分比为首选站名的模型分数。复核命中时以唯一匹配的站名为准。</div>';
}
function bars(r){
  const t=r.expanded, diff=1-t.dual/t.dijkstra;
  const vals=[["Dijkstra",t.dijkstra,""],["A* · 站点下界",t.station,"mid"],["A* · 双下界",t.dual,"last"]];
  const max=Math.max(...vals.map(a=>a[1]));
  $("counts").innerHTML='<div class="title"><h2>搜索对比</h2><small>有效出队数</small></div>'+vals.map(([label,v,c])=>
    '<div class="barwrap"><div class="axis"><span>'+label+'</span><b>'+v+'</b></div><div class="bar"><div class="'+c+'" style="width:'+pct(v/max)+'"></div></div></div>').join("")+
    '<div class="gain">三种搜索的最优代价均为 <b>'+r.cost+'</b>。<br>双下界比 Dijkstra '+(diff>=0?'少':'多')+'出队 <b>'+pct(Math.abs(diff))+'</b>。</div>';
}
function idle(){
  $("counts").innerHTML='<h2>搜索对比</h2><div class="gain">确认起点与终点后，再比较三种搜索方法。</div>';
}
function show(data){
  last=data;
  const d=data.link, o=$("output");
  proof(d);
  if(data.status==="clarify"){
    idle();
    const key=d.from.accepted?"to":"from", a=d[key];
    const candidates=[...new Set([...(a.repair||[]), ...a.candidates.map(z=>z.name)])].slice(0,3);
    o.innerHTML='<div class="empty"><h1>请确认'+(key==="to"?"终点":"起点")+'「'+esc(a.token)+'」</h1><p>当前证据不足，已暂停搜索。请选择实际车站，或修改上方问句。</p>'+
      candidates.map(x=>'<button class="pick" data-v="'+esc(x)+'"><b>'+esc(x)+'</b><small>'+esc(names[x][2])+'</small><span>选这个站　→</span></button>').join("")+
      (candidates.length?"":'<div class="note">未找到相近站名，请输入已收录的港铁站。</div>')+'</div>';
    o.querySelectorAll(".pick").forEach(b=>b.onclick=()=>{
      const val=z=>z.accepted?z.name:z.token;
      $("q").value=(key==="from"?b.dataset.v:val(d.from))+" → "+(key==="to"?b.dataset.v:val(d.to));
      run();
    });
    return;
  }
  if(data.status==="blocked"){
    idle();o.innerHTML='<div class="empty"><h1>模拟封站后无法连通</h1><p>请取消封站或修改起点与终点。</p></div>';return;
  }
  const r=data.route;
  bars(r);
  const notes=[d.from,d.to].filter(t=>!t.exact).map(t=>esc(t.token)+' → '+esc(t.name));
  const legs=r.segments.map(s=>'<div class="leg" style="--rail:'+s.color+'"><i class="track"></i><span class="line">'+s.name+'</span><b>'+s.stations[0]+'<span class="between">→</span>'+s.stations.at(-1)+'</b><span class="toward">'+(s.toward?'往 '+s.toward+'　·　'+(s.stations.length-1)+' 站':'跨站步行')+'</span></div>').join("");
  o.innerHTML='<div class="head"><h1>'+r.start+'<span>→</span>'+r.target+'</h1><div class="badge '+(r.closed?'warning':'')+'">'+(r.closed?'模拟关闭 '+r.closed:'A* 双下界')+'</div>'+
    '</div><div class="sub"><b>'+r.rides+'</b> 站<span>/</span><b>'+r.changes+'</b> 次换接<span>/</span>总代价 <b>'+r.cost+'</b><span>/</span>换接权重 '+r.penalty+'</div>'+
    (notes.length?'<div class="note">站名已匹配为　'+notes.join('　·　')+'　请核对</div>':'')+rail(r)+'<div class="legs">'+legs+'</div>';
}
async function run(){
  const id=++counter;
  try{
    const result=await api("/api/ask",{query:$("q").value,penalty:w,closed:$("closed").value});
    if(id===counter)show(result);
  }catch(err){
    if(id!==counter)return;
    $("output").innerHTML='<div class="note">'+esc(err.message)+'</div>';
    $("confidence").innerHTML="<h2>请检查输入</h2>";idle();
  }
}
function tab(st){
  $("home").classList.toggle("active",!st);$("bench").classList.toggle("active",st);
  $("search").hidden=st;$("stats").hidden=!st;
}
function table(head,rows){
  return '<table><thead><tr>'+head.map(s=>'<th>'+s+'</th>').join("")+'</tr></thead><tbody>'+rows.map((r,i)=>'<tr class="'+(i===rows.length-1?'best':'')+'">'+r.map(c=>'<td>'+c+'</td>').join("")+'</tr>').join("")+'</tbody></table>';
}
async function results(){
  tab(true);
  try{
    const {summary:s,validation:v}=await api("/api/results");
    const left=[["仅精确命中","exact"],["总取第一名","always"],["相似度阈值","score"],["去掉竞争特征","ablation"],["逻辑回归","full"]].map(([n,k])=>{
      const a=s.metrics[k].test;return [n,a.correct,a.wrong,a.defer,pct(a.coverage)];
    });
    const t=v.heldout.all.review, c=v.cases.all.review;
    left.push(["增加字序复核",t.right,t.wrong,t.defer,pct((t.right+t.wrong)/v.heldout.all.n)]);
    const right=[0,8,3].map(i=>{
      const a=s.routing[i];return [i,...["dijkstra","station","dual"].map(k=>a[k].mean.toFixed(2)),pct(1-a.dual.mean/a.dijkstra.mean)];
    });
    const n=Object.values(s.routing).reduce((a,r)=>a+r.verified,0);
    $("stats").innerHTML='<h1>实验结果</h1><div class="grid"><section class="card"><div class="title"><h2>问句识别与澄清</h2><span class="badge">'+v.heldout.all.n+' 条合成问句</span></div>'+
      table(["方法","正确","错误","澄清","覆盖率"],left)+
      '<p class="hint">按车站分组划分。字序复核来自首轮错误分析，同一批问句的回测只能用于诊断。</p></section>'+
      '<section class="card"><div class="title"><h2>平均有效出队数</h2><span class="badge">每组 '+s.routing[3].n+' 个有向站对</span></div>'+
      table(["权重","Dijkstra","站点 A*","双下界 A*","较基线减少"],right)+
      '<div class="gain"><b>'+n.toLocaleString("en-US")+'</b> 组代价与 Floyd–Warshall 一致</div>'+
      '<p class="sub">统计量为出队次数，不含下界计算耗时。</p></section></div>'+
      '<section class="card extra"><h2>额外功能用例</h2><p>36 条另拟问句中，系统答对 '+c.right+' 条，答错 '+c.wrong+' 条，另有 '+c.defer+' 条请求确认。英文缩写 Mong Kok E 仍可能被误配到旺角。</p></section>';
  }catch(e){$("stats").textContent=e.message;}
}
$("home").onclick=()=>tab(false);$("bench").onclick=results;
$("form").onsubmit=e=>{e.preventDefault();run();};
$("closed").onchange=run;
$("clear").onclick=()=>{$("q").value="";$("q").focus();};
function changeMode(el){
  w=Number(el.dataset.w);
  document.querySelectorAll("[data-w]").forEach(b=>b.classList.toggle("selected",b===el));
}
document.querySelectorAll("[data-q]").forEach(el=>el.onclick=()=>{
  $("q").value=el.dataset.q;$("closed").value="";changeMode(document.querySelector('[data-w="3"]'));run();
});
document.querySelectorAll("[data-w]").forEach(el=>el.onclick=()=>{changeMode(el);run();});
async function init(){
  const data=await api("/api/stations");
  names=data.names;
  $("size").textContent=Object.keys(data.lines).length+" 条线路，"+data.stations.length+" 座车站";
  data.stations.forEach(x=>$("closed").add(new Option(x,x)));
  await run();
}
init().catch(e=>$("output").textContent=e.message);
