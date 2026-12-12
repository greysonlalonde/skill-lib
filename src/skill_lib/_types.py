"""Types for skills, plugin entries, and marketplace files."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
import json
from pathlib import Path
from typing import Literal, NewType, ReadOnly

from typing_extensions import TypedDict


type Client = Literal["claude", "cursor"]
type JSONObject = dict[str, JSON]
type JSON = JSONObject | list[JSON] | str | int | float | bool | None
type ReadOnlyJSON = (
    Mapping[str, ReadOnlyJSON]
    | Sequence[ReadOnlyJSON]
    | str
    | int
    | float
    | bool
    | None
)

SkillName = NewType("SkillName", str)
SkillDescription = NewType("SkillDescription", str)


class Owner(TypedDict, extra_items=ReadOnly[ReadOnlyJSON]):
    """Marketplace maintainer record.

    Other keys, such as `email`, keep their values.

    Attributes:
        name: Maintainer name.
    """

    name: ReadOnly[str]


class MarketplaceFields(TypedDict, extra_items=ReadOnly[ReadOnlyJSON]):
    """Top-level marketplace fields other than `plugins`.

    Other keys, such as `metadata`, keep their values.

    Attributes:
        name: Marketplace identifier.
        owner: Marketplace maintainer.
    """

    name: ReadOnly[str]
    owner: ReadOnly[Owner]


class SkillPlugin(TypedDict):
    """Keys shared by the plugin entries that `plugin_entry` builds.

    Attributes:
        name: Plugin identifier.
        description: Summary shown in the plugin browser.
    """

    name: SkillName
    description: SkillDescription


class ClaudePlugin(SkillPlugin, closed=True):
    """Claude Code plugin entry installing skills from this repository.

    Attributes:
        source: Repository-relative plugin root.
        strict: Whether `plugin.json` defines the plugin. When `False`, this
            entry is the manifest.
        skills: Paths of the skill directories that the plugin installs.
    """

    source: Literal["./"]
    strict: Literal[False]
    skills: list[str]


class CursorPlugin(SkillPlugin, closed=True):
    """Cursor plugin entry pointing to a single skill directory.

    Attributes:
        source: Path of the skill directory relative to the repository root.
    """

    source: str


class PluginRecord(TypedDict, extra_items=ReadOnly[ReadOnlyJSON]):
    """Plugin entry read from a marketplace file or built by `plugin_entry`.

    Other keys, such as `source`, keep their values.

    Attributes:
        name: Plugin identifier.
    """

    name: ReadOnly[str]


class SkillError(ValueError):
    """Invalid skill metadata, naming conflict, or malformed marketplace."""


@dataclass(frozen=True, slots=True, kw_only=True)
class Marketplace:
    """Marketplace file and its parsed contents.

    Create a changed copy with `copy.replace`.

    Attributes:
        path: Location of the `marketplace.json` file.
        fields: Top-level fields other than `plugins`, in file order.
        plugins: Plugin entries in any order.
    """

    path: Path
    fields: MarketplaceFields
    plugins: tuple[PluginRecord, ...]

    def names(self) -> set[str]:
        """Return the names of the plugin entries."""
        return {plugin["name"] for plugin in self.plugins}

    def render(self) -> str:
        """Return the marketplace as JSON indented by two spaces.

        Sort plugin entries by name and end the text with a newline.
        """
        plugins = sorted(self.plugins, key=lambda plugin: plugin["name"])
        data = {**self.fields, "plugins": plugins}
        return json.dumps(data, indent=2, ensure_ascii=False) + "\n"
