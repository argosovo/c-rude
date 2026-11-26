#!/usr/bin/env bash
# Nainstaluje plugin c-rude do Claude Code z této složky (pro instalaci ze zipu).
# Složku po instalaci NEMAŽ – Claude Code z ní čte marketplace.
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

command -v claude >/dev/null || { echo "Chybí příkaz 'claude' (Claude Code CLI)."; exit 1; }
command -v python3 >/dev/null || { echo "Chybí python3, plugin ho potřebuje."; exit 1; }

claude plugin marketplace add "$DIR" || true   # už může být přidaný
# Aktualizace přes `update`: `uninstall` by smazal uloženou náladu a statistiky.
if claude plugin list 2>/dev/null | grep -q "c-rude@c-rude"; then
  claude plugin update c-rude@c-rude
else
  claude plugin install c-rude@c-rude --scope user
fi

echo
echo "Hotovo. Spusť nový Claude Code a zkus mu zadat něco, co selže."
echo "Náladu (sprostost, ironie, humor) nastavíš v Claude Code přes /plugin configure c-rude@c-rude,"
echo "pro jeden projekt přes /c-rude:nalada."
