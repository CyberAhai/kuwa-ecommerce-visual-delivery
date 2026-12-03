# 安装裤哇版 Skill 并独立生成审片台

[返回首页](../README.md) · [功能介绍](features.md) · [零基础审片与 AI 返修](review-demo.md)

先将完整仓库下载并解压到本地。以下命令从仓库根目录执行。只需要生成审片台时，可直接从第 2 步开始。

## 1. 安装并调用 Codex Skill

把整个 `skills/kuwa-ecommerce-visual-delivery` 复制到工作目录的 `.agents/skills/` 下。Windows PowerShell 示例：

~~~powershell
New-Item -ItemType Directory -Force '.agents/skills' | Out-Null
Copy-Item -Path 'skills/kuwa-ecommerce-visual-delivery' -Destination '.agents/skills' -Recurse
~~~

安装后应能看到 `.agents/skills/kuwa-ecommerce-visual-delivery/SKILL.md`，以及同目录下的 `scripts/` 和 `references/`。如需跨项目使用，将该目录复制到用户目录的 `.agents/skills/` 下。若选择器里未出现，重新加载 Codex 或重启。

在 Codex 打开安装后的工作目录，选择 `kuwa-ecommerce-visual-delivery`，或在支持 `$` 的界面显式调用：

~~~text
使用 $kuwa-ecommerce-visual-delivery。以 examples/offline-demo/manifest.json 为本次清单，
核对图位、参考和实导路径，并在 examples/offline-demo/ 下生成 review-built.html。
~~~

裤哇真实工单应附本单适用的品牌规范、产品和 SKU、图位及规格、参考与素材、授权范围和交付路径。把已确认和待核信息写清楚，尤其是价格、活动、品牌标识及检测结论。若需要 PSD，另外提供适用的 Photoshop 编辑环境及字体、链接素材等依赖。

## 2. 准备图位清单

可从[完整示范清单](../examples/offline-demo/manifest.json)开始，或使用以下最小结构。将图片放在 JSON 所在目录的 `images/` 下，使用 UTF-8 保存 JSON。

~~~json
{
  "project": {
    "id": "sample-001",
    "title": "虚构收纳盒审片",
    "referenceLabel": "参考",
    "resultLabel": "实导"
  },
  "images": {
    "ref01": "images/sku-ref.png",
    "out01": "images/sku-blue.png"
  },
  "rows": [
    {
      "id": "sku-01",
      "group": "SKU",
      "title": "SKU 01 · 雾蓝",
      "refs": ["ref01"],
      "out": "out01",
      "note": "核对色名与示意色。"
    }
  ]
}
~~~

- `project.id` 和 `project.title` 必填。更新同一工单时保留项目 ID、图位 ID 及主图分组 ID，便于在浏览器中延续记录。
- `images` 用图片 ID 映射相对路径，路径以 JSON 所在目录为基准。优先使用浏览器能显示的 PNG 或 JPEG。
- `rows` 至少有一项且 ID 不重复。每项写明 `group`、`title`、`refs` 和 `out`。多张参考可写为 ID 数组。排除项写 `"out": null`，并用可选的 `note` 记录原因。
- 主图组使用 `"group": "主图"`，同一套的各规格统一填写 `setId`，标题写入 `1:1` 等比例。详情组名包含“详情”，按切片从上到下排列。

## 3. 独立生成离线 HTML

安装 Python 3.8 或更高版本。模板与三个 JS 文件应保留在生成脚本同一目录中。使用示范清单运行：

~~~shell
python "skills/kuwa-ecommerce-visual-delivery/scripts/生成审片台.py" "examples/offline-demo/manifest.json" "examples/offline-demo/review-built.html"
~~~

若系统命令名为 `python3`，直接替换命令中的 `python`。输出目录须已存在。命令成功后双击 `review-built.html`。本步骤可独立运行，无需安装 Skill 或 Photoshop。

默认可用 Python 标准库生成完整页面。如需尺寸元数据和专用缩略图，为同一解释器执行 `python -m pip install Pillow`，再运行生成命令。仓库附带的[预生成 HTML](../examples/offline-demo/review.html)使用标准库模式生成。生成时报缺少图片 ID 或文件时，依次核对 `refs`、`out`、`images` 中的键与文件路径。

## 4. 审片并导出交接

1. 在桌面 Chrome 或 Edge 打开本地 HTML。切换主图比例与 SKU 后，进入详情页，滚动浏览切片。切换“逐片对比”后可定位到排除项。
2. 选择“通过”“返修”或“待定”，再写一条批注。重新打开同一份本地 HTML 可检查意见是否恢复。
3. 需要附件时，在当前图位使用“添加附件”，也可将文件拖入意见区域，或粘贴剪贴板中的截图。PSD、AI 等可作为交接附件保留为原文件。
4. 选择 CSV、JSON 或 Markdown 并导出。需要同时交接原附件时，点“意见与附件 ZIP”。导出的意见文件是审片记录，重新生成页面仍使用第 2 步的工单清单。移动页面或更换浏览器前先导出意见与附件。

可按[零基础练习](review-demo.md)用虚构工单试填五项、导出意见、交给 AI 整理返修任务，并生成下一轮审片台。
