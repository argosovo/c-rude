# c-rude: příběh session – plán implementace

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Stupňování nadávek v sérii chyb, oslava opraveného příkazu a osobní statistika (`/c-rude:skore` + občasné zmínky).

**Architecture:** Nový modul `scripts/pribeh.py` (klíč příkazu, série, cílová úroveň) a `scripts/statistika.py` (deník událostí, denní součty, zmínky, výpočet skóre). Slovník dostane oslavy a pojmenované kořeny, pravidla texty pro sérii, oslavu a zmínku. `nadavej.py` to propojí v hoocích (nově i `Stop`), `skore.py` + skill dělají `/c-rude:skore`.

**Tech Stack:** Python 3.10+ (běží i na 3.9), jen stdlib, `unittest`, hooky a skilly Claude Code.

**Spec:** `docs/superpowers/specs/2026-11-26-pribeh-session-design.md` (navazuje na `…-nastaveni-nalady-design.md`)

## Global Constraints

- Větev `pribeh-session` vychází z `nalady`.
- Python stdlib, kompatibilní s 3.9: `Optional[...]`, žádné `X | Y` za běhu.
- Hook **nikdy nespadne** (exit 0) a Stop hook **nikdy nic nevypíše** (žádné „block“). Chyba ve statistice nesmí shodit reakci na chybu: zápisy statistiky jsou obalené `try/except`.
- Při platné náladě `vypnuto` se nic nezapisuje, série se nesleduje a hooky mlčí (kromě jednorázového oznámení změny z minula).
- Stupňování nikdy nepřekročí sprostost nálady: `c = min(S, max(1, S − 2 + (série − 1)))` pro S > 0.
- Série vyprší po **600 s** od poslední chyby. Oslava jen u Bash, jen klíč, který selhal **≥ 2×**. Po příkazu s `|`, `||` nebo `;` se neslaví ani nenuluje.
- Rezignační skupiny od **5. chyby**: `kdyz-uz-to-nejde`, `vypovedi`, `hyperbola-zkazy`.
- Milníky: 10, 25, 50, 100, pak každých 100. Rekord = maximum minulých dní v `denni.json`. Hlásí se jednou za den, první den se nehlásí.
- Data: `${DATA}/statistika/YYYY-MM.jsonl` (deník, hooky jen připisují), `${DATA}/statistika/denni.json` (`{"YYYY-MM-DD": počet}`), `${DATA}/statistika/zminka.json` (`{"cekajici": str|null, "rekord_nahlasen": "YYYY-MM-DD"|null}`), `${DATA}/sessions/<id>.json` (`{"nalada": {...}, "serie": {...}}`, starý plochý formát s náladou se musí přečíst).
- Texty česky, výstup skóre podle náčrtu ve specu.
- Verze 1.4.0.

## Review Focus

1. **Obří transcript** (desítky MB): Stop hook čte jen posledních 1 000 000 bajtů a skončí včas (Task 4).
2. **Poškozený deník nebo `denni.json`** (useknutý řádek, nevalidní JSON): špatné řádky se přeskočí, skóre se spočítá ze zbytku a hooky nespadnou (Task 4).
3. **Nadávka v bloku kódu nebo v inline kódu v Claudově odpovědi**: nepočítá se. Text z `api-request-blob` a z výsledků nástrojů se nepočítá (Task 4).
4. **Divné Bash příkazy** (prázdný, neuzavřená uvozovka, jen `cd x`): `klic_prikazu` vrátí řetězec a nespadne (Task 1).
5. **Souběh dvou oken**: připisování do deníku je po řádcích (`O_APPEND`), `denni.json` se zapisuje atomicky (Task 4).

---

### Task 1: Série a klíč příkazu, stav session

**Files:**
- Create: `scripts/pribeh.py`
- Modify: `scripts/konfigurace.py` (stav session jako `{"nalada", "serie"}`)
- Test: `tests/test_pribeh.py`, `tests/test_konfigurace.py` (doplnit)
- Commit spolu s `docs/superpowers/specs/2026-11-26-pribeh-session-design.md` a tímto plánem

**Interfaces:**
- Produces (`pribeh.py`):
  - `SERIE_TIMEOUT_S = 600`
  - `@dataclass(frozen=True) class Serie: delka: int = 0; posledni_chyba: float = 0.0; klice: dict = field(default_factory=dict)`, `do_dict() -> dict`, `@staticmethod z_dict(d) -> Serie` (cokoliv nevalidního → `Serie()`)
  - `klic_prikazu(prikaz: str) -> str`
  - `je_slozeny(prikaz: str) -> bool`
  - `zaznamenej_chybu(s: Serie, klic: Optional[str], ted: float) -> Serie`: po vypršení začne od nuly, `delka + 1`, `klice[klic] += 1`
  - `vyhodnot_uspech(s: Serie, klic: str, ted: float) -> tuple[Serie, int]`: vrací `(nová série, počet pokusů k oslavě nebo 0)`. Když klíč v sérii padal, vrátí `Serie()` a pokusy (jen pokud ≥ 2, jinak 0). Když nepadal nebo série vypršela, vrátí `(s, 0)`, resp. `(Serie(), 0)`.
  - `cilova_sprostost(sprostost: int, delka: int) -> int`
- Produces (`konfigurace.py`):
  - `nacti_stav_session(data_dir: Optional[str], session_id: str) -> dict`: klíče `nalada` (dict|None) a `serie` (dict|None)
  - `uloz_stav_session(data_dir: Optional[str], session_id: str, stav: dict) -> None` (polyká `OSError`)
  - `nacti_oznamenou`/`uloz_oznamenou` beze změny signatury, nově nad stavem (zachovají `serie`)

Tokenizace pro oba parsery: `shlex.shlex(prikaz, posix=True, punctuation_chars=True)`, `whitespace_split=True`. Při `ValueError` (neuzavřená uvozovka) fallback `prikaz.split()`. Prefix `cd X &&` (opakovaně) se zahodí. Klíč se bere z prvního segmentu do operátoru (`&&`, `||`, `|`, `;`). Na začátku segmentu se přeskočí `VAR=hodnota`, `sudo`, `env` (+ jeho `VAR=…`), `time`, `nice`, `timeout` (+ přepínače `-…` a délka). Spouštěče s podpříkazem: `npm pnpm yarn bun cargo go make git docker uv poetry gradle mvn dotnet` → 2 tokeny, `npm|pnpm|yarn run X` → 3. `python python3 node bash sh`: s `-m` → 3 tokeny, jinak + první nepřepínačový argument.

- [ ] **Step 1: Vytvoř větev a napiš failing testy**

`git checkout -b pribeh-session` (z `nalady`).

```python
for prikaz, klic in [("pytest tests/x.py -k y", "pytest"),
        ("python3 -m unittest discover -s tests", "python3 -m unittest"), ("python -m pytest -x", "python -m pytest"),
        ("npm test", "npm test"), ("npm run build -- --watch", "npm run build"), ("make", "make"), ("make check", "make check"),
        ("cd /x && FOO=1 sudo timeout 30 pytest -q", "pytest"), ("time env A=b cargo test --release", "cargo test"),
        ("python3 scripts/x.py a", "python3 scripts/x.py"), ("node build.js", "node build.js"),
        ("pytest 2>&1 | tail -5", "pytest"), ("", ""), ("echo 'neuzavřená", "echo"), ("cd x", "cd")]:
    assertEqual(klic_prikazu(prikaz), klic, prikaz)
for prikaz, slozeny in [("pytest 2>&1 | tail", True), ("pytest; echo", True), ("pytest || true", True),
        ("cd x && pytest", False), ("pytest && echo ok", False), ("echo 'a|b'", False)]:
    assertEqual(je_slozeny(prikaz), slozeny, prikaz)
s = zaznamenej_chybu(Serie(), "pytest", 1000.0); s = zaznamenej_chybu(s, "pytest", 1100.0)
assertEqual((s.delka, s.klice), (2, {"pytest": 2}))
assertEqual(zaznamenej_chybu(s, "pytest", 1100.0 + 601).delka, 1)                 # vypršelo
assertEqual(zaznamenej_chybu(s, None, 1200.0).klice, {"pytest": 2})                 # ne-Bash chyba
assertEqual(vyhodnot_uspech(s, "pytest", 1200.0), (Serie(), 2))
assertEqual(vyhodnot_uspech(s, "ls", 1200.0), (s, 0))
s1 = zaznamenej_chybu(Serie(), "make", 1000.0)
assertEqual(vyhodnot_uspech(s1, "make", 1010.0), (Serie(), 0))                      # 1 pokus: tichý reset
assertEqual(vyhodnot_uspech(s, "pytest", 1100.0 + 601), (Serie(), 0))
assertEqual([cilova_sprostost(4, d) for d in (1, 2, 3, 9)], [2, 3, 4, 4])
assertEqual([cilova_sprostost(3, d) for d in (1, 2, 3)], [1, 2, 3])
assertEqual([cilova_sprostost(1, d) for d in (1, 5)], [1, 1]); assertEqual(cilova_sprostost(0, 3), 0)
assertEqual(Serie.z_dict(s.do_dict()), s); assertEqual(Serie.z_dict({"delka": "x"}), Serie()); assertEqual(Serie.z_dict(None), Serie())
# konfigurace: starý plochý soubor session, zachování série
zapiš do sessions/old.json asdict(K) → assertEqual(nacti_oznamenou(d, "old"), K)
uloz_stav_session(d, "s", {"nalada": None, "serie": {"delka": 2}}); uloz_oznamenou(d, "s", K)
assertEqual(nacti_stav_session(d, "s")["serie"], {"delka": 2}); assertEqual(nacti_oznamenou(d, "s"), K)
assertEqual(nacti_stav_session(None, "s"), {"nalada": None, "serie": None})
```

- [ ] **Step 2: Spusť, musí selhat**

Run: `python3 -m unittest tests.test_pribeh tests.test_konfigurace -v`
Expected: ERROR `No module named 'pribeh'`, ImportError `nacti_stav_session`

- [ ] **Step 3: Implementuj `pribeh.py` a stav session v `konfigurace.py`**

- [ ] **Step 4: Spusť všechny testy, musí projít**

Run: `python3 -m unittest discover -s tests -v`
Expected: všechny PASS

- [ ] **Step 5: Commit**

```bash
git add scripts/pribeh.py scripts/konfigurace.py tests/test_pribeh.py tests/test_konfigurace.py docs/superpowers/specs/2026-11-26-pribeh-session-design.md docs/superpowers/plans/2026-11-26-pribeh-session.md
git commit -m "Příběh session: série chyb, klíč příkazu, stav session"
```

---

### Task 2: Slovník – výběr podle série, oslavy, pojmenované kořeny

**Files:**
- Modify: `scripts/slovnik.py`, `scripts/nadavky.py` (nový slovník `OSLAVY`)
- Test: `tests/test_slovnik.py`

**Interfaces:**
- Consumes: `cilova_sprostost` (Task 1), `PROFILY` (konfigurace)
- Produces:
  - `KORENY` jako trojice `(úroveň, regex, název)`. Názvy: `p[íi]č`→„píča“, `kokot`, `zmrd`, `čur[áa]k`→„čurák“, `jeb`→„jebat“, `šuk`→„šukat“, `kurv`/`kurev`→„kurva“, `hajzl`, srací kořeny→„srát“, `prdel`, `hovn`→„hovno“, `hovad`→„hovado“, `vole`/`vůl`→„vůl“, `kráv`→„kráva“, `debil`, `poser`, `sakra`/`ksakru`→„sakra“, `kruci`→„krucinál“, `himl`, `hergot`, `háj`→„do háje“, `safra`, `zatracen`→„zatraceně“, `ježiš`, `prčic`→„do prčic“, `blb`→„blbost“, `pitom`→„pitomost“, `idiot`
  - `spocitej_nadavky(text: str) -> dict[str, int]`: počet výskytů (`findall`) podle názvu, jen nenulové
  - `REZIGNACE = ("kdyz-uz-to-nejde", "vypovedi", "hyperbola-zkazy")`
  - `vyber_pro_serii(sprostost: int, humor: int, delka: int, rng=None) -> list[str]`: c = `cilova_sprostost`, úrovně `max(0, c−1)…c`, humor ≤. Od `delka ≥ 5` jen rezignační skupiny, pokud v nich něco je. Prázdné okno → fallback `okno(S, H)`. Počet podle `POCET`. S ≤ 0 → `[]`.
  - `okno_oslav(sprostost: int, humor: int) -> list[Hlaska]` (okno N−2…N), `vyber_oslavu(sprostost: int, humor: int, rng=None) -> Optional[str]`
  - `nadavky.OSLAVY: dict[str, tuple[int, list[str]]]`: `oslava-slusna` (humor 1, úroveň 0–1, ≥ 18), `oslava-pepr` (humor 2, úroveň 2, ≥ 12), `oslava-sprosta` (humor 2, úroveň 3–4, ≥ 15)

- [ ] **Step 1: Napiš failing testy**

```python
assertEqual(spocitej_nadavky("Kurva, kurva! Do prdele, ty vole."), {"kurva": 2, "prdel": 1, "vůl": 1})
assertEqual(spocitej_nadavky("To je ale sranda."), {})
assertTrue(all(len(k) == 3 for k in KORENY))
rng = random.Random(2)
for S, H, d in [(3, 3, 1), (3, 3, 2), (4, 3, 1), (4, 3, 3), (1, 1, 4)]:
    c = cilova_sprostost(S, d)
    for _ in range(50):
        assertTrue(all(max(0, c - 1) <= sprostost_textu(t) <= c for t in vyber_pro_serii(S, H, d, rng)))
rez = {h.text for h in vsechny_hlasky() if h.skupina in REZIGNACE}
for _ in range(50): assertTrue(set(vyber_pro_serii(3, 3, 5, rng)) <= rez)
assertEqual(vyber_pro_serii(0, 3, 3), [])
for nazev, n in PROFILY.items():
    if n.sprostost: assertGreaterEqual(len(okno_oslav(n.sprostost, n.humor)), 10, nazev)
for sk, (humor, lo, hi, minimum) in {"oslava-slusna": (1, 0, 1, 18), "oslava-pepr": (2, 2, 2, 12), "oslava-sprosta": (2, 3, 4, 15)}.items():
    h, texty = OSLAVY[sk]; assertEqual(h, humor); assertGreaterEqual(len(texty), minimum)
    assertEqual([t for t in texty if not lo <= sprostost_textu(t) <= hi], [])
assertIsNone(vyber_oslavu(0, 3)); assertIn(vyber_oslavu(1, 1, rng), {h.text for h in okno_oslav(1, 1)})
OSLAVY_TEXTY = [t for _, (_, tt) in OSLAVY.items() for t in tt]
assertTrue(set(OSLAVY_TEXTY).isdisjoint({h.text for h in vsechny_hlasky()}))
```

- [ ] **Step 2: Spusť, musí selhat**

Run: `python3 -m unittest tests.test_slovnik -v`
Expected: ImportError (`spocitej_nadavky`, `OSLAVY`)

- [ ] **Step 3: Implementuj a napiš oslavy**

Oslavy drží pravidla slovníku: na Clauda, situaci, stroj. Příklady tónu: „Hurá, ono to jede.“, „No konečně, do prdele!“, „Ani nevím, co jsem udělal, ale funguje to.“

- [ ] **Step 4: Spusť všechny testy, musí projít**

Run: `python3 -m unittest discover -s tests -v`
Expected: všechny PASS

- [ ] **Step 5: Commit**

```bash
git add scripts/slovnik.py scripts/nadavky.py tests/test_slovnik.py
git commit -m "Slovník: výběr podle série, oslavy, pojmenované kořeny"
```

---

### Task 3: Pravidla – série, oslava, zmínka

**Files:**
- Modify: `scripts/pravidla.py`
- Test: `tests/test_pravidla.py`

**Interfaces:**
- Consumes: `cilova_sprostost` (Task 1), `Nalada`, `PROFILY`
- Produces:
  - `reakce_na_chybu(n: Nalada, hlasky: List[str], co_selhalo: str, serie: int = 1) -> Optional[str]`: omezení v pokynu podle **cílové** úrovně `c` (ne podle S). Od `serie ≥ 2` přidá „Tohle je už {serie}. chyba za sebou“ + pokyn přitvrdit v mezích nálady. Při S = 0 místo toho „ironie může přitvrdit“.
  - `oslava(n: Nalada, hlaska: Optional[str], pokusu: int) -> Optional[str]`: `None` při `vypnuta`, jinak hláška (pokud je) + „Konečně to prošlo, po {pokusu} pokusech. Krátce to oslav…“ + `({popis(n)})`. Při S = 0 „bez nadávek“.
  - `zminka(dnes: int, rekord: Optional[int], novy_rekord: bool) -> str`

- [ ] **Step 1: Napiš failing testy**

```python
r = reakce_na_chybu(P["hospoda"], ["Sakra."], "Tool Bash selhal", serie=1)
assertLessEqual(sprostost_textu(r), 1); assertNotIn("za sebou", r)
r = reakce_na_chybu(P["hospoda"], ["Kurva!"], "Tool Bash selhal", serie=3)
assertIn("už 3. chyba za sebou", r); assertIn("Kurva", r)
assertIn("ironie může přitvrdit", reakce_na_chybu(Nalada("x", 0, 2, 0, "vypnuto"), [], "Tool Bash selhal", serie=2))
r = oslava(P["hospoda"], "No konečně, do prdele!", 3)
assertTrue(r.startswith("No konečně, do prdele!")); assertIn("po 3 pokusech", r); assertIn(popis(P["hospoda"]), r)
assertIn("bez nadávek", oslava(Nalada("x", 0, 2, 1, "vypnuto"), None, 2)); assertIsNone(oslava(P["vypnuto"], "x", 2))
assertIn("10. nadávka", zminka(10, 23, False)); assertIn("rekord je 23", zminka(10, 23, False))
assertIn("nový denní rekord", zminka(24, 23, True)); assertNotIn("rekord", zminka(10, None, False))
# stávající test test_klasika_s_hlaskou dál platí (serie výchozí 1)
```

- [ ] **Step 2: Spusť, musí selhat**

Run: `python3 -m unittest tests.test_pravidla -v`
Expected: ImportError (`oslava`, `zminka`) / TypeError (`serie`)

- [ ] **Step 3: Implementuj**

- [ ] **Step 4: Spusť všechny testy, musí projít**

Run: `python3 -m unittest discover -s tests -v`
Expected: všechny PASS

- [ ] **Step 5: Commit**

```bash
git add scripts/pravidla.py tests/test_pravidla.py
git commit -m "Pravidla: texty pro sérii chyb, oslavu a zmínku statistiky"
```

---

### Task 4: Statistika – deník, nadávky z transcriptu, denní součty, skóre

**Files:**
- Create: `scripts/statistika.py`
- Test: `tests/test_statistika.py`

**Interfaces:**
- Consumes: `spocitej_nadavky` (Task 2), `zminka` (Task 3)
- Produces:
  - `zapis_udalost(data_dir: Optional[str], druh: str, ted: Optional[datetime] = None, **pole) -> None`: řádek `{"t": iso, "druh": …, **pole}` do `statistika/YYYY-MM.jsonl`, otevřené s `"a"`, jeden `write`, polyká `OSError`
  - `nacti_udalosti(data_dir: Optional[str]) -> list[dict]`: všechny měsíce, seřazené podle `t`, špatné řádky přeskočí
  - `odstran_kod(text: str) -> str`: bez ```` ```…``` ```` a `` `…` ``
  - `text_odpovedi(transcript_path: str, max_bajtu: int = 1_000_000) -> str`: z konce souboru (`seek`). Záznamy `type == "assistant"`, ne `isSidechain`, bloky `type == "text"` za poslední skutečnou zprávou uživatele (`type == "user"`, ne `isMeta`, obsah `str` nebo bloky bez `tool_result`). Spojené `"\n"`, po `odstran_kod`. Chybějící soubor → `""`.
  - `pricti_den(data_dir: Optional[str], datum: str, pocet: int) -> tuple[int, int, Optional[int]]`: `(před, po, rekord_z_jiných_dní nebo None)`, atomický zápis `denni.json`
  - `milnik(pred: int, po: int) -> Optional[int]`
  - `naplanuj_zminku(data_dir: Optional[str], datum: str, pred: int, po: int, rekord: Optional[int]) -> None`: nový rekord, když `rekord is not None and pred <= rekord < po` a `rekord_nahlasen != datum`
  - `vezmi_zminku(data_dir: Optional[str]) -> Optional[str]`: vrátí a vynuluje `cekajici`
  - `sklonuj(n: int, tvary: tuple) -> str`, např. `sklonuj(5, ("nadávka", "nadávky", "nadávek")) == "5 nadávek"`
  - `skore(udalosti: list[dict], ted: datetime) -> str`
  - `smaz(data_dir: str) -> None`: smaže složku `statistika/`

Upřesnění specu (výpočet „nejdéle bez chyby“): session nezapisuje svůj konec, proto úsek končí poslední událostí té session (jakéhokoliv druhu), ne „teď“. Jinak by dávno zavřená session hlásila hodiny bez chyby.

- [ ] **Step 1: Napiš failing testy**

```python
# deník (D = dočasná složka, T = datetime(2026, 11, 26, 12, 0))
zapis_udalost(D, "chyba", ted=datetime(2026, 11, 26, 9, 30), session="s1", tool="Bash", klic="pytest", serie=1)
with open(f"{D}/statistika/2026-11.jsonl", "a") as f: f.write('{useknutý\n')
assertEqual([u["druh"] for u in nacti_udalosti(D)], ["chyba"])
zapis_udalost(f"{soubor}/pod", "start")                                               # nespadne
# transcript: user str "ahoj", assistant text "Kurva, nejde to. ```kurva v kódu``` a `prdel`",
# user tool_result, assistant tool_use, assistant text "Do prdele.", api-request-blob s textem "kurva kurva",
# předtím starší user str + assistant "Hovno." (nesmí se započítat)
assertEqual(spocitej_nadavky(text_odpovedi(TR)), {"kurva": 1, "prdel": 1})
assertEqual(text_odpovedi(f"{D}/neni.jsonl"), "")
# obří transcript: 30 MB balastu před posledním promptem, text_odpovedi doběhne < 1 s a najde poslední odpověď
assertEqual(odstran_kod("a ```b``` c `d` e"), "a  c  e")
# denní součty
assertEqual(pricti_den(D, "2026-11-20", 23), (0, 23, None))
assertEqual(pricti_den(D, "2026-11-26", 9), (0, 9, 23)); assertEqual(pricti_den(D, "2026-11-26", 2), (9, 11, 23))
open(f"{D}/statistika/denni.json", "w").write("{nesmysl"); assertEqual(pricti_den(D, "2026-11-26", 1), (0, 1, None))
assertEqual([milnik(9, 11), milnik(11, 12), milnik(99, 130), milnik(240, 310), milnik(0, 9)], [10, None, 100, 300, None])
# zmínky
naplanuj_zminku(D, "2026-11-26", 9, 11, 23); z = vezmi_zminku(D); assertIn("11. nadávka", z); assertIsNone(vezmi_zminku(D))
naplanuj_zminku(D, "2026-11-26", 23, 24, 23); assertIn("nový denní rekord", vezmi_zminku(D))
naplanuj_zminku(D, "2026-11-26", 26, 27, 23); assertIsNone(vezmi_zminku(D))           # žádný milník, rekord už hlášen
naplanuj_zminku(D, "2026-11-27", 3, 4, None); assertIsNone(vezmi_zminku(D))
# skóre (události: start s1 9:00; chyba s1 9:30 pytest serie 1; chyba s1 9:31 pytest serie 2;
#  nadavky s1 9:31 {kurva:2, prdel:1} 3; oslava s1 9:40 pytest 2; chyba s1 10:17 Edit serie 1;
#  nadavky s1 10:20 {prdel:2} 2; 2026-11-24: chyba s0 14:00, nadavky s0 {kurva:9} 9; 2026-11-10: nadavky s9 {sakra:1} 1)
out = skore(U, T)
assertIn("5 nadávek (3× prdel, 2× kurva), 3 chyby, 1 oslava", out)
assertIn("nejdelší série: 2 chyby (pytest, 09:31)", out); assertIn("nejdéle bez chyby 46 min", out)
assertIn("14 nadávek, 4 chyby, 1 oslava", out)                                       # týden
assertIn("15 nadávek od 10. 11.", out); assertIn("nejsprostší den: út 24. 11. (9)", out)
assertEqual(skore([], T), "Zatím žádná statistika.")
assertEqual([sklonuj(n, ("chyba", "chyby", "chyb")) for n in (1, 3, 5, 0)], ["1 chyba", "3 chyby", "5 chyb", "0 chyb"])
smaz(D); assertEqual(nacti_udalosti(D), [])
```

- [ ] **Step 2: Spusť, musí selhat**

Run: `python3 -m unittest tests.test_statistika -v`
Expected: ERROR `No module named 'statistika'`

- [ ] **Step 3: Implementuj `scripts/statistika.py`**

Formát `skore` (popisky zarovnané na 9 znaků, řádek se sérií jen když dnes nějaká byla, top 3 slova):

```text
Dnes     5 nadávek (3× prdel, 2× kurva), 3 chyby, 1 oslava
         nejdelší série: 2 chyby (pytest, 09:31) · nejdéle bez chyby 46 min
Týden    14 nadávek, 4 chyby, 1 oslava
Celkem   15 nadávek od 10. 11. · nejsprostší den: út 24. 11. (9)
```

- [ ] **Step 4: Spusť všechny testy, musí projít**

Run: `python3 -m unittest discover -s tests -v`
Expected: všechny PASS

- [ ] **Step 5: Commit**

```bash
git add scripts/statistika.py tests/test_statistika.py
git commit -m "Statistika: deník událostí, nadávky z odpovědí, denní součty, zmínky, skóre"
```

---

### Task 5: Hooky – stupňování, oslava, Stop, zmínky

**Files:**
- Modify: `scripts/nadavej.py`, `hooks/hooks.json` (přidat `Stop` bez matcheru, `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/nadavej.py" Stop`, timeout 5)
- Test: `tests/test_nadavej.py`

**Interfaces:**
- Consumes: Task 1 (`Serie`, `klic_prikazu`, `je_slozeny`, `zaznamenej_chybu`, `vyhodnot_uspech`, `nacti_stav_session`, `uloz_stav_session`), Task 2 (`vyber_pro_serii`, `vyber_oslavu` – importovat líně jako dnes `_hlasky`), Task 3 (`reakce_na_chybu(..., serie)`, `oslava`), Task 4 (`zapis_udalost`, `text_odpovedi`, `spocitej_nadavky`, `pricti_den`, `naplanuj_zminku`, `vezmi_zminku`)

Chování `obsluz` (při `nalada.vypnuta` vždy jen dosavadní chování: SessionStart/UserPromptSubmit oznámení, nic jiného):
- `SessionStart`: navíc `zapis_udalost(start, session)`.
- `PostToolUseFailure` a `PostToolUse` Bash se selháním: klíč = `klic_prikazu(tool_input.command)` u Bash, jinak `None`. `zaznamenej_chybu` s `time.time()`, uložit stav, `zapis_udalost(chyba, session, tool, klic, serie)`, `reakce_na_chybu(n, vyber_pro_serii(S, H, delka), co_selhalo, delka)`.
- `PostToolUse` Bash úspěšný: když `je_slozeny`, nic. Jinak `vyhodnot_uspech`, uložit stav. Při pokusech ≥ 2 `zapis_udalost(oslava, session, klic, pokusu)` a `oslava(n, vyber_oslavu(S, H), pokusu)`.
- `UserPromptSubmit`: navíc na konec `vezmi_zminku(data)`, pokud není `None`.
- `Stop`: `text_odpovedi(data["transcript_path"])` → `spocitej_nadavky`. Když není prázdné: `zapis_udalost(nadavky, session, slova, celkem)`, `pricti_den(dnešní datum)`, `naplanuj_zminku`. Vrací vždy `None`.

- [ ] **Step 1: Napiš failing testy** (`ENV` s dočasnými daty jako v `PametSession`)

```python
BASH = lambda cmd, err=True, s="s1": ({"tool_name": "Bash", "tool_input": {"command": cmd}, "tool_error": "exit 1", "session_id": s}
        if err else {"tool_name": "Bash", "tool_input": {"command": cmd}, "tool_response": {"stdout": "ok", "stderr": "", "interrupted": False}, "session_id": s})
c1 = ctx_of(run_hook("PostToolUseFailure", BASH("pytest -q"), ENV)); assertNotIn("za sebou", c1)
c2 = ctx_of(run_hook("PostToolUseFailure", BASH("pytest -q"), ENV)); assertIn("už 2. chyba za sebou", c2)
o = ctx_of(run_hook("PostToolUse", BASH("pytest -x", err=False), ENV)); assertIn("po 2 pokusech", o)
assertIsNone(run_hook("PostToolUse", BASH("pytest -x", err=False), ENV))                     # série už skončila
assertEqual([u["druh"] for u in nacti_udalosti(D)], ["chyba", "chyba", "oslava"])
# roura neslaví a nenuluje
run_hook("PostToolUseFailure", BASH("make"), ENV); run_hook("PostToolUseFailure", BASH("make"), ENV)
assertIsNone(run_hook("PostToolUse", BASH("make 2>&1 | tail", err=False), ENV))
assertIn("po 2 pokusech", ctx_of(run_hook("PostToolUse", BASH("make", err=False), ENV)))
# jeden pokus: tichý reset
run_hook("PostToolUseFailure", BASH("ls /x"), ENV); assertIsNone(run_hook("PostToolUse", BASH("ls /x", err=False), ENV))
# vypnuto: nic se nezapisuje
D2 + OPT(nalada="vypnuto"): PostToolUseFailure, PostToolUse, Stop → None a nacti_udalosti(D2) == []
# Stop: transcript s „Kurva!“ → událost nadavky {kurva: 1}; výstup prázdný; returncode 0
# Stop s denni.json {dnes: 9, "2026-11-20": 23} a odpovědí „Kurva, kurva.“ → další UserPromptSubmit obsahuje „11. nadávka“, ten po něm ne
# Stop bez transcript_path / s neexistujícím souborem → None, returncode 0
```

- [ ] **Step 2: Spusť, musí selhat**

Run: `python3 -m unittest tests.test_nadavej -v`
Expected: nové testy FAIL, stávající PASS

- [ ] **Step 3: Implementuj v `nadavej.py`, přidej `Stop` do `hooks/hooks.json`**

- [ ] **Step 4: Spusť všechny testy, musí projít**

Run: `python3 -m unittest discover -s tests -v`
Expected: všechny PASS

- [ ] **Step 5: Commit**

```bash
git add scripts/nadavej.py hooks/hooks.json tests/test_nadavej.py
git commit -m "Hooky: stupňování v sérii, oslava opraveného příkazu, Stop počítá nadávky, zmínky"
```

---

### Task 6: Příkaz `/c-rude:skore`

**Files:**
- Create: `scripts/skore.py`, `skills/skore/SKILL.md`
- Test: `tests/test_skore.py`

**Interfaces:**
- Consumes: `nacti_udalosti`, `skore`, `smaz` (Task 4)
- Produces: CLI `python3 scripts/skore.py --data DIR [smaz --ano]`, `main(argv) -> int`

Chování: bez argumentů vypíše `skore(nacti_udalosti(data), datetime.now())`. `smaz` bez `--ano` vrátí exit 2 a hlášku „Smazání potvrď: smaz --ano“. `smaz --ano` smaže a vypíše „Statistika smazána.“. Nedosazené nebo prázdné `--data` (`${…}`) → „Zatím žádná statistika.“, resp. exit 1 u mazání.

`SKILL.md`: `name: skore`, description „Ukáže osobní statistiku nadávek c-rude (dnes, týden, celkem). Smazání jen na výslovnou žádost uživatele.“, `allowed-tools: Bash(python3 ${CLAUDE_PLUGIN_ROOT}/scripts/skore.py *)`. Příkaz v bloku ` ```bash `: `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/skore.py --data "${CLAUDE_PLUGIN_DATA}" $ARGUMENTS`. Instrukce: výstup ukaž uživateli beze změny v bloku kódu, klidně s krátkým vtipným komentářem v mezích nálady. Když uživatel chce mazat, nejdřív se zeptej, a až po souhlasu spusť se `smaz --ano`.

- [ ] **Step 1: Napiš failing testy**

```python
zapis_udalost(D, "nadavky", session="s", slova={"kurva": 2}, celkem=2)
out = cli("--data", D); assertEqual(out.returncode, 0); assertIn("2 nadávky (2× kurva)", out.stdout)
assertEqual(cli("--data", D, "smaz").returncode, 2); assertEqual(len(nacti_udalosti(D)), 1)
assertEqual(cli("--data", D, "smaz", "--ano").returncode, 0); assertEqual(nacti_udalosti(D), [])
assertIn("Zatím žádná statistika.", cli("--data", "${CLAUDE_PLUGIN_DATA}").stdout)
# příkaz ze skills/skore/SKILL.md projde bashem (jako test_skill.PrikazSkillu) a allowed-tools sedí na začátek příkazu
```

- [ ] **Step 2: Spusť, musí selhat**

Run: `python3 -m unittest tests.test_skore -v`
Expected: FAIL (skript neexistuje)

- [ ] **Step 3: Implementuj `scripts/skore.py` a `skills/skore/SKILL.md`**

- [ ] **Step 4: Spusť všechny testy, musí projít**

Run: `python3 -m unittest discover -s tests -v`
Expected: všechny PASS

- [ ] **Step 5: Commit**

```bash
git add scripts/skore.py skills/skore/SKILL.md tests/test_skore.py
git commit -m "Příkaz /c-rude:skore: osobní statistika nadávek"
```

---

### Task 7: README, verze 1.4.0, kontrola

**Files:**
- Modify: `.claude-plugin/plugin.json` (`version: "1.4.0"`), `README.md`

README: nová sekce „Příběh session“ (stupňování s ukázkou průběhu ze specu, oslava jen u Bash a proč se neslaví po rouře, `/c-rude:skore` s ukázkou výstupu, zmínky, data jen lokálně, `/c-rude:skore smaz`). „Jak to funguje“ doplnit o `Stop` hook.

- [ ] **Step 1: Uprav `plugin.json` a `README.md`**
- [ ] **Step 2: Validace:** Run `claude plugin validate .`. Expected: „Validation passed“ (varování o ikoně je staré).
- [ ] **Step 3: Celá sada:** Run `python3 -m unittest discover -s tests -v`. Expected: všechny PASS.
- [ ] **Step 4: Ruční průchod hookem bez Clauda:** dvakrát `PostToolUseFailure` s `pytest`, pak `PostToolUse` s úspěšným `pytest` (s `CLAUDE_PLUGIN_DATA=$(mktemp -d)`). Expected: třetí výstup obsahuje oslavu, `python3 scripts/skore.py --data <tatáž složka>` ukáže 2 chyby a 1 oslavu.
- [ ] **Step 5: Commit**

```bash
git add .claude-plugin/plugin.json README.md
git commit -m "Vydání 1.4.0: příběh session v README"
```
