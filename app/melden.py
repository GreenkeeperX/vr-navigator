"""Störungen aufs Handy melden, über einen eigenen ntfy-Server (0.11.94, Entscheidung 28.12.2026). Versand: app/ntfy.py.

- Gemeldet wird nur, was man sonst verpasst und was sich nicht von selbst erledigt (`betrieb.stoerungen`, dort stehen die Schwellen).
  Einzelne Fehlschläge, ein abgebrochener Lauf und Ruhezeiten stehen nur in der Statuskarte. Welche Art sich meldet, ist einstellbar (ARTEN).
- Jede Störung einmal; ist sie behoben und kommt wieder, meldet sie sich erneut. Was nicht ankommt, geht in der nächsten Runde hinaus.
- Einstellungen und Stand liegen in melden.json. Die Datei gehört nicht in die Sicherung; das Token verlässt den Server nur zu ntfy.
- Adresse und Token gelten für alle Tools, wenn der Ordner der gemeinsamen Geräteliste eingehängt ist (0.11.97, `ntfy.zugang_lesen`). melden.json
  hält dann nur die Kopie für den Fall, dass der Ordner fehlt. Mit „eigen“ nimmt der VR-Navigator seinen eigenen Zugang. Schreiben darf den
  gemeinsamen nur ein freigeschaltetes Gerät, auch bei ausgeschaltetem Gast-Modus. Deshalb kommt ein früher hier eingetragener Zugang auch
  nicht von selbst hinein, sondern erst beim nächsten Speichern an einem solchen Gerät.
- Der Container läuft meist in UTC. Für die Nachtruhe nennt der Browser beim Speichern seine Zeitzone.
"""
import sys
import threading
import time
import traceback
import zoneinfo
from datetime import datetime, timezone

from . import betrieb, ntfy, sources, store, sync, zugang

DATEI = "melden.json"
START_S = 300                         # erste Runde erst nach der Wartung (server.WARTUNG_START_S), sie holt eine überfällige Sicherung nach
RUNDE_S = 1800
NACHT = (22, 8)                       # Uhrzeiten, dazwischen bleibt es still
ARTEN = ("sicherung", "speicher", "abgleich", "quelle")
VORGABE = {"an": False, **dict.fromkeys(ARTEN, True), "nacht": True, "server": "", "kanal": "", "token": "", "adresse": "", "zone": "", "gemeldet": [], "letzte": None,
           "eigen": None}             # None: noch nicht entschieden
_lock = threading.Lock()              # eine Runde zur Zeit
_nur_hier = {}                        # was sich nicht speichern ließ: Bei voller Platte käme dieselbe Meldung sonst jede Runde wieder


def _ordner():
    """Der Ordner der gemeinsamen Geräteliste oder ""."""
    return zugang._gem["ordner"]


def _datei():
    d = store.load_json(DATEI, {})
    return d if isinstance(d, dict) else {}


def _lesen():
    s = {**VORGABE, **{k: v for k, v in _datei().items() if k in VORGABE}, **_nur_hier}
    da = ntfy.zugang_lesen(_ordner()) if _ordner() and not s["eigen"] else None
    if da:
        if s["eigen"] is None:        # hier stand schon ein anderer Zugang: Er bleibt, damit keine funktionierende Einrichtung umspringt
            s["eigen"] = bool(s["server"]) and {k: s[k] for k in da} != da
        if not s["eigen"]:
            s.update(da)
    return s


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


def zeigen(geraet=""):
    """Für die Einstellungen; das Token verlässt den Server nicht mehr. geraet: Kennung des freigeschalteten Geräts, das fragt, oder ""."""
    s = _lesen()
    return {**{k: s[k] for k in ("an", *ARTEN, "nacht", "server", "kanal", "adresse", "letzte")}, "token": bool(s["token"]),
            "eigen": bool(s["eigen"]), "gemeinsam": bool(_ordner()), "darf": bool(geraet) or not _ordner()}


def _zone(text):
    """Name einer Zeitzone, die es hier gibt, sonst leer (dann gilt die Uhr des Servers)."""
    try:
        return zoneinfo.ZoneInfo(str(text or "")).key or ""
    except (ValueError, OSError, zoneinfo.ZoneInfoNotFoundError):
        return ""


def _teilen(alt, s, da, geraet):
    """Adresse und Token aus s in den gemeinsamen Ordner, wenn dort (da) etwas anderes steht. Wahr, wenn sie jetzt dort stehen."""
    soll = {k: s[k] for k in ("server", "token")}
    if not soll["server"] or soll == da:
        return bool(da)
    if not geraet:
        if not alt["eigen"] and soll == {k: alt[k] for k in soll}:
            return False              # nichts daran geändert: Der hiesige Zugang gilt weiter, nur hier
        raise ValueError("Adresse und Token gelten für alle Tools, ändern kann sie nur ein freigeschaltetes Gerät (Karte „Gast-Modus“)")
    try:
        ntfy.zugang_schreiben(_ordner(), soll["server"], soll["token"])
    except OSError as e:
        raise ValueError(f"Der gemeinsame Ordner ist nicht beschreibbar ({e.strerror})") from None
    return True


def einstellen(body, geraet=""):
    """an, ARTEN, nacht, eigen (ja oder nein), server, kanal, adresse (des VR-Navigators, zum Antippen), token (leer: bleibt), token_weg, zone.
    geraet: Kennung des freigeschalteten Geräts, das speichert, oder ""."""
    neu = {}
    for k in ("an", *ARTEN, "nacht", "eigen"):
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
        eigen = neu.pop("eigen", alt["eigen"])
        da = ntfy.zugang_lesen(_ordner()) if _ordner() and not eigen else None
        if da and alt["eigen"]:       # zurück zum gemeinsamen Zugang: Was im Formular steht, war der eigene
            neu.update(da)
        elif neu.get("server") and neu["server"] != alt["server"] and alt["token"] and "token" not in neu:
            # Sonst ließe sich das gespeicherte Token mit einer fremden Adresse abgreifen
            raise ValueError("Neue Adresse von ntfy: bitte auch das Token neu eintragen")
        s = {**alt, **neu}
        if da and not s["server"]:
            raise ValueError("Die Adresse gilt für alle Tools. Zum Abschalten hier den Haken „Benachrichtigungen einschalten“ entfernen")
        if s["an"] and not (s["server"] and s["kanal"]):
            raise ValueError("Zum Einschalten fehlen Server oder Kanal")
        if s["an"] and not any(s[k] for k in ARTEN):
            raise ValueError("Nichts zum Melden ausgewählt")
        if s["an"] and not alt["an"]:
            neu["gemeldet"] = []      # was inzwischen kam und ging, ist unbekannt: neu anfangen
        if eigen:
            neu["eigen"] = True
        elif _ordner() and _teilen(alt, s, da, geraet):
            neu["eigen"] = False
        _merken(**neu)
    return zeigen(geraet)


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


def test(geraet=""):
    s = _lesen()
    if not (s["server"] and s["kanal"]):
        raise ValueError("Erst Server und Kanal eintragen")
    try:
        _senden(s, "VR-Navigator: Test", "Die Benachrichtigungen kommen an.", zeichen=("white_check_mark",))
    except ntfy.Fehler as e:
        raise ValueError(str(e)) from None
    return zeigen(geraet)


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
        if not s["eigen"] and _ordner() and any(_datei().get(k) != s[k] for k in ("server", "token")):
            _merken_stand()           # ein anderes Tool hat den gemeinsamen Zugang geändert: die Kopie zieht nach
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
