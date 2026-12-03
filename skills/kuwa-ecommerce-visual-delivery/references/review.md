# 离线双栏审片台

用 Python 3 运行 `python 生成审片台.py 工单.json 审片台.html`，从 Skill 的 scripts 目录取生成器。图片相对路径以工单 JSON 所在位置为基准。Pillow 可选，用于生成尺寸元数据和缩略图。生成的 HTML 可在浏览器本地打开。

```json
{
  "project": {"id":"sample-001","title":"虚构商品审片","referenceLabel":"参考","resultLabel":"实导"},
  "images": {"r1":"reference.jpg","o1":"output.jpg"},
  "rows": [
    {"id":"main-01","group":"主图","title":"主图 01 · 1:1","refs":["r1"],"out":"o1","note":"核对裁切和字重。"}
  ]
}
```

以相同图号的标题和比例区分主图规格。更新同一工单时保留项目及图位 ID。排除项的 out 为 null。提交真实工单前，核对参考与实导逐项配对。
