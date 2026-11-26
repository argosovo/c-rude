---
name: nalada
description: Zobrazí nebo přepne náladu pluginu c-rude (sprostost, ironie, humor, styl v konverzaci) pro aktuální projekt. Použij jen na výslovnou žádost uživatele („buď slušnej“, „vypni nadávky“, „můžeš se rozjet“, „přepni na hospodu“), nikdy sám od sebe.
argument-hint: "[nálada | osa=hodnota … | reakce=styl | hlas=… | zpet]"
allowed-tools: Bash(python3 ${CLAUDE_PLUGIN_ROOT}/scripts/nalada.py *)
---

Spusť přesně tenhle příkaz (argumenty na konci nech, jak jsou):

```bash
python3 ${CLAUDE_PLUGIN_ROOT}/scripts/nalada.py --data "${CLAUDE_PLUGIN_DATA}" --projekt "${CLAUDE_PROJECT_DIR}" --session "${CLAUDE_SESSION_ID}" --globalni 'nalada=${user_config.nalada};sprostost=${user_config.sprostost};ironie=${user_config.ironie};humor=${user_config.humor};konverzace=${user_config.konverzace};reakce=${user_config.reakce};hlas=${user_config.hlas}' $ARGUMENTS
```

- Když uživatel náladu popsal slovy a argumenty chybí, převeď to na argument:
  nálada (`vypnuto`, `slusny`, `klasika`, `kamarad`, `hospoda`, `dlazdic`),
  osy (`sprostost=0–4`, `ironie=0–3`, `humor=0–3`,
  `konverzace=vypnuto|bez-nadavek|naplno`), styl reakce na nadávky uživatele
  (`reakce=podle-situace|kajicnik|partak|uklidnovac|vypnuto`), hlas – nářečí nebo
  postava (`hlas=zadny|nahodny|ostrava|podkrkonosi|hradec|brno|plzen|hana|mistr|urednik|babicka|filozof`) nebo `zpet`
  (zrušit nastavení projektu).
  Náladu a osy nekombinuj v jednom volání.
- Bez argumentů příkaz jen vypíše, co platí. Ukaž to uživateli stručně.
- Po změně shrň výsledek jednou větou. Pokud výstup obsahuje nové pravidlo
  („Od teď platí tohle“ nebo „Nálada je teď vypnuto“), řiď se jím od teď místo
  předchozího pravidla c-rude.
- Když příkaz skončí chybou, ukaž uživateli, jaké hodnoty jsou platné.
