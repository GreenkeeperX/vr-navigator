"""Preise für Mitspieler (0.11.83), ohne Netz.

Ein Mehrspielerspiel, das du schon hast, kostet deine Mitspieler weiter Geld. Für PC-Spiele der Sammlung mit Steam-ID,
die online, im Koop, über LAN oder als MMO gespielt werden, holt der Abgleich nachrangig (nach der Wunschliste) dieselben
Preise wie für die PC-Wunschliste: gg.deals (Händler, Keyshop, Tief) und IsThereAnyDeal (offizielle Läden). Nur
„Lokal“ oder „Splitscreen“ zählt nicht: dafür braucht niemand eine eigene Fassung.

- `wanted(col)`: welche Spiele, {Schlüssel der Sammlung: App-ID}
- `cell(e)`: knappe Angabe für die Zeile der Sammlung (Feld `mpp`)
- `attach(rows, mp)`: `mpp` an die Zeilen hängen

Abgelegt in `mitspieler.json` je Schlüssel der Sammlung im Aufbau eines PC-Wunschs (`gg`, `ph`, `itad`, `itad_id`, `sh`),
damit Preisverlauf (`verlauf.pc`) und Verlauf (`pcwish.record`, `verlauf.record_shops`) unverändert passen.
"""

FILE = "mitspieler.json"
EMPTY = {"items": {}}
NEAR = 0.1          # „gerade günstig“ für Mitspieler: bis 10 % über dem Tief (Wünsche: 5 %)
NET = ("online", "coop", "lan", "mmo", "multi")      # Arten, für die jeder Mitspieler eine eigene Fassung braucht


def needs_copy(g):
    """Braucht ein Mitspieler das Spiel selbst? Ja bei Online, Koop, LAN, MMO oder allgemein Mehrspieler."""
    mp = set(g.get("mp") or [])
    st = (g.get("steam") or {}).get("mp") or []
    return bool(mp.intersection(NET) or set(st).intersection(NET))


def wanted(col):
    """PC-Spiele der Sammlung mit Steam-ID, für die Mitspieler eine eigene Fassung brauchen: {Schlüssel: App-ID}."""
    out = {}
    for k, g in (col.get("games") or {}).items():
        if (g.get("system") or "PC") != "PC" or g.get("retro") or g.get("src") == "retro":
            continue
        if g.get("store") != "Steam" or not str(g.get("id") or "").isdigit():
            continue
        if needs_copy(g):
            out[k] = str(g["id"])
    return out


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
    """mpp an die Zeilen der Sammlung hängen (auch zusammengefasste Fassungen über ihre Schlüssel)."""
    items = (mp or {}).get("items") or {}
    if not items:
        return rows
    for r in rows:
        for k in [r.get("key"), *(r.get("aliases") or [])]:
            c = cell(items[k]) if k in items else None
            if c:
                r["mpp"] = dict(c, key=k)
                break
    return rows


def near_list(rows):
    """Für „Jetzt“, Reiter Mitspieler: Mehrspielerspiele der Sammlung, die gerade nah am Tief sind (bis NEAR darüber),
    knapp, die nächsten am Tief zuerst."""
    out = []
    for r in rows:
        p = r.get("mpp")
        if not p or p.get("over") is None or p["over"] > NEAR + 0.001:
            continue
        out.append({"key": r["key"], "name": r["name"], "players": r.get("players"), "mp": r.get("mp") or [], "mpp": p,
                    "pic": r.get("pic") or ""})
    out.sort(key=lambda x: (x["mpp"]["over"], x["mpp"]["best"], x["name"].lower()))
    return out
