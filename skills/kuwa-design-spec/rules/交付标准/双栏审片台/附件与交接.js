// Inlined into each offline review station by the generator.
const attachStore = new Promise((resolve,reject)=>{
  const req=indexedDB.open('kuwa-review-files-v1',1);
  req.onupgradeneeded=()=>req.result.createObjectStore('files',{keyPath:'id'}).createIndex('project','project');
  req.onsuccess=()=>resolve(req.result);
  req.onerror=()=>reject(req.error);
});
let attachments=[], loaded=false, busy=0, exporting=false;
const urls=[];
function feedback(s){$('fileStatus').textContent=s}
function download(blob,name){
  const url=URL.createObjectURL(blob), a=document.createElement('a');
  a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),60000);
}
async function fileTransaction(mode,fn){
  const db=await attachStore;
  return new Promise((resolve,reject)=>{
    const tx=db.transaction('files',mode),result=fn(tx.objectStore('files'));
    tx.oncomplete=()=>resolve(result?.result);tx.onabort=()=>reject(tx.error||Error('保存被中断'));tx.onerror=()=>reject(tx.error);
  });
}
async function refreshFiles(){
  attachments=await fileTransaction('readonly',s=>s.index('project').getAll(key));
  attachments.sort((a,b)=>a.time-b.time||a.id.localeCompare(b.id));loaded=true;drawFiles();
}
function drawFiles(){
  while(urls.length)URL.revokeObjectURL(urls.pop());
  $('files').replaceChildren();$('upload').disabled=!loaded||!current||exporting;
  $('bundle').disabled=busy>0||!loaded||exporting;
  const mine=attachments.filter(a=>ownedBy(a,current));
  $('fileCount').textContent=mine.length?'本项附件 '+mine.length+' 份':'';
  for(const a of mine){
    const card=document.createElement('div');card.className='filecard';
    const url=URL.createObjectURL(a.file);urls.push(url);
    const fileName=document.createElement('a');fileName.href=url;fileName.download=a.name;fileName.textContent=a.name;
    if(a.file.type.startsWith('image/')||/\.(png|jpe?g|webp|gif|avif|svg|bmp|ico)$/i.test(a.name)){
      const img=new Image();img.alt=a.name;img.className='mini';img.onload=()=>img.hidden=false;img.onerror=()=>img.remove();img.hidden=true;img.src=url;
      img.onclick=()=>{$('large').src=url;$('large').style.width='100%';$('zname').textContent=a.name;$('zoom').showModal()};
      card.append(img);
    }
    const info=document.createElement('div');info.append(fileName);const size=document.createElement('small');size.textContent=a.file.size>=1048576?(a.file.size/1048576).toFixed(1)+' MB':Math.ceil(a.file.size/1024)+' KB';info.append(size);
    const remove=btn('移除',async()=>{if(!confirm('从本审片项移除 '+a.name+'？'))return;
      try{await fileTransaction('readwrite',s=>s.delete(a.id));await refreshFiles()}catch(e){feedback('移除失败：'+e.message)}});
    card.append(info,remove);$('files').append(card);
  }
}
async function addFiles(files,row,source){
  if(!row||!files.length)return;
  const list=Array.from(files),time=Date.now();busy++;drawFiles();
  try{
    const entries=list.map((file,i)=>{
      const extension=(file.type.split('/')[1]||'png').replace('jpeg','jpg').replace(/[^a-z0-9]/gi,'');
      const name=source==='粘贴'&&(!file.name||/^image\.(png|jpe?g)$/i.test(file.name))?'截图-'+time+'-'+(i+1)+'.'+extension:(file.name||'素材-'+time+'-'+(i+1));
      return {id:crypto.randomUUID(),project:key,row:row.id,name,file,time:time+i,source};
    });
    await fileTransaction('readwrite',s=>{for(const entry of entries)s.add(entry)});
    await refreshFiles();feedback('已保存到「'+row.title+'」：'+entries.length+' 份附件');
  }catch(e){feedback('附件保存失败，请保留原件。'+(e.message||e))}
  finally{busy--;drawFiles()}
}
$('upload').onclick=()=>{$('inputFiles').targetRow=current;$('inputFiles').click()};
$('inputFiles').onchange=e=>{addFiles(e.target.files,e.target.targetRow,'选取');e.target.value=''};
document.addEventListener('paste',e=>{
  if(!current||$('zoom').open)return;
  const fs=Array.from(e.clipboardData?.files||[]);
  if(fs.length){e.preventDefault();addFiles(fs,current,'粘贴')}
});
const zone=$('feedbackZone');
for(const ev of ['dragover','drop'])document.addEventListener(ev,e=>{if(e.dataTransfer?.types.includes('Files'))e.preventDefault()});
zone.ondragover=e=>{if(e.dataTransfer?.types.includes('Files')){e.preventDefault();zone.classList.add('dragging')}};
zone.ondragleave=e=>{if(!zone.contains(e.relatedTarget))zone.classList.remove('dragging')};
zone.ondrop=e=>{e.preventDefault();zone.classList.remove('dragging');addFiles(e.dataTransfer.files,current,'拖入')};
function csvFile(records){
  const rowsOut=[['分类','编号','审片项','参考文件','实导文件','决定','批注','历史单规格意见','附件数量','附件原名','包内路径'],...records.map(r=>[r.group,r.id,r.title,r.refs.join(' + '),r.out,r.status,r.memo,r.specHistory,r.files.length,r.files.map(f=>f.name).join('\n'),r.files.map(f=>f.path).join('\n')])];
  const quote=v=>'"'+(/^[=+@\-\t\r]/.test(String(v))?"'":'')+String(v).replaceAll('"','""')+'"';
  return new Blob(['\ufeff'+rowsOut.map(r=>r.map(quote).join(',')).join('\r\n')],{type:'text/csv;charset=utf-8'});
}
const safe=s=>s.replace(/[<>:"/\\|?*\x00-\x1f]/g,'_').replace(/[. ]+$/g,'').slice(0,180)||'附件';
function records(){return rows.map((r,i)=>({id:r.id,title:r.title,group:r.group,refs:r.refs.map(k=>images[k].name),out:r.members?r.members.map(m=>images[m.out].name).join(' + '):r.out?images[r.out].name:'',specHistory:oldOpinions(r),...value(r),
  files:attachments.filter(f=>ownedBy(f,r)).map(f=>({id:f.id,sourceRow:f.row,name:f.name,size:f.file.size,path:'附件/'+String(i+1).padStart(3,'0')+'/'+f.id.slice(0,12)+'_'+safe(f.name)}))}))}
function jsonFile(rr){return new Blob([JSON.stringify({project,items:rr},null,2)],{type:'application/json;charset=utf-8'})}
function markdownFile(rr){
 const clean=s=>String(s??'').replace(/[\r\n]+/g,' ').replace(/[<>]/g,c=>c==='<'?'&lt;':'&gt;');
 const quote=s=>String(s||'').split(/\r?\n/).map(line=>'> '+line.replace(/</g,'&lt;')).join('\n');
 const parts=['# '+clean(project.title)+' · 审片意见'];
 for(const r of rr){
  parts.push('## '+clean(r.title)+' · '+clean(r.status),'分类：'+clean(r.group)+'　编号：'+clean(r.id),'参考：'+r.refs.map(clean).join('、'),'实导：'+(clean(r.out)||'已排除'));
  if(r.memo)parts.push('批注\n\n'+quote(r.memo));
  if(r.specHistory)parts.push('历史单规格意见\n\n'+quote(r.specHistory));
  if(r.files.length)parts.push('附件\n\n'+r.files.map(a=>'- '+clean(a.name)+'（'+a.size+' 字节）　'+clean(a.path)).join('\n'));
 }
 return new Blob([parts.join('\n\n')+'\n'],{type:'text/markdown;charset=utf-8'})
}
$('exp').onclick=async()=>{try{await refreshFiles();const rr=records(),format=$('exportFormat').value,make={csv:csvFile,json:jsonFile,md:markdownFile};download(make[format](rr),project.title+'_审片意见.'+format)}catch(e){feedback('导出失败：'+e.message)}};
$('bundle').onclick=async()=>{
  exporting=true;drawFiles();
  try{await refreshFiles();const rr=records(),entries=[['审片意见.csv',csvFile(rr)],['审片清单.json',jsonFile(rr)],['审片意见.md',markdownFile(rr)]],byId=new Map(attachments.map(f=>[f.id,f.file]));
    for(const r of rr)for(const a of r.files)entries.push([a.path,byId.get(a.id)]);
    const zip=await buildZip(entries,(n,total)=>feedback('正在打包 '+n+' / '+total));download(zip,project.title+'_审片交接.zip');feedback('交接包已生成，请查看浏览器下载。');
  }catch(e){feedback('打包失败：'+e.message)}finally{exporting=false;drawFiles()}
};
refreshFiles().catch(e=>feedback('附件存储不可用：'+e.message));

