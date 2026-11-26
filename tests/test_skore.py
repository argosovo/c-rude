#!/usr/bin/env python3
"""Testy příkazu /c-rude:skore (scripts/skore.py a skills/skore/SKILL.md)."""
import os
import re
import subprocess
import sys
import tempfile
import unittest

REPO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
SCRIPT = os.path.join(REPO, "scripts", "skore.py")
SKILL = os.path.join(REPO, "skills", "skore", "SKILL.md")
sys.path.insert(0, os.path.join(REPO, "scripts"))

from statistika import nacti_udalosti, zapis_udalost  # noqa: E402


def cli(*args) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, SCRIPT, *args], capture_output=True, text=True)


class Skore(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.d = self._tmp.name
        zapis_udalost(self.d, "nadavky", session="s", slova={"kurva": 2}, celkem=2)

    def tearDown(self):
        self._tmp.cleanup()

    def test_vypis(self):
        out = cli("--data", self.d)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("2 nadávky (2× kurva)", out.stdout)

    def test_smazani_chce_potvrzeni(self):
        out = cli("--data", self.d, "smaz")
        self.assertEqual(out.returncode, 2)
        self.assertIn("smaz --ano", out.stdout + out.stderr)
        self.assertEqual(len(nacti_udalosti(self.d)), 1)

    def test_smazani(self):
        out = cli("--data", self.d, "smaz", "--ano")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("Statistika smazána.", out.stdout)
        self.assertEqual(nacti_udalosti(self.d), [])

    def test_nedosazena_data(self):
        out = cli("--data", "${CLAUDE_PLUGIN_DATA}")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("Zatím žádná statistika.", out.stdout)
        self.assertEqual(cli("--data", "", "smaz", "--ano").returncode, 1)


class PrikazSkillu(unittest.TestCase):
    def text(self) -> str:
        with open(SKILL, encoding="utf-8") as f:
            return f.read()

    def prikaz(self) -> str:
        return re.search(r"```bash\n(.*?)\n```", self.text(), re.S).group(1).strip()

    def test_projde_bashem(self):
        with tempfile.TemporaryDirectory() as d:
            zapis_udalost(d, "chyba", session="s", tool="Bash", klic="pytest", serie=1)
            cmd = (
                self.prikaz()
                .replace("${CLAUDE_PLUGIN_ROOT}", os.path.realpath(REPO))
                .replace("${CLAUDE_PLUGIN_DATA}", d)
                .replace("$ARGUMENTS", "")
            )
            out = subprocess.run(["bash", "-c", cmd], capture_output=True, text=True)
            self.assertEqual(out.returncode, 0, out.stderr)
            self.assertIn("1 chyba", out.stdout)

    def test_allowed_tools_sedi_na_prikaz(self):
        vzor = re.search(r"^allowed-tools: Bash\((.*) \*\)$", self.text(), re.M).group(1)
        self.assertTrue(self.prikaz().startswith(vzor + " "))


if __name__ == "__main__":
    unittest.main()
