# -*- coding: utf-8 -*-
"""Texty, které plugin c-rude posílá Claudovi, složené podle nálady."""
import os
import sys
from datetime import datetime
from typing import List, Optional

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from konfigurace import Nalada  # noqa: E402
from pribeh import cilova_sprostost  # noqa: E402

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


def _veta_hlasu(n: Nalada, hlas) -> str:
    kde = "i v běžné řeči." if n.konverzace != "vypnuto" else "jinak mluv normálně."
    return (
        f"Hlas: {hlas.nazev}. {hlas.pokyn} Hlas platí pro reakce na chyby, oslavy a nadávky "
        f"uživatele, {kde}"
    )


def _s_hlasem(text: Optional[str], hlas) -> Optional[str]:
    return f"{text} (hlas: {hlas.nazev})" if text and hlas else text


def pravidlo_session(n: Nalada, hlas=None) -> Optional[str]:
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
    if hlas:
        casti.append(_veta_hlasu(n, hlas))
    casti.append(POJISTKY)
    return " ".join(casti)


def _serie(n: Nalada, serie: int) -> str:
    if serie < 2:
        return ""
    if n.sprostost:
        return f" Tohle je už {serie}. chyba za sebou – klidně přitvrď, ale pořád v mezích nálady."
    return f" Tohle je už {serie}. chyba za sebou – ironie může přitvrdit."


def reakce_na_chybu(
    n: Nalada, hlasky: List[str], co_selhalo: str, serie: int = 1, hlas=None
) -> Optional[str]:
    """Pokyn k reakci na chybu. Úroveň sprostosti roste se sérií (viz cilova_sprostost)."""
    return _s_hlasem(_reakce_na_chybu(n, hlasky, co_selhalo, serie), hlas)


def _reakce_na_chybu(n: Nalada, hlasky: List[str], co_selhalo: str, serie: int) -> Optional[str]:
    if n.vypnuta:
        return None
    pritvrd = _serie(n, serie)
    if n.sprostost:
        c = cilova_sprostost(n.sprostost, serie)
        if hlasky:
            omezeni = "" if c == 4 else f"; {POPIS_SPROSTOSTI[c]}"
            return (
                f"{' '.join(hlasky)} {co_selhalo}. Zareaguj na to touhle nadávkou (nebo podobnou "
                f"českou{omezeni}), pak chybu oprav.{pritvrd} ({popis(n)})"
            )
        return (
            f"{co_selhalo}. Zareaguj na to spontánní českou nadávkou "
            f"({POPIS_SPROSTOSTI[c]}), pak chybu oprav.{pritvrd} ({popis(n)})"
        )
    druh = " a ".join(
        slovo for slovo, zapnuto in (("ironickou", n.ironie), ("vtipnou", n.humor)) if zapnuto
    )
    return (
        f"{co_selhalo}. Zareaguj na to krátkou {druh} poznámkou bez nadávek, pak chybu oprav."
        f"{pritvrd} ({popis(n)})"
    )


def oslava(n: Nalada, hlaska: Optional[str], pokusu: int, hlas=None) -> Optional[str]:
    """Pokyn k oslavě příkazu, který opakovaně padal a konečně prošel."""
    return _s_hlasem(_oslava(n, hlaska, pokusu), hlas)


def _oslava(n: Nalada, hlaska: Optional[str], pokusu: int) -> Optional[str]:
    if n.vypnuta:
        return None
    uvod = f"{hlaska} " if hlaska else ""
    if n.sprostost:
        styl = "v mezích nálady"
    else:
        styl = "bez nadávek" + (", klidně ironicky" if n.ironie else "")
    return (
        f"{uvod}Konečně to prošlo, po {pokusu} pokusech. Krátce to oslav jednou větou "
        f"{styl}, pak pokračuj v práci. ({popis(n)})"
    )


_TONY_OBDOBI = {
    "noc": "Je {cas} v noci: klidně buď o chlup unavenější a nevrlejší a jednou za čas "
           "utrousi, že by se mělo jít spát",
    "pondelni-rano": "Je pondělí ráno ({cas}): klidně buď o chlup rezignovanější, jako by "
                     "víkend skončil moc brzo",
    "patecni-odpoledne": "Je pátek odpoledne ({cas}): klidně buď o chlup netrpělivější, "
                         "myšlenkami u víkendu, a u deploye opatrnější",
    "vikend": "Je víkend ({cas}): klidně utrousi vtip o tom, že se pracuje o víkendu "
              "(o situaci, nikdy o člověku)",
}


def poznamka_obdobi(n: Nalada, obdobi: str, ted: datetime) -> Optional[str]:
    """Jednorázová poznámka o tónu na začátku období dne. Tón platí celé období."""
    if n.vypnuta or obdobi not in _TONY_OBDOBI:
        return None
    ton = _TONY_OBDOBI[obdobi].format(cas=f"{ted.hour}:{ted.minute:02d}")
    if n.konverzace == "vypnuto":
        kde = "pro reakce na chyby a oslavy, jinak mluv normálně"
    else:
        kde = "pro reakce na chyby a oslavy i v běžné řeči"
    return f"[c-rude] {ton}. Tón platí {kde}, vždy v mezích nálady. ({popis(n)})"


def konec_obdobi(n: Nalada) -> Optional[str]:
    if n.vypnuta:
        return None
    return "[c-rude] Zvláštní denní doba skončila, zpátky k normálnímu tónu."


def komentar_deploye(n: Nalada) -> Optional[str]:
    if n.vypnuta:
        return None
    return (
        "[c-rude] Deploy v pátek odpoledne. Klidně to krátce a vtipně okomentuj (o situaci, "
        f"ne o člověku), v mezích nálady, pak pokračuj. ({popis(n)})"
    )


_STYLY_REAKCE = {
    "podle-situace": (
        "Když nadává na tebe (Clauda), buď kajícník: s humorem vezmi vinu na sebe. Když "
        "nadává na nástroj nebo situaci, buď parťák: přidej se k nadávání na tu věc."
    ),
    "kajicnik": "Buď kajícník: s humorem vezmi vinu na sebe.",
    "partak": "Buď parťák: přidej se k nadávání na situaci nebo nástroj.",
    "uklidnovac": "Buď uklidňovač: s humorem ho uklidni.",
}


def reakce_na_uzivatele(n: Nalada, styl: str, hlas=None) -> Optional[str]:
    """Pokyn k reakci na nadávku uživatele (událost: strop je sprostost nálady)."""
    return _s_hlasem(_reakce_na_uzivatele(n, styl), hlas)


def _reakce_na_uzivatele(n: Nalada, styl: str) -> Optional[str]:
    if n.vypnuta or styl not in _STYLY_REAKCE:
        return None
    if styl == "uklidnovac" or not n.sprostost:
        strop = "bez nadávek"
    else:
        strop = f"nadávky nanejvýš takhle: {POPIS_SPROSTOSTI[n.sprostost]}"
    return (
        "[c-rude] Uživatel nadává. Zareaguj na to krátce na začátku odpovědi (jednou větou), "
        f"pak normálně odpověz. {_STYLY_REAKCE[styl]} Když nadávka vyjadřuje radost nebo "
        "překvapení (něco se povedlo), přidej se k radosti místo omluvy či uklidňování. "
        f"Strop: {strop}. Míř jen na sebe, "
        f"nástroj nebo situaci, nikdy na uživatele ani na jiné lidi. ({popis(n)})"
    )


def zminka(dnes: int, rekord: Optional[int], novy_rekord: bool) -> str:
    """Jednorázová zmínka o dnešním počtu nadávek (milník nebo rekord)."""
    text = f"[c-rude] Mimochodem, můžeš to krátce a vtipně zmínit: dnes je to už {dnes}. nadávka"
    if novy_rekord and rekord is not None:
        text += f" – nový denní rekord (dosavadní byl {rekord})"
    elif rekord:
        text += f", rekord je {rekord}"
    return text + ". Jen jednou větou a jen pokud se to k odpovědi hodí."


def pripominka(n: Nalada, hlas=None) -> Optional[str]:
    return _s_hlasem(_pripominka(n), hlas)


def _pripominka(n: Nalada) -> Optional[str]:
    if n.vypnuta or n.konverzace == "vypnuto":
        return None
    return (
        f"[c-rude] {popis(n)}. {_konverzace(n)} Platí to jen v textu odpovědi (ne v kódu, "
        "commitech ani souborech) a nikdy na uživatele."
    )


def oznameni_zmeny_hlasu(hlas, n: Optional[Nalada] = None) -> str:
    """Jednorázové oznámení, že se změnil jen hlas (nářečí nebo postava)."""
    if not hlas:
        return "[c-rude] Hlas vypnutý, mluv normální češtinou (nálada platí dál)."
    if n is None:
        return f"[c-rude] Hlas se změnil na {hlas.nazev}: {hlas.pokyn}"
    return f"[c-rude] Hlas se změnil na {hlas.nazev}. {_veta_hlasu(n, hlas)}"


def oznameni_zmeny(n: Nalada, hlas=None) -> str:
    if n.vypnuta:
        return (
            "[c-rude] Nálada je teď vypnuto: od teď žádné nadávky, ironie ani vtipy navíc, "
            "mluv normálně. Předchozí pravidlo c-rude už neplatí."
        )
    return (
        "[c-rude] Nálada se změnila, předchozí pravidlo c-rude už neplatí. Od teď platí tohle:\n"
        f"{pravidlo_session(n, hlas)}"
    )
