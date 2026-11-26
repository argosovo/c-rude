#!/usr/bin/env python3
"""Testy textů, které plugin posílá Claudovi podle nálady."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))

from konfigurace import PROFILY, Nalada  # noqa: E402
from pravidla import (  # noqa: E402
    POJISTKY,
    komentar_deploye,
    konec_obdobi,
    poznamka_obdobi,
    oslava,
    oznameni_zmeny,
    oznameni_zmeny_hlasu,
    popis,
    pravidlo_session,
    pripominka,
    reakce_na_chybu,
    reakce_na_uzivatele,
    zminka,
)
from hlasy import hlas_podle_id  # noqa: E402
from slovnik import sprostost_textu  # noqa: E402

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


class Serie(unittest.TestCase):
    def test_prvni_chyba_mirne(self):
        r = reakce_na_chybu(P["hospoda"], ["Sakra."], "Tool Bash selhal", serie=1)
        self.assertLessEqual(sprostost_textu(r), 1, r)
        self.assertNotIn("za sebou", r)

    def test_treti_chyba_na_strop(self):
        r = reakce_na_chybu(P["hospoda"], ["Kurva!"], "Tool Bash selhal", serie=3)
        self.assertIn("už 3. chyba za sebou", r)
        self.assertIn("Kurva", r)

    def test_bez_sprostosti_pritvrdi_ironie(self):
        r = reakce_na_chybu(Nalada("x", 0, 2, 0, "vypnuto"), [], "Tool Bash selhal", serie=2)
        self.assertIn("ironie může přitvrdit", r)


class Oslava(unittest.TestCase):
    def test_s_hlaskou(self):
        r = oslava(P["hospoda"], "No konečně, do prdele!", 3)
        self.assertTrue(r.startswith("No konečně, do prdele!"))
        self.assertIn("po 3 pokusech", r)
        self.assertIn(popis(P["hospoda"]), r)

    def test_bez_sprostosti(self):
        self.assertIn("bez nadávek", oslava(Nalada("x", 0, 2, 1, "vypnuto"), None, 2))

    def test_vypnuto(self):
        self.assertIsNone(oslava(P["vypnuto"], "x", 2))


class DenniDoba(unittest.TestCase):
    def test_poznamka(self):
        from datetime import datetime

        noc = datetime(2026, 11, 26, 2, 13)
        r = poznamka_obdobi(P["klasika"], "noc", noc)
        self.assertIn("2:13", r)
        self.assertIn("reakce na chyby a oslavy", r)
        self.assertIn("i v běžné řeči", poznamka_obdobi(P["hospoda"], "noc", noc))
        self.assertIsNone(poznamka_obdobi(P["vypnuto"], "noc", noc))
        for o in ("pondelni-rano", "patecni-odpoledne", "vikend"):
            self.assertTrue(poznamka_obdobi(P["klasika"], o, noc).startswith("[c-rude]"))

    def test_konec_a_deploy(self):
        self.assertIn("zpátky k normálnímu tónu", konec_obdobi(P["klasika"]))
        self.assertIn("pátek odpoledne", komentar_deploye(P["klasika"]))
        self.assertIsNone(konec_obdobi(P["vypnuto"]))
        self.assertIsNone(komentar_deploye(P["vypnuto"]))


class ReakceNaUzivatele(unittest.TestCase):
    def test_podle_situace(self):
        r = reakce_na_uzivatele(P["hospoda"], "podle-situace")
        self.assertTrue(r.startswith("[c-rude] Uživatel nadává."))
        self.assertIn("kajícník", r)
        self.assertIn("parťák", r)
        self.assertIn("nikdy na uživatele", r)

    def test_radostna_nadavka(self):
        for styl in ("podle-situace", "kajicnik", "partak", "uklidnovac"):
            with self.subTest(styl):
                self.assertIn("radost", reakce_na_uzivatele(P["hospoda"], styl))

    def test_bez_nadavek(self):
        self.assertIn("bez nadávek", reakce_na_uzivatele(P["hospoda"], "uklidnovac"))
        self.assertIn("bez nadávek", reakce_na_uzivatele(Nalada("x", 0, 2, 1, "vypnuto"), "partak"))

    def test_vypnuto(self):
        self.assertIsNone(reakce_na_uzivatele(P["hospoda"], "vypnuto"))
        self.assertIsNone(reakce_na_uzivatele(P["vypnuto"], "partak"))


class Hlas(unittest.TestCase):
    O = hlas_podle_id("ostrava")

    def test_pravidlo_s_hlasem(self):
        self.assertIn("Hlas: Ostrava", pravidlo_session(P["klasika"], self.O))
        self.assertIn("jinak mluv normálně", pravidlo_session(P["klasika"], self.O))
        self.assertIn("i v běžné řeči", pravidlo_session(P["hospoda"], self.O))
        self.assertNotIn("Hlas:", pravidlo_session(P["klasika"]))

    def test_reakce_s_hlasem(self):
        self.assertIn("(hlas: Ostrava)", reakce_na_chybu(P["klasika"], ["Pyčo!"], "Tool Bash selhal", 1, self.O))
        self.assertIn("(hlas: Ostrava)", oslava(P["klasika"], "Fajne!", 2, self.O))
        self.assertIn("(hlas: Ostrava)", reakce_na_uzivatele(P["hospoda"], "partak", self.O))
        self.assertIn("(hlas: Ostrava)", pripominka(P["hospoda"], self.O))

    def test_oznameni_zmeny_hlasu(self):
        self.assertIn("Hlas vypnutý", oznameni_zmeny_hlasu(None))
        self.assertIn("Hlas se změnil na Ostrava", oznameni_zmeny_hlasu(self.O))
        self.assertIn("jinak mluv normálně", oznameni_zmeny_hlasu(self.O, P["klasika"]))
        self.assertIn("i v běžné řeči", oznameni_zmeny_hlasu(self.O, P["hospoda"]))
        self.assertIn("Hlas: Ostrava", oznameni_zmeny(P["hospoda"], self.O))


class Zminka(unittest.TestCase):
    def test_milnik_s_rekordem(self):
        r = zminka(10, 23, False)
        self.assertIn("10. nadávka", r)
        self.assertIn("rekord je 23", r)

    def test_novy_rekord(self):
        self.assertIn("nový denní rekord", zminka(24, 23, True))

    def test_bez_rekordu(self):
        self.assertNotIn("rekord", zminka(10, None, False))


if __name__ == "__main__":
    unittest.main()
