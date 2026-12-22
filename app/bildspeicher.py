"""Bilder lokal speichern (0.11.19, Wunsch 16.12.2026: alle Bilder nach und nach), ohne Netz.

Die Oberfläche fragt jedes Bild über `/bild?u=<Adresse>` an. Liegt es im Datenordner unter `bilder/`, kommt es von
dort; sonst leitet der Server an die Quelle weiter (nur an die bekannten Bildserver in HOSTS). Der Abgleich holt die
Bilder nach und nach (sync._bilder): je Lauf höchstens sync.BILDER_MAX, mit Pausen je Server und Ruhezeit nach 403
oder 429. Reihenfolge (`wanted`): zuerst das erste kleine Bild jedes Spiels (Vorschau, Kacheln), dann die weiteren
kleinen, zuletzt die großen für die Großansicht. Ab 0.11.20 ohne feste Grenze: auf dem Datenträger bleiben immer
RESERVE_MB frei, dazu auf Wunsch eine eigene Obergrenze in GB (Einstellung `bilder_gb`, 0 = keine; `platz`).

Dateiname: die ersten 24 Zeichen von SHA-1 der Adresse und die Endung nach dem Inhalt (JPEG, PNG, WebP). Was kein Bild
ist oder größer als MAX_BYTES, wird nicht gespeichert. Fehlt ein Bild bei der Quelle (404), steht die Adresse in
`bilder.json` unter „miss“ und wird erst nach MISS_TAGE wieder versucht. Bilder von Spielen, die nicht mehr in der
Sammlung sind, löscht `aufraeumen`, aber nie mehr als die Hälfte auf einmal (Schutz bei leerer Sammlung) und ab 0.11.36
erst nach GNADE_TAGE ohne Verwendung."""
import hashlib
import shutil
import os
import re
import urllib.parse
from datetime import datetime, timedelta, timezone

from . import prices, store

ORDNER = "bilder"
FILE = "bilder.json"          # {"miss": {Adresse: Zeitpunkt}, ab 0.11.36 "ungenutzt": {Kennung: seit}}
MAX_BYTES = 6 << 20
RESERVE_MB = 10 * 1024        # 0.11.20: so viel bleibt auf dem Datenträger immer frei (statt fester 4000 MB)
MISS_TAGE = 60
GNADE_TAGE = 7               # 0.11.36: so lange bleibt ein nicht mehr gebrauchtes Bild, bevor aufraeumen es löscht
# Bildserver, die gespeichert und weitergeleitet werden (Steam-CDN, IGDB, libretro-thumbnails, GameTDB, ab 0.11.41 Nintendo)
HOSTS = re.compile(r"(?:[a-z0-9-]+\.)*steamstatic\.com|images\.igdb\.com|thumbnails\.libretro\.com|art\.gametdb\.com|fs-prod-cdn\.nintendo-europe\.com|(?:www|assets)\.nintendo\.com|img-eshop\.cdn\.nintendo\.net|images(?:-\d+)?\.gog-statics\.com|cdn\d*\.steamgriddb\.com")
_NAME = re.compile(r"[0-9a-f]{24}\.(?:jpg|png|webp)")
JE_SPIEL = 6                  # 0.11.47 (Entscheidung 17.12.2026): höchstens so viele Bilder je Spiel, Titelbild und 5 Szenen
TYPES = {"jpg": "image/jpeg", "png": "image/png", "webp": "image/webp"}


def ordner():
    return os.path.join(store.DATA_DIR, ORDNER)


def erlaubt(url):
    """Nur https-Adressen der bekannten Bildserver, ohne Zugangsdaten und Port."""
    try:
        u = urllib.parse.urlsplit(str(url or ""))
    except ValueError:
        return False
    return (u.scheme == "https" and not u.username and not u.password and u.port is None and len(url) <= 600
            and bool(HOSTS.fullmatch((u.hostname or "").lower())))


def kennung(url):
    return hashlib.sha1(str(url).encode("utf-8")).hexdigest()[:24]


def art(body):
    """Endung nach dem Inhalt, "" wenn es kein Bild ist."""
    b = bytes(body[:12])
    if b[:3] == b"\xff\xd8\xff":
        return "jpg"
    if b[:8] == b"\x89PNG\r\n\x1a\n":
        return "png"
    if b[:4] == b"RIFF" and b[8:12] == b"WEBP":
        return "webp"
    return ""


def datei(url):
    """Pfad und Inhaltstyp des gespeicherten Bilds, sonst (None, None)."""
    k = kennung(url)
    for ext, typ in TYPES.items():
        p = os.path.join(ordner(), f"{k}.{ext}")
        if os.path.isfile(p):
            return p, typ
    return None, None


def vorhanden():
    """{Kennung: Bytes} aller gespeicherten Bilder."""
    out = {}
    try:
        with os.scandir(ordner()) as it:
            for e in it:
                if _NAME.fullmatch(e.name) and e.is_file():
                    out[e.name[:24]] = e.stat().st_size
    except FileNotFoundError:
        pass
    return out


def speichern(url, body):
    """Bild ablegen (erst in eine Zwischendatei, dann umbenennen). Gibt die Bytes zurück, 0 wenn es kein Bild ist."""
    ext = art(body)
    if not ext or len(body) > MAX_BYTES:
        return 0
    os.makedirs(ordner(), exist_ok=True)
    p = os.path.join(ordner(), f"{kennung(url)}.{ext}")
    tmp = p + ".tmp"
    with open(tmp, "wb") as f:
        f.write(body)
    os.replace(tmp, p)
    return len(body)


def wanted(rows, wait=False):
    first, small, big = _teile(rows, wait)
    return first + small + big


def _teile(rows, wait=False):
    """Adressen in der Reihenfolge, in der sie geholt werden. rows: Zeilen der Sammlung (collection.view, mit shots
    und pics). Steam-Bilder nur, wo die Oberfläche sie zeigt (Steam-Fassung belegt), sonst die Ersatzbilder. Ab 0.11.21
    ohne die Ersatzbilder von Steam-Spielen, deren Steam-Details noch fehlen (pic_wait); wait=True nimmt sie mit
    (beim Aufräumen: schon gespeicherte bleiben, bis klar ist, ob Steam Bilder hat)."""
    first, small, big, seen = [], [], [], set()

    def add(lst, u):
        if u and u not in seen and erlaubt(u):
            seen.add(u)
            lst.append(u)
    for r in rows:
        if r.get("screenshot") and not r.get("guess") and not r.get("store_doubt"):
            shots = r.get("shots") or [[r["screenshot"], ""]]
            pics = [{"t": s[0], "f": s[1] if len(s) > 1 else ""} for s in shots if s]
            head = prices.steam_head(r["screenshot"])        # 0.11.48: Titelbild von Steam zuerst
            if head and not any(p["t"] == head for p in pics):
                pics.insert(0, {"t": head, "f": ""})
        elif r.get("pic_wait") and not wait:
            continue        # 0.11.21: erst klären, ob Steam Bilder hat; bis dahin kommen die Ersatzbilder von der Quelle
        else:
            pics = r.get("pics") or ([r["pic"]] if r.get("pic") else [])
        for i, p in enumerate(pics[:JE_SPIEL]):
            add(first if i == 0 else small, p.get("t"))
            if p.get("fb"):
                add(small, p["fb"])
            if p.get("f") and p.get("f") != p.get("t"):
                add(big, p["f"])
    return first, small, big


def offen(rows, now=None):
    """Was noch fehlt: Adressen ohne Datei und ohne frischen Fehlversuch."""
    now = now or datetime.now(timezone.utc)
    have = vorhanden()
    miss = store.load_json(FILE, {}).get("miss") or {}
    cut = (now - timedelta(days=MISS_TAGE)).isoformat(timespec="seconds")
    return [u for u in wanted(rows) if kennung(u) not in have and (miss.get(u) or "") < cut]


def fortschritt(rows, now=None):
    """Stand je Art (0.11.63): [[gesamt, offen], …] in der Reihenfolge von ARTEN. Bilder, die es bei der Quelle nicht
    gibt, zählen nicht mit."""
    now = now or datetime.now(timezone.utc)
    have, miss = vorhanden(), store.load_json(FILE, {}).get("miss") or {}
    cut = (now - timedelta(days=MISS_TAGE)).isoformat(timespec="seconds")
    out = []
    for part in _teile(rows):
        da = sum(1 for u in part if kennung(u) in have)
        weg = sum(1 for u in part if (miss.get(u) or "") >= cut and kennung(u) not in have)
        out.append([len(part) - weg, len(part) - weg - da])
    return out


def fehlt(urls, stamp, da=()):
    """Bei der Quelle nicht vorhanden (404 oder kein Bild): erst nach MISS_TAGE wieder versuchen. da: inzwischen
    gespeicherte Adressen, die nicht mehr als fehlend gelten (ab 0.11.32)."""
    d = store.load_json(FILE, {})
    miss = d.get("miss") or {}
    back = [u for u in da if u in miss]
    if not urls and not back:
        return
    for u in urls:
        miss[u] = stamp
    for u in back:
        del miss[u]
    d["miss"] = miss
    store.save_json(FILE, d)


def fehlend():
    """Adressen, die es bei der Quelle nicht gibt (ab 0.11.32): die Oberfläche zeigt dafür keinen Bildkasten."""
    return frozenset((store.load_json(FILE, {}).get("miss") or {}).keys())


def ohne_fehlende(r, miss):
    """Zeile der Sammlung ohne Bilder, die bei der Quelle fehlen (ab 0.11.32): screenshot, shots, pic, pics. Gibt die
    Zeile selbst zurück, wenn nichts fehlt, sonst eine Kopie."""
    if not miss:
        return r
    out = None

    def put(k, v):
        nonlocal out
        out = out if out is not None else dict(r)
        if v:
            out[k] = v
        else:
            out.pop(k, None)
    shots = r.get("shots")
    if isinstance(shots, list) and any(s and s[0] in miss for s in shots):
        shots = [s for s in shots if s and s[0] not in miss]
        put("shots", shots)
    if r.get("screenshot") in miss:
        put("screenshot", shots[0][0] if isinstance(shots, list) and shots else "")
    gone = lambda p: not isinstance(p, dict) or p.get("t") in miss and (not p.get("fb") or p["fb"] in miss)
    pics = r.get("pics")
    if isinstance(pics, list) and any(gone(p) for p in pics):
        pics = [p for p in pics if not gone(p)]
        put("pics", pics)
    if r.get("pic") and gone(r["pic"]):
        put("pic", pics[0] if isinstance(pics, list) and pics else None)
    return out if out is not None else r


QUELLEN = (("steamstatic.com", "Steam"), ("images.igdb.com", "IGDB"), ("nintendo", "Nintendo"), ("gog-statics.com", "GOG"),
           ("libretro.com", "libretro"), ("gametdb.com", "GameTDB"), ("steamgriddb.com", "SteamGridDB"))
ARTEN = ("erstes Bild je Spiel", "weitere Bilder, klein", "groß, für die Großansicht")


def quelle(url):
    host = (urllib.parse.urlsplit(str(url)).hostname or "").lower()
    return next((l for h, l in QUELLEN if h in host), host or "?")


def belegung(rows):
    """Speicherplatz der Bilder nach Quelle und Art (0.11.47, für die Statuskarte): [{titel, bytes, dateien, teile}],
    groß zuerst; Bilder, die keine Zeile mehr braucht, als eigener Teil (aufraeumen löscht sie nach GNADE_TAGE)."""
    have = vorhanden()
    wo = {}
    for i, part in enumerate(_teile(rows, wait=True)):
        for u in part:
            k = kennung(u)
            if k in have and k not in wo:
                wo[k] = (quelle(u), ARTEN[i])
    tree = {}
    for k, b in have.items():
        q, a = wo.get(k, ("nicht mehr gebraucht", ""))
        t = tree.setdefault(q, {"titel": q, "bytes": 0, "dateien": 0, "_a": {}})
        t["bytes"] += b
        t["dateien"] += 1
        if a:
            x = t["_a"].setdefault(a, {"titel": a, "bytes": 0, "dateien": 0})
            x["bytes"] += b
            x["dateien"] += 1
    out = []
    for t in tree.values():
        kids = sorted(t.pop("_a").values(), key=lambda x: ARTEN.index(x["titel"]))
        if len(kids) > 1:
            t["teile"] = kids
        out.append(t)
    return sorted(out, key=lambda x: (x["titel"] == "nicht mehr gebraucht", -x["bytes"]))


def belegt_mb():
    return round(sum(vorhanden().values()) / (1 << 20), 1)


def aufraeumen(rows, now=None):
    """Bilder löschen, die keine Zeile der Sammlung mehr braucht (Spiel weg oder Ersatzbilder, seit Steam welche hat);
    je Lauf höchstens die Hälfte der gespeicherten (ab 0.11.21 gekappt statt gar nicht), nie bei leerer Sammlung.
    Ab 0.11.36 erst, wenn ein Bild seit GNADE_TAGE nicht mehr gebraucht wird (`bilder.json` „ungenutzt“): ein Wunsch,
    der gerade gekauft wurde, steht erst einen Abgleich später in der Sammlung, und sein Bild soll nicht dazwischen
    gelöscht und neu geholt werden. Gibt die Zahl zurück."""
    if not rows:
        return 0
    now = now or datetime.now(timezone.utc)
    stamp, cut = now.isoformat(timespec="seconds"), (now - timedelta(days=GNADE_TAGE)).isoformat(timespec="seconds")
    keep = {kennung(u) for u in wanted(rows, wait=True)}       # Ersatzbilder, die auf Steam warten, bleiben
    have = vorhanden()
    d = store.load_json(FILE, {})
    alt = d.get("ungenutzt") or {}
    seit = {k: alt.get(k) or stamp for k in have if k not in keep}
    weg = set(sorted(k for k, v in seit.items() if v <= cut)[:len(have) // 2])
    n = 0
    if weg:
        for name in os.listdir(ordner()):
            if _NAME.fullmatch(name) and name[:24] in weg:
                try:
                    os.remove(os.path.join(ordner(), name))
                    n += 1
                    seit.pop(name[:24], None)
                except OSError:
                    pass
    if seit != alt:
        d["ungenutzt"] = seit
        store.save_json(FILE, d)
    return n


def frei_mb():
    """Freier Platz auf dem Datenträger des Datenordners in MB, None wenn unbekannt."""
    try:
        return shutil.disk_usage(store.DATA_DIR).free // (1 << 20)
    except OSError:
        return None


def platz(grenze_gb=0, used_mb=None, free_mb=None):
    """Wie viele MB der Abgleich noch speichern darf: bis RESERVE_MB frei bleiben und, wenn gesetzt, bis zur eigenen
    Obergrenze. Gibt (MB, Grund) zurück; Grund ist leer, solange Platz ist. Ohne Angabe zum Datenträger nur die Grenze."""
    free = frei_mb() if free_mb is None else free_mb
    room, why = float("inf"), ""
    if free is not None:
        room = free - RESERVE_MB
        if room <= 0:
            why = f"nur noch {free} MB frei, {RESERVE_MB // 1024} GB bleiben frei"
    if grenze_gb:
        used = belegt_mb() if used_mb is None else used_mb
        left = grenze_gb * 1024 - used
        if left < room:
            room = left
            if left <= 0:
                why = f"eigene Obergrenze von {grenze_gb} GB erreicht"
    return max(0.0, room), why


def stand(grenze_gb=0):
    """Für die Statuskarte: Zahl, Größe, eigene Obergrenze (0 = keine) und die Reserve auf dem Datenträger."""
    have = vorhanden()
    return {"n": len(have), "mb": round(sum(have.values()) / (1 << 20), 1), "grenze_gb": int(grenze_gb or 0),
            "reserve_mb": RESERVE_MB}
