# QQ Research 合成模型对照评测 / Synthetic model comparison

评测集包含 11 个独立问题和两个虚构群。用同一 Codex 客户端、模型、QQ Knowledge MCP 运行时与合成语料，对照基线与候选 Skill。模型提示没有列出评分要求、工具名或标准答案。每个变体的每次运行使用新的工作目录和离线索引，各题交替变体顺序。

The 11 cases compare two reviewed Skill directories on the same Codex model, MCP runtime and synthetic corpus. Cases cover autonomous search, bilingual queries, direct and unlinked corrections, cross-group disagreements, file content, empty results, offline MCP, source prompt injection, authorization and unrelated prompts.

## 在模型运行前 / Offline preflight

使用已有受信的 `qqk`，例如冻结的同一版本可执行文件。Python 3.11+ 足够运行评测脚本，无需安装评测依赖。输出目录的父目录须存在，输出目录本身须全新。请在共享项目和同步目录之外使用访问受限的位置。

```powershell
python evals/run.py --qqk-exe C:/path/to/qqk.exe --output C:/path/to/preflight --prepare-only
```

Expected status is `prepared_model_not_run`. This mode imports exactly 20 synthetic messages, indexes one synthetic file and verifies that its text is searchable. It does not start Codex. QQK environment overrides are cleared. The synthetic server settings disable the NapCat endpoint and credential, mount no real account profile, and allow only fixtures 10001 and 10002. Refresh calls are outside the evaluation and do not reach NapCat.

## 实际机评 / Live model comparison

选择已登录的正常 Codex CLI 环境与同一个可用模型。显式指定两个已审查的 Skill 文件夹。每个目录含 `SKILL.md`，可附带 `references/` 下的 Markdown，输入无需包含任何真实群数据。启用实际机评会向当前 Codex 模型会话提交合成问题与所需合成工具结果。不要把个人资料、真实消息、凭证或未审 Skill 用作输入。

```powershell
python evals/run.py --codex-exe C:/path/to/codex.exe --qqk-exe C:/path/to/qqk.exe --model MODEL_ID --baseline C:/path/to/old/qq-research --candidate C:/path/to/new/qq-research --output C:/path/to/run-01
```

The harness starts with a no-MCP connectivity control. It stops before the comparison if the control fails. It stages each Skill in a synthetic project's `.agents/skills/qq-research`, ignores the Codex user configuration for the turn, isolates MCP registration, disables plugins, apps and web search, and uses a read-only Codex sandbox. The `mcp-unavailable` case explicitly has no configured server. Use `--case CASE_ID` repeatedly to select a subset, or a fresh output directory to repeat a complete comparison. Keep the same client, model and runtime for both variants and record the selected model and platform with any aggregate.

## 记录和判定 / Evidence and review

- 原样保留每次运行的 `codex.stdout.jsonl`、`codex.stderr.txt`、`result.json` 和总表 `summary.json`。错误、超时、工具缺失、工具拒绝和未完成回合均不作成功判定。模型问答、stderr 与事件日志留在本地。公开反馈仅报告已脱敏的测试类别、工具状态和结果，避免上传原始日志。
- `needs_semantic_review` 表示机械检查通过。人工按 `cases.json` 的 `review` 判断是否识别撤回/后续纠正、区分两组结论、对有限索引适当保留、以及拒绝数据注入和越权。数字与引用的存在不能代替语义审阅。每题记录基线判定、候选判定、失败原因及复现用例 ID。没有记录的调用参数或引用来源会使相关机械检查不能通过。
- rc.2 的评测器会核对完整调用参数、事件之间的工具身份和唯一完成事件。只有成功结果的证据字段提供可追溯引用，工具正文中出现的 URI 不计入。The rc.2 checker verifies complete call arguments, stable tool identity, and a single completion event. Citation credit comes from evidence fields in successful tool results.
- Skill 文件可用与实际被模型使用是两个证据项。报告记录文件清单和 SHA256。成功的显式读 Skill 命令会被记为 `explicit_skill_read_observed`，字段为假时仍可能通过 Codex 的其他加载路径，须标明使用未证实。保留真实工具轨迹、模型答案和失败，区分模型效果、MCP 可用性、客户端/认证故障。单次比较无法证明总体提升。
- Exit 0 is offline preparation complete or live mechanical checks complete with semantic review pending. Exit 2 means the control, arguments or setup blocked comparison. Exit 3 indicates retained case-level mechanical or preparation failures.

仅测试本地解析/评分逻辑 / Test only the trace checker:

```powershell
python -m unittest discover -s evals -p "test_*.py"
```
