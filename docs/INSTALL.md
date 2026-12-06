# 安装 QQ Research / Install QQ Research

安装范围优先选一个测试项目。在已有 MCP 的情况下，确认连接器来源和当前群授权。没有 MCP 时，按 QQ Knowledge MCP 的开发者安装指南使用源码运行；可以先用合成示例。 [连接器安装说明](https://github.com/maidong-oss/qq-knowledge-mcp/blob/main/docs/DEVELOPMENT.md)

1. 在同一 GitHub 预览发行下载 `skill.zip` 和 `SHA256SUMS.txt`，用 SHA256 核对 ZIP 后解压。 [预览下载](https://github.com/maidong-oss/qq-research-skill/releases/tag/v0.1.0-rc.1)
2. 定位解压目录中的 `qq-research` 文件夹。公开的 rc.1 源码 ZIP 使用 `qq-research-skill/skills/qq-research/`，新版候选的独立安装 ZIP 将该文件夹放在顶层。阅读其中的 `SKILL.md`，将文件夹复制到测试项目的 `.agents/skills/qq-research/`。如该位置已有自行修改的同名 Skill，请保留它并另建测试项目。检查项目级和用户级副本，评测时仅加载待比较的版本。
3. 在该项目开启新 Codex 会话。首次可用 `$qq-research` 明确调用。评测自主触发时，直接问技术问题，不提示技能名、工具名或答案。
4. 用合成数据验证。若工具不可用，检查 Codex 发现的 MCP 服务和权限。完整模型评测见套件文档。 [评测说明](https://github.com/maidong-oss/qq-research-skill/blob/main/evals/README.md)

回滚时只移除本次复制的项目级目录，或恢复备份的同名 Skill。MCP 配置、授权和索引由连接器管理。

## English

Set up QQ Knowledge MCP from its reviewed source and start with synthetic data. Download `skill.zip` and verify it against `SHA256SUMS.txt` from the same preview. The public rc.1 source ZIP places the Skill at `qq-research-skill/skills/qq-research/`. The new candidate installation ZIP places `qq-research/` at the top level. After extraction, copy the relevant folder to `.agents/skills/qq-research/` within a dedicated test project. If you have a customized copy, leave it in place and choose a clean test project. Check for duplicate project-level and user-level copies before attributing a result to a version. [Preview downloads](https://github.com/maidong-oss/qq-research-skill/releases/tag/v0.1.0-rc.1)

Start a new Codex session in that project. `$qq-research` explicitly invokes the skill. For an autonomous retrieval evaluation, ask the neutral technical question without naming the skill, tools, or answer. To roll back, remove the project-local copy you added or restore its backup.
