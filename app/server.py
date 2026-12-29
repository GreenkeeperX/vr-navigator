"""Kleiner Webserver: liefert die Oberfläche und eine JSON-Schnittstelle."""
import copy
import datetime
import gzip
import hashlib
import ipaddress
import json
import os
import re
import sys
import threading
import time
import traceback
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import aufgaben, besitz, betrieb, bildspeicher, collection, eingaben, flat2vr, imports, launchbox, library, lists, melden, mitspieler, muster, pcwish, playnite, quellen, retro, sicherung, sources, store, sync, titles, verlauf, wheel, zugang

STATIC = os.path.join(os.path.dirname(__file__), "static")

# Namen, die nur im eigenen Netz aufgelöst werden (RFC 8375 und üblich): Eine fremde Domain kann
# nicht auf sie zeigen, deshalb gelten sie ohne Eintrag
LOCAL_SUFFIXES = (".home.arpa", ".local", ".lan", ".internal", ".localhost")


def host_allowed(host, extra=None):
    """Schutz gegen DNS-Rebinding: Eine fremde Webseite, deren Domain plötzlich auf den Server
    im Heimnetz zeigt, wäre für den Browser dieselbe Seite und könnte die Daten lesen.
    Angenommen werden nur IP-Adressen, localhost, Namen ohne Punkt, Namen im eigenen Netz
    (LOCAL_SUFFIXES) und, was in ALLOWED_HOSTS steht (mit Komma getrennt; „.beispiel.de“ gilt für
    alle Namen darunter)."""
    if not host:
        return True                    # ohne Host-Kopf: kein Browser
    name = host.strip().lower()
    if name.startswith("["):
        name = name[1:].split("]")[0]  # IPv6 mit Port
    elif name.count(":") == 1:
        name = name.split(":")[0]
    try:
        ipaddress.ip_address(name)
        return True
    except ValueError:
        pass
    name = name.rstrip(".")
    if "." not in name or name.endswith(LOCAL_SUFFIXES):
        return True
    extra = os.environ.get("ALLOWED_HOSTS", "") if extra is None else extra
    for e in (x.strip().lower().rstrip(".") for x in extra.split(",")):
        if e and (name == e or (e.startswith(".") and name.endswith(e))):
            return True
    return False


# Gast-Modus (app/zugang.py, 0.11.66): Was darf ein Gast? Jeder Weg unter /api/ steht in genau einer Klasse (Test
# TestGast). Was hier fehlt, ist für Gäste gesperrt; ohne Gast-Modus gilt keine dieser Listen.
# - frei: lesen, ohne etwas zu speichern (/api/details liest nur, die Schlüssel passen nicht in die Adresse),
# - admin: Einstellungen, Konten, eigene Entscheidungen, Importe, Abgleich, Sicherung, Protokolle.
zugang.einrichten("VR-Navigator", "vr_geraet")
GAST_FREI = frozenset("/api/" + w for w in "zugang state mates collection neuigkeiten status verlauf".split())
ADMIN_LESEN = frozenset("/api/" + w for w in "diag betrieb speicher export abgleich".split())
GAST_FREI_POST = frozenset("/api/" + w for w in "zugang details".split())
ADMIN_POST = frozenset("/api/" + w for w in (
    "import playnite/gone retro/gone retro/own retro/de retro/near steamcol f2vr/near vrlink pcwish/id leistung clip title "
    "mark wishes besitz title/new title/delete title/restore merge not_same settings sync diag restore launchbox melden/einstellen melden/test").split())


def gast_darf(schreiben, path):
    """Darf ein Gast diesen Weg? Außerhalb von /api/ liegen nur die Oberfläche, Bilder und das Lebenszeichen."""
    if schreiben:
        return path in GAST_FREI_POST
    return not path.startswith("/api/") or path in GAST_FREI


DIAG = {"id": 0, "running": False, "lines": None, "error": ""}
_diag_lock = threading.Lock()


def start_diag():
    """Verbindungstest im Hintergrund (0.8.0): er dauert bis zu einer Minute, länger als ein Proxy davor
    oft wartet (504). Die Oberfläche fragt den Stand mit GET /api/diag ab."""
    with _diag_lock:
        if DIAG["running"]:
            return False
        DIAG.update(id=DIAG["id"] + 1, running=True, lines=None, error="")

    def run():
        try:
            lines, error = sync.diagnose(), ""
        except Exception as e:
            traceback.print_exc()
            lines, error = None, f"{type(e).__name__}"
        with _diag_lock:
            DIAG.update(running=False, lines=lines, error=error)
    threading.Thread(target=run, daemon=True).start()
    return True


def diag_view():
    with _diag_lock:
        return dict(DIAG)


def settings_view():
    """Einstellungen für die Oberfläche: der Schlüssel selbst geht nie zurück an den Browser."""
    s = sync.load_settings()
    secret = {k: s.pop(k) for k in sync.SECRETS}
    key = secret["gg_key"]
    return dict(s, gg_key_end=key[-4:] if len(key) > 12 else "",
                **{flag: all(secret[k] for k in keys) for flag, keys in sync.SECRET_FLAGS.items()})


def import_collection(data, text, dry):
    """Der Playnite-Export füllt neben der Bibliothek (VR-Titel) auch die ganze Sammlung für
    Entdecken, je System. Die Zusammenfassung steht unter imports.collection in data.json."""
    stats = {}
    games = collection.parse(text, stats=stats)
    col = store.load_json(collection.FILE, collection.EMPTY)
    console, systems, ps = stats.get("console", 0), stats.get("systems", {}), stats.get("ps", 0)
    if not games:
        return {"n": 0, "new": 0, "console": console, "systems": systems, "kept": len(col.get("games") or {}), "ps": ps}
    # 0.11.53: Vergleich mit dem vorigen Export; nichts wird gelöscht (app/playnite.py)
    diff = playnite.compare(col, games, data)
    kept = sum(k not in games for k in col.get("games") or {}) - len(diff["moved"])
    out = {"n": len(games), "new": len(diff["new"]), "console": console, "systems": systems, "kept": kept, "ps": ps}
    if dry:
        return dict(out, diff=playnite.report(col, games, diff))
    rep = playnite.merge(col, games, data)
    eingaben.save(col, rep.pop("moved_keys"))       # vor der Sammlung: deren Haken setzt die Nutzerfelder von hier
    collection.sync_pcvr(col, data)          # 0.8.9: kennt Playnite einen VR-Titel jetzt, fällt sein Eintrag weg
    collection.sync_steam(col, data)         # 0.9.7: ebenso Spiele aus dem Steam-Konto
    collection.sync_gg(col, data)            # 0.9.9: und aus der gg.deals-Sammlung
    store.save_json(collection.FILE, col)
    data["imports"]["collection"] = {"at": col["at"], "n": len(col["games"]), "new": out["new"]}
    return dict(out, diff=rep)


def import_retro(data, text, dry, lists=()):
    """Retro-Liste in die Sammlung (collection.json). Die Vorschau nennt je System die Zahl,
    was neu ist, was in der Liste fehlt, und was übersprungen oder nicht erkannt wurde. lists (0.8.8): deine
    Ordner-Listen aus der Ordnerwahl als [(Pfad, Text)]."""
    games, st = retro.parse(text)
    if not games:
        raise ValueError("In der Liste ist kein Spiel zu erkennen. Erwartet sind Dateinamen mit Ordnern, etwa "
                         "„SNES/Pixel Kart (Europe).sfc“, oder eine CSV mit den Spalten System und Titel.")
    col = store.load_json(collection.FILE, collection.EMPTY)
    old = col.get("games") or {}
    own = retro.apply_folder_lists(games, lists) if lists else None
    new, gone = retro.apply(col, games, dry=dry, own_systems=own["systems"] if own else ())
    if not dry:
        store.save_json(collection.FILE, col)
        data["imports"]["retro"] = {"at": col["at"], "n": len(games), "new": new, "files": st["files"], "gone": len(gone)}
    rows = sorted(games.items(), key=lambda kv: (collection.system_order(kv[1]["system"]), titles.norm(kv[1]["name"])))
    return {"kind": "retro", "what": imports.KINDS["retro"], "n": len(games), "new": new, "files": st["files"],
            "systems": dict(sorted(st["systems"].items(), key=lambda kv: collection.system_order(kv[0]))),
            "skipped": {"save": st["save"], "extra": st["extra"], "archive": st["archive"]},
            "unknown_n": st["unknown"], "unknown": retro.unknown_lines(text) if st["unknown"] else [],
            "gone": gone[:200], "gone_n": len(gone),
            "own": dict(own, extra=own["extra"][:100], missing=own["missing"][:100], extra_n=len(own["extra"]),
                        missing_n=len(own["missing"])) if own else None,
            "size": sum(g.get("size") or 0 for g in games.values()),
            "entries": [{"name": g["name"], "system": g["system"], "known": k in old, "langs": g["langs"],
                         "lang_guess": g["lang_guess"], "files": g["files"]} for k, g in rows[:300]]}


def _lists(body):
    """Ordner-Listen aus dem Import: höchstens 60, je 5 MB, nur Dateien „…_ordner.csv“."""
    out = []
    for x in (body.get("lists") or [])[:60] if isinstance(body.get("lists"), list) else []:
        if isinstance(x, dict) and retro.is_folder_list(x.get("path")):
            out.append((str(x["path"])[:500], str(x.get("text") or "")[:5_000_000]))
    return out


# Antworten aus großen Dateien bleiben zwischengespeichert, bis sich eine der Dateien ändert (0.8.14):
# collection.json allein zu lesen dauert auf einem kleinen Server schon eine Weile
_memo = {}
_memo_lock = threading.Lock()
_memo_busy = {}          # je Schlüssel ein Riegel (0.10.15): wer gleichzeitig fragt, wartet auf dieselbe Rechnung
_memo_at = {}            # 0.11.31: wann der Wert gerechnet wurde (time.monotonic)
_reading = threading.local()
# 0.11.31: Während eines Abgleichs schreibt der Abgleich laufend data.json und collection.json. Jeder Abruf rechnete dann
# Sammlung und Zustand ganz neu (auf dem kleinen Server viele Sekunden), und bis er fertig war, hatte sich schon wieder
# eine Datei geändert: die Sammlung lud nicht mehr. Jetzt bekommt ein Abruf zum Lesen während des Abgleichs den letzten
# Stand, solange er jünger ist als SYNC_STALE_S; _warm rechnet ihn im Hintergrund nach. Eigene Änderungen (POST)
# rechnen weiter frisch.
SYNC_STALE_S = 120


class reading:
    """Mit „with reading():“ darf memo während eines Abgleichs den letzten Stand liefern (nur für Abrufe zum Lesen)."""
    def __enter__(self):
        self.prev = getattr(_reading, "on", False)
        _reading.on = True

    def __exit__(self, *exc):
        _reading.on = self.prev


_last_write = [0.0]


def _wrote():
    _last_write[0] = time.monotonic()


def _stale_ok(key):
    """Ein vorhandener, nicht zu alter Wert darf gelten: nur beim Lesen, während eines Abgleichs und wenn er nach deiner
    letzten eigenen Änderung gerechnet wurde."""
    if not getattr(_reading, "on", False) or not sync.status_running():
        return None
    with _memo_lock:
        hit, at = _memo.get(key), _memo_at.get(key)
    if hit and at is not None and at > _last_write[0] and time.monotonic() - at < SYNC_STALE_S:
        return hit
    return None


def memo(key, files, make, extra=None):
    """extra: was außer den Dateien zählt (etwa die Uhrzeit, gerundet)."""
    hit = _stale_ok(key)
    if hit:
        return hit[1]
    with _memo_lock:
        busy = _memo_busy.setdefault(key, threading.Lock())
    with busy:
        st = (store.DATA_DIR, store.stamp(*files), extra)
        with _memo_lock:
            hit = _memo.get(key)
        if hit and hit[0] == st:
            return hit[1]
        val = make()
        with _memo_lock:
            _memo[key] = (st, val)
            _memo_at[key] = time.monotonic()
        return val


def _retro_lists():
    col = store.load_json(collection.FILE, collection.EMPTY)
    return retro.near_list(col), retro.own_list(col), retro.de_list(col)


def price_stats(data=None, pw=None, hist=None):
    """Preismuster aus dem eigenen Verlauf (0.10.0), zwischengespeichert bis sich eine der Dateien oder der Tag ändert."""
    def make():
        return muster.stats(data if data is not None else store.load_data(),
                            (pw if pw is not None else store.load_json(pcwish.FILE, pcwish.EMPTY)).get("items") or {},
                            hist if hist is not None else store.load_json("history.json", {}))
    return memo("muster:" + datetime.date.today().isoformat(), ("data.json", pcwish.FILE, "history.json"), make)


# Was der Zustand liest (0.10.15): ändert sich keine dieser Dateien, kommt er aus dem Zwischenspeicher
STATE_FILES = ("data.json", collection.FILE, eingaben.FILE, pcwish.FILE, "history.json", "settings.json", wheel.LIST_FILE, flat2vr.PORTS_FILE, flat2vr.UEVR_FILE,
               flat2vr.VRML_FILE, mitspieler.FILE, launchbox.FILE)


def _playnite(col, data):
    return {"at": (col.get("playnite") or {}).get("at") or "", "gone": playnite.gone_list(col, data), "checks": playnite.checks(col, data)}


def _state_core():
    data = store.load_data()
    near, own, de = memo("retro", (collection.FILE, eingaben.FILE), _retro_lists)
    f2near = memo("f2vr_near", (collection.FILE, eingaben.FILE, flat2vr.PORTS_FILE, flat2vr.UEVR_FILE, flat2vr.VRML_FILE),
                  lambda: collection.f2vr_near(store.load_json(collection.FILE, collection.EMPTY)))
    # 0.11.52: vermutete Steam-IDs der Sammlung, die nichts belegt
    steamcol = memo("steamcol", (collection.FILE, eingaben.FILE, "data.json"),
                    lambda: collection.steam_todo(store.load_json(collection.FILE, collection.EMPTY), data))
    # 0.11.53: was im letzten Playnite-Export fehlte, und der Prüfbericht je Launcher
    pn = memo("playnite", (collection.FILE, "data.json"), lambda: _playnite(store.load_json(collection.FILE, collection.EMPTY), data))
    games = collection_view().get("games") or []
    wid = {g["key"] for g in games if g.get("pl_doubt")}          # 0.11.99: Widersprüche bei der Spielerzahl zählen getrennt
    hist, pw = store.load_json("history.json", {}), store.load_json(pcwish.FILE, pcwish.EMPTY)
    view, pcv = library.view(data, hist=hist, settings=sync.load_settings()), pcwish.view(data)
    st = price_stats(data, pw, hist)
    muster.annotate(view, pcv, data, pw.get("items") or {}, st, hist)
    return dict(view, muster=st, own_check=besitz.check(data), mates_n=pcwish.mates_n(games),
                marks=data["marks"], version=sources.VERSION, pcwish=pcv,
                pcwish_ids=pcwish.id_todo(pw),
                retro_near=near, retro_own=own, retro_de=de, f2vr_near=f2near, mp_label=collection.MP_LABEL, opinion_task=imports.opinion_task(data), opinion_batch=imports.OPINION_BATCH,
                todo_tasks=aufgaben.tasks(data, near, own, pcwish.id_todo(pw), games=games, f2near=f2near, steamcol=steamcol),
                todo_batch=aufgaben.BATCH, todo_batches=aufgaben.BATCHES, steamcol=steamcol, playnite=pn,
                # 0.10.26: Recherche zur Sammlung: Lenkrad (die Spiele) und VR-Mods (nur die Zahl, es sind Tausende)
                research={"wheel": [{"key": x["id"], "name": x["name"], "tags": x["schlagwoerter"]} for x in aufgaben.items("wheel", data, games=games)],
                          "vrmod_n": len(aufgaben.items("vrmod", data, games=games)), "vrmod_batch": aufgaben.BATCHES["vrmod"],
                          # 0.11.5: UEVR-Profile ohne (aktuelle) Recherche zur Qualität
                          "uevr": [{"key": x["id"], "name": x["name"], "n": x["profile"], "again": bool(x.get("bisher"))}
                                   for x in aufgaben.items("uevr", data, games=games)],
                          # 0.11.91: Widersprüche bei der Spielerzahl
                          "players": [{"key": x["id"], "name": x["name"], "sys": x["system"], "was": x["bekannt"], "again": bool(x.get("bisher")), "doubt": x["id"] in wid}
                                      for x in aufgaben.items("players", data, games=games)]})


def mates_body():
    """Zeilen für „Jetzt“, Reiter Mitspieler, als fertige Antwort: roh, gepackt und ihr ETag. Mit denselben Angaben wie die
    PC-Wünsche („üblich“, Steam-Angebote). Ab 0.11.86 ein eigener Abruf erst beim Öffnen des Reiters, vorher machten sie den
    Zustand bei jedem Laden der Seite mehrfach so groß; der Zustand nennt nur noch die Anzahl (mates_n)."""
    def make():
        data, hist, pw = store.load_data(), store.load_json("history.json", {}), store.load_json(pcwish.FILE, pcwish.EMPTY)
        mp = store.load_json(mitspieler.FILE, mitspieler.EMPTY)
        rows = pcwish.mates(collection_view().get("games") or [], mp)
        muster.annotate({}, {"rows": rows}, data, {r["key"]: dict(mp["items"][r["mpk"]], steam={"date": r.get("sdate")}) for r in rows},
                        price_stats(data, pw, hist), hist)
        raw = json.dumps({"rows": rows}, ensure_ascii=False).encode("utf-8")
        return raw, gzip.compress(raw, compresslevel=5), etag_of(raw)
    return memo("mates", STATE_FILES, make, extra=datetime.date.today().isoformat())


def answer(body, **more):
    """Antwort auf eine Entscheidung (0.11.55): mit lite=true nur das Ergebnis, damit eine Liste unter „Zu erledigen“ zügig
    abgearbeitet ist; den ganzen Zustand holt die Oberfläche danach einmal. Sonst wie bisher mit dem Zustand."""
    return dict(more) if body.get("lite") is True else dict(state(), **more)


def state():
    """Zustand für die Oberfläche. Der große Teil bleibt zwischengespeichert, bis sich eine Datei ändert, höchstens
    zehn Minuten (Preise gelten nach 48 Stunden als veraltet, Meta-Angebote enden); Abgleich und Einstellungen frisch."""
    core = memo("state", STATE_FILES, _state_core, extra=datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%d%H%M")[:-1])
    return dict(core, sync=sync.status(), settings=settings_view())


# Was in der Antwort an einen Gast leer bleibt: „Zu erledigen“ mit Aufträgen und Recherchen, Prüfbericht und Importe
GAST_LEER = {"suggestions": [], "todo": [], "lists": [], "lists_stale": [], "own_check": {"doubt": []}, "pcwish_ids": [],
             "retro_near": [], "retro_own": [], "retro_de": [], "f2vr_near": [], "steamcol": [], "playnite": None,
             "opinion_task": "", "opinion_batch": 0, "todo_tasks": {}, "todo_batch": 0, "todo_batches": {}, "research": {}}
GAST_OHNE = ("origin", "wish_missing", "add_links")      # Felder je Titel: Herkunft und Hinweise auf deine Laden-Listen
GAST_EINSTELLUNGEN = ("auto", "hours", "steam_wish")
GAST_STATUS = ("started", "finished", "running", "step", "done", "total", "parts")


def status_for(w):
    """Stand des Abgleichs. Ein Gast bekommt Zeiten und Fortschritt, je Quelle nur, wann sie zuletzt gelesen wurde."""
    st = sync.status()
    if w.admin:
        return st
    return dict({k: st[k] for k in GAST_STATUS if k in st},
                sources={k: {"ok": True, "ok_at": x["ok_at"]} for k, x in (st.get("sources") or {}).items() if x.get("ok_at")})


def state_for(w):
    """Der Zustand für den Browser, der fragt (GET /api/state): mit dem Stand des Gast-Modus. Ein Gast sieht Wunschlisten,
    Preise und Sammlung, aber keine Konten und Schlüssel, keine Herkunft (Kaufdatum, Bestellung), kein „Zu erledigen“."""
    st = dict(state(), zugang=zugang.kurz(w))
    if w.admin:
        return st
    st.update(GAST_LEER, sync=status_for(w), settings={k: st["settings"].get(k) for k in GAST_EINSTELLUNGEN},
              imports={k: {f: x[f] for f in ("at", "n") if f in x} for k, x in st["imports"].items() if k in ("collection", "retro")})
    for k in ("now", "now_far", "library", "wishlist"):
        st[k] = [{f: v for f, v in r.items() if f not in GAST_OHNE} for r in st[k]]
    return st


# Was die Sammlung liest; ab 0.11.0 mit den Nutzereingaben (eine Entscheidung ändert nur eingaben.json)
COL_FILES = (collection.FILE, eingaben.FILE, "data.json", wheel.LIST_FILE, flat2vr.PORTS_FILE, flat2vr.UEVR_FILE, flat2vr.VRML_FILE,
             mitspieler.FILE, launchbox.FILE)       # 0.11.83: Preise für Mitspieler; 0.11.99: Höchstzahl der Spieler laut LaunchBox


def collection_view():
    """Die Sammlung wie in der Oberfläche, zwischengespeichert, bis sich eine der Dateien ändert."""
    return memo("colview", COL_FILES,
                lambda: collection.view(store.load_json(collection.FILE, collection.EMPTY), store.load_data()))


# Nur in den Einzelheiten gebraucht (0.11.1): fehlt in /api/collection, kommt beim Aufklappen über /api/details.
# Die Beschreibung ist rund ein Drittel der Antwort; hd sagt der Oberfläche, dass es eine gibt
PALT = 3                # Ersatzbilder je Zeile der Liste (0.11.42)
MPP_OHNE = ("retail_low", "keyshops_low")
DETAIL_FIELDS = ("desc", "shots", "pics")       # shots ab 0.11.14: weitere Spielszenen; pics ab 0.11.17: Bilder ohne Steam


def pl_doubt(v):
    """Spiele mit Widerspruch bei der Spielerzahl (0.11.89) für die Statuskarte."""
    return [r["name"] for r in v.get("games") or [] if r.get("pl_doubt")]


def betrieb_view(geraet=""):
    """Statuskarte mit dem, was sie aus der Sammlung zeigt: Widersprüche und ab 0.11.90 die Quellen im Vergleich."""
    cv = collection_view()
    vgl = memo("quellen", (collection.FILE, "data.json", launchbox.FILE),
               lambda: quellen.vergleich(store.load_json(collection.FILE, collection.EMPTY).get("games") or {}, store.load_data(), launchbox.laden()))
    return dict(betrieb.view(cv.get("n") or 0, pl_doubt=pl_doubt(cv)), quellen=vgl, melden=melden.zeigen(geraet), launchbox=launchbox.stand(),
                ohne_zahl=quellen.ohne_zahl(cv.get("games") or []), luecken=quellen.luecken(cv.get("games") or []),
                funde=quellen.funde(cv.get("games") or [], store.load_json(quellen.TIPPS, {})))


def slim(r):
    """Zeile der Sammlung ohne die Felder der Einzelheiten."""
    out = {k: v for k, v in r.items() if k not in DETAIL_FIELDS}
    if r.get("desc") or r.get("shots") or r.get("pics"):
        out["hd"] = 1
    # 0.11.42: die nächsten Bilder ohne Steam als Ersatz, falls das erste nicht lädt (etwa ein Name, den libretro
    # nicht kennt); sonst zeigten Liste und Kacheln das Plattform-Zeichen, obwohl die Einzelheiten ein Bild haben
    pics = r.get("pics")
    if isinstance(pics, list) and len(pics) > 1:
        out["palt"] = [{k: p[k] for k in ("t", "fb", "q", "k") if p.get(k)} for p in pics[1:PALT + 1] if isinstance(p, dict)]
    # 0.11.86: vom Preis für Mitspieler nur, was die Oberfläche zeigt (key fehlt, wenn er der des Spiels ist)
    if r.get("mpp"):
        out["mpp"] = {k: v for k, v in r["mpp"].items() if v is not None and k not in MPP_OHNE and not (k == "key" and v == r.get("key"))}
    return out


def slim_view(v):
    miss = bildspeicher.fehlend()       # 0.11.32: Bilder, die bei der Quelle fehlen, gar nicht erst zeigen
    return dict(v, games=[slim(bildspeicher.ohne_fehlende(r, miss)) for r in v["games"]], detail=list(DETAIL_FIELDS))


def etag_of(raw):
    return '"' + hashlib.sha1(raw).hexdigest()[:20] + '"'


def collection_body():
    """Die Sammlung als fertige Antwort: roh, gepackt und ihr ETag (0.11.1)."""
    def make():
        raw = json.dumps(slim_view(collection_view()), ensure_ascii=False).encode("utf-8")
        return raw, gzip.compress(raw, compresslevel=5), etag_of(raw)
    return memo("collection", COL_FILES + (bildspeicher.FILE,), make)


def details(keys):
    """Felder der Einzelheiten je Spiel (0.11.1) aus der zwischengespeicherten Sammlung: {Schlüssel: {Feld: Wert}}."""
    want = {str(k) for k in keys[:5000] if isinstance(k, str)}
    miss = bildspeicher.fehlend()
    return {r["key"]: {f: r.get(f) or "" for f in DETAIL_FIELDS if f == "desc" or r.get(f)}
            for r in (bildspeicher.ohne_fehlende(x, miss) for x in collection_view().get("games") or [] if x["key"] in want)}


def colview_patch(rows, before):
    """Nach einer Entscheidung (unter store.lock): die zwischengespeicherte Sammlung bekommt nur die neuen Zeilen der
    betroffenen Spiele, statt alles neu zu rechnen (0.11.1). before ist der Stand der Dateien beim Lesen der Sammlung;
    passt der Zwischenspeicher nicht genau dazu (oder rechnet gerade jemand), bleibt er, wie er ist, und wird beim
    nächsten Abruf ganz neu gerechnet."""
    with _memo_lock:
        busy = _memo_busy.get("colview")
    if busy is None or not busy.acquire(blocking=False):
        return False
    try:
        with _memo_lock:
            hit = _memo.get("colview")
        if not hit or hit[0] != (store.DATA_DIR, before, None):
            return False
        # vr_of (0.11.25) rechnet nur view über alle Zeilen; die neue Zeile behält ihn
        games = [dict(rows[r["key"]], **({"vr_of": r["vr_of"]} if r.get("vr_of") else {})) if r["key"] in rows else r
                 for r in hit[1]["games"]]
        nv = dict(hit[1], games=games, genres=sorted({x for r in games for x in r["genres"]}))
        with _memo_lock:
            _memo["colview"] = ((store.DATA_DIR, store.stamp(*COL_FILES), None), nv)
            _memo_at["colview"] = time.monotonic()
        return True
    finally:
        busy.release()


def decided(col, keys, before):
    """Zeilen der Spiele nach einer Entscheidung (ohne Einzelheiten) für die Antwort; der Zwischenspeicher bekommt sie
    auch. Die Oberfläche tauscht nur diese Zeilen aus, statt die ganze Sammlung neu zu laden (0.11.1)."""
    # 0.11.29: Verbindungen VR-Titel und Spiel aus der zwischengespeicherten Ansicht, wenn sie zu den Dateien passt;
    # keine dieser Entscheidungen ändert sie (Trennen läuft über /api/vrlink und lädt die Sammlung neu)
    with _memo_lock:
        hit = _memo.get("colview")
    links = hit[1].get("vr_link") or {} if hit and hit[0] == (store.DATA_DIR, before, None) else None
    rows = collection.rows(col, store.load_data(), keys, links=links)
    if any(collection.groupable(r) for r in rows.values()):
        # ab 0.10.29 fasst view gleichnamige PC-Spiele zusammen (group_pc): solche Zeilen nicht einzeln tauschen. Ohne
        # Patch passt der Zwischenspeicher nicht mehr zu den Dateien und wird beim nächsten Abruf neu gerechnet; None
        # sagt der Oberfläche, die ganze Sammlung neu zu laden. Die Entscheidungen hier betreffen nur Retro-Spiele
        return None
    colview_patch(rows, before)
    return {k: slim(r) for k, r in rows.items()}


# Mein Stand (0.6.0, wie im eShopKompass): je Spiel der Sammlung von Hand Backlog, angefangen oder
# durchgespielt, Favorit oder ab 0.10.2 ignorieren. Steht in data.json und damit in der Sicherung
MARK_ST = ("backlog", "started", "done")


def set_mark(data, body):
    key = _text(body.get("key"), 300)
    k, v = body.get("k"), body.get("v")
    if not key or k not in ("s", "fav", "ign"):
        raise ValueError("Mein Stand: Spiel und Art fehlen")
    if k == "s" and v not in (None, "", *MARK_ST):
        raise ValueError("Mein Stand: unbekannter Stand")
    m = dict(data["marks"].get(key) or {})
    if k == "s":
        m.pop("s", None)
        if v:
            m["s"] = v
    else:
        # Favorit und ignorieren (0.10.2, nie wieder vorschlagen) schließen sich aus
        m.pop(k, None)
        if v:
            m.pop("ign" if k == "fav" else "fav", None)
            m[k] = True
    if m:
        data["marks"][key] = m
    else:
        data["marks"].pop(key, None)
    return data["marks"]


def _text(v, limit):
    return str(v if v is not None else "").strip()[:limit]


def edit_title(body):
    """Felder eines Titels von Hand ändern. Nur, was in der Anfrage steht, ändert sich."""
    with store.lock:
        data = store.load_data()
        key = str(body.get("key") or "")
        if key not in data["titles"]:
            raise ValueError("Titel nicht gefunden")
        t = data["titles"][key]
        if "name" in body:
            name = _text(body["name"], 200)
            if not name:
                raise ValueError("Der Name darf nicht leer sein")
            old, t["name"] = t["name"], name
            titles.add_alias(t, old)
        if "note" in body:
            t["note"] = _text(body["note"], 2000)
        if "wish" in body and bool(body["wish"]) != bool(t.get("wish")):
            titles.wish_by_hand(t, bool(body["wish"]))
        if isinstance(body.get("contains"), list):
            titles.set_bundle(data, key, body["contains"])
        if "crossbuy" in body:
            # Eigene Angabe (ja, nein) oder „automatisch“ (None): dann gelten VRDB und Tabelle;
            # ein Tabellenwert bleibt dabei stehen
            cb = body["crossbuy"] if body["crossbuy"] in (True, False) else None
            if cb is not None:
                t["crossbuy"], t["crossbuy_src"] = cb, "Hand"
            elif library.crossbuy_origin(t) == "Hand":
                t["crossbuy"] = None
                t.pop("crossbuy_src", None)
        for side in ("meta", "pc"):
            f = "owned_" + side
            if f in body:
                if body[f]:
                    besitz.confirm(t, side)
                    t["owned"].setdefault(side, {"src": "hand", "at": titles.now_iso(),
                                                 **({"label": "PC"} if side == "pc" else {})})
                else:
                    t["owned"].pop(side, None)
        mid = _text(body.get("meta_id"), 500) if body.get("meta_id") is not None else None
        if mid and not mid.isdigit():
            # Ein Link statt der Zahl: Meta-ID daraus, QuestStoreDB- und VRDB-Links bleiben stehen
            link, mid = mid, titles.meta_id_from(mid)
            if not mid:
                raise ValueError("In diesem Link steht keine Meta-ID")
            if titles.link_kind(link) in ("vrdb", "qsdb"):
                t.setdefault("links", {})[titles.link_kind(link)] = link
            body = dict(body, meta_id=mid)
        if body.get("meta_id") is not None or body.get("steam_appid") is not None:
            # Neue Kennung von Hand: beim nächsten Abgleich wieder suchen
            t.pop("meta_miss", None)
            t.pop("steam_miss", None)
        key = titles.set_ids(data, key, body.get("meta_id"), body.get("steam_appid"))
        t = data["titles"][key]
        if body.get("steam_appid") is not None:
            # 0.10.23: von Hand gesetzt, accounts.unlink_flat lässt sie stehen
            if t.get("steam_appid"):
                t["steam_hand"] = True
            else:
                t.pop("steam_hand", None)
        if isinstance(body.get("steam_none"), bool):
            titles.no_steam(t, body["steam_none"], "von Hand")        # 0.11.55: „keine“ unter „Steam-Fassung finden“
        if isinstance(body.get("meta_none"), bool):
            titles.no_meta(t, body["meta_none"], "von Hand")          # 0.11.58: „keine“ unter „Ohne Meta-ID“
        if body.get("steam_sure") is True and t.get("steam_appid"):
            # „passt“ unter „Zu erledigen“: die Steam-ID gilt als geprüft
            t["steam_sure"] = True
            t["steam_hand"] = True
            t.pop("steam_doubt", None)
        store.save_data(data)
    return answer(body)


def new_title(body):
    with store.lock:
        data = store.load_data()
        name = _text(body.get("name"), 200)
        if not name:
            raise ValueError("Bitte einen Namen eintragen")
        link = _text(body.get("link"), 500)
        k, _ = titles.upsert(data, name, titles.meta_id_from(link), titles.steam_id_from(link))
        t = data["titles"][k]
        titles.note_origin(t, "hand")
        titles.undrop(data, t)
        kind = titles.link_kind(link)
        if kind in ("vrdb", "qsdb"):
            t["links"][kind] = link
        if titles.steam_id_from(link):
            t["steam_sure"] = t["steam_hand"] = True
        if body.get("wish", True) and not t.get("owned"):
            titles.wish_by_hand(t, True)
        store.save_data(data)
    return state()


def _is_todo(text):
    try:
        return imports.detect(text) == "todo"
    except ValueError:
        return False


def import_todo(text, dry):
    """Antwort auf einen Auftrag aus „Zu erledigen“ (0.10.24): erst Vorschau, dann übernehmen. Die Retro-Listen und die
    PC-Wunschliste liegen in eigenen Dateien; sie ändert act mit denselben Schritten wie die Knöpfe."""
    # Die Vorschau ändert nichts (0.11.56): sie wartet nicht auf einen Abgleich und nimmt die schon gerechnete Sammlung
    with store.lock if not dry else _NO_LOCK:
        data = store.load_data()
        col = store.load_json(collection.FILE, collection.EMPTY)
        pw = store.load_json(pcwish.FILE, pcwish.EMPTY)
        changed, user = set(), []           # user (0.11.0): Spiele mit geänderten Nutzereingaben
        cache = {}

        def act(kind, key, val):
            if kind == "pcid":
                pcwish.settle_id(pw, key, val)
                changed.add("pw")
            elif kind == "near":
                g = (col.get("games") or {}).get(key) or {}
                sy = g.get("system") or ""
                if sy not in cache:
                    cache[sy] = (store.load_json(retro.CACHE, {}).get(sy) or {}).get("idx")
                retro.settle_near(col, key, bool(val), cache[sy])
                user.append(key)
                changed.add("col")          # die Fassung (de) ist gleich neu gerechnet
            elif kind == "own":
                retro.settle_own(col, key, take=bool(val))
                user.append(key)
            elif kind == "steamcol":
                collection.settle_steam(col, key, bool(val))
                user.append(key)
            elif kind == "f2vr":
                nid, first = key.split("|", 1)
                keys = next((x["keys"] for x in f2near if x["id"] == nid and x["keys"][0] == first), [])
                user.extend(collection.settle_f2vr(col, keys, nid, bool(val)))
            elif kind in ("wheel", "vrmod", "uevr", "players") and key in (col.get("games") or {}):
                col["games"][key]["r_" + kind] = val
                user.append(key)
        games = collection_view()["games"] if dry else collection.view(col, data)["games"]
        f2near = collection.f2vr_near(col)
        res = aufgaben.apply(text, data, retro.near_list(col), retro.own_list(col), pcwish.id_todo(pw), dry=dry, act=act, games=games,
                             f2near=f2near, steamcol=collection.steam_todo(col, data))
        if not dry:
            flat = collection.drop_flat(col, data) if res["todo"] in ("steam", "meta") else []
            if flat:
                res["note"] = f"Kein VR-Spiel, nur noch in der PC-Sammlung ({len(flat)}): " + ", ".join(flat[:20])
            store.save_data(data)
            if res["tipps"]:
                store.save_json(quellen.TIPPS, {**store.load_json(quellen.TIPPS, {}), **{h: dict(t, at=titles.now_iso()) for h, t in res["tipps"].items()}})
            if user:
                eingaben.save(col, user)    # erst die kleine Datei: der Haken beim Speichern der Sammlung liest sie
            if "col" in changed:
                store.save_json(collection.FILE, col)
            if "pw" in changed:
                store.save_json(pcwish.FILE, pw)
    return dict(res, kind="todo", state=None if dry else state())


def restore_titles(recs):
    """Rückgängig für Löschen und Zusammenführen: legt die alten Einträge unter ihrem Schlüssel
    wieder ab. Nur Einträge mit Namen, höchstens zwei auf einmal."""
    if not isinstance(recs, dict) or not 0 < len(recs) <= 2 or \
            not all(isinstance(t, dict) and _text(t.get("name"), 200) for t in recs.values()):
        raise ValueError("Nichts zum Zurücknehmen")
    with store.lock:
        data = store.load_data()
        for k, t in recs.items():
            data["titles"][str(k)[:200]] = t
            titles.undrop(data, t)
        store.save_data(data)
    return state()


_static = {}
_static_lock = threading.Lock()


def static_file(rel):
    """Eine Datei der Oberfläche: (roh, gepackt, Kennung). Einmal gelesen und gepackt, solange sie sich nicht ändert (0.11.86,
    wie im Pokédex). Die Kennung ist die Prüfsumme des Inhalts."""
    path = os.path.join(STATIC, rel)
    stt = os.stat(path)
    key = (stt.st_mtime_ns, stt.st_size)
    hit = _static.get(rel)
    if hit and hit[0] == key:
        return hit[1]
    with _static_lock:
        with open(path, "rb") as f:
            raw = f.read()
        got = raw, gzip.compress(raw, compresslevel=9), hashlib.sha256(raw).hexdigest()[:12]
        _static[rel] = (key, got)
        return got


def index_html():
    """index.html mit einer Kennung an Stilen und Skripten (0.11.1), damit der Browser sie lange behalten darf. Ab 0.11.86 ist
    das die Prüfsumme des Inhalts statt der Version: Nach einem Update lädt der Browser nur die geänderten Dateien neu."""
    page = static_file("index.html")[0].decode("utf-8")
    page = re.sub(r'src="(js/[a-z-]+\.js)"', lambda m: f'src="{m.group(1)}?v={static_file(m.group(1))[2]}"', page)
    return page.replace('href="style.css"', f'href="style.css?v={static_file("style.css")[2]}"').encode("utf-8")


PACKEN_AB = 1_400                   # Bytes: darunter passt die Antwort in ein Paket, Packen spart dann nichts


class Handler(BaseHTTPRequestHandler):
    server_version = "vr-navigator"
    # 0.11.1: HTTP/1.1, sonst fragt Chromium mit dem ETag nicht nach (If-None-Match) und lädt jedes Mal alles. Jede
    # Antwort hat eine Länge; eine Verbindung ohne Anfrage schließt nach timeout Sekunden
    protocol_version = "HTTP/1.1"
    timeout = 60
    # 0.11.87 wie im Pokédex: Kopfzeilen und Inhalt gehen als zwei Pakete hinaus. Ohne TCP_NODELAY hielt der Kern das zweite zurück,
    # bis der Browser das erste bestätigt hatte: jede Antwort mit Inhalt kam rund 40 ms später an, über eine langsame Leitung mehr
    disable_nagle_algorithm = True
    _cookie = None                   # Set-Cookie für die laufende Antwort (Gast-Modus)

    def log_message(self, fmt, *args):
        pass

    def _send(self, code, body, ctype="application/json; charset=utf-8", extra=None, cache="no-store", etag=None):
        """etag (0.11.1): mit If-None-Match gleich kommt 304 ohne Inhalt; der Browser fragt jedes Mal nach (no-cache),
        lädt aber nur, was sich geändert hat."""
        if etag:
            cache = "no-cache"
            if code == 200 and etag in [x.strip() for x in (self.headers.get("If-None-Match") or "").split(",")]:
                self.send_response(304)
                self.send_header("ETag", etag)
                self.send_header("Cache-Control", cache)
                if self._cookie:
                    self.send_header("Set-Cookie", self._cookie)
                self.end_headers()
                return
            extra = dict(extra or {}, ETag=etag)
        if self.command == "POST" and not getattr(self, "_consumed", False):
            # Inhalt der Anfrage nicht gelesen (zu groß, falscher Typ, fremde Adresse): die Verbindung endet hier,
            # sonst läse der Server den Rest als nächste Anfrage
            self.close_connection = True
            extra = dict(extra or {}, Connection="close")
        zipped = None
        if isinstance(body, tuple):         # schon fertig: (roh, gepackt), siehe collection_body
            body, zipped = body
        elif not isinstance(body, bytes):
            body = json.dumps(body, ensure_ascii=False).encode("utf-8")
        # 0.11.87: schon ab einem Paket statt ab 20 KB; Bilder sind bereits gepackt
        packed = len(body) > PACKEN_AB and not ctype.startswith("image/") and "gzip" in (self.headers.get("Accept-Encoding") or "")
        if packed:
            body = zipped or gzip.compress(body, compresslevel=5)
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        if packed:
            self.send_header("Content-Encoding", "gzip")
            self.send_header("Vary", "Accept-Encoding")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", cache)
        # Nicht in fremde Seiten einbetten, Typen nicht raten, keine Adresse an verlinkte Seiten
        self.send_header("X-Frame-Options", "SAMEORIGIN")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        if self._cookie:
            self.send_header("Set-Cookie", self._cookie)
        self.end_headers()
        self.wfile.write(body)

    def _wer(self, path):
        """Wer fragt (zugang.wer)? None: als Gast abgelehnt, die Antwort 403 ist schon hinaus. Bilder, die Dateien der
        Oberfläche und die Versionshinweise stehen jedem offen, dafür liest der Server nichts nach."""
        if not path.startswith("/api/") or path == "/api/neuigkeiten":
            return zugang.Wer(False, False, "", None)
        w = zugang.wer(self.headers.get("Cookie"))
        self._cookie = w.kopf
        schreiben = self.command == "POST"
        if w.admin or gast_darf(schreiben, path):
            return w
        n = int(self.headers.get("Content-Length") or 0)
        if schreiben and 0 <= n <= 1_000_000:
            self.rfile.read(n)           # sonst bräche die Verbindung ab, bevor der Browser die Antwort liest
            self._consumed = True
        self._send(403, {"error": "Das geht nur an einem freigeschalteten Gerät.", "gast": "admin"})
        return None

    def _body(self, limit=1_000_000):
        # Nur JSON annehmen: Ein einfaches Formular einer fremden Seite im Browser kann so
        # nichts ändern.
        ctype = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
        if ctype != "application/json":
            raise ValueError("nur application/json")
        n = int(self.headers.get("Content-Length") or 0)
        if n < 0 or n > limit:          # negativ hieße: lesen bis zum Ende
            raise ValueError("zu groß")
        raw = self.rfile.read(n)
        self._consumed = True
        body = sicherung.loads(raw or b"{}")      # 0.11.0: NaN und Infinity gelten nicht
        if not isinstance(body, dict):
            raise ValueError("JSON-Objekt erwartet")
        return body

    def _foreign(self):
        if host_allowed(self.headers.get("Host")):
            return False
        self._send(421, {"error": "Unbekannte Adresse. Erlaubte Namen stehen in ALLOWED_HOSTS (siehe README)."})
        return True

    def do_GET(self):
        path = self.path.split("?")[0]
        self._cookie = None             # dieselbe Verbindung trägt mehrere Anfragen
        if self._foreign():
            return
        try:
            w = self._wer(path)
            if w is None:
                return
            if path in ("/", "/index.html"):
                page = index_html()
                self._send(200, page, "text/html; charset=utf-8", etag=etag_of(page))
            elif re.fullmatch(r"/(style\.css|js/[a-z-]+\.js)", path) and os.path.isfile(os.path.join(STATIC, path[1:])):
                # Teile der Oberfläche: nur diese Namen, kein Pfad aus der Anfrage sonst. Ab 0.11.1 mit einer Kennung in
                # der Adresse (index_html): die gilt ein Jahr, eine geänderte Datei bekommt eine neue Adresse
                raw, packed, tag = static_file(path[1:])
                fresh = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query).get("v") == [tag]
                self._send(200, (raw, packed), "text/css; charset=utf-8" if path.endswith(".css") else "text/javascript; charset=utf-8",
                           cache="public, max-age=31536000, immutable" if fresh else "no-cache")
            elif path == "/api/state":
                with reading():
                    st = state_for(w)
                raw = json.dumps(st, ensure_ascii=False).encode("utf-8")
                self._send(200, raw, etag=etag_of(raw))
            elif path == "/api/zugang":
                self._send(200, zugang.sicht(w))
            elif path == "/api/neuigkeiten":
                # 0.11.6: ganze Geschichte; mit ?version= nur diese Version (für den Hinweis nach einem Update)
                want = (urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query).get("version") or [""])[0]
                raw = json.dumps([n for n in sources.NEUIGKEITEN if not want or n[0] == want], ensure_ascii=False).encode("utf-8")
                self._send(200, raw, etag=etag_of(raw))
            elif path == "/bild":
                # 0.11.19: Bild aus dem Datenordner, sonst Weiterleitung an die Quelle (nur bekannte Bildserver)
                u = (urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query).get("u") or [""])[0]
                if not bildspeicher.erlaubt(u):
                    self._send(404, {"error": "unbekanntes Bild"})
                    return
                p, typ = bildspeicher.datei(u)
                if p:
                    with open(p, "rb") as f:
                        self._send(200, f.read(), typ, cache="public, max-age=31536000, immutable")
                elif u in memo("bildmiss", (bildspeicher.FILE,), bildspeicher.fehlend):
                    # 0.11.32: fehlt bei der Quelle (beim Speichern gemerkt); gleich melden statt weiterleiten
                    self._send(404, {"error": "Bild fehlt bei der Quelle"}, cache="public, max-age=3600")
                else:
                    self._send(302, b"", "text/plain", extra={"Location": u}, cache="public, max-age=86400")
            elif path == "/anmelden":
                self._send(200, zugang.SEITE, "text/html; charset=utf-8")
            elif path == "/healthz":
                ok, why = betrieb.gesund()
                self._send(200 if ok else 503, {"ok": ok, "why": why, "version": sources.VERSION})
            elif path == "/api/diag":
                self._send(200, diag_view())
            elif path == "/api/betrieb":
                # Statuskarte (0.11.2): Zustand des Betriebs, liest nur kleine Dateien und den Zwischenspeicher
                with reading():
                    v = betrieb_view(w.geraet)
                self._send(200, v)
            elif path == "/api/speicher":
                # 0.11.47: Speicherplatz des Datenordners wie im Pokédex, erst beim Aufklappen geladen
                def rows():
                    with reading():
                        return (collection_view().get("games") or []) + sync._wunsch_bilder(store.load_data())
                neu = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query).get("neu") == ["1"]
                self._send(200, betrieb.speicher(rows, force=neu))
            elif path == "/api/status":
                self._send(200, status_for(w))
            elif path == "/api/verlauf":
                # Preisverlauf eines Titels (0.9.1): ?vr=<Schlüssel> oder ?pc=<Schlüssel der PC-Wunschliste>
                q = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
                vk, pk = (q.get("vr") or [""])[0][:300], (q.get("pc") or [""])[0][:300]
                mk = (q.get("mp") or [""])[0][:300]        # 0.11.83: Mehrspielerspiel der Sammlung (Preise für Mitspieler)
                mps = (store.load_json(mitspieler.FILE, mitspieler.EMPTY).get("items") or {}) if mk else {}
                if vk and vk in store.load_data()["titles"]:
                    self._send(200, verlauf.vr(store.load_data()["titles"][vk], store.load_json("history.json", {})))
                elif pk and pk in (store.load_json(pcwish.FILE, pcwish.EMPTY).get("items") or {}):
                    self._send(200, verlauf.pc(store.load_json(pcwish.FILE, pcwish.EMPTY)["items"][pk]))
                elif mk and mk in mps:
                    self._send(200, verlauf.pc(mps[mk]))
                else:
                    self._send(404, {"error": "Titel nicht gefunden"})
            elif path in ("/api/collection", "/api/mates"):
                with reading():
                    raw, packed, tag = (collection_body if path == "/api/collection" else mates_body)()
                self._send(200, (raw, packed), etag=tag)
            elif path == "/api/export":
                # dieselben Teile wie die Sicherungen im Datenordner, ab 0.11.0 mit den Nutzereingaben (eingaben)
                self._send(200, sicherung.snapshot(),
                           extra={"Content-Disposition": 'attachment; filename="vr-navigator-sicherung.json"'})
            elif path == "/api/abgleich":
                # Zum Nachprüfen (wie im eShopKompass): Stand und Protokoll des Abgleichs, Preisverlauf,
                # Einstellungen ohne Schlüssel und Links. Zum Einspielen nicht nötig
                se = {k: v for k, v in sync.load_settings().items() if k not in sync.SECRETS and k not in ("sharenite", "steam_id")}
                self._send(200, {"app": "vr-navigator", "version": sources.VERSION, "settings": se,
                                 "sync": store.load_json("sync.json", {}), "history": store.load_json("history.json", {})},
                           extra={"Content-Disposition": 'attachment; filename="vr-navigator-abgleich.json"'})
            else:
                self._send(404, {"error": "nicht gefunden"})
        except Exception as e:
            self._fail(path, e)

    def do_POST(self):
        path = self.path.split("?")[0]
        self._consumed = False          # dieselbe Verbindung trägt mehrere Anfragen (HTTP/1.1)
        self._cookie = None
        if self._foreign():
            return
        try:
            w = self._wer(path)
            if w is None:
                return
            if path not in ("/api/details", "/api/leistung", "/api/diag", "/api/import", "/api/zugang", "/api/melden/einstellen", "/api/melden/test"):
                _wrote()                # 0.11.31: nach einer eigenen Änderung rechnet der nächste Abruf frisch
            if path == "/api/launchbox":
                # 0.11.99: die ZIP-Datei roh und stückweise auf die Platte; gelesen wird im Hintergrund (Stand in /api/betrieb)
                if (self.headers.get("Content-Type") or "").split(";")[0].strip().lower() != "application/zip":
                    raise ValueError("nur application/zip")      # wie _body: kein einfaches Formular einer fremden Seite
                launchbox.annehmen(self.rfile, int(self.headers.get("Content-Length") or 0))
                self._consumed = True
                self._send(200, launchbox.stand())
                return
            # Importe und Sicherungen dürfen größer sein (Playnite-Export: einige MB)
            big = path in ("/api/import", "/api/restore")
            body = self._body(50_000_000 if big else 1_000_000)
            if path == "/api/zugang":
                antwort, self._cookie = zugang.anfrage(body, w, self.client_address[0], self.headers.get("Host") or "")
                self._send(200, antwort)
            elif path == "/api/import":
                kind = str(body.get("kind") or "")
                if kind not in ("auto", "retro", "todo") and kind not in imports.IMPORTERS:
                    raise ValueError("unbekannte Art des Imports")
                dry = body.get("dry") is not False
                if not dry:
                    _wrote()                # 0.11.56: eine Vorschau ändert nichts, der Zwischenspeicher bleibt gültig
                text = str(body.get("text") or "")
                if kind == "auto" and retro.looks_like(text):
                    kind = "retro"
                if kind in ("auto", "todo") and _is_todo(text):
                    self._send(200, import_todo(text, dry))
                    return
                fn = import_retro if kind == "retro" else imports.import_auto if kind == "auto" else imports.IMPORTERS[kind]
                # 0.11.0: die Vorschau ändert nichts und braucht das Schloss nicht; nur Übernehmen hält es
                with store.lock if not dry else _NO_LOCK:
                    data = store.load_data()
                    res = fn(data, text, dry=dry, lists=_lists(body)) if fn is import_retro else fn(data, text, dry=dry)
                    if (res.get("kind") or kind) == "playnite":
                        res["collection"] = import_collection(data, text, dry)
                    if not dry:
                        store.save_data(data)
                self._send(200, dict(res, state=None if dry else state()))
            elif path == "/api/playnite/gone":
                # 0.11.53: fehlte im letzten Playnite-Export; „entfernen“ (drop) oder „behalten“ (keep), ohne key für alle
                action = str(body.get("action") or "")
                if action not in ("drop", "keep"):
                    raise ValueError("unbekannte Aktion")
                with store.lock:
                    col, data = store.load_json(collection.FILE, collection.EMPTY), store.load_data()
                    n = playnite.settle(col, action, None if body.get("all") is True else [_text(body.get("key"), 300)])
                    if action == "drop":        # führt eine andere Quelle das Spiel, steht es gleich von dort da
                        collection.sync_pcvr(col, data)
                        collection.sync_steam(col, data)
                        collection.sync_gg(col, data)
                        store.save_data(data)
                    store.save_json(collection.FILE, col)
                    left = playnite.gone_list(col, data)
                self._send(200, {"changed": n, "gone": left, "collection": slim_view(collection_view()) if action == "drop" else None})
            elif path == "/api/retro/gone":
                # „Stand übernehmen“ (drop) oder „behalten“ (keep) für Spiele, die in der Retro-Liste fehlen
                action = str(body.get("action") or "")
                if action not in ("drop", "keep"):
                    raise ValueError("unbekannte Aktion")
                with store.lock:
                    col = store.load_json(collection.FILE, collection.EMPTY)
                    n = retro.settle(col, action)
                    store.save_json(collection.FILE, col)
                    data = store.load_data()
                    if data["imports"].get("retro"):
                        data["imports"]["retro"]["gone"] = 0
                        store.save_data(data)
                # Spiele fallen weg: die ganze Sammlung, ab 0.11.1 ohne Einzelheiten (selten)
                self._send(200, {"changed": n, "collection": slim_view(collection_view())})
            elif path == "/api/retro/own":
                # Widerspruch zu deiner Ordner-Liste (0.8.8): „Liste gilt“ für ein Spiel oder alle; ab 0.9.6 mit
                # take „Quellen gelten“ (libretro und IGDB einig)
                with store.lock:
                    col = store.load_json(collection.FILE, collection.EMPTY)
                    before = store.stamp(*COL_FILES)
                    keys = [x["key"] for x in retro.own_list(col)] if body.get("all") is True else [_text(body.get("key"), 300)]
                    for k in keys:
                        retro.settle_own(col, k, take=body.get("take") is True)
                    eingaben.save(col, keys)        # 0.11.0: nur die kleine Datei, nicht die ganze Sammlung
                    rows = decided(col, keys, before)
                self._send(200, {"retro_own": retro.own_list(col), "rows": rows})
            elif path == "/api/retro/de":
                # „DE fehlt“ aus „Zu erledigen“ (0.10.12): ignorieren (ein Spiel, alle oder alle eines Systems) oder wieder melden
                ign = body.get("ign") is not False
                with store.lock:
                    col = store.load_json(collection.FILE, collection.EMPTY)
                    before = store.stamp(*COL_FILES)
                    if body.get("all") is True:
                        sy = _text(body.get("system"), 40)
                        keys = [x["key"] for x in retro.de_list(col) if not sy or x["system"] == sy]
                    elif isinstance(body.get("keys"), list):      # „Rückgängig“ nach „alle ignorieren“
                        keys = [_text(k, 300) for k in body["keys"][:5000]]
                    else:
                        keys = [_text(body.get("key"), 300)]
                    n = retro.settle_de(col, keys, ign)
                    eingaben.save(col, keys)        # 0.11.0: nur die kleine Datei
                    rows = decided(col, keys, before)
                self._send(200, {"changed": n, "retro_de": retro.de_list(col), "rows": rows})
            elif path == "/api/retro/near":
                # Ähnlicher Name aus „Zu erledigen“ (0.8.4): dieselbe Fassung oder nicht
                key = _text(body.get("key"), 300)
                with store.lock:
                    col = store.load_json(collection.FILE, collection.EMPTY)
                    before = store.stamp(*COL_FILES)
                    g = (col.get("games") or {}).get(key) or {}
                    idx = (store.load_json(retro.CACHE, {}).get(g.get("system") or "") or {}).get("idx")
                    retro.settle_near(col, key, bool(body.get("ok")), idx)
                    eingaben.save(col, [key])
                    store.save_json(collection.FILE, col)      # die Fassung (de) ist neu gerechnet, nur bei diesem Spiel
                    rows = decided(col, [key], before)
                self._send(200, {"retro_near": retro.near_list(col), "rows": rows})
            elif path == "/api/steamcol":
                # Vermutete Steam-ID eines Spiels der Sammlung (0.11.52): passt, falsch oder zurück (ok null)
                key, ok = _text(body.get("key"), 300), body.get("ok") if body.get("ok") in (True, False) else None
                with store.lock:
                    col = store.load_json(collection.FILE, collection.EMPTY)
                    before = store.stamp(*COL_FILES)
                    collection.settle_steam(col, key, ok)
                    eingaben.save(col, [key])
                    rows = decided(col, [key], before)
                    left = collection.steam_todo(col, store.load_data())
                self._send(200, {"steamcol": left, "rows": rows})
            elif path == "/api/f2vr/near":
                # Ähnlicher Name zu einem VR-Port oder UEVR-Profil aus „Zu erledigen“ (0.11.9): passt, falsch oder zurück (ok null)
                keys = [_text(k, 300) for k in (body.get("keys") or [])[:20] if isinstance(k, str)] if isinstance(body.get("keys"), list) else []
                ok = body.get("ok") if body.get("ok") in (True, False) else None
                with store.lock:
                    col = store.load_json(collection.FILE, collection.EMPTY)
                    before = store.stamp(*COL_FILES)
                    keys = collection.settle_f2vr(col, keys, body.get("id"), ok)
                    if not keys:
                        raise ValueError("kein Spiel der Sammlung")
                    eingaben.save(col, keys)        # nur die kleine Datei
                    rows = decided(col, keys, before)
                self._send(200, {"f2vr_near": collection.f2vr_near(col), "rows": rows})
            elif path == "/api/vrlink":
                # VR-Titel und Spiel der Sammlung PC trennen oder wieder verbinden (0.11.25): {"key", "title", "ok"}
                with store.lock:
                    col = store.load_json(collection.FILE, collection.EMPTY)
                    keys = collection.settle_vr(col, _text(body.get("key"), 300), _text(body.get("title"), 300), body.get("ok") is True)
                    eingaben.save(col, keys)        # nur die kleine Datei; die Verbindung rechnet view neu
                    if body.get("ok") is not True:
                        # Getrennt: der VR-Titel behält den gemeinsamen Stand als eigenen
                        data = store.load_data()
                        vk, m = "vr:" + _text(body.get("title"), 300), data["marks"].get(_text(body.get("key"), 300))
                        if m and vk not in data["marks"]:
                            data["marks"][vk] = dict(m)
                            store.save_data(data)
                self._send(200, {"ok": True, "marks": store.load_data()["marks"]})
            elif path == "/api/pcwish/id":
                # Steam-ID eines PC-Wunschs aus „Zu erledigen“ (0.8.24): eine der angebotenen oder keine
                with store.lock:
                    pw = store.load_json(pcwish.FILE, pcwish.EMPTY)
                    pcwish.settle_id(pw, _text(body.get("key"), 300), _text(body.get("appid"), 20))
                    store.save_json(pcwish.FILE, pw)
                data = store.load_data()
                pcv = pcwish.view(data)
                muster.annotate({}, pcv, data, pw.get("items") or {}, price_stats(data, pw))
                self._send(200, {"pcwish": pcv, "pcwish_ids": pcwish.id_todo(pw)})
            elif path == "/api/leistung":
                # Leistungstest der Statuskarte (0.11.2): nur auf Klick, nicht während eines Abgleichs; eigener Prozess,
                # temporärer Datenordner, erfundene Daten, ohne Netz
                betrieb.start_test(collection_view().get("n") or 0)
                self._send(200, betrieb_view(w.geraet))
            elif path == "/api/clip":
                # Eigener Gameplay-Clip eines Spiels (0.11.13): {"key", "url", "len"}; ohne url entfernt
                with store.lock:
                    col = store.load_json(collection.FILE, collection.EMPTY)
                    before = store.stamp(*COL_FILES)
                    keys = collection.set_clip(col, _text(body.get("key"), 300), _text(body.get("url"), 500), _text(body.get("len"), 12))
                    eingaben.save(col, keys)        # nur die kleine Datei
                    rows = decided(col, keys, before)
                self._send(200, {"rows": rows})
            elif path == "/api/details":
                # Einzelheiten der Sammlung beim Aufklappen (0.11.1): {"keys": [...]}, liest nur den Zwischenspeicher
                keys = body.get("keys")
                if not isinstance(keys, list):
                    raise ValueError("keys fehlt")
                with reading():
                    games = details(keys)
                self._send(200, {"games": games})
            elif path == "/api/title":
                self._send(200, edit_title(body))
            elif path == "/api/mark":
                with store.lock:
                    data = store.load_data()
                    marks = set_mark(data, body)
                    store.save_data(data)
                self._send(200, {"marks": marks})
            elif path == "/api/wishes":
                # Eine Aktion für mehrere Titel aus „Wunschliste abgleichen“
                with store.lock:
                    data = store.load_data()
                    keys = [str(k) for k in (body.get("keys") or [])][:2000]
                    old = {k: copy.deepcopy(data["titles"][k]) for k in keys if k in data["titles"]}
                    n = lists.apply(data, str(body.get("kind") or ""), keys)
                    store.save_data(data)
                self._send(200, answer(body, changed=n, undo=old or None))
            elif path == "/api/besitz":
                # Quellen widersprechen sich zum Besitz: „gehört mir“, ab 0.11.55 mit mine=false „gehört mir nicht“
                with store.lock:
                    data = store.load_data()
                    keys = [str(k) for k in (body.get("keys") or [])][:2000]
                    old = {k: copy.deepcopy(data["titles"][k]) for k in keys if k in data["titles"]}
                    n = besitz.settle(data, keys, body.get("mine") is not False)
                    store.save_data(data)
                self._send(200, answer(body, changed=n, undo=old or None))
            elif path == "/api/title/new":
                self._send(200, new_title(body))
            elif path == "/api/title/delete":
                # Statt einer Rückfrage: Die Oberfläche bietet „Rückgängig“ und schickt den
                # alten Eintrag an /api/title/restore zurück
                with store.lock:
                    data = store.load_data()
                    key = str(body.get("key") or "")
                    old = titles.drop(data, key, _text(body.get("why"), 100) or "von Hand gelöscht")      # 0.11.56: gemerkt
                    store.save_data(data)
                self._send(200, dict(state(), undo={key: old} if old else None))
            elif path == "/api/title/restore":
                self._send(200, restore_titles(body.get("titles")))
            elif path == "/api/merge":
                with store.lock:
                    data = store.load_data()
                    keep, gone = str(body.get("keep") or ""), str(body.get("gone") or "")
                    if keep not in data["titles"] or gone not in data["titles"]:
                        raise ValueError("Titel nicht gefunden")
                    undo = {keep: copy.deepcopy(data["titles"][keep]), gone: copy.deepcopy(data["titles"][gone])}
                    titles.merge(data, keep, gone)
                    store.save_data(data)
                self._send(200, dict(state(), undo=undo))
            elif path == "/api/not_same":
                with store.lock:
                    data = store.load_data()
                    pair = sorted([str(body.get("a") or ""), str(body.get("b") or "")])
                    data.setdefault("not_same", [])
                    if pair not in data["not_same"]:
                        data["not_same"].append(pair)
                    store.save_data(data)
                self._send(200, state())
            elif path == "/api/settings":
                sync.save_settings(body)
                self._send(200, state())
            elif path == "/api/sync":
                only = body.get("only")
                only = {str(x) for x in only} if isinstance(only, list) else None
                started = sync.start(only, fast=body.get("fast") is True)
                self._send(200, dict(state(), started=started))
            elif path == "/api/melden/einstellen":
                self._send(200, melden.einstellen(body, w.geraet))
            elif path == "/api/melden/test":
                self._send(200, melden.test(w.geraet))
            elif path == "/api/diag":
                start_diag()
                self._send(200, diag_view())
            elif path == "/api/restore":
                # 0.11.0: erst Vorschau (dry), dann feldweise und mit Sicherung des jetzigen Stands vorher.
                # Sicherungen vor 0.4.0 haben keine Sammlung, vor 0.8.7 keine PC-Wunschliste: die bleiben dann
                if sync.status_running() and body.get("dry") is False:
                    raise ValueError("Gerade läuft ein Abgleich. Bitte nach dessen Ende einspielen.")
                # Ohne dry wie bisher: einspielen und den Zustand zurück (Schnittstelle bleibt), jetzt mit dem Bericht
                res = sicherung.restore(body, dry=body.get("dry") is True)
                self._send(200, res if res["dry"] else dict(state(), restore=res))
            else:
                self._send(404, {"error": "nicht gefunden"})
        except ValueError as e:
            self._send(400, {"error": str(e)})      # Eingabefehler: Text für dich gedacht
        except Exception as e:
            self._fail(path, e)

    def _fail(self, path, e):
        """Unerwarteter Fehler: Einzelheiten ins Protokoll des Containers, an den Browser nur
        die Art des Fehlers, keine Pfade oder Innereien des Servers."""
        print(f"Fehler bei {path}:", file=sys.stderr)
        traceback.print_exception(e, file=sys.stderr)
        self._send(500, {"error": f"Interner Fehler ({type(e).__name__}), Einzelheiten im Protokoll des Containers"})


class _NoLock:
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


_NO_LOCK = _NoLock()


WARTUNG_S = 600
WARTUNG_START_S = 120


def marks_merge():
    """Mein Stand verbundener VR-Titel an das Spiel der Sammlung (0.11.25, collection.merge_marks); in der Wartung,
    also gleich nach dem Start und nach jedem Abgleich. Ändert nur data.json und nur, wenn es etwas umzuziehen gibt."""
    view = collection_view()
    if not view.get("vr_link"):
        return 0
    with store.lock:
        data = store.load_data()
        n = collection.merge_marks(data["marks"], view)
        if n:
            store.save_data(data)
    return n


def wartung(once=False):
    """Pflege im Hintergrund (0.11.0): tägliche Sicherung, monatlicher Wiederherstellungstest; nie während eines
    Abgleichs (der schreibt laufend). Läuft auch ohne Zeitplan (AUTO_SYNC=0). Erst WARTUNG_START_S nach dem Start, damit
    das erste Vorrechnen der Ansichten Vorrang hat."""
    if not once:
        time.sleep(WARTUNG_START_S)
    while True:
        try:
            if not sync.status_running():
                marks_merge()
                sicherung.daily()
                if sicherung.check_due() and sicherung.files():
                    sicherung.check()
        except Exception as e:
            print("Wartung:", type(e).__name__, e, file=sys.stderr)
        if once:
            return
        time.sleep(WARTUNG_S)


def _warm(once=False):
    """Sammlung und Zustand gleich nach dem Start berechnen, ab 0.10.15 auch nach jedem Abgleich und Import: alle
    paar Sekunden prüfen, ob sich eine Datei geändert hat (nur die Änderungszeit, ohne Lesen), und dann vorab
    rechnen; so öffnet der erste Klick ohne Warten. Während eines Abgleichs nicht, der schreibt laufend."""
    last = ""
    while True:
        wait = WARM_S
        try:
            if not sync.status_running():
                collection_body()
                state()
            else:
                # 0.11.31: während des Abgleichs nur ab und zu (der Abgleich schreibt laufend), damit Abrufe zum Lesen
                # einen höchstens SYNC_STALE_S alten Stand sofort bekommen
                with _memo_lock:
                    at = min((_memo_at.get(k, 0) for k in ("collection", "state")), default=0)
                if time.monotonic() - at > SYNC_STALE_S / 2:
                    collection_body()
                    state()
            last = ""
        except Exception as e:
            # 0.11.2: nicht mehr still. Ins Protokoll des Containers (dieselbe Meldung nur einmal), dann eine Minute
            # Pause, statt alle paar Sekunden vergeblich alles neu zu rechnen; der Abruf aus dem Browser zeigt den Fehler
            msg = f"{type(e).__name__}: {e}"
            if msg != last:
                print("Vorrechnen der Ansichten:", file=sys.stderr)
                traceback.print_exception(e, file=sys.stderr)
                last = msg
            wait = WARM_FAIL_S
        if once:
            return
        time.sleep(wait)


WARM_S = 3
WARM_FAIL_S = 60


def dienste():
    """Threads, die laufen, solange der Server läuft (0.11.96); /healthz prüft jeden davon (betrieb.gesund). Ein neuer
    Dienst gehört hierher. Ohne Zeitplan (AUTO_SYNC=0) fehlt der Abgleich."""
    out = [("Abgleich", sync.scheduler)] if os.environ.get("AUTO_SYNC", "1") != "0" else []
    out += [("Vorrechnen", _warm), ("Sicherung", wartung), ("Benachrichtigungen", melden.schleife)]
    return [threading.Thread(target=fn, name=name, daemon=True) for name, fn in out]


def main():
    port = int(os.environ.get("PORT", "8788"))
    srv = ThreadingHTTPServer(("0.0.0.0", port), Handler)
    try:
        os.makedirs(store.DATA_DIR, exist_ok=True)
    except OSError:
        print("Datenordner konnte nicht bereitgestellt werden", file=sys.stderr, flush=True)
    launchbox.aufraeumen()
    betrieb.dienste[:] = dienste()
    for t in betrieb.dienste:
        t.start()
    print(zugang.start_text(), flush=True)
    print(f"VR-Navigator läuft auf Port {port}", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
