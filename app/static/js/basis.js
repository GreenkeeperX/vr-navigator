"use strict";
/* VR-Navigator, Oberfläche ohne Build. Reiter: Jetzt, Wunschliste (VR, PC), Sammlung (mit VR), Einstellungen.
   Farben, Marken und Klappen folgen docs/oberflaeche.md.
   Alle fremden Texte (Titel, Notizen, Links) laufen durch esc() bzw. safeUrl(). */

const $ = id => document.getElementById(id);
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
const safeUrl = u => /^https?:\/\//i.test(String(u || "")) ? String(u) : "";
// Formate einmal anlegen (0.10.15): toLocaleString mit Optionen baut sie bei jedem Aufruf neu, bei 500 Zeilen spürbar
const FMT = {e0: new Intl.NumberFormat("de-DE", {maximumFractionDigits: 2}), e2: new Intl.NumberFormat("de-DE", {minimumFractionDigits: 2, maximumFractionDigits: 2}),
  day: new Intl.DateTimeFormat("de-DE", {day: "2-digit", month: "2-digit", year: "numeric"}),
  when: new Intl.DateTimeFormat("de-DE", {day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit"}),
  dm: new Intl.DateTimeFormat("de-DE", {day: "2-digit", month: "2-digit"}), num: new Intl.NumberFormat("de-DE"),
  time: new Intl.DateTimeFormat("de-DE", {hour: "2-digit", minute: "2-digit", second: "2-digit"})};
const eur = v => v == null ? "–" : (v % 1 ? FMT.e2 : FMT.e0).format(v) + " €";
const day = iso => iso ? FMT.day.format(new Date(iso)) : "";
// Erscheinen (0.8.8): libretro nennt oft nur Jahr und Monat („2004-11“)
const relDay = r => /^\d{4}-\d{2}$/.test(r || "") ? new Date(r + "-15").toLocaleDateString("de-DE", {month: "long", year: "numeric"}) : (r || "").length > 4 ? day(r) : "";
const mb = b => b >= 1e9 ? `${(b / 1e9).toLocaleString("de-DE", {maximumFractionDigits: 1})} GB` : b >= 1e6 ? `${Math.round(b / 1e6)} MB` : `${Math.max(1, Math.round(b / 1e3))} KB`;
const when = iso => iso ? FMT.when.format(new Date(iso)) : "";
// Ende eines Angebots als Tag: „bis 28.10.“
const until = d => d ? "bis " + FMT.dm.format(new Date(d + "T12:00:00")) : "";

let S = null;                                   // Zustand vom Server
// Die Bibliothek ist seit 0.6.0 der Reiter VR in der Sammlung
const TABS = [["now", "Jetzt"], ["wish", "Wunschliste"], ["find", "Sammlung"], ["settings", "Einstellungen"]];
const V = {tab: "wish", wsub: "pc", pcSort: "near", pcMp: [], q: "", sort: "name", prev: {}, folds: {}, sorts: {}};
// Ansicht je Browser (vn.view): Reiter, Klappzustände, Sortierung nach Spalte. Bis 0.2.1 gab es die
// Reiter Abrufe und Import, beide stehen jetzt unter Einstellungen; „lib“ führt in die Sammlung, Reiter VR.
let LIB_IN = false;
try{
  const v = JSON.parse(localStorage.getItem("vn.view") || "{}") || {};
  const t = v.tab || localStorage.getItem("vn.tab") || V.tab;
  LIB_IN = t === "lib";
  V.tab = t === "sync" || t === "import" ? "settings" : LIB_IN ? "find" : TABS.some(x => x[0] === t) ? t : V.tab;
  V.folds = v.folds && typeof v.folds === "object" ? v.folds : {};
  V.sorts = v.sorts && typeof v.sorts === "object" ? v.sorts : {};
  if(v.wsub === "pc" || v.wsub === "vr") V.wsub = v.wsub;
  if(typeof v.gview === "string") V.gview = v.gview;          // 0.11.16: Ansicht der Sammlung
  if(typeof v.nview === "string") V.nview = v.nview;          // 0.11.34: Ansicht von Jetzt und der Wunschliste, je Seite
  if(typeof v.wview === "string") V.wview = v.wview;
}catch(e){}
function saveView(){ try{ localStorage.setItem("vn.view", JSON.stringify({tab: V.tab, wsub: V.wsub, folds: V.folds, sorts: V.sorts, gview: V.gview || "list", nview: V.nview || "list", wview: V.wview || "list"})); }catch(e){} }

/* ---------------------------------------------------------------- Zeiten, Hinweise, Kopieren */
function ago(iso){
  if(!iso) return "noch nie";
  const min = Math.max(0, Math.round((Date.now() - new Date(iso)) / 60000));
  if(min < 2) return "gerade eben";
  if(min < 90) return `vor ${min} Min.`;
  if(min < 48 * 60) return `vor ${Math.round(min / 60)} Std.`;
  return `vor ${Math.round(min / 1440)} Tagen`;
}
const clock = d => d.toLocaleTimeString("de-DE", {hour: "2-digit", minute: "2-digit"});
function whenDay(d){   // „morgen “ oder „23.10. “ vor einer Uhrzeit, die nicht mehr heute ist
  const dd = x => new Date(x.getFullYear(), x.getMonth(), x.getDate()).getTime();
  const n = Math.round((dd(d) - dd(new Date())) / 86400000);
  return n <= 0 ? "" : n === 1 ? "morgen " : d.toLocaleDateString("de-DE", {day: "2-digit", month: "2-digit"}) + " ";
}
/* Kurzer Hinweis unten; mit undo ein Knopf „Rückgängig“ und mehr Zeit (statt einer Rückfrage vorher) */
function toast(msg, undo){
  document.querySelectorAll(".toast").forEach(t => t.remove());
  const t = document.createElement("div");
  t.className = "toast"; t.setAttribute("role", "status");
  t.append(msg);
  if(undo){
    const b = document.createElement("button");
    b.textContent = "Rückgängig";
    b.onclick = () => { t.remove(); undo(); };
    t.appendChild(b);
  }
  document.body.appendChild(t);
  setTimeout(() => t.remove(), undo ? 7000 : 2600);
}
/* Sofort kopieren, noch im Klick: execCommand arbeitet synchron, navigator.clipboard nur als Rückfall */
function copyNow(text){
  const t = document.createElement("textarea");
  t.value = text; t.style.cssText = "position:fixed;top:0;left:0;opacity:0";
  document.body.appendChild(t); t.focus(); t.select();
  let ok = false;
  try{ ok = document.execCommand("copy"); }catch(e){}
  t.remove();
  if(!ok) try{ navigator.clipboard.writeText(text); }catch(e){}
  toast("Kopiert");
}

// 0.11.58: Reißt die Verbindung ab (WLAN, VPN, Namensauflösung), liest die Oberfläche bis zu zweimal neu, statt gleich einen
// Fehler zu zeigen. Nur beim Lesen: ein POST könnte schon angekommen sein
const API_WAIT = [700, 2500];
async function apiText(path, opt, again){
  for(let i = 0; ; i++){
    try{ const r = await fetch(path, opt); return [r, await r.text()]; }
    catch(e){
      if(!again || i >= API_WAIT.length) throw new Error("Server nicht erreichbar, die Verbindung brach ab");
      await new Promise(done => setTimeout(done, API_WAIT[i]));
    }
  }
}
async function api(path, body){
  const opt = body === undefined ? {} : {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)};
  const [r, text] = await apiText(path, opt, body === undefined);
  let j = {};
  try{ j = JSON.parse(text); }catch(e){ /* keine JSON-Antwort: der Status unten sagt genug */ }
  if(!r.ok){
    // Gast-Modus (0.11.66): eine Meldung für alle Wege; wer den Fehler fängt, zeigt mit `gast` keine zweite (failed)
    if(j.gast) Zugang.abgelehnt(j.error);
    throw Object.assign(new Error(j.error || `Fehler ${r.status}`), {gast: j.gast});
  }
  return j;
}
const failed = (e, show = toast) => { if(!e.gast) show(e.message); };

/* ---------------------------------------------------------------- Ansicht hell/dunkel */
// Runder Knopf mit dem Zeichen der Wahl (halber Kreis System, Sonne, Mond), ein Klick öffnet das Menü
const ICO = d => `<svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round">${d}</svg>`;
const THEMES = [
  ["system", ICO(`<circle cx="8" cy="8" r="6"/><path d="M8 2a6 6 0 0 1 0 12z" fill="currentColor"/>`), "System", "wie dein Gerät"],
  ["light", ICO(`<circle cx="8" cy="8" r="3"/><path d="M8 1v1.5M8 13.5V15M1 8h1.5M13.5 8H15M3 3l1 1M12 12l1 1M3 13l1-1M12 4l1-1"/>`), "Hell", ""],
  ["dark", ICO(`<path d="M13.5 10A6 6 0 0 1 6 2.5a6 6 0 1 0 7.5 7.5z"/>`), "Dunkel", ""]];
function themeNow(){ const t = document.documentElement.dataset.theme; return t === "light" || t === "dark" ? t : "system"; }
/* Farbwahl in den Einstellungen eines Gasts: dieselben drei Knöpfe wie im Menü, der gewählte ist markiert */
const themeWahl = () => `<div class="seg" id="thmWahl">${THEMES.map(([k, ic, l]) => `<button type="button" aria-pressed="${k === themeNow()}" class="${k === themeNow() ? "on" : ""}" data-act="thmset" data-v="${k}">${ic} ${l}</button>`).join("")}</div>`;
const themeName = () => THEMES.find(x => x[0] === themeNow())[2];
function renderTheme(){
  const cur = THEMES.find(x => x[0] === themeNow()), b = $("thmBtn");
  b.innerHTML = cur[1];
  b.title = `Ansicht: ${cur[2]}${cur[3] ? ` (${cur[3]})` : ""}. Klick zum Ändern`;
  b.setAttribute("aria-label", b.title);
  $("thmMenu").innerHTML = THEMES.map(([k, ic, l, h]) =>
    `<button role="menuitemradio" aria-checked="${k === cur[0]}" class="${k === cur[0] ? "on" : ""}" data-act="thmset" data-v="${k}"><span class="ic">${ic}</span>${l}${h ? ` <span class="hint">${h}</span>` : ""}</button>`).join("");
}
function themeMenu(open){ $("thmMenu").hidden = !open; $("thmBtn").setAttribute("aria-expanded", open); }
function setTheme(k){
  if(k === "system") delete document.documentElement.dataset.theme; else document.documentElement.dataset.theme = k;
  try{ if(k === "system") localStorage.removeItem("vn.theme"); else localStorage.setItem("vn.theme", k); }catch(e){}
  renderTheme(); themeMenu(false);
  if($("thmWahl")){ $("thmWahl").outerHTML = themeWahl(); $("thmName").textContent = themeName(); }
}

/* ---------------------------------------------------------------- Klappen
   Offen als Vorgabe (mit shut zu); gemerkt wird nur die Abweichung davon, je Browser. Während
   einer Suche ist jede Gruppe offen, damit kein Treffer versteckt bleibt. */
const searching = () => !!V.q.trim() && V.tab !== "settings";      // die Suche gilt nicht in den Einstellungen
const isOpen = (k, shut) => searching() ? true : k in V.folds ? !V.folds[k] : !shut;
const foldAttr = (k, shut) => `data-kc="${esc(k)}"${shut ? ` data-shut="1"` : ""} ${isOpen(k, shut) ? "open" : ""}`;
function grp(k, title, n, body, shut){
  return `<details class="grp" ${foldAttr(k, shut)}><summary>${title}<span class="n">${esc(n)}</span></summary>${body}</details>`;
}
/* 0.11.78: „alle aufklappen“ und „alle zuklappen“ in Sammlung und Wunschliste als zwei Symbole vor den Ansichten (wie
   Herunterladen); in den Einstellungen bleibt der Text. Pfeile auseinander: aufklappen, zueinander: zuklappen */
const FOLD_SVG = d => `<svg viewBox="0 0 16 16" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${d}"/></svg>`;
const FOLD_OPEN = FOLD_SVG("M5 5.5 8 2.5l3 3M5 10.5l3 3 3-3M3 8h10"), FOLD_SHUT = FOLD_SVG("M5 2.5l3 3 3-3M5 13.5l3-3 3 3M3 8h10");
const foldIcons = (act, o = {}) => `<span class="seg gfold" role="group" aria-label="Alle auf- oder zuklappen"><button data-act="${act}" data-v="1" aria-label="alle aufklappen" title="${esc(o.tipOpen || "Alle aufklappen")}"${o.noOpen ? " disabled" : ""}>${FOLD_OPEN}</button><button data-act="${act}" data-v="" aria-label="alle zuklappen" title="Alle zuklappen"${o.noShut ? " disabled" : ""}>${FOLD_SHUT}</button></span>`;
/* 0.11.80: Die Symbole für Klappgruppen (data-act foldall) zeigen, was geht: „alle aufklappen“ grau, wenn schon alles
   offen ist, „alle zuklappen“ grau, wenn nichts offen ist. Nach jedem Zeichnen und jedem Auf- oder Zuklappen */
function foldSync(){
  const ds = [...document.querySelectorAll("main details[data-kc]")];
  document.querySelectorAll('main .gfold button[data-act="foldall"]').forEach(b => {
    b.disabled = !ds.length || (b.dataset.v ? ds.every(d => d.open) : !ds.some(d => d.open));
  });
  // 0.11.82: Titel in Jetzt und den Wunschlisten (Knöpfe mit aria-expanded) und die Gruppen im Reiter VR
  const st = [...document.querySelectorAll('main [data-act="pwopen"][aria-expanded], main [data-act="vwopen"][aria-expanded]')].map(x => x.getAttribute("aria-expanded") === "true")
    .concat([...document.querySelectorAll("main details.grp[data-kc]")].map(d => d.open));
  document.querySelectorAll('main .gfold button[data-act="wall"]').forEach(b => {
    b.disabled = !st.length || (b.dataset.v ? st.every(Boolean) : !st.some(Boolean));
  });
}
const foldAll = `<span class="foldall"><button class="link" data-act="foldall" data-v="1">alle aufklappen</button> · <button class="link" data-act="foldall" data-v="">alle zuklappen</button></span>`;

/* ---------------------------------------------------------------- Rahmen */
function renderNav(){
  const c = S.counts, sug = S.suggestions.length + (S.todo || []).length + (S.lists || []).length + (S.retro_near || []).length + (S.retro_de || []).length + (S.pcwish_ids || []).length + (S.own_check?.doubt || []).length + (S.f2vr_near || []).length + (S.steamcol || []).length + (S.playnite?.gone || []).length;
  const sy = S.sync || {};
  const set = Zugang.gast() ? "" : sy.running ? "läuft" : Object.values(sy.sources || {}).some(x => !x.ok) ? "Fehler" : sug ? `${sug} offen` : "";
  const cnt = {now: c.now || "", wish: c.wish + (S.pcwish?.rows || []).filter(r => !pcIsVr(r)).length || "", find: (S.imports.collection?.n || 0) + (c.owned || 0) || "", settings: set};
  $("nav").innerHTML = TABS.map(([k, l]) =>
    `<button data-act="tab" data-v="${k}" class="${V.tab === k ? "on" : ""}">${l}${cnt[k] !== "" ? `<span class="cnt">${esc(cnt[k])}</span>` : ""}</button>`).join("");
  renderHead();
  navFade();
}
/* Reiterleiste schmaler als ihre Reiter (Handy): rechts weich ausblenden, damit man sieht, dass es weitergeht */
function navFade(){
  const n = $("nav");
  if(n) n.classList.toggle("more", n.scrollLeft + n.clientWidth < n.scrollWidth - 2);
}
/* Kopfzeile: während eines Laufs Schritt und Fortschritt, sonst Stand und nächster Abgleich */
function renderHead(){
  const sy = S.sync || {}, se = S.settings || {}, hours = se.hours || 6, m = $("meta");
  if(sy.running){
    m.textContent = `${sy.step || "Abgleich"}${sy.total ? ` (${sy.done}/${sy.total})` : ""} …`;
    // 0.10.21: laufen mehrere Quellen gleichzeitig, nennt der Hinweis an der Zeile alle
    m.title = (sy.parts || []).length > 1 ? sy.parts.map(partText).join("\n") : "";
  } else {
    const last = sy.started ? new Date(sy.started) : null;
    const stale = last && Date.now() - last > 2 * hours * 3600000;
    const next = last && se.auto ? new Date(+last + hours * 3600000) : null;
    m.innerHTML = `<span class="${stale ? "stale" : ""}" title="${last ? esc(last.toLocaleString("de-DE")) : ""}">Stand ${ago(sy.started)}</span>` +
      (next ? ` · nächster Abgleich ${next < new Date() ? "in Kürze" : "ca. " + whenDay(next) + clock(next)}` : se.auto === false ? " · Zeitplan aus" : "") +
      ` · ${S.counts.all} Titel`;
  }
  renderVersion();
  $("syncBtn").disabled = !!sy.running;
}

const VERSION_SEEN = "vn.version";
function renderVersion(){
  const v = S.version;
  if(!v) return;
  const b = $("versionBtn");
  b.textContent = `v${v}`;
  b.setAttribute("aria-label", `Version ${v} – Was ist neu?`);
  b.hidden = false;
  let seen = v;
  try{
    seen = localStorage.getItem(VERSION_SEEN);
    if(seen === null){ localStorage.setItem(VERSION_SEEN, v); seen = v; }
  }catch(e){ seen = v; }
  const neu = seen !== v;
  b.classList.toggle("frisch", neu);
  $("versionNotice").textContent = `Neu in Version ${v}`;
  $("versionNote").hidden = !neu;
  // 0.11.6 wie im Pokédex: die Punkte dieser Version stehen gleich im Hinweis (nur bei Bedarf geladen)
  if(neu && VER_CUR?.[0] !== v && !VER_CUR_LOAD){
    VER_CUR_LOAD = true;
    api("/api/neuigkeiten?version=" + encodeURIComponent(v)).then(d => { VER_CUR = d[0] || [v, "", []]; }, () => { VER_CUR = [v, "", []]; })
      .finally(() => { VER_CUR_LOAD = false; renderVersion(); });
  }
  $("versionPoints").innerHTML = neu && VER_CUR?.[0] === v ? VER_CUR[2].map(x => `<li>${esc(x)}</li>`).join("") : "";
}
let VER_CUR = null, VER_CUR_LOAD = false;

// Ist Version a neuer als b? Zahlen je Stelle, nicht als Text („0.11.10“ nach „0.11.9“); ohne b nie
function verNewer(a, b){
  if(!b) return false;
  const x = String(a).split(".").map(Number), y = String(b).split(".").map(Number);
  for(let i = 0; i < Math.max(x.length, y.length); i++){
    if((x[i] || 0) !== (y[i] || 0)) return (x[i] || 0) > (y[i] || 0);
  }
  return false;
}
async function showVersions(){
  const d = $("versionDialog"), entries = $("versionEntries");
  entries.textContent = "Versionshinweise werden geladen …";
  d.showModal();
  // 0.11.8: Versionen nach der zuletzt mit „Verstanden“ quittierten sind „neu für dich“ (je Browser)
  let seen = null;
  try{ seen = localStorage.getItem(VERSION_SEEN); }catch(e){}
  try{
    const all = await api("/api/neuigkeiten");
    entries.innerHTML = all.map(([v, date, notes]) =>
      `<h3${verNewer(v, seen) ? ' class="neu"' : ""}>Version ${esc(v)} <span class="hint">${esc(date)}</span>${verNewer(v, seen) ? ' <span class="b neu-dich">neu für dich</span>' : ""}</h3>` +
      `<ul>${notes.map(note => `<li>${esc(note)}</li>`).join("")}</ul>`).join("");
  }catch(e){ entries.textContent = "Die Versionshinweise konnten nicht geladen werden."; }
}

$("versionBtn").addEventListener("click", showVersions);
// Klick neben den Dialog (auf den abgedunkelten Rand) schließt ihn
$("versionDialog").addEventListener("click", ev => { if(ev.target === $("versionDialog")) $("versionDialog").close(); });
$("versionDetails").addEventListener("click", showVersions);
$("versionSeen").addEventListener("click", () => {
  try{ localStorage.setItem(VERSION_SEEN, S.version); }catch(e){}
  $("versionNote").hidden = true;
  $("versionBtn").focus();
});

/* Hinweise über den Ansichten: kein Abgleich, ruhende Quelle, Selbstprüfung, Fehler */
const SRC_NAME = {qsdb: "QuestStoreDB", steam: "Steam", gg: "gg.deals", steamacc: "Steam-Konto", ggwish: "gg.deals-Wunschliste", sharenite: "Sharenite", reviews: "Steam-Rezensionen", details: "Steam-Details", rating: "Steam-Wertungen", players: "Steam-Spieler", vrdb: "VRDB", retro: "Retro-Fassungen", gametdb: "GameTDB", deku: "DekuDeals", wiki: "Wikidata", igdb: "IGDB", pcgw: "PCGamingWiki", flat2vr: "Flat2VR, UEVR und VRMods-List", nexus: "Nexus Mods", wheel: "Sim-Racing", eshop: "eShopKompass", gog: "GOG", itad: "IsThereAnyDeal", pcinfo: "PC-Wunschliste, Spielinfos", vrinfo: "VR-Titel, Spielinfos", bilder: "Bilder"};
function banners(){
  if(Zugang.gast()) return "";        // Hinweise zum Abgleich: nur für Geräte, die etwas daran ändern können
  const sy = S.sync || {}, out = [];
  const logLink = `<button class="link" data-act="showlog">Protokoll öffnen</button>`;
  if(sy.running) return "";
  if(!sy.started) return `<div class="banner">Noch kein Abgleich. Der erste Lauf holt die Preise deiner Wunschtitel und dauert einige Minuten.
    <button class="link" data-act="sync">Aktualisieren</button></div>`;
  const src = sy.sources || {};
  const resting = Object.entries(src).filter(([, x]) => x.until && new Date(x.until) > new Date());
  if(resting.length) out.push(`${resting.map(([k, x]) => `${SRC_NAME[k] || k} ruht nach einer Sperre bis ${esc(whenDay(new Date(x.until)) + clock(new Date(x.until)))}`).join(", ")}. Bis dahin gelten die zuletzt gelesenen Preise.`);
  if((sy.warnings || []).length) out.push(`Selbstprüfung nach dem letzten Abgleich: ${sy.warnings.map(esc).join(" · ")}.`);
  if(src.bilder?.full) out.push(`Bildspeicher voll (${esc(src.bilder.msg || "")}): ${num(src.bilder.left || 0)} Bilder werden vorerst weiter direkt von der Quelle geladen. Platz schaffen oder die Obergrenze unter <button class="link" data-act="golists" data-v="bt-disk">Einstellungen, Status</button> ändern.`);
  const failed = Object.entries(src).filter(([k, x]) => !x.ok && !x.until);
  if(failed.length) out.push(`Letzter Abgleich mit Fehlern: ${failed.map(([k, x]) => `${SRC_NAME[k] || k} (${esc(x.msg || "Fehler")})`).join(", ")}.`);
  return out.map(t => `<div class="banner">${t} ${logLink}</div>`).join("");
}

/* Neu zeichnen, ohne dass Bilder aufflackern (0.11.32): schon geladene Bilder (gleiche Quelle) wandern in die neue
   Fassung, statt neu angelegt, geladen und gezeichnet zu werden */
/* Titelbild von Steam (0.11.48): das Kopfbild der Spielseite (header.jpg) im Ordner der Spielszenen. Vorher war die erste
   Spielszene das Titelbild, oft Gameplay statt Titel. Lädt es nicht, tritt die nächste Szene an seine Stelle (imgBad) */
const stHead = u => { const m = /^(https:\/\/[^?#]*\/steam\/apps\/\d+\/)/.exec(String(u || "")); return m ? m[1] + "header.jpg" : ""; };
const withHead = sh => { const h = sh.length ? stHead(sh[0][0]) : ""; return h && !sh.some(x => x[0] === h) ? [[h, h, "titel"], ...sh] : sh; };
/* 0.11.48: Bilder erscheinen erst, wenn ihr Format feststeht (Klasse ld), statt erst beschnitten und dann ganz. Das
   Seitenverhältnis bleibt je Bild gemerkt (IMG_R): beim nächsten Zeichnen, etwa nach einem Reiterwechsel oder in der
   Hoverkarte, sitzt es sofort richtig (imgPrep direkt nach dem Einsetzen) */
const IMG_R = new Map();
function imgFit(im){
  if(!im.dataset.u || im.closest(".shotbox")) return;
  const r = im.naturalWidth ? im.naturalWidth / im.naturalHeight : IMG_R.get(im.dataset.u);
  if(!r) return;
  IMG_R.set(im.dataset.u, r);
  im.classList.add("ld");
  const p = im.parentElement, w = im.clientWidth, h = im.clientHeight;
  if(!p || !w || !h) return;
  const box = w / h, fits = Math.abs(r - box) / box < .08;     // passt (bis 8 % Abweichung): füllen wie bisher
  if(fits && !im.closest(".poster")) return;     // 0.11.63: im Plakat steht hinter dem Streifen immer das unscharfe Bild
  im.classList.toggle("cv", !fits);
  p.classList.add("cvp");
  p.style.setProperty("--cvbg", `url(${JSON.stringify(im.currentSrc || im.src)})`);
}
const imgPrep = root => { for(const im of root.querySelectorAll("img[data-u]")) if(IMG_R.has(im.dataset.u) || (im.complete && im.naturalWidth)) imgFit(im); };
function keepImgs(el, html){
  const old = new Map();
  for(const im of el.querySelectorAll("img[data-u]")){
    if(!im.complete || !im.naturalWidth) continue;
    const k = im.dataset.u;
    old.has(k) ? old.get(k).push(im) : old.set(k, [im]);
  }
  el.innerHTML = html;
  imgPrep(el);                                   // 0.11.48: bekannte Bilder gleich im richtigen Format
  if(!old.size) return;
  for(const im of el.querySelectorAll("img[data-u]")){
    const o = old.get(im.dataset.u)?.shift();
    if(!o) continue;
    o.className = im.className;
    o.alt = im.alt;
    im.replaceWith(o);
    imgFit(o);
  }
}
/* Zeichnet neu. Mit anchor (id einer Karte) bleibt diese Karte an ihrer Stelle im Fenster,
   damit die Seite beim Einlesen einer Datei oder einer Vorschau nicht springt. */
let GAST_AN = false;
function render(anchor){
  const a = anchor && $(anchor), top = a ? a.getBoundingClientRect().top : null;
  if(S.zugang){ Zugang.setze(S.zugang); GAST_AN = !!S.zugang.an; }        // steht nur in /api/state, nicht in der Antwort auf eine Änderung
  renderNav();
  saveView();
  const zg = $("zugang");         // schon geladen: beim Neuzeichnen behalten, mit Kurzcode und halb Getipptem
  keepImgs($("main"), V.tab === "now" ? banners() + nowView()
    : V.tab === "find" ? findView() : V.tab === "settings" ? settingsView() : banners() + wishView());
  if(zg) $("zugang")?.replaceWith(zg); else Zugang.kasten($("zugang"));
  findHash();
  showLog();
  moreOnScroll();
  fitAll();
  foldSync();
  const b = anchor && $(anchor);
  if(b && top !== null) scrollBy(0, b.getBoundingClientRect().top - top);
  const q = $("q");
  if(q && document.activeElement !== q && V.focusQ){ q.focus(); q.setSelectionRange(q.value.length, q.value.length); }
}

/* Kopfzeile über einem aufgeklappten Spiel in Kacheln und Plakat (0.11.49): Ein Klick klappt das Spiel zu, statt zu
   sortieren. Sortiert ordnete sich die ganze Ansicht neu, und das offene Spiel stand irgendwo anders */
const gtlHead = h => h.replace('class="gr nph', 'class="gr nph gtl-h').replace(/data-act="tsort"/g, 'data-act="tshut"')
  .replace(/Klick sortiert"/g, 'Klick klappt zu; sortieren in Liste und Vorschau"');
