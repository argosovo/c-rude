#!/usr/bin/env python3
"""userConfig v plugin.json: možnosti jsou popisky s metrem a plugin jim rozumí."""
import json
import os
import sys
import unittest

REPO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(REPO, "scripts"))

from konfigurace import PODLE_NALADY, POPISKY, PROFILY, normalizuj_hodnotu  # noqa: E402

with open(os.path.join(REPO, ".claude-plugin", "plugin.json"), encoding="utf-8") as f:
    USER_CONFIG = json.load(f)["userConfig"]


class Manifest(unittest.TestCase):
    def test_pole(self):
        self.assertEqual(set(USER_CONFIG), {"nalada", "sprostost", "ironie", "humor", "konverzace", "reakce", "hlas"})

    def test_kazda_moznost_dava_smysl(self):
        for klic, pole in USER_CONFIG.items():
            for moznost in pole["options"]:
                with self.subTest(klic=klic, moznost=moznost):
                    self.assertLessEqual(len(moznost), 64)
                    if moznost != PODLE_NALADY:
                        self.assertIsNotNone(normalizuj_hodnotu(klic, moznost))
            self.assertIn(pole["default"], pole["options"])

    def test_poradi_moznosti(self):
        self.assertEqual(
            USER_CONFIG["sprostost"]["options"], [PODLE_NALADY] + [POPISKY["sprostost"][str(i)] for i in range(5)]
        )
        for osa in ("ironie", "humor"):
            self.assertEqual(USER_CONFIG[osa]["options"], [PODLE_NALADY] + [POPISKY[osa][str(i)] for i in range(4)])
        self.assertEqual(USER_CONFIG["nalada"]["options"], [POPISKY["nalada"][k] for k in PROFILY])
        self.assertEqual(USER_CONFIG["nalada"]["default"], POPISKY["nalada"]["klasika"])
        self.assertEqual(USER_CONFIG["reakce"]["default"], POPISKY["reakce"]["podle-situace"])
        self.assertEqual(
            USER_CONFIG["hlas"]["options"], list(POPISKY["hlas"].values()),
            "Nový nebo změněný hlas v hlasy/: přidej jeho popisek „<id> – <popis>“ do userConfig.hlas.options "
            "v .claude-plugin/plugin.json (pořadí: zadny, nahodny, hlasy podle poradi).",
        )
        self.assertEqual(USER_CONFIG["hlas"]["default"], POPISKY["hlas"]["zadny"])


class HooksJson(unittest.TestCase):
    def test_mod_i_python_hooky(self):
        with open(os.path.join(REPO, "hooks", "hooks.json"), encoding="utf-8") as f:
            h = json.load(f)
        self.assertEqual(h["modules"], ["./register.tsx"])
        self.assertEqual(set(h["hooks"]), {"SessionStart", "UserPromptSubmit", "PostToolUseFailure", "PostToolUse", "Stop"})


if __name__ == "__main__":
    unittest.main()
