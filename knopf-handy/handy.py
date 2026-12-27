#!/usr/bin/python3
"""Knopf-Dashboard fürs Handy: Hilfsprogramm auf dem Mac.

Liest Aufträge aus dem eigenen Google-Drive-Ordner „Knopf-Dashboard-Handy“, startet den fest hinterlegten Ablauf
im Terminal und reicht Schritte, Rückfragen und Ergebnis über denselben Ordner ans Handy weiter.
Es gibt keinen offenen Zugang zum Mac und keine freien Befehle: Ausgeführt wird nur, was in AUFTRAEGE steht.
Dateien im Ordner werden nie überschrieben, sondern nummeriert (Aufbau: README.md).
"""
import html.parser
import json
import os
import pathlib
import re
import shlex
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request

HIER = pathlib.Path(__file__).resolve().parent
HEIM = pathlib.Path.home()
DASH = pathlib.Path(os.environ.get("HANDY_DASH") or HEIM / "KnopfDashboard")
SPOOL = pathlib.Path(os.environ.get("HANDY_SPOOL") or HEIM / "Library/Application Support/Knopf-Handy")
ORDNER = "Knopf-Dashboard-Handy"
AUFTRAEGE = {"kalender-abgleich": "planer/lesen/kalender-abgleichen.command"}
GUELTIG = 300        # Sekunden. Ein älterer Auftrag startet nie, auch nicht, wenn der Mac später aufwacht.
STARTFRIST = 60
AUFHEBEN = 900       # so lange bleiben die Dateien nach dem Ende für das Handy liegen
TEIL = 500_000       # Zeichen je Datei, damit das Handy große Rückfragen in Stücken lädt
TAKT = float(os.environ.get("HANDY_TAKT", 3))
ABGLEICH = float(os.environ.get("HANDY_ABGLEICH", 60))        # Sekunden, dann zieht das Handy Änderungen am Dashboard des Macs nach
LAUF = r"[a-z0-9]{16,40}"
NAME = re.compile(rf"(auftrag|stand|fragen|antwort)-({LAUF})(?:-[0-9-]+)?\.json")


def melde(*t):
    print(time.strftime("%d.%m. %H:%M:%S"), *t, flush=True)


def lies(p):
    """JSON lesen. None, solange die Datei fehlt oder noch nicht vollständig angekommen ist."""
    try:
        return json.loads(pathlib.Path(p).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def schreib(p, wert):
    p = pathlib.Path(p)
    neu = p.with_name("." + p.name)
    neu.write_text(json.dumps(wert, ensure_ascii=False), encoding="utf-8")
    neu.replace(p)


def drive_ordner():
    if os.environ.get("HANDY_DRIVE"):
        return pathlib.Path(os.environ["HANDY_DRIVE"])
    wolke = HEIM / "Library/CloudStorage"
    treffer = [k / a / ORDNER for k in sorted(wolke.glob("GoogleDrive-*")) for a in ("Meine Ablage", "My Drive")
               if (k / a / ORDNER).is_dir()]
    if len(treffer) != 1:
        raise OSError(f"Ordner „{ORDNER}“ {len(treffer)}-mal in Google Drive gefunden, erwartet wird genau einer")
    return treffer[0]


def weg(p):
    try:
        p.unlink()
    except OSError:
        pass


def lebt(pid):
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def ablauf_offen(ziel):
    return subprocess.run(["/usr/bin/pgrep", "-f", "^/bin/zsh .*" + re.escape(pathlib.Path(ziel).name)],
                          stdout=subprocess.DEVNULL).returncode == 0


def im_terminal(datei):
    if os.environ.get("HANDY_STARTER"):
        return subprocess.Popen([os.environ["HANDY_STARTER"], str(datei)])
    return subprocess.run(["/usr/bin/open", "-a", "Terminal", str(datei)], timeout=30, check=True)


class Lauf:
    def __init__(self, drive, kennung):
        self.drive, self.id, self.dir = drive, kennung, SPOOL / kennung
        self.nr = 0
        self.letzter = None
        self.gelesen = 0
        self.rest = ""
        self.zeilen, self.erledigt = [], set()
        self.seite = None
        self.start = time.time()
        self.fertig = None

    def stand(self, **mehr):
        """Neuen Stand nur schreiben, wenn sich etwas geändert hat."""
        s = {"lauf": self.id, "zeilen": self.zeilen[-120:], **mehr}
        if s != self.letzter:
            self.letzter = s
            self.nr += 1
            (self.drive / f"stand-{self.id}-{self.nr:04d}.json").write_text(
                json.dumps({**s, "nr": self.nr, "zeit": time.time()}, ensure_ascii=False), encoding="utf-8")

    def beende(self, ok, texte):
        self.fertig = time.time()
        self.stand(zustand="fertig", ok=ok, ergebnis=texte)
        (self.dir / "gemeldet").touch()
        melde("Lauf", self.id, "beendet, ok =", ok)

    def beginne(self, ziel):
        self.dir.mkdir(parents=True, mode=0o700)
        skript = DASH / ziel
        if not skript.is_file():
            return self.beende(False, ["Der Ablauf wurde auf dem Mac nicht gefunden."])
        if ablauf_offen(ziel):
            return self.beende(False, ["Der Abgleich läuft auf dem Mac schon. Bitte dort weitermachen oder das Terminalfenster schließen."])
        datei = self.dir / "Kalender abgleichen (Handy).command"
        datei.write_text("#!/bin/zsh\nexec " + shlex.join([str(HIER / "lauf.command"), str(self.dir), str(skript)]) + "\n")
        datei.chmod(0o700)
        self.stand(zustand="laeuft")
        try:
            im_terminal(datei)
        except (OSError, subprocess.SubprocessError) as f:
            self.beende(False, [f"Das Terminal ließ sich nicht starten: {f}"])

    # ---- Ausgabe des Ablaufs
    def lies_log(self):
        try:
            with open(self.dir / "log.txt", "rb") as f:
                f.seek(self.gelesen)
                roh = f.read()
        except OSError:
            return
        ganz = roh[:roh.rfind(b"\n") + 1]
        self.gelesen += len(ganz)
        for z in ganz.decode("utf-8", "replace").splitlines():
            z = z.strip()
            m = re.match(r"Rückfrageseite: (http://127\.0\.0\.1:\d+/[\w-]+/)$", z)
            if m:
                self.oeffne_seite(m[1])
            elif z and not re.fullmatch(r"[═.]+", z) and not z.startswith(("❓", "→")):
                self.zeilen.append(z[:300])

    def oeffne_seite(self, adresse):
        def hol(was):
            with urllib.request.urlopen(adresse + was, timeout=20) as r:
                return r.read().decode("utf-8")
        nr = self.seite["nr"] + 1 if self.seite else 1
        text = json.dumps({"html": hol(""), "daten": json.loads(hol("fragen"))}, ensure_ascii=False)
        teile = [text[i:i + TEIL] for i in range(0, len(text), TEIL)]
        for i, t in enumerate(teile):
            (self.drive / f"fragen-{self.id}-{nr}-{i}.json").write_text(json.dumps({"text": t}, ensure_ascii=False), encoding="utf-8")
        self.seite = {"nr": nr, "teile": len(teile), "adresse": adresse, "offen": True, "antwort": None}

    def offene_frage(self):
        for p in sorted(self.dir.glob("frage-*.json")):
            if not (self.dir / p.name.replace("frage", "antwort")).exists():
                return lies(p)
        return None

    # ---- Antworten vom Handy
    def lies_antworten(self, frage):
        for p in sorted(self.drive.glob(f"antwort-{self.id}-*.json")):
            if p.name in self.erledigt:
                continue
            a = lies(p)
            if not isinstance(a, dict):
                continue
            self.erledigt.add(p.name)
            if frage and a.get("zu") == f"f{frage['nr']}" and a.get("wert") in frage["knoepfe"]:
                schreib(self.dir / f"antwort-{frage['nr']}.json", a["wert"])
                frage = None
            elif self.seite and self.seite["offen"] and a.get("zu") == f"s{self.seite['nr']}" and isinstance(a.get("wert"), dict):
                self.sende(a)

    def sende(self, a):
        w = {k: a["wert"][k] for k in ("antworten", "ersetzen_bestaetigt", "abbruch") if k in a["wert"]}
        try:
            r = urllib.request.Request(self.seite["adresse"] + "antwort", data=json.dumps(w).encode(), method="POST")
            with urllib.request.urlopen(r, timeout=60) as x:
                code, inhalt = x.status, json.load(x)
        except urllib.error.HTTPError as f:
            code = f.code
            try:
                inhalt = json.load(f)
            except ValueError:
                inhalt = {"nr": "", "text": "Der Mac hat die Antwort abgelehnt."}
        except (OSError, ValueError):
            code, inhalt = 503, {"nr": "", "text": "Der Abgleich auf dem Mac antwortet nicht mehr."}
        self.seite["antwort"] = {"k": a.get("k"), "code": code, "inhalt": inhalt}
        if code == 200:
            self.seite["offen"] = False

    def runde(self):
        # Reihenfolge zählt: Erst das Ende merken, dann den Rest der Ausgabe lesen, damit keine Zeile fehlt.
        ende, pid = lies(self.dir / "ende"), lies(self.dir / "pid")
        if ende is None and pid and not lebt(pid):
            ende = lies(self.dir / "ende")
            ende = -1 if ende is None else ende
        self.lies_log()
        frage = self.offene_frage()
        self.lies_antworten(frage)
        if ende is not None:
            texte = [lies(p) for p in sorted(self.dir.glob("meldung-*.json"))]
            texte = [t for t in texte if t] or ["Der Ablauf wurde auf dem Mac vorzeitig beendet." if ende else "Fertig."]
            return self.beende(ende == 0 and texte[-1].startswith(("✅", "Fertig")), texte)
        if pid is None and time.time() - self.start > STARTFRIST:
            return self.beende(False, ["Das Terminal auf dem Mac hat den Ablauf nicht gestartet."])
        frage = self.offene_frage()
        mehr = {}
        if frage:
            mehr["frage"] = frage
        if self.seite:
            mehr["seite"] = {k: self.seite[k] for k in ("nr", "teile", "offen", "antwort")}
        warten = bool(frage or (self.seite and self.seite["offen"]))
        self.stand(zustand="frage" if warten else "laeuft", **mehr)


def aufraeumen(drive, ausser=()):
    """Dateien beendeter oder vergessener Läufe entfernen."""
    jetzt = time.time()
    for p in drive.glob("*.json"):
        m = NAME.fullmatch(p.name)
        if m and m[2] not in ausser:
            try:
                if jetzt - p.stat().st_mtime > AUFHEBEN:
                    weg(p)
            except OSError:
                pass
    for d in SPOOL.iterdir():
        if d.is_dir() and d.name not in ausser and jetzt - d.stat().st_mtime > 7 * 86400:
            shutil.rmtree(d, ignore_errors=True)


class Oberflaeche(html.parser.HTMLParser):
    """Liest aus der Seite des Dashboards am Mac, was dort fest steht: Shortcut-Tabelle und Namen der Werkzeuge."""

    def __init__(self):
        super().__init__()
        self.bereich, self.tief, self.art, self.text = "", 0, None, ""
        self.shortcuts, self.werkzeuge, self.zellen = [], [], []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "section":
            self.bereich = a.get("id") or ""
        if self.bereich != "t-werkzeuge":
            return
        if tag == "tr":
            self.zellen = []
        if tag in ("th", "td"):
            self.art, self.text = tag, ""
        elif tag == "option" or (tag == "button" and ("data-wz" in a or "data-mda" in a or "data-md" in a or "id" in a)):
            self.art, self.text = tag, a.get("title") or ""

    def handle_data(self, text):
        if self.art:
            self.text += text if self.art in ("th", "td") or not self.text else ""

    def handle_endtag(self, tag):
        if tag == "section":
            self.bereich = ""
        elif self.art and tag == self.art:
            text = " ".join(self.text.split())
            if tag == "th":
                self.shortcuts.append([text, []])
            elif tag == "td":
                self.zellen.append(text)
            else:
                self.werkzeuge.append(text)
            self.art = None
        elif tag == "tr" and len(self.zellen) == 2 and self.shortcuts:
            self.shortcuts[-1][1].append(self.zellen)


def oberflaeche():
    """Adresse des Online-Boards, Shortcuts und Werkzeugnamen. Fehlt etwas, bleibt das Feld leer."""
    try:
        seite = (DASH / "oberflaeche.html").read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return {"board": "", "shortcuts": [], "werkzeuge": []}
    m = re.search(r"""\.webauf['"]\).{0,120}?url:\s*['"](https://claude\.ai/[^'"]+)""", seite)
    o = Oberflaeche()
    o.feed(seite)
    return {"board": m[1] if m else "", "shortcuts": o.shortcuts, "werkzeuge": o.werkzeuge}


def secondbrain():
    """Weblinks zum Vault aus secondbrain.json. Lokale Pfade bleiben auf dem Mac. Der oberste Vault-Ordner („drive“)
    fehlt am Handy, weil darin auch der Ordner zum AA-Mandat liegt."""
    eintraege = (lies(DASH / "secondbrain.json") or {}).get("eintraege") or []
    return [{f: str(e.get(f) or "") for f in ("gruppe", "label", "symbol", "url")}
            for e in eintraege if e.get("id") != "drive" and str(e.get("url", "")).startswith("https://")]


def knopfliste(drive):
    """Inhalt des Dashboards fürs Handy. Beschreibungen, Befehle und Pfade bleiben auf dem Mac, Knöpfe zum
    AA-Mandat (prioc) auch. Knöpfe ohne „url“ zeigt das Handy nur an, starten kann es sie nicht."""
    geraet, knoepfe = (lies(DASH / "geraet.json") or {}).get("geraet"), []
    for f in ("knoepfe.json", "knoepfe-lokal.json"):
        inhalt = lies(DASH / f)
        if inhalt is None:
            return
        for b in inhalt.get("knoepfe", []):
            if b.get("kennzeichen") == "prioc" or (b.get("geraete") and geraet not in b["geraete"]):
                continue
            k = {"id": b.get("id") or "", "label": b.get("label") or b.get("id"), "symbol": b.get("symbol") or "•", "gruppe": b.get("gruppe") or "Sonstiges"}
            if b.get("aktion") == "url" and str(b.get("ziel", "")).startswith("https://"):
                k["url"] = b["ziel"]
            knoepfe.append(k)
    neu = {"knoepfe": knoepfe, **oberflaeche(), "secondbrain": secondbrain()}
    ziel = drive / "knoepfe-handy.json"
    if lies(ziel) != neu:
        ziel.write_text(json.dumps(neu, ensure_ascii=False), encoding="utf-8")


def neuer_auftrag(drive):
    for p in sorted(drive.glob("auftrag-*.json")):
        m = NAME.fullmatch(p.name)
        if not m:
            continue
        a = lies(p)
        if a is None:
            continue
        weg(p)
        if (SPOOL / m[2]).exists():
            continue
        zeit = a.get("zeit") if isinstance(a, dict) else None
        if not isinstance(zeit, (int, float)) or abs(time.time() - zeit) > GUELTIG or a.get("lauf") != m[2] or a.get("knopf") not in AUFTRAEGE:
            melde("Auftrag abgelehnt oder abgelaufen:", p.name)
            continue
        return m[2], AUFTRAEGE[a["knopf"]]
    return None


def haupt():
    SPOOL.mkdir(parents=True, exist_ok=True, mode=0o700)
    lauf, fehler, zuletzt = None, "", 0.0
    while True:
        try:
            drive = drive_ordner()
            os.listdir(drive)
            if fehler or not zuletzt:
                melde("bereit")
                fehler = ""
            if time.time() - zuletzt > ABGLEICH:
                zuletzt = time.time()
                knopfliste(drive)
                aufraeumen(drive, {lauf.id} if lauf else ())
            if lauf:
                lauf.runde()
                if lauf.fertig:
                    lauf = None
            else:
                a = neuer_auftrag(drive)
                if a:
                    melde("Auftrag angenommen:", a[0])
                    lauf = Lauf(drive, a[0])
                    lauf.beginne(a[1])
                    if lauf.fertig:
                        lauf = None
        except Exception as f:  # Ein Fehler darf das Hilfsprogramm nie beenden, der nächste Takt versucht es wieder.
            if str(f) != fehler:
                fehler = str(f) or type(f).__name__
                melde("Fehler:", fehler)
        time.sleep(TAKT if lauf is None else min(TAKT, 2))


if __name__ == "__main__":
    if sys.argv[1:] == ["--freigabe"]:  # nur einmal hinsehen, damit macOS nach der Freigabe fragt
        try:
            os.listdir(drive_ordner())
        except OSError as f:
            sys.exit(str(f))
        sys.exit(0)
    try:
        haupt()
    except KeyboardInterrupt:
        sys.exit(0)
