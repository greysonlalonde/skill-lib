import errno
import json
from pathlib import Path
import re
from typing import assert_type

import pytest
import yaml

from skill_lib._types import (
    ClaudePlugin,
    CursorPlugin,
    Marketplace,
    MarketplaceFields,
    PluginRecord,
    SkillDescription,
    SkillError,
    SkillName,
)
from skill_lib.create import (
    create_skill,
    default_fields,
    load_marketplace,
    parse_description,
    parse_name,
    plugin_entry,
    skill_markdown,
)


NAME = SkillName("demo")
DESCRIPTION = SkillDescription("Covers X.")
MINIMAL = {"name": "m", "owner": {"name": "o"}, "plugins": []}
DEFAULT_FIELDS = {
    "name": "skill-lib",
    "owner": {"name": "Greyson LaLonde"},
    "metadata": {"description": "Agent skills for coding conventions and tools."},
}


def read_json(path: Path) -> object:
    return json.loads(path.read_text(encoding="utf-8"))


def frontmatter(text: str) -> object:
    _, block, _ = text.split("---\n", maxsplit=2)
    return yaml.safe_load(block)


def rejected_calls(root: Path, marketplace: Marketplace, plugin: PluginRecord) -> None:
    create_skill(root=root, name="demo", description=DESCRIPTION)  # ty: ignore[invalid-argument-type]
    create_skill(root=root, name=NAME, description="Covers X.")  # ty: ignore[invalid-argument-type]
    plugin_entry(client="other", name=NAME, description=DESCRIPTION)  # ty: ignore[no-matching-overload]
    marketplace.plugins = ()  # ty: ignore[invalid-assignment]
    marketplace.fields["name"] = "other"  # ty: ignore[invalid-assignment]
    plugin["name"] = "other"  # ty: ignore[invalid-assignment]
    CursorPlugin(
        name=NAME,
        source="skills/demo",
        description=DESCRIPTION,
        extra=1,  # ty: ignore[unknown-typed-dict-constructor-key]
    )


@pytest.mark.parametrize(
    "name",
    [
        pytest.param("git-conventions", id="hyphenated"),
        pytest.param("a", id="one-character"),
        pytest.param("py3", id="digits"),
        pytest.param("a" * 64, id="max-length"),
    ],
)
def test_parse_name_accepts_valid_names(name: str) -> None:
    result = parse_name(raw=name)

    assert_type(result, SkillName)
    assert result == name


@pytest.mark.parametrize(
    ("name", "message"),
    [
        pytest.param("a" * 65, "longer than 64", id="too-long"),
        pytest.param("Git", "lowercase", id="uppercase"),
        pytest.param("-git", "lowercase", id="leading-hyphen"),
        pytest.param("git-", "lowercase", id="trailing-hyphen"),
        pytest.param("git--conventions", "lowercase", id="double-hyphen"),
        pytest.param("git_conventions", "lowercase", id="underscore"),
        pytest.param("", "lowercase", id="empty"),
    ],
)
def test_parse_name_rejects_invalid_names(name: str, message: str) -> None:
    with pytest.raises(SkillError, match=message):
        parse_name(raw=name)


def test_parse_description_strips_whitespace() -> None:
    result = parse_description(raw="  Covers X.  ")

    assert_type(result, SkillDescription)
    assert result == "Covers X."


def test_parse_description_accepts_max_length() -> None:
    assert parse_description(raw="a" * 1024) == "a" * 1024


@pytest.mark.parametrize(
    ("description", "message"),
    [
        pytest.param("   ", "empty", id="blank"),
        pytest.param("a" * 1025, "longer than 1024", id="too-long"),
        pytest.param("one\ntwo", "one line", id="newline"),
        pytest.param("one\rtwo", "one line", id="carriage-return"),
        pytest.param("one\ttwo", "printable", id="tab"),
        pytest.param("one\x85two", "printable", id="next-line"),
        pytest.param("one\x7ftwo", "printable", id="delete"),
        pytest.param("one\N{LINE SEPARATOR}two", "printable", id="line-separator"),
    ],
)
def test_parse_description_rejects_invalid(description: str, message: str) -> None:
    with pytest.raises(SkillError, match=message):
        parse_description(raw=description)


@pytest.mark.parametrize(
    "description",
    [
        pytest.param("Covers X. Use when Y.", id="plain"),
        pytest.param("Rules: X", id="colon-space"),
        pytest.param("Use #tags", id="space-hash"),
        pytest.param("Ends with:", id="trailing-colon"),
        pytest.param("Wait... then go", id="mid-line-ellipsis"),
        pytest.param("yes", id="boolean-word"),
        pytest.param("Null", id="null-word"),
        pytest.param("2026", id="number"),
        pytest.param("`code` first", id="backtick-start"),
        pytest.param('Say "hi" \\ bye', id="quote-and-backslash"),
        pytest.param("Café ünïcode", id="non-ascii"),
        pytest.param("a" * 1024, id="max-length"),
    ],
)
def test_skill_markdown_description_loads_as_same_text(description: str) -> None:
    text = skill_markdown(name=NAME, description=SkillDescription(description))

    assert frontmatter(text=text) == {"name": "demo", "description": description}


@pytest.mark.parametrize("name", ["null", "yes", "on", "123", "1e3"])
def test_skill_markdown_name_loads_as_text(name: str) -> None:
    text = skill_markdown(name=SkillName(name), description=DESCRIPTION)

    assert frontmatter(text=text) == {"name": name, "description": "Covers X."}


def test_skill_markdown_fills_title_and_sections() -> None:
    text = skill_markdown(name=SkillName("git-conventions"), description=DESCRIPTION)

    assert text == (
        "---\n"
        'name: "git-conventions"\n'
        'description: "Covers X."\n'
        "---\n"
        "\n"
        "# Git Conventions\n"
        "\n"
        "Apply these rules unless a repository documents its own.\n"
        "\n"
        "## Rules\n"
        "\n"
        "- Write one rule per line.\n"
        "\n"
        "## References\n"
        "\n"
        "Read the file for the task at hand.\n"
        "\n"
        "| Task | File |\n"
        "|---|---|\n"
    )


def test_plugin_entry_claude_installs_one_skill() -> None:
    entry = plugin_entry(client="claude", name=NAME, description=DESCRIPTION)

    assert_type(entry, ClaudePlugin)
    assert entry == {
        "name": "demo",
        "description": "Covers X.",
        "source": "./",
        "strict": False,
        "skills": ["./skills/demo"],
    }


def test_plugin_entry_cursor_points_at_skill_folder() -> None:
    entry = plugin_entry(client="cursor", name=NAME, description=DESCRIPTION)

    assert_type(entry, CursorPlugin)
    assert entry == {
        "name": "demo",
        "source": "skills/demo",
        "description": "Covers X.",
    }


def test_default_fields_name_marketplace_and_owner() -> None:
    result = default_fields()

    assert_type(result, MarketplaceFields)
    assert result == DEFAULT_FIELDS


def test_create_skill_writes_skill_file(repo: Path) -> None:
    create_skill(root=repo, name=NAME, description=DESCRIPTION)

    text = (repo / "skills" / "demo" / "SKILL.md").read_text(encoding="utf-8")
    assert text == skill_markdown(name=NAME, description=DESCRIPTION)


def test_create_skill_returns_written_files(repo: Path) -> None:
    written = create_skill(root=repo, name=NAME, description=DESCRIPTION)

    assert written == [
        repo / "skills" / "demo" / "SKILL.md",
        repo / ".claude-plugin" / "marketplace.json",
        repo / ".cursor-plugin" / "marketplace.json",
    ]


def test_create_skill_fills_empty_claude_marketplace(repo: Path) -> None:
    create_skill(root=repo, name=NAME, description=DESCRIPTION)

    assert read_json(path=repo / ".claude-plugin" / "marketplace.json") == {
        **DEFAULT_FIELDS,
        "plugins": [plugin_entry(client="claude", name=NAME, description=DESCRIPTION)],
    }


def test_create_skill_fills_empty_cursor_marketplace(repo: Path) -> None:
    create_skill(root=repo, name=NAME, description=DESCRIPTION)

    assert read_json(path=repo / ".cursor-plugin" / "marketplace.json") == {
        **DEFAULT_FIELDS,
        "plugins": [plugin_entry(client="cursor", name=NAME, description=DESCRIPTION)],
    }


def test_create_skill_keeps_existing_fields_and_sorts_entries(repo: Path) -> None:
    path = repo / ".cursor-plugin" / "marketplace.json"
    existing = {
        "name": "custom",
        "version": "1.0.0",
        "owner": {"name": "Someone", "email": "someone@example.com"},
        "plugins": [{"name": "zeta", "source": "skills/zeta", "category": "tools"}],
    }
    path.write_text(json.dumps(existing), encoding="utf-8")

    create_skill(root=repo, name=SkillName("alpha"), description=DESCRIPTION)

    assert read_json(path=path) == {
        "name": "custom",
        "version": "1.0.0",
        "owner": {"name": "Someone", "email": "someone@example.com"},
        "plugins": [
            {"name": "alpha", "source": "skills/alpha", "description": "Covers X."},
            {"name": "zeta", "source": "skills/zeta", "category": "tools"},
        ],
    }


def test_create_skill_keeps_field_order_and_writes_plugins_last(repo: Path) -> None:
    path = repo / ".cursor-plugin" / "marketplace.json"
    existing = {"plugins": [], "owner": {"name": "Someone"}, "name": "custom"}
    path.write_text(json.dumps(existing), encoding="utf-8")

    create_skill(root=repo, name=NAME, description=DESCRIPTION)

    data = read_json(path=path)
    assert isinstance(data, dict)
    assert list(data) == ["owner", "name", "plugins"]


def test_create_skill_rejects_missing_marketplace_file(repo: Path) -> None:
    (repo / ".cursor-plugin" / "marketplace.json").unlink()

    with pytest.raises(SkillError, match=r"cannot read .*No such file"):
        create_skill(root=repo, name=NAME, description=DESCRIPTION)

    assert not (repo / "skills").exists()
    assert not (repo / ".cursor-plugin" / "marketplace.json").exists()
    assert read_json(path=repo / ".claude-plugin" / "marketplace.json") == {}


def test_create_skill_rejects_existing_folder(repo: Path) -> None:
    (repo / "skills" / "demo").mkdir(parents=True)

    with pytest.raises(SkillError, match="already exists"):
        create_skill(root=repo, name=NAME, description=DESCRIPTION)

    assert read_json(path=repo / ".claude-plugin" / "marketplace.json") == {}


def test_create_skill_rejects_existing_entry_without_writing(repo: Path) -> None:
    path = repo / ".cursor-plugin" / "marketplace.json"
    existing = {**MINIMAL, "plugins": [{"name": "demo"}]}
    path.write_text(json.dumps(existing), encoding="utf-8")

    with pytest.raises(SkillError, match="already has a plugin named demo"):
        create_skill(root=repo, name=NAME, description=DESCRIPTION)

    assert not (repo / "skills").exists()
    assert read_json(path=repo / ".claude-plugin" / "marketplace.json") == {}


def test_load_marketplace_rejects_invalid_json(tmp_path: Path) -> None:
    path = tmp_path / "marketplace.json"
    path.write_text("{", encoding="utf-8")

    with pytest.raises(SkillError, match="not valid JSON"):
        load_marketplace(path=path)


@pytest.mark.parametrize(
    ("content", "message"),
    [
        pytest.param([], "{path} does not hold a JSON object", id="array"),
        pytest.param(
            {"name": "m", "owner": {"name": "o"}},
            "{path} has no plugins",
            id="missing-plugins",
        ),
        pytest.param(
            {**MINIMAL, "plugins": {}},
            "plugins in {path} is not a list",
            id="plugins-object",
        ),
        pytest.param(
            {**MINIMAL, "plugins": [1]},
            "a plugin in {path} is not an object",
            id="plugin-number",
        ),
        pytest.param(
            {**MINIMAL, "plugins": [{"source": "x"}]},
            "a plugin in {path} has no name",
            id="plugin-without-name",
        ),
        pytest.param(
            {**MINIMAL, "plugins": [{"name": 1}]},
            "name of a plugin in {path} is not a string",
            id="plugin-number-name",
        ),
        pytest.param(
            {"owner": {"name": "o"}, "plugins": []},
            "{path} has no name",
            id="missing-name",
        ),
        pytest.param(
            {**MINIMAL, "name": 1},
            "name of {path} is not a string",
            id="number-name",
        ),
        pytest.param(
            {"name": "m", "plugins": []},
            "{path} has no owner",
            id="missing-owner",
        ),
        pytest.param(
            {**MINIMAL, "owner": []},
            "owner in {path} is not an object",
            id="owner-array",
        ),
        pytest.param(
            {**MINIMAL, "owner": {"email": "o@example.com"}},
            "owner in {path} has no name",
            id="owner-without-name",
        ),
        pytest.param(
            {**MINIMAL, "owner": {"name": 1}},
            "name of owner in {path} is not a string",
            id="owner-number-name",
        ),
    ],
)
def test_load_marketplace_rejects_malformed_file(
    tmp_path: Path,
    content: object,
    message: str,
) -> None:
    path = tmp_path / "marketplace.json"
    path.write_text(json.dumps(content), encoding="utf-8")

    with pytest.raises(SkillError, match=f"^{re.escape(message.format(path=path))}$"):
        load_marketplace(path=path)


def test_load_marketplace_accepts_minimal_file(tmp_path: Path) -> None:
    path = tmp_path / "marketplace.json"
    path.write_text(json.dumps(MINIMAL), encoding="utf-8")

    marketplace = load_marketplace(path=path)

    assert marketplace.fields == {"name": "m", "owner": {"name": "o"}}
    assert marketplace.plugins == ()


def test_load_marketplace_rejects_non_utf8_file(tmp_path: Path) -> None:
    path = tmp_path / "marketplace.json"
    path.write_bytes(b"\xff")

    with pytest.raises(SkillError, match="not valid UTF-8"):
        load_marketplace(path=path)


def test_load_marketplace_rejects_unreadable_path(tmp_path: Path) -> None:
    with pytest.raises(SkillError, match="cannot read"):
        load_marketplace(path=tmp_path)


def test_create_skill_restores_files_when_write_fails(
    repo: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    claude = repo / ".claude-plugin" / "marketplace.json"
    cursor = repo / ".cursor-plugin" / "marketplace.json"
    write_text = Path.write_text

    def failing_write_text(path: Path, data: str, encoding: str | None = None) -> int:
        if path == cursor:
            raise PermissionError(errno.EACCES, "Permission denied", str(path))
        return write_text(path, data, encoding=encoding)

    monkeypatch.setattr(Path, "write_text", failing_write_text)

    with pytest.raises(SkillError, match=r"cannot write .*Permission denied"):
        create_skill(root=repo, name=NAME, description=DESCRIPTION)

    assert sorted(repo.rglob("*")) == [claude.parent, claude, cursor.parent, cursor]
    assert claude.read_text(encoding="utf-8") == "{}\n"
    assert cursor.read_text(encoding="utf-8") == "{}\n"
