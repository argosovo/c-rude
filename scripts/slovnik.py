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
from typing import List, Optional

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nadavky import SKUPINY  # noqa: E402

# (úroveň, regex) – vyhodnocuje se bez ohledu na velikost písmen
KORENY = (
    (4, r"p[íi]č"), (4, r"kokot"), (4, r"zmrd"), (4, r"čur[áa]k"), (4, r"jeb"), (4, r"šuk"),
    (3, r"kurv"), (3, r"kurev"), (3, r"hajzl"), (3, r"zasran"), (3, r"posra"), (3, r"nasra"),
    (3, r"sračk"), (3, r"\bsral"), (3, r"\bsr[aá]t\b"),
    (2, r"prdel"), (2, r"hovn"), (2, r"hovad"), (2, r"\bvole\b"), (2, r"\bvůl\b"),
    (2, r"kráv[ao]\b"), (2, r"debil"), (2, r"poser"),
    (1, r"sakra"), (1, r"kruci"), (1, r"himl"), (1, r"hergot"), (1, r"\bháj"), (1, r"ksakru"),
    (1, r"safra"), (1, r"zatracen"), (1, r"ježiš"), (1, r"prčic"), (1, r"blb"), (1, r"pitom"),
    (1, r"idiot"),
)
_KORENY = tuple((uroven, re.compile(vzor, re.IGNORECASE)) for uroven, vzor in KORENY)

# Kolik hlášek se pošle najednou (1–3), stejně jako dřív
POCET = (1, 1, 1, 2, 2, 3)


@dataclass(frozen=True)
class Hlaska:
    text: str
    sprostost: int
    humor: int
    skupina: str


def sprostost_textu(text: str) -> int:
    return max((uroven for uroven, vzor in _KORENY if vzor.search(text)), default=0)


@lru_cache(maxsize=1)
def _vsechny() -> tuple:
    videne = set()
    vysledek = []
    for skupina, (humor, texty) in SKUPINY.items():
        for text in texty:
            if text in videne:
                continue
            videne.add(text)
            vysledek.append(Hlaska(text, sprostost_textu(text), humor, skupina))
    return tuple(vysledek)


def vsechny_hlasky() -> List[Hlaska]:
    return list(_vsechny())


def okno(sprostost: int, humor: int) -> List[Hlaska]:
    """Hlášky se sprostostí N−2 až N a humorem nanejvýš nastaveným."""
    dolni = max(0, sprostost - 2)
    return [h for h in _vsechny() if dolni <= h.sprostost <= sprostost and h.humor <= humor]


def vyber_hlasky(sprostost: int, humor: int, rng: Optional[random.Random] = None) -> List[str]:
    if sprostost <= 0:
        return []
    rng = rng or random
    pool = okno(sprostost, humor)
    if not pool:
        return []
    pocet = min(rng.choice(POCET), len(pool))
    return [h.text for h in rng.sample(pool, pocet)]
