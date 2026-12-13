"""Freeze an operator's source-region decisions and requested delivery matrix."""
import argparse, hashlib, json, re
from pathlib import Path
from PIL import Image
import scope_gate

def read(p): return json.loads(p.read_text(encoding="utf-8-sig"))
def digest(p):
    with p.open("rb") as f: return hashlib.file_digest(f,"sha256").hexdigest()
def need(ok,message):
    if not ok: raise ValueError(message)
def check_rules(root):
    cfg=read(root/"发布索引.json")
    files=["发布索引.json","交付标准/双栏审片台/生成审片台.py"]+cfg["flow"]+[cfg["standard"]]+cfg["review"]+list(cfg["acceptance"].values())
    for f in files: need((root/f).is_file(),f)
    return cfg,files
def compile_order(source,root):
    cfg,files=check_rules(root)
    b=read(source)
    need(b["brief"].strip() and b["brand"].strip(),"缺委托或品牌")
    if b["brand"] in cfg["brands"]: files.append(cfg["brands"][b["brand"]])
    matrix = scope_gate.official(root, "matrix")
    def defaults(kind):
        return matrix.get(kind, {}).get("规格", [])
    need(b["stage"] in ["骨架","装配","终稿"],"未知节点")
    rows=[]; decisions={}
    for item in b["items"]:
        kind=item["kind"];need(kind in ["主图","附图","场景图","白底","镂空","吊牌","SKU","详情"],"当前装配入口未覆盖该类别，按04另行拆单")
        need(re.fullmatch(r"[A-Za-z0-9_-]+",item["id"]),"图号不合法")
        sizes=item.get("sizes") or defaults("主图" if kind=="场景图" else kind)
        need(sizes and (kind in ["主图","附图","场景图"] or len(sizes)==1),"详情须填业务屏实际宽高；SKU每组合一行")
        need(len(item["refs"]) in [1,len(sizes)],"参考与规格未配齐")
        for i,(w,h) in enumerate(sizes):
            need(type(w)==int and type(h)==int and 0<w<=30000 and 0<h<=300000,"尺寸非法")
            ref=item["refs"][min(i,len(item["refs"])-1)]
            p=(source.parent/ref).resolve()
            with Image.open(p) as im: rw,rh=im.size
            regs=b["regions"][ref];need(regs,"缺逐区裁决")
            for reg in regs:
                x,y,ww,hh=reg["box"]
                need(0<=x<x+ww<=rw and 0<=y<y+hh<=rh,"参考框越界 "+ref)
                need(reg["act"] in ["保留","排除","替换","待核"] and reg["reason"].strip() and reg["what"].strip(),"无裁决依据")
                if reg["class"] in ["价格活动","平台价格说明"]:need(reg["act"]=="排除" and reg.get("components")==["文字","专用底框","分隔线及装饰"],"活动区域须整体排除")
                if reg["class"]=="竞品标识":need(reg["act"] in ["排除","替换"],"竞品标识残留")
                if reg["class"] in ["检测认证","代言","量化功效"] and not reg.get("evidence"):need(reg["act"] in ["待核","排除"],"缺本款证据")
            decisions[ref]=regs
            rid=item["id"]+("-"+str(w)+"x"+str(h) if kind in ["主图","附图","场景图"] else "")
            rows.append(dict(id=rid,unit=item["id"],kind=kind,size=[w,h],ref=str(p),refHash=digest(p),sourceKey=ref))
    need(rows and len({r["id"] for r in rows})==len(rows),"空工单或重复图位")
    return dict(brief=b["brief"],brand=b["brand"],stage=b["stage"],rows=rows,regions=decisions,
                canvasAlignedMainLogo=b["brand"] in cfg.get("canvasAlignedLogoBrands", []),
                rules={f:digest(root/f) for f in files},sourceDigest=digest(source))
def main():
    p=argparse.ArgumentParser();p.add_argument("action",choices=["check","freeze","resume","matrix"]);p.add_argument("--rules",type=Path);p.add_argument("--contract",type=Path);p.add_argument("--scope",type=Path);p.add_argument("--brief",type=Path);p.add_argument("--out",type=Path);a=p.parse_args()
    if a.action == "resume":
        state = scope_gate.resume(a.contract, a.rules)
        print(json.dumps(state, ensure_ascii=False, indent=2))
        return
    a.rules = scope_gate.publication(a.rules)
    check_rules(a.rules)
    if a.action == "matrix":
        print(json.dumps(scope_gate.official(a.rules, "matrix"), ensure_ascii=False, indent=2))
        return
    if a.action=="check":print("发布索引及正文可读");return
    c=compile_order(a.brief.resolve(),a.rules)
    if not a.scope:p.error("freeze 需要 --scope 开工范围.json")
    scope=scope_gate.read(a.scope)
    scope_gate.match(scope,c["rows"])
    detail = [r["id"] for r in c["rows"] if r["kind"] == "详情"]
    stages = [e for e in scope["主工程"] if e["归属"] == "商品详情"]
    if detail:
        need(all(e["图位"] == detail for e in stages), "委托详情顺序与开工基准不符")
        need({"骨架":"骨架", "装配":"装配", "终稿":"最终"}[c["stage"]] in
             {e["阶段"] for e in stages}, "停止节点与工程阶段不符")
    need(not any(x.exists() for x in (a.out, scope_gate.state_path(a.out),
             a.out.with_suffix(".baseline.json"), a.out.with_suffix(".opening.json"))), "请使用新的合同路径")
    c["rulesRoot"] = str(a.rules)
    for plan in scope["类别"]:
        for slot in plan["图位"]:
            if slot["范围"] != "保留":
                continue
            texts = slot.get("活字")
            if not isinstance(texts, list) or (not texts and not str(slot.get("无活字依据") or "").strip()):
                raise ValueError(slot["图位"]+" 缺逐语义活字清单或无活字依据")
            for block in texts:
                need(all(isinstance(block.get(k), str) and block[k].strip()
                         for k in ("原文", "层名", "语义编号")), "活字缺原文、层名或语义编号")
            need(len({t["语义编号"] for t in texts}) == len(texts), "同段文字不能分层")
            if plan["类别"] in ("主图", "场景图"):
                row = next(r for r in c["rows"] if r["id"] == slot["图位"])
                need(slot.get("同图号") == row["unit"], "同图号与委托不一致")
    c["excluded"]=[]
    for cat in scope["类别"]:
        for slot in cat["图位"]:
            if slot["范围"]!="排除":continue
            ref=(a.scope.parent/slot["参考"]).resolve()
            c["excluded"].append(dict(id=slot["图位"],ref=str(ref),refHash=digest(ref),reason=slot["原因"],basis=slot["依据"]))
    c.update(scope_gate.lock(a.rules,a.scope,a.out))
    with a.out.open("x",encoding="utf8") as f:json.dump(c,f,ensure_ascii=False,indent=2)
    state = {"工单": scope["工单"], "合同指纹": digest(a.out),
             "基准指纹": scope_gate.resolve(a.out,c)[1], "原始委托": c["brief"],
             "规则根": str(a.rules), "应交": scope["类别"], "主工程": scope["主工程"],
             "确认记录": scope.get("确认记录", []), "红线": c["regions"],
             "整改台账": scope.get("整改台账", []), "履历": []}
    scope_gate.save_state(a.out, state, "已锁单", a.out)
    print(len(c["rows"]),"图位",c["stage"],a.out)
if __name__=="__main__":main()
