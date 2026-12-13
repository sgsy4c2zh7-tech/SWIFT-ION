export const label=n=>n==null?'欠測':n===0?'I0':n>0?'Ip'+n:'In'+(-n);
const colors=['#635bdf','#3776c9','#75a8e7','#6c9a80','#d5b84b','#f28a42','#ec5262'];
export function rowIndex(data){return new Map((data?.rows||[]).map(r=>[r.station+'|'+Date.parse(r.valid_at),r]));}
export function medianSeries(rows,station,index){return {name:'27日間中央値',color:'#eeeeee',points:rows.map(r=>({x:r.ms,y:index.get(station+'|'+r.ms)?.median_mhz??null}))};}
export function appendStorm(panel,station,rows,index,data){
 const wrap=document.createElement('div');wrap.style.margin='12px 0';
 const list=rows.map(r=>index.get(station+'|'+r.ms)).filter(Boolean);
 const future=list.filter(r=>r.prospective);const valid=future.filter(r=>r.forecast_scale!=null);
 const title=document.createElement('div');title.style.fontWeight='bold';title.textContent='電離圏嵐予報（foF2）';wrap.append(title);
 const info=document.createElement('div');info.className='meta';const pos=valid.length?Math.max(0,...valid.map(r=>r.forecast_scale)):null,neg=valid.length?Math.min(0,...valid.map(r=>r.forecast_scale)):null;
 info.textContent=`正相 最大 ${label(pos)} ／ 負相 最大 ${label(neg)} ｜ 判定 ${valid.length}/${future.length}点 ｜ 27日中央値 ${list.filter(r=>r.median_mhz!=null).length}/${list.length}点`;wrap.append(info);
 const modes=[...new Set(valid.map(r=>r.coefficient_source))];const note=document.createElement('div');note.className='meta';note.textContent=modes.length?modes.join(' / ')+'（暫定・提供係数、NICT公式指数ではありません）':'統計係数または観測不足：I-scaleは欠測';wrap.append(note);
 for(const [field,name] of [['forecast_scale','予報'],['observed_scale','観測由来']]){
  const heading=document.createElement('div');heading.className='meta';heading.textContent=name;wrap.append(heading);
  const bar=document.createElement('div');bar.style.cssText='display:flex;height:21px;overflow:hidden;border-radius:4px;background:#253342';
  for(const r of rows){const value=index.get(station+'|'+r.ms)?.[field];const cell=document.createElement('span');cell.style.cssText='flex:1;min-width:0;background:'+(value==null?'#253342':colors[value+3]);cell.title=new Date(r.ms).toISOString()+' '+label(value);bar.append(cell)}wrap.append(bar);
 }
 const legend=document.createElement('div');legend.style.cssText='display:flex;flex-wrap:wrap;gap:5px;font-size:11px;margin-top:5px';for(let n=-3;n<=3;n++){const x=document.createElement('span');x.style.cssText='padding:1px 5px;border-radius:3px;background:'+colors[n+3]+';color:#08131b';x.textContent=label(n);legend.append(x)}wrap.append(legend);
 const ev=document.createElement('div');ev.className='meta';const es=(data?.events||[]).filter(e=>e.station===station);ev.textContent=es.length?es.map(e=>`${e.direction==='positive'?'Ip':'In'}${e.level} ${e.start.slice(5,16).replace('T',' ')}～${e.end.slice(5,16).replace('T',' ')} UTC (${e.duration_h}h)`).join(' ／ '):valid.length?'2時間継続条件を満たすイベントなし（欠測区間を除く）':'イベント判定不可';wrap.append(ev);panel.append(wrap);
}
export function stormSheets(data){const rows=data?.rows||[];const skill=[];for(const [mode,s] of Object.entries(data?.skill||{})){for(const [group,m] of [['overall',s.overall],...Object.entries(s.by_day).map(([k,v])=>['day '+k,v]),...Object.entries(s.by_kp)])skill.push([mode,group,m.n,m.exact_pct,m.within1_pct,m.positive.detection_pct,m.positive.false_alarm_pct,m.negative.detection_pct,m.negative.false_alarm_pct]);}return [{name:'I_scale_30min',rows:[['Station','Valid UTC','Issued UTC','Median MHz','Reference days','mu','sigma','Coefficient source','Forecast MHz','Deviation %','Forecast Z','Forecast I-scale','Observed MHz','Observed I-scale','Prospective'],...rows.map(r=>[r.station,r.valid_at,r.issued_at,r.median_mhz,r.reference_n,r.mu,r.sigma,r.coefficient_source,r.model_mhz,r.forecast_deviation_pct,r.forecast_z,label(r.forecast_scale),r.observed_mhz,label(r.observed_scale),r.prospective?'Yes':'No'])]},{name:'I_scale_events',rows:[['Station','Direction','Level','Start UTC','End UTC','Duration h'],...(data?.events||[]).map(e=>[e.station,e.direction,e.level,e.start,e.end,e.duration_h])]},{name:'I_scale_skill',rows:[['Coefficient cohort','Group','N','Exact %','Within one %','Ip detection %','Ip false alarm %','In detection %','In false alarm %'],...skill]}];}
export function appendStormSkill(parent,data){
 const root=document.createElement('section');root.className='tablebox';root.id='iScaleSkill';
 const h=document.createElement('h2');h.textContent='I-scale 365日検証（発表時点の基準値を固定）';root.append(h);
 const msg=document.createElement('p');msg.className='meta';msg.textContent='30分点単位の検出率・空振り率。予報期間は0–24h / 24–48h / 48–72h。暫定係数と提供係数を区別。観測Kp不明は別集計。イベント単位の時刻誤差は未実装。';root.append(msg);
 if(data){const button=document.createElement('button');button.textContent='27日中央値・I-scale CSV';button.onclick=()=>{const rows=stormSheets(data)[0].rows;const csv=rows.map(r=>r.map(v=>'"'+String(v??'').replace(/"/g,'""')+'"').join(',')).join('\r\n');const url=URL.createObjectURL(new Blob(['\uFEFF',csv],{type:'text/csv;charset=utf-8'}));const a=document.createElement('a');a.href=url;a.download='SWIFT-ION_27day_median_I_scale.csv';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)};root.append(button)}
 const rows=stormSheets(data)[2].rows;const table=document.createElement('table');for(const [i,row] of rows.entries()){const tr=document.createElement('tr');for(const x of row){const c=document.createElement(i===0?'th':'td');c.textContent=x??'—';tr.append(c)}table.append(tr)}root.append(table);parent.after(root);
}
