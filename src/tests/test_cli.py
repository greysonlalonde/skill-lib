from pathlib import Path

import pytest

from skill_lib.cli import main


def test_main_create_prints_written_files(
    repo: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    main(argv=["create", "demo", "-d", "Covers X.", "--root", str(repo)])

    assert capsys.readouterr().out == (
        "wrote skills/demo/SKILL.md\n"
        "wrote .claude-plugin/marketplace.json\n"
        "wrote .cursor-plugin/marketplace.json\n"
    )


def test_main_create_defaults_root_to_current_folder(
    repo: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.chdir(repo)

    main(argv=["create", "demo", "-d", "Covers X."])

    assert (repo / "skills" / "demo" / "SKILL.md").is_file()


def test_main_create_exits_with_message_on_skill_error(repo: Path) -> None:
    (repo / "skills" / "demo").mkdir(parents=True)

    with pytest.raises(SystemExit, match=r"error: .* already exists"):
        main(argv=["create", "demo", "-d", "Covers X.", "--root", str(repo)])


@pytest.mark.parametrize(
    ("argv", "message"),
    [
        pytest.param(
            ["create", "Bad", "-d", "Covers X."],
            "lowercase letters",
            id="invalid-name",
        ),
        pytest.param(["create", "demo", "-d", " "], "description is empty", id="blank"),
        pytest.param(["create", "demo"], "--description", id="missing-description"),
        pytest.param([], "required: {create}", id="missing-command"),
    ],
)
def test_main_rejects_invalid_arguments(
    argv: list[str],
    message: str,
    capsys: pytest.CaptureFixture[str],
) -> None:
    with pytest.raises(SystemExit) as exc_info:
        main(argv=argv)

    assert exc_info.value.code == 2
    assert message in capsys.readouterr().err
