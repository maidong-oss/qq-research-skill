# Contributor guidance

- The canonical Codex Skill is `skills/qq-research/`. This project publishes instructions and synthetic evaluations. The separate QQ Knowledge MCP repository owns the six tool schemas, data storage, and authorization enforcement.
- Preserve implicit task-based discovery. Skip retrieval when it would not help the task. Keep user authorization, read-only QQ operations, and source attribution explicit.
- Use only synthetic data in examples, tests, logs intended for publication, and issue submissions. Evaluate model behavior separately from Skill validation and protocol checks.
- Prepare a reviewable one-way MCP sync patch from a reviewed version of this repository. Keep both `SKILL.md` copies identical in the MCP repository. Follow `docs/SYNC.md`.
