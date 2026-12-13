function nativeLogo(d,g,path,x,y,w,h,name){
 var c=charIDToTypeID,s=stringIDToTypeID;
 d.activeLayer=g;
 var pd=new ActionDescriptor();pd.putPath(c('null'),File(path));pd.putBoolean(s('linked'),true);executeAction(s('placeEvent'),pd,DialogModes.NO);
 var l=d.activeLayer;
 if(l.parent!==g)l.move(g,ElementPlacement.INSIDE);
 function quad(){
 var r=new ActionReference();r.putIdentifier(c('Lyr '),l.id);
 var more=executeActionGet(r).getObjectValue(s('smartObjectMore')),t=more.getList(s('transform'));
 return [t.getDouble(0),t.getDouble(1),t.getDouble(2),t.getDouble(5)];
 }
 var z=quad(),scale=w/(z[2]-z[0]);
 if(Math.abs(h/(z[3]-z[1])-scale)>0.001)throw Error('Logo画布比例不符');
 if(Math.abs(scale-1)>0.00001)l.resize(scale*100,scale*100,AnchorPosition.TOPLEFT);
 z=quad();l.translate(UnitValue(x-z[0],'px'),UnitValue(y-z[1],'px'));z=quad();
 if(Math.abs(z[0]-x)>.05||Math.abs(z[1]-y)>.05||Math.abs(z[2]-x-w)>.05||Math.abs(z[3]-y-h)>.05)throw Error('Logo整画布定位失败 '+z.join(','));
 l.name=name;return l;
}
var groups=[],top=kind==='详情'?'商品详情页':kind;
function tag(layer,col){selectLayer(layer.id);var ar=new ActionReference(),a=new ActionDescriptor(),to=new ActionDescriptor();ar.putIdentifier(c('Lyr '),layer.id);a.putReference(c('null'),ar);to.putEnumerated(c('Clr '),c('Clr '),c(col));a.putObject(c('T   '),c('Lyr '),to);executeAction(c('setd'),a,DialogModes.NO);}
function nameOf(a,i){return (a.pending?'待补｜':'')+('0'+i).slice(-2)+'_'+a.name;}
if(step===1){newdoc(kind==='详情'?rows[0].size[0]:rows[0].size[0],kind==='详情'?height:rows[0].size[1],top);}
else {d=app.open(File(root+'/'+prior+'.psb'));}
try{

for(var i=0;i<rows.length;i++){
 var r=rows[i],ox=r.origin[0],oy=r.origin[1], ab={id:r.id,rect:[ox,oy,r.size[0],r.size[1]]},g,ct;
 if(step===1){
  g=kind==='详情'?group(d,r.id):art(ab);
  if(kind!=='详情')groups.push([ab,g]);
  if(r.kind!=='镂空')shapeAt(g,'蓝｜屏背景',ox,oy,r.size[0],r.size[1],r.bg||'FFFFFF',r.radius||0);
  ct=group(g,'绿｜屏内内容');
  if(kind==='详情'){
   tag(g,'Bl  ');tag(ct,'Grn ');
   var sb=r.screenBox||[0,0,r.size[0],r.size[1]],cb=r.contentBox||sb;
   shapeAt(g,'蓝色骨架显示',sb[0],oy+sb[1],sb[2],sb[3],'4541F6',r.radius||0).move(ct,ElementPlacement.PLACEAFTER);
   var cbg=shapeAt(ct,'绿色内容框',cb[0],oy+cb[1],cb[2],cb[3],'69DD58',r.radius||0);
  }
 } else {g=d.layerSets.getByName(r.id);ct=g.layerSets.getByName('绿｜屏内内容');}
 if(step===2){g.artLayers.getByName('蓝色骨架显示').visible=false;ct.artLayers.getByName('绿色内容框').visible=false;}
 for(var j=0;j<r.objects.length;j++){
  var a=r.objects[j],b=a.box,x=ox+b[0],y=oy+b[1],w=b[2],h=b[3],nm=nameOf(a,j),pg;
  if(step===1){
   if(a.type==='sourceText'){
    var raw=File(a.source),srcDoc=null,opened=false;
    for(var ni=0;ni<app.documents.length;ni++){try{if(app.documents[ni].fullName.fsName===raw.fsName)srcDoc=app.documents[ni];}catch(e){}}
    if(!srcDoc){srcDoc=app.open(raw);opened=true;}
    try{app.activeDocument=srcDoc;var original=srcDoc.layerSets.getByName(a.board).artLayers.getByName(a.layer);
      if(original.kind!==LayerKind.TEXT)throw Error('原文字层失配');
      var item=original.duplicate(d,ElementPlacement.PLACEATBEGINNING);app.activeDocument=d;item.move(ct,ElementPlacement.INSIDE);
      var bb=bnd(item);item.translate(UnitValue(x-bb[0],'px'),UnitValue(y-bb[1],'px'));item.name=a.layer;
    }finally{if(opened)srcDoc.close(SaveOptions.DONOTSAVECHANGES);app.activeDocument=d;}
   }
   if(a.type==='cutout'){nativeLogo(d,ct,root+'/link/'+a.file,x,y,w,h,nm);}
   if(a.type==='text'){var tl=text(a.role==='标题'?g:ct,a.value,a.align==='center'?x+w/2:x,y,a.size,a.color,a.font,w,h,a.leading||a.size*1.2,a.align||'left');tl.name=a.layer||a.name;}
   if(a.type==='shape')shapeAt(ct,nm,x,y,w,h,a.color,a.radius||0);
   if(a.type==='photo'){pg=group(ct,nm);if(kind==='详情')tag(pg,'Ylw ');shapeAt(pg,'黄色摄影剪贴框',x,y,w,h,kind==='详情'?'FFE665':(a.frameColor||'FFFFFF'),a.radius||0);}
   if(a.type==='vector'||a.type==='logo')shapeAt(ct,nm,x,y,w,h,'BCA6D9',0);
  }
  if((step===2||kind!=='详情') && a.type==='photo'){
   pg=ct.layerSets.getByName(nm);
   var frame=pg.artLayers.getByName('黄色摄影剪贴框');
   var bounds=bnd(frame);
   put(pg,a.file,bounds[0],bounds[1],bounds[2]-bounds[0],bounds[3]-bounds[1],
       a.fit||((r.kind==='主图'||r.kind==='场景图')?'cover':'contain'),frame);}
  if(((step===2||kind!=='详情')&&a.type==='logo') || ((step===3||kind!=='详情')&&a.type==='vector')){
   var place=ct.artLayers.getByName(nm);var src=a.type==='logo' && a.canvasAligned ? nativeLogo(d,ct,root+'/link/'+a.file,x,y,w,h,nm) : put(ct,a.file,x,y,w,h,'contain',null);src.move(place,ElementPlacement.PLACEBEFORE);place.remove();src.name=nm;}
 }

}
for(var g=0;g<groups.length;g++)fixArt(groups[g][0],groups[g][1]);
save(output,kind==='详情');
}finally{d.close(SaveOptions.DONOTSAVECHANGES);}
