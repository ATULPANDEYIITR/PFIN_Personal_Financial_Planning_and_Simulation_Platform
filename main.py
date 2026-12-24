"""Backward-compatible entry point for the PFIN command-line application."""

from pfin.cli import main


if __name__ == "__main__":
    raise SystemExit(main())
