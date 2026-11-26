# c-rude: panel s metry (`/nadavky`)

Stav: návrh ke schválení · 2026-11-26 · 3. kolo ze 4

Navazuje na předchozí tři specy ve stejné složce. Nálady, osy, reakce, popisky
s metry (`POPISKY`), vrstvy (výchozí → nastavení pluginu → projekt) a pojistky
platí beze změny.

## Proč

Uživatel: „nejvíc by se mi líbilo, kdyby byly nastavitelné metry rovnou v konzoli,
že bych myší nebo šipkami poskakoval po nějakém metru a vedle se mi zobrazovalo,
co je to za úroveň“. Vestavěný dialog `/plugin configure` předělat nejde (má už
metry v popiscích možností, 2. kolo). Proto vlastní panel uvnitř Claude Code.

## Cíle

- Příkaz **`/nadavky`** otevře panel s celým nastavením c-rude.
- **Metry** pro sprostost, ironii a humor, **přepínače** pro náladu, konverzaci,
  reakci a cíl uložení. Vedle každého řádku je popisek aktuální úrovně.
- Ovládání **šipkami** (↑/↓ řádek, ←/→ hodnota) i **myší** (klik do metru nastaví
  úroveň podle místa kliknutí, klik na ‹ › přepne, klik na tlačítka).
- **Ukázka**: hláška vylosovaná podle právě nastavené sprostosti a humoru, při
  každé změně nová.
- **Uložení** „všude“ (nastavení pluginu) nebo „pro tenhle projekt“, plus „zpět na
  výchozí“ pro projekt.

## Ne-cíle

- Náhrada vestavěného dialogu (nejde).
- Úprava vlastních hlášek nebo statistika v panelu.
- Jiné povrchy než terminál (desktop a web nejsou cíl, pokud to nepřijde samo).

## Anti-cíle

- **Dvě kopie logiky.** TypeScript nesmí znát nálady, popisky ani pravidla vrstev
  napevno. Všechno bere z Pythonu (JSON).
- Panel uloží neplatnou hodnotu nebo uloží bez výslovného povelu (Enter / tlačítko).
- Panel zablokuje Claude Code (volání procesů jsou asynchronní, chyba se ukáže
  v panelu).
- Rozbitý mod shodí Python hooky. Mod je jen nadstavba, nadávání musí fungovat i bez
  něj.

## Vzhled

```text
 c-rude · nastavení                         ukládám: ‹ tenhle projekt ›
 Nálada      ‹ hospoda ›                    sprostě i v řeči
 Sprostost   ███████████████░░░░░  3        sprostá (kurva)
 Ironie      ██████████████░░░░░░  2        sarkastická
 Humor       ████████████████████  3        absurdní přirovnání
 Konverzace  ‹ naplno ›                     i nadávky
 Reakce      ‹ podle-situace ›              kajícník nebo parťák
 Ukázka: „Kurva, to je jak tunel Blanka: dražší a delší, než jsem myslel.“
 [Uložit]  [Zpět na výchozí]  [Zavřít]      ↑↓ řádek · ←→ hodnota · Enter uložit · q zavřít
```

- Vybraný řádek je zvýrazněný. Osa, která se liší od nálady, má u popisku `*`
  (vlastní úprava).
- Metr má pevnou šířku 20 buněk, rozdělenou rovnoměrně mezi úrovně (sprostost
  0–4: 5 buněk na úroveň, ironie a humor 0–3: zhruba 6–7). Klik na buňku nastaví
  úroveň podle pozice (levý okraj = 0).
- Popisky jsou text za „ – “ z `POPISKY` (bez metru `▮▯`, ten kreslí panel).
- Řádek s nápovědou je dole. **Esc** panel nezavře (Claude Code si ho bere na
  vrácení fokusu), zavírá **q** nebo tlačítko.
- **Fokus:** plocha (`Client`) dostává klávesy až po kliknutí do ní (omezení
  Claude Code). Nápověda proto říká „klikni do panelu, pak ↑↓←→“. Tlačítka
  Uložit, Zpět na výchozí a Zavřít kreslí hooks module jako `Button` s klávesovými
  zkratkami (`u`, `z`, `q`), takže jdou ovládat i bez kliknutí.
- Neuložené změny: titulek ukáže `• neuloženo`. Zavření s neuloženými změnami je
  zahodí (bez dotazu, změny jsou levné).

## Chování

- **Otevření:** načte stav (platné hodnoty, odkud se vzaly, profily, popisky)
  a předvyplní panel. Cíl uložení je výchozí „tenhle projekt“, když už má projekt
  vlastní nastavení, jinak „všude“.
- **Co panel ukazuje podle cíle:** „tenhle projekt“ ukazuje hodnoty platné
  v projektu (výchozí → plugin → projekt), „všude“ jen hodnoty bez projektu
  (výchozí → plugin). Tím se „všude“ nikdy nezkopíruje z projektu. **Přepnutí cíle
  panel znovu načte** pro nový cíl a neuložené změny zahodí.
- **Změna nálady** nastaví všechny osy na hodnoty profilu a zruší `*`.
- **Změna osy** ji označí `*` (liší se od nálady).
- **Uložit všude:** do nastavení pluginu (jako výběr v menu) se zapíše popisek
  nálady, u os popisek úrovně, nebo „podle nálady“, když osa odpovídá náladě,
  a popisek reakce. Projekt se nemění (jeho nastavení dál přebíjí).
- **Uložit pro projekt:** nastavení projektu se **nahradí** tím, co je v panelu:
  nálada, osy jen tam, kde se liší od nálady, a reakce.
- **Zpět na výchozí:** smaže nastavení projektu a panel se znovu načte.
- Po uložení krátká hláška „Uloženo (tenhle projekt)“ / „Uloženo (všude)“. Session
  se o změně dozví při další zprávě (oznámení změny nálady už existuje).

## Architektura

- `hooks/hooks.json` dostane `"modules": ["./register.tsx"]` vedle stávajících
  `hooks` (Claude Code to podporuje).
- **`hooks/register.tsx`** (hooks module): zaregistruje příkaz `nadavky`,
  na `command.run` otevře panel (`$.ui.open`, fokus) s prvkem `Client`
  (`module: "./panel.tsx"`). Přijímá zprávy z panelu a volá Python, ukládá „všude“
  přes `$.config.set` a posílá panelu nový stav (props).
- **`hooks/panel.tsx`** (surface module): kreslí, drží lokální stav (vybraný řádek,
  rozpracované hodnoty), čte klávesy (`onKey`) a myš (`onPointer`), posílá zprávy
  (`post`): `ukazka`, `uloz` (cíl + hodnoty), `zpet`, `zavrit`.
- **`scripts/panel.py`** (nový Python CLI, JSON na stdout):
  - `stav --globalni "…" [--data D] [--projekt P]`: hodnoty **pro oba cíle**
    (`projekt`: výchozí → plugin → projekt, `vsude`: výchozí → plugin) se zdroji
    a reakcí, vrstva projektu, profily (osy každého), `POPISKY`, `ma_projekt` (bool).
  - `uloz-projekt --data D [--projekt P] '<json>'`: nahradí vrstvu projektu
    (validace, `{}` = smazat), vrátí nový stav.
  - `ukazka <sprostost> <humor>`: jedna hláška (`vyber_hlasky`) jako JSON řetězec.
  - Chyby: JSON `{"chyba": "…"}` a exit 1/2.
- **Nastavení pluginu („všude“)** čte mod přes `$.config.list()` (řádky
  `c-rude.<pole>`) a předá je `panel.py` jako `--globalni`. Zápis přes
  `$.config.set({ key: "c-rude.<pole>", value: popisek })`.
- **Data pluginu:** mod nedostane `CLAUDE_PLUGIN_DATA`. Odvodí ho z `$.plugin.root`:
  `…/plugins/cache/<marketplace>/<plugin>/<verze>` → `…/plugins/data/<plugin>-<marketplace>`
  (shoduje se s reálnými složkami `c-rude-c-rude`). Když kořen pluginu tomu tvaru
  neodpovídá (vývoj přes `--plugin-dir`), je cíl „tenhle projekt“ nedostupný
  (šedý, s poznámkou) a jde uložit jen „všude“.
- **Projekt:** `$.session.root()`, tedy totéž, co hooky dostávají jako
  `CLAUDE_PROJECT_DIR`, aby panel a hooky četly a zapisovaly stejný záznam.
  Předává se `panel.py` jako `--projekt`.
- **Nápověda v `/config`:** hook `config.describe` doplní řádkům `c-rude.*` do
  popisu „Panel s metry: /nadavky“.

## Testy

- Python: `tests/test_panel.py` (stav, uložení, validace, ukázka, chyby).
- Mod: testy `*.test.tsx` pro `claude plugin test` (kit z typů Claude Code:
  stisk kláves, tlačítek, zprávy). Volání procesů a `$.config` se v testech
  nahradí, pokud to kit umí. Jinak se testuje čistá logika panelu (výpočet
  úrovně z kliknutí, změna nálady → osy, sestavení dat k uložení) jako samostatné
  funkce.
- `claude plugin validate .` a ruční vyzkoušení v Claude Code (uživatel).

## Vydání

Verze 1.6.0. README: sekce „Panel s metry“ (příkaz, ovládání, ukládání, omezení
`--plugin-dir`). Minimální verze Claude Code, která mody a `Client` umí, se zjistí
při stavbě a doplní do README.

## Přístupy (zvažované)

**Kde je logika:**
1. Kopie v TypeScriptu: rychlé, ale dvě kopie se rozejdou.
2. **Python CLI s JSON** (zvoleno, volba Clauda): jedna pravda, ~0,1 s na volání.
3. Panel zapisuje soubory sám: křehké, obchází validaci.

**Uložení „všude“:** `$.config.set` (zvoleno: validace a zápis dělá Claude Code)
vs. ruční zápis do `settings.json` (ne).

**Příkaz:** `/nadavky` (zvoleno, volba Clauda). Příkazy modů nemají jmenný prostor
pluginu, `/c-rude:…` nejde.

## Rozhodnuto s uživatelem

- Obojí: metry ve vestavěném nastavení (hotovo ve 2. kole) a vlastní panel jako
  samostatné 3. kolo. Vzhled podle náčrtu výše uživatel odsouhlasil („ano“).
- Uživatel řekl „dělej třetí kolo“.

## Volby po kontrole návrhu (Claude)

- Cíl „všude“ ukazuje a ukládá jen hodnoty bez projektu, přepnutí cíle panel
  znovu načte a zahodí neuložené změny. Cena: kdo přepne cíl uprostřed úprav,
  přijde o ně.
- Šipky až po kliknutí do panelu, tlačítka mají klávesové zkratky. Cena: první
  klik navíc.
- Projekt = `$.session.root()` (shodně s hooky).

## Nechává se na staviteli

- Přesné vykreslení (barvy, zvýraznění, znaky metru), rozložení na úzkém terminálu.
- Debounce ukázky při rychlém mačkání.
- Struktura zpráv mezi panelem a hooks modulem.

### K ověření při stavbě

- Že `command.run` pro vlastní příkaz modu funguje, jak se čeká, a jaký vstup nese
  (cwd).
- Pravidlo pojmenování datové složky (`<plugin>-<marketplace>`, sanitizace) a
  `CLAUDE_CONFIG_DIR`.
- Co umí testovací kit (`claude plugin test`): klávesy, myš, náhrada procesů.
- Že kombinace `hooks` + `modules` v `hooks.json` nerozbije stávající hooky
  (validate + ruční běh).
