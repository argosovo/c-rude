#!/usr/bin/env python3
"""Testy příběhu session: klíč příkazu, série chyb, cílová úroveň sprostosti."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))

from pribeh import (  # noqa: E402
    Serie,
    cilova_sprostost,
    exit_kod,
    je_falesna_chyba,
    je_slozeny,
    klic_prikazu,
    vyhodnot_uspech,
    zaznamenej_chybu,
)


class KlicPrikazu(unittest.TestCase):
    def test_priklady(self):
        for prikaz, klic in [
            ("pytest tests/x.py -k y", "pytest"),
            ("python3 -m unittest discover -s tests", "python3 -m unittest"),
            ("python -m pytest -x", "python -m pytest"),
            ("npm test", "npm test"),
            ("npm run build -- --watch", "npm run build"),
            ("make", "make"),
            ("make check", "make check"),
            ("cd /x && FOO=1 sudo timeout 30 pytest -q", "pytest"),
            ("time env A=b cargo test --release", "cargo test"),
            ("python3 scripts/x.py a", "python3 scripts/x.py"),
            ("node build.js", "node build.js"),
            ("pytest 2>&1 | tail -5", "pytest"),
            ("", ""),
            ("echo 'neuzavřená", "echo"),
            ("cd x", "cd"),
        ]:
            with self.subTest(prikaz):
                self.assertEqual(klic_prikazu(prikaz), klic)

    def test_slozene_prikazy(self):
        for prikaz, slozeny in [
            ("pytest 2>&1 | tail", True),
            ("pytest; echo", True),
            ("pytest || true", True),
            ("cd x && pytest", False),
            ("pytest && echo ok", False),
            ("echo 'a|b'", False),
            ("echo 'neuzavřená | x", False),
        ]:
            with self.subTest(prikaz):
                self.assertEqual(je_slozeny(prikaz), slozeny)


class FalesneChyby(unittest.TestCase):
    def test_grep_a_spol(self):
        for prikaz, err, ocek in [
            ("grep -r foo src", "Exit code 1", True),
            ("cat x | grep foo", "Exit code 1", True),
            ("grep foo", "Exit code 2\ngrep: x: No such file", False),
            ("diff a b", "Exit code 1\n< x\n> y", True),
            ("[ -f x ]", "Exit code 1", True),
            ("make && grep x y", "Exit code 1", True),
            ("pytest", "Exit code 1", False),
            ("grep x", "", False),
            ("sudo rg foo", "Exit code 1", True),
        ]:
            with self.subTest(prikaz):
                self.assertEqual(je_falesna_chyba(prikaz, err), ocek)

    def test_exit_kod(self):
        self.assertEqual(exit_kod("Exit code 123\nFile…"), 123)
        self.assertIsNone(exit_kod("nic"))


class SerieChyb(unittest.TestCase):
    def setUp(self):
        s = zaznamenej_chybu(Serie(), "pytest", 1000.0)
        self.s = zaznamenej_chybu(s, "pytest", 1100.0)

    def test_pocita_chyby_a_klice(self):
        self.assertEqual((self.s.delka, self.s.klice), (2, {"pytest": 2}))

    def test_vyprsi_po_10_minutach(self):
        self.assertEqual(zaznamenej_chybu(self.s, "pytest", 1100.0 + 601).delka, 1)

    def test_chyba_bez_klice(self):
        s = zaznamenej_chybu(self.s, None, 1200.0)
        self.assertEqual((s.delka, s.klice), (3, {"pytest": 2}))

    def test_oslava_po_dvou_pokusech(self):
        self.assertEqual(vyhodnot_uspech(self.s, "pytest", 1200.0), (Serie(), 2))

    def test_jiny_prikaz_nic(self):
        self.assertEqual(vyhodnot_uspech(self.s, "ls", 1200.0), (self.s, 0))

    def test_jeden_pokus_tichy_reset(self):
        s1 = zaznamenej_chybu(Serie(), "make", 1000.0)
        self.assertEqual(vyhodnot_uspech(s1, "make", 1010.0), (Serie(), 0))

    def test_uspech_po_vyprseni(self):
        self.assertEqual(vyhodnot_uspech(self.s, "pytest", 1100.0 + 601), (Serie(), 0))

    def test_serializace(self):
        self.assertEqual(Serie.z_dict(self.s.do_dict()), self.s)
        self.assertEqual(Serie.z_dict({"delka": "x"}), Serie())
        self.assertEqual(Serie.z_dict(None), Serie())
        self.assertEqual(Serie.z_dict({"delka": 1, "posledni_chyba": 5.0, "klice": {"a": "x"}}), Serie())


class CilovaSprostost(unittest.TestCase):
    def test_stupnovani(self):
        self.assertEqual([cilova_sprostost(4, d) for d in (1, 2, 3, 9)], [2, 3, 4, 4])
        self.assertEqual([cilova_sprostost(3, d) for d in (1, 2, 3)], [1, 2, 3])
        self.assertEqual([cilova_sprostost(1, d) for d in (1, 5)], [1, 1])
        self.assertEqual(cilova_sprostost(0, 3), 0)


if __name__ == "__main__":
    unittest.main()
