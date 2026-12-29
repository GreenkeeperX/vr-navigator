"use strict";

/* ---------------------------------------------------------------- Abrufe */
const SOURCES = [["steamacc", "Steam-Konto (Besitz, Wunschliste)"], ["ggwish", "gg.deals-Wunschliste"], ["sharenite", "Sharenite (Playnite)"],
  ["qsdb", "QuestStoreDB (Meta-Preise)"], ["steam", "Steam-Store"], ["gg", "gg.deals"], ["reviews", "Steam-Rezensionen (Sammlung)"], ["details", "Steam-Details (Sammlung)"], ["rating", "Steam-Wertungen (Wunschliste, Sammlung VR)"],
  ["players", "Steam-Spieler und Updates"], ["active", "Aktive Spieler PC (Wunschliste, Sammlung)"], ["vrdb", "VRDB (Crossbuy, Version, Meta-Wertung)"], ["retro", "Retro-Fassungen (No-Intro, Redump, Retool)"], ["gametdb", "GameTDB (GameCube, Wii, DS, 3DS, PS3)"], ["deku", "DekuDeals (Spielinfos PC und Konsolen)"], ["wiki", "Wikidata und Wikipedia (deutsche Beschreibung der Retro-Spiele)"], ["igdb", "IGDB (Spielinfos der Sammlung)"], ["pcinfo", "PC-Wunschliste, Spielinfos (Steam, IGDB)"], ["vrinfo", "VR-Titel, Spielinfos (Steam, IGDB)"], ["itad", "IsThereAnyDeal (Läden einzeln, PC-Wunschliste)"], ["mitspieler", "Preise für Mitspieler (Mehrspielerspiele der Sammlung)"], ["pcgw", "PCGamingWiki (VR per Mod)"], ["flat2vr", "Flat2VR Index, UEVR Hub und VRMods-List (VR-Ports, UEVR-Profile, VR-Mods)"], ["nexus", "Nexus Mods (Mods je PC-Spiel)"], ["wheel", "Sim-Racing (Steam-Schlagwörter, Listen von SimHub und Simucube)"], ["eshop", "eShopKompass (Switch-Sammlung)"], ["gog", "GOG (Spielszenen der GOG-Spiele)"], ["sgdb", "SteamGridDB (Titelbilder für Spiele ohne Bild)"], ["bilder", "Bilder (lokal speichern)"]];
const ACCOUNT_SET = {igdb: se => se.igdb_set, steamacc: se => se.steam_id, ggwish: se => se.gg_wish_set, sharenite: se => se.sharenite};
/* Eine Tabellenzeile je Quelle (0.6.2, kompakt wie im eShopKompass): Name, Zustand farbig, wann, Abrufe und Meldung */
function srcRow(k, l, x){
  const td = (a, b, c) => `<tr><td>${l}</td><td>${a}</td><td class="hint">${b}</td><td class="hint">${c}</td></tr>`;
  if(!x) return td(`<span class="hint">${k === "gg" && !S.settings?.gg_key_set ? "ohne Schlüssel aus" : "noch nicht gelaufen"}</span>`, "", "");
  if(x.manual) return td(`<span class="warnc" title="gg.deals zeigt dem Server eine Prüfseite; dein Browser kommt durch">per Lesezeichen</span>`, S.imports.ggwish ? when(S.imports.ggwish.at) : "noch nie gelesen", "");
  const rest = x.until && new Date(x.until) > new Date();
  const st = x.ok ? `<span class="ok">ok</span>` : rest ? `<span class="warnc">ruht bis ${esc(whenDay(new Date(x.until)) + clock(new Date(x.until)))}</span>` : `<span class="err">Problem</span>`;
  // 0.11.50: letzter Versuch und zuletzt erfolgreich getrennt; bei einem Problem sieht man, seit wann Daten fehlen
  const okAt = x.ok_at ? when(x.ok_at) : "unbekannt";
  const wann = x.ok ? `<span title="Letzter Versuch, zuletzt erfolgreich ${okAt}">${when(x.at)}</span>`
    : `${when(x.at)}<br>zuletzt erfolgreich ${okAt}`;
  return td(st, wann, `${x.requests ?? 0} Abrufe${x.errors ? `, ${x.errors} Fehler` : ""}${!x.ok && x.msg ? ` · ${esc(x.msg)}` : ""}`) + (k === "bilder" ? bildStand(x) : "");
}
/* Wie weit die Bilder lokal liegen (0.11.63): gespeichert von gesamt, Rest, geschätzte Läufe, dazu je Art; eigene Zeile
   über die ganze Breite, sonst wird sie am Handy eine schmale Spalte */
function bildStand(x){
  if(!x.teile) return "";
  const all = x.teile.reduce((a, t) => a + t[0], 0), left = x.teile.reduce((a, t) => a + t[1], 0);
  if(!all) return "";
  const names = ["erstes Bild je Spiel", "weitere kleine", "große"];
  return `<tr class="srcx"><td colspan="4" class="hint">${left ? `${num(all - left)} von ${num(all)} Bildern lokal, ${num(left)} offen${x.full ? "" : x.runs > 1 ? `, noch etwa ${num(x.runs)} Läufe` : ", noch ein Lauf"}` : `alle ${num(all)} Bilder lokal`}`
    + (left ? `<br>${x.teile.map(([n, o], i) => n ? `${names[i]}: ${o ? `${num(n - o)} von ${num(n)}` : "fertig"}` : "").filter(Boolean).join(" · ")}` : "") + "</td></tr>";
}
/* Statuskarte „Status“ (0.11.2 als „Betrieb“, ab 0.11.69 oben und wie im Pokédex und im eShopKompass): zugeklappt der
   Gesamtstatus mit Gründen und der Speicherplatz, aufgeklappt Version, Abgleich, Sicherung, Wiederherstellungstest,
   Arbeitsspeicher, Platz und Leistungstest. Quellen, ruhende Server und Läufe stehen beim Abgleich (runsSubs). Lädt beim
   Öffnen der Einstellungen (höchstens jede Minute neu), während des Leistungstests alle drei Sekunden */
let BT = null;
async function loadBetrieb(force){
  if(BT || (!force && V.betrieb && Date.now() - V.betriebAt < 60000)) return;
  BT = api("/api/betrieb").then(b => { V.betrieb = b; V.betriebAt = Date.now(); }, e => { V.betrieb = V.betrieb || {error: e.message}; V.betriebAt = Date.now(); });
  await BT;
  BT = null;
  if(V.tab === "settings" && !document.querySelector("dialog[open]")) render();
  if(V.betrieb?.leistung?.running || V.betrieb?.launchbox?.running) setTimeout(() => loadBetrieb(true), 3000);
  lboxFertig();
}
// Zustand als farbige Marke hinter einer Überschrift, in allen drei Tools gleich (0.11.75): ok, warn, bad, still
const marke = (art, text) => `<span class="badge ${art}">${text}</span>`;
const sek = v => v == null ? "" : `${v.toLocaleString("de-DE", {maximumFractionDigits: v < 1 ? 2 : 1})} s`;
const untilT = iso => esc(whenDay(new Date(iso)) + clock(new Date(iso)));
function statusCard(next){
  loadBetrieb();
  const b = V.betrieb;
  if(!b || b.error) return card("status", "Status", b ? `<b class="err">nicht geladen</b>` : "lädt …", b ? `<p class="hint">Zustand nicht geladen: ${esc(b.error)}</p>` : "", true);
  const pl = (n, one, more) => n === 1 ? one : `${n} ${more}`;
  const level = b.level === "problem" ? `${marke("bad", pl(b.problems.length, "1 Problem", "Probleme"))}${b.hints.length ? marke("warn", pl(b.hints.length, "1 Hinweis", "Hinweise")) : ""} ${esc(b.problems.concat(b.hints).join(", "))} · `
    : b.level === "hinweis" ? `${marke("warn", pl(b.hints.length, "1 Hinweis", "Hinweise"))} ${esc(b.hints.join(", "))} · ` : marke("ok", "alles in Ordnung");
  const tr = (l, v, tip) => `<tr><td>${l}</td><td${tip ? ` title="${esc(tip)}"` : ""}>${v}</td></tr>`;
  const pd = b.pl_doubt || {n: 0, names: []}, bk = b.backup || {}, last = bk.last || {}, chk = bk.check || {}, m = b.memory || {}, d = b.disk || {};
  const facts = `<table class="mini-t kv"><tbody>
    ${tr("Version", esc(b.version))}
    ${tr("Letzter Abgleich", S.sync?.started ? `${when(S.sync.started)}${S.sync.running ? ", läuft gerade" : S.sync.ok === false ? ` <span class="err">mit Fehlern</span>` : ""}` : `<span class="hint">noch keiner</span>`)}
    ${tr("Nächster Abgleich", next || `<span class="hint">Zeitplan aus</span>`)}
    ${tr("Letzte Sicherung", last.at ? `${when(last.at)} <span class="hint">(${esc(last.why || "")}, ${mb(last.bytes || 0)}; ${num(bk.n)} im Datenordner)</span>` : `<span class="hint">noch keine</span>`, "Täglich eine im Ordner sicherungen/ des Datenordners, dazu vor jedem Einspielen; die letzten 14 bleiben")}
    ${tr("Wiederherstellungstest", chk.at ? `${chk.ok ? `<span class="ok">ok</span>` : `<span class="err">fehlgeschlagen</span>`} ${when(chk.at)}${chk.ok ? "" : ` <span class="hint">${esc(chk.error || "")}</span>`}` : `<span class="hint">noch keiner</span>`, "Einmal im Monat: die jüngste Sicherung in einem temporären Ordner auspacken, lesen und durchrechnen; deine Dateien bleiben unberührt")}
    ${pd.n ? tr("Widerspruch Spielerzahl", `<span class="gxc">${num(pd.n)} ${pd.n === 1 ? "Spiel" : "Spiele"}</span> <span class="hint">(als „2+“ angezeigt)</span>`, `Eine Quelle nennt Mehrspieler, eine andere höchstens 1 Spieler. Das Tool zeigt dann „2+“ in Violett, der Tooltip nennt beide Angaben.\n${pd.names.join("\n")}${pd.n > pd.names.length ? `\n… und ${num(pd.n - pd.names.length)} weitere` : ""}`) : ""}
    ${tr("Arbeitsspeicher", m.rss_mb != null ? `${num(Math.round(m.rss_mb))} MB <span class="hint">(höchstens ${num(Math.round(m.peak_mb))} MB seit dem Start)</span>` : "", "Arbeitsspeicher des Servers")}
  </tbody></table>`;
  const bl = b.bilder, disk = `${speicherTree()}${bl ? `<p class="bgr-p">Bilder höchstens <span class="bgr"><input type="number" min="1" max="100000" step="1" value="${bl.grenze_gb || ""}" placeholder="—" data-bgr="1" aria-label="Eigene Obergrenze für Bilder in GB, leer für keine"> GB</span>
      <span class="hint">(leer: keine Obergrenze, es bleiben immer ${num(Math.round(bl.reserve_mb / 1024))} GB frei; je Spiel höchstens 6 Bilder: Titelbild und 5 Szenen)</span> <span class="err" id="bgr-err"></span></p>` : ""}`;
  const L = b.leistung || {}, busy = L.running || b.sync_running || S.sync?.running;
  const lres = (L.results || []).length ? `<div class="scroll"><table class="mini-t"><thead><tr><th>Zeit</th><th>Version</th><th>Spiele</th><th title="„DE fehlt“ ignorieren, mit Antwort">Entscheidung</th><th title="Sammlung danach">danach Sammlung</th><th title="/api/collection, Server rechnet alles">Sammlung kalt</th><th title="/api/state, Server rechnet alles">Zustand kalt</th><th title="Höchster Speicher des Testprozesses">Speicher</th><th>Dauer</th></tr></thead><tbody>${L.results.map(r => r.ok
      ? `<tr><td>${when(r.at)}</td><td>${esc(r.version)}</td><td>${num(r.n)}</td><td>${sek(r.decision_write_s)}</td><td>${sek(r.decision_then_collection_s)}</td><td>${sek(r.api_collection_cold_s)}</td><td>${sek(r.api_state_cold_s)}</td><td>${r.rss_peak_mb != null ? num(Math.round(r.rss_peak_mb)) + " MB" : ""}</td><td>${sek(r.wall_s)}</td></tr>`
      : `<tr><td>${when(r.at)}</td><td>${esc(r.version)}</td><td>${num(r.n)}</td><td colspan="6"><span class="err">fehlgeschlagen</span> <span class="hint">${esc(r.error || "")}</span></td></tr>`).join("")}</tbody></table></div>` : "";
  const ltest = `<p class="hint">Misst mit einer erfundenen Sammlung so groß wie deine (${num(L.n)} Spiele), wie schnell der Server rechnet: eine Entscheidung, die Sammlung und der Zustand. Er läuft in einem eigenen Prozess mit einem temporären Ordner, fragt kein Netz an und lässt deine Daten unberührt; nie während eines Abgleichs. Dauert je nach Rechner eine halbe bis einige Minuten.</p>
    <div class="bar slim"><button data-act="leistung" ${busy ? "disabled" : ""} title="${L.running ? "Der Test läuft" : b.sync_running || S.sync?.running ? "Während eines Abgleichs nicht" : "Test jetzt starten"}">${L.running ? "Misst …" : "Leistung messen"}</button></div>${lres}`;
  const room = `${mb(b.data_bytes || 0)} belegt${d.free_mb != null ? `, ${mb(d.free_mb * 1048576)} frei` : ""}`;
  return card("status", "Status", `${level} <span class="nb">${room}</span>`, `${facts}
    ${sub("bt-disk", "Speicherplatz", `${mb(b.data_bytes || 0)} belegt${d.free_mb != null ? `, ${mb(d.free_mb * 1048576)} frei von ${mb(d.total_mb * 1048576)}` : ""}${bilderVoll() ? ` · <b class="warnc">Bildspeicher voll</b>` : ""}`, disk, true, "bt-disk")}
    ${sub("bt-test", "Leistungstest", L.running ? "läuft" : (L.results || []).length ? `zuletzt ${when(L.results[0].at)}` : "noch keiner", ltest, !L.running)}`, true);
}
/* Quellen im Vergleich (0.11.90, bis 0.11.98 im Status): beim Abgleich direkt unter dem Zustand der Quellen */
function quellenSub(){
  const b = V.betrieb;
  if(!b || b.error) return "";
  // wie oft eine Quelle von den anderen abweicht; auffällige violett, Beispiele im Tooltip
  const qv = b.quellen || [], qn = qv.reduce((n, a) => n + a.rows.filter(r => r.auf).length, 0);
  const qcmp = `<p class="hint">Zählt je Angabe, wie oft eine Quelle von den anderen abweicht. Eine Abweichung ist noch kein Fehler. Am meisten sagt „allein dagegen“: Mindestens zwei andere Quellen sind sich einig, nur diese nicht. Violett ab 15 % bei mindestens 30 Spielen. Nur zum Nachsehen, es ändert nichts. Playnite übernimmt Angaben oft selbst von anderen Quellen; beim Jahr zählt erst mehr als ein Jahr Unterschied.</p>
    ${qv.map(a => `<div class="scroll"><table class="mini-t"><thead><tr><th>${esc(a.label)}</th><th title="Spiele, bei denen mindestens eine andere Quelle die Angabe auch nennt">verglichen</th><th title="Anders als mindestens eine andere Quelle">weicht ab</th><th title="Mindestens zwei andere Quellen sind sich einig, nur diese nicht">allein dagegen</th></tr></thead><tbody>${a.rows.map(r => `<tr><td>${esc(r.src)}</td><td>${num(r.n)}</td><td>${num(r.ab)}</td><td${r.names.length ? ` title="${esc(r.names.join("\n") + (r.allein > r.names.length ? `\n… und ${num(r.allein - r.names.length)} weitere` : ""))}"` : ""}>${r.basis ? `<span class="${r.auf ? "gxc" : ""}">${num(r.allein)} von ${num(r.basis)} (${r.pct} %)</span>` : `<span class="hint">zu wenige Quellen</span>`}</td></tr>`).join("")}</tbody></table></div>`).join("") || `<p class="hint">Noch nichts zu vergleichen.</p>`}${(b.ohne_zahl || []).length ? `<p class="hint">Mehrspieler-Spiele, zu denen eine Spielerzahl fehlt (ohne die Switch-Spiele aus dem eShopKompass).</p>
    <div class="scroll"><table class="mini-t"><thead><tr><th>Spielerzahl fehlt</th><th title="Spiele, bei denen mindestens eine Quelle Mehrspieler nennt">Mehrspieler</th><th title="Keine Quelle nennt eine Zahl, die für den Mehrspieler gilt">ohne Zahl</th><th title="Die Recherche fand keine belegte Zahl; das Spiel kommt später wieder">davon recherchiert, unklar</th><th title="Mit Online-Modus, dessen Höchstzahl keine Quelle nennt; auch wenn es eine Zahl für ein Gerät gibt">online ohne Zahl</th></tr></thead><tbody>${b.ohne_zahl.map(o => `<tr><td>${esc(o.k)}</td><td>${num(o.mp)}</td><td><b>${num(o.ohne)}</b> <span class="hint">(${Math.round(100 * o.ohne / o.mp)} %)</span></td><td>${num(o.unklar)}</td><td>${num(o.online)}</td></tr>`).join("")}</tbody></table></div>` : ""}${b.luecken?.groups.length ? `<p class="hint">Spiele, bei denen eine Angabe ganz fehlt, weil keine Quelle sie nennt (ebenso ohne diese Switch-Spiele).</p>
    <div class="scroll"><table class="mini-t"><thead><tr><th>Angabe fehlt</th>${b.luecken.groups.map(([k, n]) => `<th title="${num(n)} Spiele">${esc(k)}</th>`).join("")}</tr></thead><tbody>${b.luecken.rows.map(([l, v]) => `<tr><td>${esc(l)}</td>${v.map((x, i) => `<td>${num(x)} <span class="hint">(${Math.round(100 * x / b.luecken.groups[i][1])} %)</span></td>`).join("")}</tr>`).join("")}</tbody></table></div>` : ""}${(b.funde || []).length ? `<p class="hint">Websites, auf denen die Recherche fehlende Spielerzahlen fand. Was oft vorkommt und noch nicht im Tool ist, lohnt vielleicht als neue Quelle.</p>
    <div class="scroll"><table class="mini-t"><thead><tr><th>Website</th><th>Spiele</th><th>im Tool</th><th>Einschätzung der Recherche</th></tr></thead><tbody>${b.funde.map(f => `<tr><td>${esc(f.host)}</td><td>${num(f.n)}</td><td>${f.tool ? "ja" : "nein"}</td><td>${esc([f.schnittstelle && `Schnittstelle: ${f.schnittstelle}`, f.abruf && `Abruf: ${f.abruf}`, f.grund].filter(Boolean).join(" · "))}</td></tr>`).join("")}</tbody></table></div>` : ""}`;
  return sub("bt-quellen", "Quellen im Vergleich", qn ? `<span class="gxc">${num(qn)} auffällig</span>` : qv.length ? "nichts auffällig" : "", qcmp, true);
}
const bilderVoll = () => !!S.sync?.sources?.bilder?.full;
/* Was die Statuskarte über Läufe und Sperren weiß, steht seit 0.11.69 beim Abgleich, neben den Quellen */
function runsSubs(){
  const b = V.betrieb;
  if(!b || b.error) return "";
  // 0.11.75: als Tabellen wie „Quellen“; was noch ruht, steht oben und trägt die Marke
  const tab = (kopf, zeilen) => `<div class="scroll"><table class="mini-t"><thead><tr>${kopf.map(k => `<th>${k}</th>`).join("")}</tr></thead><tbody>${zeilen.join("")}</tbody></table></div>`;
  const ruht = b.resting.map(r => `<tr><td><b>${esc(r.host)}</b></td><td>${esc(r.source || "")}</td><td>${esc(r.why || "")}</td><td>${marke("warn", `ruht bis ${untilT(r.until)}`)}</td></tr>`);
  const jetzt = new Set(b.resting.map(r => r.host));
  const frueher = b.blocks.map(r => { const n = jetzt.delete(r.host); return `<tr><td>${esc(r.host)}</td><td>${esc(r.source || "")}</td><td>${esc(r.why || "")}</td><td class="hint">gesperrt ${when(r.at)}${n ? "" : ", fragt wieder"}</td></tr>`; });
  const rest = ruht.length || frueher.length ? tab(["Server", "Quelle", "Grund", "Stand"], [...ruht, ...frueher]) : `<p class="hint">Bisher hat kein Server gesperrt.</p>`;
  const lauf = r => r.interrupted ? `<span class="warnc">unterbrochen</span>` : r.ok ? `<span class="ok">ok</span>` : `<span class="err">${r.error ? "abgebrochen" : "mit Problemen"}</span>`;
  const was = r => [r.error && !r.interrupted ? esc(r.error) : "", ...(r.bad || []).map(x => `${esc(x.src)}${x.msg ? `: ${esc(x.msg)}` : ""}${x.errors ? ` (${x.errors} Fehler)` : ""}`)].filter(Boolean).join(" · ");
  const runs = b.runs.length ? tab(["Beginn", "Ergebnis", "Was war"], b.runs.map(r => `<tr><td>${when(r.started)}</td><td>${lauf(r)}</td><td class="hint">${was(r)}</td></tr>`)) : `<p class="hint">Noch kein Lauf.</p>`;
  const badRuns = b.runs.filter(r => !r.ok).length;
  return sub("bt-rest", "Ruhende Server und Sperren", b.resting.length ? marke("warn", b.resting.length === 1 ? "1 ruht" : `${b.resting.length} ruhen`) : `keiner ruht${b.blocks.length ? ` · letzte Sperre ${when(b.blocks[0].at)}` : ""}`, rest, !b.resting.length)
    + sub("bt-runs", "Letzte Läufe", b.runs.length ? badRuns ? `${badRuns} von ${b.runs.length} mit Problemen` : `alle ${b.runs.length} ok` : "noch keiner", runs, true);
}
/* Speicherplatz des Datenordners (0.11.47, wie im Pokédex): Teile nach Größe mit Balken, jede Stufe klappbar; Bilder nach
   Quelle und Art. Lädt erst, wenn „Speicherplatz“ offen ist (/api/speicher, der Server zählt höchstens alle fünf Minuten) */
let SPL = null;
async function loadSpeicher(force){
  if(SPL || (!force && V.speicher && Date.now() - V.speicherAt < 300000)) return;
  SPL = api("/api/speicher" + (force ? "?neu=1" : "")).then(d => { V.speicher = d; V.speicherAt = Date.now(); }, e => { V.speicher = {error: e.message}; V.speicherAt = Date.now(); });
  await SPL;
  SPL = null;
  if(V.tab === "settings" && !document.querySelector("dialog[open]")) render();
}
function speicherTree(){
  if(isOpen("bt-disk", true)) loadSpeicher();
  const d = V.speicher;
  if(!d) return `<p class="hint">Lädt …</p>`;
  if(d.error) return `<p class="hint">Nicht lesbar (${esc(d.error)}).</p>`;
  const row = (t, lv, path) => {
    const pct = d.gesamt ? t.bytes / d.gesamt * 100 : 0, kids = (t.teile || []).filter(x => x.bytes > 0), k = `sp:${path}`;
    const head = `<span class="dk-n">${esc(t.titel)}</span><span class="dk-b"><i style="width:${Math.max(.5, pct).toFixed(1)}%"></i></span><span class="dk-v">${mb(t.bytes)}</span><span class="hint dk-c">${t.dateien > 1 ? num(t.dateien) + " Dateien" : ""}</span>`;
    return kids.length ? `<details class="dk dk${lv}" ${foldAttr(k, true)}><summary>${head}</summary>${kids.map(x => row(x, lv + 1, `${path}/${x.titel}`)).join("")}</details>` : `<div class="dk dk${lv}">${head}</div>`;
  };
  return `<p>Zusammen <b>${mb(d.gesamt)}</b>${d.frei != null ? `, auf dem Laufwerk frei: <b>${mb(d.frei)}</b> von ${mb(d.platte)}` : ""}.
      <button class="link" data-act="spneu" title="Neu zählen (sonst gilt die Zählung fünf Minuten)">neu zählen</button></p>
    <div class="dkt">${d.teile.filter(t => t.bytes > 0).map(t => row(t, 0, t.titel)).join("")}</div>`;
}
/* ---------------------------------------------------------------- Einstellungen
   Aufbau in allen drei Tools gleich (0.11.69): Status, Zu erledigen (nur wenn etwas offen ist), Eigenes des Tools (hier
   Einlesen), Abgleich, Sicherung, Benachrichtigungen (0.11.94), Gast-Modus. Karten und ihre Teile sind klappbar; jede Klappzeile nennt zugeklappt das
   Nötigste. Die Listen unter „Zu erledigen“ sind zu, bis man eine öffnet. */
/* Karte der Einstellungen (0.11.69, in allen drei Tools gleich): ganz einklappbar, die Kopfzeile sagt auch zugeklappt das
   Wichtigste; ob sie offen ist, merkt sich der Browser */
function card(id, title, info, body, shut){
  return `<details class="card fold" id="${id}" ${foldAttr("c-" + id, shut)}><summary><h2>${title}${info ? ` <span class="n">${info}</span>` : ""}</h2></summary>${body}</details>`;
}
/* Zu einem Abschnitt gehen: er und alles darum klappt auf */
function openTo(id){
  const c = $(id);
  for(let d = c; d; d = d.parentElement?.closest("details")) if(d.matches("details")){ d.open = true; keepFold(d); }      // gleich merken: das nächste Zeichnen kann vor „toggle“ kommen
  saveView();
  c?.scrollIntoView({block: "start"});
}
function sub(k, title, info, body, shut, id){
  return `<details class="sub" ${foldAttr(k, shut)}${id ? ` id="${id}"` : ""}><summary><b>${title}</b>${info ? ` <span class="n">${info}</span>` : ""}</summary>${body}</details>`;
}
/* „Zu erledigen“ herunterladen und als Auftrag (0.10.24): je Liste eine CSV-Datei mit dem, was dort steht; wo eine
   Recherche helfen kann, dazu ein Auftrag wie bei den Meinungen (Text aus aufgaben.py, Antwort unter Einlesen) */
const TODO_TASK = {steamtodo: "steam", metatodo: "meta", pcids: "pcid", sug: "sug", retronear: "near", retroown: "own", wheel: "wheel", vrmod: "vrmod", uevr: "uevr", steamcol: "steamcol", f2vrnear: "f2vr", pcver: "pcver", plcheck: "players"};
function todoReg(id, title, head, rows){ (V.todoCsv = V.todoCsv || {})[id] = {title, head, rows}; }
function todoTools(id){
  const t = TODO_TASK[id], task = t && S.todo_tasks?.[t], reg = V.todoCsv?.[id];
  const n = id === "vrmod" ? S.research?.vrmod_n || 0 : reg?.rows.length || 0, per = S.todo_batches?.[t] || S.todo_batch || 50;
  // 0.11.64: der Auftrag der Meinungen in derselben Zeile wie „herunterladen“ (stand als eigene Zeile darunter)
  const max = S.opinion_batch || 25, nOp = reg?.rows.length || 0;
  const op = id === "optodo" ? ` <button data-act="opcopy" title="Die zuletzt gewünschten zuerst; nach dem Einlesen der Antwort kommen die nächsten">Auftrag kopieren${nOp > max ? ` (${max} von ${nOp})` : ""}</button>` : "";
  return `<div class="bar slim">${reg ? `<button data-act="tododl" data-v="${id}" title="Diese Liste als CSV-Datei, etwa für Excel oder LibreOffice">herunterladen</button>` : ""}${task ? ` <button data-act="todotask" data-v="${t}" title="Auftrag für eine Claude-Routine oder einen Chat; die Antwort liest du unter Einlesen, „Datei oder Text“ ein und siehst erst eine Vorschau">Auftrag kopieren${n > per ? ` (${per} von ${num(n)})` : ""}</button>` : ""}${op}</div>`;
}
// Werkzeuge hinter den ersten Absatz der Liste
const withTools = (id, html) => { const i = html.indexOf("</p>"); return i < 0 ? todoTools(id) + html : html.slice(0, i + 4) + todoTools(id) + html.slice(i + 4); };
function csvFile(name, head, rows){
  const cell = v => { v = String(v ?? ""); return /[";\n]/.test(v) ? `"${v.replace(/"/g, '""')}"` : v; };
  const lines = [head, ...rows].map(r => r.map(cell).join(";"));
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob(["\ufeff" + lines.join("\r\n")], {type: "text/csv;charset=utf-8"}));
  a.download = name; document.body.appendChild(a); a.click(); a.remove();
}
function todoDownload(id){
  const all = id === "all", R = V.todoCsv || {};
  const ids = all ? Object.keys(R).filter(k => R[k].rows.length) : [id];
  if(!ids.length) return;
  if(all){
    // Eine Datei für alles: Liste, Name und die übrigen Angaben in einer Spalte
    const rows = ids.flatMap(k => R[k].rows.map(r => [R[k].title, r[0], R[k].head.slice(1).map((h, i) => r[i + 1] ? `${h}: ${r[i + 1]}` : "").filter(Boolean).join(" · ")]));
    csvFile("zu-erledigen.csv", ["Liste", "Name", "Angaben"], rows);
    toast(`${num(rows.length)} Einträge als zu-erledigen.csv`);
    return;
  }
  const r = R[id], name = "zu-erledigen-" + r.title.toLowerCase().replace(/ä/g, "ae").replace(/ö/g, "oe").replace(/ü/g, "ue").replace(/ß/g, "ss").replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "") + ".csv";
  csvFile(name, r.head, r.rows);
  toast(`${num(r.rows.length)} Einträge als ${name}`);
}
const originPlain = r => (r?.origin || []).map(o => `${o.label}${o.detail ? ", " + o.detail : ""}${o.at ? " (" + day(o.at) + ")" : ""}${o.guess ? " (vermutet)" : ""}`).join(" · ");
// Letzte Zeile des Protokolls ohne Uhrzeit, etwa „fertig, 58 Titel aktualisiert“
const lastLine = sy => { const l = sy.log || []; return {end: (l[l.length - 1] || "").replace(/^\d\d:\d\d:\d\d /, "")}; };
/* Einstellungen für Gäste (0.11.66): eine eigene kleine Seite. Was hier fehlt, schickt der Server ihnen gar nicht */
function guestSettings(){
  const src = S.sync?.sources || {};
  const rows = SOURCES.filter(([k]) => src[k]?.ok_at).map(([k]) => `<tr><td>${esc(SRC_NAME[k] || k)}</td><td class="hint">${when(src[k].ok_at)}</td></tr>`).join("");
  const last = Object.values(src).map(x => x.ok_at || "").sort().pop();
  return card("ansicht", "Ansicht", `<span id="thmName">${themeName()}</span>`, `${themeWahl()}
      <p class="hint">Farben, Filter, Sortierung und Ansicht der Listen merkt sich nur dieser Browser.</p>`)
    + card("gast", "Gerät freischalten", "nur mit Code", `<div id="zugang"></div>`, true)
    + card("stand", "Version und Quellen", `${esc(S.version)}${last ? ` · zuletzt gelesen ${when(last)}` : ""}`, `<p>VR-Navigator ${esc(S.version)} <button type="button" class="link" data-act="versions">Was ist neu?</button></p>
      ${rows ? `<p class="hint">Wann das Tool jede Quelle zuletzt gelesen hat:</p><div class="scroll"><table class="mini-t"><tbody>${rows}</tbody></table></div>` : `<p class="hint">Noch kein Abgleich gelaufen.</p>`}`, true);
}
function settingsView(){
  if(Zugang.gast()) return guestSettings();
  const sy = S.sync || {}, se = S.settings || {}, src = sy.sources || {}, sug = S.suggestions.length;
  const hours = se.hours || 6, last = sy.started ? new Date(sy.started) : null;
  const next = last && se.auto ? new Date(+last + hours * 3600000) : null;
  const shown = SOURCES.filter(([k]) => !ACCOUNT_SET[k] || ACCOUNT_SET[k](se));
  // „per Lesezeichen“ (gg.deals-Wunschliste hinter Cloudflare) ist kein Fehler, sondern der Weg
  const isBad = k => src[k] && !src[k].ok && !src[k].manual;
  const bad = shown.filter(([k]) => isBad(k)).length, okN = shown.filter(([k]) => src[k]?.ok).length;
  // Was nicht läuft, steht oben, noch nicht Gelaufenes unten (0.11.69)
  const rank = k => isBad(k) ? 0 : src[k] ? 1 : 2;
  const rows = [...shown].sort((a, b) => rank(a[0]) - rank(b[0])).map(([k, l]) => srcRow(k, l, src[k])).join("");
  // Wie im eShopKompass: grün, was läuft, rot mit Namen, was nicht läuft
  const badNames = shown.filter(([k]) => isBad(k)).map(([k]) => SRC_NAME[k] || k).join(", ");
  const srcInfo = [okN && marke("ok", `${okN} ok`), bad && `${marke("bad", `${bad} mit Problem`)} ${esc(badNames)}`].filter(Boolean).join(" ") || "noch nicht gelaufen";
  const todo = S.todo || [], lists = S.lists || [], near = S.retro_near || [], rown = S.retro_own || [], rde = S.retro_de || [], pcIds = S.pcwish_ids || [];
  // Besitz mit zweiter Quelle (0.10.2): Widersprüche nur gemeldet, der Besitz bleibt
  const oc = S.own_check || {doubt: []}, own = oc.doubt || [];
  const rs = S.research || {}, rwh = rs.wheel || [], ruv = rs.uevr || [], rpl = rs.players || [], f2n = S.f2vr_near || [], scol = S.steamcol || [], png = S.playnite?.gone || [];
  const open = sug + todo.length + lists.length + near.length + rown.length + rde.length + pcIds.length + own.length + rwh.length + f2n.length + scol.length + png.length;
  // 0.11.57: die Store-Seiten beider Seiten, damit klar ist, was mit was zu vergleichen ist
  const shopA = (ls, names = {}) => { const xs = (ls || []).filter(l => (l.label === "Meta" || l.label === "Steam") && safeUrl(l.url));
    return xs.length ? `<span class="hint">(${xs.map(l => `<a href="${esc(l.url)}" target="_blank" rel="noopener noreferrer" title="Seite im ${l.label === "Meta" ? "Meta Store" : "Steam-Store"} öffnen">${esc(names[l.label] || l.label)}</a>`).join(", ")})</span>` : ""; };
  const sugList = `<p class="hint">Diese Paare heißen fast gleich, einer stammt aus Meta, der andere vom PC. Zusammenführen heißt: ein Eintrag mit beiden Seiten, unter dem Namen, den du anklickst. Der andere Name bleibt für spätere Importe bekannt, und unter „bearbeiten“ kannst du jederzeit umbenennen.</p>
    <div class="list">${S.suggestions.map(x => `<div class="item"><span class="nm">${todoGo(x.a_name, x.a, "vr")} ${shopA(x.a_links)} ↔ ${todoGo(x.b_name, x.b, "vr")} ${shopA(x.b_links)}</span>
      <span class="row2">Zusammenführen als
        <button data-act="merge" data-a="${esc(x.a)}" data-b="${esc(x.b)}" title="Ein Eintrag mit diesem Namen">„${esc(x.a_name)}“</button>
        <button data-act="merge" data-a="${esc(x.b)}" data-b="${esc(x.a)}" title="Ein Eintrag mit diesem Namen">„${esc(x.b_name)}“</button>
        oder <button data-act="notsame" data-a="${esc(x.a)}" data-b="${esc(x.b)}">Verschieden</button></span></div>`).join("")}</div>`;
  const steamTodo = todo.filter(x => x.kind === "steam"), metaTodo = todo.filter(x => x.kind === "meta"), pcVer = todo.filter(x => x.kind === "pcver"), opTodo = todo.filter(x => x.kind === "opinion").sort((x, y) => !x.owned - !y.owned || (y.row?.added || "").localeCompare(x.row?.added || ""));
  const steamList = `<p class="hint">Gehört die Steam-Seite zum selben Spiel wie dein Titel? Links steht der Titel mit seiner Seite im Meta Store, rechts die Steam-App, die das Tool dazu fand. Der Name dort lautet anders, oder Steam nennt kein VR. „passt“, wenn es dasselbe Spiel in VR ist; „falsch“ entfernt die Steam-ID.</p>
    <div class="list">${steamTodo.map(x => `<div class="item"><span class="nm">${todoGo(x.name, x.key, "vr")} ${x.row?.meta_id ? shopA((x.row.links || []).filter(l => l.label === "Meta"), {Meta: "Meta Store"}) : `<span class="hint">(${x.row?.origin?.length ? "aus " + esc([...new Set(x.row.origin.map(o => o.label))].join(", ")) : "ohne Meta-Fassung"})</span>`} ↔ <a href="https://store.steampowered.com/app/${esc(x.steam_appid)}/" target="_blank" rel="noopener noreferrer">${x.steam ? `„${esc(x.steam)}“ bei Steam` : `Steam ${esc(x.steam_appid)}`}</a></span>
      <span class="row2"><span class="hint">${esc(/^Name bei Steam/.test(x.why) ? "anderer Name bei Steam" : /^laut Steam ohne VR/.test(x.why) ? "laut Steam ohne VR" : x.why)}</span>
        <button data-act="steamok" data-k="${esc(x.key)}" title="Die App gehört zu diesem Titel">passt</button>
        <button data-act="steamwrong" data-k="${esc(x.key)}" title="Steam-ID entfernen; diese App schlägt das Tool nicht wieder vor">falsch</button></span></div>`).join("")}</div>`;
  // 0.11.53: fehlte im letzten Playnite-Export; gelöscht wird erst auf Klick
  const pngList = `<p class="hint">Diese Spiele standen im vorigen Playnite-Export, im letzten nicht mehr. Mein Stand und Entscheidungen kommen wieder, falls ein Spiel später zurückkehrt.</p>
    <div class="actions"><button data-act="pngone" data-v="keep">Alle behalten</button><button data-act="pngone" data-v="drop">Alle entfernen</button></div>
    <div class="list">${png.map(x => `<div class="item"><span class="nm">${todoGo(x.name, x.key, "g", x.sys)} <span class="hint">(${esc([x.sys !== "PC" && x.sys, x.store].filter(Boolean).join(", ") || "ohne Launcher")})</span></span>
      <span class="row2"><span class="hint">fehlt seit ${day(x.at)}${x.gg ? ", gg.deals führt es noch" : ""}</span>
        <button data-act="pngone" data-v="keep" data-k="${esc(x.key)}" title="Bleibt in der Sammlung, der Hinweis verschwindet">behalten</button>
        <button data-act="pngone" data-v="drop" data-k="${esc(x.key)}" title="Aus der Sammlung entfernen">entfernen</button></span></div>`).join("")}</div>`;
  // 0.11.52: vermutete Steam-IDs der Sammlung (Playnite nannte keine Quelle), die weder Name noch Konto, Tag oder Entwickler belegt
  const scolList = `<p class="hint">Playnite nannte bei diesen Spielen keine Quelle; die Nummer sieht nach Steam aus, Steam zeigt darunter aber einen anderen Namen. Solange das offen ist, nutzt das Tool Steams Angaben nicht. „passt“, wenn es nur umbenannt oder übersetzt ist.</p>
    <div class="list">${scol.map(x => `<div class="item"><span class="nm">${todoGo(x.name, x.key, "g", "PC")} <a href="https://store.steampowered.com/app/${esc(x.steam_appid)}/" target="_blank" rel="noopener noreferrer">Steam ${esc(x.steam_appid)}</a></span>
      <span class="row2"><span class="hint">bei Steam: „${esc(x.steam)}“${x.steam_date ? `, ${esc(x.steam_date)}` : ""}${x.year ? `; Playnite ${esc(x.year)}` : ""}</span>
        <button data-act="scolok" data-k="${esc(x.key)}" title="Dasselbe Spiel; Steams Angaben gelten">passt</button>
        <button data-act="scolno" data-k="${esc(x.key)}" title="Ein anderes Spiel; Steams Angaben bleiben draußen">falsch</button></span></div>`).join("")}</div>`;
  const metaList = `<p class="hint">QuestStoreDB fand diese Titel unter keinem ihrer Namen oder nur unter einem ähnlichen. „dieses“ übernimmt einen Vorschlag, „keine“ heißt: Das Spiel gibt es nicht für die Quest. Unter „bearbeiten“ kannst du einen Link oder die Meta-ID eintragen, dann holt das Tool den Rest.</p>
    <div class="list">${metaTodo.map(x => `<div class="item"><span class="nm">${todoGo(x.name, x.key, "vr")} ${shopA((x.row?.links || []).filter(l => l.label === "Steam"))}</span>
      <span class="row2"><span class="hint">${esc(x.why)}${x.cands.length ? ":" : x.row?.origin?.length ? `. Herkunft: ${originText(x.row)}` : ""}</span>
        ${x.cands.map(c => `<span><a href="${esc(c.url)}" target="_blank" rel="noopener noreferrer">${esc(c.name)}</a> <button data-act="metaver" data-k="${esc(x.key)}" data-v="${esc(c.meta_id)}" title="Diese Quest-Fassung übernehmen">dieses</button></span>`).join(" ")}
        ${x.cands.length ? `<button data-act="metaver" data-k="${esc(x.key)}" data-v="" title="Keine Fassung für die Quest; der Hinweis kommt nicht wieder">keine</button>` : ""}
        <a href="https://queststoredb.com/all_apps/?release_status=all&amp;q=${encodeURIComponent(x.name)}" target="_blank" rel="noopener noreferrer">suchen</a>
        <button class="link" data-act="edit" data-k="${esc(x.key)}">bearbeiten</button>
        ${x.owned_meta || x.cands.length ? "" : `<button data-act="flat" data-k="${esc(x.key)}" title="Aus der VR-Liste nehmen; in der PC-Sammlung bleibt das Spiel">kein VR-Spiel</button>`}</span></div>`).join("")}</div>`;
  // Meinung fehlt (0.9.2): Wünsche ohne Recherche; der Auftrag geht an eine Claude-Routine, die Antwort kommt über Einlesen zurück
  const opList = `<p class="hint">Für diese VR-Wünsche fehlt noch die Recherche, ob Meta oder Steam die bessere Wahl ist, ab 0.10.25 auch für deine VR-Sammlung, solange du nur eine Fassung hast (lohnt die andere zusätzlich?). Der Auftrag nimmt erst die Wünsche, dann die Sammlung; Mehrspieler-Titel kommen wieder (die Lobbys ändern sich): junge Spiele nach einem Jahr, ab zwei Jahren nach zwei, ab fünf Jahren nach drei Jahren. „Auftrag kopieren“ nimmt bis zu ${S.opinion_batch || 25} davon mit Kennungen und dem verlangten Aufbau; füg ihn in deine Claude-Routine oder einen Chat ein und lies die Antwort unter Einlesen, „Datei oder Text“ ein. Danach verschwinden die Titel von hier.</p>
    <div class="list">${opTodo.map(x => `<div class="item"><span class="nm">${todoGo(x.name, x.key, "vr")}</span>
      <span class="row2"><span class="hint">${[x.meta_id && "Meta", x.steam_appid && "Steam"].filter(Boolean).join(" und ") || "ohne Kennung"}${x.owned ? ` · Sammlung, gekauft bei ${esc(x.owned)}` : ""}${x.old ? ` · ${esc(x.why)}` : ""}</span>
        ${(x.row?.links || []).filter(l => l.label === "Reddit" || l.label === "Google").map(l => `<a href="${esc(l.url)}" target="_blank" rel="noopener noreferrer">${esc(l.label)}</a>`).join(" ")}</span></div>`).join("")}</div>`;
  // PC-Wunschliste (0.8.24): Steam-ID nur nach der Grundform des Namens, oder mehrere Vorschläge zur Wahl
  const sLink = (id, name) => `<a href="https://store.steampowered.com/app/${esc(id)}/" target="_blank" rel="noopener noreferrer">${esc(name || "Steam " + id)}</a>`;
  // 0.11.55: Wünsche aus dem Meta Store, die es wohl auch bei Steam gibt, aber unter etwas anderem Namen
  const pcVerList = `<p class="hint">Diese Titel gibt es wohl auch bei Steam, das Tool fand dort aber keinen genau gleichen Namen. Ohne Steam-Fassung vergleicht es nur mit Meta. „dieses“ übernimmt die Fassung, „keine“ heißt: Bei Steam gibt es das Spiel nicht in VR. Ist nichts vorgeschlagen, hilft der Auftrag.</p>
    <div class="list">${pcVer.map(x => `<div class="item"><span class="nm">${todoGo(x.name, x.key, "vr")} ${shopA((x.row?.links || []).filter(l => l.label === "Meta"), {Meta: "Meta Store"})}</span>
      <span class="row2"><span class="hint">${esc(x.why)}${x.cands.length ? ":" : ""}</span> ${x.cands.map(c => `<span>${sLink(c.appid, c.name)} <button data-act="pcver" data-k="${esc(x.key)}" data-v="${esc(c.appid)}" title="Diese Steam-Fassung übernehmen">dieses</button></span>`).join(" ")}
        ${x.cands.length ? "" : `<a href="https://store.steampowered.com/search/?term=${encodeURIComponent(x.name)}" target="_blank" rel="noopener noreferrer">bei Steam suchen</a>`}
        <button data-act="pcver" data-k="${esc(x.key)}" data-v="" title="Keine VR-Fassung bei Steam; der Hinweis kommt nicht wieder">keine</button></span></div>`).join("")}</div>`;
  const pcIdList = `<p class="hint">Für diese PC-Wünsche fand die Steam-Suche keinen genau gleichen Namen. Ohne Steam-ID gibt es keine Preise, Wertung und Spielinfos. „passt“ oder ein Vorschlag übernimmt die ID; „keins“ verwirft die Vorschläge, sie kommen nicht wieder.</p>
    <div class="list">${pcIds.map(x => `<div class="item"><span class="nm">${todoGo(x.name, x.key, "pc")}</span>
      <span class="row2">${x.kind === "near" ? `<span class="hint">übernommen: ${sLink(x.appid, x.steam)}</span>
        <button data-act="pcid" data-k="${esc(x.key)}" data-v="${esc(x.appid)}" title="Die App gehört zu diesem Wunsch">passt</button>`
        : `<span class="hint">Vorschläge:</span> ${x.cands.map(c => `${sLink(c.appid, c.name)} <button data-act="pcid" data-k="${esc(x.key)}" data-v="${esc(c.appid)}" title="Diese App übernehmen">dieses</button>`).join(" ")}`}
        <button data-act="pcid" data-k="${esc(x.key)}" data-v="" title="Keine davon; diese Vorschläge kommen nicht wieder">${x.kind === "near" ? "falsch" : "keins"}</button></span></div>`).join("")}</div>`;
  const ownSum = k => { const c = oc[k] || {}; return c.both || c.one ? `${k === "steam" ? "Steam" : "Meta"}: ${c.both || 0} von ${(c.both || 0) + (c.one || 0)} von einer zweiten Quelle bestätigt` : ""; };
  // 0.11.54: Prüf-Links: Lizenzen, Bestellungen und Sammlung auf je einer Seite, dazu die Spielseite je Zeile
  const extA = (url, l, tip) => `<a href="${esc(url)}" target="_blank" rel="noopener noreferrer"${tip ? ` title="${esc(tip)}"` : ""}>${esc(l)}</a>`;
  const ownAll = [own.some(x => x.kind === "steam") && extA("https://store.steampowered.com/account/licenses/", "Steam-Lizenzen", "Alle Lizenzen deines Kontos, auch Geschenke und Schlüssel; mit Strg+F suchen"),
    own.some(x => x.kind === "meta") && extA("https://www.meta.com/my/orders/?order_type=digital_products&timeFilter=ALL_TIME", "Meta-Bestellungen"),
    oc.read?.gg && extA("https://gg.deals/collection/", "gg.deals-Sammlung")].filter(Boolean).join(" · ");
  const ownDoubt = `<p class="hint">Eine Quelle nennt diese Spiele als gekauft, die maßgebliche nicht (bei Steam das Steam-Konto, bei Meta die eingelesenen Meta-Käufe). Prüf es bei Gelegenheit: Die Links führen zur Seite im Laden, dort siehst du angemeldet, ob du das Spiel hast. „gehört mir“ blendet die Meldung aus; „gehört mir nicht“ nimmt den Besitz heraus, und Sharenite oder Playnite tragen ihn nicht wieder ein. Alles auf einer Seite: ${ownAll}. ${[ownSum("steam"), ownSum("meta")].filter(Boolean).join("; ")}.</p>
    <div class="bar"><button data-act="ownok" data-keys="${esc(own.map(x => x.key).join(","))}" title="Blendet alle Meldungen aus; am Besitz ändert sich nichts">alle ${own.length} gehören mir</button></div>
    <div class="list">${own.map(x => `<div class="item"><span class="nm">${todoGo(x.name, x.key, "vr")} <span class="hint">(${x.kind === "steam" ? "Steam" : "Meta"})</span></span>
      <span class="row2"><span class="hint">${esc(x.why)}</span>
        ${(x.links || []).filter(l => safeUrl(l.url)).map(l => extA(l.url, (l.add ? "+ " : "") + l.label, l.add ? "Fehlt in deiner gg.deals-Sammlung: dort öffnen und aufnehmen" : `Spielseite bei ${l.label} öffnen`)).join(" ")}
        <button data-act="ownok" data-keys="${esc(x.key)}" title="Meldung ausblenden; am Besitz ändert sich nichts">gehört mir</button>
        <button data-act="ownok" data-v="no" data-keys="${esc(x.key)}" title="Besitz am VR-Titel herausnehmen. In der PC-Sammlung bleibt das Spiel, solange Playnite oder gg.deals es führen">gehört mir nicht</button></span></div>`).join("")}</div>`;
  // Retro (0.8.4): Titel ohne Treffer in der Fassungsliste, dort aber ein ähnlicher
  const nearList = `<p class="hint">Diese Retro-Spiele stehen nicht unter ihrem Namen in der Fassungsliste (No-Intro oder Redump), dort aber ein ähnlicher Titel. Ist es dasselbe Spiel, prüft das Tool darüber, ob es eine Fassung mit Deutsch gab.</p>
    <div class="list">${near.map(x => `<div class="item"><span class="nm">${todoGo(x.name, x.key, "g", x.system)} <span class="hint">(${esc(x.system)})</span></span>
      <span class="row2"><span class="hint">ähnlich: „${esc(x.near)}“</span>
        <button data-act="nearok" data-k="${esc(x.key)}" title="Dasselbe Spiel; der Titel der Liste gilt fortan">dasselbe</button>
        <button data-act="nearno" data-k="${esc(x.key)}" title="Ein anderes Spiel; dieser Vorschlag kommt nicht wieder">anderes</button></span></div>`).join("")}</div>`;
  // Flat-to-VR (0.11.9): ähnliche Namen zu VR-Ports und UEVR-Profilen, die der Abgleich nicht von allein zuordnet
  const f2Link = x => `<a href="${esc(x.url)}" target="_blank" rel="noopener noreferrer">${esc(x.src)}</a>`;
  const f2List = `<p class="hint">Der Flat2VR Index (VR-Ports), die VRMods-List und der UEVR Hub (Profile) nennen keine Steam-ID; das Tool ordnet nur gleiche Namen zu. Diese hier heißen ähnlich: ein anderer Zusatz („Remake“, ein anderes Jahr), eine andere Fassung („Definitive Edition“), der Name passt zu mehreren Spielen, oder die Quelle sagt nicht, für welches System ein Port ist. „passt“ zeigt den Port oder das Profil am Spiel, „falsch“ verwirft den Vorschlag; beides übersteht jeden neuen Export.</p>
    <div class="list">${f2n.map(x => `<div class="item"><span class="nm">${todoGo(x.name, x.keys[0], "g", x.system)}${[x.system !== "PC" && x.system, x.store, x.year].filter(Boolean).length ? ` <span class="hint">(${esc([x.system !== "PC" && x.system, x.store, x.year].filter(Boolean).join(", "))})</span>` : ""}</span>
      <span class="row2"><span class="hint">${x.kind === "ports" ? "Port" : "UEVR-Profil"} ${f2Link(x)} · ${esc(x.why)}</span>
        <button data-act="f2ok" data-k="${esc(x.keys.join(","))}" data-v="${esc(x.id)}" title="Gehört zu diesem Spiel">passt</button>
        <button data-act="f2no" data-k="${esc(x.keys.join(","))}" data-v="${esc(x.id)}" title="Ein anderes Spiel; dieser Vorschlag kommt nicht wieder">falsch</button></span></div>`).join("")}</div>`;
  // Retro (0.8.8): andere Quellen widersprechen deinem Genre aus der Ordner-Liste
  const ownList = `<p class="hint">Deine Ordner-Liste gilt zuerst. Hier nennen libretro und IGDB beide ein anderes Genre und sind sich darin einig (ab 0.8.12; was nur eine Quelle anders sieht, steht nur in den Einzelheiten, ihr Genre kommt in der Zeile dazu). „Liste gilt“ blendet den Hinweis aus. „Quellen gelten“ (ab 0.9.6) nimmt im Tool das Genre von libretro und IGDB statt deinem; deine Liste bleibt, wie sie ist. Ändert sich ein Wert, kommt der Hinweis wieder.</p>
    <div class="bar"><button data-act="ownok" data-k="" title="Für alle hier: deine Liste gilt">Alle: Liste gilt</button> <button data-act="ownok" data-k="" data-take="1" title="Für alle hier: das Genre, in dem libretro und IGDB einig sind, gilt">Alle: Quellen gelten</button></div>
    <div class="list">${rown.slice(0, 300).map(x => `<div class="item"><span class="nm">${todoGo(x.name, x.key, "g", x.system)} <span class="hint">(${esc(x.system)})</span></span>
      <span class="row2"><span class="hint">deins: ${esc(x.diff[0].own)}; ${x.diff.map(d => `${esc(d.src)}: ${esc(d.other)}`).join("; ")}</span>
        <button data-act="ownok" data-k="${esc(x.key)}" title="Dein Genre gilt; der Hinweis verschwindet">Liste gilt</button>
        <button data-act="ownok" data-k="${esc(x.key)}" data-take="1" title="Das Genre von libretro und IGDB gilt statt deinem; deine Liste bleibt">Quellen gelten</button></span></div>`).join("")}</div>${rown.length > 300 ? `<p class="hint">… und ${rown.length - 300} weitere</p>` : ""}`;
  // Retro (0.10.12): alle Spiele mit „DE fehlt“ auf einen Blick, je System; „ignorieren“ blendet die Marke aus
  const deSys = [...new Set(rde.map(x => x.system))];
  const deList = `<p class="hint">Von diesen Spielen gab es laut No-Intro, Redump oder Retool eine Fassung mit Deutsch, deine Datei hat keins. „ignorieren“, wenn dir deine Fassung reicht: Die Marke „DE fehlt“ verschwindet, das Spiel zählt dann als „ohne Deutsch“. Zurück holst du es in den Einzelheiten des Spiels mit „wieder melden“.</p>
    <div class="bar"><button data-act="deign" data-k="" data-v="1" title="Alle hier ignorieren">Alle ignorieren</button></div>
    ${deSys.map(sy => { const xs = rde.filter(x => x.system === sy); return `<h4 class="dehd">${esc(sy)} <span class="n">${xs.length}</span>${deSys.length > 1 ? ` <button class="link" data-act="deign" data-k="" data-sys="${esc(sy)}" data-v="1" title="Alle von ${esc(sy)} ignorieren">alle ${esc(sy)} ignorieren</button>` : ""}</h4>
    <div class="list">${xs.map(x => `<div class="item"><span class="nm">${todoGo(x.name, x.key, "g", x.system)}</span>
      <span class="row2"><span class="hint${x.guess ? " gxc" : ""}"${x.guess ? ' title="Deutsch dieser Fassung nur aus der Region geschätzt"' : ""}>gesucht: ${esc(x.alt)}</span>
        <button data-act="deign" data-k="${esc(x.key)}" data-v="1" title="Deine Fassung reicht; „DE fehlt“ verschwindet">ignorieren</button></span></div>`).join("")}</div>`; }).join("")}`;
  V.todoCsv = {};
  listsHtml();      // meldet die Gruppen der Wunschliste an (todoReg)
  todoReg("sug", "Derselbe Titel", ["Name A", "Name B"], S.suggestions.map(x => [x.a_name, x.b_name]));
  todoReg("owndoubt", "Besitz widerspricht sich", ["Name", "Laden", "Grund", "Links"], own.map(x => [x.name, x.kind === "steam" ? "Steam" : "Meta", x.why, (x.links || []).map(l => l.url).join(" ")]));
  todoReg("pcver", "Steam-Fassung finden", ["Name", "Grund", "Vorschläge"], pcVer.map(x => [x.name, x.why, x.cands.map(c => `${c.name} (${c.appid})`).join("; ")]));
  todoReg("steamtodo", "Steam-ID prüfen", ["Name", "Steam-ID", "Grund", "Steam-Seite", "Meta-Seite"], steamTodo.map(x => [x.name, x.steam_appid, x.why, `https://store.steampowered.com/app/${x.steam_appid}/`, (x.row?.links || []).find(l => l.label === "Meta")?.url || ""]));
  todoReg("metatodo", "Ohne Meta-ID", ["Name", "Grund", "Herkunft"], metaTodo.map(x => [x.name, x.why, originPlain(x.row)]));
  todoReg("optodo", "Meinung fehlt", ["Name", "Meta-ID", "Steam-ID", "Stand"], opTodo.map(x => [x.name, x.meta_id, x.steam_appid, x.owned ? `Sammlung (${x.owned}), ${x.why}` : x.why]));
  todoReg("pcids", "PC-Wunsch Steam-ID", ["Name", "Steam-IDs", "Art"], pcIds.map(x => [x.name, x.kind === "near" ? `${x.appid} ${x.steam || ""}`.trim() : x.cands.map(c => `${c.appid} ${c.name || ""}`.trim()).join(" | "), x.kind === "near" ? "übernommen, bestätigen" : "Vorschläge"]));
  todoReg("retronear", "Retro ähnlicher Name", ["Name", "System", "Ähnlich in der Liste"], near.map(x => [x.name, x.system, x.near]));
  todoReg("f2vrnear", "VR-Port ähnlicher Name", ["Name", "System", "Art", "Eintrag", "Grund", "Link"], f2n.map(x => [x.name, x.system, x.kind === "ports" ? "Port" : "UEVR-Profil", x.src, x.why, x.url]));
  todoReg("retrode", "Retro DE fehlt", ["Name", "System", "Gesucht"], rde.map(x => [x.name, x.system, x.alt]));
  todoReg("wheel", "Lenkrad prüfen", ["Name", "Steam-Schlagwörter"], rwh.map(x => [x.name, x.tags]));
  todoReg("pngone", "Playnite: nicht mehr im Export", ["Name", "System", "Launcher", "Fehlt seit"], png.map(x => [x.name, x.sys, x.store, x.at]));
  todoReg("steamcol", "Steam-ID der Sammlung", ["Name", "Steam-ID", "Name bei Steam", "Steam-Seite"], scol.map(x => [x.name, x.steam_appid, x.steam, `https://store.steampowered.com/app/${x.steam_appid}/`]));
  todoReg("uevr", "UEVR Qualität prüfen", ["Name", "Profile im UEVR Hub", "Art"], ruv.map(x => [x.name, x.n, x.again ? "erneut prüfen" : "neu"]));
  todoReg("plcheck", "Spielerzahl prüfen", ["Name", "System", "Bekannt", "Art"], rpl.map(x => [x.name, x.sys, x.was, x.again ? "erneut prüfen" : "neu"]));
  todoReg("retroown", "Retro Genre weicht ab", ["Name", "System", "Dein Genre", "Andere"], rown.map(x => [x.name, x.system, x.diff[0].own, x.diff.map(d => d.other).join("; ")]));
  // Zahlen, die etwas zu tun bedeuten, violett und fett (0.7.4, wie im eShopKompass „offen“)
  const tn = n => `<b class="warnc">${n}</b>`;
  // 0.10.26: Recherche zur Sammlung: Lenkrad für Rennspiele mit nur Schlagwörtern, VR-Mods für Spiele ohne VR
  const wheelList = `<p class="hint">Diese Spiele deiner Sammlung tragen bei Steam Schlagwörter wie Racing, stehen aber in keiner Liste der Rennsimulationen. Die Recherche prüft, ob ein Lenkrad mit Force Feedback geht; „ja“ und „teilweise“ zeigen die Marke SimRacing violett, „nein“ nimmt den Hinweis weg.</p>
    <div class="list">${rwh.map(x => `<div class="item"><span class="nm">${todoGo(x.name, x.key, "g", "PC")}</span><span class="row2"><span class="hint">${esc(x.tags)}</span></span></div>`).join("")}</div>`;
  // 0.11.5: UEVR-Profile ohne aktuelle Recherche zur Qualität
  const uevrList = `<p class="hint">Für diese Spiele gibt es im UEVR Hub Profile; ob das Spiel damit gut läuft, sagt der Hub nicht. Die Recherche prüft es (uevr-profiles.com, Reddit, PCGamingWiki): „gut“ und „spielbar“ zeigen die Marke „VR per Mod“ violett, „schlecht“ nimmt den Hinweis weg. Mit einem neueren Profil im Hub kommt ein Spiel gleich wieder, sonst je nach Alter des Spiels nach einem, zwei oder drei Jahren.</p>
    <div class="list">${ruv.map(x => `<div class="item"><span class="nm">${todoGo(x.name, x.key, "g", "PC")}</span><span class="row2"><span class="hint">${x.n === 1 ? "1 Profil" : `${x.n} Profile`}${x.again ? ", erneut prüfen" : ""}</span></span></div>`).join("")}</div>`;
  // 0.11.91: Spielerzahl; ab 0.11.99 zählen Widersprüche getrennt, der Rest ist freiwillig
  const plWid = rpl.filter(x => x.doubt).length, plRest = rpl.length - plWid;
  const plList = `<p class="hint">${plWid ? `Bei ${plWid === 1 ? "einem Spiel" : `${num(plWid)} Spielen`} widersprechen sich die Quellen; ${plWid === 1 ? "es steht" : "sie stehen"} zuerst. ` : ""}${plRest ? `Bei ${plRest === 1 ? "einem Spiel" : `${num(plRest)} Spielen`} nennt keine Quelle eine Höchstzahl, erst VR, dann PC und Konsolen. Das ist freiwillig: Sie zählen als Mehrspieler und zeigen „2+“. ` : ""}Die Recherche sucht die Zahl je Art mit Link. Belegen sie zwei Websites, gilt sie als bestätigt, mit einer bleibt sie violett. Nebenbei prüft sie, welche Website das Tool künftig selbst abfragen könnte; das steht danach unter „Abgleich“, „Quellen im Vergleich“.</p>
    ${V.betrieb?.launchbox?.at ? "" : `<p class="hint">Fehlende Zahlen füllt auch die Datenbank von LaunchBox: <a href="#imp-lbox" data-act="jump" data-v="imp-lbox">Datei einlesen</a>.</p>`}
    <div class="list">${rpl.map(x => `<div class="item"><span class="nm">${todoGo(x.name, x.key, "g", x.sys)}</span><span class="row2"><span class="hint">${esc(x.was)}${x.again ? ", erneut prüfen" : ""}</span></span></div>`).join("")}</div>`;
  const vrmodList = `<p class="hint">${num(rs.vrmod_n || 0)} Spiele deiner Sammlung am PC haben keine VR-Fassung und laut PCGamingWiki keinen VR-Mod. Die Recherche prüft je Auftrag ${rs.vrmod_batch || 100} davon, die besser bewerteten zuerst, ob es einen Mod gibt (UEVR, Flat2VR, Luke Ross …). Geprüfte kommen nicht wieder; Treffer zeigt die Sammlung als „VR per Mod“ (violett), auch im Filter VR-Mod.</p>`;
  const sugCard = open || rs.vrmod_n || ruv.length || rpl.length ? card("todo", "Zu erledigen", open ? marke("warn", `${num(open)} offen`) : "nur Recherchen", `
    <p class="hint">Was das Tool nicht selbst klären konnte. Alles andere ordnet es bei jedem Abgleich von allein zu. Jede Liste lässt sich herunterladen; wo eine Recherche helfen kann, gibt es dazu einen Auftrag wie bei den Meinungen.</p>
    <div class="bar slim"><button data-act="tododl" data-v="all" title="Alle Listen in einer CSV-Datei">alles herunterladen</button></div>
    ${listsHtml()}
    ${sug ? sub("sug", "Derselbe Titel?", `${tn(S.suggestions.length)} ${S.suggestions.length === 1 ? "Paar" : "Paare"}`, withTools("sug", sugList), true) : ""}
    ${own.length ? sub("owndoubt", "Besitz: Quellen widersprechen sich", tn(own.length), withTools("owndoubt", ownDoubt), true) : ""}
    ${pcVer.length ? sub("pcver", "Steam-Fassung finden", tn(pcVer.length), withTools("pcver", pcVerList), true) : ""}
    ${steamTodo.length ? sub("steamtodo", "Steam-ID prüfen", tn(steamTodo.length), withTools("steamtodo", steamList), true) : ""}
    ${png.length ? sub("pngone", "Playnite: nicht mehr im Export", tn(png.length), withTools("pngone", pngList), true) : ""}
    ${scol.length ? sub("steamcol", "Steam-ID der Sammlung", tn(scol.length), withTools("steamcol", scolList), true) : ""}
    ${metaTodo.length ? sub("metatodo", "Ohne Meta-ID", tn(metaTodo.length), withTools("metatodo", metaList), true) : ""}
    ${opTodo.length ? sub("optodo", "Meinung fehlt", tn(opTodo.length), withTools("optodo", opList), true) : ""}
    ${pcIds.length ? sub("pcids", "PC-Wunsch: Steam-ID", tn(pcIds.length), withTools("pcids", pcIdList), true) : ""}
    ${f2n.length ? sub("f2vrnear", "VR per Mod: ähnlicher Name", tn(f2n.length), withTools("f2vrnear", f2List), true) : ""}
    ${near.length ? sub("retronear", "Retro: ähnlicher Name", tn(near.length), withTools("retronear", nearList), true) : ""}
    ${rde.length ? sub("retrode", "Retro: DE fehlt", tn(rde.length), withTools("retrode", deList), true) : ""}
    ${rown.length ? sub("retroown", "Retro: Genre weicht von deiner Liste ab", tn(rown.length), withTools("retroown", ownList), true) : ""}
    ${rwh.length ? sub("wheel", "Sim-Racing: Lenkrad prüfen", tn(rwh.length), withTools("wheel", wheelList), true) : ""}
    ${rpl.length ? sub("plcheck", "Recherche: Spielerzahl", [plWid && `${tn(num(plWid))} ${plWid === 1 ? "Widerspruch" : "Widersprüche"}`, plRest && `${num(plRest)} ohne Zahl, freiwillig`].filter(Boolean).join(", "), withTools("plcheck", plList), true) : ""}
    ${ruv.length ? sub("uevr", "Recherche: UEVR-Qualität", `${num(ruv.length)} ungeprüft`, withTools("uevr", uevrList), true) : ""}
    ${rs.vrmod_n ? sub("vrmod", "Recherche: VR-Mods", `${num(rs.vrmod_n)} ungeprüft`, withTools("vrmod", vrmodList), true) : ""}`) : "";
  const ll = lastLine(sy);
  const logInfo = sy.running ? "läuft" : !sy.started ? "noch keins" : `${when(sy.started)}${sy.ok === false ? `, <span class="err">mit Fehlern</span>` : ""}${ll.end ? " · " + esc(ll.end) : ""}`;
  const nextT = next ? next < new Date() ? "in Kürze" : "ca. " + whenDay(next) + clock(next) : "";
  const abgleich = card("abgleich", "Abgleich", `${[sy.running && marke("still", "läuft"), sy.ok === false && !sy.running && marke("bad", "mit Fehlern"), bad && marke("bad", `${bad === 1 ? "1 Quelle" : `${bad} Quellen`} mit Problem`)].filter(Boolean).join("") || (sy.started ? marke("ok", "alles ok") : "")} ${sy.started ? `Stand ${when(sy.finished || sy.started)}` : "noch keiner"}${se.auto === false ? " · nur von Hand" : nextT && !sy.running ? ` · nächster ${nextT.replace("ca. ", "")}` : ""}`, `
    <form data-form="sched" class="bar sched"><label><input type="checkbox" name="auto" data-sched="1"${se.auto ? " checked" : ""}> automatisch alle</label>
      <input type="number" name="hours" min="2" max="48" value="${esc(hours)}" aria-label="Abstand in Stunden" data-sched="1"> Stunden <span class="err" id="s-err"></span></form>
    <div class="bar slim" style="margin-top:10px"><button class="primary" data-act="sync" ${sy.running ? "disabled" : ""}>${sy.running ? "Läuft …" : "Aktualisieren"}</button>
      <button data-act="sync" data-v="fast" ${sy.running ? "disabled" : ""} title="Ein Lauf mit 5-mal so vielen Abrufen je Quelle, für das erste Auffüllen einer großen Sammlung. Die Pausen bleiben, darum dauert er etwa eine Stunde.">Beschleunigt auffüllen</button>
      <button data-act="diag" ${V.diagRunning ? "disabled" : ""} title="Fragt jede Quelle einmal an und zeigt, was zurückkommt; dauert bis zu einer Minute und speichert nichts">${V.diagRunning ? "Test läuft …" : "Verbindung testen"}</button></div>
    <p class="hint">Liest deine Konten, ordnet alle Titel zu und holt Preise und Messwerte. Die Quellen laufen gleichzeitig; an jeden Server geht nur ein Abruf zur Zeit, mit Pausen dazwischen, darum dauert ein Lauf einige Minuten. Nach einer Sperre ruht eine Quelle 24 Stunden.</p>
    ${sub("quellen", "Quellen", srcInfo, `<div class="scroll"><table class="mini-t"><tbody>${rows}</tbody></table></div>`, !bad, "quellen")}
    ${quellenSub()}
    ${runsSubs()}
    ${V.diag ? sub("diagbox", "Verbindungstest", `${esc(V.diagAt || "")} · <button class="link" data-act="copy" data-v="diag">Ergebnis kopieren</button>`, `<pre class="log" id="diag">${esc(V.diag.join("\n"))}</pre>`) : ""}
    ${sub("logbox", "Protokoll", logInfo + (sy.started ? ` · <button class="link" data-act="copy" data-v="log">kopieren</button>` : ""), `<pre class="log" id="log"></pre>`, sy.ok !== false && !sy.running, "logfold")}
`);
  const im = S.imports || {}, lastIm = Object.values(im).map(x => x?.at).filter(Boolean).sort().pop();
  const importe = card("importe", "Einlesen", lastIm ? `zuletzt ${day(lastIm)}` : "noch nichts eingelesen", `<p class="hint">Bringt Käufe und Wünsche ins Tool: Konten automatisch, Meta per Lesezeichen, alles andere als Datei. Gelöscht wird nichts.</p>
    ${accountsCard()}${metaCard()}${fileCard()}${retroCard()}${lboxCard()}`);
  // Wie im eShopKompass: drei Knöpfe; der dritte öffnet die Dateiwahl
  const bk = V.betrieb?.backup, bkAt = bk?.last?.at;
  const sicherung = card("sicherung", "Sicherung", bkAt ? `automatisch zuletzt ${when(bkAt)}` : "", `<p class="hint">Enthält alle Titel mit Notizen, Zuordnungen und zuletzt gelesenen Preisen, dazu Mein Stand, die ganze Sammlung und die PC-Wunschliste, keine Schlüssel und keine Konten. Einlesen ersetzt alles. Außerdem sichert das Tool täglich selbst im Datenordner, die letzten 14 Sicherungen bleiben.</p>
     <div class="bar"><a class="btn" href="/api/export" download="vr-navigator-sicherung.json">Sicherung herunterladen</a>
     <button data-act="pickrestore">Sicherung einlesen</button><input type="file" id="restoreFile" accept=".json,application/json" data-file="restore" hidden aria-label="Sicherung wählen">
     <a class="btn" href="/api/abgleich" download="vr-navigator-abgleich.json" title="Stand und Protokoll des Abgleichs, Preisverlauf und Einstellungen ohne Schlüssel, zum Nachprüfen. Zum Einlesen nicht nötig.">Abgleichsdaten herunterladen</a></div>`);
  // Sprungleiste mit Zahlen: rot, was nicht läuft, violett, was offen ist
  const b = V.betrieb && !V.betrieb.error ? V.betrieb : null, nb = b?.problems.length || 0, nh = b?.hints.length || 0;
  const mark = {status: nb ? `<b class="err" title="${nb === 1 ? "Problem" : "Probleme"}">${nb}</b>` : nh ? `<b class="warnc" title="${nh === 1 ? "Hinweis" : "Hinweise"}">${nh}</b>` : "",
    todo: open ? tn(num(open)) : "", abgleich: bad ? `<b class="err" title="Quellen mit Problem">${bad}</b>` : ""};
  const jumps = [["status", "Status"], sugCard && ["todo", "Zu erledigen"], ["importe", "Einlesen"], ["abgleich", "Abgleich"], ["sicherung", "Sicherung"], ["melden", "Benachrichtigungen"], ["gast", "Gast-Modus"]].filter(Boolean);
  return banners() + `<div class="jump" role="navigation" aria-label="Abschnitte">${jumps.map(([id, l]) => `<a href="#${id}" data-act="jump" data-v="${id}">${l}${mark[id] ? ` ${mark[id]}` : ""}</a>`).join("")}${foldAll}</div>` +
    statusCard(nextT) + sugCard + importe + abgleich + sicherung + meldenCard() + card("gast", "Gast-Modus", GAST_AN ? marke("ok", "an") : "aus", `<div id="zugang"></div>`, true);
}
/* Wunschliste abgleichen: das Tool führt deine Wünsche, die Wunschlisten der Läden sind Spiegel.
   Je Gruppe eine Aktion für alle, je Titel dieselbe einzeln; Links führen zur Liste im Laden,
   wo du einen Eintrag selbst entfernst (das Tool schreibt nirgends hin). */
const LIST_GROUPS = [
  ["owned", "Gekauft, noch auf der Wunschliste", "Du besitzt diese Titel schon. Nimm sie von der Wunschliste; steht ein Titel noch bei Steam, gg.deals oder Meta, zeigt der Link dorthin. „behalten“, wenn du die Fassung im anderen Laden willst.",
    [["drop", "von der Wunschliste"], ["keep", "behalten"]]],
  ["off", "Im Tool entfernt, im Laden noch gewünscht", "Du hast sie im Tool entfernt, die Liste im Laden führt sie noch. Entferne sie dort, dann verschwindet der Hinweis beim nächsten Abgleich; oder wünsche sie wieder.",
    [["wish", "wieder wünschen"]]],
  ["missing", "Fehlt auf einer Laden-Wunschliste", "Gewünscht, aber in einem Laden, der den Titel führt, nicht auf deiner Wunschliste: Meta schickt dir dann keine Rabatt-Mail, Steam und gg.deals keinen Hinweis. „+ Meta“ und „+ gg.deals“ öffnen die Seite zum Eintragen; der nächste Abgleich (Meta: das nächste Lesezeichen) ordnet ihn dann zu. „so lassen“, wenn du nur die eine Fassung willst.",
    [["ok", "so lassen"]]],
  ["table", "Nur aus der alten Tabelle", "Mögliche Kandidaten aus deiner Vergleichstabelle, die auf keiner Wunschliste stehen. Entscheide je Spiel: „wünschen“ führt es als Wunsch im Tool weiter, „kein Interesse“ nimmt es heraus (lässt sich zurücknehmen). Für Rabatt-Hinweise der Läden trägst du es mit „+ Meta“ oder „+ gg.deals“ auch dort ein; das Tool ordnet es beim nächsten Lesen selbst zu.",
    [["keep", "wünschen"], ["drop", "kein Interesse"]]]];
/* 0.11.54: Kurz das Wichtigste zum Entscheiden: Preise jetzt, Wertung, Fassung und Fazit der Recherche */
function wishBrief(key){
  const r = (S.wishlist || []).find(x => x.key === key);
  if(!r) return "";
  const {score} = vrCells(r), f = (l, v) => v ? `<span><span class="hint">${l}</span> ${v}</span>` : "";
  return `<span class="row2">${f("Meta", vrPrice(r, "meta"))}${f("PC", vrPrice(r, "steam"))}${f("Wertung", score)}${f("Wo", buyBadge(r))}</span>
    ${r.opinion?.fazit ? `<span class="note">${esc(r.opinion.fazit)}</span>` : ""}`;
}
/* 0.10.15: Namen unter „Zu erledigen“ führen zu den Einzelheiten: VR-Titel auf die Wunschliste VR, sonst in die
   Sammlung, Reiter VR; PC-Wünsche auf die Wunschliste PC; Spiele der Sammlung (Retro) in ihr System. Gesucht wird
   nach dem Namen, damit die Zeile oben steht; „Suche leeren“ zeigt wieder alles. Ohne Ziel bleibt der Name Text. */
function todoGo(name, key, w, sys){
  const vrWish = w === "vr" && (S.wishlist || []).some(r => r.key === key), lib = w === "vr" && !vrWish && (S.library || []).some(r => r.key === key);
  const pc = w === "pc" && (S.pcwish?.rows || []).some(r => r.key === key && !pcIsVr(r));
  const to = vrWish ? ["vr", key, "", "Wunschliste VR"] : lib ? ["lib", C?.vr_link?.[key] || "vr:" + key, "VR", "Sammlung, VR"] : pc ? ["pc", key, "", "Wunschliste PC"]
    : w === "g" && key ? ["lib", key, sys || "", `Sammlung${sys ? ", " + sys : ""}`] : null;
  if(!to) return esc(name);
  return `<button class="link" data-act="todogo" data-w="${to[0]}" data-s="${esc(to[1])}" data-sys="${esc(to[2])}" data-n="${esc(name)}" title="${esc(`Einzelheiten zeigen (${to[3]})`)}">${esc(name)}</button>`;
}
function listsHtml(){
  const L = S.lists || [], st = S.lists_stale || [];
  const metaWish = st.find(x => x.src === "metawish");
  // Erst lesen, dann entscheiden: was auf der Meta-Wunschliste steht, ordnet das Tool selbst zu
  const first = metaWish && L.some(x => x.kind === "table")
    ? `<p class="banner">${metaWish.at ? `Deine Meta-Wunschliste hast du zuletzt ${ago(metaWish.at)} gelesen` : "Deine Meta-Wunschliste hat das Tool noch nie gelesen"}. Öffne zuerst ${metaWishLink()} und klick dort das Lesezeichen „Seite lesen“: Was dort steht, ordnet das Tool selbst zu, hier bleiben nur die echten Reste. <a href="#importe" data-act="jump" data-v="importe">zum Lesezeichen</a></p>` : "";
  const groups = LIST_GROUPS.map(([kind, title, hint, acts]) => {
    const rows = L.filter(x => x.kind === kind);
    if(!rows.length) return "";
    const keys = rows.map(x => x.key).join(",");
    todoReg("lists-" + kind, title, ["Name", "Grund", "Links"], rows.map(x => [x.name, x.why, (x.links || []).map(l => l.url).join(" ")]));
    const bulk = acts.map(([a, l]) => `<button data-act="lists" data-v="${a}" data-keys="${esc(keys)}">alle ${rows.length} ${l}</button>`).join(" ") +
      ` <button data-act="tododl" data-v="lists-${kind}" title="Diese Liste als CSV-Datei, etwa für Excel oder LibreOffice">herunterladen</button>`;
    const list = rows.map(x => `<div class="item"><span class="nm"${kind === "table" ? ` data-hc="vw:${esc(x.key)}"` : ""}>${todoGo(x.name, x.key, "vr")}</span>${kind === "table" ? wishBrief(x.key) : ""}
      <span class="row2">${kind === "table" && x.why.startsWith("nur aus der alten Tabelle") ? "" : `<span class="hint">${esc(x.why)}</span>`}
        ${kind === "table" || kind === "missing" ? addLinks(x.links) : x.links.filter(l => safeUrl(l.url)).map(l => `<a href="${esc(l.url)}" target="_blank" rel="noopener noreferrer">${esc(l.label)}</a>`).join(" ")}
        ${acts.map(([a, l]) => `<button data-act="lists" data-v="${a}" data-keys="${esc(x.key)}">${l}</button>`).join(" ")}</span></div>`).join("");
    return sub("lists-" + kind, title, `<b class="warnc">${rows.length}</b>`, `<p class="hint">${hint}</p><div class="bar">${bulk}</div><div class="list">${list}</div>`, true);
  }).join("");
  return groups ? first + groups : "";
}

/* Protokoll: Zeiten kommen in UTC, gezeigt in der Zeit des Browsers; die Box folgt der neuesten
   Zeile, solange du nicht hochgescrollt hast */
function localStamp(line){
  const m = /^(\d\d):(\d\d):(\d\d)( .*)$/s.exec(line);
  if(!m) return line;
  const d = new Date(); d.setUTCHours(+m[1], +m[2], +m[3], 0);
  return FMT.time.format(d) + m[4];
}
function partText(p){ return `${p[0]}${p[2] ? ` (${p[1]}/${p[2]})` : ""}`; }
function logText(){
  const sy = S.sync || {};
  if(!(sy.log || []).length) return "Noch kein Protokoll.";
  const head = `Abgleich vom ${new Date(sy.started).toLocaleString("de-DE")}, v${S.version}${sy.running ? ", läuft" : sy.ok === false ? ", mit Fehlern" : ""}\n`;
  // 0.10.21: jede Quelle schreibt ihren Block, wenn sie fertig ist; bis dahin steht sie unter „läuft gerade“
  const parts = sy.running ? (sy.parts || []) : [];
  return head + sy.log.map(localStamp).join("\n") + (parts.length ? "\n\nläuft gerade:\n" + parts.map(p => "  " + partText(p)).join("\n") : "");
}
function showLog(){
  const l = $("log");
  if(!l) return;
  const atEnd = l.scrollHeight - l.scrollTop - l.clientHeight < 30;
  l.textContent = logText();
  if(atEnd || !l.dataset.seen){ l.scrollTop = l.scrollHeight; l.dataset.seen = "1"; }
}
