# c-rude: hlasy (nářečí a postavy)

Stav: návrh ke schválení · 2026-11-26 · 4. kolo ze 4

Navazuje na předchozí specy ve stejné složce. Nálady, osy, reakce, pojistky,
vlastní hlášky, panel `/nadavky` a vrstvy nastavení platí beze změny.

## Proč

Aby plugin kolegy bavil víc: Claude nadává a mluví ostravsky, hantecem nebo jako
mistr ze stavby. Uživatel chce určitě **Ostravu**, **Podkrkonoší** (kolega
z Lázní Bělohrad), **Hradec Králové** (sídlo firmy), dál **Brno, Plzeň, Olomouc**.
Postavy (mistr ze stavby, úředník, babička, hospodský filozof) uživatel schválil
jako součást kola.

## Cíle

- Nové nastavení **`hlas`**, nezávislé na náladě (jako `reakce`): `zadny` (výchozí),
  jeden z hlasů, nebo `nahodny` (každá session si vylosuje jeden).
- Každý hlas má **vlastní hlášky** (nadávky i oslavy) a **pokyn pro Clauda**, jak
  mluvit (typická slova, tvary, místní reálie).
- Hlasy: `ostrava`, `podkrkonosi`, `hradec`, `brno`, `plzen`, `hana`, `mistr`,
  `urednik`, `babicka`, `filozof`.
- Nastavení všude, kde jde nastavit cokoliv jiného: `/plugin configure`,
  `/c-rude:nalada hlas=…`, panel `/nadavky` (nový řádek).
- Hlasy jsou **textové soubory**, které jde snadno opravit bez sahání do kódu
  (kolega z Bělohradu) a nový region je jen nový soubor.

## Ne-cíle

- Hlas v kódu, commitech nebo souborech (pojistky beze změny).
- Zvuk, víc regionů v tomhle kole (ale přidání souboru stačí).
- Jazyková dokonalost: nářečí jsou „pro srandu“, opravitelná.

## Anti-cíle

- Vtip o lidech z regionu nebo stereotypy o nich („líní Hanáci“). Vtip je o
  jazyce, místech a situaci.
- Etnické nebo jiné skupinové nadávky (hantec jich pár má, nepoužijí se).
- Postava, která nadává na uživatele (mistr nesmí „seřvat mládence“, nadává na
  sebe, chybu a materiál).
- Hlas přebije strop nálady nebo pojistky.

## Hlasy jako soubory

`hlasy/<id>.txt` v UTF-8:

```text
nazev: Ostrava
popis: po ostravsku – pyčo, kaj, šak, fajne
pokyn: Mluv a nadávej po ostravsku: krátké samohlásky, „pyčo“, „kaj“ (kde), „šak“, „fajne“, „synku“; reálie šichta, Baník, Stodolní, haldy.
poradi: 1
---
Pyčo, to sem zas pokazil.
Šak to je v řiti, synku.
oslava: Fajne, šak to jede!
```

- Hlavička do řádku `---`: `nazev`, `popis` (popisek do nastavení, ≤ 64 znaků
  i s id), `pokyn` (jeden řádek), `poradi` (číslo pro řazení).
- Pod `---`: co řádek, to hláška, `oslava:` = oslava, `#` = komentář. Stejná
  pravidla jako vlastní hlášky (max 200 znaků, smetí se ignoruje).
- Sprostost hlášek se počítá z `KORENY`. Přibude kořen `p[yý]č` (ostravské „pyčo“)
  na úrovni 4 s názvem „píča“.
- Humor hlášek hlasu je 0 (projdou při každé úrovni humoru).

### Obsah (první verze, opravitelná)

| hlas | nadávky | oslavy | rozložení úrovní |
|---|---|---|---|
| nářečí (6) | ≥ 24 | ≥ 6 | aspoň 3 hlášky na každé úrovni 1–4 a aspoň 2 oslavy úrovně ≤ 1 |
| postavy (4) | ≥ 16 | ≥ 4 | aspoň 2 hlášky na každé úrovni 1–4 a aspoň 1 oslava úrovně ≤ 1 |

Měřítko hlídá test. Reálie podle návrhu schváleného v konverzaci: Ostrava (pyčo,
kaj, šak, fajne, šichta, Baník, Stodolní), Podkrkonoší (nesó, jó, Krakonoš, Sněžka,
boudy), Hradec (východočeské tvary + salon republiky, Bílá věž, soutok Labe
s Orlicí), Brno – hantec (šalina, hokna, škopek, zoncna, Prýgl; bez etnických
výrazů), Plzeň (ju, dyk, Prazdroj, Viktorka), Haná (bode, dobré, tvarůžky, Svatý
Kopeček), mistr ze stavby (materiál, fušeři, „to je na hovno práce“ o sobě),
úředník (čísla jednací, razítka, „dle směrnice“), babička („Ježíšmarjá“, „to je
nadělení“, buchty), hospodský filozof (úvahy u piva o smyslu chyb).

## Chování

- **Výběr hlášek:** pořadí vlastní hláška (šance 1/3, už existuje) → hláška hlasu
  (šance **2/3** ze zbytku) → běžný výběr. Hláška hlasu z okna úrovní jako běžná
  (`max(0, c−1)…c` u chyb v sérii, N−2…N u oslav). Když v okně nic není, z hlášek
  hlasu do stropu, jinak běžný výběr.
- **Pokyn:** `pravidlo_session` přidá řádek „Hlas: <nazev>. <pokyn>“. Reakce na
  chybu, oslava, reakce na nadávku uživatele a připomínka konverzace přidají krátké
  „(hlas: <nazev>)“. Hlas barví reakce vždy, běžnou řeč jen se zapnutou
  konverzací (stejné pravidlo jako denní doba).
- **`nahodny`:** při `SessionStart` se vylosuje hlas a uloží do stavu session
  (`hlas: {"vybrany": id}`). Bez dat pluginu se losuje při každém hooku (bez
  paměti) – přijatelné.
- **Změna hlasu za běhu** (příkaz, panel, `/plugin configure`): `UserPromptSubmit`
  ji pozná jako změnu nálady (stav session si pamatuje oznámený hlas) a jednou
  oznámí „Hlas se změnil na X: <pokyn>“, při `zadny` „Hlas vypnutý, mluv normálně“.
- `vypnuto` (nálada) → hlas se nepoužije.

## Nastavení

- `konfigurace`: klíč `hlas` v `KLICE`, `spocitej_hlas(globalni, projekt) ->
  (hodnota, zdroj)` jako `spocitej_reakci`. Přepnutí nálady v projektu hlas
  nemaže (jako reakci). Platné hodnoty = `zadny`, `nahodny` a id souborů v `hlasy/`.
- `POPISKY["hlas"]` z hlaviček souborů (`<id> – <popis>`), plus
  `zadny – normální čeština` a `nahodny – každá session jiný hlas`.
- `userConfig.hlas` v `plugin.json` s `options` z `POPISKY["hlas"]` (pořadí:
  `zadny`, `nahodny`, hlasy podle `poradi`), výchozí `zadny – …`. Test hlídá
  shodu manifestu se soubory.
- `/c-rude:nalada hlas=ostrava` a řádek `hlas: …` ve výpisu.
- Panel `/nadavky`: nový řádek **Hlas ‹ ostrava ›** s popiskem, `panel.py stav`
  vrací `hlasy` (id → popis) a hlas obou cílů. Řádek se chová jako Reakce.

## Přístupy (zvažované)

1. Hlasy jako slovník v Python kódu: jednoduché, ale pro kolegu nepohodlné.
2. **Textový soubor na hlas** (zvoleno, volba Clauda): opravitelné bez kódu, nový
   region = nový soubor, stejný formát jako vlastní hlášky.
3. JSON: nejhorší na ruční úpravy.

## Rozhodnuto s uživatelem

- Nářečí v pořadí Ostrava, Podkrkonoší, Hradec, pak Brno, Plzeň, Haná.
- Hradec se od Podkrkonoší liší hlavně reáliemi (jazykově jsou blízko).
- Postavy (mistr, úředník, babička, filozof) ano.
- Hlas nezávislý na náladě, `nahodny`, hlas barví reakce a běžnou řeč jen se
  zapnutou konverzací, šance 2/3 – návrh, který uživatel odsouhlasil („ok“).

## Nechává se na staviteli

- Texty hlášek a pokynů (v mezích tabulky a pojistek).
- Parser souborů (sdílet s `vlastni.py`, kde to dává smysl).
- Přesné znění oznámení změny hlasu.
