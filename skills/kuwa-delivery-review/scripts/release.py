"""Final release after reopening the assembled files and reviewing their actual exports."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "kuwa-order-intake/scripts"))
import scope_gate
from scope_gate import digest, match, official, read, resolve


def check(rules, contract, actual, delivery):
    state = scope_gate.resume(contract, rules)
    scope_gate.require_current(state, "候验", delivery/"工程读回.json")
    scope_gate.browser_version(delivery)
    data = read(contract)
    baseline, signature = resolve(contract, data)
    scope = read(baseline)
    match(scope, data["rows"])
    slots = {slot["图位"]: (cat["类别"], slot) for cat in scope["类别"] for slot in cat["图位"]}
    from PIL import Image
    defects = []
    for export in read(delivery / "交付读回.json"):
        key = export["id"]
        category, slot = slots[key]
        if category in ("主图", "场景图"):
            with Image.open(delivery/export["file"]) as im:
                try:
                    scope_gate.check_photo(im, slot, key)
                except ValueError as problem:
                    defects.append({"id": key, "reason": str(problem)})
    if defects:
        state["整改台账"].append({"问题": defects})
        scope_gate.save_state(contract, state, "待返修", delivery/"交付读回.json")
        raise ValueError(str(defects))
    result = official(rules, "check", "--baseline", baseline, "--sha256", signature,
                      "--actual", actual, "--delivery", delivery)
    if not result["正式放行"]:
        raise ValueError("正式结构终检未通过")
    from psd_tools import PSDImage
    levels = {"骨架": 1, "装配": 2, "最终": 3}
    for engine in scope["主工程"]:
        name=engine["路径"]
        if read(delivery/"工程读回.json").get(name)!=digest(delivery/name):
            raise ValueError(name+" 正式工程与重开记录不符")
        if any(other["归属"] == engine["归属"] and levels[other["阶段"]] > levels[engine["阶段"]]
               for other in scope["主工程"]):
            continue
        native = PSDImage.open(delivery/name)
        boards = {layer.name: layer for layer in native}
        for key in engine["图位"]:
            category, slot = slots[key]
            scope_gate.inspect_board(boards[slot["工程内名称"]], category, slot, key)
        del native, boards
    inspected = read(delivery / "逐图验收.json")
    images = read(delivery / "审片输入.json")
    browser = {r["id"]: r["displayed"] for r in read(delivery / "浏览器读回.json")}
    exports = {r["id"]: r for r in read(delivery / "交付读回.json")}
    cards = {r["id"]: r for r in images["rows"]}
    items = {r["图位"]: r for c in read(actual)["类别"] for r in c["图位"]}
    expected = {key for key, r in items.items() if r["状态"] in ("成品", "待补占位")}
    if set(exports) != expected or not expected <= cards.keys():
        raise ValueError("缺实导、实导多项或审片漏项")
    for r in data["rows"]:
        key = r["id"]
        item, card, export = items[key], cards[key], exports[key]
        disk = delivery / item["实导"]
        right = delivery / images["images"][card["out"]]
        if disk.resolve() != right.resolve() or right.resolve() != (delivery / export["file"]).resolve():
            raise ValueError(key + " 右栏指向错误实导")
        hashes = [digest(delivery / images["images"][k]) for k in card["refs"]] + [digest(disk)]
        if hashes[:-1] != [r["refHash"]] or hashes != browser.get(key) or hashes[-1] != export["hash"]:
            raise ValueError(key + " 左右配对或重开实导记录不符")
        if item["状态"] == "成品" and inspected.get(key) != hashes[-1]:
            raise ValueError(key + " 缺针对当版实导的逐图签核")
        if item["状态"] == "待补占位" and "待补" not in card.get("note", ""):
            raise ValueError(key + " 审片台缺待补标注")
    for key,item in items.items():
        if item["状态"] == "排除" and not any(row.get("id")==key and "排除" in str(row.get("note","")) for row in images["rows"]):
            raise ValueError(key + " 审片台未登记排除依据")
    if len(browser) != len(read(delivery/"浏览器读回.json")) or len(exports) != len(read(delivery/"交付读回.json")):
        raise ValueError("读回记录存在重复图位")
    if len(cards) != len(images["rows"]) or set(cards) != set(items) or set(browser) != set(items):
        raise ValueError("重复、漏列或多余的审片图位")
    for excluded in data.get("excluded", []):
        key = excluded["id"]
        if cards[key].get("out") or browser[key] != [excluded["refHash"]]:
            raise ValueError(key + " 排除卡参考错误或右栏未留空")
    state["成套指纹"] = read(delivery/"工程读回.json")
    for name in ["逐图验收.json", "浏览器读回.json", "整单审片台.html", "审片输入.json", "待核字段.json"]:
        state["成套指纹"][name] = digest(delivery/name)
    for path in (delivery/"正式工程/link").rglob("*"):
        if path.is_file():
            state["成套指纹"][path.relative_to(delivery).as_posix()] = digest(path)
    result["技术终检通过"] = result.pop("正式放行")
    state["终检"] = result
    state["待核字段"] = read(delivery/"待核字段.json")
    result["正式放行"] = not bool(state["待核字段"])
    result["业务签发"] = "待负责人核准" if state["待核字段"] else "按委托权限另行签发"
    state["交付目录"] = str(delivery.resolve())
    scope_gate.save_state(contract, state, "技术终检通过", delivery/"交付读回.json")
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for name in ("rules", "contract", "actual", "delivery"):
        p.add_argument("--"+name, type=Path, required=True)
    a = p.parse_args()
    print(json.dumps(check(a.rules, a.contract, a.actual, a.delivery), ensure_ascii=False))

