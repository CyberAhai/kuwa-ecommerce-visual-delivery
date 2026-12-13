---
name: kuwa-design-spec
description: 公开测试版的电商工单取规入口，配合同级的接单、工程制作和交付验收 Skill。
---

# 公开设计规范入口

从本目录的 [公开规则索引](rules/发布索引.json) 取规。开始新工单前，用同级 kuwa-order-intake 的 `matrix` 读取 04 规格，用 `freeze` 锁定已确认的范围。接续先 `resume`，核对原参考和锁定指纹。制作交给同级 kuwa-artwork-build，验收交给同级 kuwa-delivery-review。只执行委托指定的阶段。

公开规则用于学习和测试。所有示范素材为虚构，商用工单需要合法素材和授权规则。批准的外部规则用 `--rules` 或 `KUWA_SPEC_ROOT` 指定，须符合 workflowVersion=2。业务签发与技术终检分别记录。
