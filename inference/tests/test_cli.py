import pytest

from wand_infer.cli import NOT_IMPLEMENTED_STATUS, build_parser, main


def test_help_lists_every_command(capsys):
    with pytest.raises(SystemExit) as exit_info:
        build_parser().parse_args(["--help"])
    assert exit_info.value.code == 0
    text = capsys.readouterr().out
    for name in ("serve", "models", "replay", "patterns"):
        assert name in text


@pytest.mark.parametrize(
    "argv", [["serve"], ["models"], ["replay"], ["patterns", "build"]]
)
def test_each_command_has_help(argv, capsys):
    with pytest.raises(SystemExit) as exit_info:
        build_parser().parse_args([*argv, "--help"])
    assert exit_info.value.code == 0


def test_shells_report_not_implemented(capsys):
    assert main(["models"]) == NOT_IMPLEMENTED_STATUS
    assert "not implemented" in capsys.readouterr().err
