"""Lock a KUWA order scope and validate a Photoshop handoff against it."""
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
DETAIL = "商品详情"
FAMILIES = {"主图": "画板", "SKU": "画板", DETAIL: "长页"}
STAGES = {"骨架", "装配", "最终"}
MISSING = {"缺参考", "缺干净原片", "不可辨", "其他待补"}
MARK = "待补｜"
MAIN_SIZES = [(1440, 1440), (1440, 1920), (1440, 2160)]
FULL_SET_EXTRAS = {"场景图", "白底", "镂空", "吊牌"}
EXTRA_SIZES = {"白底": (1440, 1440), "镂空": (1440, 1440), "吊牌": (800, 800)}


class Rejected(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise Rejected(message)


def read(path):
    def pairs(items):
        result = dict(items)
        require(len(result) == len(items), f"JSON 包含重复字段：{path}")
        return result
    return json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=pairs)


def record(value):
    return isinstance(value, str) and bool(value.strip())


def fingerprint(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def index(rows, field, label):
    require(isinstance(rows, list), f"{label}必须是列表")
    result = {}
    for row in rows:
        require(isinstance(row, dict) and record(row.get(field)), f"{label}缺少 {field}")
        key = row[field]
        require(key not in result, f"{label}重复：{key}")
        result[key] = row
    return result


def relative(value):
    require(record(value) and all(c not in value for c in ("\\", ":")), f"需要正斜杠相对路径：{value}")
    parts = value.split("/")
    require(all(part and part not in {".", ".."} for part in parts), f"无效交付路径：{value}")
    return PurePosixPath(value)


def reference():
    publication = read(ROOT / "发布索引.json")
    standard = ROOT / publication["standard"]
    body = standard.read_text(encoding="utf-8-sig").partition("## 各类别尺寸与兜底数量")[2]
    body = re.split(r"^## ", body, maxsplit=1, flags=re.M)[0]
    names = [match.strip() for match in re.findall(r"^\|([^|]+)\|", body, re.M)
             if match.strip() != "类别" and not re.fullmatch(r"[-: ]+", match)]
    require(set(FAMILIES) <= set(names) and len(set(names)) == len(names), "无法读取正式交付标准的类别表")
    rule_files = dict.fromkeys(["发布索引.json", *publication["acceptance"].values(), publication["standard"], *publication["flow"], *publication["review"]])
    return names, {path: fingerprint(ROOT / path) for path in rule_files}


def family(category):
    return category if category in {"SKU", DETAIL} else "主图"


def matrix():
    publication = read(ROOT / "发布索引.json")
    text = (ROOT / publication["standard"]).read_text(encoding="utf-8-sig")
    table = {}
    for line in text.splitlines():
        if not line.startswith("|") or line.count("|") != 5:
            continue
        category, sizes, count, owner = (field.strip() for field in line.strip("|").split("|"))
        if category not in {*FAMILIES, *FULL_SET_EXTRAS, "附图"}:
            continue
        numbers = re.match(r"(\d+)\s*(?:套|张)", count)
        table[category] = {"规格": [list(map(int, pair)) for pair in re.findall(r"(\d+)×(\d+)", sizes)],
                           "默认数": int(numbers[1]) if numbers else None, "依据": count, "工程": owner}
    table["场景图"]["规格"] = table["主图"]["规格"]
    require(table["主图"]["默认数"] and list(map(tuple, table["主图"]["规格"])) == MAIN_SIZES,
            "04 主图数量或规格与终检不兼容")
    return table


def scope_details(scope, categories):
    require(record(scope.get("工单")) and record(scope.get("范围依据")), "开工清单缺工单或范围依据")
    plans = index(scope.get("类别"), "类别", "应交类别")
    require(set(plans) == set(categories),
            f"标准类别不齐：缺 {sorted(set(categories) - plans.keys())}，多 {sorted(plans.keys() - set(categories))}")
    mode = scope.get("范围类型")
    require(mode in {"标准全套", "指定范围"}, "应交基准缺明确范围类型")
    if mode == "指定范围":
        require(record(scope.get("限定范围依据")), "指定范围须记录明确委托范围或已确认的减项")
    items = {}
    for category, plan in plans.items():
        require(type(plan.get("适用")) is bool and record(plan.get("依据")), f"{category}缺适用结论或依据")
        slots = index(plan.get("图位"), "图位", f"{category}图位")
        if not plan["适用"]:
            if mode == "标准全套" and category in (FULL_SET_EXTRAS | set(FAMILIES)):
                require(record(plan.get("减项批准依据")), f"{category}属于标准全套，缺素材须留应交图位，减项需确认")
            require(record(plan.get("原因")) and not slots, f"{category}不适用时须填写原因且应交为零")
            continue
        require(bool(slots), f"{category}适用但未锁定图位")
        for key, slot in slots.items():
            require(key not in items and slot.get("范围") in {"保留", "排除"}, f"{key}图位重复或缺范围结论")
            if slot["范围"] == "排除":
                require(record(slot.get("原因")) and record(slot.get("依据")), f"{key}排除缺原因或依据")
            else:
                size = slot.get("尺寸")
                require(record(slot.get("工程内名称")) and isinstance(size, list) and len(size) == 2
                        and all(type(n) is int and n > 0 for n in size), f"{key}缺工程内名称或尺寸")
                if category == "主图":
                    require(record(slot.get("同图号")), f"{key}缺主图同图号")
                    conforming = tuple(size) in MAIN_SIZES
                elif category == "场景图":
                    conforming = tuple(size) in MAIN_SIZES
                elif category in EXTRA_SIZES:
                    conforming = tuple(size) == EXTRA_SIZES[category]
                elif category == "SKU":
                    conforming = size == [1440, 1440]
                elif category == DETAIL:
                    conforming = size[0] == 1500
                else:
                    conforming = True
                require(conforming or record(slot.get("尺寸例外依据")), f"{key}偏离正式尺寸，缺明确例外依据")
                standard_format = "PNG" if category == "镂空" else "JPEG"
                output_format = slot.get("格式", standard_format)
                require(output_format in {"JPEG", "PNG"} and
                        (output_format == standard_format or record(slot.get("格式例外依据"))),
                        f"{key}实导格式例外缺依据")
                if "占位交付批准" in slot:
                    require(record(slot["占位交付批准"]), f"{key}占位交付的批准依据为空")
            items[key] = (category, slot)
        if mode == "标准全套" and category in (FULL_SET_EXTRAS | set(FAMILIES)):
            retained = [slot for slot in slots.values() if slot["范围"] == "保留"]
            complete = bool(retained)
            if category in ("主图", "场景图"):
                groups = {}
                for slot in retained:
                    unit = slot.get("同图号", "场景")
                    groups.setdefault(unit, []).append(tuple(slot["尺寸"]))
                complete = (len(groups) >= matrix()[category]["默认数"] and
                            all(sorted(sizes) == sorted(MAIN_SIZES) for sizes in groups.values()))
            require(complete or record(plan.get("减项批准依据")),
                    f"{category}缺标准全套画板或规格，减项需确认，缺素材应保留占位")

    engines = index(scope.get("主工程"), "路径", "应交主工程")
    pairs = set()
    retained_families = {family(category) for category, slot in items.values() if slot["范围"] == "保留"}
    for name, engine in engines.items():
        path = relative(name)
        group, stage = engine.get("归属"), engine.get("阶段")
        require(len(path.parts) == 2 and path.parts[0] == "正式工程" and path.suffix.lower() in {".psd", ".psb"},
                f"主工程须位于正式工程目录直接下级：{name}")
        require(group in retained_families and stage in STAGES and (group, stage) not in pairs,
                f"主工程归属或阶段冲突：{name}")
        if mode == "标准全套":
            require(path.suffix.lower() == (".psb" if group == DETAIL else ".psd")
                    or record(engine.get("格式例外依据")), f"{name}主工程格式错误")
        if group != DETAIL:
            require(not any(owner == group for owner, _ in pairs), f"{group}应为一份成套总稿：{name}")
            require(stage == "最终" or record(engine.get("阶段例外依据")),
                    f"{group}的非最终阶段缺明确委托依据：{name}")
        pairs.add((group, stage))
        members = engine.get("图位")
        expected = {key for key, (category, slot) in items.items() if family(category) == group and slot["范围"] == "保留"}
        require(isinstance(members, list) and all(record(key) for key in members)
                and len(members) == len(expected) and set(members) == expected, f"{name}未覆盖本类别全部保留图位")
        names = [items[key][1]["工程内名称"] for key in members]
        require(len(set(names)) == len(names), f"{name}工程内名称重复")
        if group == DETAIL:
            widths = {items[key][1]["尺寸"][0] for key in members}
            require(len(widths) == 1, f"{name}详情长页须同宽")
            require(sum(items[key][1]["尺寸"][1] for key in members) <= 30000 or path.suffix.lower() == ".psb",
                    f"{name}超过 30000 px 应使用 PSB")
    require({group for group, _ in pairs} == retained_families, "部分适用类别缺成套主工程")
    detail_orders = [engine["图位"] for engine in engines.values() if engine["归属"] == DETAIL]
    require(all(order == detail_orders[0] for order in detail_orders), "详情阶段的连续屏序不一致")
    if mode == "标准全套" and DETAIL in retained_families:
        require({s for g, s in pairs if g == DETAIL} == STAGES or record(scope.get("阶段减项批准依据")),
                "标准全套详情缺阶段")
    return items, engines


def risk_marker(layers):
    return any(layer.name.startswith(MARK) or (layer.is_group() and risk_marker(layer)) for layer in layers)


def artwork(path, engine, items, results, enforce_status):
    from psd_tools import PSDImage

    with path.open("rb") as stream:
        version = b"\x00\x02" if path.suffix.lower() == ".psb" else b"\x00\x01"
        require(stream.read(6) == b"8BPS" + version, f"Photoshop 文件头与扩展名不符：{path.name}")
    document = PSDImage.open(path)
    members = [(key, items[key][1]) for key in engine["图位"]]
    names = [slot["工程内名称"] for _, slot in members]
    if engine["归属"] == DETAIL:
        groups = [layer for layer in document if layer.kind == "group"]
        require(not any(layer.kind == "artboard" for layer in document), f"详情应为连续长页：{path.name}")
        groups.sort(key=lambda layer: layer.top)
        require([layer.name for layer in groups] == names, f"详情屏序或保留屏不符：{path.name}")
        width = members[0][1]["尺寸"][0]
        height = sum(slot["尺寸"][1] for _, slot in members)
        require(document.size == (width, height), f"详情长页尺寸不符：{path.name}")
        top = 0
        for layer, (key, slot) in zip(groups, members):
            bottom = top + slot["尺寸"][1]
            background = next((child for child in layer if child.name == "屏背景"
                               and child.vector_mask is not None), None)
            if background:
                normalized = background.vector_mask.bbox
                actual_top, actual_bottom = (normalized[i] * height for i in (1, 3))
            else:
                actual_top, actual_bottom = layer.top, layer.bottom
            require(actual_bottom > actual_top and abs(actual_top - top) <= 1
                    and abs(actual_bottom - bottom) <= 1, f"{key}的实际详情屏与登记区间不符")
            top = bottom
    else:
        groups = [layer for layer in document if layer.kind == "artboard"]
        require(len(groups) == len(names) and {layer.name for layer in groups} == set(names),
                f"多画板总稿缺失、拆分或画板不符：{path.name}")
    mapped = {layer.name: layer for layer in groups}
    if engine["归属"] == "主图":
        columns = {}
        for key, slot in members:
            if items[key][0] != "主图" or tuple(slot["尺寸"]) not in MAIN_SIZES:
                continue
            layer = mapped[slot["工程内名称"]]
            columns.setdefault(slot["同图号"], []).append((MAIN_SIZES.index(tuple(slot["尺寸"])), layer))
        require(len({group[0][1].left for group in columns.values()}) == len(columns),
                "不同主图图号须分列")
        for identifier, group in columns.items():
            group.sort(key=lambda entry: entry[0])
            require(len({index for index, _ in group}) == len(group), f"{identifier}同号规格重复")
            require(all(a.left == b.left and a.bottom <= b.top for (_, a), (_, b) in zip(group, group[1:])),
                    f"{identifier}的同号主图须在同列按规格从上至下排列")
    for key, slot in members:
        layer = mapped[slot["工程内名称"]]
        require(layer.visible, f"{key}的正式画板或屏被隐藏")
        if engine["归属"] != DETAIL:
            require((layer.width, layer.height) == tuple(slot["尺寸"]), f"{key}的画板尺寸不符")
        if not enforce_status:
            continue
        state = results[key]["状态"]
        marker = risk_marker(layer)
        require(state != "成品" or not marker, f"{key}的占位计为成品")
        require(state != "待补占位" or marker, f"{key}缺少工程内待补占位标记")


def inside(root, value):
    path = (root / relative(value)).resolve(strict=True)
    require(path.is_relative_to(root) and path.is_file(), f"交付文件不存在或超出目录：{value}")
    return path


def check(args, categories, rules):
    require(fingerprint(args.baseline) == args.sha256.lower(), "应交基准与开工登记的 SHA-256 不一致")
    scope = read(args.baseline)
    require(scope.get("规范指纹") == rules, "正式规则已更新，先核对变更和适用范围")
    items, engines = scope_details(scope, categories)
    report = read(args.actual)
    require(report.get("工单") == scope["工单"], "实交记录工单与基准不一致")
    actual = index(report.get("类别"), "类别", "实交类别")
    require(set(actual) == set(categories), "实交清单漏列或多列标准类别")
    results = {}
    for category, plan in index(scope["类别"], "类别", "应交类别").items():
        outcome = actual[category]
        planned = set(index(plan["图位"], "图位", f"{category}图位"))
        rows = index(outcome.get("图位"), "图位", f"{category}实交图位")
        require(planned == rows.keys(), f"{category}有图位缺实交结论或多报图位")
        if not plan["适用"]:
            require(outcome.get("状态") == "不适用" and record(outcome.get("原因")) and record(outcome.get("依据")),
                    f"{category}缺未制作说明或依据")
        results.update(rows)

    root = args.delivery.resolve(strict=True)
    require(root.is_dir(), "交付路径须为目录")
    counted = set()
    exports = set()
    pending = []
    for key, (category, item) in items.items():
        row = results[key]
        state = row.get("状态")
        require(state in {"成品", "待补占位", "排除", "未交"}, f"{key}缺有效交付状态")
        require(type(row.get("计入成品")) is bool and row["计入成品"] == (state == "成品"),
                f"{key}的占位或未完成图位计为成品")
        if state != "成品":
            require(record(row.get("原因")) and record(row.get("依据")), f"{key}缺项原因或依据为空")
        require((item["范围"] == "排除") == (state == "排除"), f"{key}擅自改变开工锁定的排除结论")
        if state == "成品":
            require(record(row.get("叠比证据")), f"{key}缺逐图验收证据")
            inside(root, row["叠比证据"])
            counted.add(key)
        elif state == "待补占位":
            require(row.get("待补类型") in MISSING, f"{key}缺待补类型")
            pending.append(key)
            require(args.mode == "review" or record(item.get("占位交付批准")), f"{key}占位尚未获准随正式稿交付")
        else:
            require(state != "未交", f"{key}仍是应交未交")
            require(not row.get("实导"), f"{key}排除图位仍附成品实导")
        if state in {"成品", "待补占位"}:
            export = inside(root, row.get("实导"))
            require(export not in exports, f"{key}实导路径重复")
            exports.add(export)
            from PIL import Image
            with Image.open(export) as image:
                image.load()
                require(list(image.size) == item["尺寸"], f"{key}实导尺寸不符")
                output_format = item.get("格式", "PNG" if category == "镂空" else "JPEG")
                require(image.format == output_format, f"{key}实导编码不符")
                if category == "镂空" and state == "成品":
                    require(image.convert("RGBA").getchannel("A").getextrema()[0] < 255,
                            f"{key}镂空成品缺真实透明像素")

    engineering = root / "正式工程"
    actual_paths = {path.relative_to(root).as_posix() for path in engineering.rglob("*")
                    if path.is_file() and path.suffix.lower() in {".psd", ".psb"}
                    and "link" not in path.relative_to(engineering).parts[:-1]}
    require(actual_paths == set(engines),
            f"正式主工程数量或成套结构不符：缺 {sorted(engines.keys() - actual_paths)}，多 {sorted(actual_paths - engines.keys())}")
    rank = {"骨架": 0, "装配": 1, "最终": 2}
    terminal = {}
    for engine in engines.values():
        group, stage = engine["归属"], engine["阶段"]
        terminal[group] = max(terminal.get(group, -1), rank[stage])
    for name, engine in engines.items():
        artwork(inside(root, name), engine, items, results,
                rank[engine["阶段"]] == terminal[engine["归属"]])
    return {"通过": True, "正式放行": args.mode == "final", "主工程": len(engines),
            "成品": len(counted), "待补占位": pending,
            "排除": sum(item["范围"] == "排除" for _, item in items.values())}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("matrix")
    lock = commands.add_parser("lock")
    lock.add_argument("--scope", required=True, type=Path)
    lock.add_argument("--output", required=True, type=Path)
    validate = commands.add_parser("check")
    validate.add_argument("--baseline", required=True, type=Path)
    validate.add_argument("--sha256", required=True)
    validate.add_argument("--actual", required=True, type=Path)
    validate.add_argument("--delivery", required=True, type=Path)
    validate.add_argument("--mode", choices=("final", "review"), default="final")
    args = parser.parse_args()
    try:
        categories, rules = reference()
        if args.command == "matrix":
            result = matrix()
        elif args.command == "lock":
            scope = read(args.scope)
            scope_details(scope, categories)
            scope["规范指纹"] = rules
            with args.output.open("x", encoding="utf-8") as stream:
                json.dump(scope, stream, ensure_ascii=False, indent=2)
            result = {"基准": str(args.output), "SHA256": fingerprint(args.output)}
        else:
            result = check(args, categories, rules)
    except (OSError, ValueError, ImportError, TypeError, KeyError) as problem:
        print(json.dumps({"通过": False, "正式放行": False, "原因": str(problem)}, ensure_ascii=False))
        return 1
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())

