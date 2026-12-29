"use strict";

/* Kopfleiste beim Scrollen (wie im eShopKompass): nach unten erst 300 px mitkommen, dann ausblenden;
   40 px nach oben zeigen sie wieder. Kleine Gegenbewegungen (Touchpad) unter 8 px zählen nicht als
   Richtungswechsel. --stick sagt der Sprungleiste, wie viel Platz die Kopfleiste gerade belegt. */
(function(){
  let lastY = scrollY, turn = scrollY, dir = 0, hidden = false;
  const set = hid => {
    hidden = hid; const el = $("stick");
    el.classList.toggle("hid", hid);
    document.documentElement.style.setProperty("--stick", hid ? "0px" : el.offsetHeight + "px");
  };
  addEventListener("scroll", () => {
    const y = scrollY;
    if(Math.abs(y - lastY) < 8 && y > 60) return;
    const d = Math.sign(y - lastY);
    if(d !== dir){ dir = d; turn = lastY; }          // Richtung gewechselt: ab hier messen
    if(dir > 0 && !hidden && y > 300 && y - turn > 300 && $("thmMenu").hidden) requestAnimationFrame(() => set(true));
    else if(dir < 0 && hidden && (turn - y > 40 || y < 60)) requestAnimationFrame(() => set(false));
    lastY = y;
  }, {passive: true});
  addEventListener("resize", () => set(hidden));
  set(false);
})();

/* ---------------------------------------------------------------- Ereignisse */
let poll = null;
function watchSync(){
  // Läuft ein Abgleich, alle 2 Sekunden Schritt und Protokoll holen; am Ende alles neu laden
  if(!S?.sync?.running || poll) return;
  poll = setInterval(async () => {
    let st;
    try{ st = await api("/api/status"); }catch(e){ return; }
    S.sync = st;
    if(!st.running){
      clearInterval(poll); poll = null;
      C = null;           // Sammlung neu laden: der Abgleich hat sie ergänzt (0.7.6, sonst galt bis zum Neuladen der alte Stand)
      await load();
      toast(st.ok === false ? "Abgleich mit Fehlern beendet" : "Abgleich fertig");
      return;
    }
    renderNav(); showLog();
  }, 2000);
}
async function load(){
  try{ S = await api("/api/state"); }
  catch(e){ $("main").innerHTML = `<p class="err">Server nicht erreichbar: ${esc(e.message)}</p>`; return; }
  if(!document.querySelector("dialog[open]")) render();
  watchSync();
}
/* Vom Lesezeichen „Meta-Käufe lesen“: Daten im Adressteil hinter #meta=, sofort aus der Adresse
   entfernen. Übernommen wird direkt (das Lesezeichen ist dein Klick); was neu war, steht in der
   Karte Meta-Bestellungen. */
const META_IN = location.hash.startsWith("#meta=") ? (() => { try{ return decodeURIComponent(location.hash.slice(6)); }catch(e){ return ""; } })() : null;
// Aus einer Benachrichtigung (0.11.94, app/melden.py): #status öffnet die Statuskarte
const STATUS_IN = location.hash === "#status";
if(META_IN !== null || STATUS_IN) history.replaceState(null, "", location.pathname + location.search);
async function metaHandOver(){
  V.tab = "settings"; V.folds["imp-meta"] = false;
  if(Zugang.gast()){ render(); Zugang.abgelehnt("Käufe und Wunschliste übernehmen geht nur in einem freigeschalteten Browser."); return; }
  try{
    const res = await api("/api/import", {kind: "meta", text: META_IN, dry: false});
    S = res.state || S;
    V.prev.meta = Object.assign({done: true}, res, {state: null});
    toast(res.n ? `${res.what || "Meta-Käufe"}: ${res.n} gelesen, ${res.ggc ? res.ggc.added ?? res.new : res.new} neu` : "Nichts erkannt. Bitte die Seite neu laden und noch einmal versuchen");
  }catch(e){ V.prev.meta = {error: e.message}; }
  render();
  openTo("imp-meta");
}
/* Offene Seite hält sich selbst aktuell: jede Minute den Stand prüfen */
setInterval(async () => {
  if(!S || poll || document.hidden) return;
  try{
    const st = await api("/api/status");
    if(st.running){ S.sync = st; renderNav(); watchSync(); }
    else if(st.finished !== (S.sync || {}).finished && !document.activeElement?.matches("input,textarea,select")) await load();
    else renderHead();
  }catch(e){}
}, 60000);
// Schickt eine Änderung, zeichnet neu und gibt die Antwort zurück (mit undo, wo es eins gibt)
async function act(path, body, errEl){
  quickNr++;          // was quickFresh gerade noch holt, ist mit dieser Änderung veraltet
  try{ const r = await api(path, body); S = r; render(); return r; }
  catch(e){ if(errEl) errEl.textContent = e.message; else failed(e, alert); return null; }
}
/* 0.11.55: Eine Entscheidung unter „Zu erledigen“ wirkt sofort: hide nimmt die Zeile heraus, der Server speichert nur und
   antwortet knapp. Den ganzen Zustand (einige Sekunden bei großer Sammlung) holt die Seite erst nach der letzten Entscheidung. */
let quickOpen = 0, quickNr = 0, quickT = 0;
async function quick(hide, path, body){
  hide(); render();
  quickOpen++; quickNr++; clearTimeout(quickT);
  let r = null;
  try{ r = await api(path, Object.assign({}, body, {lite: true})); }catch(e){ failed(e); }
  if(--quickOpen === 0) quickT = setTimeout(quickFresh, r ? 1500 : 0);
  return r;
}
async function quickFresh(){
  const nr = quickNr;
  try{ const st = await api("/api/state"); if(nr === quickNr){ S = st; render(); } }catch(e){ failed(e); }
}
const undoTo = res => res?.undo ? () => act("/api/title/restore", {titles: res.undo}).then(r => r && toast("Zurückgenommen")) : null;

// Bilder fremder Quellen (0.11.17): erst die Ausweichadresse, dann ausblenden; ab 0.11.32 merkt imgBad das Bild und
// räumt seinen Platz (Plattform-Zeichen, kein leerer Kasten)
document.addEventListener("error", ev => {
  const im = ev.target;
  if(!(im instanceof HTMLImageElement)) return;
  if(im.dataset.fb){ const u = im.dataset.fb; delete im.dataset.fb; im.src = u; return; }
  im.classList.add("broken");
  if(im.dataset.u) imgBad(im);
}, true);
// 0.11.45 (wie im eShopKompass 1.7.46): Bilder, deren Format nicht zum Kasten passt (Hüllen, 4:3-Szenen, 2:1-Titelbilder),
// ganz zeigen statt beschneiden, dahinter eine unscharfe Fassung desselben Bilds
document.addEventListener("load", ev => { if(ev.target instanceof HTMLImageElement) imgFit(ev.target); }, true);
document.addEventListener("click", async ev => {
  if(ev.target.closest("#zg-marke")){ ev.preventDefault(); V.tab = "settings"; render(); scrollTo(0, 0); openTo("gast"); return; }      // Marke „Gast“ in der Kopfzeile
  const el = ev.target.closest("[data-act]");
  if(!el) return;
  const a = el.dataset.act, v = el.dataset.v;
  if(a === "nobm"){ ev.preventDefault(); toast("Bitte in die Lesezeichenleiste ziehen, nicht anklicken"); return; }
  if(a === "tododl"){ todoDownload(v); return; }
  if(a === "todotask"){ copyNow(S.todo_tasks?.[v] || ""); toast("Auftrag kopiert. In die Routine oder einen Chat einfügen, die Antwort unter Einlesen, „Datei oder Text“"); return; }
  if(a === "opcopy"){ copyNow(S.opinion_task || ""); toast("Auftrag kopiert. In die Routine einfügen, die Antwort unter Einlesen, „Datei oder Text“"); return; }
  if(a === "bmcopy"){ copyNow(metaBm()); toast("Code kopiert. Jetzt ein Lesezeichen anlegen und den Code als Adresse einfügen"); return; }
  if(a === "thm") themeMenu($("thmMenu").hidden);
  else if(a === "thmset") setTheme(v);
  else if(a === "tab"){ V.tab = v; V.q = ""; V.pcN = 0; if(V.d) V.d.q = ""; render(); scrollTo(0, 0); }
  else if(a === "lf"){ V.lf[v] = !V.lf[v]; render(); }
  else if(a === "legend") openLegend();
  else if(a === "lgclose") $("legende").close();
  else if(a === "qs") qsOpen();
  else if(a === "versions") showVersions();
  else if(a === "gopen"){
    // Aufgeklappt rückt das Fenster nach, bis die Einzelheiten ganz zu sehen sind (wie im eShopKompass)
    const k = el.dataset.s;
    if(el.closest(".gpick")){
      const index = G_SHOWN.rows.findIndex(g => g.key === k);
      V.d.n = Math.max(V.d.n, index + 1);
      V.gAll = false;
      V.gOpen = k;
      render();
      document.querySelector(".gr.open")?.scrollIntoView({block: "center"});
      return;
    }
    if(V.gAll){ if(V.gShut.has(k)) V.gShut.delete(k); else V.gShut.add(k); keepRow(el, render); return; }
    V.gOpen = V.gOpen === k ? null : k; keepRow(el, render);
    showOpen(V.gOpen);
  }
  else if(a === "verlauf") openVerlauf(el.dataset.vr ? "vr" : el.dataset.mp ? "mp" : "pc", el.dataset.vr || el.dataset.mp || el.dataset.pc);
  else if(a === "vlclose") $("verlauf").close();
  else if(a === "vlall"){ V.vl.hide = new Set(el.dataset.v === "off" ? V.vl.data.series.map(s => s.name) : []); drawVerlauf(); }
  else if(a === "vltoggle"){ const n = el.dataset.n; V.vl.hide.has(n) ? V.vl.hide.delete(n) : V.vl.hide.add(n); drawVerlauf(); }
  // 0.9.8: immer nur ein Eintrag offen, auch in „Jetzt, Alle“ mit PC und VR in einer Tabelle
  else if(a === "todogo"){
    // 0.10.15: aus „Zu erledigen“ zu den Einzelheiten; gesucht wird nach dem Namen, die Zeile ist aufgeklappt
    const w = el.dataset.w, k = el.dataset.s, n = el.dataset.n;
    if($("qs").open) $("qs").close();        // 0.11.4: auch aus der Schnellsuche
    if(w === "lib"){ V.tab = "find"; V.d = Object.assign({}, D0, {sys: el.dataset.sys, q: n, sort: V.d.sort, seed: V.d.seed}); V.gAll = false; V.gOpen = allGames().find(g => g.aliases?.includes(k))?.key || k; V.q = ""; }
    else { V.tab = "wish"; V.wsub = w; V.q = n; V.pwOpen = w === "pc" ? k : null; V.vwOpen = w === "vr" ? k : null; V.pcMp = []; for(const f in V.lf) V.lf[f] = false; }
    render(); scrollTo(0, 0);
    requestAnimationFrame(() => document.querySelector(".gr.open")?.scrollIntoView({block: "start"}));
  }
  else if((a === "pwopen" || a === "vwopen") && V.wAll[wCtx()]){ const k = el.dataset.s; V.wShut.has(k) ? V.wShut.delete(k) : V.wShut.add(k); keepRow(el, render); }
  // 0.11.82: alle Titel der Ansicht auf oder zu, im Reiter VR auch die Gruppen
  else if(a === "wall"){ V.wAll[wCtx()] = !!v; V.wShut.clear(); V.pwOpen = V.vwOpen = null; $("main").querySelectorAll("details.grp[data-kc]").forEach(d => { d.open = !!v; keepFold(d); }); saveView(); render(); }
  else if(a === "pwopen"){ V.pwOpen = V.pwOpen === el.dataset.s ? null : el.dataset.s; V.vwOpen = null; keepRow(el, render); showOpen(V.pwOpen); }
  else if(a === "vwopen"){ V.vwOpen = V.vwOpen === el.dataset.s ? null : el.dataset.s; V.pwOpen = null; keepRow(el, render); showOpen(V.vwOpen); }
  else if(a === "nowk"){ V.nowKind = v || ""; render(); }
  else if(a === "gdesc"){ if(String(getSelection() || "").trim()) return; V.gDesc = V.gDesc === el.dataset.s ? null : el.dataset.s; render(); }
  else if(a === "gall"){ V.gAll = !!v; V.gShut.clear(); V.gOpen = null; render(); }
  else if(a === "gmark"){
    // Sofort zeigen, dann speichern; ein Fehler lädt den Stand des Servers neu
    const game = gameOf(el.dataset.s);
    const key = game ? markKey(game) : el.dataset.s, k = el.dataset.k, val = k === "fav" || k === "ign" ? !!v : v || null;
    const m = Object.assign({}, (S.marks = S.marks || {})[key]);
    if(val) m[k] = val; else delete m[k];
    // Favorit und ignorieren schließen sich aus
    if(val && k === "fav") delete m.ign;
    if(val && k === "ign") delete m.fav;
    if(Object.keys(m).length) S.marks[key] = m; else delete S.marks[key];
    // 0.10.7: ohne Filter oder Mischung nach Mein Stand nur Knöpfe und Zeichen am Namen austauschen statt alles neu zu
    // zeichnen; so zuckt die Tabelle beim Klicken nicht
    const g = !V.d.me && !V.d.mix && V.tab === "find" && game;
    if(!g || !patchMarks(g)) render();
    api("/api/mark", {key, k, v: val}).then(r => { S.marks = r.marks; }).catch(e => { failed(e); load(); });
  }
  else if(a === "tshut") el.closest(".gt-d")?.previousElementSibling?.querySelector(".gt-b")?.click();
  else if(a === "tsort"){
    // data-d0="-1": erster Klick absteigend, etwa bei Wertungen; dritter Klick zurück zur gewählten Sortierung
    const t = el.dataset.t, k = el.dataset.k, cur = V.sorts[t], d0 = Number(el.dataset.d0) || 1;
    if(!cur || cur.k !== k) V.sorts[t] = {k, dir: d0};
    else if(cur.dir === d0) cur.dir = -d0;
    else delete V.sorts[t];
    const kb = document.activeElement?.matches("[data-act=tsort]");
    render();
    if(kb) document.querySelector(`[data-act="tsort"][data-t="${CSS.escape(t)}"][data-k="${CSS.escape(k)}"]`)?.focus();
  }
  else if(a === "dmix"){ setMix(v); render(); }
  else if(a === "dmixoff" || a === "dpickoff"){
    // Mischung zurücknehmen: Vorschläge weg; ihre Filter bleiben nur bei „Schließen“
    if(a === "dmixoff" && !["surprise", "one"].includes(V.d.mix)) V.d = Object.assign({}, D0, {sys: V.d.sys, pf: V.d.pf}); else V.d.mix = "";
    render();
  }
  else if(a === "dplatform"){
    const all = [...new Set(allGames().map(platformOf))];
    V.d.pf = v === "all" ? [] : all.filter(p => v === "nonin" ? !NINTENDO.has(p)
      : p === "PC" || p === "VR" || v === "switch" && (p === "Switch" || p === "Switch 2"));
    if(v !== "all" && !V.d.pf.length) V.d.pf = ["-"];
    V.d.mix = ""; V.d.n = D0.n; V.menu = "pf"; render();
  }
  else if(a === "dgoff" || a === "dmpoff" || a === "dhowoff"){ const f = a === "dgoff" ? "g" : a === "dhowoff" ? "how" : "mp"; V.d[f] = V.d[f].filter(x => x !== v); V.d.mix = ""; V.d.n = D0.n; render(); }
  else if(a === "dgop"){ V.d.gop = v; V.d.mix = ""; V.d.n = D0.n; V.menu = "g"; render(); }
  else if(a === "dgclear"){ V.d.g = []; V.d.gnot = []; V.d.mix = ""; V.d.n = D0.n; V.menu = "g"; render(); }
  // Genre ausschließen (0.10.27): „ohne“ schaltet um und nimmt ein gesetztes Häkchen weg
  else if(a === "dgnot"){ const on = V.d.gnot.includes(v); V.d.gnot = on ? V.d.gnot.filter(x => x !== v) : V.d.gnot.concat(v); if(!on) V.d.g = V.d.g.filter(x => x !== v); V.d.mix = ""; V.d.n = D0.n; V.menu = "g"; render(); }
  else if(a === "dgnotoff"){ V.d.gnot = V.d.gnot.filter(x => x !== v); V.d.mix = ""; V.d.n = D0.n; render(); }
  else if(a === "dyoff" || a === "dyclear"){ if(a === "dyclear"){ V.d.y0 = V.d.y1 = 0; V.menu = "yr"; } else if(v === "y0" || v === "y1") V.d[v] = 0; V.d.mix = ""; V.d.n = D0.n; render(); }
  else if(a === "dreset"){ V.d = Object.assign({}, D0, {sort: V.d.sort, sys: V.d.sys}); delete V.sorts.find; render(); }
  // Suche gilt nur im Reiter, in dem sie steht (0.8.7)
  else if(a === "wsub"){ V.wsub = v === "pc" ? "pc" : "vr"; V.q = ""; V.pcN = 0; render(); }
  else if(a === "dsys"){
    // Ein anderer Reiter hat andere Spalten: Sortierung nach Spalte und Filter, die es dort nicht gibt, fallen weg
    V.d.sys = v; V.d.q = ""; V.d.sw = ""; V.d.how = []; V.d.hr = 0; V.d.usk = ""; V.d.st = ""; V.d.cb = 0; V.d.vm = 0; V.d.wh = 0; V.d.vr = 0; V.d.xp = 0; V.d.n = D0.n; V.gOpen = null; V.gAll = false; V.gShut.clear(); delete V.sorts.find;
    if(V.d.mix && !(v === "VR" ? MIXES.find(x => x[0] === V.d.mix)?.[4] : true)) V.d = Object.assign({}, D0, {sys: v, sort: V.d.sort});
    if(V.d.mix) V.d.seed = newSeed();
    render();
  }
  else if(a === "dshuffle"){ V.d.seed = newSeed(); render(); }
  else if(a === "dmore"){ V.d.n += D0.n; render(); }
  else if(a === "pcmore"){ V.pcN = (V.pcN || PC_PAGE) + PC_PAGE; render(); }
  else if(a === "dqclear"){ V.d.q = ""; render(); $("dq")?.focus(); }
  else if(a === "qclear"){ V.q = ""; render(); $("q")?.focus(); }
  else if(a === "foldall"){ $("main").querySelectorAll("details[data-kc]").forEach(d => { d.open = !!v; keepFold(d); }); saveView(); }
  else if(a === "golists"){
    V.tab = "settings";
    if(v === "bt-disk" && !V.betrieb) await loadBetrieb();      // den Teil gibt es erst, wenn der Zustand da ist
    render();
    openTo(v || "todo");
  }
  else if(a === "jump"){
    ev.preventDefault();
    openTo(v);
  }
  else if(a === "pickrestore") $("restoreFile").click();
  else if(a === "edit") openEdit(el.dataset.k);
  else if(a === "bundleadd"){ $("f-bundle").insertAdjacentHTML("beforeend", bundleField("")); $("f-bundle").lastElementChild.focus(); }
  else if(a === "close") $("edit").close();
  else if(a === "del"){
    // Kein Rückfrage-Fenster: gelöscht wird sofort, der Hinweis bietet „Rückgängig“
    const name = $("f-name")?.value || "Titel";
    const res = await act("/api/title/delete", {key: el.dataset.k});
    if(res){ $("edit").close(); toast(`„${name}“ gelöscht`, undoTo(res)); }
  }
  else if(a === "flat"){
    // 0.11.56: „kein VR-Spiel“ unter „Ohne Meta-ID“: raus aus der VR-Liste, die PC-Sammlung bleibt
    const x = (S.todo || []).find(y => y.key === el.dataset.k) || {};
    const res = await act("/api/title/delete", {key: el.dataset.k, why: "kein VR-Spiel"});
    if(res) toast(`„${x.name || "Titel"}“ aus der VR-Liste genommen`, undoTo(res));
  }
  else if(a === "sync"){ if(await act("/api/sync", el.dataset.v === "fast" ? {fast: true} : {})) watchSync(); }
  else if(a === "spneu"){ V.speicher = null; loadSpeicher(true); render(); }
  else if(a === "leistung"){
    try{ V.betrieb = await api("/api/leistung", {}); V.betriebAt = Date.now(); toast("Leistungstest läuft; das Ergebnis steht gleich unter Leistungstest"); setTimeout(() => loadBetrieb(true), 3000); }
    catch(e){ failed(e); }
    render();
  }
  else if(a === "diag"){
    V.diagRunning = true; render();
    // 0.8.0: der Test läuft auf dem Server weiter, die Seite fragt alle zwei Sekunden nach (kein 504 mehr)
    try{
      let d = await api("/api/diag", {}), miss = 0;
      while(d.running){
        await new Promise(r => setTimeout(r, 2000));
        try{ d = await api("/api/diag"); miss = 0; }
        catch(e){ if(++miss > 5) throw e; }
      }
      if(d.error || !d.lines) throw new Error(d.error || "keine Antwort");
      V.diag = d.lines; V.diagAt = clock(new Date());
    }
    catch(e){ V.diag = ["Test fehlgeschlagen: " + e.message]; }
    V.diagRunning = false; render();
  }
  else if(a === "gcopy"){ ev.stopPropagation(); copyNow((G_SHOWN?.rows || []).map(g => g.name).join("\n")); }
  else if(a === "gdl") gExport();
  else if(a === "copy") copyNow(v === "diag" ? (V.diag || []).join("\n") : logText());
  else if(a === "showlog"){
    V.tab = "settings"; V.folds.logbox = false; render();
    openTo("logfold");
  }
  else if(a === "unwish"){
    const k = el.dataset.k, name = (S.wishlist.find(r => r.key === k) || {}).name || "Titel";
    if(await act("/api/title", {key: k, wish: false})) toast(`„${name}“ von der Wunschliste genommen`, () => act("/api/title", {key: k, wish: true}));
  }
  else if(a === "merge"){ const res = await act("/api/merge", {keep: el.dataset.a, gone: el.dataset.b}); if(res) toast("Zusammengeführt", undoTo(res)); }
  else if(a === "notsame") act("/api/not_same", {a: el.dataset.a, b: el.dataset.b});
  else if(a === "steamok") act("/api/title", {key: el.dataset.k, steam_sure: true});
  else if(a === "pngone"){
    // 0.11.53: fehlte im letzten Playnite-Export; ohne Schlüssel gilt es für alle
    const k = el.dataset.k, x = (S.playnite?.gone || []).find(y => y.key === k);
    try{
      const res = await api("/api/playnite/gone", k ? {action: v, key: k} : {action: v, all: true});
      S.playnite.gone = res.gone; if(res.collection) C = res.collection;
      const who = x ? `„${x.name}“` : `${res.changed} Spiele`;
      toast(v === "drop" ? `${who} aus der Sammlung entfernt` : `${who} behalten`);
    }catch(e){ failed(e); }
    render();
  }
  else if(a === "retrogone"){
    try{
      const res = await api("/api/retro/gone", {action: v});
      C = res.collection; if(S.imports.retro) S.imports.retro.gone = 0;
      toast(v === "drop" ? `${res.changed} Spiele aus der Sammlung entfernt` : `${res.changed} Spiele behalten`);
    }catch(e){ failed(e); }
    render();
  }
  else if(a === "pcid"){
    const k = el.dataset.k, x = (S.pcwish_ids || []).find(y => y.key === k) || {};
    try{
      const res = await api("/api/pcwish/id", {key: k, appid: el.dataset.v});
      S.pcwish = res.pcwish; S.pcwish_ids = res.pcwish_ids;
      toast(el.dataset.v ? `Steam-ID für „${x.name}“ übernommen; Preise und Spielinfos kommen mit dem nächsten Abgleich` : `Vorschläge für „${x.name}“ verworfen`);
    }catch(e){ failed(e); }
    render();
  }
  else if(a === "nearok" || a === "nearno"){
    const k = el.dataset.k, x = (S.retro_near || []).find(y => y.key === k) || {};
    try{
      const res = await api("/api/retro/near", {key: k, ok: a === "nearok"});
      patchC(res); S.retro_near = res.retro_near;
      toast(a === "nearok" ? `„${x.name}“ gilt jetzt als „${x.near}“` : `Vorschlag für „${x.name}“ verworfen`);
    }catch(e){ failed(e); }
    render();
  }
  else if(a === "scolok" || a === "scolno"){
    // 0.11.52: vermutete Steam-ID der Sammlung; Rückgängig nimmt die Entscheidung zurück
    const k = el.dataset.k, x = (S.steamcol || []).find(y => y.key === k) || {}, ok = a === "scolok";
    const set = v => api("/api/steamcol", {key: k, ok: v}).then(r => { patchC(r); S.steamcol = r.steamcol; render(); });
    try{
      await set(ok);
      toast(ok ? `Steam ${x.steam_appid} gehört jetzt zu „${x.name}“` : `Steam ${x.steam_appid} gehört nicht zu „${x.name}“`, () => set(null));
    }catch(e){ failed(e); }
  }
  else if(a === "f2ok" || a === "f2no"){
    // 0.11.9: ähnlicher Name zu einem VR-Port oder UEVR-Profil; Rückgängig nimmt die Entscheidung zurück
    const keys = el.dataset.k.split(",").filter(Boolean), id = el.dataset.v, ok = a === "f2ok";
    const x = (S.f2vr_near || []).find(y => y.id === id && y.keys.join(",") === el.dataset.k) || {};
    const set = v => api("/api/f2vr/near", {keys, id, ok: v}).then(r => { patchC(r); S.f2vr_near = r.f2vr_near; render(); });
    try{
      await set(ok);
      toast(ok ? `„${x.src}“ gehört jetzt zu „${x.name}“` : `Vorschlag „${x.src}“ für „${x.name}“ verworfen`, () => set(null));
    }catch(e){ failed(e); }
  }
  else if(a === "lists"){
    const keys = el.dataset.keys.split(",").filter(Boolean);
    const res = await quick(() => { S.lists = (S.lists || []).filter(x => !keys.includes(x.key)); }, "/api/wishes", {kind: v, keys});
    if(res) toast(`${res.changed} ${res.changed === 1 ? "Titel" : "Titel"} ${{keep: "als Wunsch behalten", drop: "von der Wunschliste genommen", wish: "wieder gewünscht"}[v]}`, undoTo(res));
  }
  else if(a === "ownok"){
    // 0.11.54: Besitz nachgesehen; „gehört mir“ blendet die Meldung aus, ab 0.11.55 nimmt „gehört mir nicht“ den Besitz heraus
    const keys = el.dataset.keys.split(",").filter(Boolean);
    const res = await quick(() => { S.own_check.doubt = S.own_check.doubt.filter(x => !keys.includes(x.key)); }, "/api/besitz", {keys, mine: v !== "no"});
    if(res) toast(`${res.changed === 1 ? "Ein Titel" : `${res.changed} Titel`}: ${v === "no" ? "gehört dir nicht" : res.changed === 1 ? "gehört dir" : "gehören dir"}`, undoTo(res));
  }
  else if(a === "pcver"){
    // 0.11.55: Steam-Fassung unter anderem Namen übernehmen oder „keine“
    const k = el.dataset.k, x = (S.todo || []).find(y => y.key === k && y.kind === "pcver") || {};
    if(await quick(() => { S.todo = S.todo.filter(y => y !== x); }, "/api/title", v ? {key: k, steam_appid: v} : {key: k, steam_none: true}))
      toast(v ? `Steam ${v} gehört jetzt zu „${x.name || "Titel"}“, Preise kommen mit dem nächsten Abgleich` : `„${x.name || "Titel"}“: keine Fassung bei Steam`,
        v ? null : () => act("/api/title", {key: k, steam_none: false}));
  }
  else if(a === "metaver"){
    // 0.11.58: Quest-Fassung unter anderem Namen übernehmen oder „keine“
    const k = el.dataset.k, x = (S.todo || []).find(y => y.key === k && y.kind === "meta") || {};
    if(await quick(() => { S.todo = S.todo.filter(y => y !== x); }, "/api/title", v ? {key: k, meta_id: v} : {key: k, meta_none: true}))
      toast(v ? `Die Quest-Fassung gehört jetzt zu „${x.name || "Titel"}“, Preise kommen mit dem nächsten Abgleich` : `„${x.name || "Titel"}“: keine Fassung für die Quest`,
        v ? null : () => act("/api/title", {key: k, meta_none: false}));
  }
  else if(a === "deign"){
    const k = el.dataset.k, ign = el.dataset.v === "1", sy = el.dataset.sys || "";
    const x = (S.retro_de || []).find(y => y.key === k) || C?.games?.find?.(y => y.key === k) || {};
    const keys = k ? [k] : (S.retro_de || []).filter(y => !sy || y.system === sy).map(y => y.key);
    try{
      const res = await api("/api/retro/de", Object.assign(k ? {key: k} : {all: true, system: sy}, {ign}));
      patchC(res); S.retro_de = res.retro_de;
      toast(!ign ? `„${x.name || "Spiel"}“ zeigt wieder „DE fehlt“` : k ? `„DE fehlt“ bei „${x.name || "Spiel"}“ ignoriert`
        : `${res.changed} ${res.changed === 1 ? "Spiel" : "Spiele"}${sy ? ` (${sy})` : ""} ignoriert`,
        ign ? () => api("/api/retro/de", {keys, ign: false}).then(r => { patchC(r); S.retro_de = r.retro_de; render(); }) : null);
    }catch(e){ failed(e); }
    render();
  }
  else if(a === "vrlink"){
    // 0.11.25: VR-Titel und Spiel der Sammlung PC trennen (data-v "") oder wieder verbinden ("1"), mit Rückgängig
    const key = el.dataset.k, title = el.dataset.t, ok = el.dataset.v === "1";
    const set = v => api("/api/vrlink", {key, title, ok: v}).then(r => { S.marks = r.marks; C = null; render(); });
    try{
      await set(ok);
      toast(ok ? "VR-Titel und Spiel wieder verbunden" : "VR-Titel und Spiel getrennt", () => set(!ok));
    }catch(e){ failed(e); }
    return;
  }
  else if(a === "gview"){ V.gview = v; saveView(); render(); return; }
  else if(a === "dfold"){ const open = !dfOpen(); if(open === !matchMedia(DF_NARROW).matches) delete V.folds["d-filter"]; else V.folds["d-filter"] = !open; saveView(); render(); return; }
  else if(a === "wview"){ V[W_VIEWKEY[wPage()]] = v; saveView(); render(); return; }
  else if(a === "clipedit"){ V.clipEdit = el.dataset.s || ""; render(); return; }
  else if(a === "shotnav"){ shotStep(el.dataset.s, Number(v) || 0); return; }
  else if(a === "shotbig"){ shotBox(el.dataset.s); return; }
  else if(a === "clipsave"){
    // Eigener Gameplay-Clip (0.11.13): Link mit Startzeit, Länge freiwillig; „entfernen“ ohne Link
    const box = el.closest(".gclip"), val = f => box?.querySelector(`[data-clip="${f}"]`)?.value || "";
    const del = el.dataset.v === "del";
    const res = await api("/api/clip", {key: el.dataset.s, url: del ? "" : val("url"), len: del ? "" : val("len")});
    await patchC(res);
    V.clipEdit = "";
    toast(del ? "Clip entfernt" : "Clip gespeichert");
    render();
  }
  else if(a === "ownok"){
    const k = el.dataset.k;
    const take = el.dataset.take === "1";
    const res = await api("/api/retro/own", Object.assign(k ? {key: k} : {all: true}, take ? {take: true} : {}));
    patchC(res); S.retro_own = res.retro_own;
    toast(take ? (k ? "Das Genre der Quellen gilt" : "Das Genre der Quellen gilt für alle") : k ? "Deine Liste gilt" : "Deine Liste gilt für alle");
    render();
  }
  else if(a === "steamwrong"){
    const k = el.dataset.k, x = (S.todo || []).find(y => y.key === k) || {};
    if(await act("/api/title", {key: k, steam_appid: ""})) toast(`Steam-ID von „${x.name || "Titel"}“ entfernt`, x.steam_appid ? () => act("/api/title", {key: k, steam_appid: x.steam_appid}) : null);
  }
  else if(a === "preview" || a === "apply"){
    V.txt = Object.assign(V.txt || {}, {[v]: $("txt-" + v).value});
    if(v === "file") V.kindFile = $("kind-file")?.value || "auto";
    await runImport(v, a === "apply");
  }
});

/* Einlesen: Vorschau oder Übernehmen für ein Importfeld (file, retro). Ab 0.11.56 steht in V.busy, was gerade läuft: Der
   Server prüft mehrere Sekunden, und zeichnet sich die Seite dazwischen neu, sah der Knopf wieder unbenutzt aus */
async function runImport(v, apply){
  if(V.busy?.[v]) return;
  const text = V.txt?.[v] || "";
  V.busy = Object.assign(V.busy || {}, {[v]: apply ? "apply" : "preview"});
  if(!apply) V.prev[v] = null;
  render("imp-" + v);
  try{
    const res = await api("/api/import", Object.assign({kind: v === "file" ? V.kindFile || "auto" : v, text, dry: !apply}, v === "retro" && V.retroLists?.length ? {lists: V.retroLists} : {}));
    V.prev[v] = apply ? Object.assign({done: true}, res, {state: null}) : res;
    if(res.state) S = res.state;
    if(apply){ V.txt[v] = ""; if(v === "retro") V.retroLists = null; if(res.collection || res.kind === "retro" || res.kind === "todo") C = null; }
  }catch(e){ V.prev[v] = {error: e.message}; }
  finally{ V.busy[v] = ""; }
  render("imp-" + v);
}

// Suchfelder (0.11.0): der Wert gilt sofort, gezeichnet wird erst nach einer kurzen Pause im Tippen. Bei großen
// Listen (Sammlung mit Tausenden Spielen) zeichnete sonst jeder Tastendruck alles neu
const SEARCH_MS = 180;
let searchTimer = 0;
function searchLater(fn){ clearTimeout(searchTimer); searchTimer = setTimeout(fn, SEARCH_MS); }
document.addEventListener("input", ev => {
  // Eingefügter Text im Importfeld (0.11.56): gleich merken, sonst ist er weg, wenn sich die Seite neu zeichnet
  if(ev.target.id === "txt-file" || ev.target.id === "txt-retro") V.txt = Object.assign(V.txt || {}, {[ev.target.id.slice(4)]: ev.target.value});
  if(ev.target.dataset.in === "q"){ V.q = ev.target.value; searchLater(() => { V.focusQ = true; render(); V.focusQ = false; }); }
  if(ev.target.dataset.in === "gq"){
    V.gq = ev.target.value; V.menu = "g";
    searchLater(() => { render(); const q = document.querySelector("[data-in=gq]"); q?.focus(); q?.setSelectionRange(q.value.length, q.value.length); });
  }
  if(ev.target.dataset.in === "dq"){
    V.d.q = ev.target.value; V.d.n = D0.n;
    searchLater(() => { render(); const q = $("dq"); q?.focus(); q?.setSelectionRange(q.value.length, q.value.length); });
  }
});

document.addEventListener("change", async ev => {
  const t = ev.target, dt = t.dataset;
  // Sortieren, Filter-Häkchen, Genre und Mehrspieler in Entdecken; ein offenes Menü bleibt offen
  if(dt.sort){ delete V.sorts[sortTable(dt.sort)]; if(t.value) V[{wish: "sort", now: "nowSort", pc: "pcSort"}[dt.sort]] = t.value; render(); return; }
  if("shop" in dt){ V.nowShop = t.value; render(); return; }
  if(dt.lf){ V.lf[dt.lf] = t.checked; V.menu = "lf"; render(); return; }
  if(dt.pmp){ V.pcMp = t.checked ? V.pcMp.concat(dt.pmp) : V.pcMp.filter(y => y !== dt.pmp); V.menu = "pmp"; render(); return; }
  if(dt.dpf){
    const all = [...new Set(allGames().map(platformOf))];
    const selected = new Set(V.d.pf.length ? V.d.pf : all);
    if(t.checked) selected.add(dt.dpf); else selected.delete(dt.dpf);
    const chosen = all.filter(p => selected.has(p));
    V.d.pf = chosen.length === all.length ? [] : chosen.length ? chosen : ["-"];
    V.d.mix = ""; V.d.n = D0.n; V.menu = "pf"; render();
    return;
  }
  if(dt.dg || dt.dmp || dt.dhow){
    const f = dt.dg ? "g" : dt.dhow ? "how" : "mp", x = dt.dg || dt.dmp || dt.dhow;
    V.d[f] = t.checked ? V.d[f].concat(x) : V.d[f].filter(y => y !== x);
    if(f === "g" && t.checked) V.d.gnot = V.d.gnot.filter(y => y !== x);      // gewählt und ausgeschlossen zugleich geht nicht
    V.d.mix = ""; V.d.n = D0.n; V.menu = f; render(); return;
  }
  if(dt.bgr){         // 0.11.20: eigene Obergrenze für gespeicherte Bilder, leer = keine
    if(await act("/api/settings", {bilder_gb: t.value === "" ? 0 : Number(t.value)}, $("bgr-err"))){ toast(t.value === "" ? "Keine eigene Obergrenze für Bilder" : `Bilder höchstens ${t.value} GB`); loadBetrieb(true); }
    return;
  }
  if(dt.sched){
    const f = t.form, body = {auto: f.auto.checked, hours: Number(f.hours.value)};
    if(await act("/api/settings", body, $("s-err"))) toast("Zeitplan gespeichert");
    return;
  }
  const ds = dt.dset;
  if(ds){
    const el = ev.target;
    if(ds === "sort"){ delete V.sorts.find; if(!el.value){ render(); return; } }
    V.d[ds] = el.type === "checkbox" ? (el.checked ? 1 : 0) : typeof D0[ds] === "number" ? Number(el.value) || 0 : el.value;
    if(ds === "sort" && el.value === "random") V.d.seed = newSeed();
    if(ds !== "sort") V.d.mix = "";
    V.d.n = D0.n;
    render();
    return;
  }
  const kind = ev.target.dataset.file;
  if(!kind || !ev.target.files[0]) return;
  if(kind === "retrodir"){
    // Nur die Namen: relativer Pfad je Datei, Archiv-Ordner (…_zip) gleich hier weggelassen
    // 0.8.8: dazu die Größe (hinter einem Tabulator) und deine Ordner-Listen „…_ordner.csv“, auch aus „…_zip/_Sortierung“
    const all = [...ev.target.files], path = f => f.webkitRelativePath || f.name;
    const lines = all.filter(f => !/(^|\/)[^/]*_zip\//i.test(path(f))).map(f => path(f) + (f.size ? "\t" + f.size : ""));
    V.retroLists = await Promise.all(all.filter(f => /(^|\/)[^/]*_ordner\.csv$/i.test(path(f)) && f.size < 5e6).slice(0, 60).map(async f => ({path: path(f), text: await f.text()})));
    ev.target.value = "";
    V.txt = Object.assign(V.txt || {}, {retro: lines.join("\n")});
    V.folds["imp-retro"] = false;
    await runImport("retro", false);
    return;
  }
  const f = ev.target.files[0];
  if(kind === "lbox"){ await lboxUpload(f); return; }
  if(f.size > 45e6){ alert("Datei zu groß"); return; }
  const text = await f.text();
  if(kind === "restore"){
    let obj;
    try{ obj = JSON.parse(text); }catch(e){ alert("Keine gültige Sicherung"); return; }
    ev.target.value = "";
    // 0.11.0: erst Vorschau vom Server (was übernommen wird, was bleibt), dann einspielen; vorher sichert der Server den jetzigen Stand
    const body = {data: obj.data || obj, collection: obj.collection, pcwish: obj.pcwish, version: obj.version};
    let p;
    try{ p = await api("/api/restore", Object.assign({dry: true}, body)); }catch(e){ alert("Sicherung nicht übernommen: " + e.message); return; }
    const part = (r, what) => r.take ? `${what}: ${r.n} statt jetzt ${r.now}` + (r.dropped ? ` (${r.dropped} ohne Namen ausgelassen)` : "") : `${what}: ${r.why}`;
    const msg = ["Sicherung einlesen?" + (p.version ? ` (Version ${p.version})` : ""),
      `Titel: ${p.data.titles} statt jetzt ${p.data.titles_now}` + (p.data.marks != null ? `, Mein Stand: ${p.data.marks} statt ${p.data.marks_now}` : ""),
      part(p.collection, "Sammlung"), part(p.pcwish, "PC-Wunschliste"),
      p.data.kept.length ? `Bleibt wie jetzt (nicht in der Sicherung): ${p.data.kept.join(", ")}` : "",
      p.data.skipped.length ? `Nicht übernommen (falsche Form): ${p.data.skipped.join(", ")}` : "",
      "Vorher sichert der Server den jetzigen Stand im Datenordner (sicherungen/)."].filter(Boolean).join("\n");
    if(confirm(msg)){
      try{
        const r = await api("/api/restore", Object.assign({dry: false}, body));
        S = r; C = null; render(); toast("Sicherung eingelesen, vorheriger Stand gesichert");
      }catch(e){ failed(e, alert); }
    }
    return;
  }
  // 0.11.56: gleich prüfen, ohne Klick auf „Vorschau“
  V.txt = Object.assign(V.txt || {}, {[kind]: text});
  V.kindFile = $("kind-file")?.value || "auto";
  await runImport(kind, false);
});

document.addEventListener("submit", async ev => {
  const f = ev.target, kind = f.dataset.form;
  if(kind === "sched") ev.preventDefault();
  if(kind === "melden"){ ev.preventDefault(); await meldenSubmit(f, !!ev.submitter?.dataset.test); return; }
  if(kind === "accounts"){
    ev.preventDefault();
    const body = {steam_id: f.steam_id.value.trim(), sharenite: f.sharenite.value.trim()};
    if(f.steam_key.value.trim()) body.steam_key = f.steam_key.value.trim();
    if(f.steam_clear?.checked) body.steam_key = "";
    body.steam_wish = f.steam_wish.checked;
    if(f.gg_wish.value.trim()) body.gg_wish = f.gg_wish.value.trim();
    if(f.gg_wish_clear?.checked) body.gg_wish = "";
    if(f.gg_key.value.trim()) body.gg_key = f.gg_key.value.trim();
    if(f.gg_clear?.checked) body.gg_key = "";
    for(const k of ["igdb_id", "igdb_secret"]) if(f[k].value.trim()) body[k] = f[k].value.trim();
    if(f.igdb_clear?.checked) body.igdb_id = body.igdb_secret = "";
    if(f.nexus_key.value.trim()) body.nexus_key = f.nexus_key.value.trim();
    if(f.nexus_clear?.checked) body.nexus_key = "";
    if(f.itad_key.value.trim()) body.itad_key = f.itad_key.value.trim();
    if(f.itad_clear?.checked) body.itad_key = "";
    if(f.sgdb_key.value.trim()) body.sgdb_key = f.sgdb_key.value.trim();
    if(f.sgdb_clear?.checked) body.sgdb_key = "";
    if(await act("/api/settings", body, $("a-err"))) toast("Gespeichert, gilt ab dem nächsten Abgleich");
  }
  if(kind === "edit"){
    ev.preventDefault();
    const cb = f.crossbuy.value;
    const ok = await act("/api/title", {key: f.dataset.k, name: f.name.value, meta_id: f.meta_id.value, steam_appid: f.steam_appid.value,
      crossbuy: cb === "yes" ? true : cb === "no" ? false : null, wish: f.wish.checked,
      owned_meta: f.owned_meta.checked, owned_pc: f.owned_pc.checked, note: f.note.value,
      contains: [...f.querySelectorAll("input[name=contains]")].map(x => x.value.trim()).filter(Boolean)}, $("f-err"));
    if(ok) $("edit").close();
  }
});

// Klappzustände merken: nur die Abweichung von der Vorgabe (offen, mit data-shut zu). Während
// einer Suche ist alles offen; das zählt nicht als Wahl.
function keepFold(d){
  const k = d.dataset?.kc;
  if(!k || searching()) return;
  if(d.open === !d.dataset.shut) delete V.folds[k]; else V.folds[k] = !d.open;
}
document.addEventListener("toggle", ev => {
  const d = ev.target.dataset;
  if(d?.kc){ keepFold(ev.target); saveView(); foldSync(); if(d.kc === "bt-disk" && ev.target.open) loadSpeicher(); }
  else if(d?.menu){
    // ein Menü zur Zeit
    if(ev.target.open){ V.menu = d.menu; document.querySelectorAll("details.menu[open]").forEach(x => { if(x !== ev.target) x.open = false; }); }
    else if(V.menu === d.menu) V.menu = "";
  }
  else if(d?.more) ev.target.open ? V.more.add(d.more) : V.more.delete(d.more);    // nur bis zum Neuladen
}, true);
document.addEventListener("click", ev => {
  if(!ev.target.closest(".thm")) themeMenu(false);
  if(!ev.target.closest("details.menu")){ V.menu = ""; document.querySelectorAll("details.menu[open]").forEach(x => { x.open = false; }); }
});
document.addEventListener("keydown", ev => {
  // Spaltenköpfe sind keine Knöpfe: Enter und Leertaste sortieren wie ein Klick
  if((ev.key === "Enter" || ev.key === " ") && ev.target.matches?.("[data-act=tsort],[data-act=tshut]")){ ev.preventDefault(); ev.target.click(); return; }
  if(ev.key !== "Escape") return;
  themeMenu(false);
  if(V.menu){ V.menu = ""; document.querySelectorAll("details.menu[open]").forEach(x => { x.open = false; }); }
  if(ev.target.id === "q" && V.q){ ev.preventDefault(); V.q = ""; render(); $("q")?.focus(); }
  if(ev.target.id === "dq" && V.d.q){ ev.preventDefault(); V.d.q = ""; render(); $("dq")?.focus(); }
});
addEventListener("resize", navFade);
$("nav").addEventListener("scroll", navFade);

renderTheme();
readFindHash();
load().then(() => {
  if(META_IN !== null && S) metaHandOver();
  else if(STATUS_IN && S){ V.tab = "settings"; render(); openTo("status"); }
  // Sammlung im Hintergrund vorladen (0.8.14): der Wechsel in den Reiter wartet dann nicht auf den Server
  setTimeout(() => { if(!C) loadCollection(); }, 1500);
});
