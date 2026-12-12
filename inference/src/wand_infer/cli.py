"""Command line of the inference application (`wand-infer`)."""

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

NOT_IMPLEMENTED_STATUS = 2

COMMANDS = {
    "serve": "Start the application.",
    "models": "List the models and whether each is usable.",
    "replay": "Run the pipeline on a video file.",
    "patterns": "Work with the spell patterns.",
}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="wand-infer",
        description="Recognize wand spells live.",
    )
    subparsers = parser.add_subparsers(dest="command", metavar="command")
    for name, summary in COMMANDS.items():
        command = subparsers.add_parser(name, help=summary, description=summary)
        if name in ("models", "replay"):
            command.add_argument(
                "--config", type=Path, default=None, help="configuration folder"
            )
        if name == "replay":
            command.add_argument("video", type=Path, help="the video file")
            command.add_argument("--model", required=True, help="model id")
            command.add_argument(
                "--profile", required=True, help="profile name"
            )
            command.add_argument(
                "--strictness", type=float, default=None, help="0 to 1"
            )
            command.add_argument(
                "--json", action="store_true", help="one JSON object per line"
            )
        if name == "serve":
            command.add_argument(
                "--config",
                type=Path,
                default=None,
                help="the configuration folder",
            )
            command.add_argument("--model", default=None, help="model id")
            command.add_argument("--profile", default=None, help="profile name")
            command.add_argument(
                "--camera", type=int, default=None, help="camera index"
            )
            command.add_argument(
                "--port", type=int, default=None, help="port to listen on"
            )
            command.add_argument(
                "--log-level",
                default="info",
                choices=["debug", "info", "warning", "error"],
                help="how much to show on the console (default: info)",
            )
        if name == "patterns":
            actions = command.add_subparsers(dest="action", metavar="action")
            build = actions.add_parser(
                "build",
                help="build the spell patterns from the training data",
                description="For each label, pick the real gesture nearest "
                "the label's mean and write the patterns file.",
            )
            build.add_argument(
                "--training-data",
                type=Path,
                default=Path("training-data"),
                help="the training data folder (default: training-data/)",
            )
            build.add_argument(
                "--config",
                type=Path,
                default=Path("config"),
                help="the configuration folder (default: config/)",
            )
    return parser


def patterns_build(training_data: Path, config: Path) -> int:
    """Write ``config/spell-patterns.json`` from the training data."""
    from wand_core.settings import SettingsError
    from wand_infer import settings, spellbook

    try:
        labels = list(settings.load_labels(config))
        patterns = spellbook.build_patterns(training_data, labels)
    except (SettingsError, spellbook.PatternsError, OSError) as error:
        print(f"wand-infer: {error}", file=sys.stderr)
        return 1
    except ImportError as error:
        print(
            f"wand-infer: {error.name} is needed to read the training data; "
            "install it with the `patterns` extra",
            file=sys.stderr,
        )
        return 1
    target = config / spellbook.PATTERNS_FILE
    spellbook.write_patterns(target, patterns)
    print(f"wrote {target} for {len(patterns.patterns)} spells")
    return 0


SHUTDOWN_GRACE_S = 2


def serve(args: argparse.Namespace) -> int:
    import logging

    import uvicorn

    from wand_core.settings import SettingsError
    from wand_infer.app import (
        create_application,
        default_config_dir,
        is_loopback,
    )
    from wand_infer.settings import load_inference_settings

    logging.basicConfig(
        level=args.log_level.upper(),
        format="%(asctime)s %(levelname)-7s %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )
    config = args.config or default_config_dir()
    try:
        settings = load_inference_settings(config)
        overrides = {}
        if args.model:
            overrides["model"] = args.model
        if args.profile:
            overrides["profile"] = args.profile
        if overrides:
            settings = settings.model_copy(update=overrides)
        if args.camera is not None:
            settings.camera.index = args.camera
        if args.port is not None:
            settings.server.port = args.port
        app, _, _ = create_application(config, settings)
    except (SettingsError, ValueError) as error:
        print(f"Cannot start: {error}", file=sys.stderr)
        return 1
    server = settings.server
    if not is_loopback(server.host):
        print(
            f"WARNING: the server listens on {server.host}, not only on "
            "this computer. Anyone who can reach it can use the application "
            "and see the camera.",
            file=sys.stderr,
        )
    print(f"Open http://{server.host}:{server.port}/ in a browser.")
    uvicorn.run(
        app,
        host=server.host,
        port=server.port,
        timeout_graceful_shutdown=SHUTDOWN_GRACE_S,
        log_level=args.log_level,
    )
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command is None:
        parser.print_help()
        return 0
    name = args.command
    if name == "serve":
        return serve(args)
    if name in ("models", "replay"):
        from wand_infer import commands
        from wand_infer.app import default_config_dir

        config = args.config or default_config_dir()
        if name == "models":
            return commands.models(config)
        return commands.replay(
            args.video,
            config,
            args.model,
            args.profile,
            args.strictness,
            args.json,
        )
    if name == "patterns" and getattr(args, "action", None) == "build":
        return patterns_build(args.training_data, args.config)
    if name == "patterns":
        name = f"patterns {getattr(args, 'action', None) or ''}".strip()
    print(f"wand-infer {name}: not implemented yet", file=sys.stderr)
    return NOT_IMPLEMENTED_STATUS


if __name__ == "__main__":
    raise SystemExit(main())
