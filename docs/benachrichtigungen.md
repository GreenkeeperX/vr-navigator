# Benachrichtigungen einrichten

Der VR-Navigator meldet Störungen (ab 0.11.94) über einen eigenen [ntfy](https://ntfy.sh)-Server. Das Handy holt sie dort mit der ntfy-App ab. Es
ist kein Port nach außen nötig; unterwegs geht der Weg über dein VPN. Ein ntfy-Server reicht für mehrere Tools, jedes bekommt einen eigenen
Kanal. Läuft er schon für ein anderes Tool, abonnierst du am Handy nur noch den Kanal `vr-navigator` und machst bei [Schritt 5](#5-vr-navigator)
weiter; das Token darf dasselbe sein.

## 1. ntfy starten

In Portainer unter *Stacks → Add stack* einfügen und `NTFY_BASE_URL` anpassen:

```yaml
services:
  ntfy:
    image: binwiederhier/ntfy:latest
    container_name: ntfy
    command: serve
    restart: unless-stopped
    read_only: true
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    tmpfs:
      - /tmp
    ports:
      - "8795:8080"
    environment:
      # Genau die Adresse, die auch das Handy benutzt
      NTFY_BASE_URL: "http://<server>:8795"
      NTFY_LISTEN_HTTP: ":8080"
      NTFY_CACHE_FILE: /var/lib/ntfy/cache.db
      # So lange wartet eine Nachricht, bis das Handy wieder verbunden ist (7 Tage)
      NTFY_CACHE_DURATION: "168h"
      NTFY_AUTH_FILE: /var/lib/ntfy/auth.db
      NTFY_AUTH_DEFAULT_ACCESS: deny-all
      NTFY_ENABLE_LOGIN: "true"
      # Nur hinter Nginx Proxy Manager:
      # NTFY_BEHIND_PROXY: "true"
      # Nur für das iPhone, siehe unten:
      # NTFY_UPSTREAM_BASE_URL: "https://ntfy.sh"
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O - http://127.0.0.1:8080/v1/health | grep -q true"]
      interval: 60s
      timeout: 5s
      start_period: 10s
    volumes:
      - ntfy-daten:/var/lib/ntfy

volumes:
  ntfy-daten:
```

Mit Nginx Proxy Manager: einen *Proxy Host* auf Port 8795 anlegen, *Websockets Support* einschalten und die `https://`-Adresse als
`NTFY_BASE_URL` eintragen. Ohne HTTPS gehen Passwort und Nachrichten im Heimnetz unverschlüsselt über die Leitung.

## 2. Zugänge anlegen

In Portainer den Container `ntfy` öffnen, *Console → Connect* (`/bin/sh`), dann:

```sh
ntfy user add handy                   # fragt nach einem Passwort
ntfy access handy '*' read-only       # das Handy darf nur lesen
ntfy user add tools                   # fragt nach einem Passwort
ntfy access tools '*' write-only      # die Tools dürfen nur senden
ntfy token add tools                  # zeigt das Token (tk_…) für den VR-Navigator
```

## 3. Handy

Die ntfy-App installieren. In den Einstellungen der App den eigenen Server als Standard eintragen und den Zugang `handy` hinterlegen. Dann den
Kanal `vr-navigator` abonnieren.

- **Android:** Mit eigenem Server hält die App eine Verbindung offen und braucht keinen fremden Dienst. Die Akku-Optimierung für ntfy
  abschalten, sonst kommen Nachrichten verspätet.
- **iPhone:** Apple lässt keine dauerhafte Verbindung zu. Mit `NTFY_UPSTREAM_BASE_URL` schickt dein Server für jede Nachricht einen Anstoß über
  ntfy.sh und Apple, ohne den Inhalt; den holt das iPhone dann bei dir ab. Ohne diese Zeile kann es Stunden dauern.

## 4. Unterwegs: VPN nur für das Heimnetz

Damit das Handy den Server auch unterwegs erreicht, bleibt das VPN an, leitet aber nur Adressen im Heimnetz um. In der WireGuard-App im Tunnel unter
*Peer → Erlaubte IPs* statt `0.0.0.0/0` nur das eigene Heimnetz eintragen (etwa `<Heimnetz>/24`) und, falls du den Server über einen Namen
aufrufst, dafür sorgen, dass das Handy diesen Namen auflösen kann.

- **Android:** *Einstellungen → VPN → WireGuard → Durchgehend aktives VPN*. „Verbindungen ohne VPN blockieren“ bleibt aus. Es kann immer nur
  ein VPN aktiv sein.
- **iPhone:** im Tunnel *Bei Bedarf* für Mobilfunk und WLAN einschalten und das eigene WLAN ausnehmen.

Ohne Verbindung geht nichts verloren: Die Nachricht wartet bis zu 7 Tage auf dem Server.

## Ein Zugang für alle Tools

Ist die [gemeinsame Geräteliste](../README.md#ein-gerät-alle-tools) eingehängt, liegen Adresse und Token ab 0.11.97 dort in `ntfy.json`. Du trägst
sie einmal ein, und jedes Tool, das diese Ablage kennt, benutzt sie.

- **Je Tool bleiben:** ein und aus, Kanal, Auswahl der Meldungen und die Adresse zum Antippen.
- **Ausnahme:** Mit dem Haken *Eigene Adresse und eigenes Token nur für den VR-Navigator* bleibt der Zugang hier. Er ist von selbst gesetzt, wenn
  hier schon ein anderer eingetragen war.
- **Ändern kann den gemeinsamen Zugang nur ein freigeschaltetes Gerät,** auch wenn der Gast-Modus aus ist. Sonst könnte jeder im Heimnetz die
  Nachrichten aller Tools umleiten. Hast du ihn zuerst im VR-Navigator eingetragen, speichere dort einmal an einem solchen Gerät, dann gilt er für alle.
- **Eine neue Adresse** verlangt auch das Token neu.
- **Fehlt der Ordner,** gilt die letzte Kopie im VR-Navigator weiter.

## 5. VR-Navigator

Unter *Einstellungen → Benachrichtigungen* Adresse, Kanal und Token eintragen, *Benachrichtigungen einschalten* anhaken und *Speichern und Testnachricht
senden* drücken. Läuft ntfy im selben Docker-Netz, geht als Adresse auch `http://ntfy:8080`. Antippen einer Nachricht öffnet die Statuskarte unter der
eingetragenen Adresse des VR-Navigators.

Was gemeldet wird, wählst du dort je Art:

| Art | Wann |
|---|---|
| Sicherung | die letzte ist älter als drei Tage, oder der monatliche Wiederherstellungstest schlug fehl |
| Speicher | weniger als 1 GB frei, wieder in Ordnung ab 2 GB; oder der Datenordner ist nicht beschreibbar. Teilen sich mehrere Tools die Platte, reicht der Haken in einem davon |
| Abgleich | seit zwei Tagen lief keiner vollständig durch, obwohl der Zeitplan an ist. Bei einem Abstand über 24 Stunden gilt das Doppelte des Abstands |
| Quelle | eine Quelle lieferte früher Daten, seit sieben Tagen aber keine mehr, bei mindestens drei vergeblichen Läufen |

Einzelne Fehlschläge, ein abgebrochener Lauf und ruhende Server melden sich nicht, denn meist hilft schon der nächste Lauf; sie stehen nur unter *Status*. Das Tool sieht jede halbe Stunde nach und meldet jede
Störung einmal, mehrere zusammen; ist sie behoben und kommt wieder, meldet sie sich erneut. Nachts von 22 bis 8 Uhr bleibt es still, abschaltbar. Es gilt
die Zeitzone des Browsers, in dem du zuletzt gespeichert hast. Kommt eine Nachricht nicht an, steht der Grund in den Einstellungen, und die nächste
Runde versucht es wieder.

Steht der Container still, kommt auch keine Nachricht: Das Tool kann sich nicht selbst als ausgefallen melden.

Einstellungen und Token liegen in `melden.json` im Datenordner, nicht in der Sicherung. Nach einem Umzug trägst du sie neu ein;
der gemeinsame Zugang bleibt im Volume `geraete`.
