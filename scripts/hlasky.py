#!/usr/bin/env python3
"""Vlastní hlášky c-rude (pro skill /c-rude:hlasky).

Použití:
  hlasky.py --data DIR --projekt DIR --globalni "k=v;…"              výpis
  hlasky.py --data DIR … pridej [oslava] TEXT…                       přidání
  hlasky.py --data DIR … smaz ČÍSLO                                  smazání
"""
import argparse
import os
import sys
from typing import List

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from konfigurace import nacti_projekt, spocitej  # noqa: E402
from nalada import _dosazene, _globalni  # noqa: E402
from slovnik import sprostost_textu  # noqa: E402
from vlastni import SOUBOR, pridej, seznam, smaz  # noqa: E402


def _chyba(zprava: str, kod: int) -> int:
    print(zprava, file=sys.stderr)
    return kod


def main(argv: List[str]) -> int:
    parser = argparse.ArgumentParser(description="Vlastní hlášky c-rude.")
    parser.add_argument("--data")
    parser.add_argument("--projekt")
    parser.add_argument("--globalni")
    parser.add_argument("argumenty", nargs="*")
    args = parser.parse_args(argv)

    data = _dosazene(args.data)
    projekt = _dosazene(args.projekt) or os.getcwd()
    akce, *zbytek = args.argumenty or [""]

    if not akce:
        polozky = seznam(data)
        if not polozky:
            print("Zatím žádné vlastní hlášky.")
        else:
            n, _ = spocitej(_globalni(args.globalni), nacti_projekt(data, projekt))
            for cislo, je_oslava, text in polozky:
                lvl = sprostost_textu(text)
                nepouzije = lvl > n.sprostost or (not je_oslava and n.sprostost == 0)
                print(
                    f"{cislo}. {text}  (sprostost {lvl}{', oslava' if je_oslava else ''})"
                    + (" – v aktuální náladě se nepoužije" if nepouzije else "")
                )
        print(f"\nSoubor: {os.path.join(data, SOUBOR) if data else SOUBOR + ' v datech pluginu'}")
        return 0

    if akce not in ("pridej", "smaz"):
        return _chyba(f"Nerozumím: {akce}. Použití: pridej [oslava] TEXT | smaz ČÍSLO", 2)
    if not data:
        return _chyba("Nemám kam uložit hlášky (chybí data pluginu).", 1)

    try:
        if akce == "pridej":
            oslava = bool(zbytek) and zbytek[0] == "oslava"
            text = " ".join(zbytek[1:] if oslava else zbytek).strip()
            if len(text) >= 2 and text[0] == text[-1] and text[0] in "\"'„“":
                text = text[1:-1]  # okolní uvozovky navíc
            elif len(text) >= 2 and text[0] == "„" and text[-1] == "“":
                text = text[1:-1]
            pridej(data, text, oslava=oslava)
            print(f"Přidáno{' (oslava)' if oslava else ''}: {text.strip()}")
        else:
            if len(zbytek) != 1 or not zbytek[0].isdecimal():
                return _chyba("Použití: smaz ČÍSLO (číslo z výpisu).", 2)
            print(f"Smazáno: {smaz(data, int(zbytek[0]))}")
    except ValueError as e:
        return _chyba(str(e), 2)
    except OSError as e:
        return _chyba(f"Nejde zapsat soubor s hláškami: {e}", 1)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
