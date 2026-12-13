"""Assemble a frozen order using its own measured layout and local source files."""
import argparse, hashlib, json, shutil
from pathlib import Path
from PIL import Image, ImageChops

HERE=Path(__file__).resolve().parent
def data(p): return json.loads(p.read_text(encoding="utf-8-sig"))
def sha(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def js(v):return json.dumps(v,ensure_ascii=True)
def require(ok,msg):
    if not ok:raise ValueError(msg)
def apps(vector):
    import win32com.client
    ps=win32com.client.Dispatch("Photoshop.Application.200")
    ai=win32com.client.Dispatch("Illustrator.Application.30") if vector else None
    require(str(ps.Version).startswith("27."),"Photoshop版本")
    if ai:require(str(ai.Version).startswith("30."),"Illustrator版本")
    return ps,ai
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "kuwa-order-intake/scripts"))
import scope_gate

def position_boards(rows, kind):
    columns = {}
    for row in rows:
        key = (row["kind"], row["unit"]) if kind == "主图" else kind
        columns.setdefault(key, []).append(row)
    left = 0
    for column in columns.values():
        top = 0
        if kind == "主图":
            column.sort(key=lambda row: row["size"][1] / row["size"][0])
        for row in column:
            width, height = row["size"]
            row["origin"] = [left, top]
            top += height + (0 if kind == "详情" else 64)
        left += max(r["size"][0] for r in column) + 64


def main():
    p=argparse.ArgumentParser();p.add_argument("action",choices=["check","build"]);p.add_argument("--contract",required=True,type=Path);p.add_argument("--layout",required=True,type=Path);p.add_argument("--out",type=Path);a=p.parse_args()
    state = scope_gate.resume(a.contract)
    contract=data(a.contract);layout=data(a.layout);rows=contract["rows"];stage=contract["stage"];fonts=set();assets={}
    baseline,_=scope_gate.resolve(a.contract,contract)
    scope=scope_gate.read(baseline)
    scope_gate.match(scope,rows)
    slots={s["图位"]:s for cat in scope["类别"] for s in cat["图位"]}
    for row in rows:row["format"]=slots[row["id"]].get("格式","PNG" if row["kind"]=="镂空" else "JPEG")
    require(set(layout["boards"])=={r["id"] for r in rows},"图位不匹配")
    for r in rows:
        require(sha(Path(r["ref"]))==r["refHash"],"参考已变")
        require(stage=="终稿" or r["kind"]=="详情","阶段样张当前仅支持详情")
        objects=layout["boards"][r["id"]];require(objects,"空图位")
        slot = slots[r["id"]]
        actual = [(obj.get("layer", obj["name"]), obj.get("value", "").replace("\\r", "\\n"))
                  for obj in objects if obj["type"] in ("text", "sourceText")]
        expected = [(t["层名"], t["原文"].replace("\\r", "\\n")) for t in slot["活字"]]
        require(sorted(actual) == sorted(expected), r["id"]+" 活字、原文、分层或断行与开工记录不符")
        if r["kind"] in ("主图", "场景图") and not slot.get("背景依据"):
            require(any(o["type"] == "photo" and o["box"] == [0, 0, *r["size"]]
                        and o.get("fit", "cover") == "cover" for o in objects), r["id"]+" 缺满铺摄影或背景依据")
        r["objects"]=objects
        for key,v in layout.get("screens",{}).get(r["id"],{}).items():
            require(key in ["screenBox","contentBox","radius","bg"],"未知屏属性")
            r[key]=v
        for obj in objects:
            x,y,w,h=obj["box"];require(w>0 and h>0 and x>=0 and y>=0 and x+w<=r["size"][0]+1 and y+h<=r["size"][1]+1,"对象越界 "+obj["name"])
            kind=obj["type"];require(kind in ["text","photo","vector","shape","logo","cutout","sourceText"],"未知对象")
            if kind=="sourceText":
                source=(a.layout.parent/obj["source"]).resolve();require(source.is_file(),"原生文字工程缺失");obj["source"]=source.as_posix()
            if kind=="text":fonts.add(obj["font"]);require(obj["size"]>0 and obj["value"],"缺文字或字号")
            if kind in ["photo","logo","vector","cutout"]:
                f=(a.layout.parent/obj["file"]).resolve();require(f.is_file(),"素材缺失 "+str(f))
                if kind=="logo" and (obj.get("canvasAligned") or (contract.get("canvasAlignedMainLogo",False) and r["kind"]=="主图")):
                    require(obj.get("canvasAligned") is True and obj["box"]==[0,0,*r["size"]],"整画布Logo须与画板原点、尺寸一致")
                    require(obj.get("officialSHA256")==sha(f),"Logo与核实的同规格官方文件不符")
                    with Image.open(f) as mark:
                        require(list(mark.size)==r["size"] and "A" in mark.getbands(),"官方Logo透明画布规格不符")
                if kind=="vector":require(f.suffix.lower()==".ai","线标需要原生AI")
                require(f.name not in assets or f==assets[f.name],"同名不同源 "+f.name)
                assets[f.name]=f;obj["file"]=f.name
    if state.get("当前工程"):
        prior = Path(state["当前工程"])
        changed = [name for name, signature in state["工程指纹"].items()
                   if not (prior/name).is_file() or sha(prior/name) != signature]
        require(not changed, "工作稿存在人工修订，请先核准新版继续，禁止按旧布局覆盖 " + str(changed))
    approved = layout.get("approvedSkeleton")
    if approved:
        from psd_tools import PSDImage
        skeleton = (a.layout.parent / approved["file"]).resolve()
        require(skeleton.suffix.lower() == ".psb" and sha(skeleton) == approved["sha256"]
                and approved["basis"].strip(), "批准骨架或确认依据不符")
        original = PSDImage.open(skeleton)
        detail = [r for r in rows if r["kind"] == "详情"]
        require(detail and original.size == (detail[0]["size"][0], sum(r["size"][1] for r in detail)),
                "批准骨架尺寸与合同不符")
        groups = sorted((layer for layer in original if layer.kind == "group"), key=lambda l:l.top)
        require([layer.name for layer in groups] == [r["id"] for r in detail], "批准骨架屏序不符")
        require(not any(l.kind == "smartobject" for l in original.descendants()),
                "批准骨架含智能对象，须先完成嵌套外链盘点和副本重定位")
    vector=any(f.suffix.lower()==".ai" for f in assets.values()) and stage=="终稿"
    ps,ai=apps(vector)
    ps.DoJavaScript("(function(){var f="+js(sorted(fonts))+";for(var i=0;i<f.length;i++)if(app.fonts.getByName(f[i]).postScriptName!==f[i])throw Error(f[i]);return 'OK';})();")
    if a.action=="check":print("图位、素材、Adobe和字体检查通过",len(rows));return
    out=a.out.resolve();out.mkdir(parents=True,exist_ok=False);root=out/"工程";link=root/"link";link.mkdir(parents=True);exp=out/"实导";exp.mkdir()
    for name,f in assets.items():shutil.copy2(f,link/name)
    def run(body,params=""):
        helpers=(HERE/"装配函数.jsx").read_text(encoding="utf-8-sig")
        return ps.DoJavaScript("(function(){"+helpers+"var d,root="+js(root.as_posix())+";"+params+"var units=app.preferences.rulerUnits,dialogs=app.displayDialogs;try{app.preferences.rulerUnits=Units.PIXELS;app.displayDialogs=DialogModes.NO;"+body+"}finally{app.preferences.rulerUnits=units;app.displayDialogs=dialogs;}})();")
    # Local, explicitly measured clean-up before any photography is linked.
    for edit in layout.get("cleanRegions",[]):
        f=link/Path(edit["file"]).name
        require(f.is_file() and f.suffix.lower() in [".jpg",".jpeg"],"修复区域必须在本单摄影副本")
        x,y,w,h=edit["box"]
        with Image.open(f) as im: require(0<=x<x+w<=im.width and 0<=y<y+h<=im.height,"净图修复框越界")
        corners=[[x,y],[x+w,y],[x+w,y+h],[x,y+h]]
        run("d=app.open(File("+js(f.as_posix())+"));try{d.selection.select("+js(corners)+");var fd=new ActionDescriptor();fd.putEnumerated(c('Usng'),c('FlCn'),s('contentAware'));executeAction(c('Fl  '),fd,DialogModes.NO);d.selection.deselect();var opt=new JPEGSaveOptions();opt.quality=12;d.saveAs(File("+js(f.as_posix())+"),opt,true,Extension.LOWERCASE);}finally{d.close(SaveOptions.DONOTSAVECHANGES);}")
    change=layout.get("strokeProbe") if vector else None
    def stroke(f,factor):
        return ai.DoJavaScript("(function(){var d=app.open(File("+js(f.as_posix())+"));try{if(d.rasterItems.length||d.placedItems.length)throw Error('RASTER');var n=0;for(var i=0;i<d.pathItems.length;i++){var p=d.pathItems[i];if(p.stroked){p.strokeWidth*="+str(factor)+";n++;}}if(!n)throw Error('NO_STROKE');d.save();return n;}finally{d.close(SaveOptions.DONOTSAVECHANGES);}})();")
    if change:
        probe=link/Path(change["file"]).name;require(probe.is_file() and probe.suffix.lower()==".ai","改源指定件不存在")
        strokes=stroke(probe,.5)
    docs={};metrics={}
    def owner(r):return r["kind"] if r["kind"] in ["详情","SKU"] else "主图"
    for kind in dict.fromkeys(owner(r) for r in rows):
        group=[r for r in rows if owner(r)==kind]
        if kind=="详情":require(len({r["size"][0] for r in group})==1,"屏宽不一致")
        position_boards(group, kind)
        stops={"骨架":1,"装配":2,"终稿":3}
        names=["01_详情骨架","02_摄影文字装配","商品详情页"][:stops[stage]] if kind=="详情" else [kind]
        for i,name in enumerate(names):
            if i == 0 and kind == "详情" and approved:
                shutil.copy2(skeleton, root/(name+".psb"))
                continue
            params="var rows="+js(group)+",kind="+js(kind)+",step="+str(i+1)+",height="+str(sum(r["size"][1] for r in group))+",prior="+js(names[i-1])+",output="+js(name)+";"
            run((HERE/"build.jsx").read_text(encoding="utf-8-sig"),params)
        for r in group:
            x,y=r["origin"]
            w,h=r["size"];docs[r["id"]]=(root/(names[-1]+(".psb" if kind=="详情" else ".psd")),[x,y,x+w,y+h])
    def export(r,target):
        f,rect=docs[r["id"]]
        if r["format"]=="PNG":
            run("d=app.open(File("+js(f.as_posix())+"));try{pngBoard(d,"+js(r["id"])+","+js(rect)+","+js(target.as_posix())+");}finally{d.close(SaveOptions.DONOTSAVECHANGES);}")
            return
        run("d=app.open(File("+js(f.as_posix())+"));try{d.flatten();d.crop("+js(rect)+");var opt=new JPEGSaveOptions();opt.quality=12;opt.embedColorProfile=true;d.saveAs(File("+js(target.as_posix())+"),opt,true,Extension.LOWERCASE);}finally{d.close(SaveOptions.DONOTSAVECHANGES);}")
    if change:
        r=next(r for r in rows if r["id"]==change["id"]);before=out/"线标改源前.jpg";export(r,before)
        stroke(probe,2);doc=docs[r["id"]][0]
        run("d=app.open(File("+js(doc.as_posix())+"));try{executeAction(s('placedLayerUpdateAllModified'),new ActionDescriptor(),DialogModes.NO);d.save();}finally{d.close(SaveOptions.DONOTSAVECHANGES);}")
    records=[]
    for r in rows:
        img=exp/(r["id"]+(".png" if r["format"]=="PNG" else ".jpg"));export(r,img);f,rect=docs[r["id"]]
        records.append(dict(id=r["id"],size=r["size"],rect=rect,doc=f.relative_to(out).as_posix(),docHash=sha(f),image=img.relative_to(out).as_posix(),hash=sha(img),refHash=r["refHash"]))
    if change:
        delta=ImageChops.difference(Image.open(before).convert("RGB"),Image.open(exp/(change["id"]+".jpg")).convert("RGB")).getbbox()
        require(delta,"改源没有反映到实导")
        x,y,w,h=change["box"];require(delta[0]>=x and delta[1]>=y and delta[2]<=x+w and delta[3]<=y+h,"改源影响指定区域以外")
        metrics=dict(changedBox=delta,paths=int(strokes))
    (out/"工程实导记录.json").write_text(json.dumps(dict(contractHash=sha(a.contract),layoutHash=sha(a.layout),rows=records,probe=metrics),ensure_ascii=False,indent=2),"utf8")
    state.pop("终检", None)
    state.pop("交付目录", None)
    state["当前工程"] = str(root)
    state["工程指纹"] = {f.name: sha(f) for f in root.iterdir() if f.is_file()}
    scope_gate.save_state(a.contract, state, "制作完成", out/"工程实导记录.json")
    print("保存、重开、实导",len(records),metrics)
if __name__=="__main__":main()
