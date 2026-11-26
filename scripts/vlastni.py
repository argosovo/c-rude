# -*- coding: utf-8 -*-
"""Vlastní hlášky uživatele: textový soubor v datech pluginu.

  ${CLAUDE_PLUGIN_DATA}/vlastni-hlasky.txt
  # komentář
  Kurva, zase ten Docker.          ← nadávka
  oslava: Ha! Docker poražen.      ← oslava

Soubor jde upravovat ručně i příkazem /c-rude:hlasky. Přežije aktualizace pluginu
a nikdy není v repu. Špatné řádky (prázdné, delší než 200 znaků, binární smetí)
se ignorují.
"""
import os
import tempfile
from typing import List, Optional, Tuple

SOUBOR = "vlastni-hlasky.txt"
MAX_DELKA = 200
PREFIX_OSLAVA = "oslava:"
HLAVICKA = "# Vlastní hlášky c-rude – co řádek, to hláška. Oslavy začínají „oslava:“.\n"


def _cesta(data_dir: str) -> str:
    return os.path.join(data_dir, SOUBOR)


def _radky(data_dir: Optional[str]) -> List[str]:
    if not data_dir:
        return []
    try:
        with open(_cesta(data_dir), encoding="utf-8", errors="replace") as f:
            return f.read().splitlines()
    except OSError:
        return []


def _rozeber(radek: str) -> Optional[Tuple[bool, str]]:
    """(je_oslava, text), nebo None pro komentář, prázdný či špatný řádek."""
    text = radek.strip()
    if not text or text.startswith("#") or len(text) > MAX_DELKA:
        return None
    if "�" in text or any(ord(c) < 32 and c != "\t" for c in text):
        return None
    if text.lower().startswith(PREFIX_OSLAVA):
        text = text[len(PREFIX_OSLAVA):].strip()
        return (True, text) if text else None
    return False, text


def seznam(data_dir: Optional[str]) -> List[Tuple[int, bool, str]]:
    polozky = [p for p in (_rozeber(r) for r in _radky(data_dir)) if p]
    return [(i, je_oslava, text) for i, (je_oslava, text) in enumerate(polozky, start=1)]


def nacti(data_dir: Optional[str]) -> Tuple[List[str], List[str]]:
    polozky = seznam(data_dir)
    return [t for _, o, t in polozky if not o], [t for _, o, t in polozky if o]


def _zapis(data_dir: str, radky: List[str]) -> None:
    os.makedirs(data_dir, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=data_dir, prefix=".tmp-", suffix=".txt")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write("".join(r + "\n" for r in radky))
        os.replace(tmp, _cesta(data_dir))
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def pridej(data_dir: str, text: str, oslava: bool = False) -> None:
    text = text.strip()
    if not text or "\n" in text or "\r" in text:
        raise ValueError("Hláška musí být jeden neprázdný řádek.")
    if len(text) > MAX_DELKA:
        raise ValueError(f"Hláška je delší než {MAX_DELKA} znaků.")
    radky = _radky(data_dir) or [HLAVICKA.rstrip("\n")]
    radky.append(f"{PREFIX_OSLAVA} {text}" if oslava else text)
    _zapis(data_dir, radky)


def smaz(data_dir: str, cislo: int) -> str:
    """Smaže hlášku s daným číslem (jako ve výpisu). Komentáře a ostatní řádky zůstanou."""
    radky = _radky(data_dir)
    poradi = 0
    for i, radek in enumerate(radky):
        polozka = _rozeber(radek)
        if polozka:
            poradi += 1
            if poradi == cislo:
                del radky[i]
                _zapis(data_dir, radky)
                return polozka[1]
    raise ValueError(f"Hláška číslo {cislo} neexistuje.")
