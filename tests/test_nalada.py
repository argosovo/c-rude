#!/usr/bin/env python3
"""Testy CLI pro příkaz /c-rude:nalada (scripts/nalada.py)."""
import os
import subprocess
import sys
import tempfile
import unittest

SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts", "nalada.py")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))

from konfigurace import PROFILY, nacti_oznamenou, nacti_projekt, uloz_projekt  # noqa: E402
from pravidla import popis  # noqa: E402


def cli(*args, cwd=None) -> subprocess.CompletedProcess:
    env = {k: v for k, v in os.environ.items() if not k.startswith("CLAUDE_PLUGIN_")}
    return subprocess.run(
        [sys.executable, SCRIPT, *args], capture_output=True, text=True, env=env, cwd=cwd
    )


class Nalada(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.d = self._tmp.name
        self.base = ["--data", self.d, "--projekt", "/p", "--session", "s1"]

    def tearDown(self):
        self._tmp.cleanup()

    def test_vypis_stavu(self):
        out = cli(*self.base)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn(popis(PROFILY["klasika"]), out.stdout)
        self.assertIn("sprostost: ▮▮▮▮ 4 – vulgární (výchozí)", out.stdout)
        self.assertIn("reakce: podle-situace – kajícník nebo parťák (výchozí)", out.stdout)
        self.assertIn("dlazdic", out.stdout)

    def test_vypis_s_nastavenim_pluginu(self):
        out = cli(*self.base, "--globalni", "nalada=hospoda;ironie=${user_config.ironie}")
        self.assertIn("sprostost: ▮▮▮▯ 3 – sprostá (kurva) (nastavení pluginu)", out.stdout)
        self.assertIn("ironie: ▮▮▯ 2 – sarkastická (nastavení pluginu)", out.stdout)

    def test_nastav_naladu(self):
        out = cli(*self.base, "hospoda")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(nacti_projekt(self.d, "/p"), {"nalada": "hospoda"})
        self.assertEqual(nacti_oznamenou(self.d, "s1"), PROFILY["hospoda"])
        self.assertIn(popis(PROFILY["hospoda"]), out.stdout)
        self.assertIn("PRAVIDLO CHOVÁNÍ", out.stdout)

    def test_osa_projektu_ve_vypisu(self):
        cli(*self.base, "hospoda")
        cli(*self.base, "ironie=0")
        self.assertIn("ironie: ▯▯▯ 0 – žádná (projekt)", cli(*self.base).stdout)

    def test_diakritika(self):
        cli(*self.base, "Slušný")
        self.assertEqual(nacti_projekt(self.d, "/p"), {"nalada": "slusny"})

    def test_nastav_osy(self):
        cli(*self.base, "slusny")
        out = cli(*self.base, "ironie=3", "sprostost=1")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(nacti_projekt(self.d, "/p"), {"nalada": "slusny", "ironie": "3", "sprostost": "1"})

    def test_reakce_pro_projekt(self):
        out = cli(*self.base, "reakce=partak")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(nacti_projekt(self.d, "/p"), {"reakce": "partak"})
        self.assertIn("reakce: partak – nadává s tebou na situaci (projekt)", cli(*self.base).stdout)
        self.assertEqual(cli(*self.base, "reakce=hospoda").returncode, 2)

    def test_hlas_pro_projekt(self):
        self.assertEqual(cli(*self.base, "hlas=ostrava").returncode, 0)
        self.assertEqual(nacti_projekt(self.d, "/p"), {"hlas": "ostrava"})
        self.assertIn("hlas: ostrava – po ostravsku", cli(*self.base).stdout)
        self.assertEqual(cli(*self.base, "hlas=blbost").returncode, 2)

    def test_vypnuto(self):
        self.assertIn("mluv normálně", cli(*self.base, "vypnuto").stdout)

    def test_zpet(self):
        cli(*self.base, "hospoda")
        out = cli(*self.base, "zpet")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(nacti_projekt(self.d, "/p"), {})
        self.assertEqual(nacti_oznamenou(self.d, "s1"), PROFILY["klasika"])

    def test_neplatny_vstup_nic_nezmeni(self):
        uloz_projekt(self.d, "/p", {"nalada": "kamarad"})
        for spatne in (["blbost"], ["sprostost=9"], ["hospoda", "ironie=1"], ["barva=modra"]):
            with self.subTest(spatne):
                out = cli(*self.base, *spatne)
                self.assertEqual(out.returncode, 2)
                self.assertIn("slusny", out.stdout + out.stderr)
        self.assertEqual(nacti_projekt(self.d, "/p"), {"nalada": "kamarad"})

    def test_bez_dat_nejde_ulozit(self):
        out = cli("--data", "${CLAUDE_PLUGIN_DATA}", "--projekt", "/p", "hospoda")
        self.assertEqual(out.returncode, 1)
        self.assertIn("Nemám kam uložit", out.stdout + out.stderr)

    def test_bez_dat_vypis_funguje(self):
        out = cli("--data", "", "--projekt", "/p")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn(popis(PROFILY["klasika"]), out.stdout)

    def test_projekt_z_cwd(self):
        proj = os.path.join(self.d, "proj")
        os.mkdir(proj)
        out = cli("--data", self.d, "--projekt", "", "kamarad", cwd=proj)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(nacti_projekt(self.d, proj), {"nalada": "kamarad"})

    def test_nedosazeny_projekt_bere_cwd(self):
        proj = os.path.join(self.d, "proj2")
        os.mkdir(proj)
        cli("--data", self.d, "--projekt", "${CLAUDE_PROJECT_DIR}", "hospoda", cwd=proj)
        self.assertEqual(nacti_projekt(self.d, proj), {"nalada": "hospoda"})


if __name__ == "__main__":
    unittest.main()
