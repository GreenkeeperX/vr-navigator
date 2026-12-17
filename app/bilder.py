"""Bilder ohne Steam (0.11.17, Entscheidung 16.12.2026): Spielszenen und Hüllen aus IGDB, libretro-thumbnails und
GameTDB, ohne Netz.

Steam geht immer vor. Hat ein Spiel kein Steam-Bild, baut `pics` aus dem, was der Abgleich ohnehin am Spiel ablegt,
eine Liste von Bildadressen:

- libretro-thumbnails (nur Retro): Bildschirmfoto „Named_Snaps“ unter dem Namen der Fassung aus der
  libretro-database (`lr.n`), sonst der Titelbildschirm „Named_Titles“. Der Name ist genau der, unter dem RetroArch das
  Bild sucht; die Zeichen &*/:`<>?\\|" werden dort zu „_“.
- IGDB: Spielszenen (`img.s`) und die Hülle (`img.c`) des zugeordneten Spiels, ab igdb.V 4.
- GOG (ab 0.11.46): Spielszenen und Hintergrund der Produktseite über die öffentliche Produkt-Schnittstelle
  (`api.gog.com/products/<ID>?expand=screenshots`), die ID aus Playnite; abgerufen in `sync._gog`, am Spiel `gog`.
- SteamGridDB (ab 0.11.47): Banner und Heldenbild für Spiele ganz ohne Bild, siehe sgdb.py; am Spiel `sgdb`.
- GameTDB (Wii, GameCube, DS, 3DS): Hülle über die Spiel-ID (`tdb.id`), Sprache nach dem Regionsbuchstaben der ID,
  bei Europa erst Deutsch, dann Englisch.

Gespeichert werden nur Kennungen; der Browser lädt die Bilder direkt von der Quelle. Fehlt ein Bild dort, nimmt die
Oberfläche die Ausweichadresse (`fb`) oder blendet es aus. Je Bild: t (klein), f (groß), q (Quelle), k („szene“ oder
„huelle“), dazu name=True, wenn das Spiel nur über den Namen zugeordnet ist (Oberfläche violett)."""
import re
import urllib.parse

MAX = 6                 # 0.11.47 (Entscheidung 17.12.2026): Titelbild und 5 Szenen je Spiel, vorher 8
IGDB_IMG = "https://images.igdb.com/igdb/image/upload/"
LIBRETRO = "https://thumbnails.libretro.com/"
GAMETDB = "https://art.gametdb.com/"
_LR_BAD = re.compile(r'[&*/:`<>?\\|"]')
_IGDB_ID = re.compile(r"[a-z0-9]{4,40}")
_TDB_ID = re.compile(r"[A-Z0-9]{4,6}")
GOG_API = "https://api.gog.com/products/{}?expand=screenshots"
GOG_HOST = re.compile(r"images(?:-\d+)?\.gog-statics\.com")
_GOG_ID = re.compile(r"\d{5,12}")
# Regionsbuchstabe der Spiel-ID: Sprachen der Hülle bei GameTDB, wie USB Loader GX und rom-properties sie wählen
_TDB_LANG = {"D": ("DE", "EN"), "P": ("DE", "EN"), "X": ("DE", "EN"), "Y": ("DE", "EN"), "Z": ("DE", "EN"),
             "F": ("FR", "EN"), "I": ("IT", "EN"), "S": ("ES", "EN"), "H": ("NL", "EN"), "E": ("US",), "J": ("JA",),
             "K": ("KO",), "W": ("ZH",)}


def gog_id(g):
    """Produkt-ID bei GOG (Playnite: GameId der GOG-Bibliothek), sonst ""."""
    i = str(g.get("id") or "")
    return i if g.get("store") == "GOG" and _GOG_ID.fullmatch(i) else ""


def _gog_url(u):
    u = str(u or "").strip()
    if u.startswith("//"):
        u = "https:" + u
    try:
        p = urllib.parse.urlsplit(u)
    except ValueError:
        return ""
    return u if p.scheme == "https" and GOG_HOST.fullmatch(p.hostname or "") and p.port is None and not p.username else ""


def parse_gog(text):
    """Antwort der GOG-Produktschnittstelle: {"s": [[klein, groß], ...], "bg": Hintergrund}; {} ohne Bilder.
    Szenen aus formatter_template_url („{formatter}“ → ggvgm klein, ggvgl_2x groß), sonst aus formatted_images."""
    import json
    try:
        d = json.loads(text or "{}")
    except ValueError:
        return {}
    if not isinstance(d, dict):
        return {}
    shots = []
    for s in d.get("screenshots") or []:
        if not isinstance(s, dict):
            continue
        tpl = str(s.get("formatter_template_url") or "")
        if "{formatter}" in tpl:
            small, big = _gog_url(tpl.replace("{formatter}", "ggvgm")), _gog_url(tpl.replace("{formatter}", "ggvgl_2x"))
        else:
            fm = {str(f.get("formatter_name")): f.get("image_url") for f in s.get("formatted_images") or [] if isinstance(f, dict)}
            small = _gog_url(fm.get("ggvgm") or next(iter(fm.values()), ""))
            big = _gog_url(fm.get("ggvgl_2x") or fm.get("ggvgl")) or small
        if small:
            shots.append([small, big or small])
        if len(shots) >= MAX:
            break
    out = {"s": shots} if shots else {}
    bg = _gog_url((d.get("images") or {}).get("background") if isinstance(d.get("images"), dict) else "")
    if bg:
        out["bg"] = bg
    return out


def igdb_ids(g):
    """Bildkennungen eines IGDB-Spiels für collection.json: {"c": Hülle, "s": [Spielszenen]}; {} ohne Bilder."""
    out = {}
    cover = (g.get("cover") or {}).get("image_id") if isinstance(g.get("cover"), dict) else None
    if isinstance(cover, str) and _IGDB_ID.fullmatch(cover):
        out["c"] = cover
    shots = [s.get("image_id") for s in g.get("screenshots") or [] if isinstance(s, dict)]
    shots = [s for s in shots if isinstance(s, str) and _IGDB_ID.fullmatch(s)][:MAX]
    if shots:
        out["s"] = shots
    return out


def _igdb(img, name):
    img = img if isinstance(img, dict) else {}
    shots = [{"t": f"{IGDB_IMG}t_screenshot_med/{s}.jpg", "f": f"{IGDB_IMG}t_1080p/{s}.jpg", "q": "IGDB", "k": "szene"}
             for s in img.get("s") or [] if isinstance(s, str) and _IGDB_ID.fullmatch(s)]
    c = img.get("c")
    cover = [{"t": f"{IGDB_IMG}t_cover_big/{c}.jpg", "f": f"{IGDB_IMG}t_1080p/{c}.jpg", "q": "IGDB", "k": "huelle"}] \
        if isinstance(c, str) and _IGDB_ID.fullmatch(c) else []
    for p in shots + cover:
        if name:
            p["name"] = True
    return shots, cover


def libretro(system_name, game):
    """Bildschirmfoto bei libretro-thumbnails, Titelbildschirm als Ausweichadresse."""
    game = _LR_BAD.sub("_", str(game or "").strip())
    if not system_name or not game:
        return None
    base = LIBRETRO + urllib.parse.quote(system_name) + "/"
    leaf = urllib.parse.quote(game) + ".png"
    snap, title = f"{base}Named_Snaps/{leaf}", f"{base}Named_Titles/{leaf}"
    return {"t": snap, "f": snap, "fb": title, "q": "libretro", "k": "szene"}


def gametdb(system, gid, via=""):
    """Hülle bei GameTDB: Wii und GameCube mit der sechsstelligen ID (PNG), DS und 3DS mit den ersten vier Zeichen
    (JPG, groß „coverM“). Ausweichadresse: dieselbe Hülle auf Englisch."""
    gid = str(gid or "").upper()
    if not _TDB_ID.fullmatch(gid) or len(gid) < 4:
        return None
    langs = _TDB_LANG.get(gid[3], ("EN",))
    if system in ("Wii", "GameCube") and len(gid) == 6:
        mk = lambda lg: (f"{GAMETDB}wii/cover/{lg}/{gid}.png",) * 2
    elif system in ("DS", "3DS"):
        fam, gid = system.lower(), gid[:4]
        mk = lambda lg: (f"{GAMETDB}{fam}/cover/{lg}/{gid}.jpg", f"{GAMETDB}{fam}/coverM/{lg}/{gid}.jpg")
    else:
        return None
    t, f = mk(langs[0])
    p = {"t": t, "f": f, "q": "GameTDB", "k": "huelle"}
    if len(langs) > 1:
        p["fb"] = mk(langs[1])[0]
    if via == "name":
        p["name"] = True
    return p


NINTENDO = ("fs-prod-cdn.nintendo-europe.com", "www.nintendo.com", "assets.nintendo.com", "img-eshop.cdn.nintendo.net")


def nintendo(u):
    """https-Adresse eines Nintendo-Bildservers (0.11.41, Bilder aus dem eShopKompass)."""
    try:
        p = urllib.parse.urlsplit(str(u or ""))
        return p.scheme == "https" and (p.hostname or "").lower() in NINTENDO and p.port is None and not p.username
    except ValueError:
        return False


def pics(g):
    """Bilder eines Spiels ohne Steam-Bild, beste zuerst: zuerst das Titelbild von Nintendo (Switch-Spiele aus dem
    eShopKompass, ab 0.11.41) und ab 0.11.42 seine Szenen, bei Retro libretro, dann IGDB-Spielszenen, GameTDB-Hülle, IGDB-Hülle. Höchstens MAX."""
    from .retro import DATS          # erst hier: retro braucht collection, collection braucht dieses Modul
    ig = g.get("igdb") or {}
    by_name = bool(g.get("igdb_by_name")) or not (g.get("store") == "Steam" and str(g.get("id") or "").isdigit())
    shots, cover = _igdb(ig.get("img"), by_name) if ig.get("id") else ([], [])
    out = []
    im = g.get("img") or {}
    if im.get("wide") or im.get("square"):
        out.append({"t": im.get("wide") or im["square"], "f": im.get("wide") or im["square"], "q": "Nintendo", "k": "titel"})
        # 0.11.42: danach die Szenen des eShops (eShopKompass ab 1.7.44, aus titledb); gespeichert nach den ersten Bildern
        out += [{"t": u, "f": u, "q": "Nintendo"} for u in im.get("shots") or [] if nintendo(u)]
    # 0.11.46: GOG-Szenen aus dem eigenen Laden vor IGDB
    go = g.get("gog") or {}
    out += [{"t": a, "f": b, "q": "GOG", "k": "szene"} for a, b in (go.get("s") or [])[:MAX] if _gog_url(a) and _gog_url(b)]
    if not go.get("s") and _gog_url(go.get("bg")):
        out.append({"t": go["bg"], "f": go["bg"], "q": "GOG", "k": "szene"})
    lr = g.get("lr") or {}
    if g.get("src") == "retro" and lr.get("n"):
        p = libretro((DATS.get(g.get("system")) or ("", ""))[1], lr["n"])
        if p:
            out.append(p)
    out += shots
    td = g.get("tdb") or {}
    if td.get("id"):
        p = gametdb(g.get("system") or "", td["id"], td.get("via") or "")
        if p:
            out.append(p)
    out += cover
    # 0.11.47: SteamGridDB zuletzt, nur für Spiele ohne andere Bilder gefragt (sync._sgdb), nur über den Namen zugeordnet
    sg = g.get("sgdb") or {}
    from . import sgdb
    for kind, k in (("g", "titel"), ("h", "titel")):
        p = sg.get(kind)
        if isinstance(p, list) and len(p) == 2 and sgdb._url(p[0]) and sgdb._url(p[1]):
            out.append({"t": p[0], "f": p[1], "q": "SteamGridDB", "k": k, "name": True})
    return out[:MAX]
