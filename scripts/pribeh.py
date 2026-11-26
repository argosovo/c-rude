# -*- coding: utf-8 -*-
"""Příběh session: série chyb za sebou, klíč příkazu pro oslavu, cílová úroveň.

Série = počet chyb za sebou v jedné session. Skončí, když projde příkaz, který
v ní padal, nebo když od poslední chyby uplyne víc než SERIE_TIMEOUT_S.
"""
import os
import re
import shlex
from dataclasses import dataclass, field
from typing import List, Optional, Tuple

SERIE_TIMEOUT_S = 600

ODDELOVACE = {"&&", "||", "|", "|&", ";", "&"}
SLOZENE = {"||", "|", "|&", ";", "&"}  # exit kód pak nevypovídá o výsledku
SPOUSTECE = {"npm", "pnpm", "yarn", "bun", "cargo", "go", "make", "git", "docker", "uv",
             "poetry", "gradle", "mvn", "dotnet"}
SPOUSTECE_RUN = {"npm", "pnpm", "yarn", "bun"}
INTERPRETY = {"python", "python3", "node", "bash", "sh"}
PREFIXY = {"sudo", "env", "time", "nice"}
# Programy, u kterých exit kód 1 neznamená chybu: grep nic nenašel, diff našel
# rozdíl, test vyšel „ne“. Skutečná chyba je u nich exit kód 2 a víc.
NENI_CHYBA_PRI_1 = {"grep", "egrep", "fgrep", "rg", "ag", "ack", "diff", "cmp", "test", "[", "[[", "pgrep"}
_PRIRAZENI = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")


@dataclass(frozen=True)
class Serie:
    delka: int = 0
    posledni_chyba: float = 0.0
    klice: dict = field(default_factory=dict)

    def do_dict(self) -> dict:
        return {"delka": self.delka, "posledni_chyba": self.posledni_chyba, "klice": dict(self.klice)}

    @staticmethod
    def z_dict(d) -> "Serie":
        if not isinstance(d, dict):
            return Serie()
        delka, posledni, klice = d.get("delka", 0), d.get("posledni_chyba", 0.0), d.get("klice", {})
        ok = (
            isinstance(delka, int) and not isinstance(delka, bool) and delka >= 0
            and isinstance(posledni, (int, float)) and not isinstance(posledni, bool)
            and isinstance(klice, dict)
            and all(isinstance(k, str) and isinstance(v, int) and not isinstance(v, bool) for k, v in klice.items())
        )
        return Serie(delka, float(posledni), dict(klice)) if ok else Serie()


def _tokeny(prikaz: str) -> Tuple[List[str], bool]:
    """Tokeny příkazu a jestli šly rozparsovat (False = neuzavřená uvozovka apod.)."""
    try:
        lex = shlex.shlex(prikaz, posix=True, punctuation_chars=True)
        lex.whitespace_split = True
        return list(lex), True
    except ValueError:
        return prikaz.split(), False


def _bez_cd(tokeny: List[str]) -> List[str]:
    while len(tokeny) >= 3 and tokeny[0] == "cd" and tokeny[2] == "&&":
        tokeny = tokeny[3:]
    return tokeny


def je_slozeny(prikaz: str) -> bool:
    tokeny, ok = _tokeny(prikaz)
    return ok and any(t in SLOZENE for t in _bez_cd(tokeny))


def _segmenty(tokeny: List[str]) -> List[List[str]]:
    segmenty: List[List[str]] = [[]]
    for t in tokeny:
        if t in ODDELOVACE:
            segmenty.append([])
        else:
            segmenty[-1].append(t)
    return [s for s in segmenty if s]


def _bez_prefixu(segment: List[str]) -> List[str]:
    """Bez úvodních VAR=…, sudo, env, time, nice a timeout N."""
    i = 0
    while i < len(segment):
        t = segment[i]
        if _PRIRAZENI.match(t):
            i += 1
        elif t in PREFIXY:
            i += 1
            while i < len(segment) and segment[i].startswith("-"):
                i += 1
        elif t == "timeout":
            i += 1
            while i < len(segment) and segment[i].startswith("-"):
                i += 1
            i += 1  # délka
        else:
            break
    return segment[i:]


def klic_prikazu(prikaz: str) -> str:
    tokeny, _ = _tokeny(prikaz)
    segmenty = _segmenty(_bez_cd(tokeny))
    segment = _bez_prefixu(segmenty[0]) if segmenty else []
    if not segment:
        return ""

    program = segment[0]
    jmeno = os.path.basename(program)
    if jmeno in SPOUSTECE:
        if jmeno in SPOUSTECE_RUN and len(segment) >= 3 and segment[1] == "run":
            return " ".join(segment[:3])
        if len(segment) >= 2 and not segment[1].startswith("-"):
            return " ".join(segment[:2])
        return program
    if jmeno in INTERPRETY:
        if len(segment) >= 3 and segment[1] == "-m":
            return " ".join(segment[:3])
        for arg in segment[1:]:
            if not arg.startswith("-"):
                return f"{program} {arg}"
        return program
    return program


def posledni_program(prikaz: str) -> str:
    """Program posledního segmentu (za poslední rourou nebo oddělovačem), bez cesty."""
    tokeny, _ = _tokeny(prikaz)
    segmenty = _segmenty(tokeny)
    segment = _bez_prefixu(segmenty[-1]) if segmenty else []
    return os.path.basename(segment[0]) if segment else ""


def exit_kod(tool_error: str) -> Optional[int]:
    m = re.match(r"\s*Exit code (\d+)", tool_error or "")
    return int(m.group(1)) if m else None


def je_falesna_chyba(prikaz: str, tool_error: str) -> bool:
    """Exit kód 1 u grep, diff, test a spol. není chyba."""
    return exit_kod(tool_error) == 1 and posledni_program(prikaz) in NENI_CHYBA_PRI_1


def zaznamenej_chybu(s: Serie, klic: Optional[str], ted: float) -> Serie:
    if s.delka and ted - s.posledni_chyba > SERIE_TIMEOUT_S:
        s = Serie()
    klice = dict(s.klice)
    if klic:
        klice[klic] = klice.get(klic, 0) + 1
    return Serie(s.delka + 1, ted, klice)


def vyhodnot_uspech(s: Serie, klic: str, ted: float) -> Tuple[Serie, int]:
    """(nová série, počet pokusů k oslavě nebo 0)."""
    if s.delka and ted - s.posledni_chyba > SERIE_TIMEOUT_S:
        return Serie(), 0
    pokusu = s.klice.get(klic, 0)
    if not pokusu:
        return s, 0
    return Serie(), pokusu if pokusu >= 2 else 0


def cilova_sprostost(sprostost: int, delka: int) -> int:
    """Úroveň sprostosti pro N. chybu v sérii: od S−2 nahoru, nikdy nad S."""
    if sprostost <= 0:
        return 0
    return min(sprostost, max(1, sprostost - 2 + (max(delka, 1) - 1)))
