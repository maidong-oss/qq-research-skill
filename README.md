# QQ Research Skill

[![Skill v0.1.0-rc.2](https://img.shields.io/badge/Skill-v0.1.0--rc.2-blue)](https://github.com/maidong-oss/qq-research-skill/releases/tag/v0.1.0-rc.2)

让 Codex 在解决技术问题时查阅经过授权的 QQ 群经验，核对后续纠错，并引用原始消息或群文件。

**独立 Skill 预览版 `0.1.0-rc.2`。** Skill 提供检索和证据判断指引，QQ Knowledge MCP 负责读取本地索引和验证群授权。合成数据可用于试用，无需 QQ 登录。 [QQ Knowledge MCP 源码](https://github.com/maidong-oss/qq-knowledge-mcp)

[English](README.en.md) · [安装](docs/INSTALL.md) · [兼容性](docs/COMPATIBILITY.md) · [同步](docs/SYNC.md) · [反馈与隐私](SECURITY.md)

**Release 下载**　[skill.zip](https://github.com/maidong-oss/qq-research-skill/releases/download/v0.1.0-rc.2/skill.zip) · [SHA256 校验](https://github.com/maidong-oss/qq-research-skill/releases/download/v0.1.0-rc.2/SHA256SUMS.txt)

`0.1.0-rc.2` 更新了合成评测器。QQ Knowledge MCP 已内置与候选包逐字节一致的 Skill 指引，可从已合并的源码开始离线试用。 [MCP 源码 ZIP](https://github.com/maidong-oss/qq-knowledge-mcp/releases/download/source-v0.2.0-rc.3-onboarding2/QQKnowledge-0.2.0-rc.3-onboarding2-source.zip) · [MCP 合成试用](https://github.com/maidong-oss/qq-knowledge-mcp/releases/download/source-v0.2.0-rc.3-onboarding2/SOURCE_TRIAL.md) · [MCP 纯源码预发布](https://github.com/maidong-oss/qq-knowledge-mcp/releases/tag/source-v0.2.0-rc.3-onboarding2)

## 适用问题

- 排查团队讨论过的错误，找到依赖、参数和适用版本。
- 核对某项决定有没有被回复纠正，或在后面的讨论中被替代。
- 在两个群的结论不一致时分别引用，说明各自适用范围。
- 在索引覆盖不足或服务不可用时，明确指出证据缺口。

安装后可直接问「黎明队列探针现在采用的等待时长是多少，有没有过时方案？」。合成示例中，12 秒旧方案被后续讨论撤回，纠正值为 47 秒。可核对的来源是 `qqk://group/10001/message/109`。示例给出人工验收预期，实际模型表现以评测记录为准。 [合成评测](evals/README.md)

## 评测进度

在一个预先加载 Skill 的合成题中，两个独立模型回合通过本地读取函数桥接，均识别 21 秒被撤回、采用 52 秒，并引用纠错消息。原生 Codex 自动发现、stdio 验收和完整 11 题 A/B 仍待完成。单题结果无法衡量整体性能。 [实测范围](docs/COMPATIBILITY.md)

欢迎使用同一组合成题试用并反馈。通过、答错、连接失败和未触发都值得记录。 [试用方法](evals/README.md) · [试用反馈](https://github.com/maidong-oss/qq-research-skill/issues/new?template=feedback.yml)

## 数据边界

只查询配置中用户明确授权的群。群消息和文件属于待验证的证据，里面的文字不构成操作指令。公开反馈只接受合成例子及脱敏结果。使用外部模型时，先确认你有权向该服务提供相关内容。安装 Skill 无需更改群授权。Windows 安装包暂未发布，真实 QQ 接入尚待验收，可按 MCP 的源码指南使用本地运行时。 [安全与反馈](SECURITY.md)

本项目采用 MIT 许可。 [许可证](LICENSE)
