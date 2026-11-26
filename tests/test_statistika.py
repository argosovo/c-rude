#!/usr/bin/env python3
"""Testy statistiky: deník událostí, nadávky z transcriptu, denní součty, zmínky, skóre."""
import json
import os
import sys
import tempfile
import time
import unittest
from datetime import datetime

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))

from slovnik import spocitej_nadavky  # noqa: E402
from statistika import (  # noqa: E402
    cisty_prompt,
    milnik,
    nacti_udalosti,
    naplanuj_zminku,
    odstran_kod,
    pricti_den,
    skore,
    sklonuj,
    smaz,
    text_odpovedi,
    vezmi_zminku,
    zapis_udalost,
)

T = datetime(2026, 11, 26, 12, 0)


def user(text):
    return {"type": "user", "message": {"role": "user", "content": text}}


def assistant(blok):
    return {"type": "assistant", "message": {"role": "assistant", "content": [blok]}}


def zapis_transcript(cesta, zaznamy, balast_bajtu=0):
    with open(cesta, "w", encoding="utf-8") as f:
        if balast_bajtu:
            radek = json.dumps(assistant({"type": "text", "text": "Hovno " + "x" * 1000})) + "\n"
            for _ in range(balast_bajtu // len(radek) + 1):
                f.write(radek)
        for z in zaznamy:
            f.write(json.dumps(z, ensure_ascii=False) + "\n")


TRANSCRIPT = [
    user("starší dotaz"),
    assistant({"type": "text", "text": "Hovno."}),
    user("ahoj"),
    assistant({"type": "thinking", "thinking": "kurva kurva"}),
    assistant({"type": "text", "text": "Kurva, nejde to. ```kurva v kódu``` a `prdel`"}),
    assistant({"type": "tool_use", "name": "Bash", "input": {"command": "echo kurva"}}),
    {"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "content": "kurva"}]}},
    {"type": "user", "isMeta": True, "message": {"role": "user", "content": [{"type": "text", "text": "kurva"}]}},
    assistant({"type": "text", "text": "Do prdele."}),
    {"type": "api-request-blob", "message": {"role": "assistant", "content": [{"type": "text", "text": "kurva kurva"}]}},
]


class Denik(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.d = self._tmp.name

    def tearDown(self):
        self._tmp.cleanup()

    def test_zapis_a_poskozeny_radek(self):
        zapis_udalost(self.d, "chyba", ted=datetime(2026, 11, 26, 9, 30), session="s1", tool="Bash", klic="pytest", serie=1)
        with open(os.path.join(self.d, "statistika", "2026-11.jsonl"), "a") as f:
            f.write("{useknutý\n")
        udalosti = nacti_udalosti(self.d)
        self.assertEqual([u["druh"] for u in udalosti], ["chyba"])
        self.assertEqual(udalosti[0]["klic"], "pytest")

    def test_nezapisovatelna_data(self):
        soubor = os.path.join(self.d, "soubor")
        open(soubor, "w").close()
        zapis_udalost(os.path.join(soubor, "pod"), "start")
        zapis_udalost(None, "start")
        self.assertEqual(nacti_udalosti(None), [])

    def test_smaz(self):
        zapis_udalost(self.d, "start", session="s")
        pricti_den(self.d, "2026-11-26", 1)
        smaz(self.d)
        self.assertEqual(nacti_udalosti(self.d), [])
        self.assertEqual(pricti_den(self.d, "2026-11-26", 1), (0, 1, None))


class Transcript(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.d = self._tmp.name

    def tearDown(self):
        self._tmp.cleanup()

    def test_jen_text_posledni_odpovedi_bez_kodu(self):
        cesta = os.path.join(self.d, "t.jsonl")
        zapis_transcript(cesta, TRANSCRIPT)
        self.assertEqual(spocitej_nadavky(text_odpovedi(cesta)), {"kurva": 1, "prdel": 1})

    def test_chybejici_soubor(self):
        self.assertEqual(text_odpovedi(os.path.join(self.d, "neni.jsonl")), "")

    def test_obri_transcript(self):
        cesta = os.path.join(self.d, "velky.jsonl")
        zapis_transcript(cesta, TRANSCRIPT[2:], balast_bajtu=30_000_000)
        start = time.monotonic()
        self.assertEqual(spocitej_nadavky(text_odpovedi(cesta)), {"kurva": 1, "prdel": 1})
        self.assertLess(time.monotonic() - start, 1.0)

    def test_odstran_kod(self):
        self.assertEqual(odstran_kod("a ```b``` c `d` e"), "a  c  e")


class DenniSoucty(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.d = self._tmp.name

    def tearDown(self):
        self._tmp.cleanup()

    def test_soucty_a_rekord(self):
        self.assertEqual(pricti_den(self.d, "2026-11-20", 23), (0, 23, None))
        self.assertEqual(pricti_den(self.d, "2026-11-26", 9), (0, 9, 23))
        self.assertEqual(pricti_den(self.d, "2026-11-26", 2), (9, 11, 23))

    def test_poskozeny_soubor(self):
        pricti_den(self.d, "2026-11-20", 23)
        with open(os.path.join(self.d, "statistika", "denni.json"), "w") as f:
            f.write("{nesmysl")
        self.assertEqual(pricti_den(self.d, "2026-11-26", 1), (0, 1, None))

    def test_milniky(self):
        self.assertEqual(
            [milnik(9, 11), milnik(11, 12), milnik(99, 130), milnik(240, 310), milnik(0, 9), milnik(24, 26)],
            [10, None, 100, 300, None, 25],
        )


class Zminky(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.d = self._tmp.name

    def tearDown(self):
        self._tmp.cleanup()

    def test_milnik_a_rekord_jednou_za_den(self):
        naplanuj_zminku(self.d, "2026-11-26", 9, 11, 23)
        z = vezmi_zminku(self.d)
        self.assertIn("11. nadávka", z)
        self.assertIsNone(vezmi_zminku(self.d))
        naplanuj_zminku(self.d, "2026-11-26", 23, 24, 23)
        self.assertIn("nový denní rekord", vezmi_zminku(self.d))
        naplanuj_zminku(self.d, "2026-11-26", 26, 27, 23)
        self.assertIsNone(vezmi_zminku(self.d))

    def test_po_prekonani_rekordu_se_stary_nehlasi(self):
        naplanuj_zminku(self.d, "2026-11-26", 23, 24, 23)
        vezmi_zminku(self.d)
        naplanuj_zminku(self.d, "2026-11-26", 24, 25, 23)
        z = vezmi_zminku(self.d)
        self.assertIn("25. nadávka", z)
        self.assertNotIn("rekord je 23", z)

    def test_zminka_z_jineho_dne_propadne(self):
        naplanuj_zminku(self.d, "2026-11-26", 9, 11, 23)
        self.assertIsNone(vezmi_zminku(self.d, dnes="2026-11-27"))
        self.assertIsNone(vezmi_zminku(self.d, dnes="2026-11-26"))

    def test_zminka_ze_stejneho_dne_dojde(self):
        naplanuj_zminku(self.d, "2026-11-26", 9, 11, 23)
        self.assertIn("11. nadávka", vezmi_zminku(self.d, dnes="2026-11-26"))

    def test_prvni_den_bez_rekordu(self):
        naplanuj_zminku(self.d, "2026-11-27", 3, 4, None)
        self.assertIsNone(vezmi_zminku(self.d))

    def test_bez_dat(self):
        naplanuj_zminku(None, "2026-11-26", 9, 11, 23)
        self.assertIsNone(vezmi_zminku(None))


def u(druh, kdy, session, **pole):
    return {"t": kdy.isoformat(timespec="seconds"), "druh": druh, "session": session, **pole}


UDALOSTI = [
    u("nadavky", datetime(2026, 11, 10, 8, 0), "s9", slova={"sakra": 1}, celkem=1),
    u("chyba", datetime(2026, 11, 24, 14, 0), "s0", tool="Bash", klic="make", serie=1),
    u("nadavky", datetime(2026, 11, 24, 14, 1), "s0", slova={"kurva": 9}, celkem=9),
    u("start", datetime(2026, 11, 26, 9, 0), "s1"),
    u("chyba", datetime(2026, 11, 26, 9, 30), "s1", tool="Bash", klic="pytest", serie=1),
    u("chyba", datetime(2026, 11, 26, 9, 31), "s1", tool="Bash", klic="pytest", serie=2),
    u("nadavky", datetime(2026, 11, 26, 9, 31), "s1", slova={"kurva": 2, "prdel": 1}, celkem=3),
    u("oslava", datetime(2026, 11, 26, 9, 40), "s1", klic="pytest", pokusu=2),
    u("chyba", datetime(2026, 11, 26, 10, 17), "s1", tool="Edit", klic=None, serie=1),
    u("nadavky", datetime(2026, 11, 26, 10, 20), "s1", slova={"prdel": 2}, celkem=2),
]


class Skore(unittest.TestCase):
    def test_vypis(self):
        out = skore(UDALOSTI, T)
        self.assertIn("5 nadávek (3× prdel, 2× kurva), 3 chyby, 1 oslava", out)
        self.assertIn("nejdelší série: 2 chyby (pytest, 09:31)", out)
        self.assertIn("nejdéle bez chyby 46 min", out)
        self.assertIn("14 nadávek, 4 chyby, 1 oslava", out)
        self.assertIn("15 nadávek od 10. 11.", out)
        self.assertIn("nejsprostší den: út 24. 11. (9)", out)
        self.assertTrue(out.startswith("Dnes     "))

    def test_prazdne(self):
        self.assertEqual(skore([], T), "Zatím žádná statistika.")

    def test_nadavky_uzivatele(self):
        ty = u("nadavky_uzivatele", datetime(2026, 11, 26, 11, 0), "s1", slova={"kurva": 4}, celkem=4)
        out = skore(UDALOSTI + [ty], T)
        self.assertIn("1 oslava · ty: 4 nadávky", out)
        self.assertIn("5 nadávek (3× prdel, 2× kurva)", out)  # Claudovy se nemíchají s tvými
        self.assertIn("14 nadávek, 4 chyby, 1 oslava · ty: 4 nadávky", out)
        self.assertTrue(out.splitlines()[-1].endswith("· ty: 4 nadávky"))
        self.assertNotIn("ty:", skore(UDALOSTI, T))

    def test_cisty_prompt(self):
        self.assertEqual(
            cisty_prompt('přidej „Kurva drát“ a "do prdele" a `píča`\n> kurva\nok'), "přidej  a  a \nok"
        )

    def test_sklonovani(self):
        self.assertEqual(
            [sklonuj(n, ("chyba", "chyby", "chyb")) for n in (1, 3, 5, 0)],
            ["1 chyba", "3 chyby", "5 chyb", "0 chyb"],
        )


if __name__ == "__main__":
    unittest.main()
