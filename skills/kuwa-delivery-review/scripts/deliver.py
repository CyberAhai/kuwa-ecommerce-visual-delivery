"""Materialize only the contracted final engineering and standard-sized exports."""
import argparse, json, shutil, subprocess, sys, hashlib
from pathlib import Path
from PIL import Image,ImageChops
from psd_tools import PSDImage
import win32com.client

p=argparse.ArgumentParser()
for key in ["contract","build","review","rules","out"]:p.add_argument("--"+key,required=True,type=Path)
a=p.parse_args()
def read(f):return json.loads(f.read_text(encoding="utf-8-sig"))
def write(f,v):f.write_text(json.dumps(v,ensure_ascii=False,indent=2),"utf8")
def sha(f):
    with f.open("rb") as stream:return hashlib.file_digest(stream,"sha256").hexdigest()
def require(ok,msg):
    if not ok:raise ValueError(msg)
def q(v):return json.dumps(v)
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "kuwa-order-intake/scripts"))
import scope_gate

scope_gate.browser_version(a.review)
state = scope_gate.resume(a.contract, a.rules)
scope_gate.require_current(state, "逐图已核", a.review/"验收.json")
require(state["验收实导"] == sha(a.build/"工程实导记录.json") and
        state["目检输入"] == sha(a.review/"审片输入.json"), "验收版本已变")
c=read(a.contract);baseline,signature=scope_gate.resolve(a.contract,c);scope=read(baseline);scope_gate.match(scope,c["rows"]);r=read(a.build/"工程实导记录.json");spec=read(a.review/"审片输入.json")
require(read(a.review/"验收.json")["technicalPassed"] and r["contractHash"]==sha(a.contract),"先完成工程验收")
require({v["id"] for v in read(a.review/"浏览器读回.json")}=={v["id"] for v in c["rows"]+c.get("excluded",[])},"缺浏览器逐图读回")
out=a.out.resolve();out.mkdir(parents=True,exist_ok=False)
work=a.build.resolve();docs={};names={};records=[]
for row,record in zip(c["rows"],r["rows"],strict=True):
    ident=row["id"];require(ident==record["id"],"图号顺序不符")
    f=(work/record["doc"]).resolve();require(f.is_relative_to(work) and sha(f)==record["docHash"],"待交源稿已变")
    if f not in docs:docs[f]=[]
    docs[f].append((row,record))
    if row["kind"]=="主图":
        num=row["unit"].lstrip("M");require(num.isdigit(),"主图单元号应采用 M 加数字")
        names[ident]="主图"+num.zfill(2)+"_"+"x".join(map(str,row["size"]))
    else:names[ident]=ident
ps=win32com.client.Dispatch("Photoshop.Application.200")
require(str(ps.Version).startswith("27."),"Photoshop版本不符")
engineering=out/"正式工程";engineering.mkdir()
shutil.copytree(work/"工程/link",engineering/"link")
slots={s["图位"]:s for cat in scope["类别"] for s in cat["图位"]}
names.update({k:slots[k]["工程内名称"] for k in names})
stages={"骨架":"01_详情骨架.psb","装配":"02_摄影文字装配.psb","最终":"商品详情页.psb"}
for e in scope["主工程"]:
    src=work/"工程"/(stages[e["阶段"]] if e["归属"]=="商品详情" else e["归属"]+".psd")
    docs.setdefault(src.resolve(),[])
    if not src.is_file():raise FileNotFoundError(src)
engine_names={(work/"工程"/(stages[e["阶段"]] if e["归属"]=="商品详情" else e["归属"]+".psd")).resolve():e for e in scope["主工程"]}
require(set(engine_names)==set(docs),"工程阶段与锁定范围不符")
for f,pairs in docs.items():
    dest=out/engine_names[f]["路径"];shutil.copy2(f,dest)
    native=PSDImage.open(dest);bindings=[]
    for l in native.descendants():
        if l.kind=="smartobject" and l.smart_object.kind=="external":
            rel=l.smart_object._data.linked_file[b'relPath'].value.rstrip('\0')
            local=(engineering/rel).resolve();require(local.is_relative_to(out) and local.is_file(),"缺外链 "+rel)
            bindings.append([l.layer_id,local.as_posix()])
    mapping={key:names[key] for key in engine_names[f]["图位"]}
    body="""var d=app.open(File(file)),s=stringIDToTypeID,c=charIDToTypeID;
    try{
     for(var i=0;i<bindings.length;i++){var ref=new ActionReference();ref.putIdentifier(c('Lyr '),bindings[i][0]);var select=new ActionDescriptor();select.putReference(c('null'),ref);select.putBoolean(c('MkVs'),false);executeAction(c('slct'),select,DialogModes.NO);var a=new ActionDescriptor();a.putPath(c('null'),File(bindings[i][1]));executeAction(s('placedLayerRelinkToFile'),a,DialogModes.NO);}
     for(var j=0;j<d.layers.length;j++){var l=d.layers[j];if(mapping.hasOwnProperty(l.name))l.name=mapping[l.name];}d.save();
    }finally{d.close(SaveOptions.DONOTSAVECHANGES);}"""
    ps.DoJavaScript("(function(){var file="+q(dest.as_posix())+",bindings="+q(bindings)+",mapping="+q(mapping)+";"+body+"})();")
    labels={l.name for l in PSDImage.open(dest)}
    for row,rec in pairs:
        ident=row["id"];require(names[ident] in labels,"重新打开后未找到正式图位")
        size="x".join(map(str,row["size"]));target=out/"导出切片"/size/(names[ident]+Path(rec["image"]).suffix.upper());target.parent.mkdir(parents=True,exist_ok=True)
        body="""var u=app.preferences.rulerUnits,d=app.open(File(file));try{app.preferences.rulerUnits=Units.PIXELS;d.flatten();d.crop(rect);var o=new JPEGSaveOptions();o.quality=12;o.embedColorProfile=true;d.saveAs(File(target),o,true,Extension.LOWERCASE);}finally{d.close(SaveOptions.DONOTSAVECHANGES);app.preferences.rulerUnits=u;}"""
        if target.suffix.upper()==".PNG":
            helpers=(Path(__file__).resolve().parents[2]/"kuwa-artwork-build/scripts/装配函数.jsx").read_text(encoding="utf-8-sig")
            body=helpers+"var u=app.preferences.rulerUnits,d=app.open(File(file));try{app.preferences.rulerUnits=Units.PIXELS;pngBoard(d,"+q(names[ident])+",rect,target);}finally{d.close(SaveOptions.DONOTSAVECHANGES);app.preferences.rulerUnits=u;}"
        ps.DoJavaScript("(function(){var file="+q(dest.as_posix())+",rect="+q(rec["rect"])+",target="+q(target.as_posix())+";"+body+"})();")
        approved=work/rec["image"];require(sha(approved)==rec["hash"],"已核实导变更")
        with Image.open(approved) as old,Image.open(target) as new:
            require(old.size==new.size and all(channel.getbbox() is None for channel in ImageChops.difference(old.convert("RGBA"),new.convert("RGBA")).split()),"交付实导需重新视觉复核 "+ident)
        entry=next(s for s in spec["rows"] if s["id"]==ident)
        spec["images"][entry["out"]]=target.relative_to(out).as_posix()
        for k in entry["refs"]:
            ref=Path(row["ref"]);require(sha(ref)==row["refHash"],"原参考变更")
            destref=out/"审片参考"/(row["refHash"][:8]+"_"+ref.name);destref.parent.mkdir(exist_ok=True);shutil.copy2(ref,destref)
            spec["images"][k]=destref.relative_to(out).as_posix()
        records.append(dict(id=ident,board=names[ident],file=target.relative_to(out).as_posix(),pixelsEqual=True,hash=sha(target)))
for row in c.get("excluded",[]):
    ref=Path(row["ref"]);require(sha(ref)==row["refHash"],"排除参考变更")
    target=out/"审片参考"/(row["refHash"][:8]+"_"+ref.name);target.parent.mkdir(exist_ok=True);shutil.copy2(ref,target)
    spec["images"]["ref-"+row["id"]]=target.relative_to(out).as_posix()
write(out/"审片输入.json",spec);write(out/"交付读回.json",records)
shutil.copy2(a.review/"待核字段.json",out/"待核字段.json")
subprocess.run([sys.executable,str(a.rules/"交付标准/双栏审片台/生成审片台.py"),str(out/"审片输入.json"),str(out/"整单审片台.html")],check=True)
write(out/"工程读回.json",{str(f.relative_to(out).as_posix()):sha(f) for f in (out/"正式工程").iterdir() if f.suffix.lower() in [".psd",".psb"]})
scope_gate.save_state(a.contract, state, "候验", out/"工程读回.json")
print("候验目录已生成，请运行浏览器读回和正式放行入口",len(records))

