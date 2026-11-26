#!/usr/bin/env python3
"""Testy konfigurace nálad: profily, vrstvy nastavení, úložiště projektu a session."""
import os
import sys
import tempfile
import time
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))

from konfigurace import (  # noqa: E402
    POPISKY,
    PROFILY,
    Nalada,
    globalni_z_env,
    nacti_oznamenou,
    nacti_projekt,
    nacti_stav_session,
    normalizuj_hodnotu,
    popisek,
    spocitej_hlas,
    spocitej_reakci,
    smaz_projekt,
    spocitej,
    uklid_sessions,
    uloz_oznamenou,
    uloz_projekt,
    uloz_stav_session,
)

K = PROFILY["klasika"]


class Profily(unittest.TestCase):
    def test_bez_nastaveni_plati_klasika(self):
        self.assertEqual(
            spocitej({}, {}),
            (
                Nalada("klasika", 4, 0, 3, "vypnuto"),
                {"sprostost": "výchozí", "ironie": "výchozí", "humor": "výchozí", "konverzace": "výchozí"},
            ),
        )

    def test_hodnoty_profilu(self):
        self.assertEqual(
            PROFILY,
            {
                "vypnuto": Nalada("vypnuto", 0, 0, 0, "vypnuto"),
                "slusny": Nalada("slusny", 1, 1, 1, "vypnuto"),
                "klasika": Nalada("klasika", 4, 0, 3, "vypnuto"),
                "kamarad": Nalada("kamarad", 2, 2, 2, "bez-nadavek"),
                "hospoda": Nalada("hospoda", 3, 2, 3, "naplno"),
                "dlazdic": Nalada("dlazdic", 4, 3, 3, "naplno"),
            },
        )
        self.assertEqual(list(PROFILY), ["vypnuto", "slusny", "klasika", "kamarad", "hospoda", "dlazdic"])

    def test_vypnuta(self):
        self.assertTrue(PROFILY["vypnuto"].vypnuta)
        self.assertFalse(PROFILY["slusny"].vypnuta)
        self.assertFalse(Nalada("x", 0, 1, 0, "vypnuto").vypnuta)


class Normalizace(unittest.TestCase):
    def test_platne_hodnoty(self):
        self.assertEqual(normalizuj_hodnotu("nalada", "Slušný"), "slusny")
        self.assertEqual(normalizuj_hodnotu("nalada", "DLAŽDIČ"), "dlazdic")
        self.assertEqual(normalizuj_hodnotu("nalada", " kamarád "), "kamarad")
        self.assertEqual(normalizuj_hodnotu("konverzace", "bez nadávek"), "bez-nadavek")
        self.assertEqual(normalizuj_hodnotu("sprostost", "4"), "4")
        self.assertEqual(normalizuj_hodnotu("ironie", "0"), "0")

    def test_neplatne_hodnoty(self):
        self.assertIsNone(normalizuj_hodnotu("sprostost", "5"))
        self.assertIsNone(normalizuj_hodnotu("ironie", "4"))
        self.assertIsNone(normalizuj_hodnotu("humor", "x"))
        self.assertIsNone(normalizuj_hodnotu("sprostost", "-1"))
        self.assertIsNone(normalizuj_hodnotu("nalada", "podle nálady"))
        self.assertIsNone(normalizuj_hodnotu("nalada", "abc"))
        self.assertIsNone(normalizuj_hodnotu("ironie", "${user_config.ironie}"))
        self.assertIsNone(normalizuj_hodnotu("neznamy_klic", "1"))
        self.assertIsNone(normalizuj_hodnotu("konverzace", ""))

    def test_globalni_z_env(self):
        self.assertEqual(
            globalni_z_env({"CLAUDE_PLUGIN_OPTION_NALADA": "hospoda", "CLAUDE_PLUGIN_OPTION_IRONIE": "1", "PATH": "x"}),
            {"nalada": "hospoda", "ironie": "1"},
        )


class Vrstvy(unittest.TestCase):
    def test_nalada_pluginu_prebije_vychozi(self):
        self.assertEqual(spocitej({"nalada": "hospoda"}, {})[0], Nalada("hospoda", 3, 2, 3, "naplno"))

    def test_osa_projektu_prepise_jen_sebe(self):
        n, z = spocitej({"nalada": "hospoda"}, {"ironie": "0"})
        self.assertEqual(n, Nalada("hospoda", 3, 0, 3, "naplno"))
        self.assertEqual(z["ironie"], "projekt")
        self.assertEqual(z["sprostost"], "nastavení pluginu")

    def test_nalada_projektu_prepise_osy_pluginu(self):
        self.assertEqual(spocitej({"nalada": "hospoda", "ironie": "3"}, {"nalada": "slusny"})[0], PROFILY["slusny"])

    def test_osa_ve_stejne_vrstve_prepise_naladu(self):
        self.assertEqual(spocitej({"nalada": "hospoda", "ironie": "0"}, {})[0], Nalada("hospoda", 3, 0, 3, "naplno"))

    def test_neplatne_hodnoty_se_ignoruji(self):
        n, z = spocitej({"nalada": "abc", "sprostost": "9", "konverzace": "podle nálady", "humor": "${user_config.humor}"}, {})
        self.assertEqual(n, K)
        self.assertEqual(set(z.values()), {"výchozí"})


class Projekty(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.d = self._tmp.name

    def tearDown(self):
        self._tmp.cleanup()

    def test_uloz_a_nacti_s_normalizaci_cesty(self):
        uloz_projekt(self.d, "/a/b/", {"nalada": "hospoda"})
        self.assertEqual(nacti_projekt(self.d, "/a/b"), {"nalada": "hospoda"})

    def test_osa_zachova_naladu(self):
        uloz_projekt(self.d, "/a/b", {"nalada": "hospoda"})
        self.assertEqual(uloz_projekt(self.d, "/a/b", {"ironie": "0"}), {"nalada": "hospoda", "ironie": "0"})
        self.assertEqual(nacti_projekt(self.d, "/a/b"), {"nalada": "hospoda", "ironie": "0"})

    def test_nalada_smaze_osy_projektu(self):
        uloz_projekt(self.d, "/a/b", {"nalada": "hospoda", "ironie": "0"})
        uloz_projekt(self.d, "/a/b", {"nalada": "slusny"})
        self.assertEqual(nacti_projekt(self.d, "/a/b"), {"nalada": "slusny"})

    def test_projekty_se_nemichaji(self):
        uloz_projekt(self.d, "/a/b", {"nalada": "hospoda"})
        uloz_projekt(self.d, "/c", {"nalada": "slusny"})
        self.assertEqual(nacti_projekt(self.d, "/a/b"), {"nalada": "hospoda"})
        self.assertEqual(nacti_projekt(self.d, "/c"), {"nalada": "slusny"})

    def test_smaz_projekt(self):
        uloz_projekt(self.d, "/a/b", {"nalada": "hospoda"})
        smaz_projekt(self.d, "/a/b")
        self.assertEqual(nacti_projekt(self.d, "/a/b"), {})

    def test_zadne_docasne_soubory(self):
        uloz_projekt(self.d, "/a/b", {"nalada": "hospoda"})
        uloz_projekt(self.d, "/a/b", {"ironie": "1"})
        self.assertEqual(sorted(os.listdir(self.d)), ["projekty.json"])

    def test_poskozeny_soubor(self):
        with open(os.path.join(self.d, "projekty.json"), "w") as f:
            f.write("{nesmysl")
        self.assertEqual(nacti_projekt(self.d, "/a/b"), {})
        uloz_projekt(self.d, "/a/b", {"nalada": "kamarad"})
        self.assertEqual(nacti_projekt(self.d, "/a/b"), {"nalada": "kamarad"})

    def test_spatne_typy_v_souboru(self):
        with open(os.path.join(self.d, "projekty.json"), "w") as f:
            f.write('{"/a/b": ["hospoda"], "/c": {"nalada": 5}}')
        self.assertEqual(nacti_projekt(self.d, "/a/b"), {})
        self.assertEqual(nacti_projekt(self.d, "/c"), {})

    def test_bez_data_dir(self):
        self.assertEqual(nacti_projekt(None, "/a/b"), {})
        self.assertEqual(nacti_projekt(os.path.join(self.d, "neni"), "/a/b"), {})

    def test_vytvori_chybejici_slozku(self):
        sub = os.path.join(self.d, "nova", "data")
        uloz_projekt(sub, "/a/b", {"nalada": "hospoda"})
        self.assertEqual(nacti_projekt(sub, "/a/b"), {"nalada": "hospoda"})


class Sessions(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.d = self._tmp.name

    def tearDown(self):
        self._tmp.cleanup()

    def test_roundtrip(self):
        uloz_oznamenou(self.d, "abc-123", K)
        self.assertEqual(nacti_oznamenou(self.d, "abc-123"), K)

    def test_neznama_session(self):
        self.assertIsNone(nacti_oznamenou(self.d, "neznama"))
        self.assertIsNone(nacti_oznamenou(None, "neznama"))

    def test_nebezpecne_id_zustane_ve_sessions(self):
        uloz_oznamenou(self.d, "abc-123", K)
        uloz_oznamenou(self.d, "../../x", K)
        self.assertEqual(sorted(os.listdir(os.path.join(self.d, "sessions"))), ["______x.json", "abc-123.json"])
        self.assertEqual(nacti_oznamenou(self.d, "../../x"), K)

    def test_poskozeny_soubor_session(self):
        uloz_oznamenou(self.d, "abc-123", K)
        with open(os.path.join(self.d, "sessions", "abc-123.json"), "w") as f:
            f.write("[]")
        self.assertIsNone(nacti_oznamenou(self.d, "abc-123"))

    def test_bez_data_dir_nespadne(self):
        uloz_oznamenou(None, "x", K)
        uklid_sessions(None)

    def test_nezapisovatelna_slozka_nespadne(self):
        soubor = os.path.join(self.d, "soubor")
        open(soubor, "w").close()
        uloz_oznamenou(os.path.join(soubor, "pod"), "x", K)

    def test_uklid_stare_session(self):
        uloz_oznamenou(self.d, "stara", K)
        uloz_oznamenou(self.d, "cerstva", K)
        stara = os.path.join(self.d, "sessions", "stara.json")
        pred_8_dny = time.time() - 8 * 86400
        os.utime(stara, (pred_8_dny, pred_8_dny))
        uklid_sessions(self.d, max_dni=7)
        self.assertEqual(os.listdir(os.path.join(self.d, "sessions")), ["cerstva.json"])


class PopiskyAReakce(unittest.TestCase):
    def test_popisky_s_metrem(self):
        self.assertEqual(normalizuj_hodnotu("sprostost", "▮▮▮▯ 3 – sprostá (kurva)"), "3")
        self.assertEqual(normalizuj_hodnotu("nalada", "hospoda – sprostě i v řeči"), "hospoda")
        self.assertEqual(normalizuj_hodnotu("konverzace", "bez-nadavek – ironie a humor bez nadávek"), "bez-nadavek")
        self.assertEqual(normalizuj_hodnotu("reakce", "partak – nadává s tebou na situaci"), "partak")
        self.assertEqual(normalizuj_hodnotu("sprostost", "3"), "3")
        self.assertIsNone(normalizuj_hodnotu("sprostost", "podle nálady"))
        self.assertIsNone(normalizuj_hodnotu("reakce", "hospoda"))

    def test_popisek(self):
        self.assertEqual(popisek("sprostost", 4), "▮▮▮▮ 4 – vulgární")
        self.assertEqual(popisek("nalada", "x"), "x")

    def test_reakce_vrstvy(self):
        self.assertEqual(spocitej_reakci({}, {}), ("podle-situace", "výchozí"))
        self.assertEqual(
            spocitej_reakci({"reakce": "kajicnik – vezme vinu na sebe"}, {}), ("kajicnik", "nastavení pluginu")
        )
        self.assertEqual(
            spocitej_reakci({"reakce": "kajicnik – vezme vinu na sebe"}, {"reakce": "partak"}), ("partak", "projekt")
        )

    def test_reakce_nemeni_naladu(self):
        self.assertEqual(spocitej({"reakce": "partak"}, {})[0], PROFILY["klasika"])

    def test_nalada_projektu_nemaze_reakci(self):
        with tempfile.TemporaryDirectory() as d:
            uloz_projekt(d, "/p", {"reakce": "partak"})
            uloz_projekt(d, "/p", {"nalada": "hospoda"})
            self.assertEqual(nacti_projekt(d, "/p"), {"nalada": "hospoda", "reakce": "partak"})


class Hlas(unittest.TestCase):
    def test_hodnoty(self):
        self.assertEqual(normalizuj_hodnotu("hlas", "ostrava – po ostravsku – kaj, šak, fajne, synku"), "ostrava")
        self.assertEqual(normalizuj_hodnotu("hlas", "nahodny"), "nahodny")
        self.assertEqual(normalizuj_hodnotu("hlas", "zadny – normální čeština"), "zadny")
        self.assertIsNone(normalizuj_hodnotu("hlas", "neexistuje"))

    def test_vrstvy(self):
        self.assertEqual(spocitej_hlas({}, {}), ("zadny", "výchozí"))
        self.assertEqual(spocitej_hlas({"hlas": "ostrava"}, {}), ("ostrava", "nastavení pluginu"))
        self.assertEqual(spocitej_hlas({"hlas": "ostrava"}, {"hlas": "zadny"}), ("zadny", "projekt"))
        self.assertEqual(spocitej_hlas({"hlas": "zmizely"}, {}), ("zadny", "výchozí"))

    def test_nalada_projektu_nemaze_hlas(self):
        with tempfile.TemporaryDirectory() as d:
            uloz_projekt(d, "/p", {"hlas": "ostrava"})
            uloz_projekt(d, "/p", {"nalada": "hospoda"})
            self.assertEqual(nacti_projekt(d, "/p"), {"nalada": "hospoda", "hlas": "ostrava"})

    def test_popisky_hlasu_v_konfiguraci(self):
        self.assertEqual(list(POPISKY["hlas"])[:2], ["zadny", "nahodny"])
        self.assertIn("ostrava", POPISKY["hlas"])


class StavSession(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.d = self._tmp.name

    def tearDown(self):
        self._tmp.cleanup()

    def test_stary_plochy_format(self):
        import json
        from dataclasses import asdict

        os.makedirs(os.path.join(self.d, "sessions"))
        with open(os.path.join(self.d, "sessions", "old.json"), "w") as f:
            json.dump(asdict(K), f)
        self.assertEqual(nacti_oznamenou(self.d, "old"), K)
        self.assertEqual(nacti_stav_session(self.d, "old")["serie"], None)

    def test_oznamena_zachova_serii(self):
        uloz_stav_session(self.d, "s", {"nalada": None, "serie": {"delka": 2}})
        uloz_oznamenou(self.d, "s", K)
        self.assertEqual(nacti_stav_session(self.d, "s")["serie"], {"delka": 2})
        self.assertEqual(nacti_oznamenou(self.d, "s"), K)

    def test_bez_dat(self):
        self.assertEqual(nacti_stav_session(None, "s"), {"nalada": None, "serie": None, "stop": None})
        uloz_stav_session(None, "s", {"nalada": None, "serie": None})


if __name__ == "__main__":
    unittest.main()
