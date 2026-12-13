function reviewUnits(all){
 const units=[],sets=new Map();
 for(const r of all){
  const match=r.title.match(/主图\s*(\d+)/),setId=r.setId||(match&&match[1]);
  if(r.group!=='主图'||!setId||!r.out){units.push(r);continue}
  const id='set/'+setId;
  if(!sets.has(id)){const unit={id,group:r.group,title:'主图 '+setId+' · 整套',refs:[],out:r.out,members:[],note:'核对三个规格的主体裁切、品牌标识和文字层级。'};sets.set(id,unit);units.push(unit)}
  const unit=sets.get(id);unit.members.push(r);for(const k of r.refs)if(!unit.refs.includes(k))unit.refs.push(k)
 }
 return units
}
function oldOpinions(r){return (r?.members||[]).filter(m=>decisions[m.id]).map(m=>m.title+'　'+value(m).status+'　'+value(m).memo).join('\n')}
function ownedBy(f,r){return !!r&&(f.row===r.id||r.members?.some(m=>m.id===f.row))}
let selectedRatio='1:1';
function ratioOf(member){return member.title.match(/\d+\s*[:：]\s*\d+/)?.[0].replace(/\s/g,'').replace('：',':')||member.title}
function drawSet(unit){
 const board=$('setGrid'), member=unit.members.find(m=>ratioOf(m)===selectedRatio)||unit.members[0];
 selectedRatio=ratioOf(member);
 const tabs=$('ratioTabs');tabs.replaceChildren(...unit.members.map(m=>{
  const ratio=ratioOf(m), button=btn(ratio,()=>{selectedRatio=ratio;drawSet(unit);tabs.querySelector('[aria-pressed="true"]').focus({preventScroll:true})});
  button.setAttribute('aria-pressed',String(m===member));return button
 }));
 board.replaceChildren();
 for(const [label,ids] of [[(project.referenceLabel||'参考')+' · 原图',member.refs],[(project.resultLabel||'实导')+' · 交付图',[member.out]]]){
  const frame=document.createElement('figure'),caption=document.createElement('figcaption');
  const title=document.createElement('strong');title.textContent=label;
  const names=document.createElement('small');names.textContent=ids.map(id=>images[id].name).join(' ＋ ');caption.append(title,names);
  const well=document.createElement('div');well.className='pairImage';
  for(const id of ids)well.append(picture(id));
  frame.append(caption,well);board.append(frame)
 }
}
const rail=$('railList'),paneIds=['left','right'],cache=new Map();
let detailScale=1,continuous=true,railKey='',pageKey='',scrollFrame=0;
const longMode=()=>continuous&&/详情/.test(group);
function imageUrl(id){
 if(!cache.has(id)){const a=images[id],bin=atob(a.data),bytes=Uint8Array.from(bin,c=>c.charCodeAt(0));cache.set(id,URL.createObjectURL(new Blob([bytes],{type:a.mime||'image/jpeg'})))}
 return cache.get(id)
}
function picture(id){
 const a=images[id],im=new Image();im.alt=a.name;im.title=a.name+' · 放大';if(a.w&&a.h){im.width=a.w;im.height=a.h}im.src=imageUrl(id);
 im.onclick=()=>{$('zname').textContent=a.name;$('large').src=im.src;$('large').style.width=im.naturalWidth+'px';$('zoom').showModal()};return im
}
function showImages(el,ids){el.replaceChildren(...ids.map(picture));el.classList.toggle('fit',fit);el.scrollTop=el.scrollLeft=0}
function gotoItem(n){document.querySelector('.workarea').scrollTop=0;idx=n;render();if(longMode())alignPages(idx,0)}
function updateItem(list){
 current=list[idx]||null;$('title').textContent=current?.title||'没有符合筛选的项目';
 $('srcname').textContent=current?current.refs.map(k=>images[k].name).join(' ＋ '):'';
 $('outname').textContent=current?.out?images[current.out].name:'';
 $('note').textContent=current?.note||'';const history=oldOpinions(current);$('prior').hidden=!history;$('priorText').textContent=history;$('memo').disabled=!current;$('memo').value=current?value(current).memo:'';
 $('prev').disabled=idx<=0;$('next').disabled=idx>=list.length-1;$('pick').selectedIndex=current?idx:-1;
 $('votes').replaceChildren(...statuses.map(s=>{const b=btn(s==='未审'?'清除决定':s,()=>{write(s,$('memo').value);render()});b.disabled=!current;b.dataset.review=s;b.setAttribute('aria-pressed',!!current&&s!=='未审'&&value(current).status===s);return b}));
 [...rail.children].forEach((b,i)=>{b.classList.toggle('selected',i===idx);b.setAttribute('aria-current',i===idx?'true':'false');b.lastChild.textContent=value(list[i]).status});
 const active=rail.children[idx];if(active){const a=active.getBoundingClientRect(),p=rail.getBoundingClientRect();if(matchMedia('(max-width:760px), (max-width:1000px) and (orientation:portrait)').matches){if(a.left<p.left||a.right>p.right)rail.scrollLeft+=a.left-p.left}else if(a.top<p.top||a.bottom>p.bottom)rail.scrollTop+=a.top-p.top}
 drawFiles();summary()
}
function populateRail(list){
 rail.replaceChildren(...list.map((r,i)=>{const b=btn('',()=>gotoItem(i)),img=new Image(),id=r.out||r.refs[0];if(id){img.src=images[id].thumb||imageUrl(id);img.alt='';img.loading='lazy';b.append(img)}const title=document.createElement('span');title.textContent=r.title;const state=document.createElement('small');b.append(title,state);return b}));
}
function scrollAt(el){
 const parts=[...el.children];if(!parts.length)return [0,0];
 const y=el.scrollTop+1;
 if(el.scrollHeight-el.clientHeight>1&&y>=el.scrollHeight-el.clientHeight)return [parts.length-1,1];
 let i=parts.findLastIndex(p=>p.offsetTop<=y);i=Math.max(0,i);
 return [i,Math.max(0,Math.min(1,(y-parts[i].offsetTop)/Math.max(1,parts[i].offsetHeight)))]
}
function movePane(el,i,frac){const p=el.children[i];if(p){el.scrollTop=p.offsetTop+frac*p.offsetHeight;el._autoTop=el.scrollTop}}
function alignPages(i,frac){for(const id of paneIds)movePane($(id),i,frac)}
function scrollEvent(el){
 if(!longMode()||!current||el.scrollTop===el._autoTop)return;
 cancelAnimationFrame(scrollFrame);scrollFrame=requestAnimationFrame(()=>{if(!longMode()||!el.children.length)return;const [i,f]=scrollAt(el),other=$(el.id==='left'?'right':'left');movePane(other,i,f);if(idx!==i){idx=i;updateItem(subset())}})
}
for(const id of paneIds)$(id).addEventListener('scroll',()=>scrollEvent($(id)),{passive:true});
function scaleTo(scale){if(!longMode())return;const [i,f]=scrollAt($('right'));detailScale=Math.min(3,Math.max(.5,scale));document.documentElement.style.setProperty('--readerZoom',String(detailScale));$('scaleRead').textContent=Math.round(detailScale*100)+'%';$('minus').disabled=detailScale<=.5;$('plus').disabled=detailScale>=3;alignPages(i,f)}
function render(){
 const list=subset();idx=Math.max(0,Math.min(idx,list.length-1));const signature=JSON.stringify([group,list.map(r=>r.id)]),long=longMode();
 const unit=list[idx],isSet=!!unit?.members,detail=/详情/.test(group);
 document.body.classList.toggle('detailView',detail);document.body.classList.toggle('setView',isSet);$('setGrid').hidden=!isSet;if(isSet)drawSet(unit);
 $('switchSide').hidden=!detail;
 $('tabs').replaceChildren(...groups.map(g=>{const b=btn(g+' '+rows.filter(r=>r.group===g).length+(g==='主图'&&rows.some(r=>r.members)?' 套':''),()=>{group=g;idx=0;render()});b.classList.toggle('active',g===group);return b}));
 $('pick').replaceChildren(...list.map((r,i)=>new Option(r.title+' · '+value(r).status,i)));
 if(railKey!==signature){populateRail(list);railKey=signature}
 $('railTitle').textContent=group+'目录';$('mode').hidden=long||isSet;$('readMode').hidden=!/详情/.test(group);$('readMode').textContent=long?'逐片对比':'连续长页';$('scales').hidden=!long;
 $('ratioTabs').hidden=!isSet;$('outputs').hidden=!isSet;const pgKey=long?signature:'';for(const id of paneIds){const el=$(id);el.classList.toggle('long',long);
 if(long&&pageKey!==pgKey){el.classList.remove('fit');el.replaceChildren(...list.map(r=>{const seg=document.createElement('div');seg.className='segment';for(const k of id==='left'?r.refs:r.out?[r.out]:[])seg.append(picture(k));return seg}));}
 if(isSet)el.replaceChildren();else if(!long){const row=list[idx];showImages(el,row?(id==='left'?row.refs:row.out?[row.out]:[]):[]);if(row&&id==='right'&&!row.out){const msg=document.createElement('p');msg.className='empty';msg.textContent='已排除 · 无实导切片';el.append(msg)}}
 }
 if(long&&pageKey!==pgKey)alignPages(idx,0);pageKey=pgKey;updateItem(list)
}
$('prev').onclick=()=>gotoItem(idx-1);$('next').onclick=()=>gotoItem(idx+1);$('filter').onchange=()=>{idx=0;render()};$('pick').onchange=e=>gotoItem(+e.target.value);$('memo').oninput=()=>write(value(current).status,$('memo').value);
$('mode').onclick=()=>{fit=!fit;$('mode').textContent=fit?'切到等宽对照':'切到整图对照';render()};$('readMode').onclick=()=>{continuous=!continuous;render();if(longMode())alignPages(idx,0)};
$('minus').onclick=()=>scaleTo(detailScale-.25);$('plus').onclick=()=>scaleTo(detailScale+.25);$('scaleRead').onclick=()=>scaleTo(1);
$('close').onclick=()=>$('zoom').close();$('one').onclick=()=>{$('large').style.width=$('large').naturalWidth+'px'};$('fit').onclick=()=>{$('large').style.width='100%'};


$('switchSide').onclick=()=>{const on=document.body.classList.toggle('mobileReference');$('switchSide').textContent=on?'看实导':'看参考'};

$('outputs').onclick=()=>{const only=document.body.classList.toggle('outputsOnly');$('outputs').textContent=only?'显示参考对照':'只看实导'};
