# Privacy · 隐私说明

AgentRail has no server, analytics, account access or network client. It opens local databases under CODEX_HOME (default ~/.codex) in read-only mode. It reads thread relationships, names, usage, timing and activity types. It reads local session JSONL files for per-thread token counts and context limits, and for activity on older threads. It does not retain message bodies or account limits. Desktop route logs identify the selected conversation. The recent-chat menu can display chat titles or previews. Hide the panel before screen sharing.

AgentRail 没有服务器、分析上报、账号访问或网络客户端。它以只读方式打开 CODEX_HOME（默认 ~/.codex）的本地数据库，读取线程关系、名称、用量、计时和活动类型。它从本地会话 JSONL 文件读取各线程的 Token 计数和上下文上限，也从旧线程文件读取活动记录，不保留消息正文或账号限额。桌面日志中的路由用于判断当前对话。最近对话菜单可能显示标题或预览，分享屏幕前请先隐藏面板。

macOS checks process and window geometry. Windows enumerates top-level windows and checks executable paths to locate Codex. No screen images or process paths are saved. Preferences, pinned IDs and unencrypted notes stay in macOS preferences (local.codex.AgentRail) or %LOCALAPPDATA%\AgentRail\settings.json. Do not store secrets there. Quit and remove the app to uninstall. Remove the preferences separately if desired.

macOS 查询进程和窗口位置，Windows 枚举顶层窗口并核对可执行文件路径。程序不保存屏幕图像或进程路径。偏好、固定对话 ID 和明文备注仅保存在 macOS 偏好域 local.codex.AgentRail 或 Windows 的 %LOCALAPPDATA%\AgentRail\settings.json。请勿在备注中存放密钥。卸载时退出并移除应用，可另行清除偏好。
