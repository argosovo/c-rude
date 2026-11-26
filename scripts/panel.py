#!/usr/bin/env python3
"""JSON API pro panel /nadavky (mod v hooks/register.tsx).

Panel v TypeScriptu nezná nálady, popisky ani pravidla vrstev – všechno bere odsud,
aby logika zůstala na jednom místě.

  panel.py stav --globalni "k=v;…" [--data D] [--projekt P]
  panel.py uloz-projekt --data D [--projekt P] JSON    (nahradí vrstvu projektu, {} = smazat)
  panel.py ukazka SPROSTOST HUMOR

Výstup je vždy JSON na stdout. Chyba → {"chyba": "…"} a exit 1 (prostředí) nebo 2 (vstup).
"""
import argparse
import json
import os
import sys
from dataclasses import asdict
from typing import List, Optional

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from konfigurace import (  # noqa: E402
    KLICE,
    KONVERZACE,
    MAXIMA,
    PODLE_NALADY,
    POPISKY,
    PROFILY,
    REAKCE,
    nacti_projekt,
    normalizuj_hodnotu,
    smaz_projekt,
    spocitej,
    spocitej_hlas,
    spocitej_reakci,
    uloz_projekt,
)
from nalada import _dosazene, _globalni  # noqa: E402


class ChybaVstupu(Exception):
    pass


class ChybaProstredi(Exception):
    pass


def _cil(globalni: dict, projekt: dict) -> dict:
    n, zdroje = spocitej(globalni, projekt)
    reakce, zdroj_reakce = spocitej_reakci(globalni, projekt)
    hlas, zdroj_hlasu = spocitej_hlas(globalni, projekt)
    return {
        "nalada": asdict(n), "zdroje": zdroje, "reakce": reakce, "zdroj_reakce": zdroj_reakce,
        "hlas": hlas, "zdroj_hlasu": zdroj_hlasu,
    }


def stav(globalni_text: Optional[str], data: Optional[str], projekt: str) -> dict:
    globalni = _globalni(globalni_text)
    vrstva = nacti_projekt(data, projekt)
    return {
        "projekt": _cil(globalni, vrstva),
        "vsude": _cil(globalni, {}),
        "vrstva_projektu": vrstva,
        "ma_projekt": bool(vrstva),
        "ma_data": bool(data),
        "profily": {
            nazev: {"sprostost": p.sprostost, "ironie": p.ironie, "humor": p.humor, "konverzace": p.konverzace}
            for nazev, p in PROFILY.items()
        },
        "popisky": POPISKY,
        "podle_nalady": PODLE_NALADY,
        "maxima": MAXIMA,
        "konverzace": list(KONVERZACE),
        "reakce_moznosti": list(REAKCE),
        "hlas_moznosti": list(POPISKY["hlas"]),
    }


def uloz(data: Optional[str], projekt: str, text: str) -> None:
    if not data:
        raise ChybaProstredi("Nemám kam uložit nastavení (chybí data pluginu).")
    try:
        vrstva = json.loads(text)
    except ValueError:
        raise ChybaVstupu("Nastavení projektu není platný JSON.")
    if not isinstance(vrstva, dict):
        raise ChybaVstupu("Nastavení projektu musí být objekt.")
    for klic, hodnota in vrstva.items():
        if klic not in KLICE or normalizuj_hodnotu(klic, str(hodnota)) is None:
            raise ChybaVstupu(f"Neplatné nastavení: {klic}={hodnota}")
    smaz_projekt(data, projekt)
    if vrstva:
        uloz_projekt(data, projekt, {k: str(v) for k, v in vrstva.items()})


def ukazka(sprostost: int, humor: int) -> Optional[str]:
    if sprostost <= 0:
        return None
    from slovnik import vyber_hlasky

    return " ".join(vyber_hlasky(sprostost, humor)) or None


def main(argv: List[str]) -> int:
    parser = argparse.ArgumentParser(description="JSON API pro panel /nadavky.")
    sub = parser.add_subparsers(dest="prikaz", required=True)
    p_stav = sub.add_parser("stav")
    p_stav.add_argument("--globalni")
    p_stav.add_argument("--data")
    p_stav.add_argument("--projekt")
    p_uloz = sub.add_parser("uloz-projekt")
    p_uloz.add_argument("--data")
    p_uloz.add_argument("--projekt")
    p_uloz.add_argument("--globalni")
    p_uloz.add_argument("vrstva")
    p_ukazka = sub.add_parser("ukazka")
    p_ukazka.add_argument("sprostost", type=int)
    p_ukazka.add_argument("humor", type=int)

    try:
        args = parser.parse_args(argv)
    except SystemExit:
        print(json.dumps({"chyba": "Neplatné argumenty."}, ensure_ascii=False))
        return 2

    try:
        if args.prikaz == "ukazka":
            vysledek = {"text": ukazka(args.sprostost, args.humor)}
        else:
            data = _dosazene(args.data)
            projekt = _dosazene(args.projekt) or os.getcwd()
            if args.prikaz == "uloz-projekt":
                uloz(data, projekt, args.vrstva)
            vysledek = stav(args.globalni, data, projekt)
    except ChybaVstupu as e:
        print(json.dumps({"chyba": str(e)}, ensure_ascii=False))
        return 2
    except ChybaProstredi as e:
        print(json.dumps({"chyba": str(e)}, ensure_ascii=False))
        return 1
    except Exception as e:  # nikdy traceback, panel ukáže text
        print(json.dumps({"chyba": f"{type(e).__name__}: {e}"}, ensure_ascii=False))
        return 1
    print(json.dumps(vysledek, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
