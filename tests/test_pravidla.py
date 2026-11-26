#!/usr/bin/env python3
"""Testy textů, které plugin posílá Claudovi podle nálady."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))

from konfigurace import PROFILY, Nalada  # noqa: E402
from pravidla import (  # noqa: E402
    POJISTKY,
    oznameni_zmeny,
    popis,
    pravidlo_session,
    pripominka,
    reakce_na_chybu,
)

P = PROFILY


class Popis(unittest.TestCase):
    def test_popis(self):
        self.assertEqual(
            popis(P["hospoda"]), "nálada hospoda: sprostost 3/4, ironie 2/3, humor 3/3, konverzace naplno"
        )


class PravidloSession(unittest.TestCase):
    def test_klasika(self):
        r = pravidlo_session(P["klasika"])
        self.assertIn("PRAVIDLO CHOVÁNÍ", r)
        self.assertIn("Kurva", r)
        self.assertIn(POJISTKY, r)
        self.assertIn("Mimo chyby mluv normálně.", r)

    def test_vypnuto_nic(self):
        self.assertIsNone(pravidlo_session(P["vypnuto"]))

    def test_slusny_bez_sprostych_prikladu(self):
        r = pravidlo_session(P["slusny"])
        self.assertIn("Sakra", r)
        self.assertIn("nic sprostšího", r)
        self.assertNotIn("Kurva", r)
        self.assertNotIn("Píča", r)

    def test_bez_sprostosti_jen_ironie(self):
        self.assertIn("bez nadávek", pravidlo_session(Nalada("x", 0, 2, 0, "vypnuto")))

    def test_konverzace_bez_nadavek(self):
        r = pravidlo_session(P["kamarad"])
        self.assertIn("I v běžné konverzaci", r)
        self.assertIn("nadávky si nech na chyby", r)

    def test_konverzace_naplno(self):
        r = pravidlo_session(P["hospoda"])
        self.assertIn("I v běžné konverzaci", r)
        self.assertIn("včetně nadávek", r)
        self.assertIn(popis(P["hospoda"]), r)

    def test_kazda_nalada_obsahuje_pojistky(self):
        for nazev, n in P.items():
            if not n.vypnuta:
                with self.subTest(nazev):
                    self.assertIn(POJISTKY, pravidlo_session(n))


class ReakceNaChybu(unittest.TestCase):
    def test_klasika_s_hlaskou(self):
        r = reakce_na_chybu(P["klasika"], ["Kurva!"], "Tool Bash selhal: exit 1")
        self.assertTrue(r.startswith("Kurva!"))
        self.assertIn("Tool Bash selhal: exit 1", r)
        self.assertIn("pak chybu oprav", r)

    def test_bez_sprostosti(self):
        r = reakce_na_chybu(Nalada("x", 0, 2, 1, "vypnuto"), [], "Tool Bash selhal")
        self.assertIn("bez nadávek", r)
        self.assertIn("ironick", r)

    def test_vypnuto_nic(self):
        self.assertIsNone(reakce_na_chybu(P["vypnuto"], [], "x"))


class Pripominka(unittest.TestCase):
    def test_hospoda(self):
        r = pripominka(P["hospoda"])
        self.assertNotIn("\n", r)
        self.assertIn("c-rude", r)
        self.assertIn("nálada hospoda", r)
        self.assertIn("jen v textu odpovědi", r)

    def test_bez_konverzace_nic(self):
        self.assertIsNone(pripominka(P["klasika"]))
        self.assertIsNone(pripominka(P["vypnuto"]))


class OznameniZmeny(unittest.TestCase):
    def test_vypnuto(self):
        r = oznameni_zmeny(P["vypnuto"])
        self.assertIn("vypnuto", r)
        self.assertIn("mluv normálně", r)

    def test_nova_nalada_obsahuje_pravidlo(self):
        self.assertIn(pravidlo_session(P["hospoda"]), oznameni_zmeny(P["hospoda"]))


if __name__ == "__main__":
    unittest.main()
