"""Resolve the published gate and bind the work order to its opening receipt."""
import os
from datetime import datetime, timezone
from tempfile import NamedTemporaryFile
import hashlib
import json
import subprocess
import sys
from pathlib import Path


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def official(rules, *args):
    index = read(rules / "发布索引.json")["acceptance"]
    (rules / index["guide"]).stat()
    cmd = [sys.executable, "-X", "utf8", str(rules / index["script"]), *map(str, args)]
    result = subprocess.run(cmd, capture_output=True, encoding="utf8")
    if result.returncode:
        raise ValueError(result.stdout.strip() or result.stderr.strip())
    return json.loads(result.stdout)


def lock(rules, scope, contract):
    baseline = contract.with_suffix(".baseline.json")
    receipt = contract.with_suffix(".opening.json")
    if receipt.exists() or contract.exists():
        raise FileExistsError(contract)
    result = official(rules, "lock", "--scope", scope, "--output", baseline)
    opening = {"baseline": baseline.name, "sha256": result["SHA256"]}
    with receipt.open("x", encoding="utf8") as stream:
        json.dump(opening, stream, ensure_ascii=False)
    return {"opening": receipt.name, "openingHash": digest(receipt)}


def resolve(contract, data):
    receipt = contract.parent / data["opening"]
    if digest(receipt) != data["openingHash"]:
        raise ValueError("开工记录变更")
    opening = read(receipt)
    baseline = receipt.parent / opening["baseline"]
    if digest(baseline) != opening["sha256"]:
        raise ValueError("开工基准变更")
    return baseline, opening["sha256"]


def match(scope, rows):
    expected = {v["图位"]: (c["类别"], v["尺寸"]) for c in scope["类别"]
                for v in c["图位"] if v["范围"] == "保留"}
    actual = {r["id"]: ("商品详情" if r["kind"] == "详情" else r["kind"], r["size"]) for r in rows}
    if expected != actual or len(actual) != len(rows):
        raise ValueError("制作图位、类别或规格与开工基准不符")



def publication(root=None):
    configured = os.getenv("KUWA_SPEC_ROOT") or os.getenv("KUWA_DESIGN_RELEASE")
    bundled = Path(__file__).resolve().parents[2] / "kuwa-design-spec/rules"
    selected = Path(root or configured or bundled).resolve()
    index = read(selected / "发布索引.json")
    if index.get("workflowVersion") != 2:
        raise ValueError("规则目录须提供 workflowVersion=2 的发布索引")
    return selected


def state_path(contract):
    return contract.with_suffix(".state.json")


def resume(contract, rules=None):
    data = read(contract)
    root = publication(rules or data.get("rulesRoot"))
    baseline, signature = resolve(contract, data)
    scope = read(baseline)
    match(scope, data["rows"])
    if not state_path(contract).is_file():
        raise ValueError("缺工单状态，请核实历史合同和确认记录，在新目录重新锁单")
    state = read(state_path(contract))
    if state["合同指纹"] != digest(contract) or state["基准指纹"] != signature:
        raise ValueError("合同或基准已变，请按批准变更新锁版本")
    for name, expected in data["rules"].items():
        if digest(root / name) != expected:
            raise ValueError("规则更新，复核变更并另锁版本 "+name)
    for row in data["rows"] + data.get("excluded", []):
        if digest(Path(row["ref"])) != row["refHash"]:
            raise ValueError("参考已变 "+row["id"])
    if state["应交"] != scope["类别"] or state["主工程"] != scope["主工程"] or state["红线"] != data["regions"]:
        raise ValueError("接续状态与已锁定基准冲突")
    if state["阶段"] == "技术终检通过":
        last = state["履历"][-1]
        result = Path(last["路径"])
        if not result.is_file() or digest(result) != last["指纹"]:
            raise ValueError("签核后交付记录变化，须复验")
        for row in read(result):
            if digest(result.parent / row["file"]) != row["hash"]:
                raise ValueError("签核后实导变化 "+row["id"])
        for name, expected in state["成套指纹"].items():
            if digest(result.parent / name) != expected:
                raise ValueError("签核后工程或审片依据变化 "+name)
    return state


def save_state(contract, state, step, artifact=None):
    path = state_path(contract)
    event = {"时间": datetime.now(timezone.utc).isoformat(), "阶段": step}
    if artifact:
        event.update(路径=str(artifact.resolve()), 指纹=digest(artifact))
    log = state["履历"]
    with NamedTemporaryFile("w", dir=path.parent, delete=False, encoding="utf8") as stream:
        temp = Path(stream.name)
        state["阶段"] = step
        state["履历"] = log + [event]
        json.dump(state, stream, ensure_ascii=False, indent=2)
    try:
        if not log:
            os.link(temp, path)
        else:
            # Serialize compare-and-replace across concurrent stage completions.
            import msvcrt
            with contract.with_suffix(".lock").open("a+b") as guard:
                guard.seek(0)
                msvcrt.locking(guard.fileno(), msvcrt.LK_LOCK, 1)
                try:
                    if read(path)["履历"] != log:
                        raise ValueError("工单已更新，请重新接续")
                    os.replace(temp, path)
                finally:
                    guard.seek(0)
                    msvcrt.locking(guard.fileno(), msvcrt.LK_UNLCK, 1)
    finally:
        temp.unlink(missing_ok=True)


def require_current(state, stage, artifact):
    last = state["履历"][-1]
    if last["阶段"] != stage or Path(last["路径"]) != artifact.resolve() or last["指纹"] != digest(artifact):
        raise ValueError("当前有效阶段或文件不匹配，请重新核对 "+stage)


def inspect_board(board, kind, slot, key):
    def normalize(text):
        return text.replace("\r\n", "\n").replace("\r", "\n")

    visible = [layer for layer in board.descendants() if layer.is_visible()]
    def text_key(name, value):
        text = normalize(value)
        # Photoshop replaces line breaks in automatically derived layer names on save.
        if normalize(name) == text:
            name = text.replace("\n", " ")
        return name, text

    actual = [text_key(layer.name, layer.text) for layer in visible if layer.kind == "type"]
    expected = [text_key(block["层名"], block["原文"]) for block in slot["活字"]]
    if sorted(actual) != sorted(expected):
        raise ValueError(key + " 原生活字、分层、命名、原文或断行不符")
    if kind in ("主图", "场景图") and not slot.get("背景依据"):
        def covers(layer):
            return (layer.left <= board.left + 1 and layer.top <= board.top + 1
                    and layer.right >= board.right - 1 and layer.bottom >= board.bottom - 1)

        if not any(layer.kind == "smartobject" and layer.clipping and covers(layer)
                   and any(base.name == "黄色摄影剪贴框" and covers(base) for base in layer.parent)
                   for layer in visible):
            raise ValueError(key + " 实际摄影或剪贴框未满铺")


def browser_version(folder):
    proof = read(folder / "审片版本.json")
    if proof != {"html": digest(folder / "整单审片台.html"), "input": digest(folder / "审片输入.json")}:
        raise ValueError("审片台或输入已变化，须重新逐图浏览器读回")


def repeated_rows(image):
    """Flag long, textured, identical scanlines in a photographic edge, ignoring flat fills."""
    gray = image.convert("L")
    width, height = gray.size
    minimum = max(48, height // 24)
    longest = (0, 0)
    for start, stop in [(0, height // 4), (height * 3 // 4, height)]:
        strip = gray.crop((0, start, width, stop)).tobytes()
        previous = None
        first = start
        for y in range(start, stop):
            offset = (y - start) * width
            row = strip[offset:offset + width]
            if previous != row:
                previous = row
                first = y
            count = y + 1 - first
            if count >= minimum and count > longest[1] - longest[0] and len(set(row)) >= 32:
                longest = (first, y + 1)
    return longest if longest[1] else None


def check_photo(image, slot, key):
    region = repeated_rows(image)
    if region and not str(slot.get("背景依据") or "").strip():
        raise ValueError(f"{key} 摄影区域连续重复行 {region[0]}–{region[1]-1}，检查拉伸或补底残迹")
