# c-rude – Claude Code plugin

*Claude, rude.* Když Claude udělá chybu (selže tool, příkaz skončí chybou, testy neprojdou…),
začne česky nadávat. *Kurva! Do prdele! Ty vole…* Pak normálně pokračuje v práci.
Čistě vtípek.

## Instalace

Potřebuješ Claude Code CLI (verze 2.1.271 nebo novější, kvůli nastavení pluginu)
a `python3` v PATH (Linux, macOS, WSL).

### Z gitu (doporučeno)

```bash
claude plugin marketplace add <URL-nebo-owner/repo-tohoto-repa>
claude plugin install c-rude@c-rude --scope user
```

Například `claude plugin marketplace add argosovo/c-rude` pro GitHub,
nebo plná URL `https://github.com/argosovo/c-rude.git`.

Aktualizace na novou verzi:

```bash
claude plugin marketplace update c-rude
claude plugin update c-rude@c-rude
```

### Ze zipu

Rozbal zip do složky (např. `~/c-rude`) někam natrvalo (Claude Code z té složky čte marketplace) a spusť:

```bash
./install.sh
```

### Jen na zkoušku pro jednu session

```bash
claude --plugin-dir /cesta/k/c-rude
```

### Odinstalace

```bash
claude plugin uninstall c-rude@c-rude
claude plugin marketplace remove c-rude
```

## Nastavení: nálada

Jak moc a jakým stylem Claude reaguje, určuje **nálada**. Výchozí je `klasika`
(vulgárně při chybách, jako ve starších verzích).

| nálada | sprostost | ironie | humor | v konverzaci |
|---|---|---|---|---|
| `vypnuto` | 0 | 0 | 0 | – (plugin mlčí) |
| `slusny` | 1 | 1 | 1 | normálně |
| `klasika` | 4 | 0 | 3 | normálně |
| `kamarad` | 2 | 2 | 2 | ironie a humor, bez nadávek |
| `hospoda` | 3 | 2 | 3 | naplno |
| `dlazdic` | 4 | 3 | 3 | naplno |

Osy:

- **sprostost** 0–4: žádná · slušná (sakra, krucinál) · peprná (do prdele, ty vole)
  · sprostá (kurva) · vulgární (píča)
- **ironie** 0–3: žádná · jemná · sarkastická · jedovatá
- **humor** 0–3: žádný · občas vtip · přirovnání a nadsázka · absurdní přirovnání
- **konverzace**: `vypnuto` (styl jen při chybách) · `bez-nadavek` (v řeči ironie
  a humor, nadávky jen při chybách) · `naplno` (v řeči i nadávky)

Úroveň 0 znamená „plugin nic nepřidává“, Claude pak mluví normálně.

**Pojistky (platí vždy):** styl jen v textu odpovědi, nikdy v kódu, commitech,
souborech ani v textech psaných za tebe. Jen na Clauda, chybu a situaci, nikdy
na tebe ani na kolegy. Vtip na jednu až dvě věty. Ve vážných chvílích Claude sám
ubere.

### Výchozí nálada pro všechno

V Claude Code: `/plugin configure c-rude@c-rude` (dialog se ukáže i při instalaci
přes `/plugin`), nebo řádky c-rude v `/config`. Vybereš náladu a případně doladíš
jednotlivé osy; „podle nálady“ znamená, že se osa vezme z nálady. Každá úroveň má
u sebe metr a popis, šipkami se mezi nimi přepíná:

```text
Sprostost
    ▯▯▯▯ 0 – žádná
    ▮▯▯▯ 1 – slušná (sakra, krucinál)
  › ▮▮▯▯ 2 – peprná (do prdele, ty vole)
    ▮▮▮▯ 3 – sprostá (kurva)
    ▮▮▮▮ 4 – vulgární
```

Z příkazové řádky (`claude plugin install` se na nastavení sám neptá):

```bash
claude plugin install c-rude@c-rude --scope user --config "nalada=slusny – sakra, krucinál"
```

**Po aktualizaci z verze 1.4 a starší:** dřív se ukládaly holé hodnoty (`hospoda`,
`3`). Plugin jim rozumí dál, ale kdyby je dialog ukazoval divně, stačí je v
`/plugin configure` vybrat znovu. Po aktualizaci si raději ověř `/c-rude:nalada`,
jestli platí nálada, kterou chceš (kdyby Claude Code starou hodnotu zahodil,
platila by výchozí `klasika`).

### Panel s metry: `/nadavky`

Celé nastavení v jednom panelu přímo v Claude Code, ovládané šipkami i myší:

```text
 c-rude · nastavení • neuloženo            ukládám: ‹ tenhle projekt ›
 › Nálada     ‹ hospoda ›             sprostě i v řeči
   Sprostost  ███████████████░░░░░ 3  sprostá (kurva)
   Ironie     █████████████░░░░░░░ 2  sarkastická
   Humor      ████████████████████ 3  absurdní přirovnání
   Konverzace ‹ naplno ›              i nadávky
   Reakce     ‹ podle-situace ›       kajícník nebo parťák
   Hlas       ‹ ostrava ›             po ostravsku – kaj, šak, fajne, synku
 Ukázka: „Kurva, to je jak tunel Blanka: dražší a delší, než jsem myslel.“
 [Uložit]  [Zpět na výchozí]  [Zavřít]
```

- **Klikni na název řádku**, pak ↑↓ vybírá řádek a ←→ mění hodnotu (Claude Code
  pouští klávesy do panelu až po kliknutí; klik na název nic nemění). Klik do
  metru nastaví úroveň podle místa, klik přímo na ‹ nebo › přepne volbu.
- `*` u řádku znamená, že se liší od nálady. Ukázka se přelosuje při změně
  sprostosti nebo humoru.
- **u** (nebo Enter) uloží, **z** vrátí projekt na výchozí, **q** zavře, **c** přepne, kam se
  ukládá: „všude“ (nastavení pluginu, jako v `/plugin configure`) nebo „tenhle
  projekt“ (jako `/c-rude:nalada`). Přepnutí cíle panel znovu načte a neuložené
  změny zahodí. „Všude“ zapisuje jen řádky, které se opravdu mění; když má projekt
  vlastní nastavení, panel upozorní, že „všude“ přebíjí.
- Session se o změně dozví při další zprávě.
- Panel je „mod“ (TypeScript běžící uvnitř Claude Code), napsaný a otestovaný
  proti Claude Code 2.1.332. Kde mody nejsou, panel chybí, ale nadávání
  (Python hooky) jede dál. Když Claude Code nedá pluginu datovou složku, jde
  ukládat jen „všude“.

### Rychlé přepnutí pro projekt

```text
/c-rude:nalada              # co teď platí a odkud
/c-rude:nalada hospoda      # nálada pro tenhle projekt
/c-rude:nalada ironie=3     # doladění osy pro tenhle projekt
/c-rude:nalada vypnuto      # třeba před callem s klientem
/c-rude:nalada zpet         # zpátky na výchozí
```

Změna platí od další zprávy, i v ostatních běžících oknech. Ukládá se do dat
pluginu (`~/.claude/plugins/data/…`), **nikdy do repa**, takže se kolegům nic
nevnutí. Claude smí náladu přepnout i sám, ale jen když ho o to požádáš
(„buď slušnej“, „můžeš se rozjet“).

Pořadí: výchozí `klasika` → nastavení pluginu → nastavení projektu. Nálada na
vyšší úrovni přepíše všechny osy pod sebou, osa přepíše jen sebe.

## Příběh session

### Stupňování

Chyby za sebou se počítají. První chyba dostane nadávku ze spodku nálady, druhá
ze středu, od třetí jde na strop nálady a od páté přijde rezignace. Nálada se nikdy
nepřekročí. Série skončí opravou, nebo deseti minutami bez chyby. Na náladě
`hospoda` třeba:

```text
chyba 1   „Sakra, vedle.“
chyba 2   „Do prdele, zase.“
chyba 3   „Kurva! Třetí pokus a pořád nic.“
chyba 5   „Kurva, jdu dělat trafiku. Ne, počkej…“
testy OK  „No konečně, do prdele! Ani nevím, co jsem udělal.“
```

### Oslava

Když příkaz v terminálu, který aspoň dvakrát po sobě selhal (`pytest`, `npm test`,
`make`…), konečně projde, Claude to krátce oslaví. Po příkazu s rourou nebo
středníkem (`pytest | tail`) se neslaví: jeho výsledek o testech nic neříká.

### Statistika

```text
/c-rude:skore
Dnes     12 nadávek (5× prdel, 3× kurva, 2× sakra), 9 chyb, 2 oslavy
         nejdelší série: 5 chyb (pytest, 14:20) · nejdéle bez chyby 47 min
Týden    58 nadávek, 41 chyb, 9 oslav
Celkem   312 nadávek od 26. 11. · nejsprostší den: út 2. 12. (31) · ty: 17 nadávek
```

Počítají se skutečné nadávky v Claudových odpovědích (bez bloků kódu), chyby,
oslavy a série. U kulatého čísla (10, 25, 50, 100, …) nebo denního rekordu se o tom
Claude jednou zmíní sám. Statistika je **jen tvoje**: leží v datech pluginu
(`~/.claude/plugins/data/…/statistika/`) a nikam se neposílá. S náladou `vypnuto`
se nic nezapisuje. Smazání: `/c-rude:skore smaz` (Claude se nejdřív zeptá).

## Drobnosti

### Když nadáváš ty

Claude zareaguje, nanejvýš jednou za 5 zpráv. Text v uvozovkách, v kódu a citace
(`> …`) se nepočítají, stejně jako příkazy začínající `/`, takže můžeš klidně
psát hlášky do slovníku. Styl se nastaví v `/plugin configure` (Reakce na tvoje
nadávky) nebo pro projekt:

| styl | co dělá |
|---|---|
| `podle-situace` (výchozí) | nadáváš na Clauda → kajícník, na nástroj nebo situaci → parťák |
| `kajicnik` | vezme vinu na sebe („Máš pravdu, kurva, to jsem zvoral já.“) |
| `partak` | přidá se („Jo, ten Docker je fakt na hovno.“) |
| `uklidnovac` | uklidní, bez nadávek („Dýchej. Já to spravím.“) |
| `vypnuto` | nereaguje (do skóre se dál počítá) |

```text
/c-rude:nalada reakce=partak
```

Reakce nikdy nemíří na tebe a nepřekročí sprostost nálady. Tvoje nadávky
`/c-rude:skore` ukáže zvlášť („ty: 17 nadávek“).

### Denní doba

| období | kdy | tón |
|---|---|---|
| noc | 23–5 | unavenější, nevrlejší, občas „mělo by se jít spát“ |
| pondělní ráno | po 5–11 | rezignovaný |
| páteční odpoledne | pá 13–23 | netrpělivý; po deployi (`git push`, `deploy`, `kubectl apply`…) suchý komentář |
| víkend | so–ne 5–23 | vtip o práci o víkendu |

Na začátku období přijde jedna poznámka, na konci „zpátky k normálu“. Tón
zabarví reakce na chyby a oslavy, běžnou řeč jen se zapnutou konverzací.

### Vlastní hlášky

```text
/c-rude:hlasky                                   # seznam a cesta k souboru
/c-rude:hlasky pridej Kurva, zase ten Docker.
/c-rude:hlasky pridej oslava Ha! Docker poražen.
/c-rude:hlasky smaz 3
```

Hlášky leží v `~/.claude/plugins/data/…/vlastni-hlasky.txt` (co řádek, to
hláška, oslavy s prefixem `oslava:`, `#` je komentář) a jdou upravit i ručně.
Sprostost se jim určí sama, zhruba každá třetí nadávka nebo oslava pak bude
tvoje (pokud sedí na náladu). Hlášky mířící na lidi Claude nepřidá.

### `grep` a spol.

`grep`/`rg` bez nálezu, `diff`/`cmp` s rozdílem nebo `test`/`[` s výsledkem „ne“
končí kódem 1, ale nejsou to chyby: plugin na ně nenadává a nepočítá je.

## Hlasy: nářečí a postavy

Claude může nadávat a mluvit po ostravsku, hantecem nebo jako mistr ze stavby.
Hlas je nezávislý na náladě (jde kombinovat třeba `hospoda` + `ostrava`) a nikdy
nepřekročí její strop: ostravský hlas ve slušné náladě mluví ostravsky, ale „pyčo“
neřekne.

| hlas | ukázka |
|---|---|
| `ostrava` | „Pyčo, to sem zas pokazil.“ · „Fajne, šak to jede!“ |
| `podkrkonosi` | „Do háje, to by nespravil ani Krakonoš.“ |
| `hradec` | „Kruci, i Bílá věž stojí rovnějc než tenhle kód.“ |
| `brno` (hantec) | „Do prdele, šalina mi ujela i s logikou.“ |
| `plzen` | „Do háje, dyk to mělo jet, ne?“ |
| `hana` | „Sakra, to bode zas na dlóho.“ |
| `mistr` (ze stavby) | „Kurva, fušer sem já, ne materiál.“ |
| `urednik` | „Sakra, chyba zaevidována pod číslem jednacím 404.“ |
| `babicka` | „Ježíšmarjá, to je nadělení.“ |
| `filozof` (hospodský) | „Kruci, život je jak kompilace: furt něco chybí.“ |
| `nahodny` | každá session si vylosuje jeden (a drží ho i po `/compact`) |

Nastavení: `/plugin configure c-rude@c-rude` (Hlas), `/c-rude:nalada hlas=ostrava`
pro projekt, nebo řádek Hlas v panelu `/nadavky`. Zhruba dvě třetiny hlášek pak
budou v daném hlase a Claude dostane pokyn, jak mluvit: v reakcích na chyby,
oslavy a tvoje nadávky vždy, v běžné řeči jen se zapnutou konverzací.

**Opravy nářečí vítány.** Každý hlas je obyčejný textový soubor `hlasy/<id>.txt`:

```text
nazev: Ostrava
popis: po ostravsku – kaj, šak, fajne, synku
pokyn: Mluv a reaguj po ostravsku: … Nadávky jen v mezích nálady.
poradi: 1
---
Pyčo, to sem zas pokazil.
oslava: Fajne, šak to jede!
```

Hlavička do `---` (`pokyn` bez sprostých slov, na konci „Nadávky jen v mezích
nálady.“), pod ní co řádek, to hláška, oslavy s prefixem `oslava:`. Nový region je
nový soubor plus jeho popisek `<id> – <popis>` v `userConfig.hlas.options`
v `.claude-plugin/plugin.json` (test `tests/test_manifest.py` přesně řekne, co
chybí). Vtip je vždycky o jazyce a místech, nikdy o lidech odtamtud; skupinové
nadávky test nepustí.

## Jak to funguje

- `SessionStart` hook pošle Claudovi pravidlo podle nálady („při chybě nejdřív
  zanadávej, pak oprav“ + styl v konverzaci + pojistky).
- `UserPromptSubmit` hook hlídá, jestli se nálada mezitím nezměnila (pak to jednou
  oznámí), a když je zapnutá konverzace, ke každé zprávě přidá krátkou připomínku stylu.
- `PostToolUseFailure` hook při každém selhaném tool callu přihodí náhodnou hlášku
  odpovídající náladě.
- `PostToolUse` hook pro `Bash` hlídá přerušení a stderr příkazu (traceback,
  `command not found`, `fatal:`…) a když to smrdí, taky přihodí nadávku. Stdout
  se ignoruje, aby hook nenadával na nápovědu nebo obsah souborů se slovem „failed“.
  Úspěšný příkaz, který předtím opakovaně padal, spustí oslavu.
- `Stop` hook po každé Claudově odpovědi spočítá nadávky v jejím textu do statistiky
  a u milníku nebo rekordu naplánuje zmínku (přidá ji `UserPromptSubmit`).

Slovník (700+ hlášek) je v `scripts/nadavky.py` v `SKUPINY` (oslavy v `OSLAVY`), rozdělený do skupin
s úrovní humoru 0–3. Sprostost hlášky se neurčuje ručně: `scripts/slovnik.py` ji
spočítá podle nejsprostšího slova (tabulka `KORENY`). Novou hlášku stačí přidat
do skupiny, zařadí se sama. Hlášky míří na Clauda, chybu nebo situaci, nikdy na lidi.

Po úpravě slovníku zvedni `version` v `.claude-plugin/plugin.json` a plugin
přeinstaluj (Claude Code používá kopii z cache):

```bash
claude plugin update c-rude@c-rude
```

## Vývoj

Testy:

```bash
python3 -m unittest discover -s tests -v   # Python hooky a skripty
claude plugin test .                        # panel /nadavky (mod v TypeScriptu)
claude plugin validate .
```

Test skriptu bez Claude:

```bash
echo '{"tool_name":"Bash","tool_error":"exit 1"}' | python3 scripts/nadavej.py PostToolUseFailure
echo '{"tool_name":"Bash","tool_error":"exit 1"}' | CLAUDE_PLUGIN_OPTION_NALADA=slusny python3 scripts/nadavej.py PostToolUseFailure
python3 scripts/nalada.py --data /tmp/c-rude-test --projekt . hospoda
```

Vytvoření zipu pro kolegy (z kořene projektu, název složky nehraje roli):

```bash
VER=$(python3 -c "import json;print(json.load(open('.claude-plugin/plugin.json'))['version'])")
zip -r ../c-rude-$VER.zip . -x '.git/*' '*__pycache__*' '*.zip'
```
