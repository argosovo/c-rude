# c-rude: drobnosti (reakce na tvoje nadávky, denní doba, vlastní hlášky, grep)

Stav: návrh ke schválení · 2026-11-26 · 2. kolo ze 4 (3. vlastní panel s metry, 4. postavy a nářečí)

Navazuje na `2026-11-26-nastaveni-nalady-design.md` a
`2026-11-26-pribeh-session-design.md`. Všechno odtamtud platí dál: nálady a jejich
strop, pojistky, data jen v `CLAUDE_PLUGIN_DATA`, hooky nikdy nespadnou, při
`vypnuto` plugin mlčí a nic nezapisuje.

## Proč

Aby plugin lidi bavil víc. Claude reaguje, když nadává uživatel. Tón se mění podle
denní doby. Každý si může přidat vlastní hlášky. A plugin přestane nadávat na
`grep`, který jen nic nenašel.

## Cíle

1. **Reakce na nadávky uživatele.** Výchozí styl je „podle situace“, jde přepnout.
   Nadávky uživatele se počítají do statistiky.
2. **Denní doba.** Krátká jednorázová poznámka o tónu pro noc, pondělní ráno, páteční
   odpoledne a víkend. K tomu komentář k pátečnímu deployi.
3. **Vlastní hlášky.** Příkaz `/c-rude:hlasky` a ručně editovatelný textový soubor,
   pro nadávky i oslavy.
4. **`grep` a spol.** Exit kód 1 u příkazů, kde neznamená chybu, se za chybu nepočítá.
5. **Metry ve vestavěném nastavení.** V `/plugin configure` a `/config` má každá
   úroveň u sebe metr a popis.

## Ne-cíle

- Vlastní hlášky pro projekt nebo sdílené s kolegy (jsou osobní).
- Nastavení časového pásma, státní svátky.
- Reakce na každou nadávku (jen občas, viz níže).

## Anti-cíle

- Reakce, která míří na uživatele: kajícník bere vinu na sebe, parťák nadává na
  situaci nebo nástroj, nikdy na člověka.
- Falešné poplachy: reakce na citát, na text v uvozovkách nebo v kódu, nebo na
  hlášku, kterou uživatel zrovna přidává do slovníku.
- Otravnost: reakce na každou zprávu, poznámka o denní době u každé zprávy.
- Poznámky o denní době, které soudí uživatele („ty ses zbláznil“). Vtip je o
  situaci („pracujeme v sobotu, to už je diagnóza“).
- Zpomalení: nic z toho nesmí přidat znatelnou prodlevu k hookům.

## 1. Reakce na nadávky uživatele

### Detekce (UserPromptSubmit)

- Bere se text promptu (`prompt` ve vstupu hooku). Prompt začínající `/`
  (příkaz nebo skill) se ignoruje celý.
- Před vyhodnocením se odstraní bloky kódu (```` ``` ````), inline kód (`` ` ``),
  text v uvozovkách („…“, "…", “…”) a citované řádky začínající `>`.
- Nadávka = `sprostost_textu ≥ 2` (slova jako „blbost“ nebo „sakra“ reakci
  nespustí). Do statistiky se počítají všechna nalezená slova (`spocitej_nadavky`),
  ale jen když prompt reakci spustil nebo by ji spustil (≥ 2).
- **Nanejvýš jednou za 5 zpráv** v session. Počítadlo zpráv a číslo poslední reakce
  se drží ve stavu session.
- Při `vypnuto` (nálada) nebo `reakce = vypnuto` nic.

### Styly

| styl | chování |
|---|---|
| `podle-situace` (**výchozí**) | Claude z kontextu pozná, na co uživatel nadává: na Clauda → kajícník, na nástroj nebo situaci → parťák |
| `kajicnik` | vezme vinu na sebe s humorem („Máš pravdu, kurva, to jsem zvoral já.“) |
| `partak` | přidá se k nadávání na situaci („Jo, ten Docker je fakt na hovno.“) |
| `uklidnovac` | s humorem uklidní („Dýchej. Já to spravím.“), bez nadávek |
| `vypnuto` | nereaguje (do statistiky se dál počítá) |

- Sprostost reakce je nanejvýš sprostost nálady. Nálada bez sprostosti (S = 0)
  znamená reakci bez nadávek. Reakce na tvoji nadávku je **událost** jako chyba
  nebo oslava, takže smí nadávat až do S bez ohledu na nastavení `konverzace`
  (`konverzace` řídí jen běžné odpovědi). Pojistky platí (nikdy na uživatele ani třetí osoby,
  jedna až dvě věty, pak normální odpověď).
- Pokyn pro Clauda je jedna věta přidaná ke kontextu zprávy. Reakce má být
  na začátku odpovědi, pak normální práce.

### Nastavení stylu

- Nový klíč **`reakce`** vedle nálady (ne součást nálady): nastavení pluginu
  (`userConfig.reakce`, výběr z `podle-situace, kajicnik, partak, uklidnovac,
  vypnuto`, výchozí `podle-situace`) a projekt (`/c-rude:nalada reakce=partak`).
- Projekt přebije nastavení pluginu. Přepnutí nálady (`/c-rude:nalada hospoda`)
  reakci projektu **nemaže**. `/c-rude:nalada zpet` maže všechno nastavení
  projektu včetně reakce.
- Výpis `/c-rude:nalada` ukáže i řádek `reakce: … (zdroj)`.

### Statistika

- Nová událost `nadavky_uzivatele` (`session`, `slova`, `celkem`).
- `/c-rude:skore`: na konec řádků Dnes / Týden / Celkem se připojí
  ` · ty: 4 nadávky`, když je nenulové.
- Nadávky uživatele se nepočítají do milníků ani rekordů Clauda.

## 2. Denní doba

### Období (místní čas)

| období | kdy | tón (vždy v mezích nálady) |
|---|---|---|
| `noc` | 23:00–4:59, každý den | unavenější, o chlup nevrlejší, občas utrousí, že by se mělo jít spát |
| `pondelni-rano` | pondělí 5:00–10:59 | rezignovaný |
| `patecni-odpoledne` | pátek 13:00–22:59 | víkendová netrpělivost, opatrnost u deploye |
| `vikend` | sobota a neděle 5:00–22:59 | vtip o práci o víkendu (o situaci, ne o člověku) |

Mimo tyto úseky žádné období.

- **UserPromptSubmit:** když se období liší od posledního oznámeného v této session
  (i na začátku session), přidá jednu poznámku o tónu a uloží období do stavu session.
  Tón **platí celé období**. Při přechodu na „žádné období“ přijde jednořádkové
  „období skončilo, zpátky k normálnímu tónu“ (jen když nějaké období bylo
  oznámené). Při `vypnuto` nic.
- **Co tón zabarví:** reakce na události (chyba, oslava, páteční deploy, tvoje
  nadávka). Běžné odpovědi jen tehdy, když `konverzace` ≠ `vypnuto`. Text poznámky
  to říká výslovně, u `klasika` a `slusny` třeba „…pro reakce na chyby a oslavy,
  jinak mluv normálně“.
- **Změna nálady** (oznámení „předchozí pravidlo neplatí“) zruší i oznámené
  období, takže se při další zprávě ohlásí znovu.
- Text poznámky obsahuje aktuální čas a období, např. „[c-rude] Je 2:13 v noci:
  klidně buď o chlup unavenější a nevrlejší…“.

### Páteční deploy

- `PostToolUse` Bash, **úspěšný** příkaz v období `patecni-odpoledne`, který je
  deploy: klíč příkazu (`klic_prikazu`) je v množině `git push`, `npm publish`,
  `docker push`, `kubectl apply`, `helm upgrade`, `helm install`,
  `terraform apply`, `fly deploy`, `flyctl deploy`, nebo první segment příkazu
  obsahuje slovo `deploy` (`npm run deploy`, `make deploy`, `./deploy.sh`).
- Pak pokyn: krátce a vtipně okomentuj páteční deploy (v mezích nálady).
  **Jednou za session a den.**
- Kontrola času proběhne dřív než parsování příkazu, takže mimo pátek nic nestojí.
- Při běhu na pozadí (`run_in_background`) se komentuje taky: deploy se rozjel.

## 3. Vlastní hlášky

### Soubor

`${CLAUDE_PLUGIN_DATA}/vlastni-hlasky.txt` v UTF-8:

```text
# moje hlášky – co řádek, to hláška
Kurva, zase ten Docker.
oslava: Ha! Docker poražen.
```

- Řádek = nadávka. Prefix `oslava:` = oslava. `#` = komentář, prázdné řádky se
  ignorují. Řádek delší než 200 znaků se ignoruje.
- Sprostost se určí sama (`KORENY`). Humor se bere jako 0, takže vlastní hláška
  projde při každé úrovni humoru.

### Výběr

- Vlastní hlášky omezuje **jen strop**, ne spodek okna. U chyby je to úroveň
  ≤ cílová úroveň série `c`, u oslavy úroveň ≤ S. Hláška bez nadávky se tak objeví
  i v `klasika`. Při S = 0 se vlastní nadávky nepoužijí, vlastní oslava bez nadávky
  ano.
- Když nějaká vlastní hláška projde stropem, s pravděpodobností **1/3** se vybere
  jedna vlastní (jen ta jedna) místo běžného výběru. Totéž pro oslavy.
- Výpis `/c-rude:hlasky` u hlášky, která se v aktuální náladě kvůli stropu nikdy
  neobjeví, napíše „(v aktuální náladě se nepoužije)“.
- Hooky soubor čtou při každém výběru. Chybějící nebo nečitelný soubor znamená
  žádné vlastní hlášky.

### Příkaz `/c-rude:hlasky`

- Bez argumentů vypíše očíslovaný seznam s úrovní sprostosti a cestou k souboru:
  `3. [kurva/3] Kurva, zase ten Docker.`
- `pridej <text>` přidá nadávku, `pridej oslava <text>` oslavu. Text bez okolních
  uvozovek, jeden řádek, nejvýš 200 znaků.
- `smaz <číslo>` smaže hlášku podle čísla ve výpisu. Komentáře zůstanou.
- Skill: Claude hlášky **nikdy nepřidává ani nemaže sám od sebe**, jen na výslovnou
  žádost uživatele. Hlášku mířící na konkrétní lidi nebo skupiny lidí **odmítne
  vždy** a vysvětlí pojistku, protože ta se vypnout nedá.

## 4. `grep` a spol.

- `PostToolUseFailure` Bash s **exit kódem 1** (z `tool_error`, „Exit code 1“), kde
  program posledního segmentu příkazu (za poslední rourou nebo oddělovačem) je
  `grep`, `egrep`, `fgrep`, `rg`, `ag`, `ack`, `diff`, `cmp`, `test`, `[`, `[[`
  nebo `pgrep`: není to chyba. Žádná nadávka, žádná událost, série se nemění.
- Exit kód 2 a víc (u `grep` skutečná chyba) se počítá jako dřív.

## 5. Metry ve vestavěném nastavení

Claude Code neumí oddělit popisek možnosti od její hodnoty (`config.describe`
mění jen popisek řádku, ne možností). Proto **hodnoty možností budou rovnou
popisky s metrem**. Plugin z nich vyčte, co potřebuje:

| pole | možnosti (přesně, ≤ 64 znaků) |
|---|---|
| `nalada` | `vypnuto – plugin mlčí`, `slusny – sakra, krucinál`, `klasika – vulgárně při chybách`, `kamarad – ironie a humor, nadávky jen při chybách`, `hospoda – sprostě i v řeči`, `dlazdic – maximum` (výchozí `klasika – vulgárně při chybách`) |
| `sprostost` | `podle nálady`, `▯▯▯▯ 0 – žádná`, `▮▯▯▯ 1 – slušná (sakra, krucinál)`, `▮▮▯▯ 2 – peprná (do prdele, ty vole)`, `▮▮▮▯ 3 – sprostá (kurva)`, `▮▮▮▮ 4 – vulgární` |
| `ironie` | `podle nálady`, `▯▯▯ 0 – žádná`, `▮▯▯ 1 – jemná`, `▮▮▯ 2 – sarkastická`, `▮▮▮ 3 – jedovatá` |
| `humor` | `podle nálady`, `▯▯▯ 0 – žádný`, `▮▯▯ 1 – občas vtip`, `▮▮▯ 2 – přirovnání a nadsázka`, `▮▮▮ 3 – absurdní přirovnání` |
| `konverzace` | `podle nálady`, `vypnuto – jen při chybách`, `bez-nadavek – ironie a humor bez nadávek`, `naplno – i nadávky` |
| `reakce` | `podle-situace – kajícník nebo parťák`, `kajicnik – vezme vinu na sebe`, `partak – nadává s tebou na situaci`, `uklidnovac – uklidní, bez nadávek`, `vypnuto – nereaguje` (výchozí `podle-situace – …`) |

- `normalizuj_hodnotu` přijme popisek i starou holou hodnotu: odstraní úvodní
  `▮▯` a mezery, vezme text před ` – ` a pak normalizuje jako dosud
  (`▮▮▮▯ 3 – sprostá (kurva)` → `3`, `hospoda – sprostě i v řeči` → `hospoda`).
- Výpis `/c-rude:nalada` ukazuje osy taky s metrem:
  `sprostost: ▮▮▮▯ 3 – sprostá (projekt)`.
- Skill `/c-rude:nalada` předává hodnoty z nastavení beze změny, takže popisky
  s mezerami a pomlčkou musí projít bashem (jednoduché uvozovky, už dnes).

### K ověření při stavbě

- Co Claude Code udělá s uloženou hodnotou, která už není mezi `options` (uživatel
  s 1.4.0 má uložené `hospoda` nebo `3`). Plugin ji přečte. Jde o to, jestli dialog
  nebo načtení pluginu nehlásí chybu. Pokud ano, popsat v README, jak hodnotu
  přenastavit.
- Že se `▮▯` a `–` správně zobrazí v dialogu a v `/config`.

## Konfigurace a vydání

- `userConfig.reakce` (string s `options` podle tabulky metrů výše).
- Verze 1.5.0. README: sekce „Drobnosti“ (reakce a styly, denní doba, vlastní
  hlášky, grep), doplnit výpis skóre.

## Přístupy (zvažované)

**Kde je nastavení stylu reakce:**
1. Jen nastavení pluginu: jednoduché, ale bez přepnutí pro projekt.
2. **Vedle nálady** (zvoleno, volba Clauda): nastavení pluginu + `/c-rude:nalada
   reakce=…` pro projekt, stejný mechanismus vrstev. Do nálad se reakce neplete,
   aby ji přepnutí nálady nemazalo.

**Kde jsou vlastní hlášky:**
1. JSON spravovaný jen příkazem: robustní, ale ručně se edituje špatně.
2. **Textový soubor v datech pluginu** (zvoleno, volba Clauda): co řádek, to
   hláška, spravuje ho příkaz i editor, přežije aktualizace a není v repu.

## Rozhodnuto s uživatelem

- Druhé kolo = reakce na nadávky uživatele, denní doba, vlastní hlášky. `grep`
  navrhl Claude a uživatel nic nenamítl.
- Reakce primárně „podle situace“ (kajícník / parťák podle toho, na co se nadává),
  sekundárně nastavitelná.
- Návrhy chování denní doby, vlastních hlášek a `grep` uživatel nerozporoval.

## Volby po kontrole návrhu (Claude)

- Vlastní hlášky omezuje jen strop nálady, ne spodek okna. Cena: vlastní slušná
  hláška se objeví i ve vulgární náladě (to je záměr).
- Tón denní doby barví reakce na události vždy, běžnou řeč jen se zapnutou
  konverzací. Reakce na události smí nadávat do S i při `bez-nadavek`. Cena:
  v `kamarad` může reakce na tvoji nadávku obsahovat „do prdele“.
- Tón platí celé období, konec období se ohlásí a změna nálady období zruší.
  Cena: o jednu krátkou poznámku víc za den.
- Hlášky Claude nikdy nepřidá sám. Hlášky mířící na lidi se odmítnou vždy.

## Nechává se na staviteli

- Přesné znění pokynů (reakce podle stylu, poznámky o denní době, páteční deploy).
- Regexy pro odstranění uvozovek a citací. Parsování exit kódu z `tool_error`.
- Formát výpisu `/c-rude:hlasky`.
- Kde přesně ve stavu session žijí počítadlo zpráv, poslední reakce, období a
  páteční deploy (držet se stávajícího formátu `{"nalada", "serie", "stop", …}`).
