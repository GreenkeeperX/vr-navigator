"use strict";
/* Einstellungen: Störungen aufs Handy, über einen eigenen ntfy-Server (0.11.94). Was gemeldet wird, steht in app/melden.py */
const MELDEN_HILFE = "https://github.com/GreenkeeperX/vr-navigator/blob/main/docs/benachrichtigungen.md";
const MELDEN_ARTEN = [["sicherung", "Sicherung: seit drei Tagen keine neue, oder der Wiederherstellungstest schlug fehl"],
  ["speicher", "Speicher: weniger als 1 GB frei, oder der Datenordner ist nicht beschreibbar"], ["abgleich", "Abgleich: seit zwei Tagen keiner vollständig, obwohl der Zeitplan an ist"],
  ["quelle", "Quelle: liefert seit einer Woche nichts mehr, davor schon"]];
function meldenCard(){
  const m = V.betrieb?.melden;
  if(!m) return card("melden", "Benachrichtigungen", V.betrieb ? "nicht geladen" : "lädt …", "", true);
  const l = m.letzte, bad = l?.fehler;
  const info = m.an ? bad ? marke("bad", "kommen nicht an") : marke("ok", "an") : "aus";
  return card("melden", "Benachrichtigungen", info, `<p class="hint">Meldet Störungen über deinen eigenen ntfy-Server aufs Handy, jede einmal. Wie du ntfy und das Handy einrichtest, steht in der <a href="${MELDEN_HILFE}" target="_blank" rel="noopener noreferrer">Anleitung</a>.</p>
    <form data-form="melden" class="form acc">
      <span class="full"><label><input type="checkbox" name="an"${m.an ? " checked" : ""}> <b>Benachrichtigungen einschalten</b></label></span>
      <label for="m-srv">Adresse von ntfy</label><input type="text" id="m-srv" name="server" value="${esc(m.server)}" placeholder="https://ntfy.beispiel.de" inputmode="url" autocapitalize="none" spellcheck="false">
      <label for="m-kan">Kanal</label><input type="text" id="m-kan" name="kanal" value="${esc(m.kanal || "vr-navigator")}" maxlength="64" autocapitalize="none" spellcheck="false">
      <label for="m-tok">Token</label><input type="password" id="m-tok" name="token" autocomplete="off" placeholder="${m.token ? "gespeichert, leer lassen zum Behalten" : "tk_…"}">
      ${m.token ? `<span class="clr"><label><input type="checkbox" name="token_weg"> Token löschen${m.gemeinsam && !m.eigen ? ", für alle Tools" : ""}</label></span>` : ""}
      ${m.gemeinsam ? `<span class="full"><label><input type="checkbox" name="eigen"${m.eigen ? " checked" : ""}> Eigene Adresse und eigenes Token nur für den VR-Navigator</label></span>
      <p class="hint full">Ohne diesen Haken gelten Adresse und Token für alle Tools mit der gemeinsamen Geräteliste.${m.darf ? "" : " Ändern kann sie dann nur ein freigeschaltetes Gerät, dieser Browser ist keins."}</p>` : ""}
      <label for="m-adr">Adresse des VR-Navigators</label><input type="text" id="m-adr" name="adresse" value="${esc(m.adresse || location.origin)}" inputmode="url" autocapitalize="none" spellcheck="false" title="Öffnet sich, wenn du eine Nachricht antippst">
      <div class="full mld" role="group" aria-label="Was gemeldet wird"><b>Was gemeldet wird</b>${MELDEN_ARTEN.map(([k, t]) => `<label><input type="checkbox" name="${k}"${m[k] === false ? "" : " checked"}> ${t}</label>`).join("")}</div>
      <span class="full"><label><input type="checkbox" name="nacht"${m.nacht ? " checked" : ""}> Nachts still, 22 bis 8 Uhr; was dann noch besteht, kommt am Morgen</label></span>
      <div class="bar slim full"><button class="primary">Speichern</button><button data-test="1">Speichern und Testnachricht senden</button> <span class="err" id="m-err"></span></div></form>
    ${l ? `<p class="hint" style="overflow-wrap:anywhere">Zuletzt ${when(l.at)}: „${esc(l.titel)}“ ${bad ? `<span class="err">nicht angekommen. ${esc(bad)}</span>` : `<span class="ok">an ntfy übergeben</span>`}</p>` : ""}`, true);
}
async function meldenSubmit(f, test){
  const body = {an: f.an.checked, nacht: f.nacht.checked, zone: Intl.DateTimeFormat().resolvedOptions().timeZone || ""};
  for(const [k] of MELDEN_ARTEN) body[k] = f[k].checked;
  for(const k of ["server", "kanal", "token", "adresse"]) body[k] = f[k].value.trim();
  if(f.eigen) body.eigen = f.eigen.checked;
  if(f.token_weg?.checked && !body.token) body.token_weg = true;
  const knoepfe = [...f.querySelectorAll("button")];
  knoepfe.forEach(b => { b.disabled = true; });
  let gespeichert = false;
  try{
    V.betrieb.melden = await api("/api/melden", body);
    gespeichert = true;
    if(test) V.betrieb.melden = await api("/api/melden/test", {});
    toast(test ? "Testnachricht an ntfy übergeben" : "Gespeichert");
  }catch(e){
    if(!gespeichert){            // Eingabe abgelehnt: das Getippte bleibt stehen
      knoepfe.forEach(b => { b.disabled = false; });
      failed(e, t => { f.querySelector(".err").textContent = t; });
      return;
    }
    failed(e);
    await loadBetrieb(true);     // der Grund steht dann unter „Zuletzt“
  }
  if(V.tab === "settings") render();
}
