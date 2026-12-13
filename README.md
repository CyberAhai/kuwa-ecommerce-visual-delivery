# 裤哇电商视觉交付 v1.0.1

把主图、SKU 图和详情页的参考图与交付图配对，生成可本地打开的双栏审片台。裤哇版 Codex Skill 从确认 SKU 和品牌规范开始，指导搭可编辑工程、核对实导并交接。已拿到参考图和成品的团队可直接生成审片台。

[功能介绍](docs/features.md) · [安装与使用教程](docs/guide.md) · [零基础审片与 AI 返修](docs/review-demo.md) · [离线示范 HTML](examples/offline-demo/review.html) · [示范清单](examples/offline-demo/manifest.json)

![虚构商品 LOOP 随身收纳盒的方形示例实导](examples/offline-demo/images/main-square.png)

## 工单三件套公开测试 v1.1.0-beta.1

新增取规、接单锁单、工程制作和交付验收四个同级 Skill。[公开测试说明](docs/public-beta.md) · [一键安装提示词](docs/install-public-beta.md)

## 快速体验

下载 [示范 HTML](examples/offline-demo/review.html) 后，在桌面浏览器中打开本地文件。GitHub 文件页可用于下载，交互在浏览器打开本地 HTML 后运行。示范 HTML 内嵌全部图片和脚本，单独分发即可审片。第一次使用可跟做[零基础练习](docs/review-demo.md)，从给五个图位写意见开始，到集中交给 AI 返修并开下一轮复审。

从仓库根目录运行下面的命令，可用同一份清单重新生成。要求 Python 3.8 或更高版本，Pillow 可选。

~~~shell
python "skills/kuwa-ecommerce-visual-delivery/scripts/生成审片台.py" "examples/offline-demo/manifest.json" "examples/offline-demo/review-built.html"
~~~

打开生成的 `examples/offline-demo/review-built.html`。切换主图的 1:1、3:4、4:3，或在详情页连续阅读与逐片对比之间切换，再记录决定、批注并导出意见。

## 选择入口

| 场景 | 使用方式 | 输入与输出 |
| --- | --- | --- |
| 需要从工单走到可编辑工程与实导 | [安装 Codex Skill](docs/guide.md) | 用工单、参考、素材和尺寸规范组织制作与验收 |
| 已有参考图和实导图 | [直接运行生成器](docs/guide.md#3-独立生成离线-html) | 输入 JSON 清单和图片，输出单个 HTML |
| 收到审片 HTML | [跟做审片与 AI 返修](docs/review-demo.md) | 输入判定、批注和可选附件，导出意见或 ZIP |

代码与文档采用 [MIT 许可](LICENSE)。示范使用自行绘制的虚构素材，标识位置统一使用通用 `LOGO` 占位。实际工单的图片、商标与其他素材按其各自授权使用。
