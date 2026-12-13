"""Skill directory creation and plugin marketplace registration."""

from collections.abc import Mapping
import copy
from importlib import resources
import json
from pathlib import Path
from string import Template
from typing import Literal, assert_never, overload

from skill_lib._constants import (
    MARKETPLACE_DESCRIPTION,
    MARKETPLACE_FILES,
    MARKETPLACE_NAME,
    MAX_DESCRIPTION_LENGTH,
    MAX_NAME_LENGTH,
    NAME_PATTERN,
    OWNER_NAME,
    SKILL_TEMPLATE,
)
from skill_lib._types import (
    JSON,
    ClaudePlugin,
    Client,
    CursorPlugin,
    JSONObject,
    Marketplace,
    MarketplaceFields,
    PluginRecord,
    SkillDescription,
    SkillError,
    SkillName,
)


def parse_name(raw: str) -> SkillName:
    """Validate a skill name against the Agent Skills naming rules.

    Args:
        raw: Unvalidated name.

    Returns:
        The validated name, unchanged.

    Raises:
        SkillError: If the name exceeds the length limit or uses invalid
            characters.
    """
    if len(raw) > MAX_NAME_LENGTH:
        msg = f"name is longer than {MAX_NAME_LENGTH} characters"
        raise SkillError(msg)
    if not NAME_PATTERN.fullmatch(raw):
        msg = (
            "name must be lowercase letters, digits, and single hyphens, "
            "with no hyphen at the start or end"
        )
        raise SkillError(msg)
    return SkillName(raw)


def parse_description(raw: str) -> SkillDescription:
    """Strip and validate a skill description.

    Args:
        raw: Unvalidated description.

    Returns:
        The validated description without leading or trailing whitespace.

    Raises:
        SkillError: If the description is empty, exceeds the length limit,
            or contains a line break or another non-printable character.
    """
    description = raw.strip()
    if not description:
        msg = "description is empty"
        raise SkillError(msg)
    if len(description) > MAX_DESCRIPTION_LENGTH:
        msg = f"description is longer than {MAX_DESCRIPTION_LENGTH} characters"
        raise SkillError(msg)
    if not description.isprintable():
        msg = "description must be one line of printable text"
        raise SkillError(msg)
    return SkillDescription(description)


def skill_markdown(name: SkillName, description: SkillDescription) -> str:
    """Return starter `SKILL.md` text rendered from the package template."""
    template = resources.files("skill_lib").joinpath(SKILL_TEMPLATE)
    return Template(template.read_text(encoding="utf-8")).substitute(
        name=json.dumps(name),
        description=json.dumps(description, ensure_ascii=False),
        title=name.replace("-", " ").title(),
    )


@overload
def plugin_entry(
    client: Literal["claude"],
    name: SkillName,
    description: SkillDescription,
) -> ClaudePlugin: ...
@overload
def plugin_entry(
    client: Literal["cursor"],
    name: SkillName,
    description: SkillDescription,
) -> CursorPlugin: ...
def plugin_entry(
    client: Client,
    name: SkillName,
    description: SkillDescription,
) -> ClaudePlugin | CursorPlugin:
    """Build a marketplace entry for one skill.

    Args:
        client: Target marketplace format.
        name: Skill identifier.
        description: Summary shown in the plugin browser.

    Returns:
        A Claude Code entry installing `skills/<name>`, or a Cursor entry
        pointing to `skills/<name>`.
    """
    match client:
        case "claude":
            return ClaudePlugin(
                name=name,
                description=description,
                source="./",
                strict=False,
                skills=[f"./skills/{name}"],
            )
        case "cursor":
            return CursorPlugin(
                name=name,
                source=f"skills/{name}",
                description=description,
            )
        case _:
            assert_never(client)


def default_fields() -> MarketplaceFields:
    """Return the top-level fields of a new marketplace file."""
    return {
        "name": MARKETPLACE_NAME,
        "owner": {"name": OWNER_NAME},
        "metadata": {"description": MARKETPLACE_DESCRIPTION},
    }


def parse_object(value: JSON, where: str) -> JSONObject:
    """Return a parsed JSON value if it is a JSON object.

    Args:
        value: Parsed JSON value.
        where: Description of the value for the error message.

    Returns:
        The same object.

    Raises:
        SkillError: If `value` is not a JSON object.
    """
    if not isinstance(value, dict):
        msg = f"{where} is not an object"
        raise SkillError(msg)
    return value


def required_value(record: Mapping[str, JSON], key: str, where: str) -> JSON:
    """Return the value stored under `key`.

    Args:
        record: Parsed JSON object.
        key: Key to read.
        where: Description of `record` for the error message.

    Returns:
        The stored value.

    Raises:
        SkillError: If `record` has no `key`.
    """
    if key not in record:
        msg = f"{where} has no {key}"
        raise SkillError(msg)
    return record[key]


def required_string(record: Mapping[str, JSON], key: str, where: str) -> str:
    """Return the string stored under `key`.

    Args:
        record: Parsed JSON object.
        key: Key to read.
        where: Description of `record` for the error message.

    Returns:
        The stored string.

    Raises:
        SkillError: If `record` has no `key` or its value is not a string.
    """
    value = required_value(record=record, key=key, where=where)
    if not isinstance(value, str):
        msg = f"{key} of {where} is not a string"
        raise SkillError(msg)
    return value


def parse_plugin(value: JSON, path: Path) -> PluginRecord:
    """Validate one plugin entry of a marketplace file.

    Args:
        value: Entry from the `plugins` list.
        path: Location of the `marketplace.json` file.

    Returns:
        The entry with all of its keys.

    Raises:
        SkillError: If the entry is not an object or has no string `name`.
    """
    where = f"a plugin in {path}"
    record = parse_object(value=value, where=where)
    name = required_string(record=record, key="name", where=where)
    return {**record, "name": name}


def parse_fields(record: Mapping[str, JSON], path: Path) -> MarketplaceFields:
    """Validate the top-level fields of a marketplace file.

    Args:
        record: Top-level object without its `plugins` key.
        path: Location of the `marketplace.json` file.

    Returns:
        The fields with all of their keys, in file order.

    Raises:
        SkillError: If `name` or `owner.name` is missing or not a string, or
            `owner` is missing or not an object.
    """
    where = str(path)
    owner_where = f"owner in {path}"
    owner = parse_object(
        value=required_value(record=record, key="owner", where=where),
        where=owner_where,
    )
    return {
        **record,
        "name": required_string(record=record, key="name", where=where),
        "owner": {
            **owner,
            "name": required_string(record=owner, key="name", where=owner_where),
        },
    }


def load_marketplace(path: Path) -> Marketplace:
    """Load and validate a marketplace file.

    An empty JSON object starts a new marketplace with `default_fields` and no
    plugins.

    Args:
        path: Location of the `marketplace.json` file.

    Returns:
        The parsed marketplace.

    Raises:
        SkillError: If the file cannot be read, is not UTF-8, contains
            invalid JSON, or is not a JSON object, if a required top-level
            field is missing or has the wrong type, or if `plugins` is not a
            list of objects with string names.
    """
    try:
        raw: JSON = json.loads(path.read_text(encoding="utf-8"))
    except OSError as error:
        msg = f"cannot read {path}: {error.strerror}"
        raise SkillError(msg) from error
    except UnicodeDecodeError as error:
        msg = f"{path} is not valid UTF-8"
        raise SkillError(msg) from error
    except json.JSONDecodeError as error:
        msg = f"{path} is not valid JSON: {error}"
        raise SkillError(msg) from error
    if not isinstance(raw, dict):
        msg = f"{path} does not hold a JSON object"
        raise SkillError(msg)
    if not raw:
        return Marketplace(path=path, fields=default_fields(), plugins=())
    raw_plugins = required_value(record=raw, key="plugins", where=str(path))
    if not isinstance(raw_plugins, list):
        msg = f"plugins in {path} is not a list"
        raise SkillError(msg)
    return Marketplace(
        path=path,
        fields=parse_fields(
            record={key: value for key, value in raw.items() if key != "plugins"},
            path=path,
        ),
        plugins=tuple(parse_plugin(value=plugin, path=path) for plugin in raw_plugins),
    )


def write_files(files: Mapping[Path, str]) -> None:
    """Write UTF-8 files, restoring the previous state if a write fails.

    Create missing parent directories. On failure, restore the previous
    contents of existing files, delete new files, and remove the directories
    that this call created.

    Args:
        files: Text to write, keyed by file path.

    Raises:
        SkillError: If a directory or file cannot be written.
    """
    originals = {path: path.read_bytes() if path.exists() else None for path in files}
    created_dirs: list[Path] = []
    try:
        for path, text in files.items():
            for directory in reversed(path.parents):
                if not directory.exists():
                    directory.mkdir()
                    created_dirs.append(directory)
            path.write_text(text, encoding="utf-8")
    except OSError as error:
        for path, original in originals.items():
            if original is not None:
                path.write_bytes(original)
            elif path.exists():
                path.unlink()
        for directory in reversed(created_dirs):
            directory.rmdir()
        msg = f"cannot write {error.filename}: {error.strerror}"
        raise SkillError(msg) from error


def create_skill(
    root: Path,
    name: SkillName,
    description: SkillDescription,
) -> list[Path]:
    """Create `skills/<name>/SKILL.md` and register it in marketplaces.

    Validate the skill directory and marketplace files before writing. If a
    write fails, leave the repository as it was.

    Args:
        root: Repository root directory.
        name: Validated skill name.
        description: Validated skill description.

    Returns:
        Written file paths, starting with `SKILL.md` followed by the
        marketplace files.

    Raises:
        SkillError: If the skill directory exists, a marketplace contains a
            plugin with the same name, a marketplace file is malformed, or a
            file cannot be written.
    """
    skill_dir = root / "skills" / name
    if skill_dir.exists():
        msg = f"{skill_dir} already exists"
        raise SkillError(msg)
    marketplaces = {
        client: load_marketplace(path=root / path)
        for client, path in MARKETPLACE_FILES.items()
    }
    for marketplace in marketplaces.values():
        if name in marketplace.names():
            msg = f"{marketplace.path} already has a plugin named {name}"
            raise SkillError(msg)

    files = {skill_dir / "SKILL.md": skill_markdown(name=name, description=description)}
    for client, marketplace in marketplaces.items():
        entry = plugin_entry(client=client, name=name, description=description)
        updated = copy.replace(marketplace, plugins=(*marketplace.plugins, entry))
        files[marketplace.path] = updated.render()
    write_files(files=files)
    return list(files)
