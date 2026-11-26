#!/usr/bin/env python3
"""Hlasy (nářečí a postavy): načítání souborů hlasy/<id>.txt."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))

from hlasy import NAHODNY, ZADNY, nacti_hlasy, popisky_hlasu  # noqa: E402
from slovnik import sprostost_textu  # noqa: E402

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

    def test_bom_z_poznamkoveho_bloku(self):
        zapis(self.d, "ostrava.txt", "\ufeff".encode("utf-8") + OSTRAVA.encode("utf-8"))
        self.assertEqual(nacti_hlasy(self.d)["ostrava"].nazev, "Ostrava")

    def test_nazev_souboru_musi_byt_cisty_id(self):
        zapis(self.d, "Valassko.txt", OSTRAVA)
        zapis(self.d, "s mezerou.txt", OSTRAVA)
        zapis(self.d, "haná.txt", OSTRAVA)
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


NARECI = ("ostrava", "podkrkonosi", "hradec", "brno", "plzen", "hana")
POSTAVY = ("mistr", "urednik", "babicka", "filozof")
ZAKAZANE = ("cikán", "cigán", "negr", "čmoud", "buzn", "teplouš", "žide")


class Obsah(unittest.TestCase):
    def test_vsechny_hlasy_v_poradi(self):
        self.assertEqual(list(nacti_hlasy()), list(NARECI + POSTAVY))

    def test_pocty_a_urovne(self):
        for id_, h in nacti_hlasy().items():
            nareci = id_ in NARECI
            min_n, min_o, na_uroven, mirnych_oslav = (24, 6, 3, 2) if nareci else (16, 4, 2, 1)
            with self.subTest(id_):
                self.assertGreaterEqual(len(h.hlasky), min_n)
                self.assertGreaterEqual(len(h.oslavy), min_o)
                for u in range(1, 5):
                    self.assertGreaterEqual(sum(sprostost_textu(t) == u for t in h.hlasky), na_uroven, f"úroveň {u}")
                self.assertGreaterEqual(sum(sprostost_textu(t) <= 1 for t in h.oslavy), mirnych_oslav)
                self.assertLessEqual(len(popisky_hlasu()[id_]), 64)
                self.assertTrue(h.pokyn.endswith("Nadávky jen v mezích nálady."))
                self.assertEqual(sprostost_textu(h.pokyn), 0, "pokyn bez sprostých slov")

    def test_nadavka_nemiri_na_ctenare(self):
        # „Ty pyčo, …“ zní jako oslovení čtenáře; hlas nadává na sebe a situaci
        for id_, h in nacti_hlasy().items():
            with self.subTest(id_):
                self.assertFalse(any(t.lower().startswith(("ty pyčo", "ty pičo", "ty kokote", "ty debile"))
                                     for t in h.hlasky + h.oslavy))

    def test_zadne_skupinove_nadavky(self):
        for id_, h in nacti_hlasy().items():
            for zakazane in ZAKAZANE:
                with self.subTest(id_, slovo=zakazane):
                    self.assertFalse(any(zakazane in t.lower() for t in h.hlasky + h.oslavy))


if __name__ == "__main__":
    unittest.main()
