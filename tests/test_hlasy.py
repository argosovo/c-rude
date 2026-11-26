#!/usr/bin/env python3
"""Hlasy (nářečí a postavy): načítání souborů hlasy/<id>.txt."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))

from hlasy import NAHODNY, ZADNY, nacti_hlasy, popisky_hlasu  # noqa: E402

OSTRAVA = """nazev: Ostrava
popis: po ostravsku – kaj, šak, fajne, synku
pokyn: Mluv po ostravsku: krátké samohlásky, „kaj“, „šak“, „fajne“, „synku“. Nadávky jen v mezích nálady.
poradi: 1
---
# komentář
Pyčo, to sem zas pokazil.
oslava: Fajne, šak to jede!
"""


def zapis(slozka, jmeno, obsah):
    with open(os.path.join(slozka, jmeno), "wb") as f:
        f.write(obsah if isinstance(obsah, bytes) else obsah.encode("utf-8"))


class Nacitani(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.d = self._tmp.name
        zapis(self.d, "ostrava.txt", OSTRAVA)

    def tearDown(self):
        self._tmp.cleanup()

    def test_nacte_hlavicku_a_hlasky(self):
        h = nacti_hlasy(self.d)["ostrava"]
        self.assertEqual((h.id, h.nazev, h.poradi), ("ostrava", "Ostrava", 1))
        self.assertEqual(h.hlasky, ("Pyčo, to sem zas pokazil.",))
        self.assertEqual(h.oslavy, ("Fajne, šak to jede!",))
        self.assertIn("kaj", h.pokyn)

    def test_rozbite_soubory_se_preskoci(self):
        zapis(self.d, "bez-oddelovace.txt", "nazev: X\npokyn: y\nHláška")
        zapis(self.d, "bez-pokynu.txt", "nazev: X\n---\nHláška")
        zapis(self.d, "smeti.txt", b"\x00\xff\xfe")
        zapis(self.d, "prazdny.txt", "")
        zapis(self.d, "jiny.md", OSTRAVA)
        self.assertEqual(list(nacti_hlasy(self.d)), ["ostrava"])

    def test_poradi(self):
        zapis(self.d, "brno.txt", OSTRAVA.replace("Ostrava", "Brno").replace("poradi: 1", "poradi: 0"))
        self.assertEqual(list(nacti_hlasy(self.d)), ["brno", "ostrava"])

    def test_prazdna_a_chybejici_slozka(self):
        with tempfile.TemporaryDirectory() as prazdna:
            self.assertEqual(nacti_hlasy(prazdna), {})
        self.assertEqual(nacti_hlasy(os.path.join(self.d, "neni")), {})

    def test_popisky(self):
        p = popisky_hlasu(self.d)
        self.assertEqual(list(p), [ZADNY, NAHODNY, "ostrava"])
        self.assertEqual(p[ZADNY], "zadny – normální čeština")
        self.assertEqual(p[NAHODNY], "nahodny – každá session jiný hlas")
        self.assertEqual(p["ostrava"], "ostrava – po ostravsku – kaj, šak, fajne, synku")


if __name__ == "__main__":
    unittest.main()
