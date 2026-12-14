"""VR-Platzbedarf (0.11.7): Spielfläche (im Sitzen, im Stehen, Roomscale) und Mindestfläche, ohne Netz.

Nur dokumentierte Angaben, keine Schätzung:
- PCGamingWiki, Vorlage „VR support“, Felder „play area seated“, „play area standing“, „play area room-scale“
  (true, limited, false); gelesen mit den übrigen VR-Feldern in mods.pcgw.
- Steam-Details (appdetails): die Zeile „VR Support“ („VR-Unterstützung“) der Systemanforderungen nennt oft die Art
  („Room Scale … required“, „Seated or Standing“) und eine Mindestfläche; die Beschreibung des Spiels nennt eine
  Mindestfläche fast nur zusammen mit „play area“ oder „room scale“. Gelesen in prices.steam_details.
Aus freiem Text Gelesenes ist abgeleitet und steht in der Oberfläche violett; PCGamingWiki ist ein Feld je Art.
"""
import html
import re

MODES = ("sit", "stand", "room")
LABEL = {"sit": "im Sitzen", "stand": "im Stehen", "room": "Roomscale"}
PCGW_FIELDS = {"play area seated": "sit", "play area standing": "stand", "play area room-scale": "room"}

_NUM = r"(\d{1,2}(?:[.,]\d{1,2})?)"
_UNIT = r"\s*(m\b|meters?\b|metres?\b|meter\b|ft\b|feet\b|foot\b|'|′)?"
_DIMS = re.compile(_NUM + _UNIT + r"\s*(?:x|×|by|\*)\s*" + _NUM + _UNIT, re.I)
# Nur Sätze, die von der Spielfläche reden; sonst ist „2 x 2“ alles Mögliche
_AREA_WORDS = re.compile(r"(?i)play\s*area|play\s*space|playspace|room[\s-]?scale|tracking\s*(?:area|space)|"
                         r"spielfläche|spielbereich|raumgröße|freie fläche|space of|space required")
_ROOM = re.compile(r"(?i)room[\s-]?scale|raumskal")
_SIT = re.compile(r"(?i)\bseated\b|\bsitting\b|\bsitzend|\bim sitzen\b|\bsitzen\b")
_STAND = re.compile(r"(?i)\bstanding\b|\bstehend|\bim stehen\b|\bstehen\b")
_ONLY = re.compile(r"(?i)room[\s-]?scale\s+(?:is\s+)?(?:only|required|needed|mandatory)|"
                   r"(?:requires?|required|only)\s+(?:a\s+)?room[\s-]?scale|room[\s-]?scale[^;!?]{0,50}\b(?:required|erforderlich)|"
                   r"nur\s+roomscale|roomscale\s+(?:ist\s+)?(?:nötig|erforderlich|pflicht)")


# „kein Roomscale nötig“, „no room-scale“, „room-scale not required“: verneint, zählt weder als Art noch als Pflicht
_NEG = re.compile(r"(?i)\b(?:kein\w*|ohne|nicht|no|not|without)\s+(?:\w+\s+){0,2}room[\s-]?scale\w*(?:\s+(?:nötig|erforderlich|required|needed))?|"
                  r"room[\s-]?scale\w*\s+(?:ist\s+|is\s+)?(?:nicht|not)\s+(?:nötig|erforderlich|required|needed|necessary)")


def _txt(v):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", str(v or ""))).split())


def _m(x, unit):
    v = float(x.replace(",", "."))
    if unit and unit.lower() in ("ft", "feet", "foot", "'", "′"):
        v *= 0.3048
    return round(v, 1)


def area(text):
    """Mindestfläche [Breite, Tiefe] in Metern aus einem Satz über die Spielfläche, sonst None. Ohne Einheit an beiden
    Zahlen zählt der Treffer nicht; Werte außerhalb von 0,5 bis 10 m auch nicht."""
    for s in re.split(r"(?<=[.!?;])\s+|\n", text or ""):
        if not _AREA_WORDS.search(s):
            continue
        for m in _DIMS.finditer(s):
            a, ua, b, ub = m.groups()
            unit = ua or ub
            if not unit:
                continue
            w, d = _m(a, ua or ub), _m(b, ub or ua)
            if 0.5 <= w <= 10 and 0.5 <= d <= 10:
                return sorted([w, d], reverse=True)
    return None


def _vr_line(req):
    """Die Zeile „VR Support:“ / „VR-Unterstützung:“ der Systemanforderungen als Text."""
    for part in re.split(r"(?i)<li>|<br\s*/?>|\n", str(req or "")):
        t = _txt(part)
        if re.match(r"(?i)(vr[\s-]*support|vr[\s-]*unterstützung)\s*:", t):
            return t
    return ""


def from_steam(d):
    """Aus einem appdetails-Datensatz (data): {"m": [...], "only": bool, "area": [w, d]} oder None. Die Arten nur aus der
    VR-Zeile der Anforderungen; „nur Roomscale“ auch aus der Beschreibung."""
    reqs = [d.get(k) for k in ("pc_requirements", "mac_requirements", "linux_requirements")]
    lines = [x for r in reqs if isinstance(r, dict) for x in (_vr_line(r.get("minimum")), _vr_line(r.get("recommended"))) if x]
    desc = _txt(d.get("about_the_game") or d.get("detailed_description") or "")
    line = _NEG.sub(" ", " ".join(dict.fromkeys(lines)))
    desc = _NEG.sub(" ", desc)
    modes = [k for k, rx in (("sit", _SIT), ("stand", _STAND), ("room", _ROOM)) if rx.search(line)]
    only = bool(_ONLY.search(line) or _ONLY.search(desc))
    if only:
        modes = ["room"]
    a = area(line) or area(desc)
    if not modes and not a:
        return None
    out = {"m": modes, "only": only}
    if a:
        out["area"] = a
    return out


def from_pcgw(fields):
    """Aus den Feldern der Vorlage „VR support“: {"m": [...], "no": [...]} oder None. „limited“ zählt als ja."""
    val = lambda k: str(fields.get(k, "")).strip().casefold()
    yes = [m for k, m in PCGW_FIELDS.items() if val(k) in ("true", "limited")]
    no = [m for k, m in PCGW_FIELDS.items() if val(k) == "false"]
    if not yes and not no:
        return None
    return {"m": yes, "no": no}


def from_text(text):
    """Aus dem Feld „komfort“ einer Recherche (0.11.8, für Meta-Titel ohne Steam-Angabe): {"m": [...], "only": bool,
    "area": [w, d]} oder None. Die Recherche nennt ihre Quellen (meist die Spielmodi im Meta Store laut VRDB)."""
    t = _NEG.sub(" ", " ".join(str(text or "").split()))
    modes = [k for k, rx in (("sit", _SIT), ("stand", _STAND), ("room", _ROOM)) if rx.search(t)]
    only = bool(_ONLY.search(t))
    if only:
        modes = ["room"]
    a = area(t)
    if not modes and not a:
        return None
    out = {"m": modes, "only": only}
    if a:
        out["area"] = a
    return out


def merge(pcgw=None, steam=None, research=None):
    """Spielfläche für eine Zeile: PCGamingWiki vor Steam bei den Arten (ein Feld je Art), die Mindestfläche von Steam.
    {"m": [...], "area": [w, d], "src": "…", "der": True wenn nur aus Steam-Text, "doubt": "…"} oder None."""
    pc = pcgw if isinstance(pcgw, dict) and pcgw.get("m") else None
    st = steam if isinstance(steam, dict) and (steam.get("m") or steam.get("area")) else None
    rs = research if isinstance(research, dict) and (research.get("m") or research.get("area")) else None
    if not pc and not (st and st.get("m")) and rs:
        # 0.11.8: nur die Recherche nennt die Arten (Meta-Titel); eine Mindestfläche von Steam gilt weiter vor ihr
        out = {"m": [m for m in MODES if m in rs.get("m", [])], "src": "Recherche", "der": True}
        if rs.get("only"):
            out["only"] = True
        if st and st.get("area"):
            out.update(area=st["area"], asrc="Steam")
        elif rs.get("area"):
            out.update(area=rs["area"], asrc="Recherche")
        return out
    if not pc and not st:
        return None
    out = {}
    if pc:
        out.update(m=[m for m in MODES if m in pc["m"]], src="PCGamingWiki")
        if st and st.get("m") and set(st["m"]) != set(out["m"]):
            out["doubt"] = "Steam: " + ("nur Roomscale" if st.get("only") else ", ".join(LABEL[m] for m in MODES if m in st["m"]))
    elif st.get("m"):
        out.update(m=[m for m in MODES if m in st["m"]], src="Steam", der=True)
        if st.get("only"):
            out["only"] = True
    else:
        out["m"] = []
    if st and st.get("area"):
        out["area"] = st["area"]
        out["asrc"] = "Steam"
    return out


def label(p):
    """Kurzer Text, etwa „im Sitzen, im Stehen, Roomscale · mind. 2 × 2 m“ (für Tests und Protokoll)."""
    if not p:
        return ""
    t = ", ".join(LABEL[m] for m in MODES if m in (p.get("m") or []))
    if p.get("area"):
        a = " × ".join(f"{x:g}".replace(".", ",") for x in p["area"])
        t = (t + " · " if t else "") + f"mind. {a} m"
    return t
