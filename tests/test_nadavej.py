#!/usr/bin/env python3
"""Testy hook skriptu nadavej.py.

Spuštění:  python3 -m unittest discover -s tests -v

Hlavní cíl: PostToolUse hook nesmí nadávat na ÚSPĚŠNÝ Bash příkaz jen proto,
že jeho výstup obsahuje slova jako „failed“, „error:“ nebo „exit code“
(nápověda CLI, obsah souborů, git log, grep…). Skutečné chyby chodí
přes PostToolUseFailure, tam se nadávat má vždy.
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

SCRIPT = os.path.join(os.path.dirname(__file__), "..", "scripts", "nadavej.py")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))

from konfigurace import uloz_projekt  # noqa: E402
from slovnik import sprostost_textu  # noqa: E402
from statistika import nacti_udalosti, pricti_den  # noqa: E402


def _cisty_env(env: dict | None) -> dict:
    """Prostředí bez nastavení pluginu z okolí + zadané proměnné."""
    zaklad = {
        k: v
        for k, v in os.environ.items()
        if not k.startswith("CLAUDE_PLUGIN_") and k != "CLAUDE_PROJECT_DIR"
    }
    # neutrální čas (čtvrtek poledne), aby testy nezávisely na tom, kdy běží
    return {**zaklad, "CRUDE_TED": "2026-11-26T12:00:00", **(env or {})}


def run_hook_raw(event: str, vstup: str, env: dict | None = None) -> subprocess.CompletedProcess:
    proc = subprocess.run(
        [sys.executable, SCRIPT, event],
        input=vstup,
        capture_output=True,
        text=True,
        env=_cisty_env(env),
    )
    assert proc.returncode == 0, f"hook skončil s {proc.returncode}: {proc.stderr}"
    return proc


def run_hook(event: str, data: dict, env: dict | None = None) -> dict | None:
    """Spustí hook jako Claude Code: JSON na stdin, JSON (nebo nic) na stdout."""
    out = run_hook_raw(event, json.dumps(data), env).stdout.strip()
    return json.loads(out) if out else None


def ctx_of(out: dict) -> str:
    return out["hookSpecificOutput"]["additionalContext"]


def OPT(**kw) -> dict:
    return {f"CLAUDE_PLUGIN_OPTION_{k.upper()}": v for k, v in kw.items()}


FAIL = {"tool_name": "Bash", "tool_error": "bash: foo: command not found", "session_id": "s1"}


def bash_ok(stdout: str, stderr: str = "") -> dict:
    """PostToolUse payload úspěšného Bash příkazu."""
    return {
        "tool_name": "Bash",
        "tool_input": {"command": "…"},
        "tool_response": {"stdout": stdout, "stderr": stderr, "interrupted": False},
    }


# Reálné výstupy úspěšných příkazů, které dnes hook chybně označil za selhání.
FALSE_POSITIVE_OUTPUTS = {
    "napoveda CLI se slovem 'exit code'": (
        "  --json   Print one machine-readable result line on stdout\n"
        "           instead of the human message (same exit codes; ...)\n"
    ),
    "cat README se slovem 'failed'": (
        "- `PostToolUse` hook pro `Bash` hlídá výstup příkazu (traceback,\n"
        "  `command not found`, `failed`…) a když to smrdí, taky přihodí nadávku.\n"
    ),
    "cat zdrojaku se signalnimi slovy": (
        'signaly = ("command not found", "no such file", "permission denied",\n'
        '           "traceback", "error:", "fatal:", "failed", "exception")\n'
    ),
    "grep na 'error:' ve zdrojacich": (
        "src/api.py:42:    logger.error('request failed: %s', exc)\n"
        "src/api.py:57:    raise ApiError('error: upstream timeout')\n"
    ),
    "git log s commit message": (
        "a1b2c3d Fix failed login redirect\n"
        "d4e5f6a Handle Exception in payment webhook\n"
    ),
    "uspesne testy s vypisem 0 failed": (
        "============ 12 passed, 0 failed, 0 skipped in 0.42s ============\n"
    ),
    "npm install s varovanim": (
        "npm WARN deprecated foo@1.0.0: use bar instead\n"
        "added 120 packages in 3s\n"
    ),
}


class PostToolUseFalsePositives(unittest.TestCase):
    """Úspěšný příkaz s 'podezřelými' slovy ve stdout → hook musí mlčet."""

    def test_uspesny_prikaz_nenadava(self):
        for nazev, stdout in FALSE_POSITIVE_OUTPUTS.items():
            with self.subTest(nazev):
                self.assertIsNone(
                    run_hook("PostToolUse", bash_ok(stdout)),
                    f"Falešný poplach: hook nadával na úspěšný příkaz ({nazev})",
                )

    def test_prazdny_vystup_nenadava(self):
        self.assertIsNone(run_hook("PostToolUse", bash_ok("")))

    def test_jiny_tool_nez_bash_nenadava(self):
        data = bash_ok("Traceback (most recent call last): failed")
        data["tool_name"] = "Read"
        self.assertIsNone(run_hook("PostToolUse", data))


class SkutecneChyby(unittest.TestCase):
    """Na skutečné selhání se nadávat má."""

    def test_post_tool_use_failure_vzdy_nadava(self):
        out = run_hook(
            "PostToolUseFailure",
            {"tool_name": "Bash", "tool_error": "Exit code 127\nbash: foo: command not found"},
        )
        self.assertIsNotNone(out)
        ctx = out["hookSpecificOutput"]["additionalContext"]
        self.assertEqual(out["hookSpecificOutput"]["hookEventName"], "PostToolUseFailure")
        self.assertIn("Tool Bash selhal", ctx)
        self.assertIn("command not found", ctx)

    def test_preruseny_bash_nadava(self):
        data = bash_ok("")
        data["tool_response"]["interrupted"] = True
        self.assertIsNotNone(run_hook("PostToolUse", data))

    def test_chyba_na_stderr_nadava(self):
        # Např. `cmd || true` – exit 0, ale na stderr je skutečná chyba.
        data = bash_ok("", stderr="bash: udelej-mi-kafe: command not found")
        self.assertIsNotNone(run_hook("PostToolUse", data))


class SessionStart(unittest.TestCase):
    def test_posle_pravidlo(self):
        out = run_hook("SessionStart", {})
        self.assertIn("PRAVIDLO CHOVÁNÍ", out["hookSpecificOutput"]["additionalContext"])


class Nalada(unittest.TestCase):
    """Nálada z nastavení pluginu se projeví v hoocích."""

    def test_vypnuto_mlci_pri_chybe(self):
        self.assertIsNone(run_hook("PostToolUseFailure", FAIL, OPT(nalada="vypnuto")))

    def test_vypnuto_mlci_na_startu(self):
        self.assertIsNone(run_hook("SessionStart", {"session_id": "s1"}, OPT(nalada="vypnuto")))

    def test_slusny_neni_sprostsi_nez_sakra(self):
        for _ in range(30):
            ctx = ctx_of(run_hook("PostToolUseFailure", FAIL, OPT(nalada="slusny")))
            self.assertLessEqual(sprostost_textu(ctx), 1, ctx)

    def test_hospoda_mluvi_i_v_konverzaci(self):
        self.assertIn("I v běžné konverzaci", ctx_of(run_hook("SessionStart", {"session_id": "s1"}, OPT(nalada="hospoda"))))


class PametSession(unittest.TestCase):
    """UserPromptSubmit oznámí změnu nálady jednou a pak už jen připomíná."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.d = self._tmp.name
        self.env = {"CLAUDE_PLUGIN_DATA": self.d, "CLAUDE_PROJECT_DIR": "/p"}

    def tearDown(self):
        self._tmp.cleanup()

    def prompt(self, env=None, session="s1"):
        return run_hook("UserPromptSubmit", {"session_id": session}, {**self.env, **(env or {})})

    def test_bez_zmeny_mlci(self):
        run_hook("SessionStart", {"session_id": "s1"}, self.env)
        self.assertIsNone(self.prompt())

    def test_zmena_se_oznami_jednou(self):
        run_hook("SessionStart", {"session_id": "s1"}, self.env)
        self.assertIn("mluv normálně", ctx_of(self.prompt(OPT(nalada="vypnuto"))))
        self.assertIsNone(self.prompt(OPT(nalada="vypnuto")))

    def test_zmena_v_projektu_pak_jen_pripominka(self):
        run_hook("SessionStart", {"session_id": "s1"}, self.env)
        uloz_projekt(self.d, "/p", {"nalada": "hospoda"})
        self.assertIn("nálada hospoda", ctx_of(self.prompt()))
        ctx = ctx_of(self.prompt())
        self.assertIn("c-rude", ctx)
        self.assertNotIn("PRAVIDLO CHOVÁNÍ", ctx)

    def test_nova_session_dostane_pripominku(self):
        uloz_projekt(self.d, "/p", {"nalada": "hospoda"})
        out = self.prompt(session="nova")
        self.assertEqual(out["hookSpecificOutput"]["hookEventName"], "UserPromptSubmit")
        self.assertNotIn("PRAVIDLO CHOVÁNÍ", ctx_of(out))

    def test_projekt_z_cwd(self):
        uloz_projekt(self.d, "/q", {"nalada": "vypnuto"})
        self.assertIsNone(run_hook("PostToolUseFailure", {**FAIL, "cwd": "/q"}, {"CLAUDE_PLUGIN_DATA": self.d}))


NOC = {"CRUDE_TED": "2026-11-26T02:13:00"}
PATEK = {"CRUDE_TED": "2026-11-27T15:00:00"}


class DenniDoba(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.env = {"CLAUDE_PLUGIN_DATA": self._tmp.name, "CLAUDE_PROJECT_DIR": "/p"}

    def tearDown(self):
        self._tmp.cleanup()

    def hook(self, event, data, env=None):
        return run_hook(event, data, {**self.env, **(env or {})})

    def prompt(self, env=None, s="s1"):
        return self.hook("UserPromptSubmit", {"session_id": s}, env)

    def test_zacatek_a_konec_obdobi(self):
        self.assertIn("2:13", ctx_of(self.prompt(NOC)))
        self.assertIsNone(self.prompt(NOC))
        self.assertIn("zpátky k normálnímu tónu", ctx_of(self.prompt()))
        self.assertIsNone(self.prompt())

    def test_zmena_nalady_zrusi_obdobi(self):
        self.prompt(NOC)
        ctx = ctx_of(self.prompt({**NOC, **OPT(nalada="hospoda")}))
        self.assertIn("Nálada se změnila", ctx)
        self.assertIn("2:13", ctx)

    def test_zmena_nalady_prikazem_zrusi_obdobi(self):
        self.assertIn("2:13", ctx_of(self.prompt(NOC)))
        skript = os.path.join(os.path.dirname(SCRIPT), "nalada.py")
        subprocess.run(
            [sys.executable, skript, "--data", self.env["CLAUDE_PLUGIN_DATA"], "--projekt", "/p",
             "--session", "s1", "hospoda"], capture_output=True, text=True, check=True, env=_cisty_env(None),
        )
        self.assertIn("2:13", ctx_of(self.prompt(NOC)))

    def test_patecni_deploy(self):
        self.assertIn("pátek odpoledne", ctx_of(self.hook("PostToolUse", BASH("git push", err=False), PATEK)))
        self.assertIsNone(self.hook("PostToolUse", BASH("git push", err=False), PATEK))
        na_pozadi = BASH("./deploy.sh", err=False, s="s2")
        na_pozadi["tool_input"]["run_in_background"] = True
        self.assertIn("pátek odpoledne", ctx_of(self.hook("PostToolUse", na_pozadi, PATEK)))
        self.assertIsNone(self.hook("PostToolUse", BASH("git push", err=False, s="s3")))

    def test_vypnuto_nic(self):
        self.assertIsNone(self.prompt({**NOC, **OPT(nalada="vypnuto")}))
        self.assertIsNone(self.hook("PostToolUse", BASH("git push", err=False), {**PATEK, **OPT(nalada="vypnuto")}))


class ReakceNaUzivatele(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.d = self._tmp.name
        self.env = {"CLAUDE_PLUGIN_DATA": self.d, "CLAUDE_PROJECT_DIR": "/p"}

    def tearDown(self):
        self._tmp.cleanup()

    def prompt(self, text, env=None):
        return run_hook("UserPromptSubmit", {"session_id": "s1", "prompt": text}, {**self.env, **(env or {})})

    def druhy(self):
        return [u["druh"] for u in nacti_udalosti(self.d)]

    def test_reaguje_nanejvys_jednou_za_5_zprav(self):
        self.assertIn("Uživatel nadává", ctx_of(self.prompt("Kurva, zase to nejde!")))
        self.assertIsNone(self.prompt("Do prdele, pořád nic."))
        self.assertEqual(self.druhy(), ["nadavky_uzivatele", "nadavky_uzivatele"])
        for _ in range(3):
            self.assertIsNone(self.prompt("normální zpráva"))
        self.assertIn("Uživatel nadává", ctx_of(self.prompt("Ty vole, to je hovno.")))

    def test_citace_prikazy_a_mirna_slova(self):
        self.assertIsNone(self.prompt("/c-rude:hlasky pridej Kurva drát"))
        self.assertIsNone(self.prompt("přidej „Kurva drát“"))
        self.assertIsNone(self.prompt("To je blbost."))
        for text in (
            "přidej ‚Kurva drát‘",
            "napiš 'do prdele' do souboru",
            "»Kurva« říká Pepa",
            "  > kurva citace\nok",
            "přidej si do hlášek: Do prdele, zase ten Docker",
            "proč ve slovníku chybí slovo kurva?",
        ):
            with self.subTest(text):
                self.assertIsNone(self.prompt(text))
        self.assertEqual(self.druhy(), [])

    def test_reakce_vypnuta_ale_pocita_se(self):
        self.assertIsNone(self.prompt("Kurva!", OPT(reakce="vypnuto – nereaguje")))
        self.assertEqual(self.druhy(), ["nadavky_uzivatele"])

    def test_nalada_vypnuto(self):
        self.assertIsNone(self.prompt("Kurva!", OPT(nalada="vypnuto")))
        self.assertEqual(self.druhy(), [])


class Hlasy(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.d = self._tmp.name
        self.env = {"CLAUDE_PLUGIN_DATA": self.d, "CLAUDE_PROJECT_DIR": "/p"}

    def tearDown(self):
        self._tmp.cleanup()

    def hook(self, event, data, env=None):
        return run_hook(event, data, {**self.env, **(env or {})})

    def prompt(self, s="s1", env=None):
        return self.hook("UserPromptSubmit", {"session_id": s}, env)

    def test_hlas_v_pravidle_a_reakci(self):
        self.assertIn("Hlas: Ostrava", ctx_of(self.hook("SessionStart", {"session_id": "s1"}, OPT(hlas="ostrava"))))
        self.assertIn("(hlas: Ostrava)", ctx_of(self.hook("PostToolUseFailure", BASH("pytest"), OPT(hlas="ostrava"))))

    def test_zmena_hlasu_se_oznami_jednou(self):
        self.hook("SessionStart", {"session_id": "s2"})
        self.assertIn("Hlas se změnil na Ostrava", ctx_of(self.prompt("s2", OPT(hlas="ostrava"))))
        self.assertIsNone(self.prompt("s2", OPT(hlas="ostrava")))
        self.assertIn("Hlas vypnutý", ctx_of(self.prompt("s2")))

    def test_hlas_z_prikazu_uz_oznameny(self):
        self.hook("SessionStart", {"session_id": "s3"})
        skript = os.path.join(os.path.dirname(SCRIPT), "nalada.py")
        subprocess.run([sys.executable, skript, "--data", self.d, "--projekt", "/p", "--session", "s3", "hlas=ostrava"],
                       capture_output=True, text=True, check=True, env=_cisty_env(None))
        self.assertIsNone(self.prompt("s3"))

    def test_nahodny_drzi_celou_session(self):
        self.hook("SessionStart", {"session_id": "s4"}, OPT(hlas="nahodny"))
        nazvy = set()
        for i in range(5):
            ctx = ctx_of(self.hook("PostToolUseFailure", BASH(f"cmd{i}", s="s4"), OPT(hlas="nahodny")))
            nazvy.add(ctx.rsplit("(hlas: ", 1)[1].split(")")[0])
        self.assertEqual(len(nazvy), 1)
        ctx = ctx_of(self.hook("SessionStart", {"session_id": "s4", "source": "compact"}, OPT(hlas="nahodny")))
        self.assertIn(f"Hlas: {nazvy.pop()}", ctx)

    def test_nahodny_prezije_prikaz_nalada(self):
        ctx = ctx_of(self.hook("SessionStart", {"session_id": "s6"}, OPT(hlas="nahodny")))
        nazev = ctx.split("Hlas: ", 1)[1].split(". ", 1)[0]
        skript = os.path.join(os.path.dirname(SCRIPT), "nalada.py")
        out = subprocess.run(
            [sys.executable, skript, "--data", self.d, "--projekt", "/p", "--session", "s6",
             "--globalni", "hlas=nahodny", "hospoda"],
            capture_output=True, text=True, check=True, env=_cisty_env(None),
        ).stdout
        self.assertIn(f"Hlas: {nazev}", out)
        self.assertNotIn("Hlas se změnil", ctx_of(self.prompt("s6", OPT(hlas="nahodny"))))

    def test_nahodny_bez_dat(self):
        ctx = ctx_of(run_hook("SessionStart", {"session_id": "s5"}, OPT(hlas="nahodny")))
        self.assertIn("Hlas:", ctx)

    def test_slusny_s_ostravou_nenadava_sproste(self):
        for i in range(30):
            ctx = ctx_of(self.hook("PostToolUseFailure", BASH("pytest", s=f"x{i}"), OPT(nalada="slusny", hlas="ostrava")))
            self.assertLessEqual(sprostost_textu(ctx), 1, ctx)


class Odolnost(unittest.TestCase):
    """Hook nesmí spadnout, ani když chybí nebo nejdou zapsat data pluginu."""

    def test_bez_dat(self):
        self.assertIsNone(run_hook("UserPromptSubmit", {"session_id": "s1"}))

    def test_nezapisovatelna_data(self):
        with tempfile.TemporaryDirectory() as d:
            soubor = os.path.join(d, "soubor")
            open(soubor, "w").close()
            env = {"CLAUDE_PLUGIN_DATA": os.path.join(soubor, "pod")}
            self.assertIn("PRAVIDLO CHOVÁNÍ", ctx_of(run_hook("SessionStart", {"session_id": "s1"}, env)))
            self.assertIsNone(run_hook("UserPromptSubmit", {"session_id": "s1"}, env))

    def test_nevalidni_stdin(self):
        self.assertEqual(run_hook_raw("UserPromptSubmit", "{nesmysl").stdout, "")


class RozbityslovnikNespadne(unittest.TestCase):
    """Překlep v nadavky.py (lidi si tam přidávají hlášky) nesmí shodit hooky."""

    def test_syntakticka_chyba_ve_slovniku(self):
        import shutil

        with tempfile.TemporaryDirectory() as d:
            kopie = os.path.join(d, "scripts")
            shutil.copytree(os.path.join(os.path.dirname(SCRIPT)), kopie)
            shutil.copytree(os.path.join(os.path.dirname(SCRIPT), "..", "hlasy"), os.path.join(d, "hlasy"))
            with open(os.path.join(kopie, "nadavky.py"), "a", encoding="utf-8") as f:
                f.write('\n"Kurva, zapomněl jsem čárku" "a uvozovku\n')
            skript = os.path.join(kopie, "nadavej.py")
            for event, data in (
                ("SessionStart", {}),
                ("UserPromptSubmit", {"session_id": "s1"}),
                ("PostToolUseFailure", FAIL),
            ):
                with self.subTest(event):
                    proc = subprocess.run(
                        [sys.executable, skript, event], input=json.dumps(data),
                        capture_output=True, text=True, env=_cisty_env(OPT(hlas="ostrava")),
                    )
                    self.assertEqual(proc.returncode, 0, proc.stderr)
                    if event == "SessionStart":
                        self.assertIn("PRAVIDLO CHOVÁNÍ", proc.stdout)


def BASH(cmd: str, err: bool = True, s: str = "s1") -> dict:
    if err:
        return {"tool_name": "Bash", "tool_input": {"command": cmd}, "tool_error": "exit 1", "session_id": s}
    return {
        "tool_name": "Bash", "tool_input": {"command": cmd}, "session_id": s,
        "tool_response": {"stdout": "ok", "stderr": "", "interrupted": False},
    }


def transcript(cesta: str, odpoved: str) -> str:
    zaznamy = [
        {"type": "user", "message": {"role": "user", "content": "co dál?"}},
        {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "text", "text": odpoved}]}},
    ]
    with open(cesta, "w", encoding="utf-8") as f:
        f.write("\n".join(json.dumps(z, ensure_ascii=False) for z in zaznamy) + "\n")
    return cesta


class PribehSession(unittest.TestCase):
    """Stupňování v sérii, oslava opraveného příkazu, statistika ze Stop hooku."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.d = self._tmp.name
        self.env = {"CLAUDE_PLUGIN_DATA": self.d, "CLAUDE_PROJECT_DIR": "/p"}

    def tearDown(self):
        self._tmp.cleanup()

    def hook(self, event, data, env=None):
        return run_hook(event, data, {**self.env, **(env or {})})

    def test_stupnovani_a_oslava(self):
        c1 = ctx_of(self.hook("PostToolUseFailure", BASH("pytest -q")))
        self.assertNotIn("za sebou", c1)
        c2 = ctx_of(self.hook("PostToolUseFailure", BASH("pytest -q")))
        self.assertIn("už 2. chyba za sebou", c2)
        self.assertIn("po 2 pokusech", ctx_of(self.hook("PostToolUse", BASH("pytest -x", err=False))))
        self.assertIsNone(self.hook("PostToolUse", BASH("pytest -x", err=False)))
        self.assertEqual([u["druh"] for u in nacti_udalosti(self.d)], ["chyba", "chyba", "oslava"])

    def test_roura_neslavi_ani_nenuluje(self):
        self.hook("PostToolUseFailure", BASH("make"))
        self.hook("PostToolUseFailure", BASH("make"))
        self.assertIsNone(self.hook("PostToolUse", BASH("make 2>&1 | tail", err=False)))
        self.assertIn("po 2 pokusech", ctx_of(self.hook("PostToolUse", BASH("make", err=False))))

    def test_grep_bez_nalezu_neni_chyba(self):
        grep = {**BASH("grep -r nic ."), "tool_error": "Exit code 1"}
        self.assertIsNone(self.hook("PostToolUseFailure", grep))
        self.assertEqual(nacti_udalosti(self.d), [])
        self.assertNotIn("za sebou", ctx_of(self.hook("PostToolUseFailure", BASH("pytest"))))

    def test_vlastni_hlaska_se_pouzije(self):
        with open(os.path.join(self.d, "vlastni-hlasky.txt"), "w", encoding="utf-8") as f:
            f.write("Vlastní hláška, sakra.\n")
        kontexty = [ctx_of(self.hook("PostToolUseFailure", BASH("pytest", s=f"v{i}"))) for i in range(30)]
        self.assertTrue(any(c.startswith("Vlastní hláška, sakra.") for c in kontexty))

    def test_jeden_pokus_tichy_reset(self):
        self.hook("PostToolUseFailure", BASH("ls /x"))
        self.assertIsNone(self.hook("PostToolUse", BASH("ls /x", err=False)))
        self.assertNotIn("za sebou", ctx_of(self.hook("PostToolUseFailure", BASH("ls /x"))))

    def test_start_se_zapise(self):
        self.hook("SessionStart", {"session_id": "s1"})
        self.assertEqual([u["druh"] for u in nacti_udalosti(self.d)], ["start"])

    def test_vypnuto_nic_nezapisuje(self):
        vyp = OPT(nalada="vypnuto")
        cesta = transcript(os.path.join(self.d, "t.jsonl"), "Kurva!")
        self.assertIsNone(self.hook("SessionStart", {"session_id": "s1"}, vyp))
        self.assertIsNone(self.hook("PostToolUseFailure", BASH("pytest"), vyp))
        self.assertIsNone(self.hook("PostToolUseFailure", BASH("pytest"), vyp))
        self.assertIsNone(self.hook("PostToolUse", BASH("pytest", err=False), vyp))
        self.assertIsNone(self.hook("Stop", {"session_id": "s1", "transcript_path": cesta}, vyp))
        self.assertEqual(nacti_udalosti(self.d), [])

    def test_stop_pocita_nadavky(self):
        cesta = transcript(os.path.join(self.d, "t.jsonl"), "Kurva! A ```kurva v kódu```.")
        proc = run_hook_raw("Stop", json.dumps({"session_id": "s1", "transcript_path": cesta}), self.env)
        self.assertEqual(proc.stdout, "")
        udalosti = nacti_udalosti(self.d)
        self.assertEqual([(u["druh"], u["slova"], u["celkem"]) for u in udalosti], [("nadavky", {"kurva": 1}, 1)])

    def test_stop_naplanuje_zminku(self):
        pricti_den(self.d, "2026-11-26", 9)   # hook bere čas z CRUDE_TED (čt 26. 11.)
        pricti_den(self.d, "2026-11-20", 23)
        cesta = transcript(os.path.join(self.d, "t.jsonl"), "Kurva, kurva.")
        self.hook("Stop", {"session_id": "s1", "transcript_path": cesta})
        self.assertIn("11. nadávka", ctx_of(self.hook("UserPromptSubmit", {"session_id": "s1"})))
        self.assertIsNone(self.hook("UserPromptSubmit", {"session_id": "s1"}))

    def test_stop_nepocita_stejnou_odpoved_dvakrat(self):
        # jiný Stop hook (např. /goal) pošle Clauda dál: v transcriptu je isMeta zpráva, ne prompt
        cesta = os.path.join(self.d, "t.jsonl")
        zaznamy = [
            {"type": "user", "uuid": "u1", "message": {"role": "user", "content": "co dál?"}},
            {"type": "assistant", "uuid": "a1", "message": {"role": "assistant", "content": [{"type": "text", "text": "Kurva."}]}},
        ]

        def stop():
            with open(cesta, "w", encoding="utf-8") as f:
                f.write("\n".join(json.dumps(z, ensure_ascii=False) for z in zaznamy) + "\n")
            self.hook("Stop", {"session_id": "s1", "transcript_path": cesta})

        stop()
        zaznamy += [
            {"type": "user", "isMeta": True, "uuid": "m1",
             "message": {"role": "user", "content": [{"type": "text", "text": "Stop hook feedback: pokračuj"}]}},
            {"type": "assistant", "uuid": "a2", "message": {"role": "assistant", "content": [{"type": "text", "text": "Do prdele."}]}},
        ]
        stop()
        stop()
        self.assertEqual(
            [u["slova"] for u in nacti_udalosti(self.d) if u["druh"] == "nadavky"], [{"kurva": 1}, {"prdel": 1}]
        )

    def test_beh_na_pozadi_neslavi(self):
        self.hook("PostToolUseFailure", BASH("pytest"))
        self.hook("PostToolUseFailure", BASH("pytest"))
        na_pozadi = BASH("pytest", err=False)
        na_pozadi["tool_input"]["run_in_background"] = True
        self.assertIsNone(self.hook("PostToolUse", na_pozadi))
        self.assertIn("po 2 pokusech", ctx_of(self.hook("PostToolUse", BASH("pytest", err=False))))

    def test_velky_uspesny_prikaz_bez_serie_je_rychly(self):
        import time as _time

        prikaz = "cat <<'EOF'\n" + "echo ahoj svete 123 a dalsi slova\n" * 15000 + "EOF"
        start = _time.monotonic()
        self.assertIsNone(self.hook("PostToolUse", BASH(prikaz, err=False)))
        self.assertLess(_time.monotonic() - start, 0.8)

    def test_stop_bez_transcriptu(self):
        self.assertIsNone(self.hook("Stop", {"session_id": "s1"}))
        self.assertIsNone(self.hook("Stop", {"session_id": "s1", "transcript_path": os.path.join(self.d, "neni")}))
        self.assertEqual(nacti_udalosti(self.d), [])


if __name__ == "__main__":
    unittest.main()
