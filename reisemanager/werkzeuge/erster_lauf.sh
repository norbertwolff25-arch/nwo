#!/bin/bash
# Erster Lauf auf dem Mac: Dateien holen, Kern testen, Startbestand einlesen, prüfen, Browserzugang einrichten.
#
#   werkzeuge/erster_lauf.sh <rclone-Ordner Belege> <rclone-Ordner Zahlungen>
#   werkzeuge/erster_lauf.sh --lokal            # Dateien liegen schon in lokal/, nichts wird geholt
#
# Beispiel: werkzeuge/erster_lauf.sh "gdrive:Pfad/zum/Belegordner" "gdrive:Pfad/zur/Zahlungsdatenbank"
# Es wird nur gelesen. In Concur wird nichts geschrieben.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p lokal

schritt() { printf '\n== %s\n' "$1"; }
fehlt() { echo "Fehlt: $1" >&2; exit 1; }

if [ "${1:-}" != "--lokal" ]; then
  [ $# -eq 2 ] || { sed -n '2,8p' "$0"; exit 2; }
  command -v rclone >/dev/null || fehlt "rclone"
  schritt "Dateien holen (nur lesen)"
  rclone copy "$1" lokal --include "Reisen_*.xlsx" --include "Reisemanager_*.json" --max-depth 1
  rclone copy "$2" lokal --include "NWO_Pay_*_Zahlungen.csv" --max-depth 1
fi

mappe=$(ls -1 lokal/Reisen_*.xlsx 2>/dev/null | sort -V | tail -1 || true)
[ -n "$mappe" ] || fehlt "lokal/Reisen_<Jahr>_vNN.xlsx"
[ -f lokal/Reisemanager_einstellungen.json ] || fehlt "lokal/Reisemanager_einstellungen.json"
[ -f lokal/Reisemanager_startbestand-zusatz.json ] || fehlt "lokal/Reisemanager_startbestand-zusatz.json"
command -v swift >/dev/null || fehlt "swift (Xcode)"
python3 -c "import openpyxl" 2>/dev/null || fehlt "Python-Paket openpyxl (pip3 install openpyxl)"

schritt "Kern testen"
swift test 2>&1 | grep -E "Executed|error" | tail -2

schritt "Startbestand aus $mappe"
python3 werkzeuge/mappe_zu_startbestand.py "$mappe" lokal/startbestand.json
swift build 2>&1 | tail -1
rm="$(swift build --show-bin-path)/reisemanager"
ablage="$HOME/Library/Application Support/Reisemanager"
mkdir -p "$ablage"
cp lokal/Reisemanager_einstellungen.json "$ablage/einstellungen.json"
export REISEMANAGER_EINSTELLUNGEN="$ablage/einstellungen.json"

schritt "Einlesen"
"$rm" import startbestand lokal/startbestand.json lokal/Reisemanager_startbestand-zusatz.json
for datei in lokal/NWO_Pay_*_Zahlungen.csv; do
  [ -f "$datei" ] && "$rm" import nwopay "$datei"
done

schritt "Erkennen und prüfen"
"$rm" erkennen
"$rm" status | sed -n '1,/^Privatreisen/p'
"$rm" pruefen | tail -1

schritt "Browserzugang einrichten"
if command -v npm >/dev/null; then
  (cd concur && npm install --silent && npx playwright install chromium >/dev/null && npm test 2>&1 | grep -E "^# (pass|fail)")
else
  echo "npm fehlt: Node.js installieren, dann in concur/ 'npm install && npx playwright install chromium && npm test'"
fi

cat <<'ENDE'

Fertig. Weiter:
  swift run ReisemanagerApp                       App starten
  cd concur && node concur.js anmelden            Concur öffnen, selbst anmelden
  cd concur && node concur.js erkunden seite.json Seite aufnehmen (ohne Feldinhalte)
ENDE
