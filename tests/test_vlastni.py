#!/usr/bin/env python3
"""Vlastní hlášky: soubor v datech pluginu a příkaz /c-rude:hlasky."""
import os
import subprocess
import sys
import tempfile
import unittest

REPO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
SCRIPT = os.path.join(REPO, "scripts", "hlasky.py")
sys.path.insert(0, os.path.join(REPO, "scripts"))

from vlastni import SOUBOR, nacti, pridej, seznam, smaz  # noqa: E402

OBSAH = (
    "# moje hlášky\n\nKurva, zase ten Docker.\noslava: Ha! Docker poražen.\n".encode("utf-8")
    + b"x" * 300 + b"\n" + b"\x00\xff\xfe smeti\n"
)


class Soubor(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.d = self._tmp.name
        self.cesta = os.path.join(self.d, SOUBOR)
        with open(self.cesta, "wb") as f:
            f.write(OBSAH)

    def tearDown(self):
        self._tmp.cleanup()

    def test_nacti_ignoruje_smeti(self):
        self.assertEqual(nacti(self.d), (["Kurva, zase ten Docker."], ["Ha! Docker poražen."]))

    def test_bez_souboru(self):
        self.assertEqual(nacti(None), ([], []))
        self.assertEqual(nacti(os.path.join(self.d, "neni")), ([], []))

    def test_pridej(self):
        pridej(self.d, "Sakra, Docker.")
        pridej(self.d, "Hurá, Docker.", oslava=True)
        self.assertEqual(seznam(self.d)[-2:], [(3, False, "Sakra, Docker."), (4, True, "Hurá, Docker.")])

    def test_pridej_do_noveho_souboru(self):
        with tempfile.TemporaryDirectory() as d:
            pridej(d, "Sakra.")
            self.assertEqual(nacti(d), (["Sakra."], []))

    def test_neplatne(self):
        for spatne in ("a\nb", "x" * 201, "  "):
            with self.subTest(spatne[:10]):
                self.assertRaises(ValueError, pridej, self.d, spatne)

    def test_smaz(self):
        self.assertEqual(smaz(self.d, 1), "Kurva, zase ten Docker.")
        with open(self.cesta, encoding="utf-8", errors="replace") as f:
            self.assertIn("# moje hlášky", f.read())
        self.assertEqual(nacti(self.d), ([], ["Ha! Docker poražen."]))
        self.assertRaises(ValueError, smaz, self.d, 9)


def cli(*args) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, SCRIPT, *args], capture_output=True, text=True)


class Prikaz(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.d = self._tmp.name
        self.base = ["--data", self.d, "--projekt", "/p", "--globalni", "nalada=slusny"]

    def tearDown(self):
        self._tmp.cleanup()

    def test_prazdny_vypis(self):
        out = cli(*self.base)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("Zatím žádné vlastní hlášky.", out.stdout)
        self.assertIn(SOUBOR, out.stdout)

    def test_pridej_vypis_smaz(self):
        self.assertEqual(cli(*self.base, "pridej", "Kurva,", "zase", "Docker.").returncode, 0)
        self.assertEqual(cli(*self.base, "pridej", "oslava", "Hurá!").returncode, 0)
        out = cli(*self.base).stdout
        self.assertIn("1. Kurva, zase Docker.  (sprostost 3) – v aktuální náladě se nepoužije", out)
        self.assertIn("2. Hurá!  (sprostost 0, oslava)", out)
        self.assertNotIn("2. Hurá!  (sprostost 0, oslava) –", out)
        self.assertEqual(cli(*self.base, "smaz", "1").returncode, 0)
        self.assertEqual(nacti(self.d), ([], ["Hurá!"]))

    def test_okolni_uvozovky_se_odstrani(self):
        self.assertEqual(cli(*self.base, "pridej", '"vařit kafe"').returncode, 0)
        self.assertEqual(cli(*self.base, "pridej", "oslava", "'Hurá!'").returncode, 0)
        self.assertEqual(nacti(self.d), (["vařit kafe"], ["Hurá!"]))

    def test_chyby(self):
        self.assertEqual(cli(*self.base, "smaz", "9").returncode, 2)
        self.assertEqual(cli(*self.base, "smaz", "x").returncode, 2)
        self.assertEqual(cli(*self.base, "pridej").returncode, 2)
        self.assertEqual(cli("--data", "${CLAUDE_PLUGIN_DATA}", "pridej", "Sakra.").returncode, 1)


class PrikazSkillu(unittest.TestCase):
    """Příkaz ze skills/hlasky/SKILL.md projde bashem i s nedosazeným ${user_config.*}."""

    def test_projde_bashem(self):
        import re

        with open(os.path.join(REPO, "skills", "hlasky", "SKILL.md"), encoding="utf-8") as f:
            text = f.read()
        prikaz = re.search(r"```bash\n(.*?)\n```", text, re.S).group(1).strip()
        vzor = re.search(r"^allowed-tools: Bash\((.*) \*\)$", text, re.M).group(1)
        self.assertTrue(prikaz.startswith(vzor + " "))
        self.assertIn("jednoduchých uvozovek", text)
        with tempfile.TemporaryDirectory() as d:
            cmd = (
                prikaz.replace("${CLAUDE_PLUGIN_ROOT}", os.path.realpath(REPO))
                .replace("${CLAUDE_PLUGIN_DATA}", d)
                .replace("${CLAUDE_PROJECT_DIR}", "/p")
                .replace("$ARGUMENTS", "pridej 'Kurva (zase); \"Docker\"'")
            )
            out = subprocess.run(["bash", "-c", cmd], capture_output=True, text=True)
            self.assertEqual(out.returncode, 0, out.stderr)
            self.assertEqual(nacti(d), (['Kurva (zase); "Docker"'], []))


if __name__ == "__main__":
    unittest.main()
