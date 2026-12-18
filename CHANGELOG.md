# Changelog · 版本记录

## 1.1.0 · 2026-12-18

- Show separate context meters for the main chat and every subagent on both platforms. Keep the main percentage visible when collapsed.
- Highlight 75% and 90% usage. Handle inherited history, missing data and compaction without summing lifetime tokens.

- 双平台主对话和各个子 Agent 分别显示上下文用量、上限与剩余百分比。折叠后保留主对话余量。
- 已用达到 75% 和 90% 时分别变为橙色和红色。处理继承历史、数据缺失和上下文压缩，单独保留累计用量统计。

## 1.0.0 · 2026-12-18

- First public release for Apple Silicon Macs and x64 Windows PCs. Windows live integration is experimental.
- Follow or pin local chats, inspect nested agents, filter active tasks and add private notes.
- English and Simplified Chinese interfaces, local-only statistics and per-agent elapsed time.

- 首次公开发布，支持 Apple Silicon Mac 与 x64 Windows。Windows 实际对话跟随处于实验阶段。
- 跟随或固定本地对话，查看嵌套任务、筛选进行中的任务、添加本地备注。
- 支持简体中文与英文界面，统计每个子 Agent 的耗时和用量，数据留在本机。
