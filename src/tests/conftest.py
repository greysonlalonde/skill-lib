from pathlib import Path

import pytest


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    for folder in (".claude-plugin", ".cursor-plugin"):
        (tmp_path / folder).mkdir()
        (tmp_path / folder / "marketplace.json").write_text("{}\n", encoding="utf-8")
    return tmp_path
