# AgentRail

[English](README.md) · [下载最新版](https://github.com/hjskyline/AgentRail/releases/latest) · [反馈问题](https://github.com/hjskyline/AgentRail/issues/new/choose)

**留在 Codex 主对话，也能看到每个子 Agent 在做什么。** 面板跟随当前本地对话，展示分层任务、状态、耗时和 Token 用量。切换到其他对话时也能固定追踪原任务。

<p align="center"><img src="docs/media/zh.png" width="300" alt="深色中文子任务面板"> &nbsp; <img src="docs/media/en.png" width="300" alt="浅色英文子任务面板"></p>

*上图为 macOS 版，均使用虚构示例。Windows 版使用独立的 Tk 界面。* 本项目由社区独立开发，采用 MIT 许可，与 OpenAI 无隶属关系。

## 安装

| 平台 | 安装包 | 启动方式 |
| --- | --- | --- |
| macOS 14 及以上 · Apple Silicon | [macOS 压缩包](https://github.com/hjskyline/AgentRail/releases/latest/download/AgentRail-macOS-arm64.zip) | 需安装 Apple 命令行工具以提供 `/usr/bin/python3`。解压后打开 AgentRail.app。 |
| Windows 10/11 · x64 | [Windows 压缩包](https://github.com/hjskyline/AgentRail/releases/latest/download/AgentRail-Windows-x64.zip) | 解压整个目录，保留同目录下的运行库，双击 AgentRail.exe。 |

macOS 版为本地签名，未公证。Windows 版未签名。可用发布页的 SHA256SUMS 核对下载文件，也可[自行编译](CONTRIBUTING.md)。请只运行你信任的软件。

1. 回到 Codex 桌面端的本地对话。可以试试「请用两个子 Agent 分别检查测试和文档」。
2. 展开任务卡片查看路径、起止时间和准确用量。任务名称取自子线程路径，工具不会解密分派指令。点铅笔或备注按钮可添加说明。
3. 点击图钉或从标题菜单选中对话即可固定，选择「跟随 Codex」恢复自动切换。右侧空间不足时面板会覆盖部分聊天区域，可收起或在窗口右侧留出空间。
4. 在 macOS 菜单栏图标或 Windows 的「···」菜单中切换语言、退出应用。

## 上下文还剩多少？

主对话的进度条在标题下方，即使没有子 Agent 也会显示。每张子任务卡片单独计算，收起面板后仍可看到主对话的剩余百分比。

- **进度条表示已用量，右侧数字表示剩余比例。** 已用达到 75% 变为橙色，达到 90% 变为红色。例：已用 132K、窗口 258.4K，约剩 49%。
- macOS 将光标停在进度条上查看具体数值。Windows 直接显示主对话剩余 Token 数，展开卡片可查看子任务余量。
- 数据取自各线程最近一次模型调用的 `last_token_usage.total_tokens` 和 `model_context_window`。按完整窗口计算，可能与扣除系统保留量的客户端百分比略有差异。压缩后数字会回落，缺少测量值时显示「暂无数据」。上下文空间与账号 5 小时或每周用量限额无关。

## 如何理解统计

面板显示时约每秒刷新。Token 总数只汇总子 Agent，含缓存输入，不含主对话，不能用来计算账单或额度。短横线代表暂无数据。存在完整回合记录时，耗时按各轮执行时间累计，剔除轮次间的空闲间隔。已完成的子 Agent 可以继续接收新任务。

## 限制与隐私

面板是独立悬浮窗，只读本机 Codex 元数据和路由日志，不联网、不修改客户端。详见[隐私说明](PRIVACY.md)。纯云端对话暂不支持。多窗口、日志延迟或内部数据格式变更均可能影响跟随效果。显示「最近活跃对话」时请核对标题，必要时手动固定。Windows 版与不同版本 Codex 的实际联动仍需验证。

[版本记录](CHANGELOG.md) · [参与贡献](CONTRIBUTING.md) · [安全报告](SECURITY.md) · [行为准则](CODE_OF_CONDUCT.md) · [MIT 许可证](LICENSE)
