"""Paths shared by the Windows build checks and optional emulator tests."""

import os
from pathlib import Path

TOOLS = Path(os.environ["LOCALAPPDATA"]) / "EmeraldLegacyBuild"
MSYS = Path(os.environ.get("EMERALD_MSYS2") or TOOLS / "msys64")
NM = MSYS / "ucrt64/bin/arm-none-eabi-nm.exe"
