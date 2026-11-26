// Vygenerováno z `python3 scripts/panel.py stav --globalni ""` (bez dat pluginu).
// tests/test_panel.py hlídá, že se neliší od skutečného výstupu.
import type { Stav } from './logika'

export const STAV: Stav = {
  "projekt": {
    "nalada": {
      "nazev": "klasika",
      "sprostost": 4,
      "ironie": 0,
      "humor": 3,
      "konverzace": "vypnuto"
    },
    "zdroje": {
      "sprostost": "výchozí",
      "ironie": "výchozí",
      "humor": "výchozí",
      "konverzace": "výchozí"
    },
    "reakce": "podle-situace",
    "zdroj_reakce": "výchozí",
    "hlas": "zadny",
    "zdroj_hlasu": "výchozí"
  },
  "vsude": {
    "nalada": {
      "nazev": "klasika",
      "sprostost": 4,
      "ironie": 0,
      "humor": 3,
      "konverzace": "vypnuto"
    },
    "zdroje": {
      "sprostost": "výchozí",
      "ironie": "výchozí",
      "humor": "výchozí",
      "konverzace": "výchozí"
    },
    "reakce": "podle-situace",
    "zdroj_reakce": "výchozí",
    "hlas": "zadny",
    "zdroj_hlasu": "výchozí"
  },
  "vrstva_projektu": {},
  "ma_projekt": false,
  "ma_data": false,
  "profily": {
    "vypnuto": {
      "sprostost": 0,
      "ironie": 0,
      "humor": 0,
      "konverzace": "vypnuto"
    },
    "slusny": {
      "sprostost": 1,
      "ironie": 1,
      "humor": 1,
      "konverzace": "vypnuto"
    },
    "klasika": {
      "sprostost": 4,
      "ironie": 0,
      "humor": 3,
      "konverzace": "vypnuto"
    },
    "kamarad": {
      "sprostost": 2,
      "ironie": 2,
      "humor": 2,
      "konverzace": "bez-nadavek"
    },
    "hospoda": {
      "sprostost": 3,
      "ironie": 2,
      "humor": 3,
      "konverzace": "naplno"
    },
    "dlazdic": {
      "sprostost": 4,
      "ironie": 3,
      "humor": 3,
      "konverzace": "naplno"
    }
  },
  "popisky": {
    "nalada": {
      "vypnuto": "vypnuto – plugin mlčí",
      "slusny": "slusny – sakra, krucinál",
      "klasika": "klasika – vulgárně při chybách",
      "kamarad": "kamarad – ironie a humor, nadávky jen při chybách",
      "hospoda": "hospoda – sprostě i v řeči",
      "dlazdic": "dlazdic – maximum"
    },
    "sprostost": {
      "0": "▯▯▯▯ 0 – žádná",
      "1": "▮▯▯▯ 1 – slušná (sakra, krucinál)",
      "2": "▮▮▯▯ 2 – peprná (do prdele, ty vole)",
      "3": "▮▮▮▯ 3 – sprostá (kurva)",
      "4": "▮▮▮▮ 4 – vulgární"
    },
    "ironie": {
      "0": "▯▯▯ 0 – žádná",
      "1": "▮▯▯ 1 – jemná",
      "2": "▮▮▯ 2 – sarkastická",
      "3": "▮▮▮ 3 – jedovatá"
    },
    "humor": {
      "0": "▯▯▯ 0 – žádný",
      "1": "▮▯▯ 1 – občas vtip",
      "2": "▮▮▯ 2 – přirovnání a nadsázka",
      "3": "▮▮▮ 3 – absurdní přirovnání"
    },
    "konverzace": {
      "vypnuto": "vypnuto – jen při chybách",
      "bez-nadavek": "bez-nadavek – ironie a humor bez nadávek",
      "naplno": "naplno – i nadávky"
    },
    "reakce": {
      "podle-situace": "podle-situace – kajícník nebo parťák",
      "kajicnik": "kajicnik – vezme vinu na sebe",
      "partak": "partak – nadává s tebou na situaci",
      "uklidnovac": "uklidnovac – uklidní, bez nadávek",
      "vypnuto": "vypnuto – nereaguje"
    },
    "hlas": {
      "zadny": "zadny – normální čeština",
      "nahodny": "nahodny – každá session jiný hlas",
      "ostrava": "ostrava – po ostravsku – kaj, šak, fajne, synku",
      "podkrkonosi": "podkrkonosi – podkrkonošsky – jó, vono, Krakonoš, boudy",
      "hradec": "hradec – po hradecku – jó, salon republiky, Bílá věž",
      "brno": "brno – hantecem – šalina, hokna, škopek, Prýgl",
      "plzen": "plzen – po plzeňsku – ju, dyk, Prazdroj, Viktorka",
      "hana": "hana – po hanácku – bode, dobré, tvarůžky, Kopeček",
      "mistr": "mistr – mistr ze stavby – beton, lešení, fušeřina",
      "urednik": "urednik – úředník – čísla jednací, razítka, směrnice",
      "babicka": "babicka – babička – Ježíšmarjá, buchty, za našich časů",
      "filozof": "filozof – hospodský filozof – úvahy u piva o smyslu chyb"
    }
  },
  "podle_nalady": "podle nálady",
  "maxima": {
    "sprostost": 4,
    "ironie": 3,
    "humor": 3
  },
  "konverzace": [
    "vypnuto",
    "bez-nadavek",
    "naplno"
  ],
  "reakce_moznosti": [
    "podle-situace",
    "kajicnik",
    "partak",
    "uklidnovac",
    "vypnuto"
  ],
  "hlas_moznosti": [
    "zadny",
    "nahodny",
    "ostrava",
    "podkrkonosi",
    "hradec",
    "brno",
    "plzen",
    "hana",
    "mistr",
    "urednik",
    "babicka",
    "filozof"
  ]
}
