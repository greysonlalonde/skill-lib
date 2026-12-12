"""Command-line interface for maintaining the skill-lib repository.

Typical usage example:

  uv run skill-lib create my-skill --description "Covers X. Use when Y."
"""

import argparse
from collections.abc import Callable
from pathlib import Path
import sys
from typing import Protocol

from skill_lib._types import SkillDescription, SkillError, SkillName
from skill_lib.create import create_skill, parse_description, parse_name


class CreateArgs(argparse.Namespace):
    """Parsed arguments of the `create` subcommand.

    Attributes:
        name: Name of the new skill.
        description: Skill description written to `SKILL.md`.
        root: Repository root directory.
    """

    name: SkillName
    description: SkillDescription
    root: Path


class Parser[T](Protocol):
    """Value parser that takes the raw text as the keyword argument `raw`."""

    def __call__(self, raw: str) -> T:
        """Return the parsed value or raise `SkillError`."""
        ...


def argument[T](parse: Parser[T]) -> Callable[[str], T]:
    """Adapts a parser to an argparse type function.

    Args:
        parse: Value parser that raises `SkillError` on invalid input.

    Returns:
        An argparse type function that translates `SkillError` into
        `argparse.ArgumentTypeError` with the same message.
    """

    def convert(raw: str) -> T:
        try:
            return parse(raw=raw)
        except SkillError as error:
            raise argparse.ArgumentTypeError(str(error)) from error

    return convert


def build_parser() -> argparse.ArgumentParser:
    """Returns the argument parser for the `skill-lib` CLI."""
    parser = argparse.ArgumentParser(
        prog="skill-lib",
        description="Maintain the skill-lib repository.",
    )
    subcommands = parser.add_subparsers(required=True)
    create = subcommands.add_parser(
        "create",
        help="create a skill and add it to the marketplaces",
        description=(
            "Create skills/<name>/SKILL.md and add the skill to the Claude Code "
            "and Cursor marketplaces."
        ),
    )
    create.add_argument(
        "name",
        type=argument(parse=parse_name),
        help="skill name, such as git-conventions",
    )
    create.add_argument(
        "-d",
        "--description",
        required=True,
        type=argument(parse=parse_description),
        help="what the skill covers and when to use it",
    )
    create.add_argument(
        "--root",
        type=Path,
        default=Path(),
        help="repository root, which defaults to the current folder",
    )
    return parser


def run_create(root: Path, name: SkillName, description: SkillDescription) -> None:
    """Runs `create` and prints the written paths relative to `root`.

    On `SkillError`, the command prints the error and exits with status 1.

    Args:
        root: Repository root directory.
        name: Name of the new skill.
        description: Skill description written to `SKILL.md`.
    """
    root = root.resolve()
    try:
        written = create_skill(root=root, name=name, description=description)
    except SkillError as error:
        sys.exit(f"error: {error}")
    for path in written:
        print(f"wrote {path.relative_to(root)}")  # noqa: T201


def main(argv: list[str] | None = None) -> None:
    """Parses command-line arguments and runs the `create` subcommand.

    Args:
        argv: Arguments without the program name, or `None` to read
            from `sys.argv`.
    """
    args = build_parser().parse_args(argv, namespace=CreateArgs())
    run_create(root=args.root, name=args.name, description=args.description)
