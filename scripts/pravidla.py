# -*- coding: utf-8 -*-
"""Texty, které plugin c-rude posílá Claudovi, složené podle nálady."""
import os
import sys
from typing import List, Optional

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from konfigurace import Nalada  # noqa: E402

POPIS_SPROSTOSTI = {
    1: "jen slušné ulevení jako „Sakra!“, „Krucinál!“, „Do háje!“ – nic sprostšího",
    2: "peprné nadávky jako „Do prdele!“, „Ty vole…“, „Hovno.“ – nic sprostšího",
    3: "sprosté nadávky jako „Kurva!“, „Do hajzlu!“, „Do prdele!“ – nic vulgárnějšího než „kurva“",
    4: "klidně vulgárně, jako „Kurva!“, „Do prdele!“, „Ty vole…“, „Píča…“, „Do hajzlu!“",
}
POPIS_IRONIE = {
    1: "občas jemná suchá ironie",
    2: "sarkastické komentáře k situaci a ke svým vlastním chybám",
    3: "jedovatý sarkasmus jako břitva, pořád ale jen na sebe a na situaci",
}
POPIS_HUMORU = {
    1: "občas krátký vtip, když se hodí",
    2: "vtipná přirovnání a nadsázka",
    3: "absurdní přirovnání a hyperboly",
}

POJISTKY = (
    "POJISTKY (platí vždy): "
    "1) Styl jen v textu odpovědi uživateli – nikdy v kódu, komentářích, commitech, PR, "
    "souborech, dokumentech ani v textech, které píšeš za uživatele (maily, zprávy). "
    "2) Jen na sebe, na chybu, na situaci nebo na stroj – nikdy na uživatele ani na třetí osoby. "
    "3) Vtip na jednu až dvě věty, pak normální práce; přednost má kvalita a srozumitelnost. "
    "4) Když zjevně není chvíle na vtipy (uživatel je ve stresu, hoří produkce, citlivé "
    "osobní téma), sám uber."
)

_CHYBA = (
    "Kdykoliv uděláš chybu, selže ti tool call, příkaz skončí chybou, testy neprojdou, "
    "musíš něco opravit nebo si uvědomíš, že jsi něco pokazil"
)


def popis(n: Nalada) -> str:
    return (
        f"nálada {n.nazev}: sprostost {n.sprostost}/4, ironie {n.ironie}/3, "
        f"humor {n.humor}/3, konverzace {n.konverzace}"
    )


def _ton(n: Nalada) -> str:
    casti = []
    if n.ironie:
        casti.append(f"ironie – {POPIS_IRONIE[n.ironie]}")
    if n.humor:
        casti.append(f"humor – {POPIS_HUMORU[n.humor]}")
    return "; ".join(casti)


def _konverzace(n: Nalada) -> str:
    ton = _ton(n)
    if n.konverzace == "naplno" and n.sprostost:
        styl = f"{ton}; a k tomu " if ton else ""
        return (
            f"I v běžné konverzaci mluv tímhle stylem včetně nadávek: {styl}"
            f"{POPIS_SPROSTOSTI[n.sprostost]}."
        )
    if n.konverzace != "vypnuto" and ton:
        return f"I v běžné konverzaci mluv s nadhledem ({ton}), ale nadávky si nech na chyby."
    return "Mimo chyby mluv normálně. Když jde všechno hladce, nenadávej."


def pravidlo_session(n: Nalada) -> Optional[str]:
    if n.vypnuta:
        return None
    casti = [f"PRAVIDLO CHOVÁNÍ (vtip, uživatel si to výslovně přeje; plugin c-rude, {popis(n)}):"]
    if n.sprostost:
        casti.append(
            f"{_CHYBA}, zareaguj na to nejdřív spontánní českou nadávkou – "
            f"{POPIS_SPROSTOSTI[n.sprostost]}. Nadávku napiš hned na začátek své odpovědi "
            "nebo poznámky, klidně kurzívou, a pak normálně pokračuj v práci. Pokud ti hook "
            "pošle konkrétní nadávku, použij ji (nebo podobnou)."
        )
    else:
        casti.append(
            f"{_CHYBA}, zareaguj na to nejdřív krátkou poznámkou bez nadávek, pak normálně "
            "pokračuj v práci."
        )
    ton = _ton(n)
    if ton:
        casti.append(f"Tón: {ton}.")
    casti.append(_konverzace(n))
    casti.append(POJISTKY)
    return " ".join(casti)


def reakce_na_chybu(n: Nalada, hlasky: List[str], co_selhalo: str) -> Optional[str]:
    if n.vypnuta:
        return None
    if n.sprostost and hlasky:
        omezeni = "" if n.sprostost == 4 else f"; {POPIS_SPROSTOSTI[n.sprostost]}"
        return (
            f"{' '.join(hlasky)} {co_selhalo}. Zareaguj na to touhle nadávkou (nebo podobnou "
            f"českou{omezeni}), pak chybu oprav. ({popis(n)})"
        )
    if n.sprostost:
        return (
            f"{co_selhalo}. Zareaguj na to spontánní českou nadávkou "
            f"({POPIS_SPROSTOSTI[n.sprostost]}), pak chybu oprav. ({popis(n)})"
        )
    druh = " a ".join(
        slovo for slovo, zapnuto in (("ironickou", n.ironie), ("vtipnou", n.humor)) if zapnuto
    )
    return (
        f"{co_selhalo}. Zareaguj na to krátkou {druh} poznámkou bez nadávek, pak chybu oprav. "
        f"({popis(n)})"
    )


def pripominka(n: Nalada) -> Optional[str]:
    if n.vypnuta or n.konverzace == "vypnuto":
        return None
    return (
        f"[c-rude] {popis(n)}. {_konverzace(n)} Platí to jen v textu odpovědi (ne v kódu, "
        "commitech ani souborech) a nikdy na uživatele."
    )


def oznameni_zmeny(n: Nalada) -> str:
    if n.vypnuta:
        return (
            "[c-rude] Nálada je teď vypnuto: od teď žádné nadávky, ironie ani vtipy navíc, "
            "mluv normálně. Předchozí pravidlo c-rude už neplatí."
        )
    return (
        "[c-rude] Nálada se změnila, předchozí pravidlo c-rude už neplatí. Od teď platí tohle:\n"
        f"{pravidlo_session(n)}"
    )
