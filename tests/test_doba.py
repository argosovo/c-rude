#!/usr/bin/env python3
"""Denní doba: období podle místního času a poznání deploye."""
import os
import sys
import unittest
from datetime import datetime

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))

from doba import je_deploy, obdobi  # noqa: E402


def D(den, hodina, minuta=0):
    return datetime(2026, 11, den, hodina, minuta)  # 23 po, 26 čt, 27 pá, 28 so, 29 ne


class Obdobi(unittest.TestCase):
    def test_hranice(self):
        for ted, ocek in [
            (D(26, 2, 13), "noc"), (D(26, 12), None), (D(23, 7), "pondelni-rano"), (D(23, 11), None),
            (D(27, 13), "patecni-odpoledne"), (D(27, 12, 59), None), (D(27, 23, 30), "noc"),
            (D(28, 10), "vikend"), (D(29, 4), "noc"), (D(28, 5), "vikend"), (D(26, 23), "noc"),
            (D(26, 4, 59), "noc"), (D(26, 5), None),
        ]:
            with self.subTest(ted):
                self.assertEqual(obdobi(ted), ocek)


class Deploy(unittest.TestCase):
    def test_prikazy(self):
        for prikaz, ocek in [
            ("git push origin main", True), ("npm run deploy", True), ("./deploy.sh prod", True),
            ("make deploy", True), ("kubectl apply -f x.yaml", True), ("terraform apply", True),
            ("git status", False), ("npm test", False), ("echo deploy", False),
            ("git push 2>&1 | tail", True), ("", False),
            ("git commit -m x && git push", True), ("firebase deploy", True), ("vercel deploy --prod", True),
            ("npx wrangler deploy", True), ("gcloud app deploy", True), ("cat deploy.log", False),
            ("grep deploy README.md", False),
        ]:
            with self.subTest(prikaz):
                self.assertEqual(je_deploy(prikaz), ocek)


if __name__ == "__main__":
    unittest.main()
