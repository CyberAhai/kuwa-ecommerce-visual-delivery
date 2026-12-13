"""Create a scoped Illustrator line symbol from measured Bézier geometry."""
import argparse, json, os, tempfile
from pathlib import Path
import win32com.client
p=argparse.ArgumentParser()
p.add_argument("--drawing",required=True,type=Path)
p.add_argument("--out",required=True,type=Path)
a=p.parse_args();v=json.loads(a.drawing.read_text(encoding="utf-8-sig"));dest=a.out.resolve()
if dest.exists() or dest.suffix.lower()!=".ai":raise ValueError("需要全新的 AI 路径")
w,h=v["size"]
if min(w,h)<=0 or not v["paths"]:raise ValueError("缺画板或路径")
for path in v["paths"]:
    if len(path["points"])<2 or path["width"]<=0:raise ValueError("无有效描边")
    for point in path["points"]:
        if len(point)!=3 or any(len(xy)!=2 for xy in point):raise ValueError("需 anchor、left、right 坐标")
ai=win32com.client.Dispatch("Illustrator.Application.30")
if not str(ai.Version).startswith("30."):raise RuntimeError("Illustrator版本不符")
body="""
var d=app.documents.add(DocumentColorSpace.RGB,v.size[0],v.size[1]);
try{
 var rect=d.artboards[0].artboardRect,g=d.groupItems.add();g.name=v.name;
 function xy(p){return [rect[0]+p[0],rect[1]-p[1]];}
 for(var i=0;i<v.paths.length;i++){
  var src=v.paths[i],p=g.pathItems.add(),color=new RGBColor();
  color.red=src.rgb[0];color.green=src.rgb[1];color.blue=src.rgb[2];
  p.name=src.name;p.filled=false;p.stroked=true;p.strokeWidth=src.width;p.strokeColor=color;
  p.strokeCap=StrokeCap.ROUNDENDCAP;p.strokeJoin=StrokeJoin.ROUNDENDJOIN;
  for(var j=0;j<src.points.length;j++){var n=src.points[j],q=p.pathPoints.add();q.anchor=xy(n[0]);q.leftDirection=xy(n[1]);q.rightDirection=xy(n[2]);}
  p.closed=!!src.closed;
 }
 var options=new IllustratorSaveOptions();options.pdfCompatible=true;d.saveAs(File(target),options);
}finally{d.close(SaveOptions.DONOTSAVECHANGES);}
d=app.open(File(target));try{if(d.rasterItems.length||d.placedItems.length||d.pathItems.length!==v.paths.length)throw Error('AI结构错误');return String(d.pathItems.length);}finally{d.close(SaveOptions.DONOTSAVECHANGES);}
"""
with tempfile.TemporaryDirectory(dir=dest.parent) as work:
    tmp=Path(work)/dest.name
    n=ai.DoJavaScript("(function(){var v="+json.dumps(v)+",target="+json.dumps(tmp.as_posix())+";"+body+"})();")
    os.rename(tmp,dest)
print("Illustrator重开",n,"条原生描边；位图及置入数均为0",dest)
