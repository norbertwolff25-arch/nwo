#!/bin/zsh
# Führt einen Ablauf fürs Handy im Terminal aus: gleiche Skripte und gleiche Rechte wie am Mac,
# nur Fenster und Browserseite gehen ans Handy. Aufruf durch handy.py: lauf.command <Ordner> <Skript>
S=$1; ZIEL=$2
print $$ > $S/pid
export HANDY_LAUF=$S OSA=${0:A:h}/osa-handy ABGLEICH_KEIN_BROWSER=1 ABGLEICH_WARTEN=${ABGLEICH_WARTEN:-1800}
print "Vom Handy gestartet. Fragen und Ergebnis erscheinen dort, dieses Fenster bitte offen lassen."
KENNWORT=${ZIEL:h:h}/kennwort.sh
if [[ -x $KENNWORT ]] && ! $KENNWORT --vorhanden; then
  # Das Kennwort wird nie übers Handy abgefragt.
  $OSA -e 'display dialog' "Das Kennwort des reMarkable ist nicht gespeichert. Bitte den Abgleich einmal am Mac starten und dort „Speichern und weiter“ wählen."
  print 1 > $S/ende; exit 1
fi
if (( $+commands[caffeinate] )); then caffeinate -i -w $$ & fi
$ZIEL 2>&1 | tee $S/log.txt
r=${pipestatus[1]}
print $r > $S/ende
exit $r
