# -*- coding: utf-8 -*-
"""Hlasy c-rude: nářečí a postavy v textových souborech hlasy/<id>.txt.

  nazev: Ostrava
  popis: po ostravsku – kaj, šak, fajne, synku
  pokyn: Mluv po ostravsku: … Nadávky jen v mezích nálady.
  poradi: 1
  ---
  Pyčo, to sem zas pokazil.          ← nadávka
  oslava: Fajne, šak to jede!        ← oslava

Hlášky mají stejná pravidla jako vlastní hlášky (vlastni.py). Soubor bez `---`,
názvu nebo pokynu se přeskočí. Nový hlas = nový soubor + jeho popisek
v userConfig.hlas.options (plugin.json), test manifestu to pohlídá.
"""
import os
import re
import sys
from dataclasses import dataclass
from functools import lru_cache
from typing import Dict, Optional

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vlastni import _rozeber  # noqa: E402

ZADNY = "zadny"
NAHODNY = "nahodny"
SLOZKA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "hlasy")


@dataclass(frozen=True)
class Hlas:
    id: str
    nazev: str
    popis: str
    pokyn: str
    poradi: int
    hlasky: tuple
    oslavy: tuple


def _nacti_soubor(cesta: str, id_: str) -> Optional[Hlas]:
    try:
        with open(cesta, encoding="utf-8-sig", errors="replace") as f:  # i s BOM z Poznámkového bloku
            radky = f.read().splitlines()
    except OSError:
        return None
    if "---" not in [r.strip() for r in radky]:
        return None
    hranice = [r.strip() for r in radky].index("---")
    hlavicka = {}
    for radek in radky[:hranice]:
        if ":" in radek:
            klic, hodnota = radek.split(":", 1)
            hlavicka[klic.strip().lower()] = hodnota.strip()
    if not hlavicka.get("nazev") or not hlavicka.get("pokyn"):
        return None
    try:
        poradi = int(hlavicka.get("poradi", "999"))
    except ValueError:
        poradi = 999
    hlasky, oslavy = [], []
    for radek in radky[hranice + 1:]:
        polozka = _rozeber(radek)
        if polozka:
            (oslavy if polozka[0] else hlasky).append(polozka[1])
    return Hlas(id_, hlavicka["nazev"], hlavicka.get("popis", ""), hlavicka["pokyn"], poradi,
                tuple(hlasky), tuple(oslavy))


def _nacti(slozka: str) -> Dict[str, Hlas]:
    try:
        jmena = sorted(os.listdir(slozka))
    except OSError:
        return {}
    hlasy = []
    for jmeno in jmena:
        if not jmeno.endswith(".txt") or not re.fullmatch(r"[a-z0-9-]+", jmeno[:-4]):
            continue  # id = název souboru bez diakritiky, velkých písmen a mezer
        hlas = _nacti_soubor(os.path.join(slozka, jmeno), jmeno[:-4])
        if hlas and hlas.id not in (ZADNY, NAHODNY):
            hlasy.append(hlas)
    hlasy.sort(key=lambda h: (h.poradi, h.id))
    return {h.id: h for h in hlasy}


@lru_cache(maxsize=1)
def _vychozi() -> Dict[str, Hlas]:
    return _nacti(SLOZKA)


def nacti_hlasy(slozka: Optional[str] = None) -> Dict[str, Hlas]:
    return dict(_vychozi()) if slozka is None else _nacti(slozka)


def hlas_podle_id(id_: str) -> Optional[Hlas]:
    return _vychozi().get(id_)


def popisky_hlasu(slozka: Optional[str] = None) -> Dict[str, str]:
    popisky = {ZADNY: "zadny – normální čeština", NAHODNY: "nahodny – každá session jiný hlas"}
    for id_, hlas in nacti_hlasy(slozka).items():
        popisky[id_] = f"{id_} – {hlas.popis}" if hlas.popis else id_
    return popisky
