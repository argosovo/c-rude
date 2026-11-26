#!/usr/bin/env python3
"""Testy slovníku: sprostost hlášek podle kořenů, skupiny s humorem, výběr z okna."""
import os
import random
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))

from konfigurace import PROFILY  # noqa: E402
from nadavky import SKUPINY  # noqa: E402
from slovnik import okno, sprostost_textu, vsechny_hlasky, vyber_hlasky  # noqa: E402


class SprostostTextu(unittest.TestCase):
    def test_urovne_podle_korenu(self):
        for text, ocekavano in [
            ("Kurva!", 3),
            ("Píča, to se nepovedlo.", 4),
            ("Do piče, zase!", 4),
            ("Ty pičo, já jsem to zas rozbil.", 4),
            ("Do prdele!", 2),
            ("Ty vole, to snad ne!", 2),
            ("Zasraná chyba!", 3),
            ("Krucinál fagot!", 1),
            ("Sakra práce!", 1),
            ("Do háje!", 1),
            ("Kurva, tak to je sranda.", 3),
            ("To je ale sranda.", 0),
            ("Nevolej mi.", 0),
        ]:
            with self.subTest(text):
                self.assertEqual(sprostost_textu(text), ocekavano)


class Hlasky(unittest.TestCase):
    def test_bez_duplicit(self):
        h = vsechny_hlasky()
        self.assertEqual(len({x.text for x in h}), len(h))

    def test_urovne_v_rozsahu(self):
        self.assertTrue(all(0 <= x.sprostost <= 4 and 0 <= x.humor <= 3 for x in vsechny_hlasky()))

    def test_zadne_vtipy_na_uzivatele(self):
        # „problém je mezi židlí a klávesnicí“ je klasický vtip na uživatele
        zakazane = ("u klávesnice", "mezi židlí")
        self.assertEqual([x.text for x in vsechny_hlasky() if any(z in x.text.lower() for z in zakazane)], [])

    def test_klasika_ma_skoro_vsechno(self):
        self.assertGreaterEqual(len(okno(4, 3)), 500)


class Vyber(unittest.TestCase):
    def test_okno_respektuje_meze(self):
        for s in range(1, 5):
            for hu in range(4):
                with self.subTest(sprostost=s, humor=hu):
                    self.assertTrue(
                        all(max(0, s - 2) <= x.sprostost <= s and x.humor <= hu for x in okno(s, hu))
                    )

    def test_sprostost_0_nic(self):
        self.assertEqual(vyber_hlasky(0, 3), [])

    def test_vyber_z_okna(self):
        rng = random.Random(1)
        povolene = {x.text for x in okno(4, 3)}
        for _ in range(200):
            v = vyber_hlasky(4, 3, rng)
            self.assertTrue(1 <= len(v) <= 3)
            self.assertEqual(len(set(v)), len(v))
            self.assertTrue(set(v) <= povolene)


class NoveHlasky(unittest.TestCase):
    def test_kazda_nalada_ma_aspon_40_hlasek(self):
        for nazev, n in PROFILY.items():
            if n.sprostost > 0:
                with self.subTest(nazev):
                    self.assertGreaterEqual(len(okno(n.sprostost, n.humor)), 40)

    def test_nove_skupiny(self):
        for sk, (humor, mez_min, mez_max, minimum) in {
            "slusne": (0, 0, 1, 40),
            "ironie": (1, 0, 1, 40),
            "suchy-humor": (2, 0, 1, 30),
            "pepr": (2, 2, 2, 40),
        }.items():
            with self.subTest(sk):
                h, texty = SKUPINY[sk]
                self.assertEqual(h, humor)
                self.assertGreaterEqual(len(texty), minimum)
                spatne = [t for t in texty if not mez_min <= sprostost_textu(t) <= mez_max]
                self.assertEqual(spatne, [])


if __name__ == "__main__":
    unittest.main()
