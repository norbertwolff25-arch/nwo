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
    {"id": "b", "label": "Programm", "aktion": "app", "ziel": "/x"},
    {"id": "c", "label": "Mandat", "aktion": "url", "ziel": "https://example.org/m", "kennzeichen": "prioc"}]}))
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
env = {**os.environ, "HANDY_DRIVE": str(DRIVE), "HANDY_DASH": str(DASH), "HANDY_SPOOL": str(SPOOL), "HANDY_TAKT": "0.3", "HANDY_STARTER": "/bin/zsh"}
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
    assert "Nachrichten" in liste and "GEHEIM" not in liste and "Mandat" not in liste and "Programm" not in liste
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
        k.add_init_script("if(window===top)window.claude={use:async()=>({callTool:(s,t,x)=>_drive(t,x)})}")
        pg = k.new_page()
        fehler = []
        pg.on("pageerror", lambda e: fehler.append(str(e)))
        url = (HIER.parent / "seite/index.html").as_uri()

        def bild(n):
            if len(sys.argv) > 2:
                pg.screenshot(path=f"{sys.argv[2]}/{n}.png")

        pg.goto(url)
        pg.wait_for_selector("nav a")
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
        b.close()
    print("ALLES GUT")
finally:
    helfer.terminate()
    shutil.rmtree(W, ignore_errors=True)
