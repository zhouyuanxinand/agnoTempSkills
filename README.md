# SkillHub M0

仅作本地工程验证。包内只有 UTF-8 LF 文本，示例全部合成。发布、维护团队与非作者复核待确认。技能不授予工具权限。运行期只投影 SKILL.md，开发期可另投影 agents/openai.yaml。参考资料和评测只供维护者检查。

从根目录用 Python 3.13 运行 `python index.py --write`，复核目录和权限后运行 `python index.py && python -m unittest discover -s tests`。CI 需完整 Git 历史。包内 manifest.yaml 用 JSON 兼容 YAML，路径为 skills/{development,runtime}/小写短横线名称。每包最多 32 文件、规范化后 256 KiB。禁止脚本、可执行位、链接文件、跨包引用和额外依赖。正文只用指向包内文本的相对行内链接。摘要为所有 100644 文件按相对路径排序的紧凑 UTF-8 JSON 对象的 SHA-256，值为原始文本，无时间戳。内容变化须升版本。contract.py 由两端各自审查，消费方不运行源仓库代码。

tests 下的关键词检查只作模拟选择。真实 Agno 加载、分页、隔离、共享预算、离线自检和模板复制在脚手架执行。自动选择与真实助手结果需分开记录。
