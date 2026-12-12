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


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command is None:
        parser.print_help()
        return 0
    name = args.command
    if name == "patterns" and getattr(args, "action", None) == "build":
        return patterns_build(args.training_data, args.config)
    if name == "patterns":
        name = f"patterns {getattr(args, 'action', None) or ''}".strip()
    print(f"wand-infer {name}: not implemented yet", file=sys.stderr)
    return NOT_IMPLEMENTED_STATUS


if __name__ == "__main__":
    raise SystemExit(main())
