"""Check saved native engineering, exported pixels, and per-position pairing."""
import argparse, hashlib, json, shutil, subprocess, sys
from fractions import Fraction
from pathlib import Path
from PIL import Image, ImageChops, ImageStat
from psd_tools import PSDImage

def read(p):return json.loads(p.read_text(encoding="utf-8-sig"))
def sha(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def local(root,name):
    p=(root/name).resolve()
    if not p.is_relative_to(root.resolve()):raise ValueError("越界产物 "+name)
    return p
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "kuwa-order-intake/scripts"))
import scope_gate


def audit(args):
    state = scope_gate.resume(args.contract, args.rules)
    receipt = args.build / "工程实导记录.json"
    if state["阶段"] == "待返修":
        latest = next(event for event in reversed(state["履历"]) if event["阶段"] == "制作完成")
        scope_gate.require_current({"履历":[latest]}, "制作完成", receipt)
    else:
        scope_gate.require_current(state, "制作完成", receipt)
    c=read(args.contract);folder=args.build.resolve();out=args.out.resolve()
    rcp=read(folder/"工程实导记录.json");notes=read(args.visual)
    out.mkdir(parents=True,exist_ok=False)
    errors=[];items=[];images={};seen_docs={};checks=[]
    def fail(id,msg):errors.append(dict(id=id,reason=msg))
    if sha(args.contract)!=rcp["contractHash"]:fail("工单","合同签名不匹配")
    for name,expected_hash in c["rules"].items():
        f=local(args.rules,name)
        if not f.is_file() or sha(f)!=expected_hash:fail("工单","规范版次变更，请重新取规 "+name)
    expected={r["id"] for r in c["rows"]};actual=[r["id"] for r in rcp["rows"]]
    if set(actual)!=expected or len(actual)!=len(set(actual)):fail("工单","工程实导清单图位不匹配")
    if set(notes)!=expected:fail("工单","缺逐图人工核版记录")
    if {p.stem for p in (folder/"实导").glob("*") if p.is_file()}!=expected:fail("工单","实导目录图位不匹配")
    delivered={r["id"]:r for r in rcp["rows"]}
    for r in c["rows"]:
        id=r["id"];review=notes.get(id,{});row=delivered.get(id)
        if not row:fail(id,"缺图位");continue
        ref=Path(r["ref"]);image=local(folder,row["image"]);doc=local(folder,row["doc"])
        if not ref.is_file() or sha(ref)!=r["refHash"] or row["refHash"]!=r["refHash"]:fail(id,"参考配错或源图变更");continue
        if not image.is_file():fail(id,"缺实导");continue
        if sha(image)!=row["hash"]:fail(id,"实导与重开工程导出指纹不一致")
        if not doc.is_file() or sha(doc)!=row["docHash"]:fail(id,"最终工程与实导版本不一致");continue
        if doc not in seen_docs:
            native=PSDImage.open(doc);seen_docs[doc]=native
            for l in native.descendants():
                if l.is_group() and (l.has_mask() or l.has_vector_mask()):fail(id,"组蒙版 "+l.name)
                if l.kind=="smartobject" and l.smart_object.kind=="external":
                    rel=l.smart_object._data.linked_file.get(b'relPath')
                    if not rel or not (doc.parent/rel.value.rstrip('\0')).is_file():fail(id,"断链 "+l.name)
                    if rel and (Path(rel.value.rstrip('\0')).suffix.lower() in (".jpg",".jpeg") or any(s.name=="黄色摄影剪贴框" for s in l.parent)) and not l.clipping:fail(id,"摄影缺剪贴框 "+l.name)
        native=seen_docs[doc];board=next((l for l in native if l.name==id),None)
        if board is None:fail(id,"缺原生图位")
        elif r["kind"]!="详情":
            if board.kind!="artboard":fail(id,"图位不是画板")
            elif list(board.bbox)!=row["rect"]:fail(id,"原生画板边界与导出区域不符")
        if board is not None:
            try:
                scope_gate.inspect_board(board, r["kind"], args.slots[id], id)
            except ValueError as problem:
                fail(id, str(problem))
        if review.get("实导指纹") != row["hash"]:
            fail(id, "目检未绑定本轮实导")
        brand_swap=any(v["class"]=="竞品标识" and v["act"]=="替换" for v in c["regions"][r["sourceKey"]])
        mark=review.get("officialLogo")
        if r["kind"]=="主图" and c.get("canvasAlignedMainLogo",False) and brand_swap and not mark:
            fail(id,"品牌替换缺同规格官方整画布Logo依据")
        if mark and board is not None:
            master=(args.visual.parent/mark["file"]).resolve()
            if not master.is_file() or sha(master)!=mark["sha256"]:
                fail(id,"官方Logo素材或指纹不符")
            else:
                with Image.open(master) as src:
                    expected=src.getchannel("A").getbbox() if "A" in src.getbands() else None
                    if not expected or list(src.size)!=r["size"]:fail(id,"官方Logo画幅不符")
                matches=[l for l in board.descendants() if l.kind=="smartobject" and l.smart_object.filename==master.name]
                if len(matches)!=1:fail(id,"缺对应画幅的唯一官方Logo外链")
                else:
                    logo=matches[0];local_file=doc.parent/"link"/master.name
                    if not local_file.is_file() or sha(local_file)!=mark["sha256"]:fail(id,"工程Logo与官方件不同")
                    if (logo.left-board.left,logo.top-board.top,logo.right-board.left,logo.bottom-board.top)!=expected:fail(id,"Logo可见边界偏离官方位置")
        with Image.open(image) as im:
            im.load()
            if im.format!=("PNG" if image.suffix.lower()==".png" else "JPEG") or list(im.size)!=r["size"] or (im.format=="JPEG" and not im.info.get("icc_profile")):fail(id,"实导尺寸、编码或ICC不符")
            if r["kind"] in ("主图", "场景图"):
                try:
                    scope_gate.check_photo(im, args.slots[id], id)
                except ValueError as problem:
                    fail(id, str(problem))
            if r["kind"]=="白底":
                rgb=im.convert("RGB")
                if any(rgb.getpixel((x,y))!=(255,255,255) for x in (0,rgb.width-1) for y in (0,rgb.height-1)):
                    fail(id,"白底实导四角未达到纯白")
            if r["kind"]=="镂空":
                if "A" not in im.getbands() or im.getchannel("A").getextrema()[0]!=0 or im.getchannel("A").getextrema()[1]==0:
                    fail(id,"镂空缺全透明背景或可见主体")
            regs=c["regions"][r["sourceKey"]]
            if sorted(review.get("checked",[]))!=list(range(len(regs))):fail(id,"缺逐区复核")
            for field in ["字重断行","摄影图框","范围与红线"]:
                if not review.get(field,"").strip():fail(id,"缺目检依据 "+field)
            if review.get("issues")!=[]:fail(id,"待返修 "+str(review.get("issues")))
            controls=review.get("cleanControls",[])
            price={i for i,v in enumerate(regs) if v["class"] in ("价格活动","平台价格说明")}
            if c["stage"]!="骨架" and price-set(k["region"] for k in controls):fail(id,"活动专用底框缺独立净图对照")
            for ctrl in controls:
                baseline=(args.visual.parent/ctrl["clean"]).resolve()
                with Image.open(baseline) as clean:
                    if ctrl.get("cleanSHA256")!=sha(baseline):fail(id,"净图依据已变");continue
                    crop=im.crop(tuple(ctrl["rect"])).convert("RGB")
                    refcrop=clean.resize(im.size,Image.Resampling.LANCZOS).crop(tuple(ctrl["rect"])).convert("RGB")
                    err=sum(ImageStat.Stat(ImageChops.difference(crop,refcrop)).mean)/3
                    checks.append(dict(id=id,rect=ctrl["rect"],error=err))
                    if err>ctrl["limit"]:fail(id,"活动底框区域偏离已核净图")
        key="ref-"+id;res="out-"+id
        images[key]=str(ref);images[res]=str(image)
        ratio=Fraction(*r["size"])
        title="主图 "+r["unit"].lstrip("M")+" · "+str(ratio.numerator)+":"+str(ratio.denominator) if r["kind"]=="主图" else id
        pending_native=board is not None and board.is_group() and any(layer.name.startswith("待补｜") for layer in board.descendants())
        if pending_native and "待补" not in review.get("范围与红线",""):
            fail(id,"有原生占位，审片说明缺待补原因")
        if pending_native and r["kind"]!="主图":title+=" · 待补"
        items.append(dict(id=id,title=title,deliveryStatus="待补占位" if pending_native else "已实导",group=r["kind"],refs=[key],out=res,note=review.get("范围与红线",""),setId=r["unit"]))
    for slot in c.get("excluded",[]):
        key="ref-"+slot["id"];images[key]=slot["ref"]
        if sha(Path(slot["ref"]))!=slot["refHash"]:fail(slot["id"],"排除参考变更")
        items.append(dict(id=slot["id"],title=slot["id"],group="排除",refs=[key],out=None,note="排除："+slot["reason"]+"；"+slot["basis"]))
    report=dict(errors=errors,controls=checks,stage=c["stage"],count=len(items),technicalPassed=not errors,operatorApproval="待负责人确认")
    (out/"验收.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),"utf8")
    pending=[dict(id=r["id"],source=r["sourceKey"],region=k,field=v["what"],box=v["box"],reason=v["reason"])
             for r in c["rows"] for k,v in enumerate(c["regions"][r["sourceKey"]]) if v["act"]=="待核"]
    (out/"待核字段.json").write_text(json.dumps(pending,ensure_ascii=False,indent=2),"utf8")
    if errors:
        state["整改台账"].append({"问题": errors, "实导记录": sha(receipt)})
        scope_gate.save_state(args.contract, state, "待返修", out/"验收.json")
        print(json.dumps(errors,ensure_ascii=False))
        return 2
    spec=dict(project=dict(id=rcp["contractHash"][:16],title=c["brand"]+" · 工程实导审片台"),images=images,rows=items)
    placeholders=sum(r.get("deliveryStatus")=="待补占位" for r in items)
    if placeholders:
        spec["project"]["title"]+=" · "+str(sum(bool(r["out"]) for r in items)-placeholders)+" 个完整图位 / "+str(placeholders)+" 个待补占位"
    manifest=out/"审片输入.json";manifest.write_text(json.dumps(spec,ensure_ascii=False,indent=2),"utf8")
    subprocess.run([sys.executable,str(args.rules/"交付标准/双栏审片台/生成审片台.py"),str(manifest),str(out/"整单审片台.html")],check=True)
    lines=["# 工单交付清单","",c["brand"]+" · "+c["stage"],"", "含待核项，仅供内部审稿。" if pending else "技术验收通过，视觉签发由工单负责人确认。","","|图位|工程|本次实导|","|---|---|---|"]
    for r in rcp["rows"]: lines.append("|"+r["id"]+"|"+r["doc"]+"|"+r["image"]+"|")
    lines.extend(["","工程及 link 素材按原相对位置随单交接。","[打开双栏审片台](整单审片台.html) · [逐区待核字段](待核字段.json)"])
    (out/"交付清单.md").write_text("\n".join(lines),"utf8")
    for issue in state["整改台账"]:
        if "问题" in issue and "复验记录" not in issue:
            issue["复验记录"] = {"实导": sha(receipt), "验收": sha(out/"验收.json")}
    state["验收实导"] = sha(receipt)
    state["目检输入"] = sha(manifest)
    scope_gate.save_state(args.contract, state, "逐图已核", out/"验收.json")
    print("工程与五类核查通过，图位",len(items));return 0
def main():
    p=argparse.ArgumentParser();p.add_argument("action",choices=["check","review"]);p.add_argument("--rules",required=True,type=Path);p.add_argument("--contract",required=True,type=Path);p.add_argument("--build",required=True,type=Path);p.add_argument("--visual",type=Path);p.add_argument("--out",type=Path);a=p.parse_args()
    scope_gate.resume(a.contract, a.rules)
    baseline, _ = scope_gate.resolve(a.contract,read(a.contract))
    a.slots = {s["图位"]:s for c in read(baseline)["类别"] for s in c["图位"]}
    for f in [a.contract,a.build/"工程实导记录.json",a.rules/"交付标准/双栏审片台/生成审片台.py"]:
        if not f.is_file():raise FileNotFoundError(f)
    if a.action=="check":print("合同、工程记录、审片生成器可读");return 0
    return audit(a)
if __name__=="__main__":sys.exit(main())
