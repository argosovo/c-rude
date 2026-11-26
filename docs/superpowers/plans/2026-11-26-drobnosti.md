# c-rude: drobnosti – plán implementace

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Reakce na nadávky uživatele (nastavitelný styl), denní doba, vlastní hlášky, `grep` a spol. bez nadávek a metry ve vestavěném nastavení pluginu.

**Architecture:** `konfigurace.py` dostane klíč `reakce` (vrstva vedle nálady) a popisky s metry, které jsou zároveň hodnotami `userConfig.options`. Nové moduly: `vlastni.py` (soubor vlastních hlášek), `doba.py` (období dne, deploy). `pribeh.py` pozná falešnou chybu (`grep` s exit 1). Pravidla dostanou nové texty a `nadavej.py` vše propojí v hoocích. Čas v hoocích jde přes `_ted()`, které v testech přebije proměnná `CRUDE_TED`.

**Tech Stack:** Python 3.9+ stdlib, `unittest`, hooky a skilly Claude Code.

**Spec:** `docs/superpowers/specs/2026-11-26-drobnosti-design.md` (navazuje na `…-nastaveni-nalady-design.md` a `…-pribeh-session-design.md`)

## Global Constraints

- Větev `drobnosti` (z `main` 1.4.0). Verze 1.5.0.
- Hooky vždy exit 0, Stop nic nevypisuje, při `vypnuto` (nálada) nic nezapisují a mlčí (kromě jednorázového oznámení změny a konce období).
- Slovník (`slovnik`, `nadavky`) se v hoocích importuje jen líně. Rozbitý `nadavky.py` nesmí shodit žádný hook (týká se i nových cest).
- Hodnoty `userConfig.options` jsou přesně popisky z tabulky „Metry“ ve specu (≤ 64 znaků) a `normalizuj_hodnotu` přijme popisek i starou holou hodnotu.
- `reakce` ∈ `podle-situace, kajicnik, partak, uklidnovac, vypnuto`, výchozí `podle-situace`. Není součást nálady: `uloz_projekt(…{"nalada"})` maže osy projektu, ale ne `reakce`. `zpet` maže vše.
- Reakce na nadávku uživatele: `sprostost_textu ≥ 2` po vyčištění, nanejvýš jednou za 5 zpráv, prompt začínající `/` se ignoruje. Je to událost: smí nadávat do S bez ohledu na `konverzace`.
- Období: `noc` 23:00–4:59, `pondelni-rano` po 5:00–10:59, `patecni-odpoledne` pá 13:00–22:59, `vikend` so+ne 5:00–22:59, jinak žádné. Tón platí celé období, konec se ohlásí, změna nálady období zruší.
- Páteční deploy: jednou za session a den, i při `run_in_background`.
- Vlastní hlášky: `${DATA}/vlastni-hlasky.txt`, prefix `oslava:`, `#` komentář, max 200 znaků, omezuje je jen strop (≤ c u chyb, ≤ S u oslav), šance 1/3.
- `grep` a spol.: exit kód přesně 1 a program posledního segmentu ∈ `grep egrep fgrep rg ag ack diff cmp test [ [[ pgrep` → žádná nadávka, událost ani série.
- Texty česky.

## Review Focus

1. **Prompt, ve kterém uživatel nadávky cituje** (přidává hlášky, mluví o slovníku: „přidej ‚Kurva drát‘“, kód, `> citace`): žádná reakce ani započtení (Task 5).
2. **Testy a hooky závislé na skutečném čase**: hook pouštěný v noci nesmí rozbít testy, které čekají ticho. Helper testů nastaví `CRUDE_TED` na neutrální čtvrtek 12:00 (Task 4).
3. **Starší uložená hodnota mimo `options`** (`hospoda`, `3` z verze 1.4.0): plugin ji přečte správně (Task 1). Jak ji zobrazí dialog, se ověří v Task 6.
4. **Ručně rozbitý `vlastni-hlasky.txt`** (prázdné řádky, obří řádek, binární smetí, chybějící soubor): hooky a `/c-rude:hlasky` nespadnou, špatné řádky se ignorují (Task 3).
5. **Deploy na pozadí a deploy v rouře** (`git push 2>&1 | tail`): komentář přijde, oslava podle dřívějších pravidel ne (Task 4).

---

### Task 1: Reakce jako nastavení, popisky s metry

**Files:**
- Modify: `scripts/konfigurace.py`, `scripts/nalada.py`, `skills/nalada/SKILL.md`, `.claude-plugin/plugin.json` (`userConfig`: nové `options` a defaulty, nové pole `reakce`)
- Test: `tests/test_konfigurace.py`, `tests/test_nalada.py`, `tests/test_skill.py`, nový `tests/test_manifest.py`
- Commit spolu se specem a tímto plánem

**Interfaces:**
- Produces (`konfigurace.py`):
  - `REAKCE = ("podle-situace", "kajicnik", "partak", "uklidnovac", "vypnuto")`, `VYCHOZI_REAKCE = "podle-situace"`
  - `KLICE = ("nalada",) + OSY + ("reakce",)` (`globalni_z_env` tak čte i `CLAUDE_PLUGIN_OPTION_REAKCE`)
  - `POPISKY: dict[str, dict[str, str]]`: klíč → hodnota → popisek (přesně podle tabulky metrů ve specu; u os klíčem je `"0"`…`"4"`)
  - `PODLE_NALADY = "podle nálady"`
  - `popisek(klic: str, hodnota) -> str`: popisek, jinak `str(hodnota)`
  - `normalizuj_hodnotu` navíc odřízne úvodní `▮▯` a mezery a vezme text před ` – `
  - `spocitej_reakci(globalni: dict, projekt: dict) -> tuple[str, str]`: `(hodnota, zdroj)`, zdroj `"výchozí" | "nastavení pluginu" | "projekt"`
- Produces (`nalada.py`): argument `reakce=…`. Výpis stavu má řádky `"  {osa}: {popisek(osa, hodnota)} ({zdroj})"` pro osy i `reakce`.

- [ ] **Step 1: Vytvoř větev a napiš failing testy**

Větev `drobnosti` už existuje (spec je na ní staged). Testy:

```python
# test_konfigurace
assertEqual(normalizuj_hodnotu("sprostost", "▮▮▮▯ 3 – sprostá (kurva)"), "3")
assertEqual(normalizuj_hodnotu("nalada", "hospoda – sprostě i v řeči"), "hospoda")
assertEqual(normalizuj_hodnotu("konverzace", "bez-nadavek – ironie a humor bez nadávek"), "bez-nadavek")
assertEqual(normalizuj_hodnotu("reakce", "partak – nadává s tebou na situaci"), "partak")
assertEqual(normalizuj_hodnotu("sprostost", "3"), "3"); assertIsNone(normalizuj_hodnotu("sprostost", "podle nálady"))
assertIsNone(normalizuj_hodnotu("reakce", "hospoda"))
assertEqual(spocitej_reakci({}, {}), ("podle-situace", "výchozí"))
assertEqual(spocitej_reakci({"reakce": "kajicnik – vezme vinu na sebe"}, {"reakce": "partak"}), ("partak", "projekt"))
assertEqual(spocitej({"reakce": "partak"}, {})[0], PROFILY["klasika"])         # reakce nálady nemění
uloz_projekt(d, "/p", {"reakce": "partak"}); uloz_projekt(d, "/p", {"nalada": "hospoda"})
assertEqual(nacti_projekt(d, "/p"), {"nalada": "hospoda", "reakce": "partak"})
assertEqual(popisek("sprostost", 4), "▮▮▮▮ 4 – vulgární"); assertEqual(popisek("nalada", "x"), "x")
# test_manifest (čte .claude-plugin/plugin.json)
for klic, pole in userConfig.items():
    for o in pole["options"]: assertLessEqual(len(o), 64); (o == "podle nálady") or assertIsNotNone(normalizuj_hodnotu(klic, o))
    assertIn(pole["default"], pole["options"])
assertEqual(set(userConfig), {"nalada", "sprostost", "ironie", "humor", "konverzace", "reakce"})
assertEqual(userConfig["sprostost"]["options"], ["podle nálady"] + [POPISKY["sprostost"][str(i)] for i in range(5)])
assertEqual(userConfig["nalada"]["options"], [POPISKY["nalada"][k] for k in PROFILY])
assertEqual(userConfig["reakce"]["default"], POPISKY["reakce"]["podle-situace"])
# test_nalada (úprava stávajících očekávání + nové)
assertIn("sprostost: ▮▮▮▮ 4 – vulgární (výchozí)", out.stdout)               # místo „sprostost: 4 (výchozí)“
assertIn("reakce: podle-situace – kajícník nebo parťák (výchozí)", out.stdout)
cli(*BASE, "reakce=partak"); assertEqual(nacti_projekt(D, "/p"), {"reakce": "partak"})
assertEqual(cli(*BASE, "reakce=hospoda").returncode, 2)
# test_skill: --globalni nese i reakce; očekávání výpisu na popisky s metry,
#   např. „ironie: ▯▯▯ 0 – žádná (nastavení pluginu)“; hodnoty user_config v testu jsou popisky z manifestu
```

- [ ] **Step 2: Spusť, musí selhat**

Run: `python3 -m unittest discover -s tests 2>&1 | tail -3`
Expected: FAIL/ERROR (`spocitej_reakci`, `POPISKY`, nový formát výpisu)

- [ ] **Step 3: Implementuj konfiguraci, výpis, manifest a skill** (`--globalni '…;reakce=${user_config.reakce}'`, `argument-hint` doplnit o `reakce=…`)

- [ ] **Step 4: Spusť všechny testy, musí projít**

Run: `python3 -m unittest discover -s tests -v`
Expected: všechny PASS

- [ ] **Step 5: Commit**

```bash
git add scripts/konfigurace.py scripts/nalada.py skills/nalada/SKILL.md .claude-plugin/plugin.json tests/test_konfigurace.py tests/test_nalada.py tests/test_skill.py tests/test_manifest.py docs/superpowers/specs/2026-11-26-drobnosti-design.md docs/superpowers/plans/2026-11-26-drobnosti.md
git commit -m "Nastavení: styl reakce na nadávky uživatele, metry v nastavení pluginu"
```

---

### Task 2: `grep` a spol. nejsou chyba

**Files:**
- Modify: `scripts/pribeh.py`, `scripts/nadavej.py`
- Test: `tests/test_pribeh.py`, `tests/test_nadavej.py`

**Interfaces:**
- Produces (`pribeh.py`):
  - `NENI_CHYBA_PRI_1 = {"grep", "egrep", "fgrep", "rg", "ag", "ack", "diff", "cmp", "test", "[", "[[", "pgrep"}`
  - `posledni_program(prikaz: str) -> str`: basename programu posledního segmentu (za posledním oddělovačem), po přeskočení prefixů jako u `klic_prikazu`
  - `exit_kod(tool_error: str) -> Optional[int]`: z úvodního `Exit code N`
  - `je_falesna_chyba(prikaz: str, tool_error: str) -> bool`
- `nadavej.py`: `PostToolUseFailure` Bash s `je_falesna_chyba` → `None` hned (před sérií a zápisem).

- [ ] **Step 1: Napiš failing testy**

```python
for prikaz, err, ocek in [("grep -r foo src", "Exit code 1", True), ("cat x | grep foo", "Exit code 1", True),
        ("grep foo", "Exit code 2\ngrep: x: No such file", False), ("diff a b", "Exit code 1\n< x\n> y", True),
        ("[ -f x ]", "Exit code 1", True), ("make && grep x y", "Exit code 1", True), ("pytest", "Exit code 1", False),
        ("grep x", "", False), ("sudo rg foo", "Exit code 1", True)]:
    assertEqual(je_falesna_chyba(prikaz, err), ocek, prikaz)
assertEqual(exit_kod("Exit code 123\nFile…"), 123); assertIsNone(exit_kod("nic"))
# hook (D s daty): grep bez nálezu → nic, žádná událost, série beze změny
assertIsNone(hook("PostToolUseFailure", {**BASH("grep -r nic ."), "tool_error": "Exit code 1"}))
assertEqual(nacti_udalosti(D), [])
assertNotIn("za sebou", ctx_of(hook("PostToolUseFailure", BASH("pytest"))))
```

- [ ] **Step 2: Spusť, musí selhat** — Run: `python3 -m unittest tests.test_pribeh tests.test_nadavej 2>&1 | tail -3`. Expected: ImportError / FAIL.
- [ ] **Step 3: Implementuj**
- [ ] **Step 4: Všechny testy** — Run: `python3 -m unittest discover -s tests -v`. Expected: PASS.
- [ ] **Step 5: Commit**

```bash
git add scripts/pribeh.py scripts/nadavej.py tests/test_pribeh.py tests/test_nadavej.py
git commit -m "grep, diff, test a spol. s exit kódem 1 nejsou chyba"
```

---

### Task 3: Vlastní hlášky

**Files:**
- Create: `scripts/vlastni.py`, `scripts/hlasky.py`, `skills/hlasky/SKILL.md`
- Modify: `scripts/slovnik.py`, `scripts/nadavej.py`
- Test: `tests/test_vlastni.py`, `tests/test_slovnik.py`, `tests/test_nadavej.py`

**Interfaces:**
- Produces (`vlastni.py`): `SOUBOR = "vlastni-hlasky.txt"`, `MAX_DELKA = 200`,
  `nacti(data_dir: Optional[str]) -> tuple[list[str], list[str]]` (nadávky, oslavy),
  `seznam(data_dir: Optional[str]) -> list[tuple[int, bool, str]]` (číslo od 1, je_oslava, text),
  `pridej(data_dir: str, text: str, oslava: bool = False) -> None` (ValueError: prázdné, víc řádků, > 200),
  `smaz(data_dir: str, cislo: int) -> str` (vrátí smazaný text, ValueError mimo rozsah, komentáře zůstanou)
- Produces (`slovnik.py`): `VLASTNI_SANCE = 1 / 3`;
  `vyber_pro_serii(sprostost, humor, delka, rng=None, vlastni: Sequence[str] = ())`,
  `vyber_oslavu(sprostost, humor, rng=None, vlastni: Sequence[str] = ())`.
  Kandidáti = vlastní s `sprostost_textu ≤ c` (chyba, jen S > 0), resp. `≤ S` (oslava, i S = 0 pro úroveň 0). Když nějací jsou a `rng.random() < VLASTNI_SANCE`, vrátí jednoho (`[x]`, resp. `x`), jinak běžný výběr.
- CLI `scripts/hlasky.py --data DIR --projekt DIR --globalni "…" [pridej [oslava] TEXT… | smaz N]`: výpis `"{n}. {text}  (sprostost {lvl}[, oslava])"` + `" – v aktuální náladě se nepoužije"`, když `lvl > S` (S z `spocitej`), a na konci `Soubor: <cesta>`. Prázdný seznam: „Zatím žádné vlastní hlášky.“ + cesta.
- Skill `hlasky`: `allowed-tools: Bash(python3 ${CLAUDE_PLUGIN_ROOT}/scripts/hlasky.py *)`, příkaz se stejnými `--data/--projekt/--globalni` jako `/c-rude:nalada`. Instrukce: nikdy nepřidávat ani nemazat bez výslovné žádosti, hlášky mířící na lidi nebo skupiny vždy odmítnout s vysvětlením pojistky, text předat bez okolních uvozovek.

- [ ] **Step 1: Napiš failing testy**

```python
# vlastni: soubor s komentářem, prázdným řádkem, 300znakovým řádkem a binárním smetím
assertEqual(nacti(D), (["Kurva, zase ten Docker."], ["Ha! Docker poražen."]))
assertEqual(nacti(None), ([], [])); assertEqual(nacti(f"{D}/neni"), ([], []))
pridej(D, "Sakra, Docker."); assertEqual(seznam(D)[-1], (3, False, "Sakra, Docker."))
assertRaises(ValueError, pridej, D, "a\nb"); assertRaises(ValueError, pridej, D, "x" * 201); assertRaises(ValueError, pridej, D, "  ")
assertEqual(smaz(D, 1), "Kurva, zase ten Docker."); assertIn("# moje", open(soubor).read()); assertRaises(ValueError, smaz, D, 9)
# slovnik: šance a strop
rng = random.Random(5); v = [vyber_pro_serii(4, 3, 1, rng, vlastni=["Vlastní, sakra."]) for _ in range(300)]
assertTrue(70 <= sum(x == ["Vlastní, sakra."] for x in v) <= 130)
assertNotIn(["Kurva, vlastní."], [vyber_pro_serii(3, 3, 1, rng, vlastni=["Kurva, vlastní."]) for _ in range(100)])  # c=1 < 3
assertEqual(vyber_pro_serii(0, 3, 1, rng, vlastni=["Ahoj."]), [])
assertIn("Ha!", {vyber_oslavu(0, 3, rng, vlastni=["Ha!"]) for _ in range(50)})             # S=0, úroveň 0
# CLI hlasky: výpis s „v aktuální náladě se nepoužije“ (--globalni "nalada=slusny" a hláška s „kurva“), pridej, pridej oslava, smaz, chyby → exit 2
# hook: soubor s „Vlastní hláška, sakra.“, 30× PostToolUseFailure (klasika, různé session) → aspoň jednou ctx začíná vlastní hláškou
```

- [ ] **Step 2: Spusť, musí selhat** — Run: `python3 -m unittest tests.test_vlastni tests.test_slovnik 2>&1 | tail -3`. Expected: ImportError.
- [ ] **Step 3: Implementuj modul, výběr, CLI, skill a napojení v `_hlasky_serie`/`_hlaska_oslavy`** (vlastní načíst líně přes `vlastni.nacti(data_dir)`, chyba → bez vlastních)
- [ ] **Step 4: Všechny testy** — Run: `python3 -m unittest discover -s tests -v`. Expected: PASS.
- [ ] **Step 5: Commit**

```bash
git add scripts/vlastni.py scripts/hlasky.py skills/hlasky/SKILL.md scripts/slovnik.py scripts/nadavej.py tests/test_vlastni.py tests/test_slovnik.py tests/test_nadavej.py
git commit -m "Vlastní hlášky: soubor v datech pluginu, /c-rude:hlasky, přednost při výběru"
```

---

### Task 4: Denní doba a páteční deploy

**Files:**
- Create: `scripts/doba.py`
- Modify: `scripts/pravidla.py`, `scripts/nadavej.py`
- Test: `tests/test_doba.py`, `tests/test_pravidla.py`, `tests/test_nadavej.py`

**Interfaces:**
- Produces (`doba.py`): `obdobi(ted: datetime) -> Optional[str]`, `je_deploy(prikaz: str) -> bool`, `DEPLOY_KLICE = {"git push", "npm publish", "docker push", "kubectl apply", "helm upgrade", "helm install", "terraform apply", "fly deploy", "flyctl deploy"}`. Deploy = klíč v množině, nebo `"deploy"` v klíči, nebo v basename programu.
- Produces (`pravidla.py`): `poznamka_obdobi(n: Nalada, obdobi: str, ted: datetime) -> Optional[str]`, `konec_obdobi(n: Nalada) -> Optional[str]`, `komentar_deploye(n: Nalada) -> Optional[str]` (vše `None` při `vypnuta`)
- `nadavej.py`: `_ted() -> datetime` (`CRUDE_TED` v ISO, jinak `datetime.now()`), používat všude místo `datetime.now()` (i Stop a `vezmi_zminku`). Stav session `doba: {"obdobi": str}` (`""` = žádné, klíč chybí = neoznámeno) a `deploy: {"den": "YYYY-MM-DD"}`. Při oznámení změny nálady se `doba` smaže.

UserPromptSubmit: `cur = obdobi(_ted()) or ""`, `prev = stav.doba.obdobi` (nebo `None`). Když `prev != cur`: při `cur` přidej `poznamka_obdobi`, při `cur == ""` a neprázdném `prev` přidej `konec_obdobi`, ulož `cur`.
PostToolUse Bash úspěch: **před** dosavadní logikou oslavy (a i při `run_in_background`, i v rouře) když `obdobi == "patecni-odpoledne"`, `je_deploy` a `deploy.den != dnes` → `komentar_deploye`, ulož den. Výsledek se spojí s případnou oslavou (`"\n"`).

- [ ] **Step 1: Napiš failing testy**

```python
D = lambda d, h, m=0: datetime(2026, 11, d, h, m)       # 23 po, 26 čt, 27 pá, 28 so, 29 ne
for t, o in [(D(26, 2, 13), "noc"), (D(26, 12), None), (D(23, 7), "pondelni-rano"), (D(23, 11), None),
             (D(27, 13), "patecni-odpoledne"), (D(27, 12, 59), None), (D(27, 23, 30), "noc"),
             (D(28, 10), "vikend"), (D(29, 4), "noc"), (D(28, 5), "vikend")]:
    assertEqual(obdobi(t), o, t)
for p, ocek in [("git push origin main", True), ("npm run deploy", True), ("./deploy.sh prod", True), ("make deploy", True),
                ("kubectl apply -f x.yaml", True), ("terraform apply", True), ("git status", False), ("npm test", False),
                ("echo deploy", False), ("git push 2>&1 | tail", True)]:
    assertEqual(je_deploy(p), ocek, p)
r = poznamka_obdobi(P["klasika"], "noc", D(26, 2, 13)); assertIn("2:13", r); assertIn("reakce na chyby a oslavy", r)
assertIn("i v běžné řeči", poznamka_obdobi(P["hospoda"], "noc", D(26, 2, 13)))
assertIsNone(poznamka_obdobi(P["vypnuto"], "noc", D(26, 2, 13)))
assertIn("zpátky k normálnímu tónu", konec_obdobi(P["klasika"])); assertIn("pátek odpoledne", komentar_deploye(P["klasika"]))
# hook: _cisty_env nastaví CRUDE_TED="2026-11-26T12:00:00", pokud ho test nepřebije
noc = {"CRUDE_TED": "2026-11-26T02:13:00"}
assertIn("2:13", ctx_of(prompt(noc))); assertIsNone(prompt(noc))
assertIn("zpátky k normálnímu tónu", ctx_of(prompt())); assertIsNone(prompt())
pa = {"CRUDE_TED": "2026-11-27T15:00:00"}
assertIn("pátek odpoledne", ctx_of(hook("PostToolUse", BASH("git push", err=False), pa)))
assertIsNone(hook("PostToolUse", BASH("git push", err=False), pa))
bg = BASH("./deploy.sh", err=False, s="s2"); bg["tool_input"]["run_in_background"] = True
assertIn("pátek odpoledne", ctx_of(hook("PostToolUse", bg, pa)))
assertIsNone(hook("PostToolUse", BASH("git push", err=False, s="s3")))                     # čtvrtek
# změna nálady zruší období: noc oznámena, pak OPT(nalada="hospoda") → oznámení změny + znovu poznámka noci
# test_stop_naplanuje_zminku přepnout na pevné datum 2026-11-26 (hook bere čas z CRUDE_TED)
```

- [ ] **Step 2: Spusť, musí selhat** — Run: `python3 -m unittest tests.test_doba tests.test_pravidla tests.test_nadavej 2>&1 | tail -3`. Expected: ImportError / FAIL.
- [ ] **Step 3: Implementuj**
- [ ] **Step 4: Všechny testy** — Run: `python3 -m unittest discover -s tests -v`. Expected: PASS.
- [ ] **Step 5: Commit**

```bash
git add scripts/doba.py scripts/pravidla.py scripts/nadavej.py tests/test_doba.py tests/test_pravidla.py tests/test_nadavej.py
git commit -m "Denní doba: tón podle období, konec období, páteční deploy"
```

---

### Task 5: Reakce na nadávky uživatele

**Files:**
- Modify: `scripts/statistika.py`, `scripts/pravidla.py`, `scripts/nadavej.py`
- Test: `tests/test_statistika.py`, `tests/test_pravidla.py`, `tests/test_nadavej.py`

**Interfaces:**
- Consumes: `spocitej_reakci` (Task 1), `spocitej_nadavky`, `sprostost_textu` (slovnik, líně)
- Produces:
  - `statistika.cisty_prompt(text: str) -> str`: bez ```` ``` ```` bloků, inline kódu, textu v „…“, "…", “…”, a řádků začínajících `>`
  - `statistika.skore`: řádky Dnes, Týden a Celkem končí `" · ty: {sklonuj(n, NADAVKY)}"`, když je počet z událostí `nadavky_uzivatele` > 0
  - `pravidla.reakce_na_uzivatele(n: Nalada, styl: str) -> Optional[str]`: `None` při `vypnuta` nebo `styl == "vypnuto"`. Začíná `"[c-rude] Uživatel nadává."`, popisuje styl, strop `POPIS_SPROSTOSTI[S]` (nebo „bez nadávek“ při S = 0 a u `uklidnovac`) a pojistku „nikdy na uživatele“.
- `nadavej.py` UserPromptSubmit, pořadí částí: oznámení změny, období, reakce na uživatele, připomínka, zmínka. Stav `uzivatel: {"zprav": n, "posledni_reakce": m|None}`, `zprav` roste u každého promptu (při `vypnuto` ne). Při `sprostost_textu(cisty) ≥ 2` zapiš `nadavky_uzivatele` a reaguj, když `posledni_reakce is None or zprav − posledni_reakce ≥ 5`.

- [ ] **Step 1: Napiš failing testy**

```python
assertEqual(cisty_prompt('přidej „Kurva drát“ a "do prdele" a `píča`\n> kurva\nok'), "přidej  a  a \nok")
# skóre: + u("nadavky_uzivatele", 26. 11. 11:00, "s1", slova={"kurva": 4}, celkem=4)
assertIn("1 oslava · ty: 4 nadávky", out)                                     # řádek Dnes
r = reakce_na_uzivatele(P["hospoda"], "podle-situace"); assertTrue(r.startswith("[c-rude] Uživatel nadává."))
assertIn("kajícník", r); assertIn("parťák", r); assertIn("nikdy na uživatele", r)
assertIn("bez nadávek", reakce_na_uzivatele(P["hospoda"], "uklidnovac"))
assertIn("bez nadávek", reakce_na_uzivatele(Nalada("x", 0, 2, 1, "vypnuto"), "partak"))
assertIsNone(reakce_na_uzivatele(P["hospoda"], "vypnuto")); assertIsNone(reakce_na_uzivatele(P["vypnuto"], "partak"))
# hook (D, session s1): prompt helper posílá {"session_id": "s1", "prompt": text}
assertIn("Uživatel nadává", ctx_of(prompt("Kurva, zase to nejde!")))
assertIsNone(prompt("Do prdele, pořád nic."))                                  # do 5 zpráv bez reakce
assertEqual([u["druh"] for u in nacti_udalosti(D)], ["nadavky_uzivatele", "nadavky_uzivatele"])
for _ in range(3): prompt("normální zpráva")
assertIn("Uživatel nadává", ctx_of(prompt("Ty vole, to je hovno.")))           # 5. zpráva od reakce
assertIsNone(prompt("/c-rude:hlasky pridej Kurva drát")); assertIsNone(prompt('přidej „Kurva drát“'))
assertIsNone(prompt("To je blbost."))                                         # úroveň 1
reakce vypnutá (OPT(reakce="vypnuto")): žádná reakce, ale událost se zapíše
nálada vypnuto: nic, žádná událost
```

- [ ] **Step 2: Spusť, musí selhat** — Run: `python3 -m unittest tests.test_statistika tests.test_pravidla tests.test_nadavej 2>&1 | tail -3`. Expected: ImportError / FAIL.
- [ ] **Step 3: Implementuj**
- [ ] **Step 4: Všechny testy** — Run: `python3 -m unittest discover -s tests -v`. Expected: PASS.
- [ ] **Step 5: Commit**

```bash
git add scripts/statistika.py scripts/pravidla.py scripts/nadavej.py tests/test_statistika.py tests/test_pravidla.py tests/test_nadavej.py
git commit -m "Reakce na nadávky uživatele: styl podle nastavení, jednou za 5 zpráv, do statistiky"
```

---

### Task 6: README, verze 1.5.0, ověření

**Files:**
- Modify: `.claude-plugin/plugin.json` (`version: "1.5.0"`), `README.md`

README: sekce „Drobnosti“ (reakce a pět stylů, `/c-rude:nalada reakce=…`, denní doba s tabulkou období, páteční deploy, vlastní hlášky a formát souboru, `/c-rude:hlasky`, `grep` a spol.). Sekci „Nastavení“ doplnit o metry a o to, že starší uložené hodnoty platí dál. Ukázku skóre doplnit o „· ty: …“.

- [ ] **Step 1: Uprav `plugin.json` a `README.md`**
- [ ] **Step 2: Validace** — Run: `claude plugin validate .`. Expected: „Validation passed“ (varování o ikoně je staré).
- [ ] **Step 3: Celá sada** — Run: `python3 -m unittest discover -s tests -v`. Expected: všechny PASS.
- [ ] **Step 4: Starší uložená hodnota.** Ve zdrojích Claude Code (`claude` binárka / bundle) najdi, co se stane s uloženou hodnotou `pluginConfigs.*.options`, která není mezi `options` (validace při načtení, dialog). Výsledek zapiš do ledgeru. Pokud ji Claude Code odmítne nebo zahodí, doplň do README odstavec „Po aktualizaci z 1.4 nastav náladu znovu v `/plugin configure`“.
- [ ] **Step 5: Ruční průchod bez Clauda:** `CRUDE_TED=2026-11-27T15:00:00` + úspěšný `git push` přes `nadavej.py PostToolUse` → komentář k pátku. `hlasky.py pridej` + výpis. `nalada.py` výpis s metry.
- [ ] **Step 6: Commit**

```bash
git add .claude-plugin/plugin.json README.md
git commit -m "Vydání 1.5.0: drobnosti v README"
```
