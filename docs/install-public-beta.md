# 复制给 Codex 安装公开测试版

~~~text
请从 https://github.com/CyberAhai/kuwa-ecommerce-visual-delivery 的 main 分支，在临时目录干净克隆 v1.1.0-beta.1 或更新的兼容版本。在当前 Codex 用户的 ~/.agents/skills/ 中安装 skills/ 下的 kuwa-design-spec、kuwa-order-intake、kuwa-artwork-build、kuwa-delivery-review。保留四个目录的同级关系及全部子目录。仓库内原有的 kuwa-ecommerce-visual-delivery 可按需另装，已有安装保留。若同名 Skill 已有不同内容，把整套公开版装在独立测试工作区的 .agents/skills/，避免混用，并告诉我应在哪个工作区打开 Codex。

实际检查四个 SKILL.md 的 name，核对公开发布索引 workflowVersion=2，从干净克隆运行 python -X utf8 examples/public-workflow/smoke.py。使用已有 Python 3.11+ 和 Pillow；如缺 Pillow，请在测试虚拟环境里安装。不要使用本机共享盘或生产规则，不执行 Adobe 实作。最后报告源码版本、安装路径、实测结果和调用 $kuwa-design-spec 的方式。
~~~
