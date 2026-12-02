"""Portable launcher for the command-file POS engine."""

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from pos_engine.__main__ import main


if __name__ == "__main__":
    main()
