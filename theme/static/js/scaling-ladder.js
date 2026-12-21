// The article also includes the results as regular HTML tables.
(() => {
'use strict';
document.querySelectorAll('figure[data-scaling-ladder][hidden]').forEach(f => { f.hidden=false; });
const data={"pairs":[[[3.652842043473064,3.941490452720292],[3.899636788101775,3.895908542214148]],[[3.6802909692795978,3.959113495574462],[3.9125861336317738,3.9028679123358194]],[[3.666128189452117,3.9400253811354267],[3.9061618200561266,3.9079596110339203]]],"rows":[{"tier":"S1","ce":2.999923603138696,"cost":6.5751654334464},{"tier":"S2","ce":1.5413584289846796,"cost":32.7245906313216},{"tier":"S3","ce":1.2189675887117035,"cost":115.38316253567386},{"tier":"S4","ce":1.0519325861600919,"cost":327.200583670825}],"p":{"exponent":-0.31884250112692075,"flat_ce":1.2189675887117035,"method":"logCE-logFLOPs-OLS-v1","predicted_ce":0.823382895590907},"score":{"forecast_sha256":"3eea42738a0089d109cfec5c40e5e4ab9e802833b2fce37a21a214feeca6eb66","observed_ce":1.0519325861600919,"signed_error":-0.22854969056918484,"flat_signed_error":0.16703500255161163,"absolute_error_advantage":-0.061514688017573205,"improved":true,"closer":"flat"}};

const el=id=>document.getElementById(id),buttons=[...document.querySelectorAll('[data-scaling-ladder] button[data-index]')];
if(matchMedia('(prefers-reduced-motion: reduce)').matches){
  const v=el('orbit'); v.autoplay=false;v.pause();
}
const grid=el('pair-grid');
grid.innerHTML='<div class="pairrow"><span>Seed</span><span>4 passes</span><span style="text-align:center">← Lower</span><span>1 pass</span></div>';
for(const [i] of data.pairs.entries()){
  grid.insertAdjacentHTML('beforeend','<div class="pairrow"><span>'+(81041+i)+'</span><span></span><div aria-hidden="true" class="track"><i></i><i></i></div><span></span></div>');
}
function pairs(column){
  const scale=v=>((v-3.62)/.36*100)+'%';
  let total=0;
  for(const [i,pair] of data.pairs.entries()){
    const a=pair[0][column],b=pair[1][column],row=grid.children[i+1];
    row.children[1].textContent=a.toFixed(4);row.children[3].textContent=b.toFixed(4);
    row.style.setProperty('--four',scale(a));row.style.setProperty('--one',scale(b));
    total+=b-a;
  }
  for(const btn of buttons) btn.setAttribute('aria-pressed',Number(btn.dataset.index)===column);
  el('pair-copy').textContent=(column?'On unseen text, one fresh pass won all three pairs.':'Late in training, four passes won all three pairs.')+
    ' The mean gap was '+Math.abs(total/data.pairs.length).toFixed(4)+' nats per token.';
}
for(const b of buttons)b.addEventListener('click',()=>pairs(+b.dataset.index));
pairs(0);
function supply(){
  const p=+el('mix-share').value,repeated=10*(p-10),max=10000/p;
  el('percent').value=p+'%';
  el('guides').style.width=(100-p)+'%';el('fresh').style.width='10%';el('again').style.width=(p-10)+'%';
  el('mix-copy').textContent=(repeated?repeated+' million of the billion training tokens would be repeats.':'Every example fits in a single pass.')+
     ' The largest one-pass run at this mix is '+max.toLocaleString('en-US',{maximumFractionDigits:1})+' million tokens.';
}
el('mix-share').addEventListener('input',supply);supply();
const chart=el('plot'),reveal=el('reveal'),p=data.p,rows=data.rows;
let showing=false,logAxis=true;
const axisButtons=Array.from(document.querySelectorAll('[data-scaling-ladder] button[data-axis]'));
for(const button of axisButtons){
  button.onclick=()=>{
    logAxis=button.dataset.axis==='log';
    for(const b of axisButtons)b.setAttribute('aria-pressed',button===b);
    redraw();
  };
}
function redraw(){
  const w=chart.clientWidth;
  if(!w)return;
  const narrow=w<570,h=narrow?290:350,l=narrow?37:52,r=w-(narrow?25:59),bottom=h-67;
  const xmin=Math.log(rows[0].cost),span=Math.log(rows[3].cost)-xmin;
  const x=u=>l+(r-l)*u;
  const y=v=>bottom-(bottom-44)*(logAxis?Math.log2(v/.5)/3:(v-.45)/2.85);
  const scale=r=>x((Math.log(r.cost)-xmin)/span);
  const curve=u=>p.predicted_ce*Math.exp((u-1)*span*p.exponent);
  let s='<svg xmlns="http://www.w3.org/2000/svg" width="'+w+'" height="'+h+'" role="img" aria-label="'+(logAxis?'Log–log':'Linear loss against log compute')+' plot of development loss and the power law fitted to S1–S3">';
  function label(u,v,text,anchor='middle',c='#0f1e34',sz=narrow?12:14){
    s+='<text x="'+u+'" y="'+v+'" text-anchor="'+anchor+'" style="font-family:var(--mono)" font-size="'+sz+'" fill="'+c+'">'+text+'</text>';
  }
  function line(points,color,dash='',weight=1){
    s+='<polyline points="'+points.join(' ')+'" fill="none" stroke="'+color+'" stroke-dasharray="'+dash+'" stroke-width="'+weight+'"/>';
  }
  label(3,16,'Loss · nats/token · '+(logAxis?'log scale':'linear scale'),'start','#445566');
  for(const tick of (logAxis?[.5,1,2,4]:[1,2,3])){
    line([[l-4,y(tick)],[r+7,y(tick)]],'#e7e6e3');label(l-12,y(tick)+5,tick,'end','#666');
  }
  if(!logAxis)line([[l,bottom],[r,bottom]],'#999');
  s+='<rect id="repeat-s3" x="'+(r-4.5)+'" y="'+(y(p.flat_ce)-4.5)+'" width="9" height="9" fill="#007166"/>';
  line(logAxis?[[l,y(curve(0))],[r,y(curve(1))]]:Array.from({length:151},(_,i)=>[x(i/150),y(curve(i/150))]),'#2045db','',2.5);
  for(const [i,row] of rows.entries()){
    const u=scale(row);
    label(u,bottom+22,row.tier);
    label(u,bottom+43,row.cost.toFixed(narrow?1:2),'middle','#666',narrow?11:13);
    if(i===3&&!showing)continue;
    const v=y(row.ce);
    s+='<circle r="5" cx="'+u+'" cy="'+v+'" fill="#0f1e34" stroke="#fff" stroke-width="1.5"/>';
    // S4 is read out immediately under the plot. Keep its three symbols distinct.
    const yOffset=i===1?-22:i===0&&logAxis&&narrow?10:16;
    if(i<3)label(i===0?u+6:u,v-yOffset,row.ce.toFixed(3),i===0?'start':'middle');
  }
  s+='<path d="M '+(r-5)+' '+y(p.predicted_ce)+' l 5 -5 5 5 -5 5 z" fill="#2045db"/>';
  label(r+5,y(p.predicted_ce)+19,p.predicted_ce.toFixed(3),'end','#2045db');
  label((r+l)/2,h-2,'Compute · PFLOP · log scale','middle','#565655',narrow?11:12);
  chart.innerHTML=s+'</svg>';
}
if(data.score){
  reveal.hidden=false;
  reveal.onclick=()=>{showing=!showing;update()};
}
function update(){
  reveal.textContent=showing?'Hide S4':'Reveal S4';reveal.setAttribute('aria-pressed',showing);
  const score=data.score;
  el('score-copy').textContent=showing?(
    'S4 measured '+score.observed_ce.toFixed(3)+'. Absolute error was '+Math.abs(score.observed_ce-p.predicted_ce).toFixed(3)+
    ' for the fit and '+Math.abs(score.observed_ce-p.flat_ce).toFixed(3)+' for repeating S3.'):
    'Two forecasts for S4. The fit predicts '+p.predicted_ce.toFixed(3)+'. Repeating S3 gives '+p.flat_ce.toFixed(3)+'. '+
    (score?'Reveal the measurement to compare.':'The fourth result is pending.');
  redraw();
}
update();new ResizeObserver(redraw).observe(chart);

if (!matchMedia('(prefers-reduced-motion: reduce)').matches) {
  el('orbit').play().catch(() => {});
}
})();
