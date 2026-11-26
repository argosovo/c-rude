# -*- coding: utf-8 -*-
"""Sprostost hlášek podle kořenů slov a výběr hlášek podle nálady.

Sprostost hlášky = nejvyšší úroveň kořene, který v ní najdeme (0 = žádný).
Nové hlášky se tak zařadí samy, stačí je přidat do `nadavky.SKUPINY`.
"""
import os
import random
import re
import sys
from dataclasses import dataclass
from functools import lru_cache
from typing import Dict, List, Optional, Sequence

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nadavky import OSLAVY, SKUPINY  # noqa: E402
from pribeh import cilova_sprostost  # noqa: E402

# (úroveň, regex, název pro statistiku) – vyhodnocuje se bez ohledu na velikost písmen
KORENY = (
    (4, r"p[íi]č", "píča"), (4, r"p[yý]č", "píča"), (4, r"kokot", "kokot"), (4, r"zmrd", "zmrd"),
    (4, r"čur[áa]k", "čurák"), (4, r"jeb", "jebat"), (4, r"šuk", "šukat"),
    (3, r"kurv", "kurva"), (3, r"kurev", "kurva"), (3, r"hajzl", "hajzl"),
    (3, r"zasran", "srát"), (3, r"posra", "srát"), (3, r"nasra", "srát"),
    (3, r"sračk", "srát"), (3, r"\bsral", "srát"), (3, r"\bsr[aá]t\b", "srát"),
    (2, r"prdel", "prdel"), (2, r"hovn", "hovno"), (2, r"hovad", "hovado"),
    (2, r"\bvole\b", "vůl"), (2, r"\bvůl\b", "vůl"), (2, r"kráv[ao]\b", "kráva"),
    (2, r"debil", "debil"), (2, r"poser", "poser"),
    (1, r"sakra", "sakra"), (1, r"ksakru", "sakra"), (1, r"kruci", "krucinál"),
    (1, r"himl", "himl"), (1, r"hergot", "hergot"), (1, r"\bháj", "do háje"),
    (1, r"safra", "safra"), (1, r"zatracen", "zatraceně"), (1, r"ježiš", "ježiš"),
    (1, r"prčic", "do prčic"), (1, r"blb", "blbost"), (1, r"pitom", "pitomost"),
    (1, r"idiot", "idiot"),
)
_KORENY = tuple((uroven, re.compile(vzor, re.IGNORECASE), nazev) for uroven, vzor, nazev in KORENY)

# Skupiny, které se přednostně berou od 5. chyby v sérii
REZIGNACE = ("kdyz-uz-to-nejde", "vypovedi", "hyperbola-zkazy")
REZIGNACE_OD = 5

# Vlastní hlášky uživatele dostávají přednost: zhruba každá třetí, když nějaká sedí.
VLASTNI_SANCE = 1 / 3
# Hláška zvoleného hlasu (nářečí, postava): zhruba ve dvou třetinách zbylých výběrů.
HLAS_SANCE = 2 / 3

# Kolik hlášek se pošle najednou (1–3), stejně jako dřív
POCET = (1, 1, 1, 2, 2, 3)


@dataclass(frozen=True)
class Hlaska:
    text: str
    sprostost: int
    humor: int
    skupina: str


def sprostost_textu(text: str) -> int:
    return max((uroven for uroven, vzor, _ in _KORENY if vzor.search(text)), default=0)


def spocitej_nadavky(text: str) -> Dict[str, int]:
    """Počet výskytů nadávek v textu podle názvu kořene (jen nenulové)."""
    pocty: Dict[str, int] = {}
    for _, vzor, nazev in _KORENY:
        n = len(vzor.findall(text))
        if n:
            pocty[nazev] = pocty.get(nazev, 0) + n
    return pocty


def _ze_skupin(skupiny: dict) -> tuple:
    videne = set()
    vysledek = []
    for skupina, (humor, texty) in skupiny.items():
        for text in texty:
            if text in videne:
                continue
            videne.add(text)
            vysledek.append(Hlaska(text, sprostost_textu(text), humor, skupina))
    return tuple(vysledek)


@lru_cache(maxsize=1)
def _vsechny() -> tuple:
    return _ze_skupin(SKUPINY)


@lru_cache(maxsize=1)
def _vsechny_oslavy() -> tuple:
    return _ze_skupin(OSLAVY)


def vsechny_hlasky() -> List[Hlaska]:
    return list(_vsechny())


def okno(sprostost: int, humor: int) -> List[Hlaska]:
    """Hlášky se sprostostí N−2 až N a humorem nanejvýš nastaveným."""
    dolni = max(0, sprostost - 2)
    return [h for h in _vsechny() if dolni <= h.sprostost <= sprostost and h.humor <= humor]


def _losuj(pool: list, rng) -> List[str]:
    if not pool:
        return []
    pocet = min(rng.choice(POCET), len(pool))
    return [h.text for h in rng.sample(pool, pocet)]


def vyber_hlasky(sprostost: int, humor: int, rng: Optional[random.Random] = None) -> List[str]:
    if sprostost <= 0:
        return []
    return _losuj(okno(sprostost, humor), rng or random)


def _vlastni(vlastni: Sequence[str], strop: int, rng) -> Optional[str]:
    """Jedna vlastní hláška do stropu sprostosti (se šancí VLASTNI_SANCE), jinak None."""
    kandidati = [t for t in vlastni if sprostost_textu(t) <= strop]
    if kandidati and rng.random() < VLASTNI_SANCE:
        return rng.choice(kandidati)
    return None


def _z_hlasu(hlas: Sequence[str], dolni: int, horni: int, rng) -> Optional[str]:
    """Hláška hlasu (šance HLAS_SANCE) z okna úrovní, jinak do stropu, jinak None."""
    if not hlas or rng.random() >= HLAS_SANCE:
        return None
    v_okne = [t for t in hlas if dolni <= sprostost_textu(t) <= horni]
    kandidati = v_okne or [t for t in hlas if sprostost_textu(t) <= horni]
    return rng.choice(kandidati) if kandidati else None


def vyber_pro_serii(
    sprostost: int, humor: int, delka: int, rng: Optional[random.Random] = None,
    vlastni: Sequence[str] = (), hlas: Sequence[str] = (),
) -> List[str]:
    """Hlášky pro N. chybu v sérii: úroveň c−1…c (c roste se sérií), od 5. chyby rezignace.

    Vlastní hlášky omezuje jen strop c (ne spodek okna).
    """
    if sprostost <= 0:
        return []
    rng = rng or random
    c = cilova_sprostost(sprostost, delka)
    moje = _vlastni(vlastni, c, rng) or _z_hlasu(hlas, max(0, c - 1), c, rng)
    if moje:
        return [moje]
    pool = [h for h in _vsechny() if max(0, c - 1) <= h.sprostost <= c and h.humor <= humor]
    if delka >= REZIGNACE_OD:
        rezignace = [h for h in pool if h.skupina in REZIGNACE]
        if rezignace:
            pool = rezignace
    return _losuj(pool or okno(sprostost, humor), rng)


def okno_oslav(sprostost: int, humor: int) -> List[Hlaska]:
    dolni = max(0, sprostost - 2)
    return [h for h in _vsechny_oslavy() if dolni <= h.sprostost <= sprostost and h.humor <= humor]


def vyber_oslavu(
    sprostost: int, humor: int, rng: Optional[random.Random] = None, vlastni: Sequence[str] = (),
    hlas: Sequence[str] = (),
) -> Optional[str]:
    """Oslava v okně N−2…N. Vlastní oslavy omezuje jen strop (i S = 0 pro oslavu bez nadávky)."""
    rng = rng or random
    moje = _vlastni(vlastni, max(sprostost, 0), rng)
    if moje:
        return moje
    if sprostost <= 0:
        return None
    z_hlasu = _z_hlasu(hlas, max(0, sprostost - 2), sprostost, rng)
    if z_hlasu:
        return z_hlasu
    pool = okno_oslav(sprostost, humor)
    return rng.choice(pool).text if pool else None
