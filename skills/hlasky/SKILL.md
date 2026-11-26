---
name: hlasky
description: Vlastní hlášky c-rude – vypíše je, přidá novou nadávku nebo oslavu, nebo jednu smaže. Přidávat a mazat jen na výslovnou žádost uživatele, nikdy sám od sebe.
argument-hint: "[pridej [oslava] TEXT | smaz ČÍSLO]"
allowed-tools: Bash(python3 ${CLAUDE_PLUGIN_ROOT}/scripts/hlasky.py *)
---

Spusť přesně tenhle příkaz (argumenty na konci nech, jak jsou):

```bash
python3 ${CLAUDE_PLUGIN_ROOT}/scripts/hlasky.py --data "${CLAUDE_PLUGIN_DATA}" --projekt "${CLAUDE_PROJECT_DIR}" --globalni 'nalada=${user_config.nalada};sprostost=${user_config.sprostost};ironie=${user_config.ironie};humor=${user_config.humor};konverzace=${user_config.konverzace}' $ARGUMENTS
```

- Bez argumentů vypíše očíslované hlášky a cestu k souboru (jde upravit i ručně).
- `pridej TEXT` přidá nadávku, `pridej oslava TEXT` oslavu. TEXT dej vždy do
  jednoduchých uvozovek (apostrof uvnitř zapiš jako `'\''`), aby ho bash nerozbil:
  `pridej 'Kurva (zase); Docker!'`. Jeden řádek, nejvýš 200 znaků. `smaz ČÍSLO`
  smaže hlášku podle čísla z výpisu.
- Hlášky **nikdy nepřidávej ani nemaž sám od sebe**, jen když o to uživatel
  výslovně požádá.
- Hlášku, která míří na konkrétní lidi nebo skupiny lidí, **vždy odmítni**
  a vysvětli, že c-rude nadává jen na sebe, chybu, situaci nebo stroj – tahle
  pojistka se vypnout nedá.
- Výsledek shrň jednou větou.
