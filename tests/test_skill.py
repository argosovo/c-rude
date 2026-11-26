#!/usr/bin/env python3
"""Příkaz ze skills/nalada/SKILL.md musí projít bashem tak, jak ho Claude Code dosadí.

Claude Code dosadí ${CLAUDE_*} vždy, ale ${user_config.KEY} jen u hodnot, které
má uživatel uložené – jinak zůstane doslova a bash ho nesmí odmítnout.
"""
import os
import re
import subprocess
import sys
import tempfile
import unittest

REPO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
SKILL = os.path.join(REPO, "skills", "nalada", "SKILL.md")
sys.path.insert(0, os.path.join(REPO, "scripts"))

from konfigurace import nacti_projekt  # noqa: E402


def text_skillu() -> str:
    with open(SKILL, encoding="utf-8") as f:
        return f.read()


def prikaz_ze_skillu() -> str:
    return re.search(r"```bash\n(.*?)\n```", text_skillu(), re.S).group(1).strip()


def spust(d: str, user_config: dict, argumenty: str) -> subprocess.CompletedProcess:
    cmd = (
        prikaz_ze_skillu()
        .replace("${CLAUDE_PLUGIN_ROOT}", os.path.realpath(REPO))
        .replace("${CLAUDE_PLUGIN_DATA}", d)
        .replace("${CLAUDE_PROJECT_DIR}", "/p")
        .replace("${CLAUDE_SESSION_ID}", "s1")
        .replace("$ARGUMENTS", argumenty)
    )
    for klic, hodnota in user_config.items():
        cmd = cmd.replace("${user_config." + klic + "}", hodnota)
    return subprocess.run(["bash", "-c", cmd], capture_output=True, text=True)


class PrikazSkillu(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.d = self._tmp.name

    def tearDown(self):
        self._tmp.cleanup()

    def test_bez_ulozenych_hodnot(self):
        out = spust(self.d, {}, "hospoda")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(nacti_projekt(self.d, "/p"), {"nalada": "hospoda"})

    def test_ulozena_jen_nalada(self):
        out = spust(self.d, {"nalada": "slusny"}, "")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("Platí: nálada slusny", out.stdout)

    def test_ulozeno_vsechno(self):
        hodnoty = {"nalada": "hospoda – sprostě i v řeči", "sprostost": "podle nálady",
                   "ironie": "▯▯▯ 0 – žádná", "humor": "podle nálady",
                   "konverzace": "bez-nadavek – ironie a humor bez nadávek",
                   "reakce": "kajicnik – vezme vinu na sebe",
                   "hlas": "ostrava – po ostravsku – kaj, šak, fajne, synku"}
        out = spust(self.d, hodnoty, "")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("ironie: ▯▯▯ 0 – žádná (nastavení pluginu)", out.stdout)
        self.assertIn("konverzace: bez-nadavek – ironie a humor bez nadávek (nastavení pluginu)", out.stdout)
        self.assertIn("reakce: kajicnik – vezme vinu na sebe (nastavení pluginu)", out.stdout)
        self.assertIn("hlas: ostrava – po ostravsku – kaj, šak, fajne, synku (nastavení pluginu)", out.stdout)

    def test_allowed_tools_sedi_na_prikaz(self):
        vzor = re.search(r"^allowed-tools: Bash\((.*) \*\)$", text_skillu(), re.M).group(1)
        self.assertTrue(prikaz_ze_skillu().startswith(vzor + " "))


class Dokumentace(unittest.TestCase):
    """Aktualizace pluginu nesmí smazat uloženou náladu (uninstall maže data)."""

    def test_install_sh_neodinstalovava(self):
        with open(os.path.join(REPO, "install.sh"), encoding="utf-8") as f:
            self.assertNotIn("plugin uninstall", f.read())

    def test_readme_aktualizuje_pres_update(self):
        with open(os.path.join(REPO, "README.md"), encoding="utf-8") as f:
            text = f.read()
        self.assertNotIn("uninstall c-rude@c-rude &&", text)
        self.assertIn("claude plugin update c-rude@c-rude", text)


if __name__ == "__main__":
    unittest.main()
