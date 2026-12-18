# AgentRail

[简体中文](README.zh-CN.md) · [Download](https://github.com/hjskyline/AgentRail/releases/latest) · [Report a bug](https://github.com/hjskyline/AgentRail/issues/new/choose)

**Watch Codex subagents work without leaving the main chat.** A small desktop panel follows your current local conversation, shows nested assignments and lets you pin a chat while you work elsewhere.

<p align="center"><img src="docs/media/en.png" width="300" alt="English sidebar showing three sample agents"> &nbsp; <img src="docs/media/zh.png" width="300" alt="Chinese sidebar in dark mode"></p>

*macOS previews with fictional data. Windows uses a separate Tk interface.* Independent, MIT-licensed project. No OpenAI affiliation.

## Get started

| Platform | Package | How to run |
| --- | --- | --- |
| macOS 14+ · Apple Silicon | [macOS ZIP](https://github.com/hjskyline/AgentRail/releases/latest/download/AgentRail-macOS-arm64.zip) | Requires Apple Command Line Tools for `/usr/bin/python3`. Unzip and open AgentRail.app. |
| Windows 10/11 · x64 | [Windows ZIP](https://github.com/hjskyline/AgentRail/releases/latest/download/AgentRail-Windows-x64.zip) | Extract the entire folder and run AgentRail.exe next to its bundled runtime. |

The macOS build is ad-hoc signed and not notarized. The Windows build is unsigned. Check the SHA256SUMS file on the release page or [build locally](CONTRIBUTING.md). Only run software you trust.

1. Open the local Codex desktop app and return to a conversation. Try asking it to “use two subagents to review tests and documentation separately.”
2. Expand a card for the task path, time range and exact token count. Use the pencil or note button to label a task. The task name comes from the agent path. Encrypted instructions are never decrypted.
3. Pin a chat with the pin button or choose a recent one from the title menu. Select **Follow Codex** to resume tracking. Collapse the panel if it overlaps your chat, or leave space to the right of the window.
4. Switch languages or quit from the macOS menu bar icon or the Windows **···** menu.

## How much context is left?

The main context meter sits below the chat title even when no agents are running. Each card shows its own window. The collapsed panel keeps the main chat’s remaining percentage visible.

- **The bar shows usage. The number on the right shows space left.** The bar turns amber at 75% used and red at 90%. For example, 132K used out of 258.4K leaves about 49%.
- Hover over the meter on macOS for exact counts. Windows shows the remaining main chat tokens directly. Expand a card for its remaining count.
- Each estimate uses that thread’s latest `last_token_usage.total_tokens` and `model_context_window`. This uses the full reported window, so percentages may differ from clients that subtract a system reserve. Usage can drop after compaction. Missing measurements show as unavailable. Context space is independent of five-hour and weekly account quotas.

## Reading the numbers

The visible panel polls about once a second. Totals sum the subagents, including cached inputs, and exclude the main thread. They do not measure billing or quota. Missing usage is shown as a dash. Time sums active turns and excludes idle gaps when the turn history is available. A finished agent may receive more work.

## Limits and privacy

This floating window reads local Codex metadata and route logs. It makes no network requests and never patches the client. Details are in [Privacy](PRIVACY.md). Cloud-only chats are unsupported. With multiple windows, logging delays or changes to the private desktop schema, the selected chat may lag. **Recent chat** is a fallback, so check the title or pin a chat. Windows live tracking still needs validation across desktop versions.

[Changelog](CHANGELOG.md) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [Code of conduct](CODE_OF_CONDUCT.md) · [MIT License](LICENSE)
