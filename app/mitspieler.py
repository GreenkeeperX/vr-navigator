"""Preise für Mitspieler (0.11.83), ohne Netz.

Ein Mehrspielerspiel, das du schon hast, kostet deine Mitspieler weiter Geld. Für PC-Spiele der Sammlung mit Steam-ID,
die online, im Koop, über LAN oder als MMO gespielt werden, holt der Abgleich nach der Wunschliste dieselben
Preise wie für die PC-Wunschliste: gg.deals (Händler, Keyshop, Tief) und IsThereAnyDeal (offizielle Läden). Nur
„Lokal“ oder „Splitscreen“ zählt nicht: dafür braucht niemand eine eigene Fassung. Ab 0.11.85 kommen danach in kleinen
Portionen auch die übrigen PC-Spiele mit Steam-ID dran (`sync.MP_REST`).

- `wanted(col)`: welche Spiele, erst Mehrspieler, dann der Rest, je {Schlüssel der Sammlung: App-ID}
- `cell(e)`: knappe Angabe für die Zeile der Sammlung (Feld `mpp`)
- `attach(rows, mp)`: `mpp` an die Zeilen hängen; die Liste für „Jetzt“ baut `pcwish.mates`

Abgelegt in `mitspieler.json` je Schlüssel der Sammlung im Aufbau eines PC-Wunschs (`gg`, `ph`, `itad`, `itad_id`, `sh`),
damit Preisverlauf (`verlauf.pc`) und Verlauf (`pcwish.record`, `verlauf.record_shops`) unverändert passen.
"""

from . import igdb

FILE = "mitspieler.json"
EMPTY = {"items": {}}
NEAR = 0.1          # „gerade günstig“ für Mitspieler: bis 10 % über dem Tief (Wünsche: 5 %)
REMOTE = ("online", "lan", "mmo")       # jeder spielt am eigenen Gerät, braucht also eine eigene Fassung
LOCAL = ("couch", "split")


def needs_copy(mp):
    """Braucht ein Mitspieler das Spiel selbst? Ja bei Online, LAN oder MMO. Nennt keine Quelle eine davon, zählt auch
    „Koop“ oder „Mehrspieler“ ohne nähere Angabe, nicht aber, was nur an einem Rechner geht (Lokal, Splitscreen)."""
    s = set(mp or [])
    if s.intersection(REMOTE):
        return True
    return not s.intersection(LOCAL) and bool(s.intersection(("coop", "multi")))


def kinds(g):
    """Mehrspieler-Arten eines gespeicherten Spiels aus allen Quellen wie in seiner Zeile (collection.row): Import, Steam,
    PCGamingWiki, IGDB; Einzelspieler laut Steam hat Vorrang (collection.steam_solo)."""
    st, pc, ig = g.get("steam") or {}, g.get("pcgw") or {}, g.get("igdb") or {}
    if st.get("ok") and st.get("solo"):
        return set()
    return set(g.get("mp") or []).union((st.get("mp") or []) if st.get("ok") else [],
                                        [*(pc.get("mp") or []), *(["coop"] if pc.get("coop") else [])] if pc.get("page") else [],
                                        igdb.mp_kinds(ig) if ig.get("id") else [])


def wanted(col):
    """PC-Spiele der Sammlung mit Steam-ID, {Schlüssel: App-ID}, in zwei Stufen (ab 0.11.85): zuerst die Mehrspielerspiele, für
    die Mitspieler eine eigene Fassung brauchen, dann alle übrigen. gg.deals und IsThereAnyDeal kennen nur PC-Spiele."""
    multi, rest = {}, {}
    for k, g in (col.get("games") or {}).items():
        if (g.get("system") or "PC") != "PC" or g.get("retro") or g.get("src") == "retro":
            continue
        if g.get("store") != "Steam" or not str(g.get("id") or "").isdigit():
            continue
        (multi if needs_copy(kinds(g)) else rest)[k] = str(g["id"])
    return multi, rest


def cell(e):
    """Was die Zeile zeigt: günstigster Preis (Händler, Keyshop oder der Laden laut IsThereAnyDeal), das Tief, Abstand
    dazu, Rabatt und Link. None ohne Preis."""
    gg = e.get("gg") or {}
    it = e.get("itad") or {}
    cands = [(gg.get("retail"), "Händler"), (gg.get("keyshops"), "Keyshop")]
    shops = [s for s in it.get("shops") or [] if isinstance(s.get("p"), (int, float))]
    top = min(shops, key=lambda s: s["p"]) if shops else None
    best = min((c for c in cands if c[0] is not None), default=(None, ""))
    if best[0] is None and top:
        best = (top["p"], top["s"])
    if best[0] is None:
        return None
    frm = best[1]
    if frm == "Händler" and top and abs(top["p"] - best[0]) < 0.01:
        frm = top["s"]                                    # der Laden, der den Händlerpreis hat
    lows = [x for x in (gg.get("retail_low"), gg.get("keyshops_low"), it.get("low")) if x]
    low = min(lows) if lows else None
    r = {"best": best[0], "from": frm, "retail": gg.get("retail"), "keyshops": gg.get("keyshops"),
         "retail_low": gg.get("retail_low"), "keyshops_low": gg.get("keyshops_low"), "low": low,
         "url": gg.get("url") or "", "at": gg.get("at") or it.get("at") or ""}
    if top and top.get("c") and frm != "Keyshop":       # Rabatt nur, wenn der Preis aus einem offiziellen Laden kommt
        r["cut"], r["cut_shop"] = top["c"], top["s"]
    if low is not None:
        r["over"] = round((best[0] - low) / low, 3) if low > 0 else 0.0
        r["near"] = best[0] <= low * (1 + NEAR) + 0.005
    return r


def attach(rows, mp):
    """mpp an die Zeilen der Sammlung hängen (auch zusammengefasste Fassungen über ihre Schlüssel). mate sagt, dass Mitspieler
    das Spiel selbst brauchen, nach den Arten, die in der Zeile stehen. Gehört die Steam-ID vielleicht zu einem anderen
    Spiel (store_doubt), gilt auch deren Preis nicht."""
    items = (mp or {}).get("items") or {}
    if not items:
        return rows
    for r in rows:
        if r.get("store_doubt"):
            continue
        for k in [r.get("key"), *(r.get("aliases") or [])]:
            c = cell(items[k]) if k in items else None
            if c:
                r["mpp"] = dict(c, key=k, mate=needs_copy(r.get("mp")))
                break
    return rows
