"""Störungen aufs Handy melden, über einen eigenen ntfy-Server (0.11.94, Entscheidung 28.12.2026). Versand: app/ntfy.py.

- Gemeldet wird nur, was man sonst verpasst und was sich nicht von selbst erledigt (`betrieb.stoerungen`, dort stehen die Schwellen).
  Einzelne Fehlschläge, ein abgebrochener Lauf und Ruhezeiten stehen nur in der Statuskarte. Welche Art sich meldet, ist einstellbar (ARTEN).
- Jede Störung einmal; ist sie behoben und kommt wieder, meldet sie sich erneut. Was nicht ankommt, geht in der nächsten Runde hinaus.
- Einstellungen und Stand liegen in melden.json. Die Datei gehört nicht in die Sicherung; das Token verlässt den Server nur zu ntfy.
- Der Container läuft meist in UTC. Für die Nachtruhe nennt der Browser beim Speichern seine Zeitzone.
"""
import sys
import threading
import time
import traceback
import zoneinfo
from datetime import datetime, timezone

from . import betrieb, ntfy, sources, store, sync

DATEI = "melden.json"
START_S = 300                         # erste Runde erst nach der Wartung (server.WARTUNG_START_S), sie holt eine überfällige Sicherung nach
RUNDE_S = 1800
NACHT = (22, 8)                       # Uhrzeiten, dazwischen bleibt es still
ARTEN = ("sicherung", "speicher", "abgleich", "quelle")
VORGABE = {"an": False, **dict.fromkeys(ARTEN, True), "nacht": True, "server": "", "kanal": "", "token": "", "adresse": "", "zone": "", "gemeldet": [], "letzte": None}
_lock = threading.Lock()              # eine Runde zur Zeit
_nur_hier = {}                        # was sich nicht speichern ließ: Bei voller Platte käme dieselbe Meldung sonst jede Runde wieder


def _lesen():
    d = store.load_json(DATEI, {})
    d = d if isinstance(d, dict) else {}
    return {**VORGABE, **{k: v for k, v in d.items() if k in VORGABE}, **_nur_hier}


def _merken(**werte):
    """Einstellungen: ein Fehler beim Speichern geht an den Aufrufer."""
    with store.lock:
        store.save_json(DATEI, {**_lesen(), **werte})
        _nur_hier.clear()


def _merken_stand(**werte):
    """Stand der Meldungen: Er gilt auch, wenn der Datenordner gerade nicht beschreibbar ist."""
    try:
        _merken(**werte)
    except OSError as e:
        _nur_hier.update(werte)
        print(f"Benachrichtigung: Stand nicht gespeichert ({type(e).__name__})", file=sys.stderr, flush=True)


def zeigen():
    """Für die Einstellungen; das Token verlässt den Server nicht mehr."""
    s = _lesen()
    return {**{k: s[k] for k in ("an", *ARTEN, "nacht", "server", "kanal", "adresse", "letzte")}, "token": bool(s["token"])}


def _zone(text):
    """Name einer Zeitzone, die es hier gibt, sonst leer (dann gilt die Uhr des Servers)."""
    try:
        return zoneinfo.ZoneInfo(str(text or "")).key or ""
    except (ValueError, OSError, zoneinfo.ZoneInfoNotFoundError):
        return ""


def einstellen(body):
    """an, ARTEN, nacht (ja oder nein), server, kanal, adresse (des VR-Navigators, zum Antippen), token (leer: bleibt), token_weg, zone."""
    neu = {}
    for k in ("an", *ARTEN, "nacht"):
        if k in body:
            if not isinstance(body[k], bool):
                raise ValueError(f"{k}: ja oder nein")
            neu[k] = body[k]
    for k, lesen in (("server", ntfy.adresse), ("kanal", ntfy.kanal), ("adresse", ntfy.adresse)):
        if k in body:
            neu[k] = lesen(body[k]) if str(body[k] or "").strip() else ""
    if body.get("token"):
        neu["token"] = ntfy.token(body["token"])
    elif body.get("token_weg") is True:
        neu["token"] = ""
    if "zone" in body:
        neu["zone"] = _zone(body["zone"])
    with store.lock:
        alt = _lesen()
        s = {**alt, **neu}
        if s["an"] and not (s["server"] and s["kanal"]):
            raise ValueError("Zum Einschalten fehlen Server oder Kanal")
        if s["an"] and not any(s[k] for k in ARTEN):
            raise ValueError("Nichts zum Melden ausgewählt")
        if s["an"] and not alt["an"]:
            neu["gemeldet"] = []      # was inzwischen kam und ging, ist unbekannt: neu anfangen
        _merken(**neu)
    return zeigen()


def _senden(s, titel, text, **mehr):
    """Schickt und merkt sich das Ergebnis für die Einstellungen."""
    fehler = ""
    try:
        ntfy.senden(s["server"], s["kanal"], s["token"], titel, text, klick=s["adresse"] and s["adresse"] + "/#status",
                    kennung=f"VR-Navigator/{sources.VERSION}", **mehr)
    except ntfy.Fehler as e:
        fehler = str(e)
    _merken_stand(letzte={"at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "titel": titel, "fehler": fehler})
    if fehler:
        raise ntfy.Fehler(fehler)


def test():
    s = _lesen()
    if not (s["server"] and s["kanal"]):
        raise ValueError("Erst Server und Kanal eintragen")
    try:
        _senden(s, "VR-Navigator: Test", "Die Benachrichtigungen kommen an.", zeichen=("white_check_mark",))
    except ntfy.Fehler as e:
        raise ValueError(str(e)) from None
    return zeigen()


def still(s, at):
    try:
        stunde = at.astimezone(zoneinfo.ZoneInfo(s["zone"]) if s["zone"] else None).hour
    except (ValueError, OSError, zoneinfo.ZoneInfoNotFoundError):
        stunde = at.astimezone().hour
    return s["nacht"] and (stunde >= NACHT[0] or stunde < NACHT[1])


def runde(at=None):
    """Melden, was neu gestört ist. Nachts bleibt es liegen und kommt am Morgen zusammen, wenn es dann noch besteht."""
    at = at or datetime.now(timezone.utc)
    with _lock:
        s = _lesen()
        if not s["an"] or still(s, at):
            return
        alt = s["gemeldet"]
        jetzt = {k: t for k, t in betrieb.stoerungen(betrieb.view(at=at), alt, at).items() if s[k.split(":")[0]]}
        neu = [k for k in jetzt if k not in alt]
        if neu:
            try:
                _senden(s, "VR-Navigator: Störung", "\n".join(jetzt[k] for k in neu), prio=4, zeichen=("warning",))
            except ntfy.Fehler as e:          # steht in den Einstellungen; die nächste Runde versucht es wieder
                print(f"Benachrichtigung: {e}", file=sys.stderr, flush=True)
                neu = []
        # Während eines Abgleichs ist offen, ob ein Fehler des letzten Laufs behoben ist: dann nichts vergessen
        bleibt = alt if sync.status_running() else [k for k in alt if k in jetzt]
        if bleibt + neu != alt:
            _merken_stand(gemeldet=bleibt + neu)


def schleife():
    """Hintergrund-Thread des Servers."""
    time.sleep(START_S)
    while True:
        try:
            runde()
        except Exception:
            traceback.print_exc()
        time.sleep(RUNDE_S)
