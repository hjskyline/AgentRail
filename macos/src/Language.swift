import Foundation

enum Language: String, CaseIterable {
    case system, en, zh

    var label: String {
        switch self {
        case .system: return "System / 跟随系统"
        case .en: return "English"
        case .zh: return "简体中文"
        }
    }

    var chinese: Bool {
        switch self {
        case .system: return Locale.preferredLanguages.first?.hasPrefix("zh") ?? false
        case .en: return false
        case .zh: return true
        }
    }

    // The telemetry bridge also supplies a small set of fixed labels.
    // Never translate free-form notes, user-defined task names or chat contents.
    private static let english = [
        "运行中": "Running",
        "等待中": "Waiting",
        "已完成": "Done",
        "已停止": "Stopped",
        "失败": "Failed",
        "执行失败": "Failed",
        "未知": "Unknown",
        "暂无状态": "Unavailable",
        "执行中": "Working",
        "终端命令": "Terminal command",
        "编辑文件": "File edit",
        "搜索网页": "Web search",
        "调用工具": "Tool call",
        "查看图片": "Image inspection",
        "协作通信": "Agent coordination",
        "输出消息": "Message",
        "压缩上下文": "Context compaction",
        "等待": "Waiting",
        "分析中": "Analysis",
        "未命名对话": "Untitled chat",
        "未命名任务": "Untitled task",
        "暂无本地对话": "No local chats",
        "正在连接 Codex…": "Connecting to Codex…",
        "等待打开本地对话": "Open a local chat",
        "此对话暂无本地记录": "No local records for this chat",
        "等待上报": "Usage pending",
        "主对话上下文": "Main context",
        "上下文": "Context",
        "暂无数据": "Unavailable",
        "按最近一次调用估算，进度条表示已用比例。":
            "Estimated from the latest call. The bar shows the share used.",
        "最近活动": "Latest",
        "编辑本地任务备注": "Edit local task note",
        "输入备注，留空可清除": "Note (blank to clear)",
        "保存": "Save",
        "现在": "Now",
        "子 Agent": "Subagents",
        "固定此对话": "Pin this chat",
        "恢复跟随 Codex": "Resume following Codex",
        "收起到右侧": "Collapse to the right",
        "自动跟随 Codex": "Follow Codex",
        "固定到最近对话": "Pin a recent chat",
        "点击切换或固定对话": "Switch or pin a chat",
        "暂时无法读取本地记录": "Cannot read local records",
        "没有正在运行的任务": "No active tasks",
        "此对话暂无子 Agent": "No subagents in this chat",
        "正在重试，请检查 Codex 和本机 Python 3。": "Retrying. Check Codex and your local Python 3 installation.",
        "可从上方菜单选择已保存的对话。": "Choose a saved chat from the menu above.",
        "点击「全部」查看已结束的任务。": "Select All to see finished tasks.",
        "Codex 分派任务后，进度会自动显示在这里。": "Progress appears here when Codex delegates a task.",
        "运行 / 等待": "Active",
        "总 Tokens": "Total tokens",
        "子 Agent 累计用量，含缓存输入，不含主对话。+ 表示部分尚未上报。":
            "Subagent usage includes cached inputs and excludes the main chat. A plus sign indicates partial data.",
        "任务": "Tasks",
        "全部": "All",
        "进行中": "Active",
        "重新连接中": "Reconnecting",
        "已固定对话": "Pinned",
        "跟随 Codex": "Following Codex",
        "最近活跃对话": "Recent chat",
        "本地只读 · 1 秒刷新": "Read-only · 1s",
        "展开子 Agent 面板": "Show subagents",
        "收起面板": "Collapse panel",
        "展开面板": "Expand panel",
        "自动跟随 Codex 对话": "Follow Codex chat",
        "切到其他应用时仍显示": "Keep visible in other apps",
        "退出 AgentRail": "Quit AgentRail"
    ]

    func text(_ key: String) -> String {
        chinese ? key : Self.english[key] ?? key
    }

    func remaining(_ percent: String) -> String {
        chinese ? "剩余 \(percent)" : "\(percent) left"
    }

    func contextDetails(_ window: ContextWindow) -> String {
        let count = "\(window.used.formatted()) / \(window.limit.formatted())"
        let left = window.remaining.formatted()
        let numbers = chinese ? "已用 \(count) · 剩余 \(left) tokens" : "\(count) used · \(left) tokens left"
        return numbers + "\n" + text("按最近一次调用估算，进度条表示已用比例。")
    }
}

extension Model {
    func t(_ key: String) -> String { language.text(key) }
    func chatTitle(_ title: String) -> String {
        title == "未命名对话" ? t(title) : title
    }
}
