#!/usr/bin/env python3
"""Hook pro Claude Code: když se něco pokazí, Claude začne česky nadávat.

Jak moc a jakým stylem, určuje nálada (viz konfigurace.py): nastavení pluginu
(`/plugin configure`, proměnné CLAUDE_PLUGIN_OPTION_*) a nastavení projektu
(`/c-rude:nalada`, uložené v CLAUDE_PLUGIN_DATA).

Použití: nadavej.py <event>
  event = SessionStart | UserPromptSubmit | PostToolUseFailure | PostToolUse | Stop
Na stdin přijde JSON od Claude Code, na stdout vrací JSON s additionalContext.
Hook nikdy nespadne: při jakékoliv chybě skončí s kódem 0 a bez výstupu.
"""
import json
import os
import random
import sys
import time
from datetime import datetime
from typing import Mapping, Optional

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    from konfigurace import (
        globalni_z_env,
        nacti_oznamenou,
        nacti_projekt,
        nacti_stav_session,
        spocitej,
        spocitej_hlas,
        spocitej_reakci,
        uklid_sessions,
        uloz_oznamenou,
        uloz_stav_session,
    )
    from doba import je_deploy, obdobi
    from pravidla import (
        komentar_deploye,
        konec_obdobi,
        oslava,
        oznameni_zmeny,
        oznameni_zmeny_hlasu,
        poznamka_obdobi,
        pravidlo_session,
        pripominka,
        reakce_na_chybu,
        reakce_na_uzivatele,
    )
    from pribeh import Serie, je_falesna_chyba, je_slozeny, klic_prikazu, vyhodnot_uspech, zaznamenej_chybu
    from statistika import (
        cisty_prompt,
        mluvi_o_hlaskach,
        naplanuj_zminku,
        nove_odpovedi,
        pricti_den,
        vezmi_zminku,
        zapis_udalost,
    )

    _MODULY_OK = True
except Exception:  # hook nesmí spadnout ani na rozbitém souboru
    _MODULY_OK = False


def _ted(env: Mapping[str, str]) -> datetime:
    """Aktuální čas; proměnná CRUDE_TED (ISO) ho přebije, hlavně pro testy."""
    try:
        return datetime.fromisoformat(env["CRUDE_TED"])
    except (KeyError, TypeError, ValueError):
        return datetime.now()


def _obdobi(nalada, data_dir, session, ted: datetime, zmena_nalady: bool) -> Optional[str]:
    """Poznámka na začátku nebo konci období dne (jednou za období v session)."""
    if not data_dir or not session:
        return None
    stav = nacti_stav_session(data_dir, session)
    aktualni = obdobi(ted) or ""
    doba = None if zmena_nalady else stav.get("doba")
    predchozi = doba.get("obdobi") if isinstance(doba, dict) else None
    if predchozi == aktualni:
        return None
    stav["doba"] = {"obdobi": aktualni}
    uloz_stav_session(data_dir, session, stav)
    if aktualni:
        return poznamka_obdobi(nalada, aktualni, ted)
    return konec_obdobi(nalada) if predchozi else None


def _deploy(nalada, data_dir, session, prikaz, ted: datetime) -> Optional[str]:
    """Páteční odpolední deploy: jednou za session a den krátký komentář."""
    if obdobi(ted) != "patecni-odpoledne" or not data_dir or not session or not je_deploy(prikaz):
        return None
    stav = nacti_stav_session(data_dir, session)
    den = ted.date().isoformat()
    if (stav.get("deploy") or {}).get("den") == den:
        return None
    stav["deploy"] = {"den": den}
    uloz_stav_session(data_dir, session, stav)
    return komentar_deploye(nalada)


ODSTUP_REAKCI = 5  # na nadávku uživatele nanejvýš jednou za tolik zpráv


def _hlas(globalni, projekt_vrstva, data_dir, session):
    """Zvolený hlas (nářečí nebo postava), nebo None. `nahodny` se vylosuje jednou na session."""
    from hlasy import NAHODNY, ZADNY, hlas_podle_id, nacti_hlasy

    hodnota, _ = spocitej_hlas(globalni, projekt_vrstva)
    if hodnota == ZADNY:
        return None
    if hodnota != NAHODNY:
        return hlas_podle_id(hodnota)
    stav = nacti_stav_session(data_dir, session)
    zaznam = stav.get("hlas") or {}
    vybrany = hlas_podle_id(zaznam.get("vybrany")) if isinstance(zaznam.get("vybrany"), str) else None
    if vybrany:
        return vybrany
    moznosti = list(nacti_hlasy())
    if not moznosti:
        return None
    vybrany = hlas_podle_id(random.choice(moznosti))
    if vybrany:
        stav["hlas"] = {**zaznam, "vybrany": vybrany.id}
        uloz_stav_session(data_dir, session, stav)
    return vybrany


def _zapis_oznameny_hlas(data_dir, session, hlas) -> None:
    stav = nacti_stav_session(data_dir, session)
    stav["hlas"] = {**(stav.get("hlas") or {}), "oznameny": hlas.id if hlas else ""}
    uloz_stav_session(data_dir, session, stav)


def _zmena_hlasu(data_dir, session, hlas) -> Optional[str]:
    """Oznámení změny hlasu (jednou). Bez záznamu o oznámeném hlasu jen zapíše."""
    if not data_dir or not session:
        return None
    zaznam = nacti_stav_session(data_dir, session).get("hlas") or {}
    oznameny = zaznam.get("oznameny")
    aktualni = hlas.id if hlas else ""
    if oznameny == aktualni:
        return None
    _zapis_oznameny_hlas(data_dir, session, hlas)
    return oznameni_zmeny_hlasu(hlas) if isinstance(oznameny, str) else None


def _reakce_uzivatele(nalada, styl, data_dir, session, prompt, ted: datetime, hlas=None) -> Optional[str]:
    """Nadávka v promptu (bez citací a kódu): do statistiky a občas reakce."""
    if not data_dir or not session or not isinstance(prompt, str) or prompt.lstrip().startswith("/"):
        return None
    from slovnik import spocitej_nadavky, sprostost_textu

    stav = nacti_stav_session(data_dir, session)
    uzivatel = stav.get("uzivatel") or {}
    zprav = (uzivatel.get("zprav") if isinstance(uzivatel.get("zprav"), int) else 0) + 1
    posledni = uzivatel.get("posledni_reakce") if isinstance(uzivatel.get("posledni_reakce"), int) else None
    vysledek = None
    text = cisty_prompt(prompt)
    if not mluvi_o_hlaskach(prompt) and sprostost_textu(text) >= 2:
        slova = spocitej_nadavky(text)
        _bezpecne(zapis_udalost, data_dir, "nadavky_uzivatele", ted=ted, session=session,
                  slova=slova, celkem=sum(slova.values()))
        if posledni is None or zprav - posledni >= ODSTUP_REAKCI:
            vysledek = reakce_na_uzivatele(nalada, styl, hlas)
            if vysledek:
                posledni = zprav
    stav["uzivatel"] = {"zprav": zprav, "posledni_reakce": posledni}
    uloz_stav_session(data_dir, session, stav)
    return vysledek


# Slovník (nadavky.py) si lidi upravují: překlep v něm nesmí shodit hook.
# Proto se importuje až tady a při chybě se pokračuje bez hlášky.


def _moje(data_dir, oslavy: bool) -> list:
    """Vlastní hlášky uživatele (nadávky, nebo oslavy). Chyba → žádné."""
    try:
        from vlastni import nacti

        return nacti(data_dir)[1 if oslavy else 0]
    except Exception:
        return []


def _hlasky_serie(sprostost: int, humor: int, delka: int, data_dir=None, hlas=None) -> list:
    try:
        from slovnik import vyber_pro_serii

        return vyber_pro_serii(sprostost, humor, delka, vlastni=_moje(data_dir, False),
                               hlas=hlas.hlasky if hlas else ())
    except Exception:
        return []


def _hlaska_oslavy(sprostost: int, humor: int, data_dir=None, hlas=None) -> Optional[str]:
    try:
        from slovnik import vyber_oslavu

        return vyber_oslavu(sprostost, humor, vlastni=_moje(data_dir, True), hlas=hlas.oslavy if hlas else ())
    except Exception:
        return None


def _bezpecne(funkce, *args, **kwargs):
    """Statistika je bonus: její chyba nesmí shodit reakci na chybu."""
    try:
        return funkce(*args, **kwargs)
    except Exception:
        return None


def _chyba(nalada, data_dir, session, tool, prikaz, co_selhalo, hlas=None) -> Optional[str]:
    klic = (klic_prikazu(prikaz) or None) if prikaz is not None else None
    stav = nacti_stav_session(data_dir, session)
    serie = zaznamenej_chybu(Serie.z_dict(stav["serie"]), klic, time.time())
    stav["serie"] = serie.do_dict()
    uloz_stav_session(data_dir, session, stav)
    _bezpecne(zapis_udalost, data_dir, "chyba", session=session, tool=tool, klic=klic, serie=serie.delka)
    hlasky = _hlasky_serie(nalada.sprostost, nalada.humor, serie.delka, data_dir, hlas)
    return reakce_na_chybu(nalada, hlasky, co_selhalo, serie.delka, hlas)


def _uspech(nalada, data_dir, session, prikaz, na_pozadi: bool, hlas=None) -> Optional[str]:
    """Úspěšný Bash příkaz: když opakovaně padal, oslava.

    Neslaví se po příkazu na pozadí (ještě nic nedoběhlo) ani po rouře a středníku
    (exit kód nevypovídá o výsledku). Bez rozběhnuté série se příkaz ani neparsuje,
    protože tohle běží po každém úspěšném Bash příkazu.
    """
    if na_pozadi:
        return None
    stav = nacti_stav_session(data_dir, session)
    serie = Serie.z_dict(stav["serie"])
    if not serie.delka or je_slozeny(prikaz):
        return None
    klic = klic_prikazu(prikaz)
    if not klic:
        return None
    nova, pokusu = vyhodnot_uspech(serie, klic, time.time())
    if nova != serie:
        stav["serie"] = nova.do_dict()
        uloz_stav_session(data_dir, session, stav)
    if pokusu < 2:
        return None
    _bezpecne(zapis_udalost, data_dir, "oslava", session=session, klic=klic, pokusu=pokusu)
    return oslava(nalada, _hlaska_oslavy(nalada.sprostost, nalada.humor, data_dir, hlas), pokusu, hlas)


def _spocitej_odpoved(data_dir, session, transcript_path, ted: datetime) -> None:
    """Stop: spočítá nadávky v Claudově odpovědi a zapíše je do statistiky."""
    from slovnik import spocitej_nadavky

    if not transcript_path:
        return
    stav = nacti_stav_session(data_dir, session)
    po_uuid = (stav.get("stop") or {}).get("posledni_uuid")
    text, posledni_uuid = nove_odpovedi(transcript_path, po_uuid)
    if posledni_uuid and posledni_uuid != po_uuid:
        stav["stop"] = {"posledni_uuid": posledni_uuid}
        uloz_stav_session(data_dir, session, stav)
    slova = spocitej_nadavky(text)
    if not slova:
        return
    celkem = sum(slova.values())
    zapis_udalost(data_dir, "nadavky", session=session, slova=slova, celkem=celkem)
    datum = ted.strftime("%Y-%m-%d")
    pred, po, rekord = pricti_den(data_dir, datum, celkem)
    naplanuj_zminku(data_dir, datum, pred, po, rekord)


def bash_selhal(resp) -> bool:
    """Heuristika pro PostToolUse (příkaz s nenulovým exit kódem chodí přes
    PostToolUseFailure, sem se dostanou hlavně úspěšné příkazy).

    Hlídá jen přerušení a stderr. Stdout se záměrně ignoruje – obsahuje
    nápovědy, obsah souborů, grep, git log atd., kde slova jako „failed“
    nebo „exit code“ nic neznamenají (viz tests/test_nadavej.py).
    """
    if not isinstance(resp, dict):
        return False
    if resp.get("interrupted"):
        return True
    stderr = str(resp.get("stderr", "")).lower()
    signaly = (
        "command not found", "no such file", "permission denied", "traceback",
        "fatal:", "syntax error", "npm err!", "panic:", "segmentation fault",
        "cannot find module", "modulenotfounderror", "assertionerror",
        "tests failed",
    )
    return any(s in stderr for s in signaly)


def obsluz(event: str, data: dict, env: Mapping[str, str]) -> Optional[str]:
    """Vrátí additionalContext pro Clauda, nebo None (nic neposílat)."""
    data_dir = env.get("CLAUDE_PLUGIN_DATA") or None
    projekt = env.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or ""
    session = data.get("session_id") or ""
    globalni = globalni_z_env(env)
    projekt_vrstva = nacti_projekt(data_dir, projekt)
    nalada, _ = spocitej(globalni, projekt_vrstva)
    ted = _ted(env)
    hlas = None if nalada.vypnuta else _bezpecne(_hlas, globalni, projekt_vrstva, data_dir, session)

    if event == "SessionStart":
        uloz_oznamenou(data_dir, session, nalada)
        uklid_sessions(data_dir)
        if not nalada.vypnuta:
            _bezpecne(zapis_udalost, data_dir, "start", session=session)
        _bezpecne(_zapis_oznameny_hlas, data_dir, session, hlas)
        return pravidlo_session(nalada, hlas)

    if event == "UserPromptSubmit":
        casti = []
        oznamena = nacti_oznamenou(data_dir, session)
        zmena_nalady = False
        if oznamena != nalada:
            if oznamena is not None:
                casti.append(oznameni_zmeny(nalada, hlas))
                zmena_nalady = True
            uloz_oznamenou(data_dir, session, nalada)
        if zmena_nalady:
            _bezpecne(_zapis_oznameny_hlas, data_dir, session, hlas)  # pravidlo už hlas nese
        elif not nalada.vypnuta:
            h = _bezpecne(_zmena_hlasu, data_dir, session, hlas)
            if h:
                casti.append(h)
        if not nalada.vypnuta:
            o = _bezpecne(_obdobi, nalada, data_dir, session, ted, zmena_nalady)
            if o:
                casti.append(o)
            styl, _ = spocitej_reakci(globalni, projekt_vrstva)
            r = _bezpecne(_reakce_uzivatele, nalada, styl, data_dir, session, data.get("prompt"), ted, hlas)
            if r:
                casti.append(r)
        p = pripominka(nalada, hlas)
        if p:
            casti.append(p)
        if not nalada.vypnuta:
            z = _bezpecne(vezmi_zminku, data_dir, ted.strftime("%Y-%m-%d"))
            if z:
                casti.append(z)
        return "\n".join(casti) or None

    if nalada.vypnuta:
        return None

    tool = data.get("tool_name") or "?"
    tool_input = data.get("tool_input") if isinstance(data.get("tool_input"), dict) else {}
    prikaz = None
    if tool == "Bash":
        prikaz = str(tool_input.get("command") or "")

    if event == "PostToolUseFailure":
        cela_chyba = str(data.get("tool_error") or data.get("error") or "")
        if prikaz is not None and je_falesna_chyba(prikaz, cela_chyba):
            return None  # grep nic nenašel, diff našel rozdíl… to není chyba
        err = cela_chyba[:200]
        co_selhalo = f"Tool {tool} selhal" + (f": {err}" if err else "")
        return _chyba(nalada, data_dir, session, tool, prikaz, co_selhalo, hlas)

    if event == "PostToolUse" and tool == "Bash":
        if bash_selhal(data.get("tool_response")):
            return _chyba(nalada, data_dir, session, tool, prikaz, "Ten příkaz asi selhal", hlas)
        d = _bezpecne(_deploy, nalada, data_dir, session, prikaz, ted)
        o = _uspech(nalada, data_dir, session, prikaz, bool(tool_input.get("run_in_background")), hlas)
        return "\n".join(x for x in (d, o) if x) or None

    if event == "Stop":
        _bezpecne(_spocitej_odpoved, data_dir, session, data.get("transcript_path"), ted)
    return None


def main() -> int:
    event = sys.argv[1] if len(sys.argv) > 1 else "PostToolUseFailure"
    if not _MODULY_OK:
        return 0
    try:
        try:
            data = json.load(sys.stdin)
        except Exception:
            data = {}
        if not isinstance(data, dict):
            data = {}
        context = obsluz(event, data, os.environ)
        if context:
            print(json.dumps({
                "hookSpecificOutput": {
                    "hookEventName": event,
                    "additionalContext": context,
                }
            }, ensure_ascii=False))
    except Exception:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
