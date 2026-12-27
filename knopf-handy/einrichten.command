#!/bin/zsh
# Richtet das Hilfsprogramm fürs Handy ein (startet bei der Anmeldung). Mit --entfernen wird es wieder abgeschaltet.
# Baut dazu die Mini-App Knopf-Handy.app: Ein Hintergrunddienst mit /usr/bin/python3 wird von macOS bei Google Drive
# abgewiesen, ohne zu fragen. Die Freigabe gilt so nur für diese App. Nötig sind die Xcode-Werkzeuge (cc, codesign).
# Kein sudo, keine offenen Ports.
cd "${0:A:h}" || exit 1
MARKE=de.knopf-dashboard.handy
PLIST=$HOME/Library/LaunchAgents/$MARKE.plist
LOG=$HOME/Library/Logs/knopf-handy.log
APP=$PWD/Knopf-Handy.app
launchctl bootout gui/$UID/$MARKE 2>/dev/null
if [[ $1 == --entfernen ]]; then
  rm -f $PLIST; print "Abgeschaltet. Vom Handy startet nichts mehr."; exit 0
fi
chmod 755 handy.py osa-handy lauf.command
xattr -d com.apple.quarantine handy.py osa-handy lauf.command 2>/dev/null
mkdir -p ${PLIST:h} ${LOG:h}; : > $LOG
# Nur neu bauen, wenn sich die Quelle geändert hat: Eine neue Signatur kostet die erteilte Freigabe.
if [[ ! -x $APP/Contents/MacOS/Knopf-Handy || app/starter.c -nt $APP/Contents/MacOS/Knopf-Handy || app/Info.plist -nt $APP/Contents/MacOS/Knopf-Handy ]]; then
  mkdir -p $APP/Contents/MacOS && cp app/Info.plist $APP/Contents/Info.plist &&
    cc -O2 -Wall -o $APP/Contents/MacOS/Knopf-Handy app/starter.c &&
    codesign --force --sign - $APP && codesign --verify $APP || { print "Die Mini-App ließ sich nicht bauen."; exit 1; }
fi
cat > $PLIST <<P
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>Label</key><string>$MARKE</string>
<key>ProgramArguments</key><array><string>$APP/Contents/MacOS/Knopf-Handy</string></array>
<key>AssociatedBundleIdentifiers</key><string>de.knopf-dashboard.handy.app</string>
<key>RunAtLoad</key><true/>
<key>KeepAlive</key><true/>
<key>ThrottleInterval</key><integer>30</integer>
<key>StandardOutPath</key><string>$LOG</string>
<key>StandardErrorPath</key><string>$LOG</string>
</dict></plist>
P
print "Falls macOS fragt, ob „Knopf-Handy“ auf Google Drive zugreifen darf: bitte erlauben."
# Als normale App geöffnet darf Knopf-Handy fragen, als Hintergrunddienst nicht.
open -n -W $APP --args --freigabe & FRAGE=$!
for i in {1..180}; do kill -0 $FRAGE 2>/dev/null || break; sleep 1; done
launchctl bootstrap gui/$UID $PLIST || { print "Das Hilfsprogramm ließ sich nicht starten."; exit 1; }
for i in {1..60}; do
  grep -q bereit $LOG && { print "Läuft. Google Drive ist erreichbar."; exit 0; }
  sleep 1
done
print "Noch nicht bereit. Letzte Meldung:"; tail -3 $LOG; exit 1
