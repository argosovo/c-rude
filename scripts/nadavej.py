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
        uklid_sessions,
        uloz_oznamenou,
        uloz_stav_session,
    )
    from pravidla import oslava, oznameni_zmeny, pravidlo_session, pripominka, reakce_na_chybu
    from pribeh import Serie, je_falesna_chyba, je_slozeny, klic_prikazu, vyhodnot_uspech, zaznamenej_chybu
    from statistika import naplanuj_zminku, nove_odpovedi, pricti_den, vezmi_zminku, zapis_udalost

    _MODULY_OK = True
except Exception:  # hook nesmí spadnout ani na rozbitém souboru
    _MODULY_OK = False


# Slovník (nadavky.py) si lidi upravují: překlep v něm nesmí shodit hook.
# Proto se importuje až tady a při chybě se pokračuje bez hlášky.


def _moje(data_dir, oslavy: bool) -> list:
    """Vlastní hlášky uživatele (nadávky, nebo oslavy). Chyba → žádné."""
    try:
        from vlastni import nacti

        return nacti(data_dir)[1 if oslavy else 0]
    except Exception:
        return []


def _hlasky_serie(sprostost: int, humor: int, delka: int, data_dir=None) -> list:
    try:
        from slovnik import vyber_pro_serii

        return vyber_pro_serii(sprostost, humor, delka, vlastni=_moje(data_dir, False))
    except Exception:
        return []


def _hlaska_oslavy(sprostost: int, humor: int, data_dir=None) -> Optional[str]:
    try:
        from slovnik import vyber_oslavu

        return vyber_oslavu(sprostost, humor, vlastni=_moje(data_dir, True))
    except Exception:
        return None


def _bezpecne(funkce, *args, **kwargs):
    """Statistika je bonus: její chyba nesmí shodit reakci na chybu."""
    try:
        return funkce(*args, **kwargs)
    except Exception:
        return None


def _chyba(nalada, data_dir, session, tool, prikaz, co_selhalo) -> Optional[str]:
    klic = (klic_prikazu(prikaz) or None) if prikaz is not None else None
    stav = nacti_stav_session(data_dir, session)
    serie = zaznamenej_chybu(Serie.z_dict(stav["serie"]), klic, time.time())
    stav["serie"] = serie.do_dict()
    uloz_stav_session(data_dir, session, stav)
    _bezpecne(zapis_udalost, data_dir, "chyba", session=session, tool=tool, klic=klic, serie=serie.delka)
    hlasky = _hlasky_serie(nalada.sprostost, nalada.humor, serie.delka, data_dir)
    return reakce_na_chybu(nalada, hlasky, co_selhalo, serie.delka)


def _uspech(nalada, data_dir, session, prikaz, na_pozadi: bool) -> Optional[str]:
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
    return oslava(nalada, _hlaska_oslavy(nalada.sprostost, nalada.humor, data_dir), pokusu)


def _spocitej_odpoved(data_dir, session, transcript_path) -> None:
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
    datum = datetime.now().strftime("%Y-%m-%d")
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
    nalada, _ = spocitej(globalni_z_env(env), nacti_projekt(data_dir, projekt))

    if event == "SessionStart":
        uloz_oznamenou(data_dir, session, nalada)
        uklid_sessions(data_dir)
        if not nalada.vypnuta:
            _bezpecne(zapis_udalost, data_dir, "start", session=session)
        return pravidlo_session(nalada)

    if event == "UserPromptSubmit":
        casti = []
        oznamena = nacti_oznamenou(data_dir, session)
        if oznamena != nalada:
            if oznamena is not None:
                casti.append(oznameni_zmeny(nalada))
            uloz_oznamenou(data_dir, session, nalada)
        p = pripominka(nalada)
        if p:
            casti.append(p)
        if not nalada.vypnuta:
            z = _bezpecne(vezmi_zminku, data_dir, datetime.now().strftime("%Y-%m-%d"))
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
        return _chyba(nalada, data_dir, session, tool, prikaz, co_selhalo)

    if event == "PostToolUse" and tool == "Bash":
        if bash_selhal(data.get("tool_response")):
            return _chyba(nalada, data_dir, session, tool, prikaz, "Ten příkaz asi selhal")
        return _uspech(nalada, data_dir, session, prikaz, bool(tool_input.get("run_in_background")))

    if event == "Stop":
        _bezpecne(_spocitej_odpoved, data_dir, session, data.get("transcript_path"))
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
