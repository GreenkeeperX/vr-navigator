"""Statuskarte im Einstellungsreiter (0.11.2, V-5): Zustand des Betriebs auf einen Blick, ohne Netz.

- `view(n_games)`: Gesamtstatus (ok, Hinweis, Problem mit Gründen), ruhende Server und die letzten Sperren, die
  letzten Läufe mit Problemen, Größe der Daten, Speicher des Prozesses, freier Platz, Version, letzte Sicherung,
  letzter Wiederherstellungstest und die Ergebnisse des Leistungstests.
- `start_test(n)`: Leistungstest nur auf Klick, nie während eines Abgleichs. Er läuft in einem eigenen Prozess mit
  einem temporären Datenordner und erfundenen Daten (`python -m app.leistung`), ohne Netz, ohne Docker und ohne
  Neustart; das Ergebnis steht mit Version und Zeit in leistung.json.
"""
import json
import os
import resource
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from datetime import datetime, timedelta, timezone

from . import bildspeicher, ruhe, sicherung, sources, store, sync

FILE = "leistung.json"
KEEP = 10                   # so viele Ergebnisse des Leistungstests bleiben
TEST_TIMEOUT_S = 1200
DISK_LOW_MB = 2048          # darunter ein Hinweis
DISK_BAD_MB = 1024          # darunter ein Problem; ab 0.11.95 1 GB statt 500 MB, damit Zeit bleibt, bevor etwas ausfällt
BACKUP_OLD_H = 72           # tägliche Sicherung älter: Problem
STEHT_H = 48                # 0.11.95: so lange kein vollständiger Abgleich: Problem (bei seltenem Zeitplan das Doppelte des Abstands)
STUMM_D, STUMM_N = 7, 3     # 0.11.95: so lange und so oft vergeblich gefragt, bis eine Quelle als verstummt gilt
CHECK_OLD_D = 45            # Wiederherstellungstest älter (monatlich fällig): Hinweis
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
dienste = []                # 0.11.96: Threads im Hintergrund, beim Start eingetragen (server.dienste)
_test = {"running": False, "started": ""}
_test_lock = threading.Lock()


def _now():
    return datetime.now(timezone.utc)


def gesund():
    """Für /healthz und den HEALTHCHECK des Containers: (gesund?, Grund), ab 0.11.96 wie in der Kaufzentrale. Billig, ohne
    Datendateien und Netz, und nur, was ein Neustart beheben kann; alles andere steht auf der Statuskarte."""
    if not os.path.isdir(store.DATA_DIR) or not os.access(store.DATA_DIR, os.W_OK | os.X_OK):
        return False, "Datenordner nicht beschreibbar"
    tot = [t.name for t in dienste if not t.is_alive()]
    return not tot, f"Dienst läuft nicht mehr: {', '.join(tot)}" if tot else ""


def _iso(at):
    return at.isoformat(timespec="seconds")


def _age(iso, at):
    try:
        return at - datetime.fromisoformat(iso)
    except (TypeError, ValueError):
        return None


def _rss_mb():
    """Speicher des Prozesses jetzt (Linux), sonst None."""
    try:
        with open("/proc/self/status", encoding="ascii") as f:
            for line in f:
                if line.startswith("VmRSS:"):
                    return round(int(line.split()[1]) / 1024, 1)
    except (OSError, ValueError):
        pass
    return None


def data_files():
    """Dateien im Datenordner mit Größe, größte zuerst; der Ordner der Sicherungen als ein Eintrag."""
    out = []
    try:
        names = os.listdir(store.DATA_DIR)
    except OSError:
        return out
    for n in names:
        p = os.path.join(store.DATA_DIR, n)
        if os.path.isfile(p):
            out.append({"name": n, "bytes": os.path.getsize(p)})
        elif n == bildspeicher.ORDNER and os.path.isdir(p):
            st = bildspeicher.stand()
            out.append({"name": n + "/", "bytes": int(st["mb"] * (1 << 20)), "n": st["n"]})
        elif n == sicherung.DIR and os.path.isdir(p):
            out.append({"name": n + "/", "bytes": sum(x.get("bytes") or 0 for x in sicherung.files()),
                        "n": len(sicherung.files())})
    return sorted(out, key=lambda x: -x["bytes"])


SPEICHER_S = 300            # so lange gilt eine Zählung des Speicherplatzes (0.11.47)
_sp = {"at": 0.0, "dir": None, "data": None}
_sp_lock = threading.Lock()
NAMEN = {"collection.json": "Sammlung", "data.json": "Titel, Importe und Preise", "pcwish.json": "PC-Wunschliste",
         "history.json": "Preisverlauf", "eingaben.json": "deine Entscheidungen", "bilder.json": "Bilder: Fehlversuche, Aufräumen"}


def speicher(rows_fn, force=False):
    """Speicherplatz des Datenordners wie im Pokédex (0.11.47): {gesamt, frei, platte, teile: [{titel, name, bytes,
    dateien, teile?}]}, groß zuerst; Bilder nach Quelle und Art, Sicherungen je Datei, kleine Dateien zusammen. rows_fn
    gibt die Zeilen für bildspeicher.belegung. Gezählt höchstens alle SPEICHER_S Sekunden und nie zweimal zugleich."""
    angefragt = time.monotonic()
    with _sp_lock:
        if _sp["data"] and _sp["dir"] == store.DATA_DIR and _sp["at"] >= angefragt:
            return _sp["data"]           # 0.11.48: während des Wartens fertig gezählt, nicht gleich noch einmal
        if not force and _sp["data"] and _sp["dir"] == store.DATA_DIR and time.monotonic() - _sp["at"] < SPEICHER_S:
            return _sp["data"]
        teile, klein = [], []
        try:
            names = sorted(os.listdir(store.DATA_DIR))
        except OSError:
            names = []
        for n in names:
            p = os.path.join(store.DATA_DIR, n)
            if n == bildspeicher.ORDNER and os.path.isdir(p):
                b = bildspeicher.belegung(rows_fn())
                teile.append({"name": n + "/", "titel": "Bilder", "bytes": sum(x["bytes"] for x in b),
                              "dateien": sum(x["dateien"] for x in b), "teile": b})
            elif n == sicherung.DIR and os.path.isdir(p):
                f = sicherung.files()
                teile.append({"name": n + "/", "titel": "Sicherungen", "bytes": sum(x.get("bytes") or 0 for x in f),
                              "dateien": len(f), "teile": [{"titel": x.get("file") or "", "bytes": x.get("bytes") or 0, "dateien": 1} for x in f]})
            elif os.path.isfile(p):
                e = {"name": n, "titel": f"{NAMEN[n]} ({n})" if n in NAMEN else n, "bytes": os.path.getsize(p), "dateien": 1}
                (teile if e["bytes"] >= 1 << 20 or n in NAMEN else klein).append(e)
        if klein:
            teile.append({"name": "", "titel": "Sonstiges (Stand, Protokolle, Einstellungen)", "bytes": sum(x["bytes"] for x in klein),
                          "dateien": len(klein), "teile": sorted(klein, key=lambda x: -x["bytes"])})
        teile.sort(key=lambda x: -x["bytes"])
        out = {"gesamt": sum(x["bytes"] for x in teile), "teile": teile}
        try:
            du = shutil.disk_usage(store.DATA_DIR)
            out.update(frei=du.free, platte=du.total)
        except OSError:
            pass
        _sp.update(at=time.monotonic(), dir=store.DATA_DIR, data=out)
        return out


def results():
    got = store.load_json(FILE, {})
    return [x for x in (got.get("results") or []) if isinstance(x, dict)]


def test_running():
    return _test["running"]


STEHT = "seit über zwei Tagen kein vollständiger Abgleich"


def abgleich_steht(sy, settings, at):
    """Kein vollständiger Lauf seit STEHT_H Stunden, obwohl der Zeitplan an ist (0.11.95). Ein einzelner Abbruch zählt nicht, der nächste
    Lauf holt ihn nach. Läuft gerade einer, zählt nur, ob er selbst schon so lange hängt (etwa nach einer Pause des Servers)."""
    if not settings.get("auto") or os.environ.get("AUTO_SYNC", "1") == "0":
        return False
    grenze = timedelta(hours=max(STEHT_H, 2 * (settings.get("hours") or 0)))
    if sy.get("running"):
        seit = _age(sy.get("started"), at)
        return seit is not None and seit >= grenze
    runs = [r for r in sy.get("runs") or [] if isinstance(r, dict)]
    alter = [a for r in runs if not r.get("error") and not r.get("interrupted") and (a := _age(r.get("finished"), at)) is not None]
    if alter:
        return min(alter) >= grenze
    alter = [a for r in runs if (a := _age(r.get("started"), at)) is not None]      # noch keiner gelang: ab dem ersten Versuch
    return bool(alter) and max(alter) >= grenze


def stille_quellen(quellen, at):
    """[[Kennung, Name]] der Quellen, die früher Daten lieferten, seit STUMM_D Tagen aber bei mindestens STUMM_N Läufen nichts mehr
    (`bad_at`, `bad_n` aus sync.merge_sources). Eine abgeschaltete Quelle zählt nicht: Ihr letzter Versuch ist alt."""
    out = []
    for k, r in (quellen or {}).items():
        if not isinstance(r, dict) or r.get("ok") is not False or r.get("manual") or not r.get("ok_at") or (r.get("bad_n") or 0) < STUMM_N:
            continue
        versuch, seit = _age(r.get("at"), at), _age(r.get("bad_at"), at)
        if versuch is not None and seit is not None and seit - versuch >= timedelta(days=STUMM_D) and versuch < timedelta(days=STUMM_D):
            out.append([k, sync.NAMES.get(k, k)])
    return sorted(out, key=lambda x: x[1].casefold())


def stoerungen(v, bisher=(), at=None):
    """{Kennung: Text} dessen, was eine Nachricht wert ist (0.11.95, app/melden.py): was man sonst verpasst und was sich nicht von selbst
    erledigt. Die Art steht vor dem Doppelpunkt. bisher: schon gemeldete Kennungen; der Speicher gilt dann erst ab DISK_LOW_MB wieder als
    frei, damit er an der Grenze nicht hin und her meldet."""
    out, backup = {}, v.get("backup") or {}
    if not v["data_ok"]:
        out["speicher:ordner"] = "Datenordner nicht beschreibbar"
    free = (v.get("disk") or {}).get("free_mb")
    if free is not None and free < (DISK_LOW_MB if "speicher" in bisher else DISK_BAD_MB):
        out["speicher"] = f"nur noch {free} MB frei"
    age = _age((backup.get("last") or {}).get("at"), at or _now())
    if v["has_data"] and age is not None and age > timedelta(hours=BACKUP_OLD_H):       # noch gar keine: kommt nach dem Start von selbst
        out["sicherung"] = "letzte Sicherung älter als drei Tage"
    if (backup.get("check") or {}).get("ok") is False:
        out["sicherung:test"] = "Wiederherstellungstest fehlgeschlagen"
    if v.get("steht"):
        out["abgleich"] = STEHT
    for k, name in v.get("stumm") or ():
        out["quelle:" + k] = f"{name} liefert seit einer Woche nichts mehr"
    return out


def overall(v, sy, at=None):
    """Gesamtstatus aus der Ansicht: (Stufe, Probleme, Hinweise). Stufe „ok“, „hinweis“ oder „problem“."""
    at = at or _now()
    bad, hint = [], []
    if not v["data_ok"]:
        bad.append("Datenordner nicht beschreibbar")
    free = (v.get("disk") or {}).get("free_mb")
    if free is not None and free < DISK_BAD_MB:
        bad.append(f"nur noch {free} MB frei")
    elif free is not None and free < DISK_LOW_MB:
        hint.append(f"nur noch {free} MB frei")
    chk = (v.get("backup") or {}).get("check") or {}
    if chk and chk.get("ok") is False:
        bad.append("Wiederherstellungstest fehlgeschlagen")
    elif v["has_data"]:
        age = _age(chk.get("at"), at)
        if age is None:
            hint.append("noch kein Wiederherstellungstest")
        elif age > timedelta(days=CHECK_OLD_D):
            hint.append("Wiederherstellungstest älter als " + str(CHECK_OLD_D) + " Tage")
    last = (v.get("backup") or {}).get("last") or {}
    if v["has_data"]:
        age = _age(last.get("at"), at)
        if age is None:
            bad.append("noch keine Sicherung")
        elif age > timedelta(hours=BACKUP_OLD_H):
            bad.append("letzte Sicherung älter als drei Tage")
    if sy.get("error") and not sy.get("running"):
        bad.append(f"letzter Abgleich abgebrochen ({sy['error']})")
    elif v.get("steht"):
        bad.append(STEHT)
    if sy.get("interrupted"):
        hint.append("letzter Abgleich unterbrochen, wird nachgeholt")
    if v["resting"]:
        hint.append(f"{len(v['resting'])} {'Server ruht' if len(v['resting']) == 1 else 'Server ruhen'}")
    src = sy.get("sources") or {}
    probs = sorted(sync.NAMES.get(k, k) for k, r in src.items()
                   if isinstance(r, dict) and r.get("ok") is False and not r.get("manual") and r.get("msg") != "ruht")
    if probs:
        hint.append("Problem bei " + ", ".join(probs))
    bl = src.get("bilder") if isinstance(src.get("bilder"), dict) else {}
    if bl.get("full"):          # 0.11.20: Bildspeicher an der eigenen Obergrenze oder an der Reserve
        hint.append("Bildspeicher voll, " + f"{int(bl.get('left') or 0):,}".replace(",", ".") + " Bilder warten")
    level = "problem" if bad else "hinweis" if hint else "ok"
    return level, bad, hint


PL_DOUBT_SHOW = 40


def view(n_games=0, at=None, pl_doubt=None):
    """pl_doubt (0.11.89): Namen der Spiele, bei denen eine Quelle Mehrspieler und eine andere höchstens 1 Spieler nennt."""
    at = at or _now()
    sy, settings = sync.status(), sync.load_settings()
    try:
        du = shutil.disk_usage(store.DATA_DIR)
        disk = {"free_mb": du.free // (1 << 20), "total_mb": du.total // (1 << 20)}
    except OSError:
        disk = {}
    files = data_files()
    bst = sicherung.state()
    v = {"version": sources.VERSION, "at": _iso(at),
         "data_ok": os.path.isdir(store.DATA_DIR) and os.access(store.DATA_DIR, os.W_OK),
         "has_data": any(f["name"] in ("data.json", "collection.json") for f in files),
         "disk": disk, "files": files, "bilder": bildspeicher.stand(settings.get("bilder_gb")), "data_bytes": sum(f["bytes"] for f in files),
         "memory": {"rss_mb": _rss_mb(), "peak_mb": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1)},
         "backup": {"last": bst.get("last") or {}, "n": len(sicherung.files()), "check": bst.get("check") or {},
                    "restored": bst.get("restored") or {}},
         "resting": [dict(e, host=h) for h, e in sorted((sy.get("resting") or {}).items())],
         "blocks": ruhe.history()[-10:][::-1],
         "runs": [r for r in (sy.get("runs") or []) if isinstance(r, dict)][-10:][::-1],
         "sync_running": bool(sy.get("running")), "games": n_games,
         "pl_doubt": {"n": len(pl_doubt or []), "names": sorted(pl_doubt or [], key=str.casefold)[:PL_DOUBT_SHOW]},
         "leistung": {"running": _test["running"], "started": _test["started"], "results": results()[::-1],
                      "n": test_size(n_games)}}
    v["steht"], v["stumm"] = abgleich_steht(sy, settings, at), stille_quellen(sy.get("sources"), at)
    v["level"], v["problems"], v["hints"] = overall(v, sy, at)
    return v


def test_size(n_games):
    """Größe der erfundenen Sammlung: so groß wie deine, auf Tausend aufgerundet (1000 bis 30000)."""
    n = -(-int(n_games or 0) // 1000) * 1000
    return min(30000, max(1000, n))


def start_test(n_games=0):
    """Leistungstest im Hintergrund starten. Fehler (ValueError), wenn ein Abgleich oder schon ein Test läuft."""
    if sync.status_running():
        raise ValueError("Während eines Abgleichs nicht; der Test misst sonst den Abgleich mit")
    with _test_lock:
        if _test["running"]:
            raise ValueError("Der Leistungstest läuft schon")
        _test.update(running=True, started=_iso(_now()))
        sync.leistung_running.set()
    threading.Thread(target=_run, args=(test_size(n_games),), daemon=True).start()
    return True


def _run(n):
    res = {"at": _iso(_now()), "version": sources.VERSION, "n": n, "ok": False, "error": ""}
    tmp = tempfile.mkdtemp(prefix="vr-navigator-leistung-")
    t0 = time.monotonic()
    try:
        env = {k: v for k, v in os.environ.items() if k in ("PATH", "LANG", "LC_ALL", "PYTHONPATH", "TZ")}
        env.update(DATA_DIR=tmp, AUTO_SYNC="0", PYTHONDONTWRITEBYTECODE="1")
        proc = subprocess.run([sys.executable, "-m", "app.leistung", str(n)], cwd=ROOT, env=env, capture_output=True,
                              text=True, timeout=TEST_TIMEOUT_S)
        lines = [x for x in proc.stdout.strip().splitlines() if x.startswith("{")]
        if proc.returncode != 0 or not lines:
            raise RuntimeError((proc.stderr.strip().splitlines() or ["ohne Ausgabe"])[-1][:160])
        got = json.loads(lines[-1])
        res.update({k: v for k, v in got.items() if isinstance(v, (int, float)) and k != "n"}, ok=True)
    except subprocess.TimeoutExpired:
        res["error"] = f"nach {TEST_TIMEOUT_S // 60} Minuten abgebrochen"
    except Exception as e:
        res["error"] = f"{type(e).__name__}: {str(e)[:160]}"
        print("Leistungstest:", res["error"], file=sys.stderr)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        res["wall_s"] = round(time.monotonic() - t0, 1)
        try:
            with store.lock:
                store.save_json(FILE, {"results": (results() + [res])[-KEEP:]})
        finally:
            _test.update(running=False, started="")
            sync.leistung_running.clear()
    return res

