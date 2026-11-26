# c-rude: nastavitelná nálada (sprostost, ironie, humor)

Stav: návrh ke schválení · 2026-11-26

## Proč

Dnes c-rude umí jen jedno: při chybě vulgárně nadávat. Nic se nedá nastavit.
Cíl je, aby si každý (autor i kolegové, kterým se plugin posílá) určil, **jak moc
a jakým stylem** Claude reaguje: od „vůbec“ přes „slušně s ironií“ až po „vulgárně“.
A aby to šlo **i v běžné konverzaci**, ne jen při chybách.

## Cíle

- Nastavení pluginu se třemi osami: **sprostost**, **ironie**, **humor**, plus
  volba, jestli se styl projevuje i v **běžné konverzaci**.
- **Hotové nálady (profily)**, aby nikdo nemusel ladit čtyři čísla. Kdo chce,
  dolaďuje jednotlivé osy.
- Výchozí nálada se vybere **při instalaci** (vestavěné nastavení Claude Code).
- **Rychlé přepnutí jedním příkazem** pro aktuální projekt (např. ztlumit u vážné
  práce). Změna platí **od další zprávy**, bez restartu.
- Po aktualizaci se **nic nezmění** těm, kdo nic nenastaví: výchozí nálada
  `klasika` = dnešní chování.

## Ne-cíle

- Dočasné přepnutí jen pro jednu session (řeší se přepnutím projektu a zpět).
- Jiné jazyky než čeština.
- Různé nastavení pro různé nástroje (Bash vs. Edit…).
- Vlastní GUI. Stačí dialog Claude Code a příkaz.

## Anti-cíle (tohle by byl průšvih, i kdyby to technicky fungovalo)

- Vtipy nebo nadávky **v kódu, komentářích, commitech, PR, souborech nebo zprávách**,
  které Claude píše za uživatele.
- Nadávání **na uživatele** nebo na třetí osoby (kolegy, autory cizího kódu).
- Styl, který **zhorší nebo zdrží práci**: dlouhé vtipy místo řešení.
- Aktualizace, která lidem bez jejich zásahu změní chování.
- Nastavení přes git: přepnutí v projektu nesmí skončit v repu a vnutit se kolegům.

## Osy

| Osa | 0 | 1 | 2 | 3 | 4 |
|---|---|---|---|---|---|
| **sprostost** | žádná | slušná (sakra, krucinál, do háje) | peprná (do prdele, hovno, ty vole) | sprostá (kurva, do hajzlu, posral) | vulgární (píča, kokot, zmrd, vulgární poezie) |
| **ironie** | žádná, věcně | jemná, občas suchá poznámka | sarkastická k situaci a vlastním chybám | jedovatá, sarkasmus jako břitva | – |
| **humor** | žádný | občas krátký vtip | vtipálek: přirovnání, nadsázka | klaun: absurdní přirovnání, hyperboly | – |

Úroveň 0 znamená „plugin nic nepřidává“ (Claude mluví normálně), ne „zakázat“.
Plugin styl jen přidává, normální tón Clauda nepotlačuje.

**konverzace** (kde se styl projevuje):

- `vypnuto`: v běžné řeči normální Claude, styl jen při chybách (jako dnes).
- `bez-nadavek`: v běžné řeči ironie a humor podle nastavení, nadávky jen při chybách.
- `naplno`: v běžné řeči i sprostost.

## Nálady (profily)

| nálada | sprostost | ironie | humor | konverzace | k čemu |
|---|---|---|---|---|---|
| `vypnuto` | 0 | 0 | 0 | vypnuto | plugin úplně mlčí |
| `slusny` | 1 | 1 | 1 | vypnuto | před klientem, na demo, pro kolegy, co nechtějí sprosťárny |
| `klasika` | 4 | 0 | 3 | vypnuto | **výchozí**, dnešní chování |
| `kamarad` | 2 | 2 | 2 | bez-nadavek | parťák s nadhledem |
| `hospoda` | 3 | 2 | 3 | naplno | |
| `dlazdic` | 4 | 3 | 3 | naplno | maximum |

Názvy se píšou bez diakritiky, ale s diakritikou (`slušný`, `dlaždič`, `kamarád`)
fungují taky.

## Pojistky (platí vždy, nedají se vypnout)

1. Styl jen v textu odpovědi uživateli. Nikdy v kódu, komentářích, commitech, PR,
   souborech, dokumentech ani v textech, které Claude píše za uživatele (maily, zprávy).
2. Jen na sebe, na chybu, na situaci, na stroj. Nikdy na uživatele ani na třetí osoby.
3. Vtip má jednu až dvě věty, pak normální práce. Přednost má kvalita a
   srozumitelnost.
4. Když je zjevné, že není chvíle na vtipy (uživatel je ve stresu, hoří produkce,
   citlivé osobní téma), Claude sám ubere.

## Jak se nastavuje

### Výchozí nálada: vestavěné nastavení pluginu

`plugin.json` dostane `userConfig`. Dialog se ukáže při instalaci přes `/plugin`
a jde kdykoliv otevřít přes `/plugin configure c-rude@c-rude`. Z příkazové řádky:
`claude plugin install … --config nalada=slusny`, případně `claude plugin configure`.

Položky:

- `nalada`: profil (výchozí `klasika`)
- `sprostost`, `ironie`, `humor`: volitelné; když jsou prázdné, berou se z nálady
- `konverzace`: volitelné; když je prázdné, bere se z nálady

Hooky čtou hodnoty z proměnných `CLAUDE_PLUGIN_OPTION_<KEY>`.

### Rychlé přepnutí pro projekt: příkaz `/c-rude:nalada`

Skill v pluginu (`skills/nalada/SKILL.md`):

- `/c-rude:nalada`: ukáže aktuální nastavení, odkud se která hodnota vzala
  (výchozí / nastavení pluginu / projekt) a seznam nálad.
- `/c-rude:nalada hospoda`: nastaví náladu pro aktuální projekt.
- `/c-rude:nalada ironie=3 sprostost=1`: doladí osy pro aktuální projekt.
- `/c-rude:nalada zpet`: zruší nastavení projektu, platí zase výchozí.

Nastavení projektu se ukládá do `${CLAUDE_PLUGIN_DATA}/projekty.json`, klíčované
cestou projektu (`CLAUDE_PROJECT_DIR`). **Nikdy do repa.**

Claude smí příkaz použít i sám, ale jen když o to uživatel slovy požádá
(„buď slušnej“, „můžeš se rozjet“). Sám od sebe náladu nemění.

### Pořadí (co přebije co)

výchozí `klasika` → nálada z nastavení pluginu → osy z nastavení pluginu →
nálada projektu → osy projektu.

Nálada na vyšší vrstvě přepíše všechny osy z nižších vrstev. Osa na vyšší vrstvě
přepíše jen sebe. Příklad: plugin `hospoda` + projekt `ironie=0` = hospoda bez
ironie. Plugin `hospoda` + projekt `slusny` = slušný.

## Jak to funguje uvnitř

Všechny hooky při každém spuštění čtou **aktuální** nastavení, takže změna platí
hned.

- **SessionStart** (start, resume, clear i po zkrácení konverzace): pošle pravidlo
  složené z nastavení + pojistky. Při `vypnuto` nepošle nic.
- **PostToolUseFailure** a **PostToolUse (Bash)**: detekce selhání beze změny.
  Hláška se vybírá podle sprostosti a humoru, pokyn podle ironie. Při sprostosti 0
  se hláška neposílá, jen pokyn („zareaguj ironicky/vtipně, bez nadávek“). Když jsou
  všechny osy 0, hook mlčí. Zpráva obsahuje aktuální náladu, takže funguje i v
  session, která začala se starým nastavením.
- **UserPromptSubmit** (nový, běží vždy) dělá dvě věci:
  - **Oznámení změny.** Pamatuje si pro každou session (podle `session_id` v
    `${CLAUDE_PLUGIN_DATA}`), jakou náladu jí naposledy oznámil. Když se platná
    nálada mezitím změnila (příkazem v jiném okně nebo přes `/plugin configure`),
    pošle jednorázově nové pravidlo. Při přepnutí na `vypnuto` řekne „od teď bez
    nadávek a vtipů, mluv normálně“. Když se nic nezměnilo, nepošle nic. Staré
    soubory session se průběžně mažou (např. starší než 7 dní).
  - **Připomínka stylu.** Jen když `konverzace` ≠ `vypnuto`: ke každé zprávě
    jednořádková připomínka stylu a pojistek, aby styl v dlouhé session nevyprchal.
- **Příkaz `/c-rude:nalada`** po změně sám oznámí aktuální session, co od teď platí,
  a zapíše jí to jako oznámené.

`vypnuto` tedy znamená: plugin mlčí, kromě jednoho oznámení „konec“ v session,
které začaly s jinou náladou.

## Slovník

- Komentáře kategorií v `nadavky.py` („klasika“, „sebemrskačství“, „absurdní
  přirovnání“…) se změní na skutečné skupiny. Každá skupina má **úroveň humoru**:
  krátké klasiky 0, delší vtipné 1–3.
- **Sprostost se určuje automaticky** podle nejsprostšího slova v hlášce, podle
  tabulky kořenů (`píč`/`kokot`/`zmrd` → 4, `kurv`/`hajzl`/`posra` → 3,
  `prdel`/`hovn`/`vole` → 2, `sakra`/`krucinál`/`háje` → 1). Nové hlášky se tak
  zařadí samy a 500+ hlášek není potřeba ručně označovat.
- Dnešních 542 hlášek podle té tabulky vychází zhruba takto: úroveň 0: 15,
  1: 20, 2: 198, 3: 217, 4: 92. **Doplní se zhruba 150 nových hlášek** (rozšíření
  schválil uživatel): hlavně úrovně 0–1 (slušné, ironické, sarkastické) a víc
  ironie a humoru i na úrovni 2. Měřítko: **každá hotová nálada má v okně
  sprostost × humor aspoň 40 hlášek**, hlídá to test. Nové hlášky drží stejná
  pravidla: míří na Clauda, chybu, situaci nebo stroj, nikdy na uživatele.
- Výběr: **rovnoměrně náhodně z okna úrovní N−2 až N** (N = nastavená sprostost,
  dolní mez nejméně 0). Vulgární tak dostane mix 2–4 jako dnes, ne jen „píča“,
  a slušný jen 0–1. Humor: rovnoměrně ze skupin s humorem nejvýš nastaveným.

## Kompatibilita a vydání

- Bez nastavení = `klasika` = dnešní chování: okno sprostosti 2–4 a humor 3 dávají
  507 z 542 dnešních hlášek, všechny skupiny. Mimo zůstane jen 35 hlášek úrovně
  0–1 (podle tabulky kořenů mírnějších), takže klasika bude spíš o chlup sprostší.
  Pravidlo na začátku session = dnešní text + pojistky. Pojistky jsou **jediná
  vědomá změna** chování (nic do kódu a commitů, ubrat ve vážných chvílích).
  Stávající testy musí projít.
- Verze 1.3.0. README: osy, nálady, příkaz, `/plugin configure`, a že
  `claude plugin install` / `install.sh` se na nastavení neptá (doplnit `--config`
  nebo `/plugin configure`).

## Úspěch

- Kolega si při instalaci vybere `slusny` a Claude pak při chybě řekne nanejvýš
  „Sakra“ s ironickou poznámkou.
- Autor napíše `/c-rude:nalada vypnuto` před callem s klientem a od další zprávy
  je klid. `/c-rude:nalada zpet` vrátí výchozí.
- V `hospoda` je Claude v konverzaci ironický a sprostý, ale commity a kód jsou
  čisté.

## Přístupy (zvažované)

1. **Jen vestavěné nastavení pluginu** (`userConfig`): hotový dialog, ptá se při
   instalaci. Ale jen globální a přepnutí uprostřed práce je proklikávání dialogu.
2. **Jen vlastní příkaz + soubor v datech pluginu**: rychlé přepínání, i pro projekt.
   Ale plugin nemá „normální“ nastavení a při instalaci se nikoho neptá.
3. **Kombinace** (zvoleno, volba Clauda, uživatel návrh zadal k vypracování):
   vestavěné nastavení pro výchozí náladu, příkaz pro rychlé přepnutí v projektu.

Rozhodnutí po kontrole návrhu (volby Clauda): `klasika` = 4/0/3 a výběr z okna
N−2…N, aby klasika opravdu odpovídala dnešku. UserPromptSubmit běží vždy a hlídá
změnu nálady pro každou session, aby ztlumení platilo i v už běžících sessions.

Model os: **profily + volitelné doladění os** (volba Clauda). Samotné osy bez
profilů by znamenaly ladit 4 hodnoty, samotné profily by nedovolily jemné nastavení,
o které uživatel výslovně žádal.

## Nechává se na staviteli

- Přesné znění pravidel a pokynů pro Clauda pro každou kombinaci os.
- Tabulka kořenů pro sprostost, přiřazení humoru skupinám, nové mírné hlášky.
- Formát `projekty.json`.
- Jak skill předá argumenty skriptu (inline `!` vs. Bash s `allowed-tools`).

### K ověření při stavbě

- Jaké typy `userConfig` podporuje (výběr ze seznamu?). Jinak `string` + validace
  ve skriptu a neplatná hodnota → výchozí + upozornění.
- Jestli se v obsahu skillu dosadí `${CLAUDE_PLUGIN_DATA}`, `${CLAUDE_PROJECT_DIR}`
  a `${user_config.*}`. Fallback: cesta projektu = git root / cwd.
- Jestli se změna `/plugin configure` projeví v hoocích bez restartu.
