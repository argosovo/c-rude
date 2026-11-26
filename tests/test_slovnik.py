#!/usr/bin/env python3
"""Testy slovníku: sprostost hlášek podle kořenů, skupiny s humorem, výběr z okna."""
import os
import random
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))

from konfigurace import PROFILY  # noqa: E402
from nadavky import OSLAVY, SKUPINY  # noqa: E402
from pribeh import cilova_sprostost  # noqa: E402
from slovnik import (  # noqa: E402
    KORENY,
    REZIGNACE,
    okno,
    okno_oslav,
    spocitej_nadavky,
    sprostost_textu,
    vsechny_hlasky,
    vyber_hlasky,
    vyber_oslavu,
    vyber_pro_serii,
)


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
            ("Pyčo, to sem zas pokazil.", 4),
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


class PocitaniNadavek(unittest.TestCase):
    def test_pocita_vyskyty_podle_nazvu(self):
        self.assertEqual(spocitej_nadavky("Kurva, kurva! Do prdele, ty vole."), {"kurva": 2, "prdel": 1, "vůl": 1})

    def test_nic(self):
        self.assertEqual(spocitej_nadavky("To je ale sranda."), {})

    def test_koreny_maji_nazev(self):
        self.assertTrue(all(len(k) == 3 for k in KORENY))


class VyberProSerii(unittest.TestCase):
    def test_uroven_podle_serie(self):
        rng = random.Random(2)
        for s, h, d in [(3, 3, 1), (3, 3, 2), (4, 3, 1), (4, 3, 3), (1, 1, 4)]:
            c = cilova_sprostost(s, d)
            for _ in range(50):
                with self.subTest(sprostost=s, humor=h, delka=d):
                    vyber = vyber_pro_serii(s, h, d, rng)
                    self.assertTrue(vyber)
                    self.assertTrue(all(max(0, c - 1) <= sprostost_textu(x) <= c for x in vyber), vyber)

    def test_od_pate_chyby_rezignace(self):
        rng = random.Random(3)
        rez = {x.text for x in vsechny_hlasky() if x.skupina in REZIGNACE}
        for _ in range(50):
            self.assertTrue(set(vyber_pro_serii(3, 3, 5, rng)) <= rez)

    def test_bez_sprostosti_nic(self):
        self.assertEqual(vyber_pro_serii(0, 3, 3), [])


class VlastniHlasky(unittest.TestCase):
    def test_zhruba_tretina_vlastnich(self):
        rng = random.Random(5)
        v = [vyber_pro_serii(4, 3, 1, rng, vlastni=["Vlastní, sakra."]) for _ in range(300)]
        self.assertTrue(70 <= sum(x == ["Vlastní, sakra."] for x in v) <= 130)

    def test_jen_strop(self):
        rng = random.Random(6)
        v = [vyber_pro_serii(3, 3, 1, rng, vlastni=["Kurva, vlastní."]) for _ in range(100)]
        self.assertNotIn(["Kurva, vlastní."], v)
        v = [vyber_pro_serii(4, 0, 1, rng, vlastni=["Vlastní bez nadávky."]) for _ in range(100)]
        self.assertIn(["Vlastní bez nadávky."], v)

    def test_bez_sprostosti_zadne_vlastni_nadavky(self):
        self.assertEqual(vyber_pro_serii(0, 3, 1, random.Random(7), vlastni=["Ahoj."]), [])

    def test_vlastni_oslava_i_bez_sprostosti(self):
        rng = random.Random(8)
        self.assertIn("Ha!", {vyber_oslavu(0, 3, rng, vlastni=["Ha!"]) for _ in range(50)})
        self.assertNotIn("Kurva, ha!", {vyber_oslavu(1, 1, rng, vlastni=["Kurva, ha!"]) for _ in range(50)})


class VyberHlasu(unittest.TestCase):
    def test_zhruba_dve_tretiny_z_hlasu(self):
        rng = random.Random(9)
        hlas = ["Šak to je hovno, synku.", "Kurva, šak to nejede."]
        v = [vyber_pro_serii(4, 3, 1, rng, hlas=hlas) for _ in range(300)]   # c = 2
        self.assertTrue(160 <= sum(x == ["Šak to je hovno, synku."] for x in v) <= 240)

    def test_strop_drzi(self):
        rng = random.Random(10)
        self.assertNotIn(["Pyčo, ne."], [vyber_pro_serii(1, 1, 1, rng, hlas=["Pyčo, ne."]) for _ in range(100)])

    def test_oslava_z_hlasu(self):
        rng = random.Random(11)
        self.assertIn("Fajne!", {vyber_oslavu(2, 2, rng, hlas=["Fajne!"]) for _ in range(30)})

    def test_hlas_pred_rezignaci(self):
        rng = random.Random(12)
        v = [vyber_pro_serii(3, 3, 6, rng, hlas=["Kurva, šak to nejede."]) for _ in range(60)]
        self.assertIn(["Kurva, šak to nejede."], v)


class Oslavy(unittest.TestCase):
    def test_kazda_nalada_ma_aspon_10_oslav(self):
        for nazev, n in PROFILY.items():
            if n.sprostost:
                with self.subTest(nazev):
                    self.assertGreaterEqual(len(okno_oslav(n.sprostost, n.humor)), 10)

    def test_skupiny_oslav(self):
        for sk, (humor, lo, hi, minimum) in {
            "oslava-slusna": (1, 0, 1, 18),
            "oslava-pepr": (2, 2, 2, 12),
            "oslava-sprosta": (2, 3, 4, 15),
        }.items():
            with self.subTest(sk):
                h, texty = OSLAVY[sk]
                self.assertEqual(h, humor)
                self.assertGreaterEqual(len(texty), minimum)
                self.assertEqual([x for x in texty if not lo <= sprostost_textu(x) <= hi], [])

    def test_vyber_oslavy(self):
        self.assertIsNone(vyber_oslavu(0, 3))
        rng = random.Random(4)
        self.assertIn(vyber_oslavu(1, 1, rng), {x.text for x in okno_oslav(1, 1)})

    def test_oslavy_se_nemichaji_s_nadavkami(self):
        oslavy = [x for _, (_, texty) in OSLAVY.items() for x in texty]
        self.assertTrue(set(oslavy).isdisjoint({x.text for x in vsechny_hlasky()}))


if __name__ == "__main__":
    unittest.main()
