"""LaunchBox Games Database (0.11.99), ohne Netz: Höchstzahl der Spieler für Mehrspieler-Spiele, zu denen keine andere
Quelle eine Zahl nennt.

Die Datenbank liegt als eine ZIP-Datei bereit (`Metadata.zip`, darin `Metadata.xml`). Die robots.txt der Website nimmt
ZIP-Dateien von automatischen Abrufen aus; deshalb lädt sie der Nutzer im Browser herunter und liest sie hier ein
(docs/abrufe.md, LaunchBox). Das Tool behält daraus nur ein kleines Verzeichnis (FILE): je System und Name
die Einträge mit Höchstzahl und Jahr, und nur Namen, zu denen es eine Zahl ab 2 gibt.

Was die Zahl meint: `MaxPlayers` ist die höchste Zahl ohne Art. Je nach Eintrag gilt sie an einem Gerät, über Kabel oder
online. Sie füllt deshalb nur Lücken (collection.merge_lb), bleibt violett und wird nie einer Art zugeordnet."""
import os
import re
import sys
import threading
import xml.etree.ElementTree as ET
import zipfile

from . import collection, gametdb, retro, store, titles

SEITE = "https://gamesdb.launchbox-app.com/Metadata.zip"
FILE = "launchbox.json"         # {v, at, n (gelesene Spiele), idx: {System: {Name: [[Spieler, Jahr, Kennung, Zweitname], …]}}}
TEIL = "launchbox.zip.teil"     # die hochgeladene Datei, nur solange sie gelesen wird
V = 1
MAX_ZIP, MAX_XML = 400 << 20, 2 << 30       # Dezember 2026 rund 110 und 520 MB
MAX_SPIELER = 999               # darüber ein Tippfehler oder ein MMO
TOL_PC, TOL = 1, 3              # Jahre Abstand: Konsolenfassungen erscheinen je Region versetzt
_PC = ("windows", "ms-dos")
_VR = re.compile(r"\b(?:oculus|meta) (?:quest|rift)|\bquest\b", re.I)
_state = {"running": False, "error": "", "started": ""}
_lock = threading.Lock()
_cache = {}


def system(platform):
    """System der Sammlung zu einer Plattform bei LaunchBox, "" wenn die Sammlung sie nicht kennt."""
    p = " ".join(str(platform or "").split())
    if p.casefold() in _PC:
        return "PC"
    if _VR.search(p):
        return "VR"
    if re.search(r"\b(?:32x|sega cd|64dd|satellaview|vmu)\b", p, re.I):
        return ""                       # Zusatzgeräte mit eigenen Fassungen
    for name, rx in (*retro._EXTRA, *collection._SYSTEMS):
        if rx.search(p):
            return name
    return ""


def _int(v):
    v = str(v or "").strip()
    return int(v) if v.isdigit() and len(v) < 6 else 0


def parse(f):
    """(Verzeichnis, Zahl der Spiele) aus der XML-Datei. Liest schrittweise; die Datei steht nie ganz im Speicher."""
    spiele, idx, n = {}, {}, 0
    root = None

    def add(sys_, name, e):
        k = titles.norm(name)
        if k:
            rows = idx.setdefault(sys_, {}).setdefault(k, [])
            if e not in rows:
                rows.append(e)

    for event, el in ET.iterparse(f, events=("start", "end")):
        if root is None:
            root = el
            continue
        if event != "end":
            continue
        if el.tag == "Game":
            n += 1
            s = system(el.findtext("Platform"))
            if s:
                year = (el.findtext("ReleaseDate") or "")[:4] or (el.findtext("ReleaseYear") or "")[:4]
                p = _int(el.findtext("MaxPlayers"))
                e = [p if p <= MAX_SPIELER else 0, _int(year), _int(el.findtext("DatabaseID"))]
                spiele[el.findtext("DatabaseID")] = (s, e)
                add(s, el.findtext("Name"), e + [0])
        elif el.tag == "GameAlternateName":
            s, e = spiele.get(el.findtext("DatabaseID")) or ("", None)
            if s:
                add(s, el.findtext("AlternateName"), e + [1])
        elif el.tag != "GameImage":
            continue                    # Feld innerhalb eines Eintrags: noch gebraucht
        root.clear()
    if not n:
        raise ValueError("keine Spiele in der Datei")
    return {s: {k: rows for k, rows in names.items() if any(r[0] > 1 for r in rows)} for s, names in idx.items()}, n


def lesen(pfad):
    """Die ZIP-Datei lesen und das Verzeichnis ablegen. ValueError mit einer Meldung für den Nutzer."""
    try:
        with zipfile.ZipFile(pfad) as z:
            info = next((i for i in z.infolist() if i.filename.rsplit("/", 1)[-1].lower() == "metadata.xml"), None)
            if info is None:
                raise ValueError("In der ZIP-Datei fehlt Metadata.xml. Gemeint ist die Datei Metadata.zip von LaunchBox")
            if info.file_size > MAX_XML:
                raise ValueError("Metadata.xml ist größer als erwartet, nicht gelesen")
            with z.open(info) as f:
                idx, n = parse(f)
    except (zipfile.BadZipFile, zipfile.LargeZipFile, NotImplementedError):
        raise ValueError("Das ist keine lesbare ZIP-Datei. Gemeint ist die Datei Metadata.zip von LaunchBox") from None
    except ET.ParseError:
        raise ValueError("Metadata.xml ist unvollständig oder hat einen anderen Aufbau") from None
    store.save_json(FILE, {"v": V, "at": titles.now_iso(), "n": n, "idx": idx})
    return n


def laden():
    """Das Verzeichnis, zwischengespeichert, bis sich die Datei ändert."""
    key = (store.DATA_DIR, store.stamp(FILE))
    if _cache.get("key") != key:
        d = store.load_json(FILE, {})
        _cache.update(key=key, d=d if d.get("v") == V and isinstance(d.get("idx"), dict) else {})
    return _cache["d"]


def _jahre(g, fremd):
    src = [g.get("released"), (g.get("wiki") or {}).get("year"), (g.get("lr") or {}).get("rel"), (g.get("tdb") or {}).get("date")]
    if not fremd:
        src += [(g.get("steam") or {}).get("year"), (g.get("igdb") or {}).get("year")]
    return {int(str(y)[:4]) for y in src if str(y or "")[:4].isdigit()}


def find(g, d, fremd=False):
    """{n, id, y} zu einem Spiel der Sammlung oder None: gleiches System, gleicher Name und kein widersprechendes Jahr.
    Der Hauptname geht vor den Zweitnamen; nennen mehrere passende Einträge verschiedene Zahlen, gilt keine.
    fremd: Die Steam-ID gehört vielleicht zu einem anderen Spiel, dann zählen Steam und IGDB nicht."""
    idx = (d or {}).get("idx") or {}
    s = g.get("system") or "PC"
    listen = [idx[x] for x in ({"PS3 / Vita": ("PS3", "PS Vita"), "PS": ()}.get(s, (s,))) if x in idx]
    if not listen:
        return None
    jahre, tol = _jahre(g, fremd), TOL_PC if s in ("PC", "VR") else TOL
    for name in gametdb._names({k: v for k, v in g.items() if k != "igdb"} if fremd else g):
        rows = [r for x in listen for r in x.get(name) or []]
        rows = [r for r in rows if not r[3]] or rows
        if jahre:
            # ein Eintrag ohne Jahr zählt nur, wenn keiner mit passendem Jahr da ist und es der einzige ist
            rows = [r for r in rows if r[1] and min(abs(r[1] - y) for y in jahre) <= tol] or (rows if len(rows) == 1 and not rows[0][1] else [])
        if rows:
            if len({r[0] for r in rows}) > 1:
                return None
            return {"n": rows[0][0], "y": rows[0][1], "id": rows[0][2]} if rows[0][0] else None
    return None


def stand():
    """Für die Karte „Einlesen“: wann gelesen, wie viele Spiele, läuft gerade, letzter Fehler."""
    d = laden()
    return dict({k: d[k] for k in ("at", "n") if k in d}, running=_state["running"], error=_state["error"], url=SEITE)


def annehmen(rfile, n):
    """Die hochgeladene Datei (n Bytes) stückweise in den Datenordner schreiben und im Hintergrund lesen. ValueError,
    wenn schon eine gelesen wird oder die Größe nicht passt."""
    if not 0 < n <= MAX_ZIP:
        raise ValueError(f"Die Datei ist leer oder größer als {MAX_ZIP >> 20} MB")
    with _lock:
        if _state["running"]:
            raise ValueError("Es wird schon eine LaunchBox-Datei gelesen")
        _state.update(running=True, error="", started=titles.now_iso())
    pfad = os.path.join(store.DATA_DIR, TEIL)
    try:
        with open(pfad, "wb") as f:
            offen = n
            while offen:
                b = rfile.read(min(offen, 1 << 20))
                if not b:
                    raise ValueError("Die Übertragung brach ab")
                f.write(b)
                offen -= len(b)
    except BaseException:
        _fertig(pfad, "")
        raise
    t = threading.Thread(target=_lauf, args=(pfad,), name="launchbox", daemon=True)
    t.start()
    return t


def aufraeumen():
    """Beim Start: Rest einer Datei, deren Lesen ein Neustart unterbrochen hat."""
    try:
        os.remove(os.path.join(store.DATA_DIR, TEIL))
    except OSError:
        pass


def _fertig(pfad, fehler):
    try:
        os.remove(pfad)
    except OSError:
        pass
    _state.update(running=False, error=fehler)


def _lauf(pfad):
    fehler = ""
    try:
        lesen(pfad)
    except ValueError as e:
        fehler = str(e)
    except Exception as e:
        fehler = f"Nicht gelesen ({type(e).__name__}), Einzelheiten im Protokoll des Containers"
        print("LaunchBox-Datei:", e, file=sys.stderr)
    finally:
        _fertig(pfad, fehler)
