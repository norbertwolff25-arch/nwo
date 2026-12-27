# Knopf-Dashboard fürs Handy

Startet „Kalender abgleichen“ auf dem Mac vom Handy aus, beantwortet dort die Rückfragen und zeigt das Ergebnis. Darunter dieselben Reiter wie im Knopf-Dashboard am Mac: Projekte, Zettel, Knöpfe, Second Brain, Werkzeuge.

    Handyseite (privates Claude-Artifact)  <->  Google-Drive-Ordner „Knopf-Dashboard-Handy“  <->  handy.py auf dem Mac

Der Mac öffnet keinen Zugang nach außen. `handy.py` liest nur den Drive-Ordner und startet nur, was in `AUFTRAEGE` fest eingetragen ist. Wer in diesen Ordner schreiben kann, kann den Abgleich auslösen und Fragen beantworten: Ordner und Google-Konto deshalb nie teilen.

## Dateien
- `seite/index.html`: Handyseite. Braucht als Artifact den Konnektor „Google Drive“ mit `search_files`, `download_file_content`, `create_file`, zum Sichern von Dateien die Fähigkeit `downloads`.
- `handy.py`: Hilfsprogramm, läuft als LaunchAgent über die Mini-App.
- `app/`: Quelle der Mini-App `Knopf-Handy.app`. Sie startet nur `handy.py`, damit die Freigabe für Google Drive allein für sie gilt. Nach einem Neubau muss die Freigabe neu erteilt werden.
- `lauf.command`: führt den Ablauf im Terminal aus, mit denselben Rechten wie der Knopf am Mac.
- `osa-handy`: tritt über die Variable `OSA` an die Stelle von `osascript`, damit Fenster ans Handy gehen.
- `einrichten.command`: einrichten, mit `--entfernen` abschalten.
- `test/e2e.py`: ganzer Weg an einer Nachbildung mit erfundenen Daten.

Die Kalender-Skripte selbst sind nicht Teil dieses Repos und bleiben unverändert. Genutzt werden `OSA`, `ABGLEICH_KEIN_BROWSER`, `ABGLEICH_WARTEN` und die Ausgabezeile `Rückfrageseite: http://127.0.0.1:…`.

## Dateien im Drive-Ordner
Nie überschreiben, immer neu anlegen. `<lauf>` ist eine Zufallskennung.

| Datei | Richtung | Inhalt |
|---|---|---|
| `auftrag-<lauf>.json` | Handy zum Mac | `knopf`, `lauf`, `zeit`, verfällt nach 5 Minuten |
| `antwort-<lauf>-<n>.json` | Handy zum Mac | `zu` (`f1` Fenster, `s1` Rückfrageseite), `wert` |
| `stand-<lauf>-<n>.json` | Mac zum Handy | Schritte, offene Frage, Ergebnis |
| `fragen-<lauf>-<seite>-<teil>.json` | Mac zum Handy | Rückfrageseite samt Bildern, in Stücken |
| `knoepfe-handy.json` | Mac zum Handy | alle Knöpfe (nur Weblinks mit Ziel), Weblinks aus `secondbrain.json` (ohne lokale Pfade und ohne den obersten Vault-Ordner), Adresse des Boards, Shortcuts, Werkzeugnamen; ohne Beschreibungen, Befehle, Pfade und `prioc` |

Eine Viertelstunde nach ihrer letzten Änderung entfernt der Mac die Dateien beendeter Läufe. Google Drive behält sie danach noch bis zu 30 Tage im Papierkorb.

## Gleichstand mit dem Mac
`handy.py` liest jede Minute `knoepfe.json`, `knoepfe-lokal.json` und `oberflaeche.html` und `secondbrain.json`, die Handyseite holt den Stand beim Öffnen und danach jede Minute. Knöpfe, Gruppen, Board-Adresse und Shortcuts ziehen so von selbst nach. QR-Erzeuger und Markdown-Editor sind in `seite/index.html` nachgebaut: Kommt am Mac ein Werkzeug dazu, nennt die Handyseite seinen Namen, bis es hier ergänzt ist (Liste `KENNT`). Das Artifact immer unter derselben Kennung aktualisieren, dann bleibt der Link gleich.

## Regeln
- Knöpfe für Programme und Befehle zeigt das Handy nur an. Starten lässt sich allein der Kalenderabgleich.
- Nichts wird ohne Bestätigung ausgetauscht. Ohne Antwort gilt nach 15 Minuten „Abbrechen“.
- Das Kennwort des reMarkable und ein neuer Geräteschlüssel werden nie übers Handy abgefragt.
