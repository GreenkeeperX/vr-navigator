"""Titel: Namen vergleichen, Kennungen aus Links lesen, Meta- und Steam-Einträge zusammenführen.

Ein Titel ist ein Eintrag mit bis zu zwei Kennungen: der Meta-ID (Quest Store) und der
Steam-App-ID. Gleiche Kennung oder gleicher Name heißt gleicher Titel. Was der Name nicht
sicher trifft, korrigierst du in der Oberfläche, indem du eine Kennung einträgst; trägt ein
anderer Titel sie schon, werden beide zusammengeführt.
"""
import functools
import re
import unicodedata
import urllib.parse
from datetime import datetime, timedelta, timezone


def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@functools.lru_cache(maxsize=50000)
def norm(title):
    """Titel zum Vergleichen: ohne ™ ®, Akzente, Satzzeichen und Groß-/Kleinschreibung."""
    t = re.sub(r"[™®©]", "", str(title or ""))
    t = re.sub(r"[̀-ͯ]", "", unicodedata.normalize("NFKD", t))
    t = unicodedata.normalize("NFKC", t).casefold()
    # Typografische Apostrophe: „Rover’s“ und „Rover's“ sind derselbe Titel
    t = t.replace("’", "").replace("'", "")
    return " ".join(re.sub(r"[^\w]+", " ", t).split())


# 0.11.48: Zusätze, die nur eine Fassung desselben Spiels benennen (nach norm, am Ende). Nicht „remastered“ oder „remake“:
# das sind meist eigene Spiele mit eigenem Jahr
_FASSUNG = re.compile(r"(?:\s+(?:game of the year|goty|definitive|enhanced|complete|gold|hd|directors cut|director s cut|"
                      r"special|deluxe|ultimate|anniversary)(?:\s+edition)?|\s+edition)+$")


def amp(title):
    """Wie norm, „&“ gleich „and“ (0.11.48): „Heroes of Might & Magic“ ist „Heroes of Might and Magic“."""
    return norm(str(title or "").replace("&", " and "))


def same(title):
    """Schlüssel, unter dem die Sammlung doppelte Einträge eines Spiels zusammenfasst (0.11.48, Entscheidung 17.12.2026):
    wie norm, „&“ gleich „and“ und ohne Fassungszusatz am Ende („Little Nightmares Enhanced Edition“ ist „Little
    Nightmares“). Ob zwei Einträge wirklich dasselbe Spiel sind, prüft der Aufrufer zusätzlich (Jahr, IGDB-ID)."""
    n = amp(title)
    c = _FASSUNG.sub("", n).strip()
    return c if len(c) >= 3 else n


def base_norm(title):
    """Wie norm, aber ohne Anhänge, die nur Fassungen unterscheiden: eine Klammer am Ende
    („Moon Rover (Bundle)“) und VR-Zusätze („Moon Rover VR“ ist „Moon Rover“)."""
    t = re.sub(r"\s*[(\[][^)\]]*[)\]]\s*$", "", str(title or ""))
    n = norm(t)
    n = re.sub(r"\s+(vr|quest|pcvr|for quest|meta quest)$", "", n)
    return n or norm(title)


_SLUG_RES = (
    re.compile(r"vrdb\.app/game/([^/?#\s]+)/\d{6,}", re.I),
    re.compile(r"queststoredb\.com/(?:game|app|add-on|bundle)/([^/?#\s]+?)-\d{6,}", re.I),
)


def store_names(t):
    """Namen, unter denen die Shops den Titel wohl führen: der eigene Name, derselbe ohne
    Klammer am Ende und, wenn ein VRDB- oder QuestStoreDB-Link da ist, der Name aus dessen
    Adresse. Der passt zur Meta-ID, auch wenn der Name aus einer Tabelle anders lautet. Zuletzt
    die weiteren Namen (aliases): frühere Namen und die, die das Tool bei Meta und Steam gelernt
    hat."""
    out = [t["name"], re.sub(r"\s*[(\[][^)\]]*[)\]]\s*$", "", t["name"])]
    if t.get("meta_id"):
        for link in (t.get("links") or {}).values():
            for rx in _SLUG_RES:
                m = rx.search(str(link or ""))
                if m:
                    out.append(m.group(1).replace("-", " "))
    out += list(t.get("aliases") or [])
    seen, names = set(), []
    for x in out:
        if x and norm(x) not in seen:
            seen.add(norm(x))
            names.append(x)
    return names


# ------------------------------------------------------------------ Kennungen aus Links

_META_RES = (
    # meta.com/experiences/123…, auch mit Sprache und Name davor; nicht Rubriken (view, section)
    re.compile(r"meta\.com/(?:[a-z]{2}-[a-z]{2}/)?experiences/(?!view/|section/)(?:[^/?#\s]+/)?(\d{6,})", re.I),
    re.compile(r"oculus\.com/experiences/(?:quest|rift|go|app)/(?:[^/?#\s]+/)?(\d{6,})", re.I),
    # queststoredb.com/game/<slug>-<ID>/
    re.compile(r"queststoredb\.com/(?:game|app|add-on|bundle)/[^/?#\s]*?-?(\d{6,})(?=[/?#\s]|$)", re.I),
    # vrdb.app/game/<slug>/<ID>
    re.compile(r"vrdb\.app/game/[^/?#\s]+/(\d{6,})", re.I),
)
_STEAM_RE = re.compile(r"(?:store\.steampowered\.com|steamcommunity\.com|steamdb\.info)/app/(\d+)", re.I)


def meta_id_from(text):
    for rx in _META_RES:
        m = rx.search(str(text or ""))
        if m:
            return m.group(1)
    return ""


def steam_id_from(text):
    m = _STEAM_RE.search(str(text or ""))
    return m.group(1) if m else ""


def link_kind(url):
    """Art eines gespeicherten Links: vrdb, qsdb, meta, steam oder ""."""
    host = (urllib.parse.urlsplit(str(url or "")).hostname or "").lower()
    for k, h in (("vrdb", "vrdb.app"), ("qsdb", "queststoredb.com"), ("meta", "meta.com"),
                 ("meta", "oculus.com"), ("steam", "steampowered.com")):
        if host == h or host.endswith("." + h):
            return k
    return ""


# ------------------------------------------------------------------ Titel und Zusammenführen

def new_title(name):
    return {"name": str(name).strip(), "meta_id": "", "steam_appid": "", "steam_sure": False,
            "owned": {}, "wish": False, "crossbuy": None, "sheet": None, "links": {},
            "note": "", "added": now_iso()}


def _key(t):
    if t.get("meta_id"):
        return "meta-" + t["meta_id"]
    if t.get("steam_appid"):
        return "steam-" + t["steam_appid"]
    return "name-" + (norm(t["name"]) or "leer")


def find(data, meta_id="", steam_appid="", name=""):
    """Schlüssel des passenden Titels oder None. Kennungen gehen vor dem Namen; ein Name trifft
    nur bei gleicher Schreibweise (norm) und nur einen Titel, dessen Kennung derselben Art nicht
    widerspricht. Ähnliche Namen schlägt `suggestions` zur Bestätigung vor."""
    titles = data["titles"]
    if meta_id:
        for k, t in titles.items():
            if t.get("meta_id") == meta_id:
                return k
    if steam_appid:
        for k, t in titles.items():
            if t.get("steam_appid") == steam_appid:
                return k
    n = norm(name)
    if not n:
        return None
    for k, t in titles.items():
        if meta_id and t.get("meta_id") and t["meta_id"] != meta_id:
            continue
        if steam_appid and t.get("steam_appid") and t["steam_appid"] != steam_appid:
            continue
        if n in {norm(x) for x in [t["name"]] + list(t.get("aliases") or [])}:
            return k
    return None


def add_alias(t, name):
    """Früherer oder anderer Name eines Titels (nach Zusammenführen oder Umbenennen), damit ein
    späterer Import mit diesem Namen den Titel wiederfindet, statt ihn neu anzulegen."""
    if name and norm(name) != norm(t["name"]) and norm(name) not in {norm(x) for x in t.get("aliases") or []}:
        t.setdefault("aliases", []).append(name)


_PLACEHOLDER = re.compile(r"^(?:Meta|Steam) \d{4,}$")


def placeholder(name):
    """Name, den das Tool nur aus einer Kennung gebildet hat („Meta 1234…“, „Steam 123“), etwa für einen nackten Link im
    Inhalt eines Bundles."""
    return bool(_PLACEHOLDER.match(str(name or "").strip()))


def fix_placeholder(t, name):
    """0.11.50: Platzhalternamen durch einen echten Namen aus Import oder Laden ersetzen. Eigene Namen bleiben (sie sind
    nie ein Platzhalter), Notizen, Besitz und Kennungen ohnehin. Liefert True, wenn umbenannt."""
    name = str(name or "").strip()[:200]
    if not placeholder(t.get("name")) or not name or placeholder(name):
        return False
    t["name"] = name
    if t.get("aliases"):
        t["aliases"] = [x for x in t["aliases"] if norm(x) != norm(name)]
    return True


def add(data, t):
    """Neuen Titel ablegen, Schlüssel zurück. Ein belegter Schlüssel bekommt eine Nummer."""
    k, i = _key(t), 2
    while k in data["titles"]:
        k, i = f"{_key(t)}-{i}", i + 1
    data["titles"][k] = t
    return k


def merge(data, keep, gone):
    """Titel `gone` in `keep` aufgehen lassen: Kennungen, Besitz, Wunsch, Links und Notizen
    bleiben alle erhalten; bei Widerspruch gilt `keep`."""
    if keep == gone:
        return keep
    a, b = data["titles"][keep], data["titles"].pop(gone)
    for f in ("meta_id", "steam_appid"):
        a[f] = a.get(f) or b.get(f) or ""
    a["steam_sure"] = bool(a.get("steam_sure") or (b.get("steam_sure") and a["steam_appid"] == b.get("steam_appid")))
    owned = dict(b.get("owned") or {})
    owned.update(a.get("owned") or {})
    a["owned"] = owned
    a["wish"] = bool(a.get("wish") or b.get("wish"))
    ws = dict(b.get("wish_src") or {})
    ws.update(a.get("wish_src") or {})
    if ws:
        a["wish_src"] = ws
    if b.get("wish_keep"):
        a["wish_keep"] = True
    for f in ("own_no", "steam_none", "steam_res", "meta_none"):                   # 0.11.55: „gehört mir nicht“, keine Steam-Fassung
        if b.get(f) and not a.get(f):
            a[f] = b[f]
    if a.get("meta_id"):
        a.pop("meta_none", None)
    if b.get("own_seen"):                                             # 0.11.54: „geprüft“ beim Besitz
        a["own_seen"] = {**b["own_seen"], **(a.get("own_seen") or {})}
    if a.get("crossbuy") is None and b.get("crossbuy") is not None:
        a["crossbuy"] = b["crossbuy"]
        if b.get("crossbuy_src"):
            a["crossbuy_src"] = b["crossbuy_src"]
    if a.get("contains") or b.get("contains"):
        a["contains"] = list(dict.fromkeys(list(a.get("contains") or []) + list(b.get("contains") or [])))
    org = dict(b.get("origin") or {})
    org.update(a.get("origin") or {})
    if org:
        a["origin"] = org
    if b.get("opinion") and (b["opinion"].get("at") or "") > ((a.get("opinion") or {}).get("at") or ""):
        a["opinion"] = b["opinion"]
    if b.get("sheet") and (not a.get("sheet") or (b["sheet"].get("at") or "") > (a["sheet"].get("at") or "")):
        a["sheet"] = b["sheet"]
    live = dict(b.get("live") or {})
    for src, v in (a.get("live") or {}).items():
        if (v.get("at") or "") >= ((live.get(src) or {}).get("at") or ""):
            live[src] = v
    if live:
        a["live"] = live
    links = dict(b.get("links") or {})
    links.update(a.get("links") or {})
    a["links"] = links
    notes = [x for x in (a.get("note"), b.get("note")) if x]
    a["note"] = "\n".join(dict.fromkeys(notes))
    a["added"] = min(x for x in (a.get("added"), b.get("added"), now_iso()) if x)
    for x in [b.get("name")] + list(b.get("aliases") or []):
        add_alias(a, x)
    return keep


def upsert(data, name, meta_id="", steam_appid=""):
    """Titel finden oder anlegen; fehlende Kennungen werden ergänzt. Liefert (Schlüssel, neu)."""
    k = find(data, meta_id, steam_appid, name)
    if k is None:
        t = new_title(name)
        t["meta_id"], t["steam_appid"] = meta_id or "", steam_appid or ""
        return add(data, t), True
    t = data["titles"][k]
    fix_placeholder(t, name)
    for field, val in (("meta_id", meta_id), ("steam_appid", steam_appid)):
        if not val or t.get(field):
            continue
        # Trägt ein zweiter Titel die neue Kennung schon (erst Meta, dann Steam importiert),
        # fallen beide zusammen
        other = next((k2 for k2, t2 in data["titles"].items() if k2 != k and t2.get(field) == val), None)
        if other:
            merge(data, k, other)
        t[field] = val
    return k, False


# ------------------------------------------------------------------ Aus der VR-Liste

def drop(data, key, why=""):
    """Titel löschen und merken (0.11.56): Sharenite und Playnite legen ihn beim nächsten Lesen sonst wieder an, etwa ein
    Spiel ohne VR. Unter no_vr steht je Grundform des Namens, warum und wann. Liefert den alten Eintrag oder None."""
    t = data["titles"].pop(key, None)
    if t:
        for x in [t["name"], *(t.get("aliases") or [])]:
            data.setdefault("no_vr", {})[norm(x)] = {"name": t["name"], "why": str(why or "")[:400], "at": now_iso()}
    return t


def dropped(data, name):
    """Hast du einen Titel dieses Namens gelöscht oder ist er kein VR-Spiel?"""
    return norm(name) in (data.get("no_vr") or {})


def undrop(data, t):
    """Titel wieder zulassen: „Rückgängig“ oder von Hand neu angelegt."""
    for x in [t["name"], *(t.get("aliases") or [])]:
        (data.get("no_vr") or {}).pop(norm(x), None)


# ------------------------------------------------------------------ Herkunft

ORIGINS = {"sheet": "Vergleichstabelle", "playnite": "Playnite-Export", "meta": "Meta-Käufe",
           "metawish": "Meta-Wunschliste", "steam": "Steam-Besitz", "steamwish": "Steam-Wunschliste",
           "gg": "gg.deals-Wunschliste", "sharenite": "Sharenite", "hand": "von Hand",
           "bundle": "Inhalt eines Bundles"}
_IMPORT_ORIGIN = {"sheet": "sheet", "playnite": "playnite", "meta": "meta", "metawish": "metawish", "ggwish": "gg"}


def note_origin(t, src, detail=""):
    """Woher ein Titel kommt: je Quelle der erste Zeitpunkt und eine Angabe wie „Zeile 128“."""
    o = t.setdefault("origin", {})
    o.setdefault(src, {"at": now_iso()})
    if detail:
        o[src]["detail"] = str(detail)[:200]


def origins(t, data=None):
    """Herkunft zum Anzeigen: [{src, label, detail, at, guess}]. Titel aus der Zeit vor 0.3.4
    tragen keine Herkunft; dann folgt sie aus Besitz, Wunschquellen und dem Zeitpunkt, zu dem
    der Titel angelegt wurde (gleich dem eines Imports), und ist als vermutet markiert."""
    out = {s: {"src": s, "label": ORIGINS.get(s, s), "detail": v.get("detail", ""), "at": v.get("at", ""), "guess": False}
           for s, v in (t.get("origin") or {}).items() if isinstance(v, dict)}

    def guess(src, at=""):
        out.setdefault(src, {"src": src, "label": ORIGINS[src], "detail": "", "at": at, "guess": True})
    o = t.get("owned") or {}
    if (o.get("meta") or {}).get("src") == "meta":
        guess("meta", o["meta"].get("at", ""))
    pc = (o.get("pc") or {}).get("src")
    if pc in ("playnite", "steam", "sharenite"):
        guess(pc, o["pc"].get("at", ""))
    for s in t.get("wish_src") or {}:
        guess({"meta": "metawish", "steam": "steamwish", "gg": "gg", "hand": "hand"}.get(s, "hand"))
    if t.get("sheet") is not None:
        guess("sheet", t["sheet"].get("at", ""))
    added = t.get("added") or ""
    for imp, src in _IMPORT_ORIGIN.items():
        at = ((data or {}).get("imports") or {}).get(imp, {}).get("at") or ""
        try:
            near = abs((datetime.fromisoformat(at) - datetime.fromisoformat(added)).total_seconds()) < 180
        except ValueError:
            near = False
        if near:
            guess(src, at)
    return sorted(out.values(), key=lambda x: x["at"] or "~")


# ------------------------------------------------------------------ Wunschliste aus Quellen

WISH_SOURCES = {"meta": "Meta-Wunschliste", "steam": "Steam-Wunschliste", "gg": "gg.deals-Wunschliste",
                "hand": "von Hand"}


def set_wishes(data, src, keys, stamp=None):
    """Die Wunschliste einer Quelle übernehmen. keys: Titel, die dort stehen. Sie kommen auf die
    Wunschliste (auch wenn du sie schon besitzt; die Oberfläche zeigt sie dann gesondert).
    Wer die Quelle trug und dort fehlt, verliert sie; ohne Quelle fällt er von der Wunschliste.
    Titel ganz ohne Quellenangabe (aus der Tabelle, vor 0.3) bleiben, wie sie sind.
    Hast du einen Titel von Hand entfernt (wish_off), holt ihn dieselbe Quelle erst zurück,
    nachdem er dort einmal gefehlt hat. Liefert (dazu, entfernt) als Namenslisten."""
    stamp = stamp or now_iso()
    keys = set(keys)
    added, removed = [], []
    for k, t in data["titles"].items():
        ws = dict(t.get("wish_src") or {})
        off = list(t.get("wish_off") or [])
        if k in keys:
            if src in off:
                continue
            note_origin(t, {"meta": "metawish", "steam": "steamwish"}.get(src, src))
            ws.setdefault(src, stamp)
            if not t.get("wish"):
                t["wish"] = True
                added.append(t["name"])
        else:
            if src in off:
                off.remove(src)
            if src in ws:
                del ws[src]
                if not ws and t.get("wish"):
                    t["wish"] = False
                    removed.append(t["name"])
        if ws:
            t["wish_src"] = ws
        else:
            t.pop("wish_src", None)
        if off:
            t["wish_off"] = off
        else:
            t.pop("wish_off", None)
    return added, removed


def drop_wish_source(data, src):
    """Eine Wunschliste zählt nicht mehr als Quelle (etwa die Steam-Wunschliste, wenn du sie
    nicht mehr pflegst). Titel behalten ihren Wunsch; trug nur diese Quelle ihn, steht er danach
    ohne Quelle da und erscheint unter „Wunschliste abgleichen“ zum Nachtragen oder Entfernen.
    Liefert die Zahl der geänderten Titel."""
    n = 0
    for t in data["titles"].values():
        ws, off = t.get("wish_src") or {}, t.get("wish_off") or []
        if src not in ws and src not in off:
            continue
        ws = {k: v for k, v in ws.items() if k != src}
        off = [x for x in off if x != src]
        for key, val in (("wish_src", ws), ("wish_off", off)):
            if val:
                t[key] = val
            else:
                t.pop(key, None)
        n += 1
    return n


def add_wish(data, src, keys, stamp=None):
    """Titel einer Quelle auf die Wunschliste nehmen, ohne die übrigen dieser Quelle anzutasten."""
    stamp = stamp or now_iso()
    for k in keys:
        t = data["titles"].get(k)
        if t and src not in (t.get("wish_off") or []):
            t["wish_src"] = dict(t.get("wish_src") or {}, **{src: (t.get("wish_src") or {}).get(src, stamp)})
            t["wish"] = True
            note_origin(t, {"meta": "metawish", "steam": "steamwish"}.get(src, src))


def wish_by_hand(t, on):
    """Wunsch von Hand setzen oder nehmen. Beim Nehmen merkt sich der Titel die Quellen, die ihn
    führten, damit der nächste Abgleich ihn nicht gleich zurückholt."""
    ws = dict(t.get("wish_src") or {})
    if on:
        t["wish"] = True
        ws["hand"] = now_iso()
        note_origin(t, "hand")
        t["wish_src"] = ws
        t.pop("wish_off", None)
    else:
        t["wish"] = False
        off = [s for s in ws if s != "hand"]
        if off:
            t["wish_off"] = sorted(set(off) | set(t.get("wish_off") or []))
        t.pop("wish_src", None)


def suggestions(data):
    """Paare, die wohl derselbe Titel sind, aber nicht sicher: gleicher Name ohne Klammer- und
    VR-Zusatz, einer nur mit Meta-, der andere nur mit Steam- oder PC-Seite. Verglichen werden
    auch die Namen aus VRDB- und QuestStoreDB-Links (store_names) und alles ohne Leerzeichen
    („Sky-Glider“ ist „SkyGlider“), so findet ein Tabellentitel
    mit abweichendem Namen seinen Meta-Kauf. Ab 0.11.57 zählt VR auch mitten im Namen und eine andere Fassung am Ende nicht
    („Star Ride VR 2“ und „Star Ride 2“); links: Store-Seite je Titel. Abgelehnte Paare (data["not_same"]) kommen nicht wieder."""
    rejected = {tuple(sorted(p)) for p in data.get("not_same") or [] if isinstance(p, list) and len(p) == 2}
    by_base = {}
    for k, t in data["titles"].items():
        names = store_names(t)
        for b in dict.fromkeys([base_norm(x).replace(" ", "") for x in names] + ["".join(_kern(x)) for x in names]):
            if not b:
                continue
            by_base.setdefault(b, []).append(k)
    out, seen = [], set()
    for keys in by_base.values():
        for i, a in enumerate(keys):
            for b in keys[i + 1:]:
                ta, tb = data["titles"][a], data["titles"][b]
                pair = tuple(sorted((a, b)))
                if a == b or pair in rejected or pair in seen:
                    continue
                seen.add(pair)
                if (ta.get("meta_id") and tb.get("meta_id")) or (ta.get("steam_appid") and tb.get("steam_appid")):
                    continue          # zwei Kennungen derselben Art: sicher verschiedene Einträge
                out.append({"a": a, "b": b, "a_name": ta["name"], "b_name": tb["name"],
                            "a_links": shop_links(ta), "b_links": shop_links(tb)})
    return out


def set_ids(data, key, meta_id=None, steam_appid=None):
    """Kennungen von Hand setzen ("" löscht). Trägt ein anderer Titel die Kennung, geht er in
    diesem auf. Liefert den Schlüssel, unter dem der Titel danach steht."""
    t = data["titles"][key]
    for field, val in (("meta_id", meta_id), ("steam_appid", steam_appid)):
        if val is None:
            continue
        val = str(val).strip()
        if val and not val.isdigit():
            raise ValueError(f"{'Meta-ID' if field == 'meta_id' else 'Steam-App-ID'} besteht nur aus Ziffern")
        if val:
            for k2, t2 in list(data["titles"].items()):
                if k2 != key and t2.get(field) == val:
                    merge(data, key, k2)
        old = t.get(field) or ""
        t[field] = val
        if field == "meta_id" and val:
            for f in ("meta_near", "meta_none"):
                t.pop(f, None)
            if not old:
                t["meta_at"] = now_iso()           # 0.11.58: wie steam_at, eine ältere Meinung kennt diese Fassung nicht
        if field == "steam_appid":
            t["steam_sure"] = bool(val)
            if val:
                for f in ("steam_near", "steam_none"):
                    t.pop(f, None)
                if not old:
                    t["steam_at"] = now_iso()      # 0.11.55: eine ältere Meinung kennt diese Fassung nicht
            t.pop("steam_doubt", None)
            if old and not val:
                # Von Hand entfernt: die Steam-Suche schlägt diese App nicht wieder vor
                t["steam_wrong"] = sorted(set(t.get("steam_wrong") or []) | {old})
    return key


# ------------------------------------------------------------------ Zuordnung

_BUNDLE = re.compile(r"\b(bundle|pack|collection)\b", re.I)


def is_bundle(t):
    return bool(_BUNDLE.search(t.get("name") or ""))


_VR_WORT = frozenset(("vr", "xr", "mr"))


def without_vr(name):
    """Name ohne VR-Zusatz an beliebiger Stelle (0.11.57): „Star Ride VR 2“ ist „Star Ride 2“."""
    b = base_norm(name)
    return " ".join(w for w in b.split() if w not in _VR_WORT) or b


_QUEST_ENDE = re.compile(r"\s+(?:oculus\s+|meta\s+)?quest\s+edition$")


def _kern(name):
    """Wörter eines Namens ohne VR-Zusatz, Klammer und Fassung am Ende: „Zeta VR: Deluxe Edition“ ist „Zeta“. Ab 0.11.58
    auch „Zeta – The Complete Edition“ und „Zeta: Quest Edition“; „&“ ist „and“."""
    words = [w for w in base_norm(str(name or "").replace("&", " and ")).split() if w not in _VR_WORT]
    text = _QUEST_ENDE.sub("", " ".join(words))
    kern = _FASSUNG.sub("", text)
    if kern != text and kern.endswith(" the"):
        kern = kern[:-4]
    return kern.split()


def named(t):
    """Prüft, ob ein Name aus einem Laden genau einem der Namen des Titels entspricht („&“ gleich „and“, ab 0.11.58)."""
    mine = {norm(x) for x in store_names(t)} | {amp(x) for x in store_names(t)}
    return lambda name: norm(name) in mine or amp(name) in mine


def head(name):
    """Der Teil eines Namens vor Doppelpunkt oder Gedankenstrich, sonst leer: „Zeta: VR gegen PC“ heißt im anderen Laden
    manchmal nur „Zeta“ (0.11.58)."""
    m = re.match(r"\s*(.+?)(?::\s|\s[-–—]\s)", str(name or ""))
    return m.group(1).strip() if m and len(norm(m.group(1))) >= 4 else ""


# Zahl direkt nach dem gemeinsamen Anfang: ein anderer Teil der Reihe, keine andere Fassung
_TEIL = re.compile(r"^(?:\d+|ii|iii|iv|vi|vii|viii)$")


def _anfang(a, b):
    """Ist ein Name (Wörter nach _kern) der Anfang des anderen, mindestens zwei Wörter, und kein anderer Teil der Reihe?"""
    short, long_ = sorted((a, b), key=len)
    return len(short) >= 2 and long_[:len(short)] == short and not _TEIL.match((long_[len(short):] or ("",))[0])


def steam_candidates(t, hits):
    """0.11.55: Treffer der Steam-Suche, die unter etwas anderem Namen dasselbe Spiel sein können. hits: [{appid, name}].
    Liefert (sicher, Vorschläge): sicher nur bei genau einem Treffer mit gleichem Kern und VR im Namen („Star Forge“ und
    „Star Forge VR“); sonst Vorschläge mit gleichem Kern, ohne solche die, bei denen ein Name der Anfang des anderen ist
    (mindestens zwei Wörter)."""
    wrong = set(t.get("steam_wrong") or [])
    hits = [h for h in hits if h["appid"] not in wrong]
    mine = [k for k in dict.fromkeys(tuple(_kern(x)) for x in store_names(t)) if k]
    same, near = [], []
    for h in hits:
        c = tuple(_kern(h["name"]))
        if c in mine:
            same.append(h)
        elif any(_anfang(c, m) for m in mine):
            near.append(h)
    sure = [h for h in same if _VR_WORT & set(norm(h["name"]).split())]
    return sure[0] if len(sure) == 1 else None, (same or near)[:4]


def meta_candidates(t, cards):
    """0.11.58: Treffer der Suche bei QuestStoreDB, die unter etwas anderem Namen die Quest-Fassung sein können. Liefert
    (sicher, Vorschläge) als Kacheln aus prices.qsdb_cards. Sicher ist genau ein Treffer mit gleichem Kern („Zeta VR“ und
    „Zeta: Definitive Edition“; dort ist alles VR), Vorschlag einer, dessen Name mit dem anderen beginnt („Zeta Rally“ und
    „Zeta Rally DX“) oder nur aus dem Teil vor dem Doppelpunkt besteht."""
    mine = [k for k in dict.fromkeys(tuple(_kern(x)) for x in store_names(t)) if k]
    heads = {tuple(_kern(head(x))) for x in store_names(t)} - {()}
    same, near = [], []
    for c in {c["meta_id"]: c for c in cards}.values():
        k = tuple(_kern(c["name"]))
        if not k or "demo" in k or "/add-on/" in c["path"] or "/bundle/" in c["path"] and not is_bundle(t):
            continue
        if k in mine:
            same.append(c)
        elif k in heads or any(_anfang(k, m) for m in mine):
            near.append(c)
    return same[0] if len(same) == 1 else None, (same or near)[:4]


def pc_open(t):
    """0.11.55: Fehlt einem Wunsch wohl nur die Steam-ID? Ja, wenn die Steam-Suche ähnliche VR-Apps fand (steam_near) oder in
    der alten Tabelle ein PC-Preis stand. „keine“ (steam_none) schließt das ab. Ab 0.11.58 mit Vorschlag auch für Titel, die
    du nur bei Meta gekauft hast."""
    if t.get("steam_appid") or t.get("steam_none") or t.get("contains"):
        return False
    near = bool(t.get("steam_near"))
    return near or bool((t.get("sheet") or {}).get("gg")) if t.get("wish") else near and bool((t.get("owned") or {}).get("meta"))


def meta_open(t):
    """Fehlt einem Titel die Meta-ID, und ist das eine Frage wert (Liste „Ohne Meta-ID“)? Ja bei Meta-Käufen, bei Titeln
    ohne jede Kennung und ab 0.11.58, wenn QuestStoreDB einen ähnlichen Namen kennt (meta_near)."""
    if t.get("meta_id") or t.get("contains") or t.get("meta_none") or not t.get("meta_miss"):
        return False
    return bool((t.get("owned") or {}).get("meta") or not t.get("steam_appid") or t.get("meta_near"))


def no_steam(t, on=True, why=""):
    """„keine“: Bei Steam gibt es diese VR-Fassung nicht. Die Vorschläge kommen nicht wieder."""
    if on:
        t["steam_none"] = {"why": why, "at": now_iso()}
    else:
        t.pop("steam_none", None)


def no_meta(t, on=True, why=""):
    """„keine“ (0.11.58): Diesen Titel gibt es nicht für die Quest; die Frage unter „Ohne Meta-ID“ kommt nicht wieder."""
    if on:
        t["meta_none"] = {"why": why, "at": now_iso()}
    else:
        t.pop("meta_none", None)


def names_match(t, other):
    """Passt ein Name aus einem Shop zu einem der Namen des Titels (ohne Klammer- und VR-Zusatz)?"""
    b = base_norm(other)
    if not b:
        return False
    mine = {base_norm(x) for x in store_names(t)}
    if b in mine or without_vr(other) in {without_vr(x) for x in store_names(t)}:
        return True
    # 0.8.12: ohne Leerzeichen gleich („MoonRover VR“ zu „Moon Rover“), oder alle Wörter des kürzeren Namens (mindestens
    # drei, gleiche Zahlen) stehen in derselben Reihenfolge im längeren („Harbor Heist: Night Run“ zu „Harbor Heist: The
    # Night Run“)
    sq = lambda x: re.sub(r"vr$", "", re.sub(r"[^0-9a-z]", "", x))
    digits = lambda ws: {w for w in ws if w.isdigit()}
    for m in mine:
        if m and sq(m) == sq(b):
            return True
        short, long_ = sorted((m.split(), b.split()), key=len)
        if len(short) >= 3 and short[0] == long_[0] and digits(short) == digits(long_) and _in_order(short, long_):
            return True
    return False


def _in_order(short, long_):
    it = iter(long_)
    return all(w in it for w in short)


def steam_verdict(t, info):
    """Steam-ID prüfen, die nur aus einem Namen stammt (Playnite, Suche). info: Eintrag aus
    data["steam_apps"] (Name und VR laut Store) oder None, wenn noch nicht gefragt.
    Liefert (sicher, Grund): (True, "") passt; (False, Grund) passt nicht; (None, "") ungeprüft."""
    if not info:
        return None, ""
    name = info.get("name") or ""
    if not name:
        return False, "Steam zeigt die App nicht" + (", auch nicht im US-Store" if "de" in info else " im deutschen Store")
    if not info.get("vr"):
        return False, f"laut Steam ohne VR: {name}"
    # 0.11.57: Hat die Recherche genau diese App genannt, ist der andere Name geklärt
    if not names_match(t, name) and not (t.get("steam_res") and t["steam_res"] == t.get("steam_appid")):
        return False, f"Name bei Steam: {name}"
    return True, ""


def _link_name(link):
    for rx in _SLUG_RES:
        m = rx.search(link)
        if m:
            return m.group(1).replace("-", " ")
    m = re.search(r"meta\.com/(?:[a-z]{2}-[a-z]{2}/)?experiences/([^/?#\s]+)/\d{6,}", link, re.I)
    return m.group(1).replace("-", " ") if m and not m.group(1).isdigit() else ""


def set_bundle(data, key, items):
    """Inhalt eines Bundles festlegen: items sind Namen oder Links (Meta, QuestStoreDB, VRDB,
    Steam). Jeder Eintrag wird als Titel gefunden oder angelegt und trägt das Bundle als Herkunft.
    Besitzt du das Bundle, besitzt du die Spiele darin auf derselben Seite. Liefert die Schlüssel."""
    t = data["titles"][key]
    keys = []
    for raw in items[:40]:
        raw = str(raw or "").strip()[:500]
        if not raw:
            continue
        link = raw if re.match(r"https?://", raw) else ""
        mid, sid = meta_id_from(link), steam_id_from(link)
        name = _link_name(link) if link else raw
        if link and not (mid or sid):
            raise ValueError(f"In diesem Link steht keine Meta- oder Steam-ID: {raw[:80]}")
        k = find(data, mid, sid, name) if (name or mid or sid) else None
        if k is None:
            k, _ = upsert(data, name or f"Meta {mid}" if mid else name or f"Steam {sid}", mid, sid)
        if k == key:
            continue
        it = data["titles"][k]
        kind = link_kind(link)
        if kind in ("vrdb", "qsdb"):
            it.setdefault("links", {})[kind] = link
        if sid:
            it["steam_sure"] = True
        note_origin(it, "bundle", t["name"])
        for side, v in (t.get("owned") or {}).items():
            it.setdefault("owned", {}).setdefault(side, {"src": "bundle", "label": t["name"][:60], "at": now_iso()})
        keys.append(k)
    t["contains"] = list(dict.fromkeys(keys))
    return t["contains"]


# 0.11.50: Wiedervorlage nach dem Alter des Spiels (Entscheidung 21.12.2026). Recherchen zu Meinungen und UEVR kommen
# bei jungen Spielen nach einem Jahr wieder, ab dem zweiten Geburtstag nach zwei, ab dem fünften nach drei Jahren.
# Das Alter zählt am Tag der letzten Recherche; ohne bekanntes Erscheinen nach einem Jahr. Vorher: 180 Tage für alle.
RECHECK = ((2, 365), (5, 730))      # (jünger als n Jahre, Tage bis zur nächsten Recherche)
RECHECK_OLD = 1095
RECHECK_UNKNOWN = 365


def _released(v):
    """Erscheinen als date aus „JJJJ-MM-TT“, „JJJJ-MM“ oder nur „JJJJ“ (dann Mitte des Jahres), sonst None."""
    from datetime import date
    m = re.match(r"^(\d{4})(?:-(\d{2}))?(?:-(\d{2}))?", str(v or "").strip())
    if not m or not 1970 <= int(m.group(1)) <= 2100:
        return None
    try:
        return date(int(m.group(1)), int(m.group(2) or 7), int(m.group(3) or 1))
    except ValueError:
        return None


def recheck_days(released, at):
    """Tage bis zur nächsten Recherche für ein Spiel, das am Tag at (ISO) recherchiert wurde."""
    rel = _released(released)
    try:
        day = datetime.fromisoformat(str(at)[:10]).date()
    except ValueError:
        return RECHECK_UNKNOWN
    if rel is None:
        return RECHECK_UNKNOWN
    age = (day - rel).days / 365.25
    return next((d for years, d in RECHECK if age < years), RECHECK_OLD)


def hosts(urls):
    """Websites aus Links, ohne „www.“ und ohne Unterseiten derselben Seite (0.11.91), in fester Reihenfolge."""
    out = set()
    for u in urls or []:
        m = re.match(r"https://(?:www\.)?([a-z0-9.-]+\.[a-z]{2,})(?::\d+)?(?:[/?#]|$)", str(u), re.I)
        if m:
            out.add(m.group(1).lower())
    return sorted(out)


def recheck_due(at, released, today=None):
    """Ist eine Recherche vom Tag at wieder fällig? Ohne at ja."""
    at = str(at or "")[:10]
    if not at:
        return True
    today = str(today or now_iso())[:10]
    try:
        days = (datetime.fromisoformat(today) - datetime.fromisoformat(at)).days
    except ValueError:
        return True
    return days >= recheck_days(released, at)


def title_year(t):
    """Erscheinungsjahr eines VR-Titels aus den Steam-Details oder IGDB, sonst leer (für die Wiedervorlage)."""
    sid = str(t.get("steam_appid") or "")
    ok = lambda f: (t.get(f) or {}) if (t.get(f) or {}).get("app", sid) == sid else {}
    # IGDB mit Tag (JJJJ-MM-TT), Steam nur mit dem Jahr (das Datum steht dort als freier Text)
    return str(ok("igdb").get("date") or ok("igdb").get("year") or ok("sdet").get("year") or "")


def opinion_old(op, now=None, released=""):
    """Meinung zu einem Mehrspieler-Titel wieder fällig (0.10.17, ab 0.11.50 nach dem Alter des Spiels, recheck_due)?
    Dann kommt er wieder in den Auftrag."""
    mp = {op.get(f) for f in ("mehrspieler", "mehrspieler_quest", "mehrspieler_pc")} - {None, "", "keiner", "freunde"}
    if not mp:
        return False
    return recheck_due(op.get("at"), released, (now or datetime.now(timezone.utc)).isoformat(timespec="seconds"))


def opinion_knows(o, vid):
    """Behandelt die Meinung diese Fassung schon (0.11.65)? Dann ist sie nicht überholt, nur weil die Kennung erst nach ihr
    eingetragen wurde. Kennungen aus der Antwort (ids), bei älteren Meinungen aus den Adressen der Quellen."""
    vid = str(vid or "")
    if not vid:
        return False
    if vid in (o.get("ids") or []):
        return True
    urls = [str(q.get("url") if isinstance(q, dict) else q or "") for q in o.get("quellen") or []]
    return any(vid in re.split(r"[^0-9]+", u) for u in urls)


def todo(data):
    """Was das Tool nicht selbst klären konnte, je Titel mit Grund: Steam-IDs, die die Prüfung
    nicht bestätigt hat, und Titel, die QuestStoreDB unter keinem ihrer Namen fand (Meta-Käufe
    ohne Meta-ID und Titel ganz ohne Kennung). Ab 0.9.2 dazu Wünsche ohne recherchierte Meinung
    (kind "opinion"), für den Auftrag an die Recherche (imports.opinion_task)."""
    from . import library
    out, today = [], now_iso()[:10]
    for k, t in data["titles"].items():
        # 0.11.56: Ist die App bei Steam noch nicht erschienen, steht VR dort oft noch nicht; gefragt wird nach dem Erscheinen
        if t.get("steam_appid") and not t.get("steam_sure") and t.get("steam_doubt") and not library.steam_soon(t, today):
            out.append({"key": k, "name": t["name"], "kind": "steam", "steam_appid": t["steam_appid"],
                        "steam": ((data.get("steam_apps") or {}).get(t["steam_appid"]) or {}).get("name") or "",
                        "why": t["steam_doubt"]})
        if pc_open(t):
            near = t.get("steam_near") or []
            out.append({"key": k, "name": t["name"], "kind": "pcver", "cands": near, "meta_id": t.get("meta_id") or "",
                        "why": "bei Steam unter ähnlichem Namen gefunden" if near else
                        "in der alten Tabelle stand ein PC-Preis, die Steam-Suche findet das Spiel aber nicht"})
        if meta_open(t):
            near = t.get("meta_near") or []
            why = "bei QuestStoreDB unter ähnlichem Namen gefunden" if near else \
                "bei QuestStoreDB nicht gefunden, gesucht als " + ", ".join(f"„{x}“" for x in store_names(t)[:4])
            if is_bundle(t) and not near:
                why = "Bundle: " + why + ". Trag die enthaltenen Spiele einzeln ein oder die Meta-ID des Bundles"
            out.append({"key": k, "name": t["name"], "kind": "meta", "why": why, "cands": near,
                        "owned_meta": bool((t.get("owned") or {}).get("meta"))})
        # 0.10.25: auch deine VR-Sammlung, solange du nur eine Fassung hast (lohnt die andere zusätzlich?)
        own = t.get("owned") or {}
        lib = not t.get("wish") and bool(own.get("meta")) != bool(own.get("pc"))
        if lib and own.get("pc") and not t.get("meta_id"):
            lib = False         # 0.11.30: am PC gekauft, keine Quest-Fassung bekannt: kein Zweitkauf möglich
        # 0.11.55: Steam-Fassung erst nach der Recherche gefunden: „nur bei Meta“ und die Wahl der Fassung stimmen dann nicht
        since = (t.get("opinion") or {}).get("at") or ""
        # 0.11.64: Mit Crossbuy gilt dein Meta-Kauf schon am PC; eine später gefundene Steam-Fassung ändert die Meinung nicht
        cross = lib and own.get("meta") and (t.get("opinion") or {}).get("crossbuy") is True
        late = "" if not t.get("opinion") else "Steam" if (t.get("steam_at") or "") > since and not cross \
            and not opinion_knows(t["opinion"], t.get("steam_appid")) else \
            "Quest" if t.get("steam_appid") and (t.get("meta_at") or "") > since and not opinion_knows(t["opinion"], t.get("meta_id")) else ""
        if (t.get("wish") or lib) and not t.get("contains") and (not t.get("opinion") or late or opinion_old(t["opinion"], released=title_year(t))):
            out.append({"key": k, "name": t["name"], "kind": "opinion", "meta_id": t.get("meta_id") or "",
                        "steam_appid": t.get("steam_appid") or "", "old": bool(t.get("opinion")),
                        "owned": "" if not lib else "Meta" if own.get("meta") else own["pc"].get("label") or "PC",
                        "why": f"{late}-Fassung erst nach der Recherche gefunden" if late else f"Mehrspieler zuletzt recherchiert am {(t['opinion'].get('at') or '')[:10]}" if t.get("opinion") else "noch keine Meinung recherchiert"})
    return sorted(out, key=lambda x: (x["kind"] != "steam", norm(x["name"])))


# ------------------------------------------------------------------ Anzeige

def _slug(name):
    s = unicodedata.normalize("NFKD", str(name or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def meta_url(t):
    """0.11.31: Spielseite im Meta Store mit Namen in der Adresse (meta.com/de-de/experiences/<name>/<ID>/).
    Ohne Namen landete der Link auf der Startseite. Der Name kommt aus den Links zu VRDB oder QuestStoreDB,
    die ihn wie der Store schreiben, sonst aus dem Titel."""
    mid = str(t.get("meta_id") or "")
    if not mid:
        return ""
    links = t.get("links") or {}
    slug = ""
    m = re.search(r"vrdb\.app/game/([a-z0-9-]+)/" + mid, str(links.get("vrdb") or ""), re.I)
    m = m or re.search(r"queststoredb\.com/game/([a-z0-9-]+?)-" + mid, str(links.get("qsdb") or ""), re.I)
    if m:
        slug = m.group(1).lower()
    slug = slug or _slug(t.get("name")) or "spiel"
    return f"https://www.meta.com/de-de/experiences/{slug}/{mid}/"


def shop_links(t):
    """Store-Seiten des Titels (0.11.57), damit beim Vergleichen beide Seiten einen Klick weit weg sind."""
    out = []
    if t.get("meta_id"):
        out.append({"label": "Meta", "url": meta_url(t)})
    if t.get("steam_appid"):
        out.append({"label": "Steam", "url": f"https://store.steampowered.com/app/{t['steam_appid']}/"})
    return out


def search_links(t):
    """Links zum Nachschlagen: Shops, Datenbanken und Meinungen (Reddit, Google)."""
    name = t["name"]
    q = urllib.parse.quote_plus
    out = []
    links = t.get("links") or {}
    if t.get("meta_id"):
        out.append(("Meta", meta_url(t)))
    if links.get("qsdb"):
        out.append(("QuestStoreDB", links["qsdb"]))
    if links.get("vrdb"):
        out.append(("VRDB", links["vrdb"]))
    if t.get("steam_appid"):
        out.append(("Steam", f"https://store.steampowered.com/app/{t['steam_appid']}/"))
    if links.get("gg"):
        out.append(("gg.deals", links["gg"]))
    out.append(("Reddit", f"https://www.reddit.com/search/?q={q(name + ' quest vs steam')}"))
    out.append(("Google", f"https://www.google.com/search?q={q(name + ' VR Quest oder Steam reddit')}"))
    return [{"label": a, "url": b} for a, b in out]
