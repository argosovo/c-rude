# -*- coding: utf-8 -*-
"""Nálady pluginu c-rude: profily, vrstvy nastavení a úložiště v datech pluginu.

Vrstvy (co přebije co): výchozí `klasika` → nastavení pluginu (`/plugin configure`)
→ nastavení projektu (`/c-rude:nalada`). Nálada na vrstvě přepíše všechny osy
z nižších vrstev, osa přepíše jen sebe.

Úložiště (`CLAUDE_PLUGIN_DATA`, nikdy repo projektu):
  projekty.json        {"<realpath projektu>": {"nalada": "...", "<osa>": "..."}}
  sessions/<id>.json   {"nalada": naposledy oznámená nálada, "serie": série chyb}
"""
import json
import os
import re
import tempfile
import time
import unicodedata
from dataclasses import asdict, dataclass, fields
from typing import Mapping, Optional


@dataclass(frozen=True)
class Nalada:
    nazev: str
    sprostost: int  # 0–4
    ironie: int  # 0–3
    humor: int  # 0–3
    konverzace: str  # vypnuto | bez-nadavek | naplno

    @property
    def vypnuta(self) -> bool:
        return self.sprostost == 0 and self.ironie == 0 and self.humor == 0


PROFILY = {
    "vypnuto": Nalada("vypnuto", 0, 0, 0, "vypnuto"),
    "slusny": Nalada("slusny", 1, 1, 1, "vypnuto"),
    "klasika": Nalada("klasika", 4, 0, 3, "vypnuto"),
    "kamarad": Nalada("kamarad", 2, 2, 2, "bez-nadavek"),
    "hospoda": Nalada("hospoda", 3, 2, 3, "naplno"),
    "dlazdic": Nalada("dlazdic", 4, 3, 3, "naplno"),
}
VYCHOZI = "klasika"

OSY = ("sprostost", "ironie", "humor", "konverzace")
KLICE = ("nalada",) + OSY
MAXIMA = {"sprostost": 4, "ironie": 3, "humor": 3}
KONVERZACE = ("vypnuto", "bez-nadavek", "naplno")

ZDROJ_VYCHOZI = "výchozí"
ZDROJ_PLUGIN = "nastavení pluginu"
ZDROJ_PROJEKT = "projekt"

SOUBOR_PROJEKTU = "projekty.json"
SLOZKA_SESSIONS = "sessions"


def normalizuj_nazev(text: str) -> str:
    """Malá písmena, bez diakritiky, mezery → pomlčky."""
    bez_diakritiky = "".join(
        c for c in unicodedata.normalize("NFKD", str(text)) if not unicodedata.combining(c)
    )
    return re.sub(r"\s+", "-", bez_diakritiky.strip().lower())


def normalizuj_hodnotu(klic: str, hodnota: str) -> Optional[str]:
    """Platná normalizovaná hodnota pro daný klíč, jinak None."""
    if not isinstance(hodnota, str):
        return None
    h = normalizuj_nazev(hodnota)
    if klic == "nalada":
        return h if h in PROFILY else None
    if klic == "konverzace":
        return h if h in KONVERZACE else None
    if klic in MAXIMA:
        if h.isdigit() and 0 <= int(h) <= MAXIMA[klic]:
            return str(int(h))
        return None
    return None


def globalni_z_env(env: Mapping[str, str]) -> dict:
    """Nastavení pluginu z proměnných CLAUDE_PLUGIN_OPTION_<KLIC>."""
    vysledek = {}
    for klic in KLICE:
        hodnota = env.get(f"CLAUDE_PLUGIN_OPTION_{klic.upper()}")
        if hodnota is not None:
            vysledek[klic] = hodnota
    return vysledek


def spocitej(globalni: dict, projekt: dict) -> tuple:
    """Platná nálada a odkud se vzala která osa (osa → výchozí / nastavení pluginu / projekt)."""
    hodnoty = asdict(PROFILY[VYCHOZI])
    zdroje = {osa: ZDROJ_VYCHOZI for osa in OSY}
    for vrstva, jmeno in ((globalni, ZDROJ_PLUGIN), (projekt, ZDROJ_PROJEKT)):
        vrstva = vrstva or {}
        nalada = normalizuj_hodnotu("nalada", vrstva.get("nalada"))
        if nalada:
            hodnoty = asdict(PROFILY[nalada])
            zdroje = {osa: jmeno for osa in OSY}
        for osa in OSY:
            h = normalizuj_hodnotu(osa, vrstva.get(osa))
            if h is not None:
                hodnoty[osa] = h if osa == "konverzace" else int(h)
                zdroje[osa] = jmeno
    return Nalada(**hodnoty), zdroje


# --- úložiště -------------------------------------------------------------


def _klic_projektu(projekt: str) -> str:
    return os.path.realpath(projekt)


def _nacti_json(cesta: str):
    try:
        with open(cesta, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def _zapis_json(cesta: str, data) -> None:
    """Atomický zápis: dočasný soubor ve stejné složce + os.replace."""
    slozka = os.path.dirname(cesta)
    os.makedirs(slozka, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=slozka, prefix=".tmp-", suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
        os.replace(tmp, cesta)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def _vycisti_vrstvu(vrstva) -> dict:
    if not isinstance(vrstva, dict):
        return {}
    vysledek = {}
    for klic in KLICE:
        h = normalizuj_hodnotu(klic, vrstva.get(klic))
        if h is not None:
            vysledek[klic] = h
    return vysledek


def _vsechny_projekty(data_dir: str) -> dict:
    data = _nacti_json(os.path.join(data_dir, SOUBOR_PROJEKTU))
    return data if isinstance(data, dict) else {}


def nacti_projekt(data_dir: Optional[str], projekt: str) -> dict:
    if not data_dir or not projekt:
        return {}
    return _vycisti_vrstvu(_vsechny_projekty(data_dir).get(_klic_projektu(projekt)))


def uloz_projekt(data_dir: str, projekt: str, zmeny: dict) -> dict:
    """Uloží změny nastavení projektu a vrátí jeho nový stav.

    Nálada v `zmeny` smaže dřívější osy projektu. Neplatná hodnota → ValueError.
    """
    normalizovane = {}
    for klic, hodnota in zmeny.items():
        h = normalizuj_hodnotu(klic, hodnota)
        if h is None:
            raise ValueError(f"Neplatná hodnota {klic}={hodnota!r}")
        normalizovane[klic] = h
    vse = _vsechny_projekty(data_dir)
    klic = _klic_projektu(projekt)
    stav = {} if "nalada" in normalizovane else _vycisti_vrstvu(vse.get(klic))
    stav.update(normalizovane)
    vse[klic] = stav
    _zapis_json(os.path.join(data_dir, SOUBOR_PROJEKTU), vse)
    return stav


def smaz_projekt(data_dir: str, projekt: str) -> None:
    vse = _vsechny_projekty(data_dir)
    if vse.pop(_klic_projektu(projekt), None) is not None:
        _zapis_json(os.path.join(data_dir, SOUBOR_PROJEKTU), vse)


def _soubor_session(data_dir: str, session_id: str) -> str:
    bezpecne = re.sub(r"[^A-Za-z0-9_-]", "_", str(session_id))
    return os.path.join(data_dir, SLOZKA_SESSIONS, f"{bezpecne}.json")


def nacti_stav_session(data_dir: Optional[str], session_id: str) -> dict:
    """Stav session: {"nalada": dict|None, "serie": dict|None, "stop": dict|None}.

    Starý formát (plochý slovník s náladou) se přečte jako {"nalada": …}.
    """
    stav = {"nalada": None, "serie": None, "stop": None}
    if not data_dir or not session_id:
        return stav
    data = _nacti_json(_soubor_session(data_dir, session_id))
    if not isinstance(data, dict):
        return stav
    if "sprostost" in data:  # starý plochý formát
        stav["nalada"] = data
        return stav
    for klic in stav:
        if isinstance(data.get(klic), dict):
            stav[klic] = data[klic]
    return stav


def uloz_stav_session(data_dir: Optional[str], session_id: str, stav: dict) -> None:
    """Uloží stav session. Bez dat nebo při chybě zápisu neudělá nic."""
    if not data_dir or not session_id:
        return
    try:
        _zapis_json(_soubor_session(data_dir, session_id), stav)
    except OSError:
        pass


def nacti_oznamenou(data_dir: Optional[str], session_id: str) -> Optional[Nalada]:
    data = nacti_stav_session(data_dir, session_id)["nalada"]
    if not isinstance(data, dict):
        return None
    try:
        nalada = Nalada(**{f.name: data[f.name] for f in fields(Nalada)})
    except (KeyError, TypeError):
        return None
    typy_sedi = all(isinstance(getattr(nalada, osa), int) for osa in MAXIMA) and isinstance(
        nalada.konverzace, str
    )
    return nalada if typy_sedi else None


def uloz_oznamenou(data_dir: Optional[str], session_id: str, nalada: Nalada) -> None:
    """Zapamatuje si, co session ví (série v témže souboru zůstane)."""
    if not data_dir or not session_id:
        return
    stav = nacti_stav_session(data_dir, session_id)
    stav["nalada"] = asdict(nalada)
    uloz_stav_session(data_dir, session_id, stav)


def uklid_sessions(data_dir: Optional[str], max_dni: int = 7) -> None:
    if not data_dir:
        return
    slozka = os.path.join(data_dir, SLOZKA_SESSIONS)
    hranice = time.time() - max_dni * 86400
    try:
        jmena = os.listdir(slozka)
    except OSError:
        return
    for jmeno in jmena:
        cesta = os.path.join(slozka, jmeno)
        try:
            if os.path.getmtime(cesta) < hranice:
                os.unlink(cesta)
        except OSError:
            pass
