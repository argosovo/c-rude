#!/usr/bin/env python3
"""JSON API pro panel /nadavky (scripts/panel.py)."""
import json
import os
import subprocess
import sys
import tempfile
import unittest

SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts", "panel.py")


def cli(*args) -> subprocess.CompletedProcess:
    env = {k: v for k, v in os.environ.items() if not k.startswith("CLAUDE_PLUGIN_")}
    return subprocess.run([sys.executable, SCRIPT, *args], capture_output=True, text=True, env=env)


def stav(*args) -> dict:
    out = cli("stav", *args)
    return json.loads(out.stdout)


class Panel(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.d = self._tmp.name

    def tearDown(self):
        self._tmp.cleanup()

    def uloz(self, vrstva: dict) -> dict:
        out = cli("uloz-projekt", "--data", self.d, "--projekt", "/p", json.dumps(vrstva, ensure_ascii=False))
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        return json.loads(out.stdout)

    def test_stav(self):
        s = stav("--globalni", "nalada=hospoda – sprostě i v řeči", "--data", self.d, "--projekt", "/p")
        self.assertEqual(s["vsude"]["nalada"]["nazev"], "hospoda")
        self.assertEqual(s["projekt"]["nalada"]["sprostost"], 3)
        self.assertFalse(s["ma_projekt"])
        self.assertTrue(s["ma_data"])
        self.assertEqual(s["profily"]["slusny"]["sprostost"], 1)
        self.assertEqual(list(s["profily"]), ["vypnuto", "slusny", "klasika", "kamarad", "hospoda", "dlazdic"])
        self.assertEqual(s["popisky"]["sprostost"]["3"], "▮▮▮▯ 3 – sprostá (kurva)")
        self.assertEqual(s["maxima"]["humor"], 3)
        self.assertEqual(s["podle_nalady"], "podle nálady")
        self.assertEqual(s["reakce_moznosti"][0], "podle-situace")
        self.assertEqual(s["konverzace"], ["vypnuto", "bez-nadavek", "naplno"])
        self.assertEqual(s["vsude"]["reakce"], "podle-situace")
        self.assertEqual(s["vsude"]["hlas"], "zadny")
        self.assertEqual(s["vsude"]["zdroj_hlasu"], "výchozí")
        self.assertEqual(s["hlas_moznosti"][:3], ["zadny", "nahodny", "ostrava"])

    def test_uloz_projekt_nahradi_vrstvu(self):
        s = self.uloz({"nalada": "slusny", "ironie": "3", "reakce": "partak"})
        self.assertEqual(s["vrstva_projektu"], {"nalada": "slusny", "ironie": "3", "reakce": "partak"})
        self.assertTrue(s["ma_projekt"])
        self.assertEqual(s["projekt"]["nalada"]["ironie"], 3)
        self.assertEqual(s["projekt"]["reakce"], "partak")
        self.assertEqual(s["vsude"]["nalada"]["nazev"], "klasika")
        self.assertEqual(self.uloz({"hlas": "ostrava"})["projekt"]["hlas"], "ostrava")
        self.assertEqual(self.uloz({"ironie": "1"})["vrstva_projektu"], {"ironie": "1"})
        self.assertEqual(self.uloz({})["vrstva_projektu"], {})

    def test_chyby(self):
        out = cli("uloz-projekt", "--data", self.d, "--projekt", "/p", '{"sprostost": "9"}')
        self.assertEqual(out.returncode, 2)
        self.assertIn("chyba", json.loads(out.stdout))
        self.assertEqual(cli("uloz-projekt", "--data", "${CLAUDE_PLUGIN_DATA}", "{}").returncode, 1)
        self.assertEqual(cli("uloz-projekt", "--data", self.d, "nejson").returncode, 2)
        self.assertEqual(cli("uloz-projekt", "--data", self.d, "[1, 2]").returncode, 2)

    def test_hole_a_nedosazene_hodnoty(self):
        s = stav("--globalni", "nalada=slusny;ironie=${user_config.ironie};sprostost=3")
        self.assertEqual(s["vsude"]["nalada"]["sprostost"], 3)
        self.assertEqual(s["vsude"]["nalada"]["ironie"], 1)

    def test_ukazka(self):
        t = json.loads(cli("ukazka", "4", "3").stdout)["text"]
        self.assertIsInstance(t, str)
        self.assertGreater(len(t), 0)
        self.assertIsNone(json.loads(cli("ukazka", "0", "3").stdout)["text"])

    def test_bez_argumentu_nespadne(self):
        out = cli("stav")
        self.assertEqual(out.returncode, 0, out.stderr)
        s = json.loads(out.stdout)
        self.assertNotIn("chyba", s)
        self.assertFalse(s["ma_data"])


class Fixture(unittest.TestCase):
    """hooks/stav-fixture.ts (data pro testy TypeScriptu) odpovídá skutečnému výstupu."""

    def test_fixture_odpovida_panel_py(self):
        cesta = os.path.join(os.path.dirname(SCRIPT), "..", "hooks", "stav-fixture.ts")
        with open(cesta, encoding="utf-8") as f:
            text = f.read()
        fixture = json.loads(text.split("export const STAV: Stav = ", 1)[1])
        self.assertEqual(fixture, json.loads(cli("stav", "--globalni", "").stdout))


if __name__ == "__main__":
    unittest.main()
