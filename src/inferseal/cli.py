"""InferSeal command-line entry point."""

from __future__ import annotations

import argparse
from collections.abc import Sequence

from inferseal import __version__


def build_parser() -> argparse.ArgumentParser:
    """Build the honest Phase 1 CLI surface (help and version only)."""
    parser = argparse.ArgumentParser(
        prog="inferseal",
        description="Framework-independent verification for deployed ML inference endpoints.",
        epilog=(
            "The command surface is being introduced incrementally. "
            "Run 'inferseal --version' to inspect the installed package version."
        ),
    )
    parser.add_argument(
        "--version", action="version", version=f"%(prog)s {__version__}"
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run the CLI and return a process exit code."""
    parser = build_parser()
    if argv is None:
        parser.parse_args()
        parser.print_help()
        return 0
    if len(argv) == 0:
        parser.print_help()
        return 0
    parser.parse_args(list(argv))
    parser.print_help()
    return 0
