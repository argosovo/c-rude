# -*- coding: utf-8 -*-
"""Osobní statistika c-rude: deník událostí, nadávky z Claudových odpovědí, skóre.

Všechno leží jen v datech pluginu (CLAUDE_PLUGIN_DATA/statistika/):
  YYYY-MM.jsonl   deník: jeden JSON řádek na událost (start, chyba, oslava, nadavky);
                  hooky jen připisují (O_APPEND), čte ho jen /c-rude:skore
  denni.json      {"YYYY-MM-DD": počet nadávek} pro milníky a rekord
  zminka.json     {"cekajici": text|null, "rekord_nahlasen": "YYYY-MM-DD"|null}
"""
import glob
import json
import os
import re
import shutil
import sys
from collections import Counter
from datetime import datetime, timedelta
from typing import List, Optional, Tuple

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from konfigurace import _nacti_json, _zapis_json  # noqa: E402
from pravidla import zminka  # noqa: E402

SLOZKA = "statistika"
DNY = ("po", "út", "st", "čt", "pá", "so", "ne")
NADAVKY = ("nadávka", "nadávky", "nadávek")
CHYBY = ("chyba", "chyby", "chyb")
OSLAVY = ("oslava", "oslavy", "oslav")
MILNIKY_ZACATEK = (10, 25, 50)


def _slozka(data_dir: str) -> str:
    return os.path.join(data_dir, SLOZKA)


# --- deník ------------------------------------------------------------------


def zapis_udalost(data_dir: Optional[str], druh: str, ted: Optional[datetime] = None, **pole) -> None:
    """Připíše jeden řádek do deníku. Bez dat nebo při chybě neudělá nic."""
    if not data_dir:
        return
    ted = ted or datetime.now()
    try:
        radek = json.dumps({"t": ted.isoformat(timespec="seconds"), "druh": druh, **pole}, ensure_ascii=False)
        os.makedirs(_slozka(data_dir), exist_ok=True)
        cesta = os.path.join(_slozka(data_dir), f"{ted:%Y-%m}.jsonl")
        fd = os.open(cesta, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
        try:
            os.write(fd, (radek + "\n").encode("utf-8"))
        finally:
            os.close(fd)
    except (OSError, TypeError, ValueError):
        pass


def _cas(udalost: dict) -> Optional[datetime]:
    try:
        return datetime.fromisoformat(udalost["t"])
    except (KeyError, TypeError, ValueError):
        return None


def nacti_udalosti(data_dir: Optional[str]) -> List[dict]:
    if not data_dir:
        return []
    udalosti = []
    for cesta in sorted(glob.glob(os.path.join(_slozka(data_dir), "*.jsonl"))):
        try:
            with open(cesta, encoding="utf-8", errors="replace") as f:
                radky = f.readlines()
        except OSError:
            continue
        for radek in radky:
            try:
                u = json.loads(radek)
            except ValueError:
                continue
            if isinstance(u, dict) and isinstance(u.get("druh"), str) and _cas(u):
                udalosti.append(u)
    return sorted(udalosti, key=_cas)


def smaz(data_dir: str) -> None:
    shutil.rmtree(_slozka(data_dir), ignore_errors=True)


# --- nadávky z transcriptu ----------------------------------------------------


def odstran_kod(text: str) -> str:
    text = re.sub(r"```.*?```", "", text, flags=re.S)
    return re.sub(r"`[^`\n]*`", "", text)


def cisty_prompt(text: str) -> str:
    """Prompt bez kódu, citací (řádky „>“) a textu v uvozovkách – ty nejsou nadávky uživatele."""
    text = odstran_kod(text)
    text = re.sub(
        r"„[^“\n]*“|‚[^‘\n]*‘|\"[^\"\n]*\"|“[^”\n]*”|‘[^’\n]*’|'[^'\n]*'|»[^«\n]*«|«[^»\n]*»",
        "", text,
    )
    return re.sub(r"^[ \t]*>.*(?:\n|$)", "", text, flags=re.M)


# Prompt, který mluví o hláškách nebo slovníku, není nadávání (uživatel je přidává).
_O_HLASKACH = re.compile(
    r"hlášk|hlášek|hlask|hlasek|slovník|slovnik|nadávk|nadávek|nadavk|nadavek|c-rude", re.IGNORECASE
)


def mluvi_o_hlaskach(text: str) -> bool:
    return bool(_O_HLASKACH.search(text))


def _je_prompt_uzivatele(zaznam: dict) -> bool:
    if zaznam.get("type") != "user" or zaznam.get("isMeta") or zaznam.get("isSidechain"):
        return False
    obsah = (zaznam.get("message") or {}).get("content")
    if isinstance(obsah, str):
        return True
    if isinstance(obsah, list):
        return not any(isinstance(b, dict) and b.get("type") == "tool_result" for b in obsah)
    return False


def text_odpovedi(transcript_path: str, max_bajtu: int = 1_000_000) -> str:
    """Text Claudových odpovědí od poslední zprávy uživatele, bez bloků kódu."""
    return nove_odpovedi(transcript_path, None, max_bajtu)[0]


def nove_odpovedi(
    transcript_path: str, po_uuid: Optional[str], max_bajtu: int = 1_000_000
) -> Tuple[str, Optional[str]]:
    """(text Claudových odpovědí, uuid posledního záznamu odpovědi).

    Počítá se od poslední zprávy uživatele, a když je v transcriptu záznam `po_uuid`
    (naposledy započítaný), tak až od něj. Jiný Stop hook totiž může Clauda poslat
    dál (isMeta zpráva, ne prompt) a Stop pak přijde víckrát za jeden prompt.
    """
    try:
        with open(transcript_path, "rb") as f:
            f.seek(0, os.SEEK_END)
            velikost = f.tell()
            f.seek(max(0, velikost - max_bajtu))
            data = f.read()
    except (OSError, TypeError):
        return "", None
    radky = data.decode("utf-8", errors="replace").splitlines()
    if velikost > max_bajtu and radky:
        radky = radky[1:]  # první řádek je useknutý
    texty: List[str] = []
    posledni_uuid: Optional[str] = None
    for radek in radky:
        try:
            zaznam = json.loads(radek)
        except ValueError:
            continue
        if not isinstance(zaznam, dict):
            continue
        if _je_prompt_uzivatele(zaznam):
            texty = []
        elif zaznam.get("type") == "assistant" and not zaznam.get("isSidechain"):
            uuid = zaznam.get("uuid")
            if isinstance(uuid, str):
                posledni_uuid = uuid
                if po_uuid and uuid == po_uuid:
                    texty = []  # tohle a všechno před tím už je započítané
                    continue
            obsah = (zaznam.get("message") or {}).get("content")
            if isinstance(obsah, list):
                texty.extend(
                    b["text"] for b in obsah
                    if isinstance(b, dict) and b.get("type") == "text" and isinstance(b.get("text"), str)
                )
    return odstran_kod("\n".join(texty)), posledni_uuid


# --- denní součty a zmínky -------------------------------------------------------


def pricti_den(data_dir: Optional[str], datum: str, pocet: int) -> Tuple[int, int, Optional[int]]:
    """(dnešní součet před, po, rekord z jiných dní nebo None)."""
    if not data_dir:
        return 0, pocet, None
    cesta = os.path.join(_slozka(data_dir), "denni.json")
    data = _nacti_json(cesta)
    if not isinstance(data, dict):
        data = {}
    data = {k: v for k, v in data.items() if isinstance(v, int) and not isinstance(v, bool)}
    pred = data.get(datum, 0)
    data[datum] = pred + pocet
    jine = [v for k, v in data.items() if k != datum]
    try:
        _zapis_json(cesta, data)
    except OSError:
        pass
    return pred, pred + pocet, (max(jine) if jine else None)


def milnik(pred: int, po: int) -> Optional[int]:
    kandidati = list(MILNIKY_ZACATEK) + [100 * k for k in range(1, po // 100 + 1)]
    prekrocene = [m for m in kandidati if pred < m <= po]
    return max(prekrocene) if prekrocene else None


def naplanuj_zminku(data_dir: Optional[str], datum: str, pred: int, po: int, rekord: Optional[int]) -> None:
    if not data_dir:
        return
    cesta = os.path.join(_slozka(data_dir), "zminka.json")
    stav = _nacti_json(cesta)
    if not isinstance(stav, dict):
        stav = {}
    novy_rekord = rekord is not None and pred <= rekord < po and stav.get("rekord_nahlasen") != datum
    if not novy_rekord and milnik(pred, po) is None:
        return
    # „rekord je X“ jen dokud ho dnešek nepřekonal (jinak by to byla lež)
    stav["cekajici"] = zminka(po, rekord if novy_rekord or (rekord is not None and po <= rekord) else None, novy_rekord)
    stav["datum"] = datum
    if novy_rekord:
        stav["rekord_nahlasen"] = datum
    try:
        _zapis_json(cesta, stav)
    except OSError:
        pass


def vezmi_zminku(data_dir: Optional[str], dnes: Optional[str] = None) -> Optional[str]:
    """Vrátí a vynuluje čekající zmínku. Zmínka z jiného dne (`dnes`) propadne."""
    if not data_dir:
        return None
    cesta = os.path.join(_slozka(data_dir), "zminka.json")
    stav = _nacti_json(cesta)
    if not isinstance(stav, dict) or not isinstance(stav.get("cekajici"), str):
        return None
    text = stav["cekajici"]
    if dnes is not None and stav.get("datum") != dnes:
        text = None  # „dnes je to už…“ by druhý den nesedělo
    stav["cekajici"] = None
    try:
        _zapis_json(cesta, stav)
    except OSError:
        return None  # nejde zapsat → radši nic, než to opakovat donekonečna
    return text


# --- skóre ----------------------------------------------------------------------


def sklonuj(n: int, tvary: tuple) -> str:
    if n == 1:
        return f"{n} {tvary[0]}"
    if 2 <= n <= 4:
        return f"{n} {tvary[1]}"
    return f"{n} {tvary[2]}"


def _souhrn(udalosti: List[dict]) -> str:
    nadavky = sum(u.get("celkem", 0) for u in udalosti if u["druh"] == "nadavky" and isinstance(u.get("celkem"), int))
    chyby = sum(1 for u in udalosti if u["druh"] == "chyba")
    oslavy = sum(1 for u in udalosti if u["druh"] == "oslava")
    return f"{sklonuj(nadavky, NADAVKY)}, {sklonuj(chyby, CHYBY)}, {sklonuj(oslavy, OSLAVY)}"


def _ty(udalosti: List[dict]) -> str:
    """„ · ty: N nadávek“ z nadávek uživatele, nebo prázdný řetězec."""
    pocet = sum(
        u.get("celkem", 0) for u in udalosti
        if u["druh"] == "nadavky_uzivatele" and isinstance(u.get("celkem"), int)
    )
    return f" · ty: {sklonuj(pocet, NADAVKY)}" if pocet else ""


def _slova(udalosti: List[dict]) -> Counter:
    slova: Counter = Counter()
    for u in udalosti:
        if u["druh"] == "nadavky" and isinstance(u.get("slova"), dict):
            for k, v in u["slova"].items():
                if isinstance(v, int):
                    slova[k] += v
    return slova


def _doba(minuty: int) -> str:
    return f"{minuty} min" if minuty < 60 else f"{minuty // 60} h {minuty % 60} min"


def _nejdele_bez_chyby(udalosti: List[dict]) -> int:
    """Nejdelší úsek (min) mezi startem/chybou a další chybou v rámci session.

    Session nezapisuje svůj konec, proto poslední úsek končí její poslední událostí.
    """
    nejvic = 0
    for session in {u.get("session") for u in udalosti}:
        jeji = [u for u in udalosti if u.get("session") == session]
        kotva = None
        for u in jeji:
            cas = _cas(u)
            if u["druh"] == "chyba" and kotva is not None:
                nejvic = max(nejvic, int((cas - kotva).total_seconds() // 60))
            if u["druh"] in ("start", "chyba"):
                kotva = cas
        if kotva is not None and jeji:
            nejvic = max(nejvic, int((_cas(jeji[-1]) - kotva).total_seconds() // 60))
    return nejvic


def skore(udalosti: List[dict], ted: datetime) -> str:
    udalosti = [u for u in udalosti if isinstance(u, dict) and _cas(u) and isinstance(u.get("druh"), str)]
    if not udalosti:
        return "Zatím žádná statistika."
    udalosti = sorted(udalosti, key=_cas)
    dnes = ted.date()
    dnesni = [u for u in udalosti if _cas(u).date() == dnes]
    tyden = [u for u in udalosti if dnes - timedelta(days=6) <= _cas(u).date() <= dnes]

    radek = _souhrn(dnesni)
    slova = _slova(dnesni)
    if slova:
        top = ", ".join(f"{n}× {slovo}" for slovo, n in slova.most_common(3))
        prvni, zbytek = radek.split(", ", 1)
        radek = f"{prvni} ({top}), {zbytek}"
    vystup = [f"{'Dnes':<9}{radek}{_ty(dnesni)}"]

    detail = []
    serie = [u for u in dnesni if u["druh"] == "chyba" and isinstance(u.get("serie"), int)]
    if serie:
        nej = max(serie, key=lambda u: u["serie"])
        if nej["serie"] >= 2:
            co = nej.get("klic") or nej.get("tool") or "?"
            detail.append(f"nejdelší série: {sklonuj(nej['serie'], CHYBY)} ({co}, {_cas(nej):%H:%M})")
    bez_chyby = _nejdele_bez_chyby(dnesni)
    if bez_chyby:
        detail.append(f"nejdéle bez chyby {_doba(bez_chyby)}")
    if detail:
        vystup.append(" " * 9 + " · ".join(detail))

    vystup.append(f"{'Týden':<9}{_souhrn(tyden)}{_ty(tyden)}")

    za_den: Counter = Counter()
    for u in udalosti:
        if u["druh"] == "nadavky" and isinstance(u.get("celkem"), int):
            za_den[_cas(u).date()] += u["celkem"]
    prvni_den = _cas(udalosti[0]).date()
    celkem = f"{sklonuj(sum(za_den.values()), NADAVKY)} od {prvni_den.day}. {prvni_den.month}."
    if za_den:
        den, pocet = max(za_den.items(), key=lambda x: (x[1], x[0]))
        celkem += f" · nejsprostší den: {DNY[den.weekday()]} {den.day}. {den.month}. ({pocet})"
    vystup.append(f"{'Celkem':<9}{celkem}{_ty(udalosti)}")
    return "\n".join(vystup)
