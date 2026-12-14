"""Netzabrufe: eine Stelle für alle Quellen (QuestStoreDB, Steam, gg.deals).

Übernommen aus dem eShopKompass: ehrliche Kennung, nur öffentliche Ziele, Grenzen für
Antwortgröße und Zeit. Alle Abrufe laufen über `fetch(url)`, damit Tests eine Attrappe
einsetzen können.
"""
import http.cookiejar
import ipaddress
import os
import socket
import urllib.error
import urllib.parse
import urllib.request
import zlib

VERSION = "0.11.5"

# Nur redaktionelle Hinweise zur Bedienung. Keine Laufzeitdaten übernehmen.
NEUIGKEITEN = [
    ("0.11.5", "14.12.2026", [
        "Zu erledigen: neuer Auftrag „UEVR: Qualität prüfen“ für PC-Spiele mit UEVR-Profil. Die Antwort zeigt erst eine Vorschau.",
        "Ist ein Profil laut Recherche gut oder mit Abstrichen spielbar, steht „VR per Mod“; Steuerung und Probleme stehen in den Einzelheiten.",
    ]),
    ("0.11.4", "14.12.2026", [
        "Schnellsuche: Strg+K (am Mac ⌘K) oder / öffnet von überall eine Suche über Sammlung und beide Wunschlisten. Enter führt zu den Einzelheiten.",
        "Die Lupe oben rechts öffnet sie ebenfalls. Die Legende „?“ erklärt die Tasten.",
    ]),
    ("0.11.3", "14.12.2026", [
        "Die README ist kurz. Einrichten, Ansichten und alle Versionen stehen in den Dateien unter docs/ im Repository.",
        "Scheitert das Vorrechnen der Ansichten, steht der Fehler einmal im Protokoll, statt still unterzugehen.",
    ]),
    ("0.11.2", "14.12.2026", [
        "Die letzte Karte der Einstellungen, „Betrieb“, zeigt den Zustand auf einen Blick: Speicher, Sicherungen, ruhende Quellen, letzte Abgleiche und Sperren.",
        "Ein Leistungstest misst mit einer erfundenen Sammlung in deiner Größe, ohne deine Daten anzufassen.",
    ]),
    ("0.11.1", "14.12.2026", [
        "Entscheidungen in der Sammlung („DE fehlt“ ignorieren, „Liste gilt“, „dieselbe Fassung“) sind deutlich schneller. Nur die betroffenen Zeilen werden neu geladen.",
        "Beschreibungen laden erst beim Aufklappen. Eine unveränderte Sammlung lädt der Browser nicht erneut.",
    ]),
    ("0.11.0", "14.12.2026", [
        "Deine Entscheidungen in der Sammlung stehen in einer eigenen Datei. Importe und Abgleiche können sie nicht mehr überschreiben.",
        "Sperrt eine Quelle den Abruf, ruht nur dieser Server 24 Stunden. Ein abgebrochener Abgleich setzt beim Zwischenstand fort.",
        "Das Tool sichert täglich, prüft die Sicherung monatlich und spielt sie auf Wunsch feldweise mit Vorschau ein.",
    ]),
    ("0.10.35", "14.12.2026", [
        "Bei Spielen mit mehreren Launchern zeigen die Einzelheiten abweichende Spielerzahlen und Spielmodi der jeweiligen Fassung.",
        "Mit aktivem LAN-Filter zählt jede passende Fassung. Die Sammlung zeigt an, welche LAN-Spielerzahl zu welchem Launcher gehört.",
    ]),
    ("0.10.34", "14.12.2026", [
        "Die Sammlung nutzt auch ausdrücklich eingetragenen Einzelspieler aus Playnite als Ersatzangabe. Die Quelle steht an der Spielerzahl.",
    ]),
    ("0.10.33", "14.12.2026", [
        "Bei unbekannter Spielerzahl und unbekanntem Spielmodus bleibt „max. Spieler“ leer. Ein belegter Einzelspielermodus erscheint als 1.",
    ]),
    ("0.10.32", "14.12.2026", [
        "Docker und Portainer können jetzt den Betriebszustand des VR-Navigators anzeigen. Dazu prüft der Dienst den Datenordner und einen aktivierten Zeitplan.",
    ]),
    ("0.10.31", "14.12.2026", [
        "Ein Klick auf die Versionsnummer in der Kopfzeile öffnet „Was ist neu?“.",
        "Nach einem Update weist die Startseite auf die neue Version hin. Mit „Gelesen“ blendest du den Hinweis in diesem Browser aus.",
    ]),
    ("0.10.29", "13.12.2026", [
        "Unter Sammlung → Alle kannst du Plattformen kombinieren, die Spielerzahl bis zehn filtern und ein Zufallsspiel aus den Treffern ziehen.",
        "Übereinstimmende PC-Spiele aus mehreren Launchern stehen in einer Zeile. Die Spieldetails führen zu den verfügbaren Launchern.",
        "In „Jetzt“ und auf der Wunschliste zählt für den Vergleich mit Meta das günstigste verfügbare PC-Angebot einschließlich Keyshops.",
    ]),
]

# Das Tool gibt sich immer als es selbst zu erkennen. Antwortet eine Quelle mit
# einer Sperre (403, 429) oder einer Prüfseite, hört es auf, statt sich zu tarnen.
USER_AGENT = f"vr-navigator/{VERSION} (privates Sammlungs-Tool)"
BLOCKED = (403, 429)


# Einzige Ausnahme von „nur öffentlich“ (0.7.3, Entscheidung 27.10.2026): die Sammlung des eShopKompass im
# eigenen Netz, nur diese eine Adresse, nur lesend, nur per Umgebungsvariable im Stack (nie aus der Oberfläche)
ESHOP_PATH = "/api/sammlung"


def eshop_url():
    """Adresse der Sammlung des eShopKompass aus ESHOP_URL (etwa http://eshop-kompass:8787), sonst ""."""
    base = os.environ.get("ESHOP_URL", "").strip().rstrip("/")
    p = urllib.parse.urlsplit(base)
    if p.scheme not in ("http", "https") or not p.hostname or p.username or p.password or p.query or p.fragment \
            or p.path not in ("", "/"):
        return ""
    return base + ESHOP_PATH


def eshop_link():
    """Adresse des eShopKompass für Links im Browser aus ESHOP_LINK (etwa http://server.home.arpa:8787), sonst ""."""
    base = os.environ.get("ESHOP_LINK", "").strip().rstrip("/")
    p = urllib.parse.urlsplit(base)
    return base if p.scheme in ("http", "https") and p.hostname and not (p.username or p.password or p.query or p.fragment) else ""


def blocked_target(url):
    """Grund, warum das Tool eine Adresse nicht abruft, sonst "". Abgerufen wird nur das
    öffentliche Internet: Eigene Links könnten sonst Geräte im Heimnetz oder
    den Server selbst ansprechen. Geprüft wird jede Adresse, die der Name ergibt; lässt er sich
    hier nicht auflösen (etwa hinter einem Proxy), entscheidet der Abruf selbst."""
    p = urllib.parse.urlsplit(str(url or ""))
    own = eshop_url()
    if own and str(url) == own:
        return ""
    if p.scheme not in ("http", "https"):
        return "nur http und https"
    if p.username or p.password:
        return "Adresse mit Zugangsdaten"
    try:
        port = p.port or (443 if p.scheme == "https" else 80)
        infos = socket.getaddrinfo(p.hostname or "", port, proto=socket.IPPROTO_TCP)
    except (OSError, ValueError, UnicodeError):
        return ""
    for info in infos:
        try:
            ip = ipaddress.ip_address(str(info[4][0]).split("%")[0])
        except ValueError:
            continue
        if not ip.is_global:
            return "Adresse nicht öffentlich"
    return ""


class _SafeRedirect(urllib.request.HTTPRedirectHandler):
    """Weiterleitungen nur ins öffentliche Internet."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        why = blocked_target(newurl)
        if why:
            raise urllib.error.URLError(f"Weiterleitung abgelehnt: {why}")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


_opener = urllib.request.build_opener(
    urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()), _SafeRedirect)


class FetchError(Exception):
    def __init__(self, url, status, detail=""):
        super().__init__(f"{status} bei {url} {detail}".strip())
        self.url, self.status = url, status


MAX_BODY = 20 << 20      # größte Antwort, gepackt und entpackt: Shopseiten haben unter 2 MB


def _inflate(raw, wbits):
    d = zlib.decompressobj(wbits)
    out = d.decompress(raw, MAX_BODY + 1)
    if len(out) > MAX_BODY:
        raise ValueError("Antwort zu groß")
    return out


def _decode(raw, enc):
    if enc == "gzip":
        return _inflate(raw, 16 + zlib.MAX_WBITS)
    if enc == "deflate":
        try:
            return _inflate(raw, zlib.MAX_WBITS)
        except zlib.error:
            return _inflate(raw, -zlib.MAX_WBITS)
    return raw


def request(url, ua=None, timeout=25, encoding="gzip, deflate", headers=None, data=None, raw=False):
    """HTTP GET (mit data POST, etwa IGDB) ohne Ausnahme: liefert Status, Text und Kopfdaten für die Diagnose.
    Mit raw (0.10.13, gepackte Datenbanken) stehen die Bytes unter „body“, der Text bleibt leer."""
    headers = {
        "User-Agent": ua or USER_AGENT,
        "Accept": "text/html,application/json;q=0.9,*/*;q=0.8",
        "Accept-Language": "de-DE,de;q=0.9,en;q=0.7",
        "Accept-Encoding": encoding,
        **(headers or {}),
    }
    want_raw = raw
    req = urllib.request.Request(url, headers=headers, data=data)
    out = {"url": url, "status": 0, "text": "", "enc": "", "server": "", "error": ""}
    out["error"] = blocked_target(url)
    if out["error"]:
        return out
    try:
        try:
            resp = _opener.open(req, timeout=timeout)
        except urllib.error.HTTPError as e:
            resp = e                      # Fehlerseiten haben auch einen Inhalt
        with resp:
            raw = resp.read(MAX_BODY + 1)
            if len(raw) > MAX_BODY:
                raise ValueError("Antwort zu groß")
            out["status"] = getattr(resp, "status", None) or resp.getcode()
            out["enc"] = (resp.headers.get("Content-Encoding") or "").lower()
            out["server"] = resp.headers.get("Server") or ""
            out["final"] = resp.geturl() if hasattr(resp, "geturl") else url   # nach Umleitungen (0.7.2, Diagnose)
            out["etag"] = resp.headers.get("ETag") or ""                       # 0.10.28: für If-None-Match
            if out["enc"] not in ("", "identity", "gzip", "deflate") and encoding != "identity":
                return request(url, ua, timeout, "identity", headers, data, want_raw)   # z. B. Brotli
            if want_raw:
                out["body"] = _decode(raw, out["enc"])
                return out
            charset = resp.headers.get_content_charset() or "utf-8"
            out["text"] = _decode(raw, out["enc"]).decode(charset, errors="replace")
    except Exception as e:                # Zeitüberschreitung, DNS, TLS
        out["error"] = str(e)[:160]
    return out


def fetch(url, timeout=25, ua=None, headers=None, data=None, raw=False, meta=None):
    """HTTP GET (mit data POST), gibt Text zurück, mit raw die Bytes. Wirft FetchError mit Statuscode.
    Mit meta (ein Dict, 0.10.28) stehen danach Status und ETag darin, etwa 304 nach If-None-Match."""
    r = request(url, ua, timeout, headers=headers, data=data, raw=raw) if raw else request(url, ua, timeout, headers=headers, data=data)
    if r["error"]:
        raise FetchError(url, 0, r["error"])
    if r["status"] >= 400:
        raise FetchError(url, r["status"])
    if meta is not None:
        meta.update(status=r["status"], etag=r.get("etag") or "")
    return r.get("body", b"") if raw else r["text"]


def challenge(text):
    """Prüfseite statt Inhalt (Cloudflare „Just a moment…“), sonst "". Das Hintergrundskript
    „challenge-platform“ allein genügt nicht: Es steht auch in normalen Seiten."""
    t = str(text or "")[:200_000]
    if "cf_chl_opt" in t or "<title>Just a moment" in t:
        return "Prüfseite von Cloudflare"
    return ""
