"""Flat-to-VR (0.10.28): VR-Ports aus dem Flat2VR Index und UEVR-Profile aus dem UEVR Hub, ohne Netz.

Flat2VR Index: eine Datei je Port, gesammelt in data/ports.json (CC0 1.0). Ein Port ist ein eigener VR-Mod, ein
Source-Port mit VR oder ein Profil für ein VR-Werkzeug, mit Stand (alpha bis stable, aufgegeben), Plattform
(PCVR, Quest ohne PC, beides), Steuerung und Version.
UEVR Hub: repo.json mit allen gesammelten UEVR-Profilen (dieselbe Datei lädt die Seite des Hubs). Ein Profil
heißt nur „es gibt eines“, nicht „es läuft gut“; deshalb steht es als Hinweis da (gestrichelt).

Beide Dateien nennen keine Steam-ID. Zugeordnet wird deshalb vorsichtig über den Namen (`assign`):
- ein Zusatz in Klammern muss passen: ein Jahr gegen das Erscheinungsjahr, ein System („GameCube“) gegen das
  System des Spiels, alles andere („Remake“) nur gegen einen Namen, der ihn auch trägt;
- ohne Systemzusatz nur Spiele der Sammlung PC;
- passen zwei Spiele desselben Systems zum selben Namen, bekommt keines den Eintrag; ab 0.11.9 außer es ist dasselbe Spiel
  in mehreren Launchern (`same_game`, wie collection.group_pc);
- Spiele mit eingebautem VR bekommen keinen.
Ab 0.11.9 kommen ähnliche Namen, die so nicht zugeordnet werden, als Vorschlag unter „Zu erledigen“ (`assign` mit near);
deine Entscheidung „passt“ oder „falsch“ liegt am Spiel in eingaben.json (`f2vr_ok`).
Abgerufen in sync._flat2vr; die Dateien flat2vr.json und uevr.json liegen im Datenordner, die Sammlung bleibt unberührt.
"""
import html
import json
import re
from urllib.parse import parse_qs, urlparse

from . import titles

V = 2                       # 2 (0.11.11): Ports mit den Systemen, die ihre Dateien verlangen (`needs`)
PORTS = "https://raw.githubusercontent.com/jrejaud/awesome-flat2vr/HEAD/data/ports.json"
PORTS_HOME = "https://github.com/jrejaud/awesome-flat2vr"
PORTS_NAME = "Flat2VR Index"
UEVR = "https://raw.githubusercontent.com/uevr-profiles/repo/main/repo.json"
UEVR_HOME = "https://uevr-profiles.github.io/"
UEVR_NAME = "UEVR Hub"
PORTS_FILE = "flat2vr.json"
UEVR_FILE = "uevr.json"
# 0.11.12: VRMods-List (github.com/RototRobot/VRMods-List, CC BY 4.0): nur als Seite für GitHub Pages, gelesen aus dem Repository
VRML = "https://raw.githubusercontent.com/RototRobot/VRMods-List/master/index.html"
VRML_HOME = "https://rototrobot.github.io/VRMods-List/"
VRML_NAME = "VRMods-List"
VRML_FILE = "vrmods.json"
MIN_VRML = 100
MIN_PORTS = 20              # weniger Einträge heißt: die Datei sah anders aus, alte Liste behalten
MIN_UEVR = 50
REMOVED_KEEP = 50           # so viele entfernte Einträge bleiben zum Nachsehen

CATS = {"mod": "VR-Mod", "source-port": "Source-Port", "profile": "Profil"}
PLATS = {"pcvr": "PCVR", "standalone": "Quest ohne PC", "both": "PCVR und Quest ohne PC"}
CTLS = {"6dof": "Bewegungssteuerung (6DOF)", "3dof": "3DOF", "gamepad": "Gamepad", "mixed": "gemischt"}
STATES = {"alpha": "Alpha", "beta": "Beta", "stable": "stabil", "abandoned": "aufgegeben"}
_YEAR_PC = re.compile(r"(?i)^(19[7-9]\d|20[0-4]\d)(?:\s+pc(?:\s+port)?)?$")     # „1999“, „2002 PC“, „2024 PC port“
_QUAL = re.compile(r"^(.*\S)\s*\(([^()]+)\)\s*$")
# 0.11.11: welches System die Dateien eines Source-Ports verlangen, aus „required_files“ (Namen wie in collection.SYSTEMS).
# Dateiendungen und Produktcodes zählen mit („.z64“, „SCUS-94…“ ist PS1); eine Erwähnung reicht, Zahlen werden nicht geraten.
_NEEDS = [(n, re.compile(p, re.I)) for n, p in (
    ("N64", r"\bn64\b|nintendo 64|\.[zvn]64\b"),
    ("SNES", r"\bsnes\b|super nintendo|super famicom|\.sfc\b|\.smc\b"),
    ("NES", r"\bnes\b|\.nes\b|\bfamicom\b"),
    ("GBA", r"\bgba\b|game ?boy advance"),
    ("GBC", r"\.gbc\b|\bgbc\b|game ?boy colou?r"),
    ("GB", r"\.gb\b|\.gb/|game ?boy(?! advance| colou?r)"),
    ("3DS", r"\b3ds\b"),
    ("DS", r"\bnds\b|nintendo ds\b"),
    ("GameCube", r"gamecube|\.gcm\b"),
    ("Wii U", r"\bwii ?u\b"),
    ("Wii", r"\bwii\b(?! ?u\b)|\.wbfs\b"),
    ("Switch", r"\bswitch\b|\.nsp\b|\.xci\b"),
    ("PS1", r"\bps ?1\b|\bpsx\b|playstation(?! ?[2-5])|\b(?:scus-94|slus[-_]0|sces-0)"),
    ("PS2", r"\bps ?2\b|playstation ?2|\b(?:scus-97|slus[-_]2|sces-5)"),
    ("PSP", r"\bpsp\b|\bucus-"),
    ("PS4", r"\bps ?4\b|\bcusa\d"),
    ("Xbox 360", r"xbox 360"),
    ("Xbox", r"\bxbox\b(?! ?(?:360|one|series))|\.xiso\b|\.xbe\b"),
    ("Dreamcast", r"dreamcast"),
    # 0.11.12: Automaten (MAME, NAOMI, Model 2 …); solche Spiele führt die Sammlung nicht, es gibt also nie einen Vorschlag
    ("Arcade", r"\bmame\b|\bnaomi\b|\barcade\b|model 2|lindbergh|chihiro"))]
# „on a PC“ oder „a Windows PC is needed“ heißt nur, dass zum Einrichten ein PC nötig ist, nicht die PC-Fassung
_NEEDS_PC = re.compile(r"(?i)\bsteam\b|\bgog\b|(?<!on a )(?<!windows )\bpc\b|\bdos\b|epic games|\bwindows (?:copy|install)|\.wad\b|\biwads?\b")
_BUNDLED = re.compile(r"(?i)^\s*none\b")


def needs(text):
    """Systeme, deren Spieldateien ein Port verlangt (aus „required_files“), und ob es die PC-Fassung sein kann."""
    t = str(text or "")
    found = [n for n, rx in _NEEDS if rx.search(t)]
    return found, bool(_NEEDS_PC.search(t)), bool(_BUNDLED.search(t))


def _https(u):
    """Nur https-Links mit Host; alles andere wird leer (kein javascript:, keine Adressen mit Zugangsdaten)."""
    u = str(u or "").strip()
    try:
        p = urlparse(u)
    except ValueError:
        return ""
    return u[:500] if p.scheme == "https" and p.hostname and not p.username and not p.password else ""


def _s(v, n=120):
    return " ".join(str(v or "").split())[:n]


def _date(v):
    v = str(v or "")[:10]
    return v if re.match(r"^\d{4}-\d{2}-\d{2}$", v) else ""


def parse_ports(text):
    """Knappe Ports aus data/ports.json; None, wenn die Datei kein Liste von Ports ist."""
    try:
        d = json.loads(text or "")
    except ValueError:
        return None
    if not isinstance(d, list):
        return None
    out = []
    for p in d:
        if not isinstance(p, dict) or not isinstance(p.get("games"), list) or not _s(p.get("name")):
            continue
        games = [_s(g, 160) for g in p["games"] if isinstance(g, str) and _s(g)]
        slug = re.sub(r"[^a-z0-9-]", "", str(p.get("slug") or "").lower())[:80] or titles.norm(p["name"]).replace(" ", "-")
        if not games:
            continue
        bugs = [_s(b, 160) for b in (p.get("known_bugs") or []) if isinstance(b, str) and _s(b)]
        sysn, pc, bundled = needs(p.get("required_files"))
        out.append({"sys": sysn, "pcreq": pc, "bundled": bundled,"slug": slug, "name": _s(p["name"]), "games": games[:8],
                    "cat": p.get("category") if p.get("category") in CATS else "",
                    "plat": p.get("platform") if p.get("platform") in PLATS else "",
                    "ctl": p.get("controls") if p.get("controls") in CTLS else "",
                    "st": p.get("status") if p.get("status") in STATES else "",
                    "ver": _s(p.get("version"), 40), "vdate": _date(p.get("version_date")),
                    "dl": _https(p.get("download_url")), "src": _https(p.get("source_url")), "home": _https(p.get("homepage")),
                    "by": [_s(a.get("name"), 60) for a in (p.get("authors") or []) if isinstance(a, dict) and _s(a.get("name"))][:3],
                    "price": _s(p.get("price"), 80), "bugs": bugs[:5], "bugs_n": len(bugs),
                    "hs": [_s(h, 40) for h in (p.get("headsets") or []) if isinstance(h, str)][:6],
                    "chk": _date(p.get("last_checked"))})
    return out


_VRML_ITEM = re.compile(r'<div class="game-item"\s+data-tags="([^"]*)"')


def _span(block, cls):
    m = re.search(r'<span class="%s">(.*?)</span>' % cls, block, re.S)
    return _s(html.unescape(re.sub(r"<[^>]+>", " ", m.group(1)))) if m else ""


def parse_vrmods(text):
    """VR-Mods der VRMods-List (0.11.12) im Aufbau der Ports (`parse_ports`), mit from "vrml": je Karte Spiel, Mod und
    Ersteller („BetterVR by …“), Link, Steuerung (motion: Bewegungssteuerung, 3dof), Komfort (1 bis 3), Perspektive.
    Werkzeuge („tool“, etwa Injektoren) stehen für kein Spiel und fallen weg; Emulatoren nennen kein System und zählen
    wie Source-Ports ohne erkennbares System (nur Vorschlag). None, wenn die Seite keine Karten hat."""
    t = str(text or "")
    starts = [(m.start(), m.group(1)) for m in _VRML_ITEM.finditer(t)]
    if not starts:
        return None
    out, seen = [], set()
    for i, (pos, tags) in enumerate(starts):
        block = t[pos:starts[i + 1][0] if i + 1 < len(starts) else len(t)]
        tags = {x.casefold() for x in tags.split()}
        game, sub = _span(block, "title-main"), _span(block, "title-sub")
        if not game or "tool" in tags or ("emulator" in tags and not tags & {"1st", "3rd"}):
            continue
        m = re.match(r"(?i)^(.*?)\s*\bby\s+(.+)$", sub)
        mod, by = (m.group(1).strip(" -,"), m.group(2).strip()) if m else (sub, "")
        link = re.search(r'<a href="([^"]+)"', block)
        comfort = re.match(r"\s*([123])\b", _span(block, "data-comfort"))
        slug = "vrml-" + "-".join((titles.norm(game) + " " + titles.norm(by or mod)).split())[:75]
        if slug in seen:
            continue
        seen.add(slug)
        out.append({"slug": slug, "name": mod or "VR-Mod", "games": [_s(game, 160)], "from": "vrml",
                    "cat": "source-port" if "emulator" in tags else "mod", "plat": "pcvr",
                    "ctl": "6dof" if tags & {"motion", "6dof"} else "3dof" if "3dof" in tags else "",
                    "st": "", "ver": "", "vdate": "", "dl": "", "src": "", "home": _https(html.unescape(link.group(1))) if link else "",
                    "by": [_s(by, 60)] if by and by.casefold() not in ("me", "the community") else [], "price": "", "bugs": [], "bugs_n": 0,
                    "hs": [], "chk": "", "sys": [], "pcreq": False, "bundled": False,
                    "comfort": int(comfort.group(1)) if comfort else 0,
                    "persp": [p for p in ("1st", "3rd") if p in tags], "uevr": "uevr" in tags})
    return out


def load_ports(load):
    """Alle Einträge im Aufbau der Ports: Flat2VR Index und ab 0.11.12 die VRMods-List. load: store.load_json."""
    return (((load(PORTS_FILE, {}) or {}).get("ports") or [])
            + ((load(VRML_FILE, {}) or {}).get("mods") or []))


def _profile_dir(p):
    """Ordner des Profils im Repository des Hubs (zum Ansehen), aus dem Link der Download-Hilfe."""
    try:
        u = (parse_qs(urlparse(str(p.get("downloadUrl") or "")).query).get("url") or [""])[0]
    except ValueError:
        return ""
    return u if re.match(r"^https://github\.com/uevr-profiles/repo/tree/main/[\w/-]{1,120}$", u) else ""


def parse_uevr(text):
    """UEVR-Profile je Spiel zusammengefasst: Zahl, 6DOF oder 3DOF, Bewegungssteuerung, jüngstes Datum, Autoren und
    der Ordner des jüngsten Profils. None, wenn die Datei keine Liste ist."""
    try:
        d = json.loads((text or "").lstrip("﻿"))
    except ValueError:
        return None
    if not isinstance(d, list):
        return None
    games = {}
    for p in d:
        if not isinstance(p, dict) or not _s(p.get("gameName")):
            continue
        name = _s(p["gameName"], 160)
        k = titles.norm(name)
        if not k:
            continue
        tags = {str(t).strip().casefold() for t in (p.get("tags") or []) if isinstance(t, str)}
        date = _date(p.get("modifiedDate") or p.get("createdDate") or "")
        g = games.setdefault(k, {"name": name, "n": 0, "dof": "", "mc": False, "date": "", "by": [], "dir": ""})
        g["n"] += 1
        if "6dof" in tags:
            g["dof"] = "6dof"
        elif "3dof" in tags and not g["dof"]:
            g["dof"] = "3dof"
        g["mc"] = g["mc"] or "motion controls" in tags
        a = _s(p.get("authorName"), 60)
        if a and a not in g["by"] and len(g["by"]) < 3:
            g["by"].append(a)
        if date >= g["date"]:
            g["date"] = date
            g["dir"] = _profile_dir(p) or g["dir"]
    return sorted(games.values(), key=lambda g: titles.norm(g["name"]))


def _split(name, sys_of):
    """(Name ohne Zusatz, Art des Zusatzes, Wert): Art "" ohne Zusatz, "year", "sys" oder "exact" (der Zusatz
    gehört zum Namen, etwa „Remake“; Wert ist dann der Zusatz)."""
    m = _QUAL.match(name)
    if not m:
        return name, "", ""
    q = m.group(2).strip()
    if q.casefold() in ("pc", "windows", "pc port"):
        return m.group(1), "", ""
    y = _YEAR_PC.match(q)
    if y:
        return m.group(1), "year", y.group(1)
    s = sys_of(q) if sys_of else ""
    if s and s != "PC":
        return m.group(1), "sys", s
    return name, "exact", q


def _wants(names, sys_of):
    """Je Name einer Quelle (mit „ / “ getrennte Spiele einzeln) die Bedingung zum Zuordnen: (Schlüssel, System, Jahr,
    Name ohne Zusatz, Zusatz); die letzten beiden nur bei einem Zusatz, der zum Namen gehört (für ähnliche Namen)."""
    out = []
    for n in names:
        for part in re.split(r"\s+/\s+", n):
            base, kind, val = _split(part.strip(), sys_of)
            k = titles.norm(base)
            if k:
                bare = titles.norm(_QUAL.match(base).group(1)) if kind == "exact" else ""
                out.append((k, val if kind == "sys" else "PC", val if kind == "year" else "", bare, val if kind == "exact" else ""))
    return out


# 0.11.9: Zusätze am Ende eines Namens, die nur eine Fassung unterscheiden (nach titles.norm). Ein Name, der sich nur
# darin unterscheidet, wird nie von allein zugeordnet, sondern unter „Zu erledigen“ vorgeschlagen.
_EDITION = re.compile(r"(?:\s+(?:\d+(?:st|nd|rd|th)\s+)?(?:anniversary\s+edition|game of the year|goty|definitive|enhanced|complete|special|deluxe|gold|"
                      r"ultimate|directors cut|remastered|remaster|remake|redux|hd)(?:\s+edition)?|\s+edition)+$")


def core(k):
    """Name (nach titles.norm) ohne Fassungszusatz am Ende: „foo game of the year edition“ wird „foo“. Bleibt nichts
    Sinnvolles übrig (unter drei Zeichen), gilt der Name selbst."""
    c = _EDITION.sub("", k).strip()
    return c if len(c) >= 3 else k


SAME_YEARS = 3              # 0.11.12: so weit dürfen die Jahre zweier Launcher auseinander liegen (Early Access, späterer Start)


def _year(h):
    y = str(h.get("year") or "")[:4]
    return int(y) if y.isdigit() else None


def _far(year, h, gap=1):
    """Jahr der Quelle und Jahr des Spiels sind beide bekannt und liegen mehr als gap Jahre auseinander."""
    y = _year(h)
    return bool(year) and y is not None and abs(int(year) - y) > gap


def same_game(hits):
    """Mehrere Spiele mit demselben Namen sind dasselbe Spiel in mehreren Launchern (wie collection.group_pc): jedes aus
    einem anderen Laden, keine zwei IGDB-Kennungen und, ab 0.11.12, Jahre höchstens SAME_YEARS auseinander (die Läden
    nennen oft verschiedene Starttermine; ein Spiel und seine Neuauflage gleichen Namens liegen meist weiter auseinander)."""
    years = [y for y in (_year(h) for h in hits) if y is not None]
    return (len({h.get("store") or "" for h in hits}) == len(hits)
            and len({str(h.get("ig")) for h in hits if h.get("ig")}) <= 1
            and (not years or max(years) - min(years) <= SAME_YEARS))


def near_id(field, val):
    """Kennung eines Eintrags für die Entscheidung zu einem ähnlichen Namen: Port nach Slug, UEVR nach Spielname."""
    return "p:" + val["slug"] if field == "ports" else "u:" + titles.norm(val["name"])


def assign(items, ports, uevr, sys_of=None, near=None):
    """Ports und UEVR-Profile zu Spielen der Sammlung. items: Dicts mit key, names (Name, Steam- und IGDB-Name),
    system, year, vr (eingebautes VR), ab 0.11.9 store, ig (IGDB-Kennung) und ok (deine Entscheidungen zu ähnlichen
    Namen: {near_id: True/False}). Ergebnis: {key: {"ports": [...], "uevr": {...}}} und die Zahl der Namen, die mehr
    als ein Spiel trafen (nicht zugeordnet).

    near: eine Liste, in die ähnliche Namen kommen, die der Abgleich bewusst nicht zuordnet (0.11.9): ein Zusatz, der
    nicht passt („Remake“, ein anderes Jahr), ein Fassungszusatz nur auf einer Seite („Definitive Edition“) oder ein
    Name, der zu mehreren verschiedenen Spielen passt. Mit „passt“ (ok True) bekommt das Spiel den Eintrag, mit „falsch“
    (False) kommt der Vorschlag nicht wieder."""
    idx, cidx = {}, {}
    for it in items:
        sysname = it.get("system") or "PC"
        for k in {titles.norm(n) for n in it.get("names") or [] if n}:
            if k:
                idx.setdefault((sysname, k), []).append(it)
                c = core(k)
                if c != k:
                    cidx.setdefault((sysname, c), []).append(it)
    out, amb, cands = {}, set(), []

    def place(it, field, val):
        slot = out.setdefault(it["key"], {})
        if field == "ports":
            if all(p["slug"] != val["slug"] for p in slot.get("ports", [])):
                slot.setdefault("ports", []).append(val)
        else:
            slot.setdefault("uevr", val)

    def put(want, field, val):
        k, sysname, year, bare, qual = want
        hits = idx.get((sysname, k)) or []
        if year:
            fit = [h for h in hits if str(h.get("year") or "") == year]
            if not fit:
                # 0.11.12: liegen die Jahre weiter auseinander, ist es meist eine Neuauflage: kein Vorschlag
                cands.extend((h, field, val, f"laut Quelle von {year}, dein Spiel " + (f"von {h['year']}" if h.get("year") else "ohne Jahr"))
                             for h in hits if not _far(year, h))
            hits = fit
        if len(hits) > 1 and not same_game(hits):
            amb.add((sysname, k))
            cands.extend((h, field, val, f"der Name passt zu {len(hits)} Spielen") for h in hits)
            return
        if not hits:
            if bare:
                cands.extend((h, field, val, f"Zusatz „{qual}“") for h in idx.get((sysname, bare)) or [])
            c = core(k)
            seen = set()
            for h in (idx.get((sysname, c)) or [] if c != k else []) + (cidx.get((sysname, k)) or []) + (cidx.get((sysname, c)) or [] if c != k else []):
                if h["key"] not in seen and not _far(year, h):
                    seen.add(h["key"])
                    cands.append((h, field, val, "ähnlicher Name (andere Fassung)"))
            return
        for h in hits:
            if not h.get("vr"):
                place(h, field, val)

    nidx = {}       # 0.11.11: Spiele außer PC nach Namen, für Source-Ports ohne erkennbares System
    for (sysname, k), its in idx.items():
        if sysname != "PC":
            nidx.setdefault(k, []).extend(its)
    for p in ports or []:
        for w in _wants(p["games"], sys_of):
            src_port = w[1] == "PC" and p.get("cat") == "source-port"
            # 0.11.11: verlangt ein Source-Port nur die Dateien einer Konsole, gilt er nicht für die PC-Fassung
            if not (src_port and p.get("sys") and not p.get("pcreq")):
                put(w, "ports", p)
            if not src_port:
                continue
            # 0.11.11: ohne Systemzusatz im Namen verlangen Source-Ports oft die Dateien einer Konsole („N64 ROM“); dann
            # gilt der Name auch für die Spiele dieses Systems. Nennt der Index kein System und keine PC-Fassung, kommen
            # gleichnamige Spiele anderer Systeme nur als Vorschlag
            for sysname in p.get("sys") or []:
                put((w[0], sysname) + w[2:], "ports", p)
            if not p.get("sys") and not p.get("pcreq") and not p.get("bundled"):
                cands.extend((h, "ports", p, "System laut Index unklar") for h in nidx.get(w[0]) or [] if not _far(w[2], h))
    for g in uevr or []:
        for w in _wants([g["name"]], sys_of):
            if w[1] == "PC":
                put(w, "uevr", g)
    listed = set()
    for it, field, val, why in cands:
        if it.get("vr"):
            continue
        slot, nid = out.get(it["key"]) or {}, near_id(field, val)
        if (field == "ports" and any(p["slug"] == val["slug"] for p in slot.get("ports", []))) or (field == "uevr" and slot.get("uevr")):
            continue
        ok = (it.get("ok") or {}).get(nid)
        if ok is True:
            place(it, field, val)
        elif ok is None and near is not None and (it["key"], nid) not in listed:
            listed.add((it["key"], nid))
            near.append({"key": it["key"], "name": next((n for n in it.get("names") or [] if n), ""), "system": it.get("system") or "PC",
                         "id": nid, "kind": field, "src": val["name"], "why": why,
                         "store": it.get("store") or "", "year": it.get("year") or "", "ig": it.get("ig") or "",
                         "url": (val.get("home") or val.get("dl") or PORTS_HOME) if field == "ports" else (val.get("dir") or UEVR_HOME)})
    return out, len(amb)


def row_ports(ports):
    """Was die Oberfläche je Port braucht (ohne Spieleliste und Autorenlinks)."""
    keep = ("slug", "name", "cat", "plat", "ctl", "st", "ver", "vdate", "dl", "src", "home", "by", "price", "bugs", "bugs_n", "chk", "sys",
            "from", "comfort", "persp")
    return [{k: p.get(k) for k in keep} for p in ports]


def removed(old, new, key):
    """Einträge aus old, die in new fehlen (key: Feld, das sie unterscheidet)."""
    have = {x.get(key) for x in new or []}
    return [x for x in old or [] if x.get(key) not in have]
