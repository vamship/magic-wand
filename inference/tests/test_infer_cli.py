import pytest

from wand_infer.cli import build_parser, main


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


def test_the_models_command_lists_the_mock(capsys):
    assert main(["models"]) == 0
    assert "mock" in capsys.readouterr().out


def test_replay_prints_one_line_per_result(tmp_path, capsys):
    import shutil
    from pathlib import Path

    import cv2
    from support import scene_frames
    from test_capture_engine import gesture_centers

    config = tmp_path / "config"
    shutil.copytree(Path(__file__).resolve().parents[2] / "config", config)
    path = tmp_path / "clip.mp4"
    frames = scene_frames(gesture_centers())
    writer = cv2.VideoWriter(
        str(path), cv2.VideoWriter_fourcc(*"mp4v"), 30.0, (640, 480)
    )
    for image, _ in frames:
        writer.write(image)
    writer.release()
    argv = ["replay", str(path), "--config", str(config), "--model", "mock"]
    argv += ["--profile", "mac-camera-orange", "--json"]
    assert main(argv) == 0
    lines = [
        line for line in capsys.readouterr().out.splitlines() if line.strip()
    ]
    import json

    kinds = {json.loads(line)["kind"] for line in lines}
    assert kinds <= {"recognized", "ignored", "discarded", "failed"}
    assert (
        main(
            [
                "replay",
                str(path),
                "--config",
                str(config),
                "--model",
                "nope",
                "--profile",
                "x",
            ]
        )
        == 1
    )
