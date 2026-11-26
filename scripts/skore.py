#!/usr/bin/env python3
"""Osobní statistika nadávek c-rude (pro skill /c-rude:skore).

Použití:
  skore.py --data DIR              vypíše dnes / týden / celkem
  skore.py --data DIR smaz --ano   smaže celou statistiku (bez --ano jen poradí)
"""
import argparse
import os
import sys
from datetime import datetime
from typing import List

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from statistika import nacti_udalosti, skore, smaz  # noqa: E402


def main(argv: List[str]) -> int:
    parser = argparse.ArgumentParser(description="Osobní statistika nadávek c-rude.")
    parser.add_argument("--data")
    parser.add_argument("--ano", action="store_true")
    parser.add_argument("akce", nargs="?", choices=["smaz"])
    args = parser.parse_args(argv)

    data = args.data if args.data and not args.data.startswith("${") else None

    if args.akce == "smaz":
        if not args.ano:
            print("Smazání celé statistiky potvrď: smaz --ano", file=sys.stderr)
            return 2
        if not data:
            print("Nevím, kde statistika leží (chybí data pluginu).", file=sys.stderr)
            return 1
        smaz(data)
        print("Statistika smazána.")
        return 0

    print(skore(nacti_udalosti(data), datetime.now()))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
