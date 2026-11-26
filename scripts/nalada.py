#!/usr/bin/env python3
"""Zobrazení a přepnutí nálady c-rude pro aktuální projekt (pro skill /c-rude:nalada).

Použití:
  nalada.py --data DIR --projekt DIR --session ID --globalni "k=v;k=v" [argumenty…]

Argumenty:
  (žádné)            vypíše platnou náladu, odkud se která osa vzala, a seznam nálad
  <nálada>           nastaví náladu pro projekt (vypnuto, slusny, klasika, …)
  osa=hodnota …      doladí osy pro projekt (sprostost=0–4, ironie=0–3, humor=0–3,
                     konverzace=vypnuto|bez-nadavek|naplno)
  zpet               zruší nastavení projektu, platí zase výchozí

Hodnoty přepínačů, které jsou prázdné nebo začínají „${“ (nedosazená proměnná),
se berou jako nezadané. Nastavení projektu se ukládá do dat pluginu, nikdy do repa.
"""
import argparse
import os
import sys
from typing import List, Optional

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from konfigurace import (  # noqa: E402
    KONVERZACE,
    MAXIMA,
    OSY,
    POPISKY,
    PROFILY,
    REAKCE,
    nacti_projekt,
    normalizuj_hodnotu,
    normalizuj_nazev,
    popisek,
    smaz_projekt,
    spocitej,
    nacti_stav_session,
    spocitej_hlas,
    spocitej_reakci,
    uloz_oznamenou,
    uloz_projekt,
    uloz_stav_session,
)
from pravidla import oznameni_zmeny, popis  # noqa: E402

PLATNE = (
    "Platné hodnoty:\n"
    f"  nálada: {', '.join(PROFILY)}\n"
    + "".join(f"  {osa}=0–{maximum}\n" for osa, maximum in MAXIMA.items())
    + f"  konverzace={'|'.join(KONVERZACE)}\n"
    f"  reakce={'|'.join(REAKCE)} (styl reakce na tvoje nadávky)\n"
    f"  hlas={'|'.join(POPISKY['hlas'])} (nářečí nebo postava)\n"
    "  zpet (zruší nastavení projektu)\n"
    "Nálada a osy se nastavují zvlášť: buď `/c-rude:nalada hospoda`, nebo `/c-rude:nalada ironie=3`."
)


def _dosazene(hodnota: Optional[str]) -> Optional[str]:
    if not hodnota or hodnota.startswith("${"):
        return None
    return hodnota


def _globalni(text: Optional[str]) -> dict:
    vysledek = {}
    for kus in (_dosazene(text) or "").split(";"):
        if "=" in kus:
            klic, hodnota = kus.split("=", 1)
            if _dosazene(hodnota.strip()):
                vysledek[klic.strip()] = hodnota.strip()
    return vysledek


def _vypis_stav(globalni: dict, projekt_stav: dict) -> None:
    n, zdroje = spocitej(globalni, projekt_stav)
    reakce, zdroj_reakce = spocitej_reakci(globalni, projekt_stav)
    print(f"Platí: {popis(n)}")
    for osa in OSY:
        print(f"  {osa}: {popisek(osa, getattr(n, osa))} ({zdroje[osa]})")
    print(f"  reakce: {popisek('reakce', reakce)} ({zdroj_reakce})")
    hlas, zdroj_hlasu = spocitej_hlas(globalni, projekt_stav)
    print(f"  hlas: {popisek('hlas', hlas)} ({zdroj_hlasu})")
    print("\nNálady:")
    for nazev, p in PROFILY.items():
        print(
            f"  {nazev:<8} sprostost {p.sprostost}, ironie {p.ironie}, humor {p.humor}, "
            f"konverzace {p.konverzace}"
        )
    print("\nPřepnutí: /c-rude:nalada <nálada> | osa=hodnota … | reakce=styl | hlas=… | zpet")


def _chyba(zprava: str, kod: int) -> int:
    print(f"{zprava}\n\n{PLATNE}", file=sys.stderr)
    return kod


def _zmeny(argumenty: List[str]):
    """Vrátí ("zpet", None), ("nastav", dict), nebo (None, chybová zpráva)."""
    if len(argumenty) == 1 and normalizuj_nazev(argumenty[0]) == "zpet":
        return "zpet", None
    if all("=" in a for a in argumenty):
        zmeny = {}
        for a in argumenty:
            klic, hodnota = (s.strip() for s in a.split("=", 1))
            klic = normalizuj_nazev(klic)
            h = normalizuj_hodnotu(klic, hodnota) if klic in OSY + ("reakce", "hlas") else None
            if h is None:
                return None, f"Neplatné nastavení: {a}"
            zmeny[klic] = h
        return "nastav", zmeny
    if len(argumenty) == 1:
        h = normalizuj_hodnotu("nalada", argumenty[0])
        if h is None:
            return None, f"Neznámá nálada: {argumenty[0]}"
        return "nastav", {"nalada": h}
    return None, f"Nerozumím argumentům: {' '.join(argumenty)}"


def _hlas_pro_oznameni(globalni: dict, projekt_vrstva: dict, data, session):
    """Hlas do oznámení; konkrétní hlas si session zapíše jako oznámený (jako náladu)."""
    from hlasy import NAHODNY, ZADNY, hlas_podle_id

    hodnota, _ = spocitej_hlas(globalni, projekt_vrstva)
    if hodnota in (ZADNY, NAHODNY):
        if hodnota == ZADNY and data and session:
            _zapis_hlas(data, session, "")
        return None  # náhodný hlas vylosuje a oznámí hook při další zprávě
    hlas = hlas_podle_id(hodnota)
    if hlas and data and session:
        _zapis_hlas(data, session, hlas.id)
    return hlas


def _zapis_hlas(data, session, id_: str) -> None:
    stav = nacti_stav_session(data, session)
    stav["hlas"] = {**(stav.get("hlas") or {}), "oznameny": id_}
    uloz_stav_session(data, session, stav)


def main(argv: List[str]) -> int:
    parser = argparse.ArgumentParser(description="Nálada pluginu c-rude pro aktuální projekt.")
    parser.add_argument("--data")
    parser.add_argument("--projekt")
    parser.add_argument("--session")
    parser.add_argument("--globalni")
    parser.add_argument("argumenty", nargs="*")
    args = parser.parse_args(argv)

    data = _dosazene(args.data)
    projekt = _dosazene(args.projekt) or os.getcwd()
    session = _dosazene(args.session)
    globalni = _globalni(args.globalni)

    if not args.argumenty:
        _vypis_stav(globalni, nacti_projekt(data, projekt))
        return 0

    akce, zmeny = _zmeny(args.argumenty)
    if akce is None:
        return _chyba(zmeny, 2)
    if not data:
        return _chyba("Nemám kam uložit nastavení (chybí data pluginu).", 1)

    if akce == "zpet":
        smaz_projekt(data, projekt)
        print(f"Hotovo: nastavení projektu {os.path.realpath(projekt)} zrušeno, platí výchozí.")
    else:
        uloz_projekt(data, projekt, zmeny)
        print(f"Hotovo: nastavení projektu {os.path.realpath(projekt)} uloženo.")

    projekt_vrstva = nacti_projekt(data, projekt)
    n, _ = spocitej(globalni, projekt_vrstva)
    uloz_oznamenou(data, session, n)
    hlas = _hlas_pro_oznameni(globalni, projekt_vrstva, data, session)
    print(f"Platí: {popis(n)}\n")
    print(oznameni_zmeny(n, hlas))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
