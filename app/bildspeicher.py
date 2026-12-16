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
Sammlung sind, löscht `aufraeumen`, aber nie mehr als die Hälfte auf einmal (Schutz bei leerer Sammlung)."""
import hashlib
import shutil
import os
import re
import urllib.parse
from datetime import datetime, timedelta, timezone

from . import store

ORDNER = "bilder"
FILE = "bilder.json"          # {"miss": {Adresse: Zeitpunkt}}
MAX_BYTES = 6 << 20
RESERVE_MB = 10 * 1024        # 0.11.20: so viel bleibt auf dem Datenträger immer frei (statt fester 4000 MB)
MISS_TAGE = 60
# Bildserver, die gespeichert und weitergeleitet werden (Steam-CDN, IGDB, libretro-thumbnails, GameTDB)
HOSTS = re.compile(r"(?:[a-z0-9-]+\.)*steamstatic\.com|images\.igdb\.com|thumbnails\.libretro\.com|art\.gametdb\.com")
_NAME = re.compile(r"[0-9a-f]{24}\.(?:jpg|png|webp)")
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
        elif r.get("pic_wait") and not wait:
            continue        # 0.11.21: erst klären, ob Steam Bilder hat; bis dahin kommen die Ersatzbilder von der Quelle
        else:
            pics = r.get("pics") or ([r["pic"]] if r.get("pic") else [])
        for i, p in enumerate(pics):
            add(first if i == 0 else small, p.get("t"))
            if p.get("fb"):
                add(small, p["fb"])
            if p.get("f") and p.get("f") != p.get("t"):
                add(big, p["f"])
    return first + small + big


def offen(rows, now=None):
    """Was noch fehlt: Adressen ohne Datei und ohne frischen Fehlversuch."""
    now = now or datetime.now(timezone.utc)
    have = vorhanden()
    miss = store.load_json(FILE, {}).get("miss") or {}
    cut = (now - timedelta(days=MISS_TAGE)).isoformat(timespec="seconds")
    return [u for u in wanted(rows) if kennung(u) not in have and (miss.get(u) or "") < cut]


def fehlt(urls, stamp):
    """Bei der Quelle nicht vorhanden (404 oder kein Bild): erst nach MISS_TAGE wieder versuchen."""
    if not urls:
        return
    d = store.load_json(FILE, {})
    miss = d.get("miss") or {}
    for u in urls:
        miss[u] = stamp
    d["miss"] = miss
    store.save_json(FILE, d)


def belegt_mb():
    return round(sum(vorhanden().values()) / (1 << 20), 1)


def aufraeumen(rows):
    """Bilder löschen, die keine Zeile der Sammlung mehr braucht (Spiel weg oder Ersatzbilder, seit Steam welche hat);
    je Lauf höchstens die Hälfte der gespeicherten (ab 0.11.21 gekappt statt gar nicht), nie bei leerer Sammlung.
    Gibt die Zahl zurück."""
    if not rows:
        return 0
    keep = {kennung(u) for u in wanted(rows, wait=True)}       # Ersatzbilder, die auf Steam warten, bleiben
    have = vorhanden()
    weg = set(sorted(k for k in have if k not in keep)[:len(have) // 2])
    if not weg:
        return 0
    n = 0
    for name in os.listdir(ordner()):
        if _NAME.fullmatch(name) and name[:24] in weg:
            try:
                os.remove(os.path.join(ordner(), name))
                n += 1
            except OSError:
                pass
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
