"""Candidate Codex Desktop log roots for classic and Store installations.

The Store virtualizes LocalAppData for the packaged desktop process.
See https://github.com/openai/codex/issues/61147 for both locations.
"""

import os
from pathlib import Path


def log_roots() -> list[Path]:
    """Return candidates even before the first desktop log has been created."""
    raw = os.environ.get("LOCALAPPDATA")
    base = Path(raw) if raw else Path.home() / "AppData" / "Local"
    package = base / "Packages" / "OpenAI.Codex_2p2nqsd0c76g0"
    return [
        base / "Codex" / "Logs",
        package / "LocalCache" / "Local" / "Codex" / "Logs",
    ]
