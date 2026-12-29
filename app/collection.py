"""Die ganze Spielesammlung für „Entdecken“ (collection.json im Datenordner), je Spiel mit System
(PC, PS4 …); ältere Dateien ohne System gelten als PC.

Quelle ist der Playnite-Export (alle Spiele, alle Läden). Je Spiel werden beim Import feste
Merkmale berechnet: Art des Mehrspielers, höchste Spielerzahl, Genre-Gruppen, Wertung mit Quelle,
Jahr und Tag der Aufnahme. Unbekanntes bleibt leer und wird nicht geraten. Filter, Sortierung und
Zufall laufen in der Oberfläche über die fertige Liste. Ein neuer Import ersetzt die Liste;
was später je Spiel abgerufen wird (Feld „rev“), bleibt erhalten.
"""
import functools
import math
import re
from datetime import date
from urllib.parse import quote

from . import bilder, eingaben, flat2vr, igdb, mitspieler, platz, prices, sources, titles, wheel  # eingaben: Nutzerfelder beim Lesen (0.11.0)
from . import store as datastore      # „store“ heißt hier sonst der Launcher

FILE = "collection.json"
EMPTY = {"games": {}, "at": "", "n": 0}

# Bekannte Läden, wie Playnite sie unter Quelle (oder bei manchen als Kategorie) nennt
STORES = {"steam": "Steam", "gog": "GOG", "epic": "Epic", "epic games": "Epic", "itch.io": "itch", "itch": "itch",
          "indiegala": "Indiegala", "humble": "Humble", "amazon": "Amazon", "amazon games": "Amazon",
          "ea app": "EA", "origin": "EA", "ubisoft connect": "Ubisoft", "uplay": "Ubisoft", "battle.net": "Battle.net",
          "xbox": "Xbox", "microsoft store": "Xbox", "rockstar games": "Rockstar", "legacy games": "Legacy Games",
          "oculus": "Meta", "meta": "Meta", "bethesda": "Bethesda", "riot games": "Riot",
          "playstation": "PlayStation", "psn": "PlayStation"}

# Konsolen: Spiele nur dafür zählen nicht als VR-Titel am PC (Playnite und Sharenite führen sie mit);
# in der Sammlung stehen sie unter ihrem System
_PC = re.compile(r"\bpc\b|windows|linux|mac ?os|steamos", re.I)
_CONSOLE = re.compile(r"playstation|\bps ?[1-5]\b|\bpsvr|\bvita\b|\bpsp\b|xbox|nintendo|\bswitch\b|\bwii", re.I)

# Mehrspieler-Art aus Features und Schlagwörtern (klein geschrieben)
MP_RULES = {
    "online": ("online multi-player", "online multiplayer", "online pvp", "online co-op", "supports online co-op",
               "massively multiplayer online (mmo)", "massively multiplayer", "battle royale", "mmo", "mmorpg",
               "cross-platform multiplayer", "online coop"),
    "coop": ("co-operative", "co-op", "online co-op", "supports online co-op", "local co-op", "supports couch co-op",
             "online coop", "coop", "couch co-op", "lan co-op"),
    "couch": ("supports couch co-op", "local co-op", "local multi-player", "local multiplayer", "shared/split screen",
              "split screen", "supports split-screen", "split screen pvp", "couch co-op"),
    "split": ("split screen", "supports split-screen", "shared/split screen", "split screen pvp"),
    "lan": ("supports lan or system-link play", "lan", "lan co-op", "lan pvp"),
    "mmo": ("massively multiplayer online (mmo)", "massively multiplayer", "mmo", "mmorpg"),
}
# Allgemein „Mehrspieler“: das Wort selbst oder jede der Arten oben
_MULTI = ("multiplayer", "multi-player", "pvp", "online pvp")
MP_LABEL = {"multi": "Mehrspieler", "online": "Online", "coop": "Koop", "couch": "Lokal", "split": "Splitscreen",
            "lan": "LAN", "mmo": "MMO"}
_PLAYERS = re.compile(r"^(\d{1,3}) players? in co-?op$")

# Genre-Gruppen: aus den Genres (IGDB) und einer kleinen Auswahl an Schlagwörtern
GENRES = {
    "Strategie": ("strategy", "turn-based strategy (tbs)", "real time strategy (rts)", "tactical", "4x",
                  "grand strategy", "turn-based tactics", "tower defense"),
    "Rollenspiel": ("role-playing (rpg)", "rpg", "jrpg", "action rpg", "crpg"),
    "Shooter": ("shooter", "fps", "third-person shooter", "shoot 'em up", "bullet hell", "twin stick shooter",
                "shoot'em up", "lightgun shooter"),
    "Action": ("action", "hack and slash/beat 'em up", "action-adventure", "beat 'em up", "hack and slash", "beat'em up"),
    "Abenteuer": ("adventure", "point-and-click", "point & click", "walking simulator"),
    "Puzzle": ("puzzle", "thinking"),
    "Plattformer": ("platform", "platformer", "metroidvania", "precision platformer"),
    "Simulation": ("simulator", "simulation", "farming sim", "life sim"),
    "Aufbau": ("city builder", "base building", "colony sim", "management", "automation", "building"),
    "Rennen": ("racing", "driving"),
    "Sport": ("sport", "sports", "hunting and fishing", "sports with animals"),
    "Kampfspiel": ("fighting",),
    "Arcade": ("arcade", "pinball"),
    "Karten und Brett": ("card & board game", "card game", "board game", "deckbuilding", "card battler", "board", "card",
                         "gambling"),
    "Horror": ("horror", "survival horror", "psychological horror"),
    "Roguelike": ("roguelike", "roguelite", "action roguelike"),
    "Survival": ("survival", "open world survival craft"),
    "Visual Novel": ("visual novel",),
    "Musik": ("music", "rhythm", "music / dancing"),
    "Quiz": ("quiz/trivia", "trivia", "quiz"),
    "Casual": ("casual", "casual game"),
    # Ab 0.8.8 für Retro (libretro, deine Ordner-Liste)
    "Party": ("party",),
    "Lernspiel": ("educational",),
}
# Ab 0.10.13 die Wörter von GameTDB, soweit oben noch nicht dabei
for _g, _ws in {"Rollenspiel": ("role-playing",), "Plattformer": ("2d platformer", "3d platformer"),
                "Shooter": ("first-person shooter", "rail shooter", "light gun shooter"), "Party": ("minigame collection", "mini games"),
                "Rennen": ("kart racing",), "Simulation": ("life simulation", "pet simulation"), "Lernspiel": ("training", "education")}.items():
    GENRES[_g] += _ws
_GENRE_OF = {w: g for g, ws in GENRES.items() for w in ws}

MAX_GAMES = 20000


def store_of(text):
    """Bekannter Laden in einer Zelle wie „Steam“ oder „Epic, Favoriten“, sonst ""."""
    for part in str(text or "").split(","):
        s = STORES.get(part.strip().casefold())
        if s:
            return s
    return ""


# Kennungen aus der PlayStation-Bibliothek von Playnite, etwa CUSA01234_00 oder NPWR01234_00
_PSN_ID = re.compile(r"^[A-Z]{4}\d{5}(?:_\d{2})?$")


def console_only(platforms, source="", gid=""):
    """Nur für Konsolen: alle genannten Plattformen sind Konsolen, oder es gibt keine Plattform und
    der Laden ist PlayStation oder die Kennung eine von PlayStation. Steht auch ein PC dabei,
    zählt das Spiel."""
    plats = [p for p in platforms if p]
    if plats:
        return not any(_PC.search(p) for p in plats) and any(_CONSOLE.search(p) for p in plats)
    return store_of(source) == "PlayStation" or bool(_PSN_ID.match(str(gid or "").strip()))


# Systeme aus der Plattform-Spalte, das genauere Muster zuerst; Namen wie Playnite sie schreibt
# („Sony PlayStation 4“, „Nintendo Game Boy Advance“, „Microsoft Xbox One“)
SYSTEMS = [
    ("PS5", r"playstation ?5|\bps ?5\b"), ("PS4", r"playstation ?4|\bps ?4\b"), ("PS3", r"playstation ?3|\bps ?3\b"),
    ("PS2", r"playstation ?2|\bps ?2\b"), ("PS Vita", r"\bvita\b"), ("PSP", r"\bpsp\b|playstation portable"),
    ("PS1", r"playstation(?! ?[2-5])|\bps ?1\b|\bpsx\b"),
    ("Xbox Series", r"xbox series"), ("Xbox One", r"xbox one"), ("Xbox 360", r"xbox 360"), ("Xbox", r"xbox"),
    ("Switch 2", r"\bswitch ?2\b"), ("Switch", r"\bswitch\b"), ("Wii U", r"wii ?u\b"), ("Wii", r"\bwii\b"), ("GameCube", r"gamecube"),
    ("N64", r"nintendo 64|\bn64\b"), ("SNES", r"super nintendo|\bsnes\b|super famicom"),
    ("NES", r"nintendo entertainment system|\bnes\b|famicom"), ("3DS", r"\b3ds\b"), ("DS", r"\bds(i)?\b"),
    ("GBA", r"game ?boy advance|\bgba\b"), ("GBC", r"game ?boy colou?r|\bgbc\b"), ("GB", r"game ?boy|\bgb\b"),
    ("VB", r"virtual boy|\bvb\b"),
]
_SYSTEMS = [(n, re.compile(p, re.I)) for n, p in SYSTEMS]
# PlayStation-Kennungen ohne Plattform: CUSA/PLAS PS4, PPSA PS5, NPWR PS3 oder Vita, sonst nur „PS“ unbestimmt.
# Die erste PlayStation heißt seit 0.6.1 „PS1“ (vorher „PS“)
# NPWR… sind Trophäenlisten: Playnite führt so Spiele von PS3 und PS Vita, ohne zu sagen, von welcher
_PSN_SYS = {"CUSA": "PS4", "PLAS": "PS4", "PPSA": "PS5", "PCSA": "PS Vita", "PCSB": "PS Vita", "PCSE": "PS Vita",
            "NPWR": "PS3 / Vita"}


def system_of(platforms, source="", gid=""):
    """System eines Spiels aus den Plattformen: PC, sobald ein PC dabei ist (wie bisher in der
    Sammlung), sonst die erste erkannte Konsole. Ohne Plattform zählt eine Kennung von PlayStation
    (CUSA… ist PS4), sonst PC. Unbekannte Plattformen ergeben ebenfalls PC."""
    plats = [p for p in platforms if p]
    if plats and not any(_PC.search(p) for p in plats):
        for p in plats:
            for name, rx in _SYSTEMS:
                if rx.search(p):
                    return name
    if not plats and console_only([], source, gid):
        return _PSN_SYS.get(str(gid or "").strip()[:4].upper(), "PS")
    return "PC"


# Systeme, die nur aus der Retro-Liste kommen (siehe retro.py)
EXTRA_ORDER = ["Pokémon Mini", "Mega Drive", "Master System", "Game Gear", "Saturn", "Dreamcast", "PC Engine",
               "Neo Geo Pocket", "WonderSwan", "Lynx", "Atari 2600", "Atari 7800"]


def system_order(name):
    """Reihenfolge der Reiter: PC vorn, dann wie in SYSTEMS."""
    names = ["PC"] + [n for n, _ in SYSTEMS] + EXTRA_ORDER
    names.insert(names.index("PS3") + 1, "PS3 / Vita")
    names.insert(names.index("PS1") + 1, "PS")       # PlayStation ohne erkennbare Generation
    return names.index(name) if name in names else len(names)


def _split(s):
    return [x.strip() for x in str(s or "").split(",") if x.strip()]


def features(feats, tags):
    """Mehrspieler-Art und höchste Spielerzahl, soweit Playnite sie nennt („4 players in co-op“)."""
    words = {x.casefold() for x in feats + tags}
    mp = [k for k, ws in MP_RULES.items() if words & set(ws)]
    if mp or words & set(_MULTI) or any(_PLAYERS.match(w) for w in words):
        mp.insert(0, "multi")
    players = 0
    for w in words:
        m = _PLAYERS.match(w)
        if m:
            players = max(players, int(m.group(1)))
    # Bis 0.9.4 galt Splitscreen ohne Zahl als 2; ab 0.9.5 bleibt die Zahl offen (keine geratene Zahl)
    return mp, players


def genres(gen, tags):
    out = []
    for w in gen + tags:
        g = _GENRE_OF.get(w.casefold())
        if g and g not in out:
            out.append(g)
    return out


def _score(s):
    s = str(s or "").strip()
    if not re.fullmatch(r"\d{1,3}", s):
        return None
    v = int(s)
    return v if 0 <= v <= 100 else None


def _date(s):
    """Tag als JJJJ-MM-TT aus „25.03.2020“, „2020-03-25“ oder „2020“ (dann nur das Jahr)."""
    s = str(s or "").strip()
    m = re.match(r"(\d{1,2})\.(\d{1,2})\.(\d{4})", s)
    if m:
        return f"{m.group(3)}-{int(m.group(2)):02d}-{int(m.group(1)):02d}"
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", s)
    if m:
        return m.group(0)
    m = re.match(r"(\d{1,2})/(\d{1,2})/(\d{4})", s)   # englisch: Monat/Tag/Jahr
    if m:
        return f"{m.group(3)}-{int(m.group(1)):02d}-{int(m.group(2)):02d}"
    m = re.fullmatch(r"(\d{4})", s)
    return m.group(1) if m else ""


def game_key(store, gid, name, system="PC"):
    if gid and store:
        return f"{store.casefold()}:{gid}"
    # ohne Kennung: der Name, bei Konsolen mit System davor (dasselbe Spiel am PC und auf der PS4)
    return "name:" + ("" if system == "PC" else system.casefold() + ":") + titles.norm(name)


def parse(text, rows=None, stats=None):
    """Alle Spiele eines Playnite-Exports mit System (versteckte bleiben draußen). rows: schon
    gelesene Zeilen; stats bekommt die Zahl je System unter „systems“ und die der
    Konsolenspiele unter „console“."""
    from .imports import _col, _rows
    rows = rows if rows is not None else _rows(text)
    if not rows:
        return []
    h = rows[0]
    col = {
        "name": _col(h, "name", "titel", "title"),
        "id": _col(h, "spiel-id", "game id", "gameid", "spiel id"),
        "src": _col(h, "quelle", "source", "bibliothek", "library", "plattform", "platform"),
        "cat": _col(h, "kategorien", "categories"),
        "tags": _col(h, "schlagwörter", "tags"),
        "feat": _col(h, "features"),
        "gen": _col(h, "genres", "genre"),
        "comm": _col(h, "communitywertung", "community score"),
        "crit": _col(h, "expertenwertung", "critic score"),
        "user": _col(h, "nutzerwertung", "user score"),
        "rel": _col(h, "erscheinungsdatum", "release date"),
        "add": _col(h, "hinzugefügt", "added"),
        "dev": _col(h, "entwickler", "developers"),
        "pub": _col(h, "publisher", "publishers", "verlag", "verleger"),
        "hid": _col(h, "versteckt", "hidden"),
        "plat": _col(h, "plattformen", "platforms", "plattform", "platform"),
    }
    out = {}
    for row in rows[1:MAX_GAMES + 1]:
        def cell(k):
            c = col[k]
            return row[c].strip() if c is not None and c < len(row) else ""
        name = cell("name")
        if not name or cell("hid").casefold() in ("true", "ja", "1", "wahr"):
            continue
        store = store_of(cell("src")) or store_of(cell("cat"))
        system = system_of(_split(cell("plat")), store, cell("id"))
        if is_ps(system):                   # 0.10.11: PlayStation kommt später aus dem ROM-Ordner, nicht aus Playnite
            if stats is not None:
                stats["ps"] = stats.get("ps", 0) + 1
            continue
        gid = cell("id")[:40]
        guess = False
        if system == "PC" and not store and re.fullmatch(r"\d{1,7}", gid):
            store, guess = "Steam", True    # wie beim VR-Import: kleine Zahl ohne Laden ist vermutlich Steam
        tags, feats = _split(cell("tags")), _split(cell("feat"))
        mp, players = features(feats, tags)
        comm, crit = _score(cell("comm")), _score(cell("crit"))
        score, src = (comm, "Community") if comm is not None else (crit, "Kritik") if crit is not None else (None, "")
        g = {"name": name[:200], "store": store, "store_guess": guess, "id": gid if store else "",
             "mp": mp, "players": players, "genres": genres(_split(cell("gen")), tags)[:4],
             "score": score, "score_src": src, "critic": crit, "mine": _score(cell("user")),
             "released": _date(cell("rel")), "added": _date(cell("add")), "dev": _split(cell("dev"))[:1]}
        if not mp and any(f.casefold() in ("single player", "single-player", "singleplayer", "einzelspieler") for f in feats):
            g["playnite_solo"] = True
        g["dev"] = g["dev"][0][:80] if g["dev"] else ""
        pub = _split(cell("pub"))
        if pub:
            g["pub"] = pub[0][:80]
        if system != "PC":
            g["system"] = system
        k = game_key(store, g["id"], name, system)
        if k in out:                                  # derselbe Eintrag doppelt: einer genügt
            continue
        out[k] = g
        if stats is not None:
            stats.setdefault("systems", {})[system] = stats.get("systems", {}).get(system, 0) + 1
            if system != "PC":
                stats["console"] = stats.get("console", 0) + 1
    return out


# 0.10.11 (Entscheidung 02.11.2026): PlayStation-Spiele kommen später über den ROM-Ordner (Retro-Liste); aus Playnite,
# Sharenite und der gg.deals-Sammlung nimmt die Sammlung keine, auch wenn der Export sie enthält
def is_ps(system):
    return str(system or "").startswith("PS")


def drop_ps(col):
    """PlayStation-Spiele, die nicht aus der Retro-Liste stammen (frühere Playnite-Exporte), fallen weg. Gibt ihre Zahl zurück."""
    games = col.get("games") or {}
    gone = [k for k, g in games.items() if is_ps(g.get("system")) and g.get("src") != "retro"]
    for k in gone:
        del games[k]
    if gone:
        col["n"] = len(games)
    return len(gone)


ESHOP = "eshop"
ESHOP_MAX = 5000
PCVR = "pcvr"           # 0.8.9: deine VR-Titel am PC, die Playnite nicht kennt
STEAMACCT = "steamacct"  # 0.9.7: Spiele aus deinem Steam-Konto, die Playnite nicht kennt
GGCOLL = "ggcoll"        # 0.9.9: Spiele aus deiner gg.deals-Sammlung (Lesezeichen), die sonst keine Quelle kennt
VRONLY = "vr"            # 0.11.27: VR-Titel nur auf der Quest (Meta ohne Crossbuy) und Pakete, System VR
FROM_VR = (PCVR, VRONLY)  # Spiele, die aus einem VR-Titel entstehen


def _pl(v):
    """Spielerspanne [von, bis] aus dem eShopKompass, sonst None."""
    return [int(v[0]), int(v[1])] if isinstance(v, list) and len(v) == 2 and all(isinstance(x, int) for x in v) else None


# Zeile der Ansicht „Spiele“ im eShopKompass (ab 1.7.17 unter "kv"): nur diese Felder, Text und Listen gekürzt
ESHOP_KV = ("genre", "players", "max", "coop", "modes", "gs", "paid_online", "s2", "via", "mc", "mcu", "oc", "hltb",
            "hours", "size_gb", "year", "year_ok", "year_alt", "released", "developer", "publisher", "pub_alt",
            "usk", "pegi", "langs", "nin", "read", "pack", "ed")


def _plain_json(v, depth=0):
    """Nur einfache Werte (Text, Zahl, ja/nein, Listen, Wörterbücher), gekürzt; alles andere fällt weg."""
    if v is None or isinstance(v, (bool, int, float)):
        return v
    if isinstance(v, str):
        return v[:300]
    if depth >= 3:
        return None
    if isinstance(v, list):
        return [_plain_json(x, depth + 1) for x in v[:40]]
    if isinstance(v, dict):
        return {str(k)[:40]: _plain_json(x, depth + 1) for k, x in list(v.items())[:30]}
    return None


def from_eshop(items):
    """Spiele aus der Sammlung des eShopKompass (/api/sammlung) als Einträge der Sammlung, Schlüssel
    eshop:<slug>. Nur, was dort steht; was fehlt oder nicht passt, fällt weg."""
    out = {}
    for e in items[:ESHOP_MAX] if isinstance(items, list) else []:
        if not isinstance(e, dict) or not str(e.get("slug") or "").strip() or not str(e.get("title") or "").strip():
            continue
        slug = re.sub(r"[^a-z0-9-]", "", str(e["slug"]).lower())[:120]
        txt = lambda k, n=200: str(e.get(k) or "").strip()[:n]
        num = lambda k: e[k] if isinstance(e.get(k), (int, float)) and not isinstance(e.get(k), bool) else None
        off, loc, on = _pl(e.get("offline")), _pl(e.get("local")), _pl(e.get("online"))
        mp = [x for x, ok in (("couch", off and off[1] > 1), ("online", on and on[1] > 1 or e.get("online_any") is True),
                              ("coop", e.get("coop") is True)) if ok]
        mine = e.get("mine") if isinstance(e.get("mine"), dict) else {}
        out[f"{ESHOP}:{slug}"] = {
            "name": txt("title"), "system": "Switch 2" if e.get("system") == "Switch 2" else "Switch", "src": ESHOP,
            "store": "Nintendo", "id": slug, "genres": [str(x)[:40] for x in e.get("genres") or [] if isinstance(x, str)][:12],
            "mp": (["multi"] if mp else []) + mp, "players": int(e["max"]) if isinstance(e.get("max"), int) else 0,
            "pl": {k: v for k, v in (("offline", off), ("local", loc), ("online", on)) if v},
            "mc": num("mc"), "oc": num("oc"), "hours": num("hours"), "released": txt("released", 10),
            "dev": txt("developer"), "pub": txt("publisher"), "usk": txt("usk", 4), "desc": txt("desc", 1200),
            "desc_lang": "en" if e.get("desc_lang") == "en" else "de",
            "langs": [str(x)[:20] for x in e.get("langs") or [] if isinstance(x, str)][:40],
            "added": txt("bought", 10),
            "kv": {k: _plain_json(v) for k, v in (e.get("kv") if isinstance(e.get("kv"), dict) else {}).items() if k in ESHOP_KV},
            "ext_mine": {k: v for k, v in mine.items() if k in ("s", "fav", "ign") and isinstance(v, (str, bool))}}
        # 0.11.41: Bilder der Nintendo-Europa-Suche, die der eShopKompass ab 1.7.38 mitgibt; nur Nintendos Bildserver
        im = e.get("img") if isinstance(e.get("img"), dict) else {}
        sh = [str(u)[:400] for u in (im.get("shots") if isinstance(im.get("shots"), list) else []) if bilder.nintendo(u)][:bilder.MAX]
        im = {k: str(im[k])[:400] for k in ("wide", "square") if bilder.nintendo(im.get(k))}
        if im and sh:
            im["shots"] = sh        # 0.11.42: Szenen des eShops, die der eShopKompass ab 1.7.44 aus titledb mitgibt
        if im:
            out[f"{ESHOP}:{slug}"]["img"] = im
    return out


def replace_eshop(col, games):
    """Die Spiele des eShopKompass ersetzen; alle anderen bleiben. Gibt (neu, entfallen) zurück."""
    old = col.get("games") or {}
    before = {k for k, g in old.items() if g.get("src") == ESHOP}
    for k in before - set(games):
        old.pop(k)
    old.update(games)
    col["games"] = old
    col["n"] = len(old)
    col["eshop_at"] = titles.now_iso()
    return len(set(games) - before), len(before - set(games))


def link(k, g):
    if g.get("store") == "Steam" and str(g.get("id") or "").isdigit():
        return f"https://store.steampowered.com/app/{g['id']}/"
    if g.get("src") == GGCOLL and re.fullmatch(r"[a-z0-9-]{1,150}", str(g.get("id") or "")):
        return f"https://gg.deals/game/{g['id']}/"
    if g.get("store") == "GOG":
        return "https://www.gog.com/de/games?query=" + quote(g["name"], safe="")
    return ""


_STORE_SEARCH = {
    "Steam": "https://store.steampowered.com/search/?term=",
    "GOG": "https://www.gog.com/de/games?query=",
    "Epic": "https://store.epicgames.com/de/browse?q=",
    "itch": "https://itch.io/search?q=",
    "Xbox": "https://www.xbox.com/de-DE/Search/Results?q=",
    "Humble": "https://www.humblebundle.com/store/search?search=",
}


def launcher_links(g, direct):
    """Bestätigte Spielseiten und als solche gekennzeichnete Ladensuchen."""
    stores = g.get("stores") or [g.get("store") or ""]
    out = []
    if direct and g.get("src") == GGCOLL:
        out.append({"label": "gg.deals", "url": direct})
    for store in stores:
        if store == "Steam" and direct and g.get("src") != GGCOLL and not g.get("store_guess"):
            out.append({"label": store, "url": direct})
        elif store in _STORE_SEARCH:
            out.append({"label": store + " (Suche)", "url": _STORE_SEARCH[store] + quote(g["name"], safe="")})
    return out


def groupable(r):
    """Kann die Zeile mit gleichnamigen PC-Spielen anderer Launcher zusammengefasst werden (group_pc)? Ab 0.11.48 auch mit
    nur vermutetem Laden: Die Gruppe braucht dann einen Eintrag mit belegtem Laden."""
    return r["system"] == "PC" and bool(r["store"]) and not r.get("retro")


def _same_game(rows):
    """Einträge mit gleichem titles.same-Schlüssel in Gruppen desselben Spiels (0.11.48, Entscheidung 17.12.2026):
    dieselbe IGDB-ID, eine Fassung laut IGDB (version_parent, etwa „Enhanced Edition“; ein Remake ist dort ein eigenes
    Spiel) oder, wo eine IGDB-Angabe fehlt: kein widersprechendes Jahr und verschiedene Läden oder dasselbe Jahr (zwei
    Steam-IDs eines Spiels, „GOTY“ gegen „Game of the Year Edition“)."""
    parent = list(range(len(rows)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for i, a in enumerate(rows):
        for j in range(i + 1, len(rows)):
            b = rows[j]
            ia, ib = a.get("ig_id"), b.get("ig_id")
            if ia and ib:
                ok = ia == ib or a.get("ig_vp") == ib or b.get("ig_vp") == ia or (a.get("ig_vp") and a.get("ig_vp") == b.get("ig_vp"))
            else:
                ya, yb = str(a.get("year") or "")[:4], str(b.get("year") or "")[:4]
                ok = not (ya and yb and ya != yb) and (a["store"] != b["store"] or bool(ya and ya == yb))
            if ok:
                parent[find(i)] = find(j)
    out = {}
    for i, r in enumerate(rows):
        out.setdefault(find(i), []).append(r)
    return list(out.values())


def group_pc(rows):
    """Eine Zeile je PC-Spiel mit mehreren eindeutig verschiedenen Launchern."""
    def player_modes(r):
        counts = {mode: value[0] for mode, value in (r.get("plm") or {}).items()}
        # 0.11.99: die Zahl von LaunchBox hängt am Namen, nicht am Launcher; sie macht keinen Unterschied zwischen ihnen
        modes = (set(r.get("mp") or []), 0 if r.get("pl_src") == LBOX else r.get("players") or 0, counts)
        return (*modes, not any(modes) and bool(r.get("solo_src")))

    buckets = {}
    for r in rows:
        if groupable(r):
            buckets.setdefault(titles.same(r["name"]), []).append(r)
    hidden = set()
    for group in (g for b in buckets.values() for g in _same_game(b)):
        if len(group) < 2 or all(r["guess"] for r in group):
            continue
        group.sort(key=lambda r: (r["guess"], r.get("src") != "steam", r["store"] != "Steam", len(r["name"]), r["key"]))
        main, *others = group
        hidden.update(r["key"] for r in others)
        main["aliases"] = [r["key"] for r in others]
        main["stores"] = list(dict.fromkeys(s for r in group for s in r.get("stores") or [r["store"]]))
        main["launcher_links"] = list({l["url"]: l for r in group for l in r.get("launcher_links", ())}.values())
        # 0.11.5: Recherchen hängen am Schlüssel des Spiels; stand eine an einer jetzt ausgeblendeten Fassung, gilt sie
        # für die Zeile (sonst verschwände sie, wenn eine neue Fassung die Gruppe anführt)
        for f in ("uevr_r", "vrmod_r", "genre_r", "players_r", "clip"):
            if not main.get(f):
                got = next((r[f] for r in others if r.get(f)), None)
                if got:
                    main[f] = got
        main_modes = player_modes(main)
        launcher_players = []
        for r in others:
            modes = player_modes(r)
            if any(modes):
                fields = ("store", "stores", "mp", "mpc", "players", "plm", "pl_src", "pl_doubt", "pl_local", "solo_src", "solo_alt", "src", "ig")
                launcher_players.append(dict({k: r[k] for k in fields if r.get(k)}, different=modes != main_modes))
        if launcher_players:
            main["launcher_players"] = launcher_players
    return [r for r in rows if r["key"] not in hidden]


def gem(g):
    """Geheimtipp-Wert G von 0 bis 1: gute Wertung w, wenig Bekanntheit n (Steam-Rezensionen).
    G = (w - 70) / 30 * (1 - log10(n + 1) / 5), 0 unter 70 oder ab 100.000 Rezensionen. Nur mit
    mindestens 50 Rezensionen; sonst 0 und zweiter Wert True (noch keine Aussage). Die
    Wertungen aus Playnite zählen nicht (Entscheidung 22.10.2026: zu unzuverlässig)."""
    rev = g.get("rev") or {}
    n = rev.get("n") if isinstance(rev.get("n"), int) else None
    w = rev.get("pct")
    if n is None or n < 50 or w is None:
        return 0.0, True
    if w < 70:
        return 0.0, False
    return round((w - 70) / 30 * max(0.0, 1 - math.log10(n + 1) / 5), 2), False


STEAM_CAN = {"Action", "Strategie", "Rollenspiel", "Casual", "Rennen", "Sport", "Abenteuer", "Simulation"}


def check(r, st):
    """Playnite mit den Steam-Details abgleichen. Was beide sagen, gilt als bestätigt (gc, mpc,
    year_ok); was nur eine Quelle sagt, bleibt drin und wird in der Oberfläche mit ≈ markiert.
    Genres, die Steam gar nicht kennt (Puzzle, Horror …), kann Steam weder bestätigen noch
    widerlegen: sie stehen in gx. src: „steam“ (abgeglichen) oder „playnite“ (nur eine Quelle)."""
    r["src"], r["gc"], r["gx"], r["mpc"], r["year_ok"], r["vr"] = "playnite", [], [], [], False, False
    if not st.get("ok"):
        return
    r["src"], r["vr"], r["guess"] = "steam", bool(st.get("vr")), False
    r["screenshot"] = st.get("screenshot") or ""
    if st.get("movie"):
        r["movie"] = st["movie"]                 # 0.11.13: Video der Steam-Seite
    if len(prices.unpack_shots(st.get("shots"))) > 1:
        r["shots"] = prices.unpack_shots(st["shots"])                # 0.11.14: weitere Spielszenen, erst beim Aufklappen geladen
    r["steam_solo"] = bool(st.get("solo"))
    if r["steam_solo"]:
        r["solo_src"] = "Steam"
    sg, sm = set(st.get("genres") or []), set(st.get("mp") or [])
    r["gc"] = [x for x in r["genres"] if x in sg]
    r["gx"] = [x for x in r["genres"] if x not in STEAM_CAN]
    r["genres"] = r["genres"] + sorted(sg - set(r["genres"]))
    r["mpc"] = [x for x in r["mp"] if x in sm]
    r["mp"] = r["mp"] + [x for x in MP_LABEL if x in sm and x not in r["mp"]]
    # Einzelheiten (0.7.1): Steam vor Playnite bei Entwickler und Verlag
    if st.get("xp"):
        r["xp"] = {"on": True, "with": [], "src": "Steam"}       # 0.10.0: Kategorie „Plattformübergreifender Mehrspielermodus“
    r.update(mc=st.get("mc"), desc=st.get("desc") or "", sdate=st.get("date") or "",
             slangs=st.get("langs") or 0, sde=st.get("de"))
    if st.get("devs"):
        r["dev"] = ", ".join(st["devs"])
    if st.get("pubs"):
        r["pub"] = ", ".join(st["pubs"])
    y = st.get("year") or ""
    r["year_ok"], r["syear"] = bool(y) and y == r["year"], y
    if y and not r["year"]:
        r["year"] = y                   # nur Steam kennt das Jahr: übernommen, ≈


def merge_pcgw(r, pc):
    """PCGamingWiki (0.9.5): Spieler je Art aus „Network/Multiplayer“ (lokal, LAN, online). Nennen IGDB und
    PCGamingWiki dieselbe Zahl, gilt sie als bestätigt; sonst gilt PCGamingWiki (am PC gepflegt), IGDBs Zahl
    bleibt als dritter Wert für den Tooltip. Die Arten zählen wie bei Steam und IGDB zum Abgleich."""
    if not pc.get("page"):
        return
    # Crossplay (0.10.0): PCGamingWiki nennt auch die Plattformen; sagt Steam ja und PCGamingWiki nein, steht der Widerspruch da
    sx = r.get("xp")
    if pc.get("xp") is True:
        r["xp"] = {"on": True, "with": pc.get("xpw") or [], "src": "PCGamingWiki, Steam" if sx else "PCGamingWiki"}
    elif pc.get("xp") is False:
        r["xp"] = dict(sx, doubt="PCGamingWiki: kein Crossplay") if sx else {"on": False, "with": [], "src": "PCGamingWiki"}
    kinds = list(pc.get("mp") or []) + (["coop"] if pc.get("coop") else [])
    if kinds:
        r["srcs"] = r.get("srcs", []) + ["PCGamingWiki"]
        r["mpc"] = list(dict.fromkeys((r.get("mpc") or []) + [x for x in r["mp"] if x in kinds + ["multi"]]))
        r["mp"] = (["multi"] if "multi" not in r["mp"] else []) + r["mp"] + [x for x in kinds if x not in r["mp"]]
    plm = r.setdefault("plm", {})
    for m, n in (pc.get("pl") or {}).items():
        if not isinstance(n, int) or n < 2:
            continue
        old = plm.get(m)
        # 0.11.90: vorher kann hier auch DekuDeals stehen; der dritte Wert ist nur für IGDB
        plm[m] = [n, f"{old[1]}, PCGamingWiki"] if old and old[0] == n else [n, "PCGamingWiki"] + ([old[0]] if old and old[1] == "IGDB" else [])
    if plm:
        top = max(v[0] for v in plm.values())
        r["players"] = top
        r["pl_src"] = ", ".join(sorted({x for v in plm.values() if v[0] == top for x in v[1].split(", ")}))


PL_GERAET = ("DekuDeals", "libretro", "GameTDB")     # ihre 1 gilt für ein Gerät, nicht für online (0.11.90)


def pl_check(r):
    """Spielerzahl auf Widersprüche prüfen, nachdem alle Quellen zusammengeführt sind (0.11.89).
    - Nennt eine Quelle Mehrspieler, gilt eine Höchstzahl unter 2 nicht (etwa DekuDeals „1“ bei einem Online-Modus laut
      Steam). Die Zahl fällt weg, die Oberfläche zeigt „2+“ violett; was die Quelle sagte, steht in pl_doubt.
      Ab 0.11.90 kein Widerspruch, wenn die 1 nur für ein Gerät gilt (DekuDeals „Offline: 1“) und niemand Mehrspieler an
      einem Gerät nennt: Dann steht sie in pl_local, und nur die Zahl online ist unbekannt.
    - Die Höchstzahl ist nie kleiner als die Zahl einer einzelnen Art (Koop und Zahlen aus der Recherche eingeschlossen).
    - Ab 0.11.93: Nennt eine Quelle zwei oder mehr Spieler, ist es ein Mehrspieler-Spiel, auch wenn eine andere (meist IGDB
      bei Retro-Spielen) nur Einzelspieler führt. Wer das sagt, steht in solo_alt. „Nur Einzelspieler“ laut Steam oder
      Recherche hat die Zahl vorher schon entfernt."""
    plm = r.get("plm") or {}
    if plm:
        top = max(v[0] for v in plm.values())
        if top > (r.get("players") or 0):
            r["players"] = top
            r["pl_src"] = ", ".join(sorted({x for v in plm.values() if v[0] == top for x in v[1].split(", ")}))
    if r.get("mp") and 0 < (r.get("players") or 0) < 2:
        src = r.get("pl_src") or "Playnite"
        lokal = {"couch", "split"} & set(r["mp"])
        r["pl_local" if src in PL_GERAET and not lokal else "pl_doubt"] = {"n": r["players"], "src": src}
        r["players"], r["pl_src"] = 0, ""
        for f in ("pl_ok", "pl_tdb", "pl_deku", "pl_wd"):
            r.pop(f, None)
    if (r.get("players") or 0) > 1 and "multi" not in (r.get("mp") or []):
        r["mp"] = ["multi"] + [m for m in ("online", "couch") if m in plm and m not in (r.get("mp") or [])] + (r.get("mp") or [])
        solo = r.pop("solo_src", "")
        if solo:
            r["solo_alt"] = solo


LBOX = "LaunchBox"


def _lbox():
    from . import launchbox             # lädt selbst collection
    return launchbox.laden()


def merge_lb(r, lb):
    """LaunchBox (0.11.99), nach allen anderen Quellen und nach pl_check: füllt nur die Lücke, wenn eine Quelle Mehrspieler
    nennt, aber keine eine Zahl. Ihre Höchstzahl sagt nicht, ob sie online oder an einem Gerät gilt; sie steht deshalb nie
    in plm, und die Oberfläche zeigt sie violett. Eine 1 zählt nicht: Sie kann das eine Gerät meinen."""
    if not lb or lb["n"] < 2:
        return
    r["players"], r["pl_src"] = lb["n"], LBOX
    r.pop("pl_doubt", None)
    r.pop("pl_local", None)


RECH, RECH_OK = "Recherche", "Recherche mit zwei Quellen"


def merge_players_r(r, p):
    """Recherche zur Spielerzahl (0.11.91, r_players): Zahlen je Art, wo keine Datenbank eine nennt. Nennen zwei Websites den
    Beleg, gilt die Zahl als bestätigt (RECH_OK, nicht violett). „einzel“: doch kein Mehrspieler."""
    r["players_r"] = p
    src = RECH_OK if len(titles.hosts(p.get("quellen"))) > 1 else RECH
    if p.get("v") == "einzel":
        r.update(mp=[], mpc=[], players=0, plm={}, pl_src="", solo_src=src)
        return
    if p.get("v") != "mehr":
        return
    if p.get("off") == 1:               # an einem Gerät nur einer: lokale Arten der anderen Quellen gelten nicht
        r["mp"] = [m for m in r["mp"] if m not in ("couch", "split")]
        r["mpc"] = [m for m in r.get("mpc") or [] if m not in ("couch", "split")]
        for m in ("couch", "split", "coop_off"):
            (r.get("plm") or {}).pop(m, None)
    plm = r.setdefault("plm", {})
    for f, m in (("on", "online"), ("off", "couch"), ("coop_on", "coop_on"), ("coop_off", "coop_off")):
        if (p.get(f) or 0) > 1 and m not in plm:
            plm[m] = [p[f], src]
            kinds = ["multi"] + (["online" if f.endswith("on") else "couch"]) + (["coop"] if f.startswith("coop") else [])
            r["mp"] = r["mp"] + [k for k in kinds if k not in r["mp"]]


def steam_solo(r):
    """Einzelspieler laut Steam hat Vorrang vor den plattformübergreifenden Angaben."""
    if r.get("steam_solo"):
        r.update(mp=[], mpc=[], players=0, plm={}, pl_src="")
        r.pop("xp", None)


STAG_N = 8              # nur die meistgenannten Schlagwörter; weiter hinten stehen oft Einzelmeinungen
STAG_FILL = 3


def merge_stag(r, tags):
    """Steam-Schlagwörter (seit 0.8.3 für das Lenkrad gelesen) als Genre-Quelle (0.11.52): Sie bestätigen, was schon
    dasteht, auch Genres, die Steam selbst nicht führt (Puzzle, Horror …). Neue bringen sie nur, wo sonst keine Quelle
    ein Genre nennt, höchstens STAG_FILL, sonst wüchse die Liste mit jedem Schlagwort."""
    tg = genres([], [str(x).strip() for x in tags[:STAG_N]])
    if not tg:
        return
    if not r["genres"]:
        r["genres"] = tg[:STAG_FILL]
    r["gc"] = list(dict.fromkeys((r.get("gc") or []) + [x for x in r["genres"] if x in tg]))
    if "Steam" not in r["srcs"]:
        r["srcs"] = r["srcs"] + ["Steam"]


def merge_research(r, res):
    """Genre laut Recherche (0.11.52; den Auftrag dazu gibt es seit 0.11.56 nicht mehr, übernommene Antworten gelten weiter): Sie gilt, wo sonst nichts belegt ist. Ein Genre, das nur
    eine andere Quelle nennt und die Recherche nicht, fällt weg; was beide sagen, ist bestätigt."""
    got = [x for x in res.get("g") or [] if x in GENRES]
    if not got:
        return
    sure = r.get("gc") or []
    both = [x for x in got if x in r["genres"]]
    r["genres"] = got + [x for x in sure if x not in got]
    r["gc"] = list(dict.fromkeys(sure + both))
    r["srcs"] = r["srcs"] + ["Recherche"]


def merge_igdb(r, ig):
    """IGDB (0.8.0) in eine Zeile, mit fester Rangfolge je Feld. Was IGDB und eine andere Quelle beide sagen,
    gilt als bestätigt (gc, mpc wie beim Abgleich mit Steam); was nur eine sagt, zeigt die Oberfläche violett.
    - Wertung: Steam-Rezensionen (ab 50), sonst IGDB-Kritiken (ab 3), sonst IGDB gesamt (ab 10); Ersatz ist
      IGDB gesamt und am PC jede IGDB-Wertung
    - Spielzeit: IGDB (normal, sonst eilig)
    - Spieler: IGDB (höchste Zahl online oder an einer Konsole), sonst Playnite (Ersatz)
    - Genre und Mehrspieler: alle Quellen zusammen, bestätigt, was zwei nennen
    - Beschreibung, Jahr, Entwickler, Verlag: Steam, sonst IGDB (Beschreibung auf Englisch)"""
    r["ig"], r["srcs"] = True, r.get("srcs", []) + ["IGDB"]
    ig_g = genres(ig.get("genres") or [], [])
    # Kennt sonst keine Quelle Genres (Konsolen, Retro), widerspricht niemand: dann gilt IGDB als bestätigt
    r["gc"] = list(dict.fromkeys((r.get("gc") or []) + [x for x in r["genres"] if x in ig_g] + (ig_g if not r["genres"] else [])))
    r["genres"] = r["genres"] + [x for x in ig_g if x not in r["genres"]]
    ig_m = igdb.mp_kinds(ig)
    if (not ig_m and not ig.get("foreign_modes")
            and any(m.casefold() == "single player" for m in ig.get("modes") or [])):
        r.setdefault("solo_src", "IGDB")
    r["mpc"] = list(dict.fromkeys((r.get("mpc") or []) + [x for x in r["mp"] if x in ig_m] + (ig_m if not r["mp"] else [])))
    r["mp"] = r["mp"] + [x for x in ig_m if x not in r["mp"]]
    # Spieler je Art (0.9.5): online, lokal, Koop online, Koop lokal; als [Zahl, Quelle]
    plm = r.setdefault("plm", {})
    for m, f in (("online", "on"), ("couch", "off"), ("coop_on", "coop_on_n"), ("coop_off", "coop_off_n")):
        if (ig.get(f) or 0) > 1:
            plm[m] = [int(ig[f]), "IGDB"]
    n = max(ig.get("on") or 0, ig.get("off") or 0)
    if n > 1:
        r["players"], r["pl_src"] = n, "IGDB"
    elif r["players"]:
        r["pl_src"] = "Playnite"
    if r["score"] is None:
        if ig.get("crit") is not None:
            r.update(score=ig["crit"], score_src="IGDB Kritik", score_n=ig.get("crit_n") or 0)
        elif ig.get("total") is not None:
            r.update(score=ig["total"], score_src="IGDB gesamt", score_n=ig.get("total_n") or 0, score_alt=True)
        if r["score"] is not None and r["system"] == "PC":
            r["score_alt"] = True           # am PC zählt Steam zuerst, IGDB ist Ersatz
    if ig.get("crit") is not None and r["score_src"] != "IGDB Kritik":
        r["icrit"] = ig["crit"]
    h = ig.get("hours") or {}
    if h.get("h"):
        r.update(hours=h["h"], hours_all=h.get("all"), hours_n=h.get("n") or 0, hours_src="IGDB")
    if not r.get("desc") and ig.get("desc"):
        r["desc"], r["desc_lang"], r["desc_src"] = ig["desc"], "en", "IGDB"
    if not r["year"] and ig.get("year"):
        r["year"], r["year_src"] = ig["year"], "IGDB"
    if ig.get("year") and r.get("src") != "steam":
        r["year_ok"] = r["year"] == ig["year"]
    r["iyear"] = ig.get("year") or ""
    # 0.10.12: genauer Tag von IGDB, wenn sonst keiner da ist und das Jahr passt (Erschienen in den Einzelheiten)
    if not r.get("rel") and ig.get("date") and ig["date"][:4] == r["year"]:
        r["rel"] = ig["date"]
    if not r["dev"] and ig.get("dev"):
        r["dev"] = ig["dev"]
    if not r["pub"] and ig.get("pub"):
        r["pub"] = ig["pub"]
    if ig.get("name") and titles.norm(ig["name"]) != titles.norm(r["name"]):
        r["iname"] = ig["name"]


_VR_NAME = re.compile(r"(?i)(?<![\w-])VR(?![\w-])")


def vr_name(name):
    """Nennt der Name VR als eigenes Wort („Moon Rover VR“, nicht „Revolver“)? Nur ein Hinweis."""
    return bool(_VR_NAME.search(name or ""))


def _light_rows(games):
    """PC-Spiele der Sammlung als knappe Zeilen für vr_links, ohne die Spiele aus VR-Titeln (0.11.27)."""
    out = []
    for k, g in games.items():
        if g.get("src") in FROM_VR + ("retro", ESHOP) or (g.get("system") or "PC") != "PC":
            continue
        r = {"key": k, "name": g.get("name") or "", "system": "PC", "guess": bool(g.get("store_guess"))}
        if g.get("store") == "Steam" and str(g.get("id") or "").isdigit():
            r["steam_id"] = str(g["id"])
        out.append(r)
    return out


def _pcvr_wanted(col, data):
    """Ein Spiel je gekauftem VR-Titel, den sonst kein Spiel der Sammlung führt (ab 0.11.27 Schritt 4 des Konzepts „ein
    Spiel, mehrere Fassungen“): {Schlüssel: Spiel}. Ob ein anderes Spiel ihn führt, entscheidet dieselbe Regel wie die
    Verbindung (vr_links). Am PC spielbar (am PC gekauft oder Meta mit Crossbuy) heißt „pcvr:<Titel>“ mit System PC
    (seit 0.8.9); nur auf der Quest oder ein Paket heißt „vr:<Titel>“ mit System VR und steht nur in „Alle“ und VR."""
    from . import library
    covered = vr_links(_light_rows(col.get("games") or {}), data, col)
    out = {}
    for k, t in data["titles"].items():
        o = t.get("owned") or {}
        if not (o.get("pc") or o.get("meta")) or k in covered:
            continue
        sid = str(t.get("steam_appid") or "")
        g = {"name": t["name"], "id": sid if sid.isdigit() else "", "from_vr": k, "added": t.get("added") or "",
             "mp": [], "players": 0, "genres": [], "released": "", "dev": "", "pub": ""}
        pc = o.get("pc") or (o.get("meta") and library.crossbuy(t)[0])
        if pc and not titles.is_bundle(t):
            label = (o.get("pc") or {}).get("label") or ("Meta (Crossbuy)" if not o.get("pc") else "PC")
            out["pcvr:" + k] = dict(g, system="PC", src=PCVR, store=label)
        else:
            out["vr:" + k] = dict(g, system="VR", src=VRONLY, store="Meta" if o.get("meta") else (o.get("pc") or {}).get("label") or "PC")
    return out


def flat_titles(col, data):
    """VR-Titel, die gar kein VR-Spiel sind (0.11.56): Schlüssel aller Titel ohne Meta-ID und ohne gültige Steam-ID, die
    nur am PC gekauft sind und deren als falsch gelöste Steam-App (steam_wrong) als eigenes Spiel in der Sammlung steht und
    laut Steam kein VR hat. Steht noch aus, ob es eine Quest-Fassung gibt (weder meta_miss noch meta_none), bleibt der Titel."""
    apps = {str(g.get("id")): g for g in (col.get("games") or {}).values()
            if g.get("store") == "Steam" and g.get("src") not in FROM_VR and str(g.get("id") or "").isdigit()}
    inside = {x for t in data["titles"].values() for x in t.get("contains") or []}
    out = []
    for k, t in data["titles"].items():
        own = t.get("owned") or {}
        if t.get("meta_id") or t.get("steam_appid") or t.get("contains") or k in inside or t.get("wish") or own.get("meta") \
                or not own.get("pc") or not (t.get("meta_none") or t.get("meta_miss")):
            continue
        st = [apps[a].get("steam") or {} for a in t.get("steam_wrong") or [] if a in apps and titles.norm(apps[a]["name"]) == titles.norm(t["name"])]
        if st and all(x.get("ok") and x.get("vr") is False for x in st):
            out.append(k)
    return out


def drop_flat(col, data):
    """Die Titel aus flat_titles aus der VR-Liste nehmen; in der Sammlung bleiben sie als PC-Spiele. Liefert ihre Namen."""
    return [titles.drop(data, k, "laut Steam ohne VR")["name"] for k in flat_titles(col, data)]


KEEP = ("rev", "steam", "mark", "igdb", "pcgw", "nexus", "stag", "tdb", "deku", "wiki", "play", "igdb_n", "gog", "sgdb")


def sync_pcvr(col, data):
    """Spiele aus deinen VR-Titeln (_pcvr_wanted) in collection.json (0.8.9, ab 0.11.27 auch nur auf der Quest), damit
    die Abrufe sie wie jedes Spiel nehmen. Abgerufenes bleibt; führt inzwischen ein anderes Spiel den Titel oder gilt er
    nicht mehr, fällt der Eintrag weg. Gibt (neu, entfallen) zurück."""
    games = col.setdefault("games", {})
    want = _pcvr_wanted(col, data)
    gone = [k for k, g in games.items() if g.get("src") in FROM_VR and k not in want]
    for k in gone:
        del games[k]
    new = 0
    for k, g in want.items():
        o = games.get(k)
        if o is None:
            new += 1
        else:
            for f in KEEP:
                if f in o:
                    g[f] = o[f]
        if o != g:
            games[k] = g
    col["n"] = len(games)
    return new, len(gone)


def sync_steam(col, data):
    """Spiele aus deinem Steam-Konto (GetOwnedGames, data["steam_play"]), die weder Playnite noch die VR-Titel am PC
    kennen, als eigene Spiele unter „steam:<App-ID>“ (0.9.7), damit die Sammlung nicht vom Stand des letzten
    Playnite-Exports abhängt. Abgerufenes bleibt; kennt Playnite die App inzwischen oder steht sie nicht mehr im
    Konto, fällt der Eintrag weg. Ohne gelesenes Konto bleibt alles, wie es ist. Gibt (neu, entfallen) zurück."""
    games = col.setdefault("games", {})
    sp = data.get("steam_play") or {}
    if not sp:
        return 0, 0
    names = data.get("steam_apps") or {}
    known = {str(g.get("id")) for k, g in games.items() if g.get("src") != STEAMACCT
             and str(g.get("id") or "").isdigit() and (g.get("store") == "Steam" or g.get("src") in FROM_VR)}
    vr = {str(t.get("steam_appid")) for t in data["titles"].values() if t.get("steam_appid")}
    gone = [k for k, g in games.items() if g.get("src") == STEAMACCT and (str(g.get("id")) not in sp or str(g.get("id")) in known)]
    for k in gone:
        del games[k]
    new = 0
    for app, v in sp.items():
        k = "steam:" + app
        if app in known or app in vr or (k in games and games[k].get("src") != STEAMACCT):
            continue
        name = (v[2] if len(v) > 2 else "") or (names.get(app) or {}).get("name") or ""
        if not name:
            continue
        if k not in games:
            new += 1
            games[k] = {"name": name[:200], "store": "Steam", "id": app, "src": STEAMACCT, "mp": [], "players": 0,
                        "genres": [], "released": "", "added": "", "dev": "", "pub": ""}
        else:
            games[k]["name"] = name[:200]
    col["n"] = len(games)
    return new, len(gone)


# 0.10.10: gg.deals führt in der Sammlung auch Konsolenspiele, erkennbar am Zusatz „(PS4)“, „(PS4 & PS5)“, „(Xbox …)“
# oder „(Switch)“ hinter dem Namen; die gehören nicht in die Sammlung PC
_GG_CONSOLE = re.compile(r"\((?:PS ?[1-5]|PS Vita|PSP|Xbox|Switch|Nintendo)\b[^()]*\)\s*$")


def gg_console(name):
    return bool(_GG_CONSOLE.search(str(name or "")))


def steam_names(games, data=None):
    """Namen, die Steam den Spielen mit belegter Steam-ID gibt (0.11.52). gg.deals nennt Spiele wie Steam; heißt eines im
    Playnite-Export anders (früherer Name, ohne Zusatz), stand es bis 0.11.51 zweimal in der Sammlung."""
    return {n for g in games.values() if g.get("src") not in (GGCOLL, "retro", ESHOP)
            for n in [(g.get("steam") or {}).get("name")] if n and not doubtful(g, data)}


def adopt(col, data, old, new):
    """Dasselbe Spiel unter neuem Schlüssel (0.11.53): Entscheidungen, Recherchen und Mein Stand (data["marks"]) ziehen mit,
    der alte Eintrag geht. Danach eingaben.save für den neuen Schlüssel aufrufen."""
    a, b = col["games"].pop(old), col["games"][new]
    for f in (*eingaben.FIELDS, "mark"):
        if f in a and f not in b:
            b[f] = a[f]
    marks = (data or {}).get("marks") or {}
    if old in marks:
        marks.setdefault(new, marks[old])
        del marks[old]


def sync_gg(col, data):
    """Spiele aus deiner gg.deals-Sammlung (data["gg_coll"], Lesezeichen „Seite lesen“, 0.9.9) unter „gg:<Slug>“, wenn
    weder Playnite noch das Steam-Konto noch die VR-Titel am PC sie unter demselben Namen führen. gg.deals führt
    Spiele aus Steam, GOG, Epic und weiteren Launchern zusammen; der Launcher kommt aus der Karte auf der Seite.
    Steht ein Spiel nicht mehr in der Sammlung oder kennt es inzwischen eine andere Quelle, fällt es weg.
    Ohne gelesene Sammlung bleibt alles, wie es ist. Gibt (neu, entfallen) zurück."""
    games = col.setdefault("games", {})
    gc = data.get("gg_coll") or {}
    if not isinstance(gc.get("items"), list):
        return 0, 0
    other = {titles.norm(g.get("name") or "") for g in games.values()
             if g.get("src") != GGCOLL and (g.get("system") or "PC") == "PC" and g.get("src") not in ("retro", ESHOP)}
    other |= {titles.norm(n) for n in steam_names(games, data)}      # 0.11.52: bei Steam umbenannt, gg.deals nennt den neuen Namen
    want = {}
    for it in gc["items"]:
        n = titles.norm(it.get("name") or "")
        if not n or n in other or gg_console(it.get("name")) or not re.fullmatch(r"[a-z0-9-]{1,150}", str(it.get("slug") or "")):
            continue
        stores = [x for x in it.get("stores") or [] if isinstance(x, str)]
        want["gg:" + it["slug"]] = {"name": str(it["name"])[:200], "store": stores[0] if stores else "", "stores": stores[:6],
                                    "id": it["slug"], "src": GGCOLL, "mp": [], "players": 0, "genres": [], "released": "",
                                    "added": "", "dev": "", "pub": ""}
    gone = [k for k, g in games.items() if g.get("src") == GGCOLL and k not in want]
    # 0.11.53: führt es jetzt Playnite, das Steam-Konto oder ein VR-Titel, gehen Entscheidungen und Mein Stand dorthin
    marks = data.get("marks") or {}
    mine = [k for k in gone if k in marks or any(f in games[k] for f in eingaben.FIELDS)]
    by = {}
    for k, g in games.items() if mine else ():
        if g.get("src") not in (GGCOLL, "retro", ESHOP) and (g.get("system") or "PC") == "PC":
            by.setdefault(titles.norm(g.get("name") or ""), k)
            if (g.get("steam") or {}).get("name") and not doubtful(g, data):
                by.setdefault(titles.norm(g["steam"]["name"]), k)
    moved = [(k, by[n]) for k in mine for n in [titles.norm(games[k]["name"])] if n in by]
    for a, b in moved:
        adopt(col, data, a, b)
    if moved:
        eingaben.save(col, [b for _, b in moved])
    for k in gone:
        games.pop(k, None)
    new = 0
    for k, g in want.items():
        o = games.get(k)
        if o is None:
            new += 1
        elif o.get("src") != GGCOLL:
            continue
        else:
            g = dict(o, **{f: g[f] for f in ("name", "store", "stores", "id", "src")})   # Abgerufenes bleibt
        games[k] = g
    col["n"] = len(games)
    return new, len(gone)


# Angaben, die ein Spiel mit VR-Titel aus dessen Spielinfos übernimmt, wenn die Sammlung keine hat (0.11.29)
VR_FILL = (("genres", ("genres", "gc")), ("year", ("year", "year_src")), ("dev", ("dev",)), ("pub", ("pub",)),
           ("desc", ("desc", "desc_lang", "desc_src")), ("hours", ("hours", "hours_all", "hours_src")))


def _vr_fill(r, t):
    """Ein Spiel mit VR-Titel zeigt überall dieselben Angaben (0.11.29): die Zeile der Sammlung gilt (Steam vor Playnite
    vor Meta, Entscheidung 16.12.2026), Lücken füllen die Spielinfos des VR-Titels (library.info: Steam-Details und IGDB
    des Titels, Spielerzahl und Spielfläche aus der Recherche). Die Oberfläche nimmt danach auch im Reiter VR diese
    Zeile statt eigener Angaben."""
    if not isinstance(t, dict):
        return
    from . import library
    inf = library.info(t)
    used = False
    for need, fields in VR_FILL:
        if not r.get(need) and inf.get(need):
            for f in fields:
                if inf.get(f) is not None:
                    r[f] = inf[f]
            used = True
    plm = dict(r.get("plm") or {})
    for mode, v in (inf.get("plm") or {}).items():
        if mode not in plm and (v[1] == "Recherche" or not r.get("players")):
            plm[mode] = v                   # Spielerzahl je Art nur, wo die Sammlung für diese Art nichts nennt
    if plm != (r.get("plm") or {}):
        r["plm"] = plm
        r["mp"] = list(dict.fromkeys((r.get("mp") or []) + [m for m in (inf.get("mp") or []) if m in plm or m == "multi"]))
        if not r.get("players") and inf.get("players"):
            r["players"] = inf["players"]
        pl_check(r)
        used = True
    if not r.get("pa") and inf.get("pa"):
        r["pa"] = inf["pa"]
        used = True
    if used and "VR-Titel" not in (r.get("srcs") or []):
        r["srcs"] = (r.get("srcs") or []) + ["VR-Titel"]


def _vr_mark(rows, data, links):
    """VR am PC (0.8.7, ab 0.11.27 über die Verbindung): ein Spiel, das ein VR-Titel im Tool ist, trägt „VR“, ebenso
    Steam-Spiele, die Steam als VR kennt (Details oder VR-Prüfung im Store); nennt nur der Name VR, ist das ein Hinweis
    (vr_guess). Eine Variante mit eigenem Namen und eigener Steam-ID ist kein VR-Titel im Tool."""
    apps, linked = (data or {}).get("steam_apps") or {}, set((links or {}).values())
    for r in rows:
        if r["system"] != "PC" or r.get("retro") or r.get("eshop"):
            continue
        sid = r["key"][6:] if r["key"].startswith("steam:") else r.get("steam_id") or ""
        if r["guess"]:
            sid = ""                        # 0.10.29: vermutete Steam-ID zählt nicht
        if r.get("from_vr") or r["key"] in linked:
            r.update(vr=True, vr_src="VR-Titel im Tool")
        elif r.get("vr"):
            r["vr_src"] = "Steam"
        elif sid and (apps.get(sid) or {}).get("vr"):
            r.update(vr=True, vr_src="VR-Prüfung im Steam-Store")
        elif vr_name(r["name"]):
            r.update(vr=True, vr_guess=True, vr_src="nur der Name")


def merge_retro(r, g):
    """Retro (0.8.8): Spielinfos aus der libretro-database, dann deine Ordner-Liste als erste Quelle.
    - libretro: Genre und Spielerzahl wie IGDB (bestätigt, was beide sagen; nennt sonst niemand ein Genre, gilt es),
      Erscheinen, Entwickler, Verlag, Beschreibung (englisch) nur, wo nichts anderes steht
    - Ordner-Liste: dein Titel ist der Name, dein Genre steht vorn und gilt als bestätigt; Reihe, Untergruppe und
      Ordner stehen in den Einzelheiten. Widerspricht libretro oder IGDB beim Genre, nennt es own_diff"""
    lr = g.get("lr") or {}
    if lr:
        r["srcs"] = r["srcs"] + ["libretro"]
        lg = genres(lr.get("genre") or [], [])
        r["gc"] = list(dict.fromkeys((r.get("gc") or []) + [x for x in r["genres"] if x in lg] + (lg if not r["genres"] else [])))
        r["genres"] = r["genres"] + [x for x in lg if x not in r["genres"]]
        r["lgen"] = lr.get("genre") or []
        if lr.get("users"):
            if r.get("pl_src") == "IGDB" and r["players"] == lr["users"]:
                r["pl_ok"] = True
            elif not r["players"] or r.get("pl_src") != "IGDB":
                r["players"], r["pl_src"] = lr["users"], "libretro"
        rel = lr.get("rel") or ""
        if rel:
            if r["year"]:
                r["year_ok"] = r["year"] == rel[:4]
            else:
                r.update(year=rel[:4], year_src="libretro", rel=rel)
            r["lyear"] = rel[:4]
        for f in ("dev", "pub"):
            if lr.get(f) and not r.get(f):
                r[f] = lr[f]
        if lr.get("desc") and not r.get("desc"):
            r["desc"], r["desc_lang"], r["desc_src"] = lr["desc"], "en", "libretro"
        r["lname"] = lr.get("n") or ""
    own = g.get("own") or {}
    if own:
        r["srcs"] = ["Ordner-Liste"] + r["srcs"]
        from . import retro
        t = retro.article_front(own.get("title") or "")
        if t and t != r["name"]:
            r["fname"], r["name"] = r["name"], t[:200]
        mg = retro.own_genre(g)
        if mg and retro.own_taken(g):
            # 0.9.6 „Quellen gelten“: libretro und IGDB einig, dein Genre fällt aus der Zeile (steht in den Einzelheiten)
            r["own_taken"] = mg
            r["genres"] = [x for x in r["genres"] if x != mg] or r["genres"]
            r["gc"] = [x for x in (r.get("gc") or []) if x != mg]
        elif mg:
            r["genres"] = [mg] + [x for x in r["genres"] if x != mg]
            r["gc"] = [mg] + [x for x in (r.get("gc") or []) if x != mg]
        r["own"] = {k: own[k] for k in ("series", "coll", "genre", "sub", "folder", "status", "mb") if own.get(k) not in (None, "")}
        ok = set(g.get("own_ok") or [])
        diff = [] if retro.own_conflicts(g) and all(retro._conflict_id(c) in ok for c in retro.own_conflicts(g)) else retro.own_conflicts(g, strict=False)
        if diff:
            r["own_diff"] = [{"own": c[1], "other": c[2], "src": c[3]} for c in diff]
    if g.get("size"):
        r["size"] = g["size"]


def merge_tdb(r, t):
    """GameTDB (0.10.13) für GameCube, Wii, DS und 3DS:
    - Beschreibung auf Deutsch vor IGDB und libretro (beide englisch); englisch von GameTDB nur, wo keine steht
    - Genre und Spielerzahl wie libretro: bestätigt, was zwei Quellen sagen, sonst Ersatz
    - Erscheinen, Entwickler, Verlag nur, wo nichts steht; ein anderes Jahr nennt tyear
    - neu: deutscher Titel (dtitle, wenn er anders heißt), USK oder PEGI, Sprachen der gefundenen Fassung"""
    r["srcs"] = r["srcs"] + ["GameTDB"]
    r["tdb_id"] = t.get("id") or ""
    if t.get("desc") and (t.get("desc_lang") == "de" or not r.get("desc")):
        r["desc"], r["desc_lang"], r["desc_src"] = t["desc"], t.get("desc_lang") or "en", "GameTDB"
    tg = genres(t.get("genre") or [], [])
    if tg:
        r["gc"] = list(dict.fromkeys((r.get("gc") or []) + [x for x in r["genres"] if x in tg] + (tg if not r["genres"] else [])))
        r["genres"] = r["genres"] + [x for x in tg if x not in r["genres"]]
    p = t.get("players") or 0
    if p:
        if r.get("players") == p and r.get("pl_src") in ("IGDB", "libretro"):
            r["pl_lr"] = bool(r.get("pl_ok")) and r["pl_src"] == "IGDB"     # libretro hatte IGDB schon bestätigt
            r["pl_ok"] = r["pl_tdb"] = True
        elif not r.get("players"):
            r["players"], r["pl_src"] = p, "GameTDB"
    if t.get("online"):
        r["tdb_online"] = t["online"]
        if t["online"] > 1:
            r.setdefault("plm", {}).setdefault("online", [t["online"], "GameTDB"])      # 0.11.93
    d = t.get("date") or ""
    if d:
        if not r.get("year"):
            r.update(year=d[:4], year_src="GameTDB")
        elif r["year"] != d[:4]:
            r["tyear"] = d[:4]
        if not r.get("rel") and d[:4] == r["year"]:
            r["rel"] = d
    for f in ("dev", "pub"):
        if t.get(f) and not r.get(f):
            r[f] = t[f]
    if t.get("de_t") and titles.norm(t["de_t"]) != titles.norm(r["name"]):
        r["dtitle"] = t["de_t"]
    if t.get("rating"):
        r["age"], r["age_src"] = t["rating"], "GameTDB"
    if t.get("langs"):
        r["tdb_langs"] = t["langs"]


def merge_wiki(r, w):
    """Wikidata und deutsche Wikipedia (0.10.16) für Retro-Spiele:
    - deutsche Beschreibung, wo keine deutsche steht (die von GameTDB gehört zur gefundenen Fassung und geht vor)
    - deutscher Titel, wo GameTDB keinen nennt; USK oder PEGI, wo keine Freigabe steht
    - Spielerzahl: bestätigt, was andere sagen (pl_wd), sonst Ersatz; ein anderes Jahr nennt wyear"""
    r["srcs"] = r["srcs"] + ["Wikidata"]
    r["wd"] = w.get("q") or ""
    if w.get("de"):
        r["wp"] = w["de"]
    if w.get("desc") and r.get("desc_lang") != "de":
        if r.get("desc") and r.get("desc_src"):
            r["desc_en_src"] = r["desc_src"]
        r["desc"], r["desc_lang"], r["desc_src"] = w["desc"], "de", "Wikipedia"
    if w.get("t") and not r.get("dtitle") and titles.norm(w["t"]) != titles.norm(r["name"]):
        r["dtitle"], r["dtitle_src"] = w["t"], "Wikidata"
    if w.get("age") and not r.get("age"):
        r["age"], r["age_src"] = w["age"], "Wikidata"
    p = w.get("players") or 0
    if p:
        if r.get("players") == p:
            r["pl_wd"] = True
        elif not r.get("players"):
            r["players"], r["pl_src"] = p, "Wikidata"
    y = w.get("year") or ""
    if y:
        if not r.get("year"):
            r.update(year=y, year_src="Wikidata")
        elif r["year"] != y:
            r["wyear"] = y


def merge_deku(r, d):
    """DekuDeals (0.10.14), zweite Quelle für PC und Konsolen:
    - Spielzeit laut HowLongToBeat vor IGDB (wie im eShopKompass); IGDB bleibt im Tooltip (ihours)
    - Metacritic, wo Steam keine nennt; OpenCritic neu (oc)
    - Spieler, Genre, Erscheinen: bestätigt, was andere sagen (pl_deku, gc), sonst Ersatz; ein anderes Jahr nennt dyear
    - USK, PEGI oder ESRB, wo GameTDB keine nennt; Deutsch, wo Steam nichts sagt (sde)"""
    r["srcs"] = r["srcs"] + ["DekuDeals"]
    r["deku_slug"] = d.get("slug") or ""
    h = d.get("hltb") or {}
    main = h.get("main") or h.get("solo")
    if main:
        if r.get("hours") and r.get("hours_src") == "IGDB":
            r["ihours"] = r["hours"]
        r.update(hours=main, hours_src="HowLongToBeat", hltb=h)
    if d.get("mc") is not None:
        if r.get("mc") is None:
            r["mc"], r["mc_src"] = d["mc"], "DekuDeals"
        elif r["mc"] == d["mc"]:
            r["mc_ok"] = True
    if d.get("oc") is not None:
        r["oc"] = d["oc"]
    pl = d.get("players") or {}
    p = max([v[1] for v in pl.values() if isinstance(v, list) and len(v) == 2] or [0])
    if p:
        if r.get("players") == p:
            r["pl_deku"] = True
        elif not r.get("players"):
            r["players"], r["pl_src"] = p, "DekuDeals"
        # 0.11.90: jede Zahl behält ihre Art (Offline an einem Gerät, Online). Ab 0.11.93 füllt sie die Art auch, wenn schon
        # eine Zahl für eine andere Art da ist (IGDB: 4 an einem Gerät, DekuDeals: 8 online)
        plm = r.setdefault("plm", {})
        for f, m in (("offline", "couch"), ("online", "online")):
            v = pl.get(f)
            if isinstance(v, list) and len(v) == 2 and v[1] > 1:
                plm.setdefault(m, [v[1], "DekuDeals"])
    dg = genres(d.get("genre") or [], [])
    if dg:
        r["gc"] = list(dict.fromkeys((r.get("gc") or []) + [x for x in r["genres"] if x in dg] + (dg if not r["genres"] else [])))
        r["genres"] = r["genres"] + [x for x in dg if x not in r["genres"]]
    rel = d.get("released") or ""
    if rel:
        if not r.get("year"):
            r.update(year=rel[:4], year_src="DekuDeals")
        elif r["year"] != rel[:4]:
            r["dyear"] = rel[:4]
        if not r.get("rel") and rel[:4] == r["year"]:
            r["rel"] = rel
    for f in ("dev", "pub"):
        if d.get(f) and not r.get(f):
            r[f] = d[f]
    if d.get("age") and not r.get("age"):
        r["age"], r["age_src"] = d["age"], "DekuDeals"
    if d.get("langs") and r.get("sde") is None:
        r["sde"] = any(x.lower().startswith("german") for x in d["langs"])
        r["sde_src"] = "DekuDeals"


def f2vr_items(col):
    """Spiele der Sammlung für flat2vr.assign (0.10.28): Namen laut Playnite, Steam und IGDB, System, Jahr und ob
    VR schon eingebaut ist (Steam sagt VR, oder es ist dein VR-Titel am PC). Ohne eShopKompass-Spiele."""
    out = []
    for k, g in (col.get("games") or {}).items():
        if g.get("src") == ESHOP:
            continue
        st, ig = g.get("steam") or {}, g.get("igdb") or {}
        out.append({"key": k, "names": [g.get("name"), st.get("name"), ig.get("name")], "system": g.get("system") or "PC",
                    "year": (g.get("released") or "")[:4] or st.get("year") or ig.get("year") or "",
                    "vr": bool(st.get("vr")) or g.get("src") in FROM_VR,
                    # 0.11.9: Laden und IGDB-Kennung (dasselbe Spiel in mehreren Launchern), deine Entscheidungen zu ähnlichen Namen
                    "store": g.get("store") or g.get("src") or "", "ig": ig.get("id") or "",
                    "ok": g.get("f2vr_ok") if isinstance(g.get("f2vr_ok"), dict) else {}})
    return out


def f2vr_match(col):
    """Ports und UEVR-Profile je Spiel der Sammlung aus flat2vr.json und uevr.json (0.10.28)."""
    ports = flat2vr.load_ports(datastore.load_json)       # ab 0.11.12 mit der VRMods-List
    uevr = (datastore.load_json(flat2vr.UEVR_FILE, {}) or {}).get("games") or []
    if not ports and not uevr:
        return {}, 0
    return flat2vr.assign(f2vr_items(col), ports, uevr, lambda q: system_of([q]))


def f2vr_near(col):
    """Ähnliche Namen zu Ports und UEVR-Profilen für „Zu erledigen“ (0.11.9), noch ohne deine Entscheidung. Dasselbe
    Spiel in mehreren Launchern steht einmal da (keys: alle Fassungen, die Entscheidung gilt für alle)."""
    ports = flat2vr.load_ports(datastore.load_json)       # ab 0.11.12 mit der VRMods-List
    uevr = (datastore.load_json(flat2vr.UEVR_FILE, {}) or {}).get("games") or []
    if not ports and not uevr:
        return []
    near = []
    flat2vr.assign(f2vr_items(col), ports, uevr, lambda q: system_of([q]), near)
    out, groups = [], {}
    for x in near:
        g = groups.setdefault((titles.norm(x["name"]), x["system"], x["id"]), [])
        for e, m in g:
            if flat2vr.same_game(m + [x]):
                e["keys"].append(x["key"])
                e["store"] = ", ".join(dict.fromkeys(filter(None, (e["store"], x["store"]))))
                e["year"] = e["year"] or x["year"]
                m.append(x)
                break
        else:
            e = dict(x, keys=[x["key"]])
            e.pop("ig", None)       # Laden und Jahr bleiben: so unterscheidest du zwei gleichnamige Spiele
            out.append(e)
            g.append((e, [x]))
    return sorted(out, key=lambda x: (titles.norm(x["name"]), x["kind"], titles.norm(x["src"]), x["key"]))


def settle_f2vr(col, keys, nid, ok):
    """Entscheidung zu einem ähnlichen Namen (0.11.9): ok True heißt, der Port oder das UEVR-Profil gehört zu diesem
    Spiel; False, der Vorschlag kommt nicht wieder; None nimmt die Entscheidung zurück. Gibt die geänderten Schlüssel."""
    if not isinstance(nid, str) or not nid[:2] in ("p:", "u:") or len(nid) > 200:
        raise ValueError("unbekannter Eintrag")
    games, done = col.get("games") or {}, []
    for k in keys:
        g = games.get(k)
        if not isinstance(g, dict):
            continue
        d = dict(g.get("f2vr_ok") if isinstance(g.get("f2vr_ok"), dict) else {})
        if ok is None:
            d.pop(nid, None)
        else:
            d[nid] = bool(ok)
        if d:
            g["f2vr_ok"] = d
        else:
            g.pop("f2vr_ok", None)
        done.append(k)
    return done


def _row_ids(r):
    """Steam-IDs einer Zeile der Sammlung: Schlüssel und Aliase „steam:N“, dazu die belegte Steam-ID (nicht vermutet)."""
    al = r.get("aliases")
    ids = {k[6:] for k in ([r["key"], *al] if al else (r["key"],)) if k[:6] == "steam:" and k[6:].isdigit()}
    if r.get("steam_id") and not r.get("guess"):
        ids.add(str(r["steam_id"]))
    return ids


_BRACKET = re.compile(r"\s*[(\[][^)\]]*[)\]]\s*$")


@functools.lru_cache(maxsize=50000)
def _names_of(name):
    return frozenset(n for n in (titles.norm(name), titles.norm(_BRACKET.sub("", name))) if n)


def _names(name):
    """Namen zum Vergleich: wie geschrieben und ohne Klammer am Ende („Star Hop (PCVR)“), ab 0.11.27. Anders als
    titles.base_norm bleibt ein „VR“ im Namen stehen: „X VR“ ist oft ein eigenes Spiel neben „X“."""
    return _names_of(name or "")          # 0.11.29: je Name nur einmal rechnen


def vr_links(rows, data, col=None):
    """Welcher VR-Titel ist welches Spiel der Sammlung PC (0.11.25, Konzept „ein Spiel, mehrere Fassungen“)?
    {Titel-Schlüssel: Schlüssel der Zeile}. Vorher rechnete das die Oberfläche (pcKeyOf, 0.11.22).

    Verbunden wird, was sicher dasselbe Spiel ist, in dieser Reihenfolge: der Eintrag entstand aus dem VR-Titel
    (from_vr), dieselbe Steam-ID, derselbe Name (titles.norm, ohne VR-Zusätze wegzulassen; ab 0.11.27 auch ohne Klammer
    am Ende), solange keine Seite eine andere Steam-ID trägt. Echte Varianten (eigene Steam-ID oder anderer Name) bleiben getrennt. Was du getrennt hast
    (vr_no an einem Spiel der Sammlung, eingaben.json), bleibt getrennt."""
    pc = [r for r in rows if r["system"] in ("PC", "VR") and not r.get("retro") and not r.get("eshop")]
    games = (col or {}).get("games") or {}
    no = set()
    for r in pc:
        for k in [r["key"], *(r.get("aliases") or [])]:
            for t in (games.get(k) or {}).get("vr_no") or []:
                no.add((r["key"], t))
    by_vr, by_id, by_name, ids_of = {}, {}, {}, {}
    for r in pc:
        ids_of[r["key"]] = ids = _row_ids(r)
        if r.get("from_vr"):
            by_vr.setdefault(r["from_vr"], r["key"])
        for i in ids:
            by_id.setdefault(i, r["key"])
        for n in _names(r["name"]):
            by_name.setdefault(n, []).append(r["key"])
    out = {}
    for tk, t in (data or {}).get("titles", {}).items():
        sid = str(t.get("steam_appid") or "")
        sid = sid if sid.isdigit() else ""
        cands = [by_vr.get(tk), by_id.get(sid) if sid else None]
        cands += [k for n in _names(t.get("name") or "") for k in by_name.get(n, []) if not (sid and ids_of[k] and sid not in ids_of[k])]
        k = next((k for k in cands if k and (k, tk) not in no), None)
        if k:
            out[tk] = k
    return out


def steam_fetched(col):
    """Steam-IDs, deren Steam-Details, IGDB und Spielerzahl die Abrufe der Sammlung holen (0.11.28): Spiele bei Steam
    mit sicherer ID. Ein VR-Titel mit einer dieser IDs fragt sie nicht selbst, `share` gibt sie ihm weiter. Alle übrigen
    VR-Titel fragt `_vr_info`, und ihr Spiel der Sammlung (`from_vr`) bekommt es über `share`."""
    return {str(g.get("id")) for g in (col.get("games") or {}).values()
            if (g.get("system") or "PC") == "PC" and g.get("store") == "Steam" and str(g.get("id") or "").isdigit()
            and not g.get("store_guess")}


def share(col, data, old_det, old_ig, old_play):
    """Abrufe je Spiel nur einmal (0.11.26, Schritt 3 des Konzepts „ein Spiel, mehrere Fassungen“): ein VR-Titel und
    ein Spiel der Sammlung PC mit derselben Steam-ID sind dasselbe Spiel. Was eine Seite frisch geholt hat, bekommt die
    andere, statt es noch einmal abzurufen:

    - Steam-Details (Titel `sdet`, Sammlung `steam`), frisch ab old_det und im aktuellen Aufbau (prices.details_stale),
    - IGDB (Titel und Sammlung `igdb`), frisch ab old_ig, nur Treffer im aktuellen Aufbau (igdb.V),
    - Spieler gerade jetzt vom VR-Titel (`play`, misst öfter) an die Sammlung, frisch ab old_play.

    Ab 0.11.28 auch für Spiele, die aus dem VR-Titel entstanden sind (`from_vr`), ohne Steam-ID oder nur auf der Quest;
    wer welche Angabe abruft, sagt `steam_fetched`. Die neuere Fassung gilt. Ändert col und data; gibt die Zahl der
    übernommenen Angaben zurück."""
    from . import igdb, prices
    by, made = {}, {}
    for g in (col.get("games") or {}).values():
        sid = str(g.get("id") or "")
        if (g.get("system") or "PC") == "PC" and sid.isdigit() and not g.get("store_guess") \
                and (g.get("store") == "Steam" or g.get("src") in FROM_VR):
            by.setdefault(sid, []).append(g)
        if g.get("src") in FROM_VR and g.get("from_vr"):
            made[g["from_vr"]] = g          # 0.11.28: auch ohne Steam-ID, das Spiel entstand aus dem Titel
    at = lambda x: (x or {}).get("at") or ""
    det_ok = lambda x, sid: bool(x) and at(x) >= old_det and not prices.details_stale(x) and x.get("app", sid) == sid
    ig_ok = lambda x, sid: bool(x) and at(x) >= old_ig and x.get("v") == igdb.V and bool(x.get("id")) and x.get("app", sid) == sid
    n = 0
    for tk, t in (data.get("titles") or {}).items():
        sid = str(t.get("steam_appid") or "")
        gs = list(by.get(sid) or []) if sid.isdigit() and not t.get("contains") else []
        if tk in made and all(g is not made[tk] for g in gs) and (not sid.isdigit() or str(made[tk].get("id") or "") == sid):
            gs.append(made[tk])
        if not gs:
            continue
        for ft, fc, ok in (("sdet", "steam", det_ok), ("igdb", "igdb", ig_ok)):
            have = [x for x in [t.get(ft)] + [g.get(fc) for g in gs] if ok(x, sid)]
            if not have:
                continue
            best = max(have, key=at)
            plain = {k: v for k, v in best.items() if k != "app"}
            if at(t.get(ft)) < at(best) or not ok(t.get(ft), sid):
                t[ft] = dict(plain, app=sid)
                n += 1
            for g in gs:
                if at(g.get(fc)) < at(best) or not ok(g.get(fc), sid):
                    g[fc] = dict(plain)
                    n += 1
        p = t.get("play") or {}
        if at(p) >= old_play and p.get("now") is not None:
            for g in gs:
                if at(g.get("play")) < at(p):
                    g["play"] = {"now": p["now"], "at": p["at"]}
                    n += 1
    return n


def from_wishes(col, pw, old_det, old_ig):
    """0.11.36: Kaufst du einen PC-Wunsch, kommt er als Steam-Spiel in die Sammlung. Was der Wunsch schon abgerufen hat
    (Steam-Details, IGDB; aus der PC-Wunschliste oder nach dem Wegfallen aus `weg`, pcwish.keep_gone), übernimmt das
    Spiel, statt es noch einmal abzurufen. Nur in diese Richtung, nur frisch (wie share) und nur bei gleicher Steam-ID.
    Ändert col; gibt die Zahl der übernommenen Angaben zurück."""
    from . import igdb, prices
    have = {}
    for sid, w in (pw.get("weg") or {}).items():
        if isinstance(w, dict):
            have.setdefault(str(sid), []).append(w)
    for e in (pw.get("items") or {}).values():
        sid = str(e.get("appid") or "")
        if sid.isdigit() and not e.get("kind") and not e.get("id_near"):
            have.setdefault(sid, []).append(e)
    if not have:
        return 0
    at = lambda x: (x or {}).get("at") or ""
    det_ok = lambda x, sid: isinstance(x, dict) and at(x) >= old_det and not prices.details_stale(x) and x.get("app", sid) == sid
    ig_ok = lambda x, sid: isinstance(x, dict) and at(x) >= old_ig and x.get("v") == igdb.V and bool(x.get("id")) and x.get("app", sid) == sid
    n = 0
    for g in (col.get("games") or {}).values():
        sid = str(g.get("id") or "")
        if (g.get("system") or "PC") != "PC" or g.get("store") != "Steam" or g.get("store_guess") or sid not in have:
            continue
        for f, ok in (("steam", det_ok), ("igdb", ig_ok)):
            got = [w[f] for w in have[sid] if ok(w.get(f), sid)]
            if not got:
                continue
            best = max(got, key=at)
            if not ok(g.get(f), sid) or at(g.get(f)) < at(best):
                g[f] = {k: v for k, v in best.items() if k != "app"}
                n += 1
    return n


def merge_marks(marks, view):
    """Mein Stand am Spiel (0.11.25): Stand eines VR-Titels („vr:<Titel>“), der mit einem Spiel der Sammlung PC
    verbunden ist, zieht an das Spiel. Hat das Spiel (oder eine seiner Fassungen, aliases) schon einen Stand, gilt
    dieser, wie seit 0.11.23 in der Oberfläche. Ab 0.11.27 auch der Stand eines früheren „pcvr:<Titel>“, wenn das Spiel
    jetzt anders heißt (Pakete). Ändert marks; gibt die Zahl der umgezogenen Stände zurück."""
    rows = {r["key"]: r for r in view.get("games") or []}
    n = 0
    for t, k in (view.get("vr_link") or {}).items():
        # 0.11.27: nur auf der Quest heißt das Spiel selbst „vr:<Titel>“; ein Paket hieß bis 0.11.26 „pcvr:<Titel>“
        for vk in ("vr:" + t, PCVR + ":" + t):
            if vk not in marks or vk == k:
                continue
            if not any(x in marks for x in [k, *((rows.get(k) or {}).get("aliases") or [])]):
                marks[k] = marks[vk]
            del marks[vk]
            n += 1
    return n


def settle_vr(col, key, title, ok):
    """VR-Titel und Spiel der Sammlung trennen (ok False) oder wieder verbinden lassen (ok True) (0.11.25).
    Steht als vr_no am Spiel in eingaben.json. Gibt die geänderten Schlüssel zurück."""
    g = (col.get("games") or {}).get(key)
    if not isinstance(g, dict) or not isinstance(title, str) or not title or len(title) > 300:
        raise ValueError("kein Spiel der Sammlung")
    no = [t for t in (g.get("vr_no") or []) if t != title]
    if not ok:
        no.append(title)
    if no:
        g["vr_no"] = no[:50]
    else:
        g.pop("vr_no", None)
    return [key]


def view(col, data=None):
    """Zeilen für die Oberfläche, kurz gehalten (bis zu einige tausend Spiele). Mit data gilt für die Spiele aus deinen
    VR-Titeln schon der Stand, den der nächste Abgleich speichert (_pcvr_wanted): neue stehen gleich da, überholte
    nicht mehr (ab 0.11.27 über row wie jedes Spiel, vorher eigene Zeilen in _pc_vr)."""
    wmatch = wheel.matcher(datastore.load_json(wheel.LIST_FILE, {}))
    f2vr, _ = f2vr_match(col)
    lbox = _lbox()
    games = col.get("games") or {}
    items = list(games.items())
    if data is not None:
        want = _pcvr_wanted(col, data)
        items = [(k, g) for k, g in items if g.get("src") not in FROM_VR or k in want] + [(k, g) for k, g in want.items() if k not in games]
    rows = [row(k, g, data, wmatch, f2vr, lbox) for k, g in items]
    rows = _finish(rows, col, data, wmatch)
    mitspieler.attach(rows["games"], datastore.load_json(mitspieler.FILE, mitspieler.EMPTY))      # 0.11.83: Preise für Mitspieler
    return rows


def rows(col, data, keys, links=None):
    """Nur die Zeilen der genannten Spiele, wie view sie baut (0.11.1): nach einer Entscheidung ändert sich nur ihre
    Zeile. {Schlüssel: Zeile}; Spiele, die es nicht gibt, fehlen. Ob eine Zeile in der Ansicht steht (doppelte Einträge
    fallen weg), entscheidet view; eine Entscheidung ändert daran nichts. links (ab 0.11.29): die Verbindungen aus der
    zwischengespeicherten Ansicht (vr_link); ohne sie rechnet rows sie nur, wenn eine Zeile ein PC-Spiel ist."""
    games = col.get("games") or {}
    keys = [k for k in dict.fromkeys(keys) if isinstance(games.get(k), dict)]
    if not keys:
        return {}
    wmatch = wheel.matcher(datastore.load_json(wheel.LIST_FILE, {}))
    f2vr, _ = f2vr_match(col)
    lbox = _lbox()
    if links is None and data is not None and any((games[k].get("system") or "PC") == "PC"
                                                  and games[k].get("src") not in ("retro", ESHOP) for k in keys):
        links = vr_links(_light_rows(games), data, col)
    out, vr_of = {}, {}
    for t, k in (links or {}).items():
        vr_of.setdefault(k, t)
    for k in keys:
        r = row(k, games[k], data, wmatch, f2vr, lbox)
        if links is not None:
            _vr_mark([r], data, links)
            if k in vr_of:
                r["vr_of"] = vr_of[k]
                _vr_fill(r, data["titles"].get(vr_of[k]))
        out[k] = r
    mitspieler.attach(list(out.values()), datastore.load_json(mitspieler.FILE, mitspieler.EMPTY))   # 0.11.83
    return out


CLIP_HOSTS = {"youtube.com": "YouTube", "youtu.be": "YouTube", "twitch.tv": "Twitch", "vimeo.com": "Vimeo",
              "steampowered.com": "Steam", "steamstatic.com": "Steam", "steamcommunity.com": "Steam"}


def _secs(v):
    """„1:23“, „83“, „1h2m3s“ oder „83s“ in Sekunden; None, wenn nicht lesbar."""
    v = str(v or "").strip().lower()
    if re.fullmatch(r"\d{1,5}", v):
        return int(v)
    m = re.fullmatch(r"(?:(\d{1,2}):)?(\d{1,3}):(\d\d)", v)
    if m:
        return int(m.group(1) or 0) * 3600 + int(m.group(2)) * 60 + int(m.group(3))
    m = re.fullmatch(r"(?:(\d{1,2})h)?(?:(\d{1,3})m)?(?:(\d{1,5})s)?", v)
    if m and any(m.groups()):
        return int(m.group(1) or 0) * 3600 + int(m.group(2) or 0) * 60 + int(m.group(3) or 0)
    return None


def clip(url, length=""):
    """Eigener Gameplay-Clip (0.11.13): {"url", "src" (Anbieter), "start" (Sekunden aus dem Link), "len"}. Nur https,
    ohne Zugangsdaten im Link; Startzeit aus t= oder start= (YouTube, Twitch). ValueError bei einem ungültigen Link."""
    from urllib.parse import parse_qs, urlsplit
    url = str(url or "").strip()[:500]
    try:
        u = urlsplit(url)
    except ValueError:
        u = None
    if not u or u.scheme != "https" or not u.hostname or u.username or u.password or u.port:
        raise ValueError("Bitte einen https-Link zum Clip angeben")
    host = u.hostname.lower()
    src = next((n for h, n in CLIP_HOSTS.items() if host == h or host.endswith("." + h)), host.removeprefix("www.")[:60])
    q = parse_qs(u.query)
    start = _secs((q.get("t") or q.get("start") or [""])[0])
    out = {"url": url, "src": src}
    if start:
        out["start"] = start
    n = _secs(length)
    if n:
        out["len"] = min(n, 36000)
    elif str(length or "").strip():
        raise ValueError("Länge bitte als Sekunden oder Minuten:Sekunden, etwa 0:45")
    return out


def set_clip(col, key, url, length=""):
    """Clip eines Spiels setzen oder (ohne Link) entfernen; nur in der Sammlung, gespeichert über eingaben.save."""
    g = (col.get("games") or {}).get(key)
    if not isinstance(g, dict):
        raise ValueError("kein Spiel der Sammlung")
    if str(url or "").strip():
        g["clip"] = clip(url, length)
    else:
        g.pop("clip", None)
    return [key]


# Wörter, die zwei verschiedene Spiele leicht gemeinsam haben; sie belegen keinen ähnlichen Namen (steam_proof)
_COMMON = {"prologue", "edition", "definitive", "enhanced", "complete", "remastered", "remake", "chapter", "episode",
           "playtest", "collection", "simulator", "adventure", "adventures", "soundtrack", "world", "online", "games",
           "story", "tales", "legend", "legends", "starter", "bundle"}
STEAM_DAYS = 3          # Zeitzone und verschobener Start: so weit dürfen zwei Erscheinungstage auseinanderliegen


def _similar(a, b):
    """Umbenannt oder mit Zusatz („Harbor Heist“ zu „Harbor Heist: Night Run“): der kürzere Name steckt ganz im längeren,
    oder beide teilen ein Wort ab fünf Zeichen, das nicht in vielen Namen vorkommt."""
    a, b = titles.norm(a), titles.norm(b)
    short, long_ = sorted((a, b), key=len)
    if len(short) >= 3 and re.search(rf"(?<!\w){re.escape(short)}(?!\w)", long_):
        return True
    return any(len(w) >= 5 and not w.isdigit() and w not in _COMMON for w in set(a.split()) & set(b.split()))


def steam_proof(g, data=None):
    """Womit eine nur vermutete Steam-ID (Playnite-Export ohne Quelle) belegt ist, sonst "" (0.11.52). Bis 0.11.51 zählte
    nur der Name; umbenannte und bei Steam übersetzte Spiele galten deshalb als fremd. Die Nummer selbst ist schon ein
    starker Hinweis, darum genügt eine zweite Angabe: Name, Steam-Konto, Erscheinungstag, Entwickler, ähnlicher Name
    oder deine Entscheidung (steam_ok)."""
    from . import muster
    st, sid = g.get("steam") or {}, str(g.get("id") or "")
    ok = g.get("steam_ok") if isinstance(g.get("steam_ok"), dict) else {}
    if ok.get("id") == sid and ok:
        return "deine Entscheidung" if ok.get("ok") else ""
    if titles.names_match(g, st.get("name") or ""):
        return "Name"
    if sid and sid in ((data or {}).get("steam_play") or {}):
        return "Steam-Konto"
    a, b = muster.steam_date(g.get("released")), muster.steam_date(st.get("date"))
    if a and b and abs((date.fromisoformat(a) - date.fromisoformat(b)).days) <= STEAM_DAYS:
        return "Erscheinungstag"
    dev = titles.norm(g.get("dev"))
    if dev and any(len(x) >= 4 and (x.startswith(dev) or dev.startswith(x)) for x in map(titles.norm, st.get("devs") or [])):
        return "Entwickler"
    return "ähnlicher Name" if _similar(g.get("name"), st.get("name")) else ""


def doubtful(g, data=None):
    """Steam-ID nur geraten (Import ohne Laden) und durch nichts belegt: gehört vielleicht zu einem anderen Spiel."""
    return bool(g.get("store_guess")) and bool((g.get("steam") or {}).get("ok")) and not steam_proof(g, data)


def steam_todo(col, data=None):
    """Vermutete Steam-IDs der Sammlung ohne Beleg und ohne deine Entscheidung, für „Zu erledigen“ (0.11.52)."""
    out = []
    for k, g in (col.get("games") or {}).items():
        if (g.get("steam_ok") or {}).get("id") == str(g.get("id") or "") or not doubtful(g, data):
            continue
        st = g["steam"]
        out.append({"key": k, "name": g["name"], "steam_appid": str(g["id"]), "steam": st.get("name") or "",
                    "year": (g.get("released") or "")[:4], "steam_date": st.get("date") or ""})
    return sorted(out, key=lambda x: titles.norm(x["name"]))


def settle_steam(col, key, ok):
    """Entscheidung zu einer vermuteten Steam-ID: True passt, False anderes Spiel, None zurücknehmen. Sie gilt für genau
    diese Nummer."""
    g = (col.get("games") or {}).get(key)
    if not isinstance(g, dict) or not g.get("store_guess") or not g.get("id"):
        raise ValueError("kein Spiel mit vermuteter Steam-ID")
    if ok is None:
        g.pop("steam_ok", None)
    else:
        g["steam_ok"] = {"id": str(g["id"]), "ok": bool(ok)}


def itch_guess(g):
    """Vermutete Steam-ID, die keine sein kann (0.11.52): Steam kennt die App nicht, und die Nummer endet nicht auf 0, wie
    es fast alle Steam-IDs tun. Solche Nummern vergibt itch.io fortlaufend."""
    st, sid = g.get("steam"), str(g.get("id") or "")
    return bool(g.get("store_guess")) and isinstance(st, dict) and bool(st.get("at")) and not st.get("ok") and sid.isdigit() and sid[-1] != "0"


def row(k, g, data, wmatch, f2vr, lbox=None):
    """Eine Zeile der Sammlung aus einem Spiel (ab 0.11.1 eigene Funktion, vorher Teil von view). lbox (0.11.99): das
    Verzeichnis der LaunchBox-Datenbank (launchbox.laden)."""
    itch = itch_guess(g)
    if itch:
        g = dict(g, store="itch")
    r = {"key": k, "name": g["name"], "system": g.get("system") or "PC", "store": g.get("store") or "", "guess": bool(g.get("store_guess")), "mp": g.get("mp") or [],
         "players": g.get("players") or 0, "genres": g.get("genres") or [], "score": None,
         "score_src": "", "year": (g.get("released") or "")[:4],
         "added": g.get("added") or "", "dev": g.get("dev") or "", "pub": g.get("pub") or "",
         "rel": g.get("released") or "", "url": link(k, g)}
    if itch:
        r["itch_guess"] = True
    if g.get("src") == ESHOP:
        # eShopKompass (0.7.3): Wertung Metacritic, sonst OpenCritic; Mein Stand von dort, nur lesend
        sc, src = (g["mc"], "Metacritic") if g.get("mc") is not None else (g.get("oc"), "OpenCritic") if g.get("oc") is not None else (None, "")
        r.update(eshop=True, score=sc, score_src=src, hours=g.get("hours"), desc=g.get("desc") or "",
                 desc_lang=g.get("desc_lang") or "de", usk=g.get("usk") or "", langs=g.get("langs") or [],
                 pl=g.get("pl") or {}, mine=g.get("ext_mine") or {}, slug=g.get("id") or "", kv=g.get("kv") or {})
        alt = bilder.pics(g)          # 0.11.41: Titelbild von Nintendo, das der eShopKompass mitgibt
        if alt:
            r["pic"] = alt[0]
            if len(alt) > 1:
                r["pics"] = alt       # 0.11.42: dazu die Szenen, zum Blättern in den Einzelheiten
        return _sw(r)
    if g.get("src") == "retro":
        r.update(retro=True, langs=g.get("langs") or [], lang_guess=bool(g.get("lang_guess")),
                 regions=g.get("regions") or [], files=g.get("files") or 0, flags=g.get("flags") or [],
                 gone=bool(g.get("gone")), de=g.get("de") or None)
        if g.get("de_ign") and (g.get("de") or {}).get("st") == "missing":
            r["de"] = dict(g["de"], ign=g["de_ign"])      # 0.10.12: „DE fehlt“ ignoriert
        if (g.get("de") or {}).get("langs"):
            # 3DS (0.8.4): Sprachen der Fassung laut No-Intro, gefunden über den Produktcode
            r.update(langs=g["de"]["langs"], lang_guess=False)
        elif (g.get("de") or {}).get("dat"):
            r.update(lang_guess=False, lang_dat=True)     # 0.8.12: Datei genau so in der Fassungsliste
    st = g.get("steam") or {}
    if doubtful(g, data):
        # Eine zufällig passende Steam-ID gehört zu einem anderen Titel. Der Import bleibt erhalten.
        r["store_doubt"] = True
        n = g.get("igdb_n") or {}
        g = {k: v for k, v in g.items() if k not in ("rev", "steam", "igdb", "pcgw", "play", "stag", "nexus")}
        if n.get("id"):
            g.update(igdb=n, igdb_by_name=True)     # 0.11.46: IGDB über den Namen statt über die fremde Steam-ID
        st = {}
    r["gem"], r["gem_guess"] = gem(g)
    rev = g.get("rev") or {}
    if g.get("src") in FROM_VR:
        # Spiel aus einem VR-Titel (0.8.9, ab 0.11.27 auch nur auf der Quest): Wertung von Steam über das Spiel selbst,
        # sonst die des VR-Titels
        if not rev and data is not None:
            rev = (data["titles"].get(g.get("from_vr")) or {}).get("rev") or {}
        r.update(from_vr=g.get("from_vr"), steam_id=str(g.get("id") or ""))
        if not r["url"] and str(g.get("id") or "").isdigit():
            r["url"] = f"https://store.steampowered.com/app/{g['id']}/"
    r["reviews"] = rev.get("n") if isinstance(rev.get("n"), int) else None
    r["rdesc"] = rev.get("desc") or ""
    # Aktiv (0.8.23): Steam-Spieler gerade eben; VR-Titel am PC aus der Messung des VR-Titels
    play = g.get("play") or {}
    if g.get("src") in FROM_VR and data is not None:
        play = (data["titles"].get(g.get("from_vr")) or {}).get("play") or play
    if isinstance(play.get("now"), int):
        r["active"] = {"now": play["now"], "at": play.get("at") or ""}
    if r["reviews"] is not None and r["reviews"] >= 50 and rev.get("pct") is not None:
        # Wertung nur von Steam, sobald genug Rezensionen da sind
        r["score"], r["score_src"] = rev["pct"], "Steam"
    check(r, st)
    r["launcher_links"] = launcher_links(dict(g, store_guess=r["guess"]), r["url"])
    r["srcs"] = ["Playnite"] + (["Steam"] if r["src"] == "steam" else []) if not r.get("retro") else ["Retro-Liste"]
    if g.get("src") == STEAMACCT:
        r["srcs"][0] = "Steam-Konto"
    if g.get("src") == GGCOLL:
        r["srcs"][0] = "gg.deals-Sammlung"
        r["stores"] = g.get("stores") or []
    if g.get("src") in FROM_VR:
        r["srcs"][0] = "VR-Titel im Tool"
        r.update(vr=True, vr_src="VR-Titel im Tool")
        # Spielseiten des VR-Titels (bis 0.11.26 in _pc_vr): Steam, wenn die Steam-ID sicher ist, Meta bei Meta-Käufen
        t = ((data or {}).get("titles") or {}).get(g.get("from_vr")) or {}
        if t.get("steam_sure") and r["url"] and g.get("store") != "Steam":
            r["launcher_links"].append({"label": "Steam", "url": r["url"]})
        if g.get("store") in ("Meta (Crossbuy)", "Meta") and t.get("meta_id"):
            r["launcher_links"].extend(l for l in titles.search_links(t) if l["label"] == "Meta")
    ig = g.get("igdb") or {}
    if ig.get("id"):
        merge_igdb(r, ig)
        r["ig_id"] = ig["id"]
        if ig.get("vp"):
            r["ig_vp"] = ig["vp"]           # 0.11.48: Fassung eines anderen IGDB-Spiels (group_pc)
    if r.get("retro"):
        merge_retro(r, g)
    if (g.get("tdb") or {}).get("id"):
        merge_tdb(r, g["tdb"])
    if (g.get("wiki") or {}).get("q"):
        merge_wiki(r, g["wiki"])
    if (g.get("deku") or {}).get("slug"):
        merge_deku(r, g["deku"])
    if g.get("store") == "Steam" and (g.get("stag") or {}).get("tags"):
        merge_stag(r, g["stag"]["tags"])
    if g.get("r_genre"):
        r["genre_r"] = g["r_genre"]
        merge_research(r, g["r_genre"])
    # 0.11.17: ohne belegtes Steam-Bild Bilder aus IGDB, libretro-thumbnails und GameTDB. Ab 0.11.49 auch für VR-Titel
    # ohne Steam (nur auf der Quest, Pakete): bis dahin bewusst ohne Bild (Entscheidung 15.12.2026), jetzt mit den Bildern
    # von IGDB, wo der Abgleich das Spiel über die Steam-ID oder den Namen gefunden hat (Entscheidung 17.12.2026)
    if not r.get("screenshot") or r.get("guess") or r.get("store_doubt"):
        alt = bilder.pics(g)
        if alt:
            r["pic"] = alt[0]
            if len(alt) > 1:
                r["pics"] = alt
            if not r["guess"] and g.get("store") == "Steam" and not g.get("steam"):
                r["pic_wait"] = True    # 0.11.21: Steam-Details noch nicht gelesen; Ersatzbilder erst danach lokal speichern
    # VR per Mod (0.8.1): PCGamingWiki „hackable“, vorpX; Nexus Mods mit Spielseite und Mods
    pc, nx = g.get("pcgw") or {}, g.get("nexus") or {}
    merge_pcgw(r, pc)
    # 0.11.7: Spielfläche laut PCGamingWiki und Steam-Details (nur dokumentierte Angaben, platz.py)
    pa = platz.merge(pc.get("pa"), (g.get("steam") or {}).get("pa"))
    if pa:
        r["pa"] = pa
    if not pc.get("mp"):
        steam_solo(r)
    if g.get("r_players"):
        merge_players_r(r, g["r_players"])
    pl_check(r)
    if lbox and r["mp"] and not r["players"]:
        from . import launchbox
        merge_lb(r, launchbox.find(g, lbox, bool(r.get("store_doubt"))))
    if g.get("playnite_solo") and not (r["mp"] or r["players"] or r.get("plm")):
        r.setdefault("solo_src", "Playnite")
    if pc.get("mod"):
        r["vrmod"] = pc["mod"]
    if pc.get("vorpx"):
        r["vorpx"] = True
    if nx.get("dom"):
        r["nexus"] = {"dom": nx["dom"], "n": nx.get("n") or 0, "top": nx.get("top") or [], "vr": nx.get("vr") or []}
    # Sim-Racing (0.8.3): in einer Liste der Rennspiele bestätigt, Steam-Schlagwörter nur ein Hinweis
    if r["system"] == "PC" and not r.get("retro"):
        w = wheel.row(wmatch, g.get("id") if g.get("store") == "Steam" else "", g.get("stag"), (g.get("igdb") or {}).get("name"), g["name"])
        # 0.10.26: Recherche zum Lenkrad (aufgaben.py); „nein“ nimmt den Hinweis aus den Schlagwörtern weg
        rw = g.get("r_wheel") or {}
        if rw.get("v") and w:
            r["wheel_r"] = rw
            if rw["v"] == "nein" and not w["src"]:
                w = None
            elif rw["v"] in ("ja", "teilweise"):
                w = dict(w, r=rw["v"])
        if w:
            r["wheel"] = w
    # 0.10.26: Recherche zu VR-Mods (auch „nein“, damit das Spiel nicht wieder in den Auftrag kommt)
    if g.get("r_vrmod"):
        r["vrmod_r"] = g["r_vrmod"]
    # 0.11.5: Qualität der UEVR-Profile laut Recherche (aufgaben.py, Liste uevr)
    if g.get("r_uevr"):
        r["uevr_r"] = g["r_uevr"]
    if g.get("vr_no"):
        r["vr_no"] = list(g["vr_no"])            # 0.11.25: von dir getrennte VR-Titel
    # 0.11.13: dein eigener Gameplay-Clip für diese Fassung (freiwillig, eingaben.json)
    if isinstance(g.get("clip"), dict) and g["clip"].get("url"):
        r["clip"] = dict(g["clip"], store=r["store"])
    # 0.10.28: VR-Ports laut Flat2VR Index (gefüllte Marke) und UEVR-Profile laut UEVR Hub (Hinweis)
    fx = f2vr.get(k)
    if fx and fx.get("ports"):
        r["f2vr"] = flat2vr.row_ports(fx["ports"])
    if fx and fx.get("uevr"):
        r["uevr"] = fx["uevr"]
    # Spielzeit und zuletzt gespielt laut Steam-Konto (0.9.3)
    sid = str(g.get("id") or "") if not r["guess"] and (g.get("store") == "Steam" or g.get("src") in FROM_VR) else ""
    sp = ((data or {}).get("steam_play") or {}).get(sid) if sid else None
    if sp:
        r["pt"], r["lp"] = sp[0], sp[1]
    return _sw(r)


def _sw(r):
    # Switch und Switch 2 in einem Reiter „Switch 2“ (0.7.5, Entscheidung 27.10.2026: alle Switch-Spiele laufen
    # auf der Switch 2); sw1 merkt, dass es ein Switch-1-Spiel ist (Filter „System“)
    if r["system"] == "Switch":
        r["system"], r["sw1"] = "Switch 2", True
    return r


def _finish(rows, col, data, wmatch):
    """Was view über alle Zeilen hinweg tut: doppelte Einträge weglassen, VR-Titel am PC, Reihenfolge, Listen."""
    # Kommt die Switch-Sammlung aus dem eShopKompass, fallen Switch-Spiele aus Playnite mit demselben Namen weg
    esh = {titles.norm(r["name"]) for r in rows if r.get("eshop")}
    if esh:
        rows = [r for r in rows if r.get("eshop") or not (r["system"].startswith("Switch") and titles.norm(r["name"]) in esh)]
    # Playnite führt manche Spiele zweimal, einmal ohne Launcher und Kennung (0.9.7): der Eintrag ohne fällt weg,
    # wenn es dasselbe Spiel im selben System mit Launcher gibt
    named = {(r["system"], titles.amp(r["name"])) for r in rows if r["store"]}
    rows = [r for r in rows if r["store"] or not r["key"].startswith("name:") or (r["system"], titles.amp(r["name"])) not in named]
    # gg.deals-Sammlung (0.9.9): nur, was keine andere Quelle unter demselben Namen führt
    # ab 0.11.27 bei VR-Titeln auch über die gg.deals-Kennung („glass-tower-vr“ ist „Glass Tower VR“, das schon dasteht)
    # ab 0.11.48 auch bei „&“ gegen „and“ (titles.amp); Fassungen fasst erst group_pc zusammen, mit Blick aufs Jahr
    pcn = {titles.amp(r["name"]) for r in rows if r["system"] == "PC" and not r["key"].startswith("gg:")}
    vrn = {titles.amp(t["name"]) for t in (data or {}).get("titles", {}).values()} & pcn
    pcn |= {titles.amp(n) for n in steam_names(col.get("games") or {}, data)}      # 0.11.52: auch unter dem Namen bei Steam
    rows = [r for r in rows if not r["key"].startswith("gg:")
            or not (titles.amp(r["name"]) in pcn or titles.amp(r["key"][3:].replace("-", " ")) in vrn)]
    rows = group_pc(rows)
    links = vr_links(rows, data, col) if data is not None else {}
    if data is not None:
        _vr_mark(rows, data, links)
    vr_of = {}
    for t, k in links.items():
        vr_of.setdefault(k, t)
    for r in rows:
        if r["key"] in vr_of:
            r["vr_of"] = vr_of[r["key"]]        # 0.11.25: dieses Spiel ist auch ein VR-Titel im Tool
            _vr_fill(r, data["titles"].get(r["vr_of"]))
    rows.sort(key=lambda r: titles.norm(r["name"]))
    systems = {}
    for r in rows:
        systems[r["system"]] = systems.get(r["system"], 0) + 1
    return {"at": col.get("at") or "", "n": len(rows), "games": rows, "mp_label": MP_LABEL, "vr_link": links,
            "eshop_at": col.get("eshop_at") or "", "eshop_link": sources.eshop_link(),
            "genres": sorted({x for r in rows for x in r["genres"]}),
            "systems": [[n, systems[n]] for n in sorted(systems, key=system_order)]}


def summary(col):
    return {"at": col.get("at") or "", "n": col.get("n") or len(col.get("games") or {})}
