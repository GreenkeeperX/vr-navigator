"use strict";

/* ---------------------------------------------------------------- Recherche */
/* Meinungen aus der Recherche (Reddit, Web): eine Zeile mit Fassung und Mehrspieler, der Rest
   aufklappbar; alles mit „Recherche“ und Stand gekennzeichnet */
const FASSUNG = {quest: "Quest-Fassung besser", pc: "PC-Fassung besser", gleich: "Fassungen gleichwertig"};
const AKT = {quest: "Quest-Fassung aktueller", pc: "Steam-Fassung aktueller", gleich: "gleicher Stand"};
const MP = {lebendig: "Mehrspieler lebendig", ruhig: "Mehrspieler ruhig", tot: "Mehrspieler tot", freunde: "Mehrspieler nur mit Freunden", keiner: "kein Mehrspieler"};
function opinionHtml(r){
  const o = r.opinion;
  if(!o) return "";
  // Crossplay: Quest und PC spielen zusammen (nicht Crossbuy, das ist der gemeinsame Kauf im Meta Store)
  const MPX = {lebendig: "lebendig", ruhig: "ruhig", tot: "tot", freunde: "nur Freunde", keiner: "keiner"};
  const split = o.mehrspieler_quest || o.mehrspieler_pc ? `Mehrspieler Quest ${MPX[o.mehrspieler_quest] || "?"}, PC ${MPX[o.mehrspieler_pc] || "?"}` : "";
  const head = [o.fassung && FASSUNG[o.fassung], split || (o.mehrspieler && MP[o.mehrspieler]), o.aktueller && AKT[o.aktueller],
    o.crossplay === true ? "Crossplay Quest/PC" : o.crossplay === false ? "kein Crossplay Quest/PC" : "",
    o.zweitkauf === true ? "andere Fassung lohnt zusätzlich" : ""].filter(Boolean).join(" · ");
  const rows = [["Fazit", o.fazit], ["Fassung", o.fassung_grund], ["Technik Quest", o.technik_quest], ["Technik PC", o.technik_pc],
    ["Aktueller", o.aktueller_grund], ["Mehrspieler", o.mehrspieler_stand], ["Pflege", o.pflege], ["Umfang", o.umfang],
    ["Deutsch", o.deutsch === true || o.deutsch === false ? (o.deutsch ? "ja" : "nein") + (o.deutsch_grund ? ` (${o.deutsch_grund})` : "") : ""],
    ["Crossbuy", o.crossbuy_grund], ["Crossplay Quest/PC", o.crossplay_grund], ["Komfort", o.komfort], ["Warnungen", o.warnungen],
    ["Zweitkauf", o.zweitkauf === true || o.zweitkauf === false ? (o.zweitkauf ? "lohnt" : "lohnt nicht") + (o.zweitkauf_grund ? ` (${o.zweitkauf_grund})` : "") : ""]].filter(x => x[1]);
  const src = (o.quellen || []).filter(q => safeUrl(q.url)).map(q =>
    `<a href="${esc(q.url)}" target="_blank" rel="noopener noreferrer">${esc(q.titel || q.url.replace(/^https?:\/\/([^\/?#]+).*$/i, "$1"))}</a>${q.datum ? ` <span class="hint">${esc(q.datum)}</span>` : ""}`).join(" · ");
  // Recherche ist nicht gemessen: violett gestrichelt wie andere unsichere Werte
  return `<details class="op unsure" ${foldAttr("op-" + r.key, true)}><summary title="Aus Foren und Tests zusammengetragen, nicht vom Tool geprüft"><span class="ux">Recherche${o.stand ? ", " + esc(o.stand) : ""}:</span> ${esc(head || "Meinungen")}</summary>
    ${rows.map(([l, v]) => `<div class="small"><b>${l}:</b> ${esc(v)}</div>`).join("")}${src ? `<div class="small"><b>Quellen:</b> ${src}</div>` : ""}</details>`;
}

/* ---------------------------------------------------------------- Import */
/* Lesezeichen „Seite lesen“ (wie „Käufe lesen“ im eShopKompass): läuft in deinem Browser, wo du
   angemeldet bist und Prüfseiten wie die von Cloudflare schon bestanden hast.
   - Meta: Bestellseite, Transaktionen von Meta Pay oder Wunschliste; scrollt, bis alles geladen ist.
   - gg.deals: deine Wunschliste oder ab 0.9.9 deine Sammlung (mit dem Launcher je Spiel); weitere Seiten holt es
     mit kurzer Pause nach.
   Dann öffnet es dieses Tool mit den Daten im Adressteil hinter # (geht nicht übers Netz an einen
   Server). Das Tool übernimmt sie. Ausweg: „Als Datei sichern“. */
const META_HV = 10;
function metaHelper(tool){ return `(async()=>{
const gg=/(^|\\.)gg\\.deals$/.test(location.hostname);
if(!gg&&!/(^|\\.)meta\\.com$/.test(location.hostname)){alert("Bitte zuerst eine dieser Seiten öffnen, dann das Lesezeichen anklicken: angemeldet deine Meta-Bestellungen (meta.com/my/orders), die Transaktionen von Meta Pay, deine Wunschliste im Meta Store, deine Wunschliste oder deine Sammlung bei gg.deals.");return}
const coll=gg&&/collection/.test(location.pathname);
if(gg&&!coll&&!/wishlist/.test(location.pathname)){alert("Bitte deine Wunschliste oder deine Sammlung bei gg.deals öffnen (angemeldet oder über den Teilen-Link), dann das Lesezeichen anklicken.");return}
const box=document.createElement("div");box.style.cssText="position:fixed;z-index:2147483647;top:12px;right:12px;width:min(420px,90vw);background:#fff;color:#111;border:2px solid #24383b;border-radius:8px;padding:12px;font:14px sans-serif";box.textContent="VR-Navigator: lade alles …";document.body.appendChild(box);
const look=(b,main)=>{b.style.cssText="margin:0 8px 6px 0;padding:6px 12px;border-radius:6px;font:600 13px sans-serif;cursor:pointer;"+(main?"background:#24383b;color:#fff;border:1px solid #24383b":"background:#f3f4f1;color:#1b2224;border:1px solid #9aa3a1");return b};
const wait=t=>new Promise(r=>setTimeout(r,t));
let txt,msg,file;
if(gg){
const gl=a=>(a.getAttribute("href")||"").match(/\\/(game|pack|dlc|bundle)\\/([a-z0-9-]+)\\/?(?:[?#].*)?$/);
const card=a=>{let e=a;const s=gl(a)[2];while(e.parentElement&&e.parentElement!==d.body){const p=e.parentElement;if([...p.querySelectorAll("a[href]")].some(x=>{const m=gl(x);return m&&m[2]!==s}))break;e=p}return e};
const ctx=e=>[e.innerText||"",...[...e.querySelectorAll("[title],[alt],[aria-label],[data-original-title],svg,i,use")].map(x=>[x.getAttribute("title"),x.getAttribute("alt"),x.getAttribute("aria-label"),x.getAttribute("data-original-title"),x.getAttribute("href")||x.getAttribute("xlink:href"),x.getAttribute("class")].filter(Boolean).join(" "))].join(" | ").replace(/\\s+/g," ").slice(0,600);
const LX=/\\b(?:steam|gog(?:\\.com|[ -]?galaxy)?|epic(?:[ -]?games)?(?:[ -]?store)?|ubisoft(?:[ -]?connect)?|uplay|ea[ -]?app|origin|ea[ -]?play|battle[ .-]?net|blizzard|xbox|microsoft[ -]?store|amazon(?:[ -]?games)?|prime[ -]?gaming|itch(?:\\.io)?|humble|rockstar|oculus|meta[ -]?(?:quest|store))\\b/gi;
const slim=(t,n)=>{t=t.replace(/_/g," ").toLowerCase();if(n)t=t.split(n.toLowerCase()).join(" ");return [...new Set(t.match(LX)||[])].join(" | ")};
var d;const read=dd=>{d=dd;return [...dd.querySelectorAll("a[href]")].map(a=>{const m=gl(a);if(!m)return null;const it={kind:m[1],slug:m[2],name:(a.innerText||a.title||"").trim().replace(/\\s+/g," ").slice(0,200)};if(coll)it.ctx=slim(ctx(card(a)),it.name);return it}).filter(Boolean)};
let items=read(document);const base=location.href.split(/[?#]/)[0];
const last=Math.min(200,Math.max(1,...[...document.querySelectorAll("a[href*='page=']")].filter(a=>a.href.split("?")[0]===base).map(a=>+((a.href.match(/[?&]page=(\\d+)/)||[])[1]||1))));
const pages=[];for(let p=2;p<=last;p++){const u=new URL(location.href);u.searchParams.set("page",p);pages.push(u.href)}
let stop="";for(let i=0;i<pages.length&&!stop;i++){box.textContent="VR-Navigator: lese Seite "+(i+2)+" von "+(pages.length+1)+" …";await wait(1200);try{const r=await fetch(pages[i],{credentials:"include"});if(r.status===403||r.status===429){stop=" gg.deals hat bei Seite "+(i+2)+" abgelehnt ("+r.status+"), gelesen sind die Seiten davor; später noch einmal versuchen.";break}items=items.concat(read(new DOMParser().parseFromString(await r.text(),"text/html")))}catch(e){}}
const by={};items.forEach(x=>{const k=x.kind+":"+x.slug;if(!by[k])by[k]=x;else{if(!by[k].name&&x.name)by[k].name=x.name;if(x.ctx&&(by[k].ctx||"").length<x.ctx.length)by[k].ctx=x.ctx}});items=Object.values(by);
const games=items.filter(x=>x.kind==="game").length;
const found=(document.body.innerText.match(/we found\\s+([\\d.,]+)\\s+results?/i)||[])[1];
txt=JSON.stringify({kind:coll?"gg-sammlung":"gg-wunschliste",hv:${META_HV},at:new Date().toISOString(),page:location.pathname,pages:pages.length+1,shown:found?+found.replace(/[.,]/g,""):null,items});
msg="gg.deals-"+(coll?"Sammlung":"Wunschliste")+" gelesen: "+games+" Spiele"+(items.length>games?" und "+(items.length-games)+" Pakete oder DLC":"")+" auf "+(pages.length+1)+" Seiten. Der VR-Navigator übernimmt die Spiele"+(coll?" in die Sammlung PC.":".")+stop;file=coll?"gg-sammlung.json":"gg-wunschliste.json";
}else{
const wish=/wish/i.test(location.pathname)||/wunschliste|wishlist/i.test(document.title);
const boxes=()=>[document.scrollingElement||document.documentElement,...[...document.querySelectorAll("div,main,section,ul")].filter(e=>e.scrollHeight>e.clientHeight+50&&/(auto|scroll)/.test(getComputedStyle(e).overflowY))];
let h=0,same=0;for(let i=0;i<60&&same<3;i++){const bs=boxes();bs.forEach(e=>{e.scrollTop=e.scrollHeight});await wait(1200);const n=bs.reduce((a,e)=>a+e.scrollHeight,0)+document.querySelectorAll("a[href]").length;same=n===h?same+1:0;h=n;box.textContent="VR-Navigator: lade alles … ("+(i+1)+")"}
boxes().forEach(e=>{e.scrollTop=0});
const links=[...document.querySelectorAll("a[href]")].filter(a=>/\\/(experiences|order)\\//.test(a.href)).slice(0,3000).map(a=>({href:a.href,text:(a.innerText||a.getAttribute("aria-label")||(a.querySelector("img")||{}).alt||"").trim().slice(0,200)}));
txt=JSON.stringify({kind:wish?"meta-wunschliste":"meta-bestellungen",hv:${META_HV},at:new Date().toISOString(),page:location.pathname,links,text:document.body.innerText.slice(0,400000)});
msg=wish?"Wunschliste gelesen. Der VR-Navigator übernimmt sie.":"Seite gelesen. Der VR-Navigator erkennt die Käufe und übernimmt sie.";file=wish?"meta-wunschliste.json":"meta-bestellungen.json";
}
box.textContent="";const p=document.createElement("p");p.style.margin="0 0 8px";p.textContent=msg;
const go=look(document.createElement("button"),true);go.textContent="Im VR-Navigator übernehmen";go.onclick=()=>{window.open(${JSON.stringify(tool)}+"/#meta="+encodeURIComponent(txt),"_blank");box.remove()};
const f=look(document.createElement("button"));f.textContent="Als Datei sichern";f.onclick=()=>{const a=document.createElement("a");a.href=URL.createObjectURL(new Blob([txt],{type:"application/json"}));a.download=file;document.body.appendChild(a);a.click();a.remove()};
const b=look(document.createElement("button"));b.textContent="Schließen";b.onclick=()=>box.remove();
box.append(p,go,f,b);
})();`; }
const metaBm = () => "javascript:" + encodeURIComponent(metaHelper(location.origin));

const KINDS = {sheet: "Vergleichstabelle", playnite: "Playnite-Export", meta: "Meta-Käufe", metawish: "Meta-Wunschliste", ggwish: "gg.deals-Wunschliste", ggcoll: "gg.deals-Sammlung"};
/* Meta-Lesezeichen: Käufe und Wunschliste, beides ohne Datei */
function metaCard(){
  const p = V.prev.meta, lm = S.imports.meta, lw = S.imports.metawish, lg = S.imports.ggwish, lc = S.imports.ggcoll;
  const info = [lm && `Meta-Käufe ${day(lm.at)}`, lw && `Meta-Wunschliste ${day(lw.at)}`, lg && `gg.deals ${day(lg.at)}`, lc && `gg.deals-Sammlung ${day(lc.at)}`].filter(Boolean).join(", ") || "noch nie";
  // Wie die Browser-Helfer im eShopKompass (0.7.1): Knopf zum Ziehen, „Code kopieren“, Anleitung zum Aufklappen,
  // dann je Seite eine Zeile mit Link und Stand (violett: älter als eine Woche oder nie gelesen)
  const st = x => !x ? `<span class="warnc">noch nie</span>` : `<span class="${(Date.now() - new Date(x.at)) / 864e5 > 7 ? "warnc" : "ok"}">${esc(day(x.at))}</span>`;
  const a = (href, t) => `<a href="${href}" target="_blank" rel="noopener noreferrer">${t}</a>`;
  const rows = [[a("https://www.meta.com/my/orders/?order_type=digital_products&amp;timeFilter=ALL_TIME", "Meta-Bestellungen") + " oder " + a("https://accountscenter.meta.com/meta_pay_wallet/?tab=transactions", "Meta-Pay-Transaktionen"), st(lm), "Käufe"],
    [metaWishLink().replace("deine Wunschliste im Meta Store", "Meta-Wunschliste"), st(lw), "VR-Wünsche"],
    [a("https://gg.deals/wishlist/", "gg.deals-Wunschliste"), st(lg), "PC-Wünsche; der Server sieht dort nur die Prüfseite"],
    [a("https://gg.deals/collection/", "gg.deals-Sammlung"), st(lc), "Spiele aller Launcher für die Sammlung PC"]];
  return sub("imp-meta", "Lesezeichen: Meta und gg.deals", info, `
    <span class="bm-w"><a class="bm" href="${esc(metaBm())}" data-act="nobm" title="In die Lesezeichenleiste ziehen">⠿ <b>Seite lesen</b></a>
      <button data-act="bmcopy" title="Für ein von Hand angelegtes Lesezeichen, auch am Handy">Code kopieren</button></span>
    <details class="how" ${foldAttr("bmhow", true)}><summary class="hint">So legst du es an</summary><ul class="hint">
      <li>Am Computer: Lesezeichenleiste einblenden (Strg+Umschalt+B, am Mac ⌘+Umschalt+B) und den Knopf hineinziehen.</li>
      <li>Ohne Ziehen, auch am Handy: „Code kopieren“, ein beliebiges Lesezeichen anlegen, bearbeiten, „Seite lesen“ als Namen und den Code als Adresse einfügen.</li>
      <li>Ein älteres Lesezeichen „Meta lesen“ oder „Seite lesen“ vorher löschen.</li></ul></details>
    <p class="hint">Eine dieser Seiten angemeldet öffnen und das Lesezeichen anklicken. Es scrollt selbst, bis alles geladen ist, dann im Kasten oben rechts „Im VR-Navigator übernehmen“. Die Daten stehen nur in der Adresse hinter #.</p>
    <div class="scroll"><table class="mini-t"><tbody>${rows.map(([l, s, n]) => `<tr><td>${l}</td><td>${s}</td><td class="hint">${n}</td></tr>`).join("")}</tbody></table></div>
    ${p ? previewHtml(p) : ""}`, !!(lm || lw) && !p, "imp-meta");
}
// Die Seite der Wunschliste merkt sich das Tool beim ersten Lesen; davor die Startseite des Stores
function metaWishLink(){
  const page = S.imports?.metawish?.page || "";
  return /^\/(?:[a-z]{2}-[a-z]{2}\/)?experiences\/section\/\d+\/?$/.test(page)
    ? `<a href="https://www.meta.com${esc(page)}" target="_blank" rel="noopener noreferrer">deine Wunschliste im Meta Store</a>`
    : `<a href="https://www.meta.com/de-de/experiences/" target="_blank" rel="noopener noreferrer">deine Wunschliste im Meta Store</a> (im Store oben über dein Profil, „Wunschliste“)`;
}
/* Ein Feld für jede Datei: das Tool erkennt die Art selbst und zeigt erst eine Vorschau */
// Arten, die du im Importfeld von Hand wählen kannst, wenn die Erkennung danebenliegt
const FILE_KINDS = {sheet: "Vergleichstabelle", playnite: "Playnite-Export", ggwish: "gg.deals-Wunschliste (CSV)",
  meta: "Meta (Lesezeichen, Text)", opinions: "Meinungen"};
// Knopf „Vorschau“; solange der Server prüft, steht das da und ein zweiter Klick zählt nicht (0.11.56, V.busy in runImport)
const prevBtn = v => V.busy?.[v] === "preview" ? `<button disabled>prüft …</button><span class="hint" role="status">Große Dateien brauchen ein paar Sekunden.</span>`
  : `<button data-act="preview" data-v="${v}"${V.busy?.[v] ? " disabled" : ""}>Vorschau</button>`;
function fileCard(){
  const p = V.prev.file, last = ["sheet", "playnite", "ggwish"].map(k => S.imports[k] && `${KINDS[k]} ${day(S.imports[k].at)}`).filter(Boolean);
  return sub("imp-file", "Datei oder Text einlesen", last.join(", ") || "noch nie", `
    <p class="hint">Vergleichstabelle (CSV), Playnite-Export (CSV), eine gg.deals-Wunschliste (CSV), die Datei des Meta-Lesezeichens, kopierter Text deiner Meta-Bestellungen oder eine Meinungen-Datei aus der Recherche. Das Tool erkennt die Art am Aufbau und zeigt erst, was es übernehmen würde. Eine gewählte Datei prüft es sofort, eingefügten Text mit „Vorschau“.</p>
    <div class="bar"><input type="file" accept=".csv,.json,.txt,text/csv,application/json,text/plain" data-file="file" aria-label="Datei wählen">
      <label class="kind">Art <select id="kind-file">${[["auto", "erkennen"], ...Object.entries(FILE_KINDS)].map(([k, l]) => `<option value="${k}" ${V.kindFile === k ? "selected" : ""}>${l}</option>`).join("")}</select></label></div>
    <textarea id="txt-file" aria-label="Inhalt einfügen" placeholder="… oder Inhalt hier einfügen">${esc(V.txt?.file || "")}</textarea>
    <div class="bar">${prevBtn("file")}
      ${p && !p.error && !p.done ? `<button class="primary" data-act="apply" data-v="file"${V.busy?.file ? " disabled" : ""}>${V.busy?.file ? "wird übernommen …" : p.collection ? "Übernehmen" : p.n + " übernehmen"}</button>` : ""}</div>
    ${p ? previewHtml(p) : ""}
    ${playniteChecks()}`, !p && !V.txt?.file, "imp-file");
}
/* Retro-Sammlung: Dateinamen aus dem ROM-Ordner, erst als Vorschau. Die Ordnerwahl liest nur Namen. */
const RETRO_LINUX = `cd "/pfad/zu/ROMs"
find . -type f -not -path '*_zip/*' -not -path '*/saves/*' -printf '%P\\n' > ~/retro-liste.txt`;
const RETRO_WIN = `$r = "E:\\pfad\\zu\\ROMs"
Get-ChildItem $r -Recurse -File | Where-Object { $_.FullName -notmatch '_zip\\\\|\\\\saves\\\\' } | ForEach-Object { $_.FullName.Substring($r.Length + 1) } | Set-Content -Encoding utf8 "$HOME\\retro-liste.txt"`;
function retroCard(){
  const p = V.prev.retro, l = S.imports.retro;
  const info = l ? `${l.n} Spiele, ${day(l.at)}${l.gone ? `, ${l.gone} nicht mehr in der Liste` : ""}` : "noch nie";
  return sub("imp-retro", "Retro-Sammlung (ROM-Liste)", info, `
    <p class="hint">Wähl deinen ROM-Ordner. Der Browser gibt dem Tool nur Datei- und Ordnernamen und lädt keine Spiele hoch. Ordner, die auf „_zip“ enden, Spielstände und Beiwerk zählen nicht, Pfade speichert das Tool nicht. Jedes Spiel steht danach einmal je System in der Sammlung, mit Region und Sprache aus dem Dateinamen (No-Intro, Redump).</p>
    <div class="bar"><label class="btn quiet">ROM-Ordner wählen <input type="file" webkitdirectory multiple data-file="retrodir" class="vh"></label></div>
    <details class="op"><summary>Liste stattdessen per Befehl erstellen</summary>
      <p class="hint">Linux (Terminal), danach die Datei unten einfügen:</p><pre class="log">${esc(RETRO_LINUX)}</pre>
      <p class="hint">Windows (PowerShell):</p><pre class="log">${esc(RETRO_WIN)}</pre>
      <p class="hint">Auch eine CSV mit den Spalten „System“ und „Titel“ geht.</p></details>
    <textarea id="txt-retro" aria-label="Liste einfügen" placeholder="… oder die Liste hier einfügen">${esc(V.txt?.retro || "")}</textarea>
    <div class="bar">${prevBtn("retro")}
      ${p && !p.error && !p.done ? `<button class="primary" data-act="apply" data-v="retro"${V.busy?.retro ? " disabled" : ""}>${V.busy?.retro ? "wird übernommen …" : p.n + " übernehmen"}</button>` : ""}</div>
    ${p ? retroPreview(p) : ""}`, !p && !V.txt?.retro, "imp-retro");
}
/* LaunchBox-Datenbank (0.11.99): die ZIP-Datei von Hand, weil die Website automatische Abrufe von ZIP-Dateien ausschließt.
   Der Server liest sie im Hintergrund; der Stand steht in /api/betrieb und lädt solange alle drei Sekunden nach */
function lboxCard(){
  const l = V.betrieb?.launchbox || {}, busy = V.lboxUp || l.running;
  const info = V.lboxUp ? "wird hochgeladen …" : l.running ? "wird gelesen …" : l.at ? `${num(l.n)} Einträge, ${day(l.at)}` : "noch nie";
  return sub("imp-lbox", "Spielerzahlen: LaunchBox-Datenbank", info, `
    <p class="hint">Füllt die Höchstzahl der Spieler, wo keine andere Quelle eine nennt. LaunchBox sagt nicht, ob sie online oder an einem Gerät gilt; darum steht sie violett da. Einmal genügt, neuere Spiele kommen mit einer neueren Datei dazu.</p>
    <ol class="hint"><li><a href="${esc(safeUrl(l.url) || "#")}" target="_blank" rel="noopener noreferrer">Metadata.zip herunterladen</a> (rund 110 MB). Die Website erlaubt keine automatischen Abrufe dieser Datei, darum holst du sie im Browser.</li>
      <li>Die Datei hier wählen, ohne sie zu entpacken. Das Tool liest sie sofort und behält nur Namen, Jahr und Spielerzahl.</li></ol>
    <div class="bar">${busy ? `<span class="hint" role="status">${V.lboxUp ? "Wird hochgeladen …" : "Wird gelesen, das kann eine Minute dauern …"}</span>`
      : `<label class="btn quiet">Metadata.zip wählen <input type="file" accept=".zip,application/zip" data-file="lbox" class="vh"></label>`}</div>
    ${V.lboxErr || l.error ? `<p class="err">${esc(V.lboxErr || l.error)}</p>` : ""}`, !busy && !V.lboxErr && !l.error, "imp-lbox");
}
async function lboxUpload(f){
  V.lboxUp = true; V.lboxErr = ""; render();
  try{
    const [r, text] = await apiText("/api/launchbox", {method: "POST", headers: {"Content-Type": "application/zip"}, body: f});
    let j = {};
    try{ j = JSON.parse(text); }catch(e){ /* keine JSON-Antwort, etwa vom Proxy */ }
    if(j.gast) Zugang.abgelehnt(j.error);
    if(!r.ok) throw new Error(j.error || (r.status === 413 ? "Der Proxy vor dem Tool lässt so große Dateien nicht durch. Öffne das Tool dafür über seine IP-Adresse" : `Fehler ${r.status}`));
    V.lboxLief = true;
  }catch(e){ V.lboxErr = e.message; }
  V.lboxUp = false;
  render();
  await loadBetrieb(true);
}
// Nach dem Lesen Zustand und Sammlung neu holen, damit die Zahlen gleich dastehen
async function lboxFertig(){
  const l = V.betrieb?.launchbox;
  if(!V.lboxLief || !l || l.running) return;
  V.lboxLief = false;
  if(l.error) return;
  try{ S = await api("/api/state"); }catch(e){ return; }
  C = null; render(); toast("LaunchBox-Datei gelesen");
}
function retroPreview(p){
  if(p.error) return `<p class="err">${esc(p.error)}</p>`;
  const sy = Object.entries(p.systems || {}).map(([n, c]) => `${esc(n)} ${c}`).join(", ");
  const sk = p.skipped || {}, skip = [sk.archive && `${sk.archive} in Archiv-Ordnern`, sk.save && `${sk.save} Spielstände`, sk.extra && `${sk.extra} Beiwerk`].filter(Boolean).join(", ");
  const gone = p.gone_n ? `<p class="hint">Nicht mehr in der Liste (${p.gone_n}): ${p.gone.slice(0, 40).map(esc).join(", ")}${p.gone_n > 40 ? " …" : ""}. ${p.done ? "Im Reiter Sammlung übernimmst du den Stand oder behältst sie." : "Sie werden nicht gelöscht, sondern im Reiter Sammlung markiert."}</p>` : "";
  const unk = p.unknown_n ? `<p class="hint">Nicht erkannt (${p.unknown_n}): ${p.unknown.map(esc).join(", ")}${p.unknown_n > p.unknown.length ? " …" : ""}</p>` : "";
  // Deine Ordner-Listen (0.8.8): wie viele Zeilen passen, was nur in der Liste steht, was in der Liste fehlt
  const o = p.own, more = (l, n) => `${l.slice(0, 30).map(esc).join(", ")}${n > 30 ? " …" : ""}`;
  const own = o ? `<p class="hint">Deine Ordner-Listen (${o.systems.map(esc).join(", ")}): ${o.matched} von ${o.rows} Zeilen passen zu einer Datei. Titel und Genre daraus gelten zuerst.${o.extra_n ? ` Nur in der Liste, ohne Datei (${o.extra_n}): ${more(o.extra, o.extra_n)}.` : ""}${o.missing_n ? ` Datei da, aber nicht in der Liste (${o.missing_n}): ${more(o.missing, o.missing_n)}.` : ""}</p>` : "";
  const size = p.size ? ` Zusammen ${mb(p.size)}.` : "";
  if(p.done) return `<p class="ok">Retro-Liste übernommen: ${p.n} Spiele (${sy}), ${p.new} neu.</p>${own}${gone}`;
  return `<div class="prev"><b>Retro-Liste</b>: ${p.files} Dateien ergeben ${p.n} Spiele (${sy}), davon ${p.new} neu.${size}${skip ? ` Übersprungen: ${skip}.` : ""} Noch nichts gespeichert.${own}${unk}${gone}<ul>${p.entries.map(e =>
    `<li><span class="${e.known ? "" : "new"}">${esc(e.name)}</span> <span class="b">${esc(e.system)}</span> ${langBadge(e)}${e.files > 1 ? ` <span class="hint">${e.files} Dateien</span>` : ""}${e.known ? " · schon vorhanden" : ""}</li>`).join("")}</ul>${p.n > p.entries.length ? `<p class="hint">… und ${p.n - p.entries.length} weitere</p>` : ""}</div>`;
}
/* Konten: bei jedem Abgleich automatisch gelesen */
function accountsCard(){
  const se = S.settings || {};
  const on = [se.steam_id && "Steam", (se.gg_wish_set || se.gg_key_set) && "gg.deals", se.igdb_set && "IGDB", se.nexus_set && "Nexus Mods", se.itad_set && "IsThereAnyDeal", se.sgdb_set && "SteamGridDB", se.sharenite && "Sharenite"].filter(Boolean);
  return sub("konten", "Konten und Schlüssel", on.length ? on.join(", ") : "keins eingerichtet", `<form data-form="accounts" class="form acc" style="margin-top:8px">
      <label for="a-sid">SteamID oder Profil-Link</label><input type="text" id="a-sid" name="steam_id" value="${esc(se.steam_id || "")}" placeholder="https://steamcommunity.com/profiles/7656…">
      <label for="a-skey">Steam-Schlüssel</label><input type="password" id="a-skey" name="steam_key" autocomplete="off" placeholder="${se.steam_key_set ? "gespeichert, leer lassen zum Behalten" : "für den Besitz; Wunschliste geht auch ohne"}">
      ${se.steam_key_set ? `<span class="clr"><label><input type="checkbox" name="steam_clear"> Steam-Schlüssel löschen</label></span>` : ""}
      <span class="clr"><label><input type="checkbox" name="steam_wish"${se.steam_wish === false ? "" : " checked"}> Steam-Wunschliste lesen (aus, wenn du sie nicht pflegst und am PC gg.deals nutzt)</label></span>
      <label for="a-gw">gg.deals-Wunschliste</label><input type="password" id="a-gw" name="gg_wish" autocomplete="off" placeholder="${se.gg_wish_set ? "gespeichert, leer lassen zum Behalten" : "Link aus „Wunschliste teilen“"}">
      ${se.gg_wish_set ? `<span class="clr"><label><input type="checkbox" name="gg_wish_clear"> Link löschen</label></span>` : ""}
      <label for="a-gg">gg.deals-Schlüssel</label><input type="password" id="a-gg" name="gg_key" autocomplete="off" placeholder="${se.gg_key_set ? `gespeichert${se.gg_key_end ? " (…" + esc(se.gg_key_end) + ")" : ""}, leer lassen zum Behalten` : "für Händlerpreise; kostenlos auf gg.deals unter Einstellungen, API"}">
      ${se.gg_key_set ? `<span class="clr"><label><input type="checkbox" name="gg_clear"> gg.deals-Schlüssel löschen</label></span>` : ""}
      <label for="a-ii">IGDB Client-ID</label><input type="password" id="a-ii" name="igdb_id" autocomplete="off" placeholder="${se.igdb_set ? "gespeichert, leer lassen zum Behalten" : "derselbe Twitch-Schlüssel wie im eShopKompass"}">
      <label for="a-is">IGDB Secret</label><input type="password" id="a-is" name="igdb_secret" autocomplete="off" placeholder="${se.igdb_set ? "gespeichert, leer lassen zum Behalten" : "Client-Secret der Twitch-App"}">
      ${se.igdb_set ? `<span class="clr"><label><input type="checkbox" name="igdb_clear"> IGDB-Schlüssel löschen</label></span>` : ""}
      <label for="a-nx">Nexus-Mods-Schlüssel</label><input type="password" id="a-nx" name="nexus_key" autocomplete="off" placeholder="${se.nexus_set ? "gespeichert, leer lassen zum Behalten" : "persönlicher API-Schlüssel (nexusmods.com, Einstellungen, API Keys)"}">
      ${se.nexus_set ? `<span class="clr"><label><input type="checkbox" name="nexus_clear"> Nexus-Schlüssel löschen</label></span>` : ""}
      <label for="a-it">IsThereAnyDeal-Schlüssel</label><input type="password" id="a-it" name="itad_key" autocomplete="off" placeholder="${se.itad_set ? "gespeichert, leer lassen zum Behalten" : "API-Schlüssel deiner App (isthereanydeal.com, My Apps)"}">
      ${se.itad_set ? `<span class="clr"><label><input type="checkbox" name="itad_clear"> IsThereAnyDeal-Schlüssel löschen</label></span>` : ""}
      <label for="a-sg">SteamGridDB-Schlüssel</label><input type="password" id="a-sg" name="sgdb_key" autocomplete="off" placeholder="${se.sgdb_set ? "gespeichert, leer lassen zum Behalten" : "API-Schlüssel (steamgriddb.com, Einstellungen, API)"}">
      ${se.sgdb_set ? `<span class="clr"><label><input type="checkbox" name="sgdb_clear"> SteamGridDB-Schlüssel löschen</label></span>` : ""}
      <label for="a-sn">Sharenite-Profil</label><input type="text" id="a-sn" name="sharenite" value="${esc(se.sharenite || "")}" placeholder="https://www.sharenite.link/profiles/…/games">
      <span class="full"><button class="primary">Speichern</button> <span class="err" id="a-err"></span></span></form>
    <ul class="hint">
      <li><b>Steam:</b> Besitz, Wunschliste und Spielzeit mit genauen App-IDs; der Schlüssel ist kostenlos.</li>
      <li><b>gg.deals:</b> Händler- und Keyshop-Preise je Steam-App, dazu die geteilte Wunschliste.</li>
      <li><b>IGDB:</b> Spielinfos für alle Plattformen (Genre, Spieler, Wertung, Spielzeit).</li>
      <li><b>Nexus Mods:</b> Mods für PC-Spiele, etwa VR-Mods; geht auch ohne Schlüssel.</li>
      <li><b>IsThereAnyDeal:</b> Preise jedes offiziellen Ladens für die PC-Wunschliste.</li>
      <li><b>SteamGridDB:</b> Titelbilder für Spiele, die sonst gar kein Bild haben.</li>
      <li><b>Sharenite:</b> deine Playnite-Bibliothek aller Läden, wenn das Profil öffentlich ist.</li>
    </ul>
    <details class="how" ${foldAttr("keyhow", true)}><summary class="hint">Wo es die Schlüssel gibt und was sie tun</summary><ul class="hint">
      <li><b>Steam:</b> die Wunschliste lässt sich abschalten, dann zählt am PC nur gg.deals. Den Schlüssel gibt es kostenlos unter steamcommunity.com/dev/apikey (als Domain genügt „localhost“, Steam prüft sie nicht; den Schlüssel niemandem geben, widerrufen geht dort jederzeit); im Profil müssen die Spieldetails öffentlich sein. Ohne Schlüssel liest das Tool nur die Wunschliste. Neue Apps prüft es im Store auf VR (40 je Abgleich).</li>
      <li><b>gg.deals:</b> der Schlüssel holt Händlerpreise je Steam-App; die geteilte Wunschliste bringt Titel, die das Tool kennt oder als VR-App bei Steam findet.</li>
      <li><b>IGDB:</b> Client-ID und Secret einer kostenlosen Twitch-Entwickler-App (dev.twitch.tv, Anwendung registrieren); derselbe Schlüssel wie im eShopKompass geht.</li>
      <li><b>Nexus Mods:</b> mit dem persönlichen Schlüssel (im Nexus-Konto unter Einstellungen, API Keys) fragt das Tool als dein Konto mit eigenen Grenzen.</li>
      <li><b>IsThereAnyDeal:</b> in den Einzelheiten unter „Läden“ und in Jetzt, PC zum Bündeln nach Laden. Den Schlüssel gibt es kostenlos: auf isthereanydeal.com anmelden, unter My Apps eine App anlegen, den API-Schlüssel hier einfügen. Keyshops kommen weiter von gg.deals.</li>
      <li><b>SteamGridDB:</b> den Schlüssel gibt es kostenlos: auf steamgriddb.com anmelden (über Steam), unter Einstellungen, API einen Schlüssel erzeugen. Gefragt wird nur für Spiele ganz ohne Bild, und nur bei genau gleichem Namen; die Bilder gestalten Nutzer, sie stehen violett als „nur über den Namen zugeordnet“.</li>
      <li><b>Sharenite:</b> übernommen werden Spiele mit VR-Schlagwort, höchstens alle 20 Stunden.</li>
    </ul></details>
    <p class="hint">Steht ein Titel auf keiner Wunschliste mehr, die ihn geführt hat, fällt er von deiner; das steht im Protokoll. Schlüssel und Wunschlisten-Link bleiben auf deinem Server (settings.json im Datenordner), stehen nicht in der Sicherung und gehen nie an den Browser zurück.</p>`, on.length > 0, "konten");
}
function wishMoves(p){
  return [p.wish_added?.length && `Neu auf der Wunschliste: ${p.wish_added.map(esc).join(", ")}.`,
    p.wish_removed?.length && `Nicht mehr auf dieser Wunschliste und damit von deiner: ${p.wish_removed.map(esc).join(", ")}.`,
    p.unknown?.length && (p.pc_n != null
      ? `Noch kein VR-Titel im Tool (${p.unknown.length}): ${p.unknown.slice(0, 30).map(esc).join(", ")}${p.unknown.length > 30 ? " …" : ""}. Sie stehen auf der PC-Wunschliste; der nächste Abgleich fragt bei Steam, ob sie VR können.`
      : `Nicht zugeordnet (${p.unknown.length}): ${p.unknown.slice(0, 30).map(esc).join(", ")}${p.unknown.length > 30 ? " …" : ""}.`)]
    .filter(Boolean).map(x => `<p class="hint">${x}</p>`).join("");
}
function previewHtml(p){
  if(p.error) return `<p class="err">${esc(p.error)}</p>`;
  if(p.todo) return todoPreview(p);
  // Einfach gesagt (0.7.2): erst, was in die Sammlung kommt, dann was bleibt, dann die VR-Titel
  const pc = p.collection, sy = Object.entries(pc?.systems || {});
  const per = sy.length > 1 ? ` (${sy.map(([n, c]) => `${esc(n)} ${num(c)}`).join(", ")})` : sy.length ? ` (${esc(sy[0][0])})` : "";
  const col = !pc ? "" : (pc.n ? ` Für die Sammlung: ${num(pc.n)} Spiele${per}, ${pc.new === pc.n ? "alle neu" : `davon ${num(pc.new)} neu`}.${pc.kept ? ` Deine anderen ${num(pc.kept)} Spiele bleiben, wie sie sind.` : ""}`
    : ` Die Sammlung bleibt, wie sie ist${pc.kept ? ` (${num(pc.kept)} Spiele)` : ""}.`) +
    (pc?.ps ? ` ${num(pc.ps)} PlayStation-Spiele bleiben draußen (sie kommen später aus dem ROM-Ordner).` : "");
  const diff = pc?.diff ? playniteDiff(pc.diff, p.done) : "";
  // Playnite: die erste Zahl zählt nur VR-Titel für Sammlung (VR) und Wunschliste
  const found = pc ? (p.n ? ` VR-Titel: ${p.n}, davon ${p.new} neu.` : " VR-Titel: keine darin.")
    : p.attach ? `${num(p.n)} ${p.n === 1 ? "Spiel" : "Spiele"} im Tool gefunden, ${p.n === 1 ? "es bekommt" : "sie bekommen"} beim Übernehmen diese Meinung${p.had ? ` (bei ${num(p.had)} ersetzt sie die bisherige)` : ""}.${p.unknown ? ` ${num(p.unknown)} nicht zugeordnet (kein passender Titel im Tool).` : ""}`
    : `${p.n} erkannt, davon ${p.new} neu.`;
  // gg.deals (0.8.7): erst die ganze PC-Wunschliste, dann wie viele davon VR-Titel im Tool sind
  const gg = p.pc_n != null ? ` ${num(p.pc_n)} Einträge für die PC-Wunschliste (${[`${num(p.pc_n - (p.pc_kinds?.pack || 0) - (p.pc_kinds?.dlc || 0))} Spiele`, p.pc_kinds?.pack && `${num(p.pc_kinds.pack)} Pakete`, p.pc_kinds?.dlc && `${num(p.pc_kinds.dlc)} DLC`].filter(Boolean).join(", ")}), davon ${num(p.n - (p.unknown?.length || 0))} VR-Titel im Tool.` : "";
  // gg.deals-Sammlung (0.9.9): wie viele Spiele, wie viele davon neu für die Sammlung PC, je Launcher
  const gc = p.ggc, gcs = gc ? Object.entries(gc.stores || {}).sort((a, b) => b[1] - a[1]).map(([k, v]) => `${k === "?" ? "ohne Launcher" : esc(k)} ${num(v)}`).join(", ") : "";
  if(gc){
    const head = `${num(gc.n)} Spiele (${gcs}). ${gc.fresh ? `${num(gc.fresh)} davon kennt die Sammlung PC noch nicht` : "Alle stehen schon in der Sammlung PC"}${gc.gone ? `, ${num(gc.gone)} nicht mehr in der gg.deals-Sammlung` : ""}.${gc.console ? ` ${num(gc.console)} Konsolenspiele (etwa „(PS4)“ im Namen) gehören nicht in die Sammlung PC und bleiben draußen.` : ""}`;
    const li = e => `<li><span class="${e.known ? "" : "new"}">${esc(e.name)}</span>${e.known ? " · schon in der Sammlung" : ` · ${e.store ? esc(e.store) : "Launcher unbekannt"}`}</li>`;
    return p.done ? `<p class="ok">gg.deals-Sammlung übernommen: ${head}</p><details class="prev"><summary class="hint">Was gelesen wurde</summary><ul>${p.entries.slice(0, 600).map(li).join("")}</ul></details>`
      : `<div class="prev"><b>gg.deals-Sammlung:</b> ${head} Noch nichts gespeichert. <span class="hint">${esc(p.note || "")}</span><ul>${p.entries.slice(0, 300).map(li).join("")}</ul></div>`;
  }
  const mark = e => p.attach ? " · Meinung gespeichert" : p.pc_n != null ? (e.known ? " · VR-Titel" : " · PC") : e.known ? " · war schon da" : " · neu";
  const done = p.attach ? ` ${num(p.n)} ${p.n === 1 ? "Spiel hat" : "Spiele haben"} jetzt eine Meinung.${p.unknown ? ` ${num(p.unknown)} nicht zugeordnet (kein passender Titel im Tool).` : ""}`
    : ` ${p.n} erkannt, ${p.new} neu angelegt.`;
  if(p.done) return `<p class="ok">${p.what ? esc(p.what) + " übernommen" : "Übernommen"}${pc || gg ? "." : ":"}${pc ? `${col}${found}` : gg || done}</p>` + diff + wishMoves(p) + (p.entries?.length ? `<details class="prev"><summary class="hint">Was übernommen wurde</summary><ul>${p.entries.slice(0, 600).map(e =>
    `<li><span class="${e.known ? "" : "new"}">${esc(e.name)}</span>${e.price != null ? ` ${eur(e.price)}` : ""}${mark(e)}</li>`).join("")}</ul></details>` : "");
  return `<div class="prev">${p.what ? `<b>${esc(p.what)}</b>${p.kind ? ` <span class="hint">(${p.guess ? "geraten, unter „Art“ änderbar" : "erkannt"})</span>` : ""}${pc ? "." : ":"} ` : ""}${pc ? `${col}${found}`.trim() : found} Noch nichts gespeichert.${p.note ? ` <span class="hint">${esc(p.note)}</span>` : ""}${diff}<ul>${p.entries.slice(0, 300).map(e =>
    `<li><span class="${e.known ? "" : "new"}">${esc(e.name)}</span>${e.meta_id ? ` <span class="b">Meta-ID</span>` : ""}${e.steam_appid ? ` <span class="b${e.steam_sure === false ? " warn" : ""}">Steam ${esc(e.steam_appid)}${e.steam_sure === false ? " ungeprüft" : ""}</span>` : ""}${e.price != null ? ` ${eur(e.price)}` : ""}${p.attach ? (e.had ? " · ersetzt die bisherige Meinung" : " · bekommt eine Meinung") : e.known ? " · schon vorhanden" : ""}</li>`).join("")}</ul></div>`;
}
/* 0.11.53: Vergleich mit dem vorigen Playnite-Export. Gelöscht wird nichts; was fehlt, steht danach unter „Zu erledigen“ */
function playniteDiff(d, done){
  const at = x => [x.sys !== "PC" && x.sys, x.store].filter(Boolean).join(", ");
  const part = (f, title, text) => !d[f + "_n"] ? "" : `<details class="prev"><summary class="hint">${title}: ${num(d[f + "_n"])}</summary><ul>${d[f].map(x => `<li><span>${esc(x.name)}</span>${text ? text(x) : at(x) ? ` · ${esc(at(x))}` : ""}</li>`).join("")}</ul>${d[f + "_n"] > d[f].length ? `<p class="hint">… und ${num(d[f + "_n"] - d[f].length)} weitere</p>` : ""}</details>`;
  const absent = d.absent.map(x => `<p class="hint"><span class="b warn">prüfen</span> ${x.n === x.of ? `${esc(x.store || "Ohne Launcher")} fehlt in diesem Export ganz (${num(x.of)} Spiele)` : `Von ${esc(x.store || "Spielen ohne Launcher")} fehlen ${num(x.n)} von ${num(x.of)} Spielen`}. Vermutlich war der Launcher in Playnite nicht verbunden; die Spiele bleiben, wie sie sind.</p>`).join("");
  if(d.first) return "";
  const any = ["new", "moved", "changed", "gone", "account"].some(f => d[f + "_n"]);
  return `<div class="pndiff"><p class="hint"><b>Gegenüber dem Export${d.prev ? ` vom ${day(d.prev)}` : " davor"}${any ? ":" : ": nichts geändert."}</b>${any ? " Playnite füllt nur Lücken, gelöscht wird nichts." : ""}</p>${absent}
    ${part("new", "Neu")}
    ${part("gone", done ? "Nicht mehr enthalten, jetzt unter „Zu erledigen“" : "Nicht mehr enthalten, kommen unter „Zu erledigen“")}
    ${part("moved", "Anderer Launcher oder andere Kennung, Mein Stand und Entscheidungen ziehen mit", x => x.same ? ` · ${esc(x.store || "neue Kennung")}` : ` · ${esc(x.was || "ohne Launcher")} zu ${esc(x.store || "ohne Launcher")}`)}
    ${part("changed", "Angaben geändert", x => ` · ${esc(x.what.join(", "))}${x.was ? ` (vorher „${esc(x.was)}“)` : ""}`)}
    ${part("account", "Fehlen im Export, stehen aber in deinem Steam-Konto und bleiben")}</div>`;
}
/* Prüfbericht je Launcher (0.11.53): letzter Playnite-Export gegen Steam-Konto oder gg.deals-Sammlung */
function playniteChecks(){
  const cs = S.playnite?.checks || [];
  if(!cs.length) return "";
  const li = (xs, n) => `<ul>${xs.map(x => `<li>${esc(x)}</li>`).join("")}</ul>${n > xs.length ? `<p class="hint">… und ${num(n - xs.length)} weitere</p>` : ""}`;
  return `<details class="how" ${foldAttr("pncheck", true)}><summary class="hint">Prüfbericht je Launcher, Playnite-Export vom ${day(S.playnite.at)}</summary>
    <p class="hint">Vergleicht den letzten Export mit deinem Steam-Konto (über die App-ID) und deiner gg.deals-Sammlung (über den Namen). Nur zum Nachsehen, es ändert nichts.</p>
    ${cs.map(c => `<p class="hint"><b>${esc(c.store)}</b>: Playnite ${num(c.n)}, ${esc(c.src)} ${num(c.other)}, in beiden ${num(c.both)}</p>
      ${c.only_n ? `<details class="prev"><summary class="hint">nur in Playnite: ${num(c.only_n)}</summary>${li(c.only, c.only_n)}</details>` : ""}
      ${c.missing_n ? `<details class="prev"><summary class="hint">nur ${c.src === "gg.deals" ? "bei gg.deals" : "im Steam-Konto"}: ${num(c.missing_n)}</summary>${li(c.missing, c.missing_n)}</details>` : ""}`).join("")}</details>`;
}
// Antwort auf einen Auftrag aus „Zu erledigen“ (0.10.24): je Eintrag, was das Tool damit tut, und was liegen bleibt
function todoPreview(p){
  const li = e => `<li><span>${esc(e.name)}</span> · ${esc(e.what)}${e.grund ? ` <span class="hint">(${esc(e.grund)})</span>` : ""}${(e.quellen || []).filter(safeUrl).map((u, i) => ` <a href="${esc(u)}" target="_blank" rel="noopener noreferrer">Quelle${e.quellen.length > 1 ? " " + (i + 1) : ""}</a>`).join("")}</li>`;
  const sk = p.skipped?.length ? `<p class="hint">Bleibt offen (${num(p.skipped.length)}): ${p.skipped.slice(0, 40).map(esc).join(", ")}${p.skipped.length > 40 ? " …" : ""}.</p>` : "";
  const tp = Object.entries(p.tipps || {}), tips = tp.length ? `<p class="hint">Mögliche neue Quellen laut Recherche:</p><ul>${tp.map(([h, t]) => `<li>${esc(h)}${t.grund ? ` <span class="hint">(${esc(t.grund)})</span>` : ""}</li>`).join("")}</ul>` : "";
  if(p.done) return `<p class="ok">${esc(p.what)} übernommen: ${num(p.n)} ${p.n === 1 ? "Eintrag" : "Einträge"} erledigt.${p.note ? " " + esc(p.note) + "." : ""}</p>${sk}${tips}` +
    (p.entries?.length ? `<details class="prev"><summary class="hint">Was übernommen wurde</summary><ul>${p.entries.map(li).join("")}</ul></details>` : "");
  return `<div class="prev"><b>${esc(p.what)}:</b> ${p.n ? `${num(p.n)} ${p.n === 1 ? "Eintrag passt" : "Einträge passen"} zu offenen Punkten, beim Übernehmen geschieht das:` : "Keine Antwort passt zu einem offenen Punkt."} Noch nichts gespeichert.${sk}<ul>${p.entries.map(li).join("")}</ul>${tips}</div>`;
}
/* ---------------------------------------------------------------- Bearbeiten */
/* Herkunft eines Titels, etwa „Vergleichstabelle, Zeile 128 (21.10.2026)“; vermutet heißt: aus
   der Zeit vor 0.3.4, abgeleitet aus Besitz, Wunschquellen und Importzeitpunkt */
const originText = r => (r.origin || []).map(o => `${esc(o.label)}${o.detail ? ", " + esc(o.detail) : ""}${o.at ? " (" + day(o.at) + ")" : ""}${o.guess ? " (vermutet)" : ""}`).join(" · ");
/* Inhalt eines Bundles: je Spiel ein Feld für Name oder Link, „+“ fügt eines an */
const bundleField = v => `<input type="text" name="contains" value="${esc(v)}" placeholder="Name oder Link (Meta, QuestStoreDB, VRDB, Steam)" aria-label="Spiel im Bundle">`;
function bundleEdit(r){
  const items = (r.contains || []).map(x => x.name);
  return `<details class="op" ${r.bundle || items.length ? "open" : ""}><summary>${r.bundle || items.length ? "Inhalt des Bundles" : "Ist das ein Bundle? Inhalt eintragen"}</summary>
    <div class="bundle" id="f-bundle">${(items.length ? items : [""]).map(bundleField).join("")}</div>
    <button type="button" data-act="bundleadd" title="Weiteres Spiel im Bundle">+ Spiel</button>
    <p class="hint">Jedes Spiel wird ein eigener Titel, mit dem Bundle als Herkunft. Besitzt du das Bundle, besitzt du die Spiele darin.</p></details>`;
}
function openEdit(key){
  const r = S.library.concat(S.wishlist, (S.todo || []).map(x => x.row)).find(x => x.key === key);
  if(!r) return;
  // Eigene Angabe oder „automatisch“: dann gilt VRDB, sonst deine Tabelle, sonst die Recherche
  const cb = r.crossbuy_hand === true ? "yes" : r.crossbuy_hand === false ? "no" : "";
  const auto = r.crossbuy != null && r.crossbuy_src !== "Hand" ? `automatisch (${r.crossbuy ? "ja" : "nein"} laut ${r.crossbuy_src})` : "automatisch (unbekannt)";
  $("edit").innerHTML = `<form method="dialog" data-form="edit" data-k="${esc(key)}"><h2>${esc(r.name)}</h2>
    <div class="form">
      <label for="f-name">Name</label><input type="text" id="f-name" name="name" value="${esc(r.name)}" required>
      <label for="f-meta">Meta-ID</label><input type="text" id="f-meta" name="meta_id" value="${esc(r.meta_id)}" inputmode="numeric" placeholder="Zahl oder Link (Meta, QuestStoreDB, VRDB)">
      <label for="f-steam">Steam-App-ID</label><input type="text" id="f-steam" name="steam_appid" value="${esc(r.steam_appid)}" inputmode="numeric">
      <label for="f-cb">Crossbuy</label><select id="f-cb" name="crossbuy"><option value="">${esc(auto)}</option><option value="yes" ${cb === "yes" ? "selected" : ""}>ja (von Hand)</option><option value="no" ${cb === "no" ? "selected" : ""}>nein (von Hand)</option></select>
      <span class="full"><label><input type="checkbox" name="wish" ${r.wish ? "checked" : ""}> auf der Wunschliste</label>
        <label><input type="checkbox" name="owned_meta" ${r.where === "meta" || r.where === "beide" ? "checked" : ""}> besitze ich bei Meta</label>
        <label><input type="checkbox" name="owned_pc" ${r.where === "pc" || r.where === "beide" ? "checked" : ""}> besitze ich am PC</label></span>
      <label class="full" for="f-note">Notiz, etwa Meinungen von Reddit mit Link</label>
      <textarea class="full" id="f-note" name="note">${esc(r.note)}</textarea>
    </div>
    ${bundleEdit(r)}
    <p class="hint">Trägt ein anderer Titel dieselbe ID, werden beide zusammengeführt.</p>
    ${r.origin?.length ? `<p class="hint">Herkunft: ${originText(r)}</p>` : ""}
    <p class="err" id="f-err"></p>
    <div class="actions"><button type="button" class="danger" data-act="del" data-k="${esc(key)}">Löschen</button><span class="sp"></span>
      <button type="button" data-act="close">Abbrechen</button><button class="primary" value="save">Speichern</button></div></form>`;
  $("edit").showModal();
}
