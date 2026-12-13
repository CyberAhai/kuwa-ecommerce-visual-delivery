# Kuwa 工单三件套公开测试 v1.1.0-beta.1

[返回仓库首页](../README.md) · [复制安装提示词](install-public-beta.md)

四个目录应安装在同一级。生产环境请使用已授权规则、字体和素材，公开测试规则只包含合成工单所需的流程、规格表和终检契约。

| Skill | 入口 |
| --- | --- |
| 取规 | [kuwa-design-spec](../skills/kuwa-design-spec/SKILL.md) |
| 拆单与锁单 | [kuwa-order-intake](../skills/kuwa-order-intake/SKILL.md) |
| 工程装配 | [kuwa-artwork-build](../skills/kuwa-artwork-build/SKILL.md) |
| 终检与审片 | [kuwa-delivery-review](../skills/kuwa-delivery-review/SKILL.md) |

## 无 Adobe 的最小复验

使用 Python 3.11+ 和 Pillow，从仓库根目录执行。脚本自动在临时目录构造虚构图和工单，用独立的兄弟目录复验。

~~~shell
python -m pip install Pillow
python -X utf8 examples/public-workflow/smoke.py
~~~

测试覆盖取规和规格矩阵、五图位锁单与接续、参考与基准被修改后的拒绝、三规格拉伸检测、21 板坐标，以及用真实生成器输出自包含的离线审片 HTML。合成测试不产生 Photoshop 工程，也不签发正式交付。

## Adobe 实作依赖与验收边界

工程执行要求 Windows、pywin32、Pillow、psd-tools、Photoshop 27.x。涉及原生 AI 矢量时需 Illustrator 30.x。整单审片浏览器自动读回另需 Node.js、playwright-core 和本机 Chromium 或 Edge。查看、分发普通离线审片 HTML 可继续用仓库原有 Skill。

已有本机样本核验仅作参考：五图位中的三张拉伸主图被拦截，SKU 技术检查通过但温区证据仍待核；21 板完成了矩阵和坐标回归。完整全套生产验收、其他 GitHub 账号安装和真实跨机接续留待测试。新克隆与隔离安装验证覆盖公开规则路径和脚本契约。
