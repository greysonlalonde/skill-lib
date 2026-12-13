"""Constants for skill validation and marketplace files."""

from collections.abc import Mapping
from pathlib import Path
import re
from typing import Final

from skill_lib._types import Client


MARKETPLACE_FILES: Final[Mapping[Client, Path]] = {
    "claude": Path(".claude-plugin") / "marketplace.json",
    "cursor": Path(".cursor-plugin") / "marketplace.json",
}
MARKETPLACE_NAME: Final = "skill-lib"
OWNER_NAME: Final = "Greyson LaLonde"
MARKETPLACE_DESCRIPTION: Final = "Agent skills for coding conventions and tools."
SKILL_TEMPLATE: Final = "SKILL.md.tmpl"
NAME_PATTERN: Final = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
MAX_NAME_LENGTH: Final = 64
MAX_DESCRIPTION_LENGTH: Final = 1024
