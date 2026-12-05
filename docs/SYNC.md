# 单向同步 / One-way sync

独立仓库的 `skills/qq-research/` 为唯一维护源。每次准备同步，在 `release-manifest.json` 固定独立 Skill 版本、源文件 SHA256、拟更新 MCP 副本的原 SHA256。冻结候选的复制目录和历史制品继续保留。

在两个全新检出的仓库之间生成审阅补丁：

```sh
python scripts/prepare_mcp_sync.py --target ../qq-knowledge-mcp --output ../qq-research-mcp-review.patch
```

脚本按 Git 的 LF 文本计算 SHA256，兼容检出时的 CRLF 转换。它比较已提交内容与当前索引及工作区，拒绝目标 Skill 存在修改、目标哈希不符或输出路径已经存在。它先运行 `git apply --check --index`，成功后在 MCP 仓库外生成补丁。补丁只涵盖三处：

| 独立维护源 | MCP 目标 |
| --- | --- |
| `skills/qq-research/SKILL.md` | `plugins/qq-knowledge/skills/qq-research/SKILL.md` |
| `skills/qq-research/SKILL.md` | `plugins/qq-knowledge/qq_knowledge/assets/qq-research/SKILL.md` |
| `skills/qq-research/agents/openai.yaml` | `plugins/qq-knowledge/skills/qq-research/agents/openai.yaml` |

MCP 桌面安装器读取第二处单文件副本，所以核心指引保留在 `SKILL.md`。独立 Skill 需要新增运行支持文件时，先评估并测试后续 MCP 打包和安装能力。

审核通过后，在 MCP 的独立开发分支使用 `git apply --index` 应用补丁，确认两份 `SKILL.md` 逐字节相同，审查已有用户的同名 Skill 保护与升级测试。只将该补丁作为一个后续变更。若源文件或任一目标发生更新，先做针对性差异审查，再更新版本清单。禁止用 MCP 副本反向覆盖独立源。

## English

The standalone repository is the source of truth. Pin the standalone version and source hashes, plus the reviewed prior hashes for the MCP targets, in `release-manifest.json`. Generate a patch outside the MCP checkout using the command above. It verifies source bytes, target bytes, and Git applicability without writing into the target. Review and apply it on a separate MCP development branch only after approval. Preserve the byte equality of the two shipped `SKILL.md` copies.
