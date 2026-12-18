# Contributing · 贡献指南

Use a short-lived branch and one focused pull request. Describe the behavior before and after, include tests and update both languages. Only use synthetic data. Never include real chat files or identifiers in commits, logs, issues or screenshots.

请用独立分支提交目标明确的 PR，说明改动前后的行为，附测试并同步中英文。仅使用模拟数据，提交记录、日志、议题和截图中不得出现真实对话或标识符。

## Tests · 测试

Run from the repository root with Python 3.11 or 3.12. Native Windows checks skip on other platforms.
在项目根目录用 Python 3.11 或 3.12 执行。Windows 原生检查在其他系统上会跳过。

```sh
python3 -B -m unittest discover -s tests -v
```

## macOS · Apple Silicon

Install Apple's command line developer tools. The build creates dist/AgentRail.app.
安装 Apple 命令行开发工具。编译后应用位于 dist/AgentRail.app。

```sh
bash macos/build.sh
```

## Windows · x64

Use 64-bit Python 3.12 with Tk, then run the following from PowerShell. The portable folder and ZIP are under dist.
请使用带 Tk 的 64 位 Python 3.12，在 PowerShell 中执行以下命令。便携目录及压缩包位于 dist。

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r windows/requirements.txt
python -m unittest discover -s tests -v
python windows/agentrail.py --self-test
./windows/build.ps1
```

## Review · 验收

Test switching chats, pinning, mixed DPI screens, collapsing, both languages, missing logs and a completed task receiving new work. Keep the databases read-only and the runtime offline. See SECURITY.md for vulnerability reports.

请验证对话切换、固定、混合缩放多屏、折叠、双语切换、缺失日志、已完成任务重新分派。保持数据库只读，运行时不联网。安全问题请阅读 SECURITY.md。
