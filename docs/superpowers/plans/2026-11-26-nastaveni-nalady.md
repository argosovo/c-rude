# c-rude: nastavitelná nálada – plán implementace

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Nálada pluginu c-rude (sprostost, ironie, humor, konverzace) nastavitelná v `/plugin configure` a přepínatelná pro projekt příkazem `/c-rude:nalada`.

**Architecture:** Čtyři malé moduly ve `scripts/`: `konfigurace.py` (profily, vrstvy, úložiště v datech pluginu), `slovnik.py` (sprostost hlášek podle kořenů a výběr), `pravidla.py` (texty pro Clauda) a vstupní body `nadavej.py` (hooky) a `nalada.py` (CLI pro skill). Data hlášek zůstávají v `nadavky.py`, nově rozdělená do skupin.

**Tech Stack:** Python 3.10+, jen standardní knihovna. Hooky a skill Claude Code (`hooks/hooks.json`, `skills/`, `userConfig` v `plugin.json`). Testy přes `unittest`.

**Spec:** `docs/superpowers/specs/2026-11-26-nastaveni-nalady-design.md`

## Global Constraints

- Python 3.10+, jen stdlib. Skripty se spouštějí jako `python3`.
- Hook **nikdy nesmí spadnout**: jakákoliv výjimka znamená exit 0 bez výstupu. Časový limit je 5 s.
- Do repa projektu se nic nezapisuje. Stav ukládat jen do `CLAUDE_PLUGIN_DATA`.
- Bez nastavení platí `klasika` = sprostost 4, ironie 0, humor 3, konverzace `vypnuto`. Stávající testy v `tests/test_nadavej.py` musí projít.
- Profily (doslova ze specu): `vypnuto` 0/0/0/vypnuto · `slusny` 1/1/1/vypnuto · `klasika` 4/0/3/vypnuto · `kamarad` 2/2/2/bez-nadavek · `hospoda` 3/2/3/naplno · `dlazdic` 4/3/3/naplno.
- Rozsahy: sprostost 0–4, ironie 0–3, humor 0–3, konverzace `vypnuto | bez-nadavek | naplno`. Úroveň 0 = plugin nic nepřidává.
- Pořadí vrstev: výchozí `klasika` → nálada pluginu → osy pluginu → nálada projektu → osy projektu. Nálada na vrstvě přepíše všechny osy z nižších vrstev, osa přepíše jen sebe.
- Názvy se zapisují bez diakritiky. S diakritikou a velkými písmeny se přijímají a normalizují.
- Pojistky (vždy, doslova ze specu): 1. jen v textu odpovědi uživateli, nikdy v kódu, komentářích, commitech, PR, souborech, dokumentech ani v textech psaných za uživatele. 2. jen na sebe, chybu, situaci, stroj, nikdy na uživatele ani třetí osoby. 3. vtip na jednu až dvě věty, pak normální práce. 4. když není chvíle na vtipy, Claude sám ubere.
- Hlášky míří na Clauda, chybu, situaci nebo stroj. Nikdy na uživatele, třetí osoby ani skupiny lidí.
- `userConfig.options` vyžaduje Claude Code ≥ 2.1.271. Uvést v README.
- Veškeré texty pro uživatele i pro Clauda jsou česky.
- Práce probíhá na větvi `nalady`, ne na `main`.

## Review Focus

1. **Chybějící nebo nezapisovatelné `CLAUDE_PLUGIN_DATA`** (třeba `--plugin-dir`, plný disk): hooky běží dál bez vrstvy projektu a bez paměti session a nespadnou (Task 5).
2. **Poškozený `projekty.json` nebo soubor session** (nevalidní JSON, špatné typy): bere se jako prázdný a další zápis ho přepíše (Task 1).
3. **Nesmyslné hodnoty v nastavení pluginu** (`5`, `abc`, `SLUŠNÝ`, nedosazené `${user_config.x}`): normalizují se nebo ignorují a platí nižší vrstva (Task 1, Task 6).
4. **Různé zápisy téže cesty projektu** (`/a/b/` vs `/a/b`, symlink): stejný klíč díky `os.path.realpath` (Task 1).
5. **Zlomyslné nebo divné `session_id`** (`../../x`): soubor vždy jen v `sessions/`, znaky mimo `[A-Za-z0-9_-]` se nahradí `_` (Task 1).

---

### Task 1: Konfigurace – profily, vrstvy, úložiště

**Files:**
- Create: `scripts/konfigurace.py`
- Test: `tests/test_konfigurace.py`
- Commit spolu se specem a plánem: `docs/superpowers/specs/2026-11-26-nastaveni-nalady-design.md`, `docs/superpowers/plans/2026-11-26-nastaveni-nalady.md`

**Interfaces:**
- Produces:
  - `@dataclass(frozen=True) class Nalada: nazev: str; sprostost: int; ironie: int; humor: int; konverzace: str`, property `vypnuta -> bool` (sprostost == ironie == humor == 0)
  - `PROFILY: dict[str, Nalada]` (pořadí: vypnuto, slusny, klasika, kamarad, hospoda, dlazdic), `VYCHOZI = "klasika"`
  - `OSY = ("sprostost", "ironie", "humor", "konverzace")`, `KLICE = ("nalada",) + OSY`, `MAXIMA = {"sprostost": 4, "ironie": 3, "humor": 3}`, `KONVERZACE = ("vypnuto", "bez-nadavek", "naplno")`
  - `normalizuj_nazev(text: str) -> str`: lowercase, bez diakritiky (`unicodedata` NFKD), mezery → `-`, ořezané
  - `normalizuj_hodnotu(klic: str, hodnota: str) -> str | None`: platná normalizovaná hodnota, jinak `None`
  - `globalni_z_env(env: Mapping[str, str]) -> dict[str, str]`: z `CLAUDE_PLUGIN_OPTION_<KLIC>` pro `KLICE`
  - `spocitej(globalni: dict[str, str], projekt: dict[str, str]) -> tuple[Nalada, dict[str, str]]`: druhý prvek mapuje osu na zdroj `"výchozí" | "nastavení pluginu" | "projekt"`
  - `nacti_projekt(data_dir: str | None, projekt: str) -> dict[str, str]`
  - `uloz_projekt(data_dir: str, projekt: str, zmeny: dict[str, str]) -> dict[str, str]`: vrací nový stav projektu. Když `zmeny` obsahují `nalada`, smažou se osy projektu.
  - `smaz_projekt(data_dir: str, projekt: str) -> None`
  - `nacti_oznamenou(data_dir: str | None, session_id: str) -> Nalada | None`
  - `uloz_oznamenou(data_dir: str | None, session_id: str, nalada: Nalada) -> None`: s `None` nebo při `OSError` neudělá nic
  - `uklid_sessions(data_dir: str | None, max_dni: int = 7) -> None`

Úložiště: `<data>/projekty.json` = `{"<realpath projektu>": {"nalada": "...", "<osa>": "..."}}`, `<data>/sessions/<id>.json` = `asdict(Nalada)`. Zápis je atomický (dočasný soubor ve stejné složce + `os.replace`) a složky se vytvoří přes `os.makedirs(exist_ok=True)`.

- [ ] **Step 1: Založ větev a napiš failing testy**

`git checkout -b nalady`. V `tests/test_konfigurace.py` (import přes `sys.path.insert(0, <repo>/scripts)`, dočasné složky přes `tempfile.TemporaryDirectory`):

```python
K = PROFILY["klasika"]
# profily a normalizace
assertEqual(spocitej({}, {}), (Nalada("klasika", 4, 0, 3, "vypnuto"),
            {"sprostost": "výchozí", "ironie": "výchozí", "humor": "výchozí", "konverzace": "výchozí"}))
assertEqual(PROFILY["slusny"], Nalada("slusny", 1, 1, 1, "vypnuto"))   # + všech 6 profilů dle Global Constraints
assertTrue(PROFILY["vypnuto"].vypnuta); assertFalse(PROFILY["slusny"].vypnuta)
assertEqual(normalizuj_hodnotu("nalada", "Slušný"), "slusny")
assertEqual(normalizuj_hodnotu("nalada", "DLAŽDIČ"), "dlazdic")
assertEqual(normalizuj_hodnotu("konverzace", "bez nadávek"), "bez-nadavek")
assertIsNone(normalizuj_hodnotu("sprostost", "5")); assertIsNone(normalizuj_hodnotu("humor", "x"))
assertIsNone(normalizuj_hodnotu("nalada", "podle nálady"))
assertIsNone(normalizuj_hodnotu("ironie", "${user_config.ironie}"))
# vrstvy
assertEqual(spocitej({"nalada": "hospoda"}, {})[0], Nalada("hospoda", 3, 2, 3, "naplno"))
n, z = spocitej({"nalada": "hospoda"}, {"ironie": "0"})
assertEqual(n, Nalada("hospoda", 3, 0, 3, "naplno")); assertEqual(z["ironie"], "projekt"); assertEqual(z["sprostost"], "nastavení pluginu")
assertEqual(spocitej({"nalada": "hospoda", "ironie": "3"}, {"nalada": "slusny"})[0], PROFILY["slusny"])
assertEqual(spocitej({"nalada": "abc", "sprostost": "9", "konverzace": "podle nálady"}, {})[0], K)
assertEqual(globalni_z_env({"CLAUDE_PLUGIN_OPTION_NALADA": "hospoda", "CLAUDE_PLUGIN_OPTION_IRONIE": "1", "PATH": "x"}),
            {"nalada": "hospoda", "ironie": "1"})
# projekty
uloz_projekt(d, "/a/b/", {"nalada": "hospoda"}); assertEqual(nacti_projekt(d, "/a/b"), {"nalada": "hospoda"})
uloz_projekt(d, "/a/b", {"ironie": "0"}); assertEqual(nacti_projekt(d, "/a/b"), {"nalada": "hospoda", "ironie": "0"})
uloz_projekt(d, "/a/b", {"nalada": "slusny"}); assertEqual(nacti_projekt(d, "/a/b"), {"nalada": "slusny"})
smaz_projekt(d, "/a/b"); assertEqual(nacti_projekt(d, "/a/b"), {})
assertEqual(sorted(os.listdir(d)), ["projekty.json"])                 # žádné dočasné soubory
open(f"{d}/projekty.json", "w").write("{nesmysl"); assertEqual(nacti_projekt(d, "/a/b"), {})
uloz_projekt(d, "/a/b", {"nalada": "kamarad"}); assertEqual(nacti_projekt(d, "/a/b"), {"nalada": "kamarad"})
assertEqual(nacti_projekt(None, "/a/b"), {}); assertEqual(nacti_projekt(f"{d}/neni", "/a/b"), {})
# sessions
uloz_oznamenou(d, "abc-123", K); assertEqual(nacti_oznamenou(d, "abc-123"), K)
assertIsNone(nacti_oznamenou(d, "neznama"))
uloz_oznamenou(d, "../../x", K); assertEqual(sorted(os.listdir(f"{d}/sessions")), ["______x.json", "abc-123.json"])
open(f"{d}/sessions/abc-123.json", "w").write("[]"); assertIsNone(nacti_oznamenou(d, "abc-123"))
# úklid: soubor s mtime před 8 dny zmizí, čerstvý zůstane (os.utime)
uloz_oznamenou(None, "x", K)                                          # nespadne
```

- [ ] **Step 2: Spusť testy, musí selhat**

Run: `python3 -m unittest tests.test_konfigurace -v`
Expected: FAIL / ERROR `ModuleNotFoundError: No module named 'konfigurace'`

- [ ] **Step 3: Implementuj `scripts/konfigurace.py` podle Interfaces**

`spocitej`: start = `PROFILY[VYCHOZI]`, zdroje všech os „výchozí“. Pro `(vrstva, jmeno)` v `[(globalni, "nastavení pluginu"), (projekt, "projekt")]`: platná `nalada` přepíše všechny osy (a `nazev`) a zdroj všech os, potom každá platná osa přepíše sebe a svůj zdroj. Neplatné hodnoty se tiše přeskočí.

- [ ] **Step 4: Spusť testy, musí projít**

Run: `python3 -m unittest discover -s tests -v`
Expected: všechny PASS (i stávající `test_nadavej`)

- [ ] **Step 5: Commit**

```bash
git add scripts/konfigurace.py tests/test_konfigurace.py docs/superpowers/specs/2026-11-26-nastaveni-nalady-design.md docs/superpowers/plans/2026-11-26-nastaveni-nalady.md
git commit -m "Konfigurace nálad: profily, vrstvy, úložiště projektu a session"
```

---

### Task 2: Slovník – skupiny, sprostost podle kořenů, výběr z okna

**Files:**
- Modify: `scripts/nadavky.py` (komentáře kategorií → `SKUPINY`, sem se přesune i základní seznam `NADAVKY` z `nadavej.py`)
- Create: `scripts/slovnik.py`
- Modify: `scripts/nadavej.py` (místo `NADAVKY`/`vyber_nadavky` volá `vyber_hlasky(4, 3)`. Seznam `NADAVKY` a import `NADAVKY_EXTRA` odstranit.)
- Test: `tests/test_slovnik.py`

**Interfaces:**
- Produces:
  - `nadavky.SKUPINY: dict[str, tuple[int, list[str]]]`: název skupiny → (úroveň humoru 0–3, hlášky)
  - `@dataclass(frozen=True) class Hlaska: text: str; sprostost: int; humor: int; skupina: str`
  - `KORENY: tuple[tuple[int, str], ...]`: (úroveň, regex), vyhodnocuje se s `re.IGNORECASE`
  - `sprostost_textu(text: str) -> int`: max. úroveň nalezených kořenů, jinak 0
  - `vsechny_hlasky() -> list[Hlaska]`: bez duplicit (vyhrává první výskyt)
  - `okno(sprostost: int, humor: int) -> list[Hlaska]`: `max(0, s-2) <= h.sprostost <= s` a `h.humor <= humor`
  - `vyber_hlasky(sprostost: int, humor: int, rng: random.Random | None = None) -> list[str]`: počet podle dnešního `POCET = (1, 1, 1, 2, 2, 3)`, bez opakování. Při `sprostost == 0` nebo prázdném okně vrací `[]`.

Humor skupin: `zaklad` (dnešní `NADAVKY`) 0, `klasika` 0, `programatorske` 1, `monolog` 1, `klasika-delsi` 1, `kdyz-uz-to-nejde` 1, `sebemrskacstvi` 2, `babicka-a-deda` 2, `vypovedi` 2, `kreativni` 2, `ceska-realita` 2, `smeska` 2, `absurdni-prirovnani` 3, `hyperbola-zkazy` 3, `vulgarni-poezie` 3.

Kořeny (výchozí tabulka, stavitel může doplnit, testy níže musí platit):

| úroveň | regexy |
|---|---|
| 4 | `p[íi]č`, `kokot`, `zmrd`, `čur[áa]k`, `jeb`, `šuk` |
| 3 | `kurv`, `kurev`, `hajzl`, `zasran`, `posra`, `nasra`, `sračk`, `\bsral`, `\bsr[aá]t\b` |
| 2 | `prdel`, `hovn`, `hovad`, `\bvole\b`, `\bvůl\b`, `kráv[ao]\b`, `debil`, `poser` |
| 1 | `sakra`, `kruci`, `himl`, `hergot`, `\bháj`, `ksakru`, `safra`, `zatracen`, `ježiš`, `prčic`, `blb`, `pitom`, `idiot` |

- [ ] **Step 1: Napiš failing testy**

```python
for text, ocekavano in [("Kurva!", 3), ("Píča, to se nepovedlo.", 4), ("Do piče, zase!", 4),
        ("Ty pičo, já jsem to zas rozbil.", 4), ("Do prdele!", 2), ("Ty vole, to snad ne!", 2),
        ("Zasraná chyba!", 3), ("Krucinál fagot!", 1), ("Sakra práce!", 1), ("Do háje!", 1),
        ("Kurva, tak to je sranda.", 3), ("To je ale sranda.", 0), ("Nevolej mi.", 0)]:
    assertEqual(sprostost_textu(text), ocekavano, text)
H = vsechny_hlasky()
assertEqual(len({h.text for h in H}), len(H))
assertTrue(all(0 <= h.sprostost <= 4 and 0 <= h.humor <= 3 for h in H))
for s in range(1, 5):
    for hu in range(4):
        assertTrue(all(max(0, s-2) <= h.sprostost <= s and h.humor <= hu for h in okno(s, hu)))
assertGreaterEqual(len(okno(4, 3)), 500)          # klasika ≈ dnešek
assertEqual(vyber_hlasky(0, 3), [])
rng = random.Random(1)
for _ in range(200):
    v = vyber_hlasky(4, 3, rng); assertTrue(1 <= len(v) <= 3); assertEqual(len(set(v)), len(v))
    assertTrue(set(v) <= {h.text for h in okno(4, 3)})
```

- [ ] **Step 2: Spusť, musí selhat**

Run: `python3 -m unittest tests.test_slovnik -v`
Expected: ERROR `No module named 'slovnik'`

- [ ] **Step 3: Přestav `nadavky.py` na `SKUPINY` a implementuj `slovnik.py`**

Hlášky se jen přesunou do skupin, text se nemění. Úpravy `nadavej.py` drží dnešní formát výstupu.

- [ ] **Step 4: Spusť všechny testy, musí projít**

Run: `python3 -m unittest discover -s tests -v`
Expected: všechny PASS

- [ ] **Step 5: Commit**

```bash
git add scripts/nadavky.py scripts/slovnik.py scripts/nadavej.py tests/test_slovnik.py
git commit -m "Slovník: skupiny s humorem, sprostost podle kořenů, výběr z okna"
```

---

### Task 3: Nové hlášky (~150)

**Files:**
- Modify: `scripts/nadavky.py` (nové skupiny)
- Test: `tests/test_slovnik.py` (doplnit)

**Interfaces:**
- Consumes: `SKUPINY`, `okno`, `sprostost_textu` (Task 2), `PROFILY` (Task 1)

Nové skupiny:

| skupina | humor | sprostost | počet | obsah |
|---|---|---|---|---|
| `slusne` | 0 | 0–1 | ≥ 40 | krátké ulevení: „Sakra!“, „Krucinál!“, „Do háje!“, „Ksakru, to ne.“ |
| `ironie` | 1 | 0–1 | ≥ 40 | suchá a sarkastická sebeironie: „No výborně, další geniální nápad do sbírky.“ |
| `suchy-humor` | 2 | 0–1 | ≥ 30 | nadsázka a přirovnání bez sprostých slov |
| `pepr` | 2 | přesně 2 | ≥ 40 | ironie a humor s „prdel“, „hovno“, „vole“ |

Pravidla obsahu viz Global Constraints: míří na Clauda, chybu, situaci nebo stroj, nikdy na lidi a skupiny lidí. Žádné duplicity s existujícími hláškami.

- [ ] **Step 1: Napiš failing testy**

```python
for nazev, n in PROFILY.items():
    if n.sprostost > 0:
        assertGreaterEqual(len(okno(n.sprostost, n.humor)), 40, nazev)
for sk, (humor, mez_min, mez_max, minimum) in {"slusne": (0, 0, 1, 40), "ironie": (1, 0, 1, 40),
        "suchy-humor": (2, 0, 1, 30), "pepr": (2, 2, 2, 40)}.items():
    h, texty = SKUPINY[sk]
    assertEqual(h, humor); assertGreaterEqual(len(texty), minimum)
    assertTrue(all(mez_min <= sprostost_textu(t) <= mez_max for t in texty), sk)
```

- [ ] **Step 2: Spusť, musí selhat**

Run: `python3 -m unittest tests.test_slovnik -v`
Expected: FAIL. `slusny` má v okně méně než 40, `KeyError: 'slusne'`.

- [ ] **Step 3: Napiš hlášky do `nadavky.py`**

Hlášky, které kořeny zařadí jinak, než je záměr, přepiš. Kořeny kvůli tomu neohýbej.

- [ ] **Step 4: Spusť všechny testy, musí projít**

Run: `python3 -m unittest discover -s tests -v`
Expected: všechny PASS

- [ ] **Step 5: Commit**

```bash
git add scripts/nadavky.py tests/test_slovnik.py
git commit -m "Slovník: ~150 nových hlášek pro slušné, ironické a peprné nálady"
```

---

### Task 4: Pravidla – texty pro Clauda

**Files:**
- Create: `scripts/pravidla.py`
- Test: `tests/test_pravidla.py`

**Interfaces:**
- Consumes: `Nalada`, `PROFILY` (Task 1)
- Produces:
  - `POJISTKY: str`: čtyři pojistky z Global Constraints
  - `popis(n: Nalada) -> str`, např. `"nálada hospoda: sprostost 3/4, ironie 2/3, humor 3/3, konverzace naplno"`
  - `pravidlo_session(n: Nalada) -> str | None`: `None` když `n.vypnuta`
  - `reakce_na_chybu(n: Nalada, hlasky: list[str], co_selhalo: str) -> str | None`: `None` když `n.vypnuta`
  - `pripominka(n: Nalada) -> str | None`: jeden řádek, `None` když `n.vypnuta` nebo `konverzace == "vypnuto"`
  - `oznameni_zmeny(n: Nalada) -> str`

Přesné znění je na staviteli. Musí ale obsahovat fráze z testů a popisovat úrovně os podle tabulky ve specu (příklady slov na dané úrovni plus „nic sprostšího“).

- [ ] **Step 1: Napiš failing testy**

```python
P = PROFILY
assertEqual(popis(P["hospoda"]), "nálada hospoda: sprostost 3/4, ironie 2/3, humor 3/3, konverzace naplno")
r = pravidlo_session(P["klasika"])
assertIn("PRAVIDLO CHOVÁNÍ", r); assertIn("Kurva", r); assertIn(POJISTKY, r); assertIn("Mimo chyby mluv normálně.", r)
assertIsNone(pravidlo_session(P["vypnuto"]))
r = pravidlo_session(P["slusny"])
assertIn("Sakra", r); assertIn("nic sprostšího", r); assertNotIn("Kurva", r); assertNotIn("Píča", r)
assertIn("bez nadávek", pravidlo_session(Nalada("x", 0, 2, 0, "vypnuto")))
r = pravidlo_session(P["kamarad"]); assertIn("I v běžné konverzaci", r); assertIn("nadávky si nech na chyby", r)
r = pravidlo_session(P["hospoda"]); assertIn("I v běžné konverzaci", r); assertIn("včetně nadávek", r); assertIn(popis(P["hospoda"]), r)
r = reakce_na_chybu(P["klasika"], ["Kurva!"], "Tool Bash selhal: exit 1")
assertTrue(r.startswith("Kurva!")); assertIn("Tool Bash selhal: exit 1", r); assertIn("pak chybu oprav", r)
r = reakce_na_chybu(Nalada("x", 0, 2, 1, "vypnuto"), [], "Tool Bash selhal")
assertIn("bez nadávek", r); assertIn("ironick", r)
assertIsNone(reakce_na_chybu(P["vypnuto"], [], "x"))
r = pripominka(P["hospoda"]); assertNotIn("\n", r); assertIn("c-rude", r); assertIn("nálada hospoda", r); assertIn("jen v textu odpovědi", r)
assertIsNone(pripominka(P["klasika"])); assertIsNone(pripominka(P["vypnuto"]))
r = oznameni_zmeny(P["vypnuto"]); assertIn("vypnuto", r); assertIn("mluv normálně", r)
assertIn(pravidlo_session(P["hospoda"]), oznameni_zmeny(P["hospoda"]))
```

- [ ] **Step 2: Spusť, musí selhat**

Run: `python3 -m unittest tests.test_pravidla -v`
Expected: ERROR `No module named 'pravidla'`

- [ ] **Step 3: Implementuj `scripts/pravidla.py`**

Pravidlo pro `klasika` vychází z dnešního `INSTRUKCE_SESSION` v `nadavej.py`, doplněné o pojistky a větu o konverzaci.

- [ ] **Step 4: Spusť, musí projít**

Run: `python3 -m unittest discover -s tests -v`
Expected: všechny PASS

- [ ] **Step 5: Commit**

```bash
git add scripts/pravidla.py tests/test_pravidla.py
git commit -m "Pravidla: texty pro Clauda podle nálady a pojistky"
```

---

### Task 5: Hooky – nálada ve všech hoocích, nový UserPromptSubmit

**Files:**
- Modify: `scripts/nadavej.py`
- Modify: `hooks/hooks.json` (přidat `UserPromptSubmit` bez matcheru, příkaz `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/nadavej.py" UserPromptSubmit`, timeout 5)
- Test: `tests/test_nadavej.py` (rozšířit)

**Interfaces:**
- Consumes: Task 1 (`globalni_z_env`, `spocitej`, `nacti_projekt`, `nacti_oznamenou`, `uloz_oznamenou`, `uklid_sessions`), Task 2 (`vyber_hlasky`), Task 4 (`pravidlo_session`, `reakce_na_chybu`, `pripominka`, `oznameni_zmeny`)
- Produces: `obsluz(event: str, data: dict, env: Mapping[str, str]) -> str | None` (additionalContext nebo nic). `main()` volá `obsluz` v `try/except Exception` a vždy vrací 0. `bash_selhal` beze změny.

Chování `obsluz`:
- Projekt = `env["CLAUDE_PROJECT_DIR"]`, jinak `data["cwd"]`, jinak bez vrstvy projektu. Data = `env.get("CLAUDE_PLUGIN_DATA")`. Session = `data.get("session_id")`.
- `SessionStart`: `uloz_oznamenou(...)` vždy (i při vypnuté náladě), `uklid_sessions(...)` a vrátí `pravidlo_session(n)`.
- `UserPromptSubmit`: `o = nacti_oznamenou(...)`. Když `o is None`, uloží `n` a nic neoznamuje. Když `o != n`, přidá `oznameni_zmeny(n)` a uloží `n`. Pak přidá `pripominka(n)`, pokud není `None`. Části spojí `"\n"`, a když nic není, vrátí `None`.
- `PostToolUseFailure` a `PostToolUse` (Bash + `bash_selhal`): `reakce_na_chybu(n, vyber_hlasky(n.sprostost, n.humor), co_selhalo)`, kde `co_selhalo` je dnešní text („Tool X selhal: …“ / „Ten příkaz asi selhal“).

- [ ] **Step 1: Napiš failing testy**

`run_hook(event, data, env=None)` spouští skript s `os.environ` očištěným o `CLAUDE_PLUGIN_*` a `CLAUDE_PROJECT_DIR`, k tomu přidá `env`. Vrací `(json | None)` a kontroluje `returncode == 0`. Stávající testy používají tento helper beze změny asserce.

```python
OPT = lambda **kw: {f"CLAUDE_PLUGIN_OPTION_{k.upper()}": v for k, v in kw.items()}
ctx_of = lambda out: out["hookSpecificOutput"]["additionalContext"]
# soubor = cesta k obyčejnému souboru v dočasné složce (pod ním nejde vytvořit složku)
FAIL = {"tool_name": "Bash", "tool_error": "bash: foo: command not found", "session_id": "s1"}
assertIsNone(run_hook("PostToolUseFailure", FAIL, OPT(nalada="vypnuto")))
assertIsNone(run_hook("SessionStart", {"session_id": "s1"}, OPT(nalada="vypnuto")))
for _ in range(30):
    ctx = run_hook("PostToolUseFailure", FAIL, OPT(nalada="slusny"))["hookSpecificOutput"]["additionalContext"]
    assertLessEqual(sprostost_textu(ctx), 1)
assertIn("I v běžné konverzaci", ctx_of(run_hook("SessionStart", {"session_id": "s1"}, OPT(nalada="hospoda"))))
# paměť session (D = dočasná složka, ENV = {"CLAUDE_PLUGIN_DATA": D, "CLAUDE_PROJECT_DIR": "/p"})
run_hook("SessionStart", {"session_id": "s1"}, ENV)
assertIsNone(run_hook("UserPromptSubmit", {"session_id": "s1"}, ENV))                         # klasika, beze změny
ctx = ctx_of(run_hook("UserPromptSubmit", {"session_id": "s1"}, {**ENV, **OPT(nalada="vypnuto")}))
assertIn("mluv normálně", ctx)
assertIsNone(run_hook("UserPromptSubmit", {"session_id": "s1"}, {**ENV, **OPT(nalada="vypnuto")}))  # už oznámeno
uloz_projekt(D, "/p", {"nalada": "hospoda"})
assertIn("nálada hospoda", ctx_of(run_hook("UserPromptSubmit", {"session_id": "s1"}, ENV)))
ctx = ctx_of(run_hook("UserPromptSubmit", {"session_id": "s1"}, ENV))
assertIn("c-rude", ctx); assertNotIn("PRAVIDLO CHOVÁNÍ", ctx)                                  # jen připomínka
assertEqual(run_hook("UserPromptSubmit", {"session_id": "nova"}, ENV)["hookSpecificOutput"]["hookEventName"], "UserPromptSubmit")
# projekt z cwd, když chybí CLAUDE_PROJECT_DIR
uloz_projekt(D, "/q", {"nalada": "vypnuto"})
assertIsNone(run_hook("PostToolUseFailure", {**FAIL, "cwd": "/q"}, {"CLAUDE_PLUGIN_DATA": D}))
# Review Focus 1: bez dat / nezapisovatelná data → nespadne
assertIsNone(run_hook("UserPromptSubmit", {"session_id": "s1"}))
assertIn("PRAVIDLO CHOVÁNÍ", ctx_of(run_hook("SessionStart", {"session_id": "s1"}, {"CLAUDE_PLUGIN_DATA": f"{soubor}/pod"})))
# nevalidní stdin → exit 0, bez výstupu (helper s raw vstupem "{nesmysl")
```

- [ ] **Step 2: Spusť, musí selhat**

Run: `python3 -m unittest tests.test_nadavej -v`
Expected: nové testy FAIL (vypnuto pořád nadává, UserPromptSubmit nevrací nic), stávající PASS

- [ ] **Step 3: Implementuj `obsluz` v `scripts/nadavej.py` a uprav `hooks/hooks.json`**

- [ ] **Step 4: Spusť všechny testy, musí projít**

Run: `python3 -m unittest discover -s tests -v`
Expected: všechny PASS

- [ ] **Step 5: Commit**

```bash
git add scripts/nadavej.py hooks/hooks.json tests/test_nadavej.py
git commit -m "Hooky: nálada ze nastavení a projektu, UserPromptSubmit hlídá změny a konverzaci"
```

---

### Task 6: Příkaz `/c-rude:nalada`

**Files:**
- Create: `scripts/nalada.py`
- Create: `skills/nalada/SKILL.md`
- Test: `tests/test_nalada.py`

**Interfaces:**
- Consumes: Task 1 (`normalizuj_hodnotu`, `spocitej`, `nacti_projekt`, `uloz_projekt`, `smaz_projekt`, `uloz_oznamenou`, `PROFILY`), Task 4 (`popis`, `pravidlo_session`, `oznameni_zmeny`)
- Produces: CLI `python3 scripts/nalada.py --data DIR --projekt DIR --session ID --globalni "k=v;k=v" [argumenty…]`, `main(argv: list[str]) -> int`

Chování CLI:
- Hodnoty přepínačů, které jsou prázdné nebo začínají `${`, se berou jako nezadané. Bez `--projekt` se použije `os.getcwd()`. Bez `--data` skončí změna kódem 1 a hláškou „Nemám kam uložit nastavení (chybí data pluginu).“ Výpis stavu funguje i bez dat.
- Bez argumentů vypíše `popis(n)`, pro každou osu řádek `"<osa>: <hodnota> (<zdroj>)"` a seznam nálad s jejich hodnotami. Exit 0.
- Argument `zpet` volá `smaz_projekt`.
- Jeden argument bez `=` je nálada a volá `uloz_projekt(..., {"nalada": …})`.
- Argumenty `osa=hodnota` volají `uloz_projekt(..., {osa: …})`. Nelze je kombinovat s náladou v jednom volání.
- Neplatný vstup vrátí exit 2 a vypíše, co je platné (`vypnuto, slusny, klasika, kamarad, hospoda, dlazdic`, rozsahy os, `zpet`). Projekt se přitom nemění.
- Po změně vypíše `popis` a pak `oznameni_zmeny(n)` a zavolá `uloz_oznamenou(data, session, n)`.

`SKILL.md` (frontmatter + krátké tělo):
- `name: nalada`
- `description`: zobrazí nebo přepne náladu c-rude pro aktuální projekt. Použít jen na výslovnou žádost uživatele („buď slušnej“, „vypni nadávky“, „můžeš se rozjet“), nikdy sám od sebe.
- `argument-hint: "[nálada | osa=hodnota … | zpet]"`
- `allowed-tools: Bash(python3 ${CLAUDE_PLUGIN_ROOT}/scripts/nalada.py *)`
- Tělo: spusť přesně `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/nalada.py --data "${CLAUDE_PLUGIN_DATA}" --projekt "${CLAUDE_PROJECT_DIR}" --session "${CLAUDE_SESSION_ID}" --globalni "nalada=${user_config.nalada};sprostost=${user_config.sprostost};ironie=${user_config.ironie};humor=${user_config.humor};konverzace=${user_config.konverzace}" $ARGUMENTS`. Když uživatel náladu popsal slovy, převeď to na argument. Výsledek shrň jednou větou. Pokud výstup obsahuje nové pravidlo, řiď se jím od teď místo předchozího.

- [ ] **Step 1: Napiš failing testy** (subprocess, `D` = dočasná složka, `BASE = ["--data", D, "--projekt", "/p", "--session", "s1"]`)

```python
out = cli(*BASE); assertEqual(out.returncode, 0); assertIn(popis(PROFILY["klasika"]), out.stdout)
assertIn("sprostost: 4 (výchozí)", out.stdout); assertIn("dlazdic", out.stdout)
out = cli(*BASE, "--globalni", "nalada=hospoda;ironie=${user_config.ironie}")
assertIn("sprostost: 3 (nastavení pluginu)", out.stdout)
cli(*BASE, "hospoda"); assertEqual(nacti_projekt(D, "/p"), {"nalada": "hospoda"})
assertEqual(nacti_oznamenou(D, "s1"), PROFILY["hospoda"])
cli(*BASE, "ironie=0"); assertIn("ironie: 0 (projekt)", cli(*BASE).stdout)
cli(*BASE, "Slušný"); assertEqual(nacti_projekt(D, "/p"), {"nalada": "slusny"})
cli(*BASE, "ironie=3", "sprostost=1"); assertEqual(nacti_projekt(D, "/p"), {"nalada": "slusny", "ironie": "3", "sprostost": "1"})
assertIn("mluv normálně", cli(*BASE, "vypnuto").stdout)
cli(*BASE, "zpet"); assertEqual(nacti_projekt(D, "/p"), {}); assertEqual(nacti_oznamenou(D, "s1"), PROFILY["klasika"])
for spatne in (["blbost"], ["sprostost=9"], ["hospoda", "ironie=1"]):
    out = cli(*BASE, *spatne); assertEqual(out.returncode, 2); assertIn("slusny", out.stdout + out.stderr)
assertEqual(nacti_projekt(D, "/p"), {})
out = cli("--data", "${CLAUDE_PLUGIN_DATA}", "--projekt", "/p", "hospoda"); assertEqual(out.returncode, 1)
cli("--data", D, "--projekt", "", "kamarad", cwd=f"{D}/proj")   # složku předem vytvořit
assertEqual(nacti_projekt(D, f"{D}/proj"), {"nalada": "kamarad"})
```

- [ ] **Step 2: Spusť, musí selhat**

Run: `python3 -m unittest tests.test_nalada -v`
Expected: FAIL (`nalada.py` neexistuje, nenulový návratový kód)

- [ ] **Step 3: Implementuj `scripts/nalada.py` (argparse + `parse_known_args` pro poziční argumenty) a `skills/nalada/SKILL.md`**

- [ ] **Step 4: Spusť všechny testy, musí projít**

Run: `python3 -m unittest discover -s tests -v`
Expected: všechny PASS

- [ ] **Step 5: Commit**

```bash
git add scripts/nalada.py skills/nalada/SKILL.md tests/test_nalada.py
git commit -m "Příkaz /c-rude:nalada: zobrazení a přepnutí nálady pro projekt"
```

---

### Task 7: Nastavení pluginu, README, vydání 1.3.0

**Files:**
- Modify: `.claude-plugin/plugin.json` (`version: "1.3.0"`, `userConfig`)
- Modify: `README.md`
- Modify: `install.sh` (na konci nápověda `/plugin configure c-rude@c-rude`)

`userConfig` (všechno `type: "string"` s `options`):

| klíč | title | options | default |
|---|---|---|---|
| `nalada` | Nálada | `vypnuto, slusny, klasika, kamarad, hospoda, dlazdic` | `klasika` |
| `sprostost` | Sprostost (0–4) | `podle nálady, 0, 1, 2, 3, 4` | `podle nálady` |
| `ironie` | Ironie (0–3) | `podle nálady, 0, 1, 2, 3` | `podle nálady` |
| `humor` | Humor (0–3) | `podle nálady, 0, 1, 2, 3` | `podle nálady` |
| `konverzace` | V běžné konverzaci | `podle nálady, vypnuto, bez-nadavek, naplno` | `podle nálady` |

`description` u každého pole: jednou větou, co osa dělá (podle tabulky os ve specu).

README: nová sekce „Nastavení“ (osy, tabulka nálad, pojistky, `/plugin configure c-rude@c-rude`, `claude plugin install … --config nalada=slusny`, příkaz `/c-rude:nalada` s příklady, „vyžaduje Claude Code ≥ 2.1.271“). Sekce „Jak to funguje“ doplnit o UserPromptSubmit. Odstavec o slovníku přepsat na `SKUPINY` v `nadavky.py`, sprostost se určuje sama podle `KORENY` v `slovnik.py`. Příklad testu skriptu bez Clauda doplnit o `CLAUDE_PLUGIN_OPTION_NALADA=slusny`.

- [ ] **Step 1: Uprav `plugin.json`, `README.md`, `install.sh`**

- [ ] **Step 2: Validace manifestu**

Run: `claude plugin validate .`
Expected: bez chyb

- [ ] **Step 3: Celá sada testů**

Run: `python3 -m unittest discover -s tests -v`
Expected: všechny PASS

- [ ] **Step 4: Ruční kontrola skriptů bez Clauda**

Run: `echo '{"tool_name":"Bash","tool_error":"exit 1"}' | CLAUDE_PLUGIN_OPTION_NALADA=slusny python3 scripts/nadavej.py PostToolUseFailure`
Expected: JSON s additionalContext bez slov sprostších než „sakra“

- [ ] **Step 5: Commit**

```bash
git add .claude-plugin/plugin.json README.md install.sh
git commit -m "Vydání 1.3.0: nastavení nálady v /plugin configure, README"
```

- [ ] **Step 6: Předat uživateli ruční ověření v Claude Code** (po přeinstalaci podle README):
  `/plugin configure c-rude@c-rude` ukáže 5 polí. `/c-rude:nalada` ukáže stav. `/c-rude:nalada hospoda` se projeví od další zprávy. Přepnutí na `vypnuto` v druhém okně vypne i první okno (při jeho další zprávě). Ověřit, že `${user_config.*}`, `${CLAUDE_PLUGIN_DATA}` a `${CLAUDE_SESSION_ID}` se ve skillu dosadí (výpis stavu ukazuje zdroj „nastavení pluginu“ po změně v `/plugin configure`).
