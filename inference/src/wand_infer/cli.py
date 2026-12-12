"""Command line of the inference application (`wand-infer`)."""

import argparse
import sys
from collections.abc import Sequence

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
            actions.add_parser(
                "build",
                help="build the spell patterns from the training data",
                description="Build the spell patterns from the training data.",
            )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command is None:
        parser.print_help()
        return 0
    name = args.command
    if name == "patterns":
        name = f"patterns {getattr(args, 'action', None) or ''}".strip()
    print(f"wand-infer {name}: not implemented yet", file=sys.stderr)
    return NOT_IMPLEMENTED_STATUS


if __name__ == "__main__":
    raise SystemExit(main())
