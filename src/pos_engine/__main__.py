from __future__ import annotations

import argparse

from .catalog import ProductCatalog
from .commands import run_command_file
from .engine import PosEngine


def main() -> None:
    parser = argparse.ArgumentParser(description="AI-080 Supermarket POS Engine")
    parser.add_argument("product_master", help="CSV product master")
    parser.add_argument("commands", help="JSON-lines command file")
    args = parser.parse_args()
    engine = PosEngine(ProductCatalog.from_csv(args.product_master))
    print("\n\n".join(run_command_file(engine, args.commands)))


if __name__ == "__main__":
    main()
