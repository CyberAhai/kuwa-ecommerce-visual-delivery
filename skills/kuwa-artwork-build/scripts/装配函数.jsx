
function s(x){return stringIDToTypeID(x);}function c(x){return charIDToTypeID(x);}
function selectLayer(id){var ref=new ActionReference();ref.putIdentifier(c('Lyr '),id);var d=new ActionDescriptor();d.putReference(c('null'),ref);d.putBoolean(c('MkVs'),false);executeAction(c('slct'),d,DialogModes.NO);return app.activeDocument.activeLayer;}
function bnd(l){var b=l.bounds;return[b[0].as('px'),b[1].as('px'),b[2].as('px'),b[3].as('px')];}
function color(hex){var co=new SolidColor();co.rgb.hexValue=hex.replace('#','');return co;}
function rgbDesc(hex){var co=color(hex),o=new ActionDescriptor();o.putDouble(c('Rd  '),co.rgb.red);o.putDouble(c('Grn '),co.rgb.green);o.putDouble(c('Bl  '),co.rgb.blue);return o;}
var lastPathPoints=null;function roundMask(layer,r){var x=r.x,y=r.y,w=r.w,h=r.h,a=r.radius,k=.5522847498307936,pts=[[[x+a,y],[x+a-a*k,y],[x+a,y]],[[x+w-a,y],[x+w-a,y],[x+w-a+a*k,y]],[[x+w,y+a],[x+w,y+a-a*k],[x+w,y+a]],[[x+w,y+h-a],[x+w,y+h-a],[x+w,y+h-a+a*k]],[[x+w-a,y+h],[x+w-a+a*k,y+h],[x+w-a,y+h]],[[x+a,y+h],[x+a,y+h],[x+a-a*k,y+h]],[[x,y+h-a],[x,y+h-a+a*k],[x,y+h-a]],[[x,y+a],[x,y+a],[x,y+a-a*k]]];var info=[];for(var i=0;i<pts.length;i++){var p=new PathPointInfo();p.kind=PointKind.CORNERPOINT;p.anchor=pts[i][0];p.leftDirection=pts[i][2];p.rightDirection=pts[i][1];info.push(p);}var sub=new SubPathInfo();sub.closed=true;sub.operation=ShapeOperation.SHAPEADD;sub.entireSubPath=info;var path=app.activeDocument.pathItems.add('CodexRoundedPath_'+layer.id,[sub]);lastPathPoints=[];for(var di=0;di<path.subPathItems[0].pathPoints.length;di++){var dp=path.subPathItems[0].pathPoints[di];lastPathPoints.push({a:dp.anchor,l:dp.leftDirection,r:dp.rightDirection});}selectLayer(layer.id);var del=new ActionDescriptor(),ref=new ActionReference();ref.putEnumerated(c('Path'),c('Path'),s('vectorMask'));del.putReference(c('null'),ref);executeAction(c('Dlt '),del,DialogModes.NO);var mk=new ActionDescriptor(),n=new ActionReference();n.putClass(c('Path'));mk.putReference(c('null'),n);var at=new ActionReference();at.putEnumerated(c('Path'),c('Path'),s('vectorMask'));mk.putReference(c('At  '),at);path.select();var use=new ActionReference();use.putEnumerated(c('Path'),c('Ordn'),c('Trgt'));mk.putReference(c('Usng'),use);executeAction(c('Mk  '),mk,DialogModes.NO);path.remove();}
function shape(r){var d=new ActionDescriptor(),ref=new ActionReference();ref.putClass(s('contentLayer'));d.putReference(c('null'),ref);var obj=new ActionDescriptor(),fill=new ActionDescriptor();fill.putObject(c('Clr '),c('RGBC'),rgbDesc(r.color||'E8E8E8'));obj.putObject(c('Type'),s('solidColorLayer'),fill);var rect=new ActionDescriptor();rect.putUnitDouble(c('Top '),c('#Pxl'),r.y);rect.putUnitDouble(c('Left'),c('#Pxl'),r.x);rect.putUnitDouble(c('Btom'),c('#Pxl'),r.y+r.h);rect.putUnitDouble(c('Rght'),c('#Pxl'),r.x+r.w);if(r.radius){for(var i=0;i<4;i++)rect.putUnitDouble(s(['topLeft','topRight','bottomLeft','bottomRight'][i]),c('#Pxl'),r.radius);}obj.putObject(c('Shp '),c('Rctn'),rect);d.putObject(c('Usng'),s('contentLayer'),obj);executeAction(c('Mk  '),d,DialogModes.NO);app.activeDocument.activeLayer.name=r.name;return app.activeDocument.activeLayer;}
function art(b){var ns=new ActionDescriptor(),nr=new ActionReference();nr.putEnumerated(c('Lyr '),c('Ordn'),c('Trgt'));ns.putReference(c('null'),nr);try{executeAction(s('selectNoLayers'),ns,DialogModes.NO);}catch(ignore){}var ad=new ActionDescriptor(),ar=new ActionReference();ar.putClass(s('artboardSection'));ad.putReference(c('null'),ar);var use=new ActionDescriptor();use.putString(c('Nm  '),b.id);ad.putObject(c('Usng'),s('artboardSection'),use);var re=new ActionDescriptor();re.putDouble(s('left'),b.rect[0]);re.putDouble(s('top'),b.rect[1]);re.putDouble(s('right'),b.rect[0]+b.rect[2]);re.putDouble(s('bottom'),b.rect[1]+b.rect[3]);ad.putObject(s('artboardRect'),s('classFloatRect'),re);executeAction(c('Mk  '),ad,DialogModes.NO);var board=d.activeLayer;for(var i=board.artLayers.length-1;i>=0;i--)board.artLayers[i].remove();return board;}
function fixArt(b,g){selectLayer(g.id);var a=new ActionDescriptor(),r=new ActionReference();r.putIdentifier(c('Lyr '),g.id);a.putReference(c('null'),r);var ab=new ActionDescriptor(),re=new ActionDescriptor();re.putDouble(s('left'),b.rect[0]);re.putDouble(s('top'),b.rect[1]);re.putDouble(s('right'),b.rect[0]+b.rect[2]);re.putDouble(s('bottom'),b.rect[1]+b.rect[3]);ab.putObject(s('artboardRect'),s('classFloatRect'),re);ab.putInteger(s('artboardBackgroundType'),3);a.putObject(s('artboard'),s('artboard'),ab);executeAction(s('editArtboardEvent'),a,DialogModes.NO);}
function newdoc(w,h,name){d=app.documents.add(UnitValue(w,'px'),UnitValue(h,'px'),72,name,NewDocumentMode.RGB,DocumentFill.WHITE,1,BitsPerChannelType.EIGHT,"sRGB IEC61966-2.1");return d;}
function group(p,name){var g=p.layerSets.add();g.name=name;return g;}
function shapeAt(g,name,x,y,w,h,col,rad){
 d.activeLayer=g;var a={name:name,x:x,y:y,w:w,h:h,color:col,radius:rad||0};var l=shape(a);if(rad)roundMask(l,a);
 if(l.parent!==g)l.move(g,ElementPlacement.INSIDE);return l;
}
function put(g,file,x,y,w,h,mode,base){
 var path=new File(root+'/link/'+file);if(!path.exists)throw Error('MISSING '+path.fsName);
 d.activeLayer=g;var a=new ActionDescriptor();a.putPath(c('null'),path);a.putBoolean(s('linked'),true);executeAction(s('placeEvent'),a,DialogModes.NO);
 var l=d.activeLayer;l.name='外链｜'+file;if(l.parent!==g)l.move(g,ElementPlacement.INSIDE);
 var b=bnd(l), k=(mode==='cover'?Math.max:Math.min)(w/(b[2]-b[0]),h/(b[3]-b[1]));
 l.resize(k*100,k*100,AnchorPosition.TOPLEFT);b=bnd(l);
 l.translate(UnitValue(x+w/2-(b[0]+b[2])/2,'px'),UnitValue(y+h/2-(b[1]+b[3])/2,'px'));
 if(base){l.move(base,ElementPlacement.PLACEBEFORE);d.activeLayer=l;if(!l.grouped)l.grouped=true;}
 return l;
}
function text(g,value,x,y,size,ink,font,width,height,leading,align){
 d.activeLayer=g;
 var l=g.artLayers.add();l.kind=LayerKind.TEXT;var t=l.textItem;
 t.font=font||'HarmonyOS_Sans_SC';t.size=UnitValue(size,'pt');t.horizontalScale=100;t.verticalScale=100;
 t.color=color(ink||'111111');t.justification=align==='center'?Justification.CENTER:Justification.LEFT;
 if(width&&value.indexOf('\r')>=0){t.kind=TextType.PARAGRAPHTEXT;t.width=UnitValue(width,'px');t.height=UnitValue(height||size*5,'px');}
 t.contents=value;t.hyphenation=false;t.tracking=0;
 t.useAutoLeading=false;t.leading=UnitValue(leading||size*1.2,'pt');t.position=[UnitValue(x,'px'),UnitValue(y,'px')];
 if(l.parent!==g)l.move(g,ElementPlacement.INSIDE);
 var bb=bnd(l);
 l.translate(UnitValue((align==='center'?x-(bb[0]+bb[2])/2:x-bb[0]),'px'),UnitValue(y-bb[1],'px'));
 return l;
}
function save(name,psb){
 checkpointWrite('saving',name);
 if(psb){
  var sd=new ActionDescriptor(),so=new ActionDescriptor();so.putBoolean(s('maximizeCompatibility'),true);
  sd.putObject(c('As  '),s('largeDocumentFormat'),so);sd.putPath(c('In  '),new File(root+'/'+name+'.psb'));sd.putBoolean(c('LwCs'),true);executeAction(c('save'),sd,DialogModes.NO);
 }else{
  var opt=new PhotoshopSaveOptions();opt.layers=true;opt.embedColorProfile=true;opt.maximizeCompatibility=true;
  d.saveAs(new File(root+'/'+name+'.psd'),opt,false,Extension.LOWERCASE);
 }
 checkpointWrite('saved',name);
}


function checkpointWrite(a,b){}
function pngBoard(d,id,rect,target){
 var board=d.layerSets.getByName(id);
 var tmp=app.documents.add(UnitValue(rect[2]-rect[0],'px'),UnitValue(rect[3]-rect[1],'px'),d.resolution,'PNG export',NewDocumentMode.RGB,DocumentFill.TRANSPARENT);
 try{
  for(var i=board.layers.length-1;i>=0;i--){
   app.activeDocument=d;var src=board.layers[i],before=bnd(src);
   var copy=src.duplicate(tmp,ElementPlacement.PLACEATBEGINNING);app.activeDocument=tmp;
   var after=bnd(copy);copy.translate(UnitValue(before[0]-rect[0]-after[0],'px'),UnitValue(before[1]-rect[1]-after[1],'px'));
  }
  tmp.saveAs(File(target),new PNGSaveOptions(),true,Extension.LOWERCASE);
 }finally{tmp.close(SaveOptions.DONOTSAVECHANGES);app.activeDocument=d;}
}
