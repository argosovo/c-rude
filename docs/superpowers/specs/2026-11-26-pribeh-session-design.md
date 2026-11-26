# c-rude: příběh session (stupňování, oslava, statistika)

Stav: návrh ke schválení · 2026-11-26 · 1. kolo ze 3 rozšíření

Navazuje na `2026-11-26-nastaveni-nalady-design.md` (nálady, osy, pojistky,
úložiště v `CLAUDE_PLUGIN_DATA`). Všechno odtamtud platí dál.

## Proč

Aby plugin lidi víc bavil. Z jednotlivých nadávek má být malý příběh: chyby se
stupňují, oprava se oslaví a člověk se může podívat, jak na tom dnes byl.
Statistika je **jen pro toho, kdo plugin používá**, nic se nesdílí.

## Cíle

- **Stupňování:** opakované chyby za sebou zvedají intenzitu reakce až po strop
  nálady.
- **Oslava:** když příkaz, který opakovaně padal, konečně projde, Claude to krátce
  oslaví.
- **Statistika:** počty skutečných nadávek, chyb, oslav a sérií. Ukáže je
  `/c-rude:skore`, Claude se o nich občas zmíní sám (kulaté číslo nebo rekord).

## Ne-cíle

- Sdílení, žebříčky, export, grafy.
- Shrnutí na konci session: hook na konec session už do konverzace nic nevloží.
- Oslava u jiných nástrojů než Bash (oprava Editu za oslavu nestojí a hook na
  všechny nástroje by zpomalil každou akci).
- Nové přepínače v nastavení. Všechno se řídí stávající náladou.

## Anti-cíle

- Překročení stropu nálady: stupňování nikdy nepřekročí nastavenou sprostost.
- Zpomalení práce: žádný nový hook na každý nástroj. Hooky dál do 5 s, typicky
  v desítkách ms.
- Oslava drobností (úspěšné `ls` po chybě) a otravné zmínky statistik pořád dokola.
- Data mimo počítač uživatele nebo v repu projektu.
- Hook, který spadne nebo zablokuje Clauda (Stop hook nikdy nevrací „block“).

## Stupňování

**Série** = počet chyb za sebou v jedné session. Chybou je každé
`PostToolUseFailure` (všechny nástroje) a `PostToolUse` Bash, které `bash_selhal`
označí za selhání.

- Série skončí, když projde příkaz, který v sérii padal (viz Oslava), nebo když od
  poslední chyby uplynulo víc než **10 minut** (další chyba začne znovu od 1).
- Cílová úroveň sprostosti pro hlášku podle série (S = sprostost nálady):
  `c = min(S, max(1, S − 2 + (série − 1)))`. Při S = 4: 1. chyba → 2, 2. → 3,
  od 3. → 4. Při S = 1 je to vždycky 1.
- Hlášky se losují z úrovní `max(0, c − 1)` až `c` (místo dnešního okna N−2…N)
  a s humorem nanejvýš nastaveným.
- Od **5. chyby** se přednostně berou rezignační skupiny (`kdyz-uz-to-nejde`,
  `vypovedi`, `hyperbola-zkazy`), pokud v nich je něco v povoleném rozsahu.
  Jinak běžný výběr.
- Text pro Clauda od 2. chyby dodá „tohle je už N. chyba za sebou“ a pokyn přitvrdit,
  vždy v mezích nálady.
- Nálady bez sprostosti (S = 0, ale ironie nebo humor > 0): nesílí nadávky, ale
  sarkasmus („s každou další chybou může ironie přitvrdit“).
- Platí pro všechny nálady včetně `klasika`. První chyba tam bude mírnější než
  dřív (uživatel schválil).

## Oslava

- **Klíč příkazu** (pro poznání „té samé věci“): z Bash příkazu se odstraní
  úvodní přiřazení proměnných (`FOO=1`), prefixy `cd … &&`, `sudo`, `timeout N`,
  `time`, `env`. Klíčem je pak program, u spouštěčů program + podpříkaz:
  `python3 -m unittest …` → `python3 -m unittest`, `npm test` → `npm test`,
  `npm run build` → `npm run build`, `cargo test` → `cargo test`,
  `make check` → `make check`, `pytest tests/x.py -k y` → `pytest`.
- Při selhání Bash příkazu si session zapamatuje jeho klíč a počet selhání.
- Když pak `PostToolUse` Bash projde (`bash_selhal` je false) s klíčem, který
  selhal **aspoň 2×**, přijde oslava. Série se vynuluje a klíč se zapomene. Když
  selhal jen 1×, série se vynuluje tiše, bez oslavy.
- Úspěšné příkazy s jiným klíčem nic nedělají.
- **Roura a středník se za úspěch nepočítají.** Když příkaz (po odstranění
  prefixů) obsahuje `|`, `||` nebo `;`, jeho exit kód o výsledku nic neříká
  (`pytest 2>&1 | tail` skončí 0, i když testy padají). Po takovém příkazu oslava
  ani reset série nenastane. `&&` vadí méně, protože selhání propustí dál, takže
  se počítá. Je lepší občas oslavu vynechat než slavit vedle padajících testů.
- Oslava = hláška ze skupin oslav + pokyn „konečně to prošlo po N pokusech, krátce
  to oslav, pak pokračuj“. Hláška respektuje náladu (stejné okno jako běžný výběr
  N−2…N, humor nanejvýš nastavený). Při `vypnuto` nic.
- Nové hlášky: samostatný slovník `OSLAVY` (stejná struktura jako `SKUPINY`, aby
  se oslavy nemíchaly s nadávkami), zhruba 60 hlášek přes všechny úrovně
  sprostosti 0–4 („Hurá, ono to jede.“, „No konečně, do prdele!“, „Ani nevím, co
  jsem udělal, ale funguje to.“). Měřítko: **každá nálada se sprostostí > 0 má
  aspoň 10 oslav**. Nálada s S = 0 dostane jen pokyn bez hlášky.

## Statistika

### Deník událostí

`${CLAUDE_PLUGIN_DATA}/statistika/YYYY-MM.jsonl`, jeden JSON řádek na událost,
čas lokální ISO 8601. Druhy:

- `start`: session začala (`session`)
- `chyba`: `session`, `tool`, `klic` (u Bash), `serie`
- `oslava`: `session`, `klic`, `pokusu`
- `nadavky`: `session`, `slova` (název kořene → počet), `celkem`

Zápis je připsání jednoho řádku (`O_APPEND`, jeden `write`), bezpečné i ze
souběžných sessions. Nic se nemaže, kromě `/c-rude:skore smaz`.

### Počítání skutečných nadávek

Nový **Stop** hook (po každé Claudově odpovědi) přečte `transcript_path`, vezme
text Claudových zpráv od poslední zprávy uživatele (jen textové bloky, ne volání
nástrojů) a vynechá bloky kódu (```…```) a inline kód (`…`). V tom spočítá výskyty
kořenů z `KORENY`. Každý kořen dostane zobrazovaný název (`kurv` → „kurva“,
`prdel` → „prdel“, `p[íi]č` → „píča“, `sakra` → „sakra“ …). Když je něco
nalezeno, zapíše událost `nadavky`. Při `vypnuto` Stop hook nic nepočítá.

### `/c-rude:skore`

Skill + skript `scripts/skore.py`. Výstup:

```text
Dnes     12 nadávek (5× prdel, 3× kurva, 2× sakra), 9 chyb, 2 oslavy
         nejdelší série: 5 chyb (pytest, 14:20) · nejdéle bez chyby 47 min
Týden    58 nadávek, 41 chyb, 9 oslav
Celkem   312 nadávek od 26. 11. · nejsprostší den: út 2. 12. (31)
```

- „Týden“ = posledních 7 dní včetně dneška. „Celkem“ = od první události.
- „Nejdéle bez chyby“ (dnes) = nejdelší úsek v rámci jedné session mezi `start`
  nebo `chyba` a další `chyba`. Zahrnuje i úsek od poslední chyby do teď u
  session, která ještě běží: ta se pozná podle toho, že má dnes událost.
- `/c-rude:skore smaz` smaže celou statistiku. Skill se před smazáním uživatele
  zeptá, jestli to myslí vážně.
- Bez dat: „Zatím žádná statistika.“

### Zmínky Clauda

- Denní součty nadávek drží malý soubor `statistika/denni.json`
  (`{"2026-11-26": 12, …}`). Stop hook ho po každém zápisu `nadavky` aktualizuje
  (atomicky). Když dvě okna zapíšou zároveň, může se vzácně ztratit jeden
  přírůstek. Pro zmínky to nevadí, `/c-rude:skore` počítá z deníku.
- Stop hook po aktualizaci zkontroluje dnešní součet. Když právě překročil milník
  (10, 25, 50, 100, pak každých 100) nebo překonal rekord (maximum z minulých dní
  v `denni.json`), uloží jednorázovou zmínku do `${DATA}/zminka.json`. Když žádný
  minulý den nemá nadávky (první den), rekord se nehlásí.
- Nejbližší `UserPromptSubmit` (v kterékoliv session) zmínku jednou přidá do
  kontextu („Mimochodem, můžeš zmínit: dnes je to už 10. nadávka, rekord je 23.“)
  a smaže ji. Při `vypnuto` se zmínky neposílají a ani nevznikají.
- Rekord se hlásí jen jednou za den.

## Úložiště a výkon

- Stav série a selhaných klíčů se přidá do existujícího souboru session
  (`sessions/<id>.json`), vedle oznámené nálady. Formát souboru je na staviteli;
  stará data jen s náladou se musí dát přečíst.
- Hooky deník jen připisují a nikdy ho nečtou. Součty a rekord berou z
  `denni.json`. `/c-rude:skore` čte celý deník, ale spouští se ručně.
  `/c-rude:skore smaz` maže deník, `denni.json` i `zminka.json`.
- **Při `vypnuto`** (platná nálada) hooky do statistiky nic nezapisují a série se
  nesleduje. Statistika měří jen dobu, kdy plugin opravdu běží.
- Hooky dál nikdy nespadnou: chyba v statistice nesmí shodit reakci na chybu.

## Přístupy (zvažované)

1. **Jeden soubor se součty**: rychlé čtení, ale souběžné zápisy z víc oken by si
   přepisovaly data (nutné zamykání) a nové statistiky znamenají měnit formát.
2. **Deník událostí** (zvoleno, volba Clauda, uživatel nechal technické volby na
   něm): bezpečné souběžné připisování, libovolné statistiky jde dopočítat i
   zpětně, desítky kB měsíčně.
3. **SQLite**: robustní, ale zbytečně těžké a soubor nejde jen tak přečíst.

## Rozhodnuto s uživatelem

- Všech 7 rozšíření ve 3 kolech: tohle je 1. kolo (stupňování, oslava,
  statistika), pak drobnosti (denní doba, reakce na nadávky uživatele, vlastní
  hlášky), nakonec postavy a nářečí.
- Statistika jen pro uživatele, nic se nesdílí.
- Návrh chování (průběh série, oslava jen u Bash, výstup `/c-rude:skore`, zmínky
  jen u milníků a rekordů) uživatel schválil.

## Volby po kontrole návrhu (Claude)

- Roura a středník: po takovém příkazu se neslaví ani nenuluje série (viz Oslava).
  Cena: některé oslavy se vynechají.
- Rekord a milníky z `denni.json` místo čtení starých měsíců. Cena: vzácně
  nepřesný denní součet při souběhu oken. Výpis skóre to neovlivní.
- Při `vypnuto` se nic nezapisuje. Cena: statistika nepokrývá čas s vypnutým
  pluginem.

## Nechává se na staviteli

- Přesná pravidla odstraňování prefixů u klíče příkazu (testy podle příkladů výše).
- Znění pokynů pro Clauda (stupňování, oslava, zmínka).
- Zobrazované názvy kořenů a textová podoba výpisu skóre (držet se náčrtu).
- Hlášky oslav.
- Formát souboru session.

### K ověření při stavbě

- Formát `transcript_path` (JSONL): jak se pozná zpráva uživatele (vs. výsledek
  nástroje) a textový blok Clauda.
- Jestli Stop hook dostává `transcript_path` i v neinteraktivním režimu `-p`.
