from pathlib import Path
import hashlib, importlib.util, json, os, shutil, subprocess, sys, tempfile
from PIL import Image, ImageDraw

REPO = Path(__file__).resolve().parents[2]
NAMES = ("kuwa-design-spec", "kuwa-order-intake", "kuwa-artwork-build", "kuwa-delivery-review")
ENV = {k: v for k, v in os.environ.items() if k.upper() not in {"KUWA_SPEC_ROOT", "KUWA_DESIGN_RELEASE", "PYTHONPATH"}}

def run(script, *args, failure=None):
    result = subprocess.run([sys.executable, "-B", "-X", "utf8", str(script), *map(str, args)],
                            cwd=script.parent, env=ENV, capture_output=True, text=True, encoding="utf8")
    output = result.stdout + result.stderr
    if failure:
        assert result.returncode and failure in output, output
    else:
        assert result.returncode == 0, output
    return result.stdout

def dump(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf8")

with tempfile.TemporaryDirectory(prefix="kuwa-public-") as temp:
    root = Path(temp)
    for name in NAMES:
        shutil.copytree(REPO / "skills" / name, root / ".agents/skills" / name)
    skills = root / ".agents/skills"
    rules = skills / "kuwa-design-spec/rules"
    intake = skills / "kuwa-order-intake/scripts/run.py"
    terminal = rules / "交付标准/交付清单终检.py"
    viewer = rules / "交付标准/双栏审片台/生成审片台.py"
    run(intake, "check")
    matrix = json.loads(run(intake, "matrix"))
    sizes = matrix["主图"]["规格"]
    assert sizes == [[1440,1440],[1440,1920],[1440,2160]]
    assert matrix["主图"]["默认数"]*3 + matrix["场景图"]["默认数"]*3 + sum(matrix[k]["默认数"] for k in ("白底","镂空","吊牌")) == 21
    ref = root / "reference.png"
    im = Image.new("RGB", (240, 160), "#eee6da")
    ImageDraw.Draw(im).rounded_rectangle((30,30,210,130), radius=12, fill="#446e80")
    im.save(ref)
    items = [{"kind":"主图","id":"main","refs":[ref.name]},
             {"kind":"SKU","id":"sku","refs":[ref.name]},
             {"kind":"详情","id":"detail","refs":[ref.name],"sizes":[[1500,1100]]}]
    brief = root / "brief.json"
    dump(brief, dict(brief="公开测试／虚构盒子",brand="虚构商品",stage="终稿",items=items,
                     regions={ref.name:[{"box":[0,0,240,160],"act":"保留","what":"合成示意","reason":"验证配对","class":"商品图"}]}))
    planned = {"主图":[("main-"+str(w)+"x"+str(h),[w,h]) for w,h in sizes],
               "SKU":[("sku",[1440,1440])],"商品详情":[("detail",[1500,1100])]}
    plans=[]; engines=[]
    for kind in matrix:
        rows=planned.get(kind,[])
        slots=[{"图位":key,"范围":"保留","工程内名称":key,"尺寸":size,"同图号":"main","活字":[],"无活字依据":"合成无文字"} for key,size in rows]
        plans.append({"类别":kind,"适用":bool(rows),"依据":"公开合成委托","原因":"合成委托未包含","图位":slots})
        if rows:
            engines.append({"路径":"正式工程/"+kind+".psd","归属":kind,"阶段":"最终","图位":[key for key,_ in rows]})
    scope=root/"scope.json"
    dump(scope,{"工单":"DEMO-01","范围类型":"指定范围","范围依据":"公开测试","限定范围依据":"三主图、一 SKU、一详情","类别":plans,"主工程":engines})
    contract=root/"contract.json"
    run(intake,"freeze","--brief",brief,"--scope",scope,"--out",contract)
    assert len(json.loads(contract.read_text("utf8"))["rows"])==5
    state=json.loads(run(intake,"resume","--contract",contract))
    assert state["阶段"]=="已锁单"
    original=ref.read_bytes()
    ref.write_bytes(original+b"changed")
    run(intake,"resume","--contract",contract,failure="参考已变")
    ref.write_bytes(original)
    baseline=contract.with_suffix(".baseline.json")
    original=baseline.read_bytes()
    baseline.write_bytes(original+b" ")
    run(intake,"resume","--contract",contract,failure="开工基准变更")
    baseline.write_bytes(original)
    run(terminal,"check","--baseline",baseline,"--sha256","0"*64,"--actual",scope,"--delivery",root,failure="SHA-256 不一致")
    sys.path.insert(0,str(intake.parent))
    import scope_gate
    for h in (1440,1920,2160):
        strip = Image.frombytes("L",(1440,1),bytes(range(256))*5+bytes(range(160)))
        stretched = strip.resize((1440,h))
        try:
            scope_gate.check_photo(stretched,{},"合成主图")
        except ValueError as error:
            assert "连续重复行" in str(error)
        else:
            raise AssertionError("合成拉伸未被拦截")
    scope_gate.check_photo(Image.new("RGB",(1440,1440),"#cccccc"),{},"纯色")
    path=skills/"kuwa-artwork-build/scripts/run.py"
    spec=importlib.util.spec_from_file_location("public_artwork",path)
    build=importlib.util.module_from_spec(spec); spec.loader.exec_module(build)
    boards=[{"kind":k,"unit":u,"size":s} for k,u in [("主图",i) for i in range(5)]+[("场景图",5)]+[("白底",6),("镂空",7),("吊牌",8)] for s in (sizes if k in ("主图","场景图") else matrix[k]["规格"])]
    build.position_boards(boards,"主图")
    assert len(boards)==21 and len({tuple(b["origin"]) for b in boards})==21
    assert [b["origin"] for b in boards[:3]]==[[0,0],[0,1504],[0,3488]]
    page_spec=root/"view.json"
    dump(page_spec,{"project":{"id":"public-demo","title":"虚构商品"}, "images":{"ref":ref.name},
                    "rows":[{"id":"test","group":"主图","title":"主图 01 · 1:1","refs":["ref"],"out":"ref"}]})
    html=root/"review.html"
    run(viewer,page_spec,html)
    assert "虚构商品" in html.read_text("utf8") and "image/png" in html.read_text("utf8")
    print("PASS workflowVersion=2, 5-point freeze/resume, tamper rejection, 3 stretched images, 21-board positions, offline HTML")
