# 兼容矩阵 / Compatibility matrix

| 环境 / Environment | 接口与证据 / Contract and evidence |
| --- | --- |
| QQ Knowledge MCP `0.2.0rc3` 源码 / source | 兼容六个现有工具的名称和参数。后端和群授权不由 Skill 修改。 |
| 本机离线索引 / Local offline index | 可用搜索、来源、记录和上下文工具。两个刷新工具需要已配置的在线源和本次明确同步授权。 |
| 已授权 NapCat / Authorized NapCat | 沿用 MCP 的本机、认证、群白名单与下载约束。Skill 不提供接入服务。此候选未用真实 QQ 验收。 |
| CPython 3.14.10 Windows `9306bb0` | 同一工具接口。该 Windows 冻结候选仅留作审批和历史验收，公开二进制暂缓。 |
| Codex Skill 与 stdio MCP / Codex with stdio MCP | 建议在独立项目做同模型、同数据、同提示的对照。Skill 格式、工具协议和真实模型行为是独立的验收项。 |

## 评测证据 / Evaluation evidence

合成桥接单题中，原版 7 次、候选 6 次读取均成功。两次答复都采用 52 秒并引用 `qqk://group/10001/message/212`。原生无 MCP 连通性对照超时，stdio 探针未完成初始化。自动发现和完整 11 题模型对照仍待社区验证。单题的调用次数无法推断总体成本或准确率。

Both turns found the same 52-second correction in one synthetic case. The baseline made seven successful reads and the candidate made six. The native connectivity control timed out, and the stdio probe did not complete initialization. Community trials can supply evidence for native discovery and the remaining cases. [Evaluation suite](../evals/README.md)

## MCP 接口

| 工具 | 参数与范围 |
| --- | --- |
| `qq_search` | `query`，可选 `group_id`、`kind`、`limit=10`。`kind` 为 `message` 或 `file`。索引搜索按文本子串，默认返回最近的命中。 |
| `qq_get_entry` | `uid`，取一条授权的索引记录，正文可能截断。 |
| `qq_get_context` | `uid`、`window=3`，返回有限相邻消息及已索引的回复关系。`window` 限制在 0–20，直接回复另有上限。 |
| `qq_sources` | 无参数，检查已授权群及本地索引覆盖，不能用于判断 QQ 历史完整。 |
| `qq_refresh_recent` | `count=50`，明确授权按当前白名单同步时拉取最近的有界消息，并更新本地索引。没有 `group_id` 参数。 |
| `qq_refresh_file_index` | `max_files=100`，按当前白名单更新群文件元信息，不下载正文。没有 `group_id` 参数。 |

[当前工具实现](https://github.com/maidong-oss/qq-knowledge-mcp/blob/main/plugins/qq-knowledge/qq_knowledge/mcp_server.py) · [独立模型评测](../evals/README.md)
