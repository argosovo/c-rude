---
name: skore
description: Ukáže osobní statistiku nadávek c-rude (dnes, týden, celkem, rekordy). Smazání statistiky jen na výslovnou žádost uživatele.
argument-hint: "[smaz]"
allowed-tools: Bash(python3 ${CLAUDE_PLUGIN_ROOT}/scripts/skore.py *)
---

Spusť přesně tenhle příkaz:

```bash
python3 ${CLAUDE_PLUGIN_ROOT}/scripts/skore.py --data "${CLAUDE_PLUGIN_DATA}" $ARGUMENTS
```

- Výstup ukaž uživateli beze změny v bloku kódu. Klidně k němu přidej jednu
  krátkou vtipnou poznámku v mezích aktuální nálady c-rude.
- Statistika je jen uživatele a leží jen u něj v počítači, nikam ji neposílej.
- Když uživatel chce statistiku smazat, nejdřív se ho zeptej, jestli to myslí
  vážně. Teprve po souhlasu spusť příkaz s argumenty `smaz --ano`.
