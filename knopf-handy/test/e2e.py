"""Ganzer Weg an einer Nachbildung: Handyseite im Browser, nachgebautes Google Drive (ein Ordner), echtes handy.py,
echte melden.zsh und echte Rückfrageseite des Abgleichs, aber erfundene Fragen und kein reMarkable.

Aufruf: python3 e2e.py <Ordner mit melden.zsh und lesen/>     Braucht zsh, playwright und die Pakete des Abgleichs.
"""
import base64
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import time

from playwright.sync_api import sync_playwright

HIER = pathlib.Path(__file__).resolve().parent
PLANER = pathlib.Path(sys.argv[1]).resolve()
W = pathlib.Path(tempfile.mkdtemp())
DRIVE, DASH, SPOOL = W / "drive", W / "dash", W / "spool"
(DASH / "planer/lesen").mkdir(parents=True)
DRIVE.mkdir()
shutil.copy(PLANER / "melden.zsh", DASH / "planer/")
for p in (PLANER / "lesen").glob("*.*"):
    if p.is_file():
        shutil.copy(p, DASH / "planer/lesen/")
(DASH / "planer/kennwort.sh").write_text("#!/bin/sh\n[ ! -e \"$(dirname \"$0\")/ohne\" ]\n")
(DASH / "planer/kennwort.sh").chmod(0o755)
(DASH / "knoepfe.json").write_text(json.dumps({"knoepfe": [
    {"id": "a", "label": "Nachrichten", "gruppe": "Lesen", "aktion": "url", "ziel": "https://example.org/", "beschreibung": "GEHEIM"},
    {"id": "b", "label": "Programm", "symbol": "🧪", "aktion": "app", "ziel": "/PFAD"},
    {"id": "f", "label": "Anderer Mac", "aktion": "url", "ziel": "https://example.org/b", "geraete": ["mac-b"]},
    {"id": "k", "label": "Kalender abgleichen", "gruppe": "Kalender 2027", "aktion": "shell", "ziel": "BEFEHL", "geraete": ["mac-a"]},
    {"id": "l", "label": "Kalender ansehen", "gruppe": "Kalender 2027", "aktion": "shell", "ziel": "BEFEHL"},
    {"id": "c", "label": "Mandat", "aktion": "url", "ziel": "https://example.org/m", "kennzeichen": "prioc"}]}))
(DASH / "geraet.json").write_text('{"geraet": "mac-a"}')
OBERFLAECHE = """<section id="t-werkzeuge"><button data-wz="md">Markdown-Editor</button>
<select><option value="wlan">WLAN</option></select><button data-md="b" title="Fett ⌘B"><b>F</b></button>
<table><tr><th colspan="2">Drucken</th></tr><tr><td>Als „PDF“ &amp; mehr</td><td>⌘P</td></tr></table></section>
<section id="t-sonst"><button id="x">Nicht dabei</button></section>
<script>document.querySelectorAll('.webauf').forEach(b=>b.onclick=()=>senden({op:'link',url:'https://claude.ai/artifact/TEST'}));</script>"""
(DASH / "oberflaeche.html").write_text(OBERFLAECHE, encoding="utf-8")
(DASH / "secondbrain.json").write_text(json.dumps({"eintraege": [
    {"id": "index", "gruppe": "Startnotizen", "label": "Index", "url": "https://drive.google.com/i", "pfad": "obsidian://PFAD"},
    {"id": "drive", "gruppe": "Vault", "label": "Oberster Ordner", "url": "https://drive.google.com/oben"},
    {"id": "finder", "gruppe": "Vault", "label": "Finder", "pfad": "/PFAD"}]}))
(DASH / "knoepfe-lokal.json").write_text('{"knoepfe": []}')
(DASH / "planer/lesen/kalender-abgleichen.command").write_text(r'''#!/bin/zsh
cd "$(dirname "$0")/.."; source ./melden.zsh
schritt "1 von 3" "Handschrift vom reMarkable holen"
frage "reMarkable nicht gefunden.

Bitte mit dem USB-Kabel anschließen." "Abbrechen" "Nochmal versuchen"
[[ $antwort == Nochmal* ]] || { ergebnis fehler "Keine Verbindung zum reMarkable." "Deine Termine sind unverändert."; exit 1; }
gut "Kopie liegt auf dem Mac."
schritt "2 von 3" "Lesen und abgleichen"
PYTHONPATH=$PWD/lesen python3 - <<'Q' || { ergebnis teil "Abgebrochen."; exit 1; }
import sys, base64, io
import abgleich
from PIL import Image
b = io.BytesIO(); Image.effect_noise((900, 700), 90).save(b, "PNG")
bild = "data:image/png;base64," + base64.b64encode(b.getvalue()).decode()
fragen = [{"art": "ersatz", "titel": "Testreise", "name": "Reise, Zeile 1", "platz": ["R", 1], "ersetzbar": True, "bilder": [bild],
           "werte": {"langname": "Testreise </script><b>", "von": "2027-05-12", "bis": "2027-05-13"}}]
n = []
def uebernehmen(a):
    n.append(1)
    if len(n) == 1: raise abgleich.Fehler("0|Bitte noch einmal ansehen.")
    print("   übernommen", a["0"]["tun"], flush=True)
sys.exit(0 if abgleich.frage_seite(fragen, ["Hinweis"], uebernehmen) else 2)
Q
gut "Termine sind abgeglichen."
schritt "3 von 3" "Kalender bauen"
ergebnis ok "Der Kalender auf dem reMarkable ist aktualisiert." "Alles da."
''')
(DASH / "planer/lesen/kalender-abgleichen.command").chmod(0o755)
env = {**os.environ, "HANDY_DRIVE": str(DRIVE), "HANDY_DASH": str(DASH), "HANDY_SPOOL": str(SPOOL), "HANDY_TAKT": "0.3", "HANDY_ABGLEICH": "1", "HANDY_STARTER": "/bin/zsh"}
helfer = subprocess.Popen([sys.executable, str(HIER.parent / "handy.py")], env=env)


def drive(tool, x):
    """Antwortet wie der Google-Drive-Konnektor."""
    if tool == "create_file":
        (DRIVE / x["title"]).write_text(x["textContent"], encoding="utf-8")
        return {"payload": {"id": x["title"]}}
    if tool == "download_file_content":
        return {"payload": {"content": base64.b64encode((DRIVE / x["fileId"]).read_bytes()).decode()}}
    if "mimeType" in x["query"]:
        return {"payload": {"files": [{"id": "O", "title": "Knopf-Dashboard-Handy"}]}}
    if ".pdf" in x["query"]:
        return {"payload": {"files": [{"viewUrl": "https://drive.google.com/x"}]}}
    z = lambda p: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(p.stat().st_mtime))
    return {"payload": {"files": [{"id": p.name, "title": p.name, "modifiedTime": z(p), "createdTime": z(p)} for p in DRIVE.glob("*.json")]}}


def auftrag(kennung, **mehr):
    (DRIVE / f"auftrag-{kennung}.json").write_text(json.dumps({"knopf": "kalender-abgleich", "lauf": kennung, "zeit": time.time(), **mehr}))


def warte(was, sek=15):
    ende = time.time() + sek
    while time.time() < ende:
        if was():
            return
        time.sleep(0.1)
    raise AssertionError("Zeit abgelaufen")


def stand(kennung):
    p = sorted(DRIVE.glob(f"stand-{kennung}-*.json"))
    return json.loads(p[-1].read_text()) if p else {}


try:
    # Abgelaufene, fremde und falsch benannte Aufträge starten nie.
    auftrag("a" * 20, zeit=time.time() - 400)
    auftrag("b" * 20, knopf="rm -rf /")
    auftrag("c" * 20, lauf="d" * 20)
    warte(lambda: not list(DRIVE.glob("auftrag-*")))
    assert not list(SPOOL.iterdir()) and not list(DRIVE.glob("stand-*"))
    liste = (DRIVE / "knoepfe-handy.json").read_text()
    assert "Nachrichten" in liste and "GEHEIM" not in liste and "Mandat" not in liste and "Programm" in liste
    assert not any(x in liste for x in ("PFAD", "BEFEHL", "Anderer Mac", "Nicht dabei"))
    j = json.loads(liste)
    assert j["board"].endswith("/TEST") and j["shortcuts"] == [["Drucken", [["Als „PDF“ & mehr", "⌘P"]]]]
    assert "drive.google.com/oben" not in liste and [e["label"] for e in j["secondbrain"]] == ["Index"]
    assert j["werkzeuge"] == ["Markdown-Editor", "WLAN", "Fett ⌘B"]
    # Ohne gespeichertes Kennwort wird nicht am Handy danach gefragt.
    (DASH / "planer/ohne").touch()
    auftrag("e" * 20)
    warte(lambda: stand("e" * 20).get("zustand") == "fertig")
    assert "Kennwort" in stand("e" * 20)["ergebnis"][0] and not stand("e" * 20)["ok"]
    (DASH / "planer/ohne").unlink()

    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM"))
        k = b.new_context(viewport={"width": 390, "height": 844}, has_touch=True, is_mobile=True)
        k.expose_function("_drive", drive)
        k.add_init_script("if(window===top)window.claude={use:async()=>({callTool:(s,t,x)=>_drive(t,x),save:async()=>{}})}")
        qrjs = os.environ.get("QRJS")  # qrcode-generator 2.0.4, dist/qrcode.js; ohne die Datei wird der QR-Teil übersprungen
        k.route("https://cdn.jsdelivr.net/**", lambda r: r.fulfill(path=qrjs, content_type="text/javascript", headers={"Access-Control-Allow-Origin": "*"}) if qrjs else r.abort())
        pg = k.new_page()
        fehler = []
        pg.on("pageerror", lambda e: fehler.append(str(e)))
        url = (HIER.parent / "seite/index.html").as_uri()

        def bild(n):
            if len(sys.argv) > 2:
                pg.screenshot(path=f"{sys.argv[2]}/{n}.png")

        pg.goto(url)
        pg.wait_for_selector("#links a")
        bild(1)
        # Abbrechen in der ersten Frage
        pg.click("#los")
        pg.click("text=Abbrechen")
        pg.wait_for_selector("text=Nicht fertig geworden")
        assert "Keine Verbindung" in pg.inner_text("#erg")
        pg.click("#zu")
        # Ganzer Weg, dazwischen wird die Seite neu geladen
        pg.click("#los")
        pg.wait_for_selector("text=Nochmal versuchen")
        bild(2)
        pg.reload()
        pg.click("text=Nochmal versuchen")
        r = pg.frame_locator("iframe")
        r.locator("#ok").wait_for(timeout=20000)
        bild(3)
        assert pg.frames[1].evaluate("typeof window.claude") == "undefined"
        r.locator("#ok").click()
        r.locator("#ja").click()
        r.locator("text=Bitte noch einmal ansehen.").first.wait_for(timeout=20000)
        r.locator("#ok").click()
        r.locator("#ja").click()
        pg.wait_for_selector("text=Kalender ist aktualisiert", timeout=20000)
        assert "übernommen ja" in pg.text_content("#log") and pg.locator("iframe").count() == 0
        bild(4)
        assert not fehler, fehler
        pg.click("#zu")
        assert pg.locator("#los").is_enabled()
        # Dieselben Reiter wie am Mac. Knöpfe für Programme werden gezeigt, sind aber nicht antippbar.
        assert pg.inner_text("#links div >> nth=0").endswith("Programm") and pg.locator("#links a").count() == 3
        assert pg.locator("#links a", has_text="Kalender ansehen").get_attribute("href").startswith("https://drive.google.com/")
        for t in ("projekte", "zettel"):
            pg.click(f"#tab-{t}")
            assert pg.locator(f"#t-{t} a").get_attribute("href") == "https://claude.ai/artifact/TEST"
        pg.click("#tab-secondbrain")
        assert pg.locator("#sb a").count() == 1 and "Startnotizen" in pg.inner_text("#sb")
        bild(8)
        pg.click("#tab-werkzeuge")
        if qrjs:
            pg.fill("#qtext", "https://example.org/ä")
            pg.wait_for_selector("#qbild:not([hidden])")
            bild(5)
            pg.screenshot(path=str(W / "x.png"))
            for art, felder in {"text": {}, "wlan": {"wssid": "Test;Netz", "wpw": "a:b"}}.items():
                pg.select_option("#qart", art)
                for f, w in felder.items():
                    pg.fill("#" + f, w)
                if art == "wlan":
                    pg.set_input_files("#qlogo", str(W / "x.png"))
                    pg.wait_for_selector("#qweg:not([hidden])")
                pg.wait_for_timeout(400)
                import cv2
                import numpy
                roh = base64.b64decode(pg.get_attribute("#qbild", "src").split(",")[1])
                text = cv2.QRCodeDetector().detectAndDecode(cv2.imdecode(numpy.frombuffer(roh, numpy.uint8), 1))[0]
                assert text == ("https://example.org/ä" if art == "text" else r"WIFI:T:WPA;S:Test\;Netz;P:a\:b;;"), text
        pg.click("#w-sc")
        assert "⌘P" in pg.inner_text("#sc")
        pg.click("#w-md")
        pg.fill("#mdt", "Hallo <img src=x onerror=alert(1)>\n\n- eins")
        pg.click("[aria-label='Überschrift 1']")
        assert pg.locator("#mdvor img").count() == 0 and pg.inner_text("#mdvor h1") == "eins"
        bild(6)
        # Änderung am Mac: Das Handy zieht ohne Neuladen nach und meldet unbekannte Werkzeuge.
        pg.clock.install()
        pg.reload()
        assert "eins" in pg.input_value("#mdt")
        pg.click("#tab-knoepfe")
        pg.wait_for_selector("text=Nachrichten")
        bild(7)
        (DASH / "knoepfe-lokal.json").write_text('{"knoepfe": [{"id": "n", "label": "Ganz neu", "aktion": "url", "ziel": "https://example.org/n"}]}')
        (DASH / "oberflaeche.html").write_text(OBERFLAECHE.replace("WLAN", "Rechner"), encoding="utf-8")
        warte(lambda: "Ganz neu" in (DRIVE / "knoepfe-handy.json").read_text() and "Rechner" in (DRIVE / "knoepfe-handy.json").read_text())
        pg.clock.run_for(61000)
        pg.wait_for_selector("text=Ganz neu")
        pg.click("#tab-werkzeuge")
        assert "Rechner" in pg.inner_text("#wneu")
        assert not fehler, fehler
        b.close()
    print("ALLES GUT")
finally:
    helfer.terminate()
    shutil.rmtree(W, ignore_errors=True)
