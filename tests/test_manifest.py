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
        self.assertEqual(set(USER_CONFIG), {"nalada", "sprostost", "ironie", "humor", "konverzace", "reakce"})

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


if __name__ == "__main__":
    unittest.main()
