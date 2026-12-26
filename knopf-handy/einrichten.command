#!/bin/zsh
# Richtet das Hilfsprogramm fürs Handy ein (startet bei der Anmeldung). Mit --entfernen wird es wieder abgeschaltet.
# Nötig ist nur, was macOS mitbringt. Kein sudo, keine offenen Ports.
cd "${0:A:h}" || exit 1
MARKE=de.knopf-dashboard.handy
PLIST=$HOME/Library/LaunchAgents/$MARKE.plist
LOG=$HOME/Library/Logs/knopf-handy.log
launchctl bootout gui/$UID/$MARKE 2>/dev/null
if [[ $1 == --entfernen ]]; then
  rm -f $PLIST; print "Abgeschaltet. Vom Handy startet nichts mehr."; exit 0
fi
chmod 755 handy.py osa-handy lauf.command
xattr -d com.apple.quarantine handy.py osa-handy lauf.command 2>/dev/null
mkdir -p ${PLIST:h} ${LOG:h}; : > $LOG
cat > $PLIST <<P
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>Label</key><string>$MARKE</string>
<key>ProgramArguments</key><array><string>/usr/bin/python3</string><string>$PWD/handy.py</string></array>
<key>RunAtLoad</key><true/>
<key>KeepAlive</key><true/>
<key>ThrottleInterval</key><integer>30</integer>
<key>StandardOutPath</key><string>$LOG</string>
<key>StandardErrorPath</key><string>$LOG</string>
</dict></plist>
P
sleep 1
launchctl bootstrap gui/$UID $PLIST || { print "Das Hilfsprogramm ließ sich nicht starten."; exit 1; }
print "Falls macOS fragt, ob python3 auf Google Drive zugreifen darf: bitte erlauben."
for i in {1..60}; do
  grep -q bereit $LOG && { print "Läuft. Google Drive ist erreichbar."; exit 0; }
  sleep 1
done
print "Noch nicht bereit. Letzte Meldung:"; tail -3 $LOG; exit 1
