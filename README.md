# Samsung MDC Controller

Kleines, abhängigkeitsfreies Python-Werkzeug, um Samsung-Signage-Displays (getestet am **QB13R-T**) über das Netzwerk per **MDC-Protokoll** (TCP, Port 1515) zu steuern – ohne Samsungs „MDC Unified“-Programm und ohne Fernbedienung.

Typischer Anlass: Das Touch-Display wurde falsch eingestellt (z. B. Touch auf USB umgestellt), die Fernbedienung ist weg, und das Display soll **zurückgesetzt** werden.

*English summary: a tiny, dependency-free Python tool that talks to Samsung signage displays via the MDC protocol over TCP port 1515. It can reset the display, switch the input source, query/unlock locks, and power it on/off. Run `python mdc_tool.py` for a small local web UI, or use the CLI. See below (German).*

> ⚠️ **Nutzung auf eigene Gefahr.** Vor allem „Alles zurücksetzen“ kann Einstellungen (ggf. auch Netzwerkeinstellungen) auf Werkszustand setzen. IP-Adresse vorher notieren bzw. im Router fest vergeben. Dieses Projekt ist nicht von Samsung.

## Voraussetzungen
- Python 3.8 oder neuer (keine zusätzlichen Pakete). Windows: von python.org installieren, dabei **„Add Python to PATH“** anhaken.
- PC im selben Netz wie das Display; Display eingeschaltet, mit Netzwerk verbunden, **Netzwerksteuerung (MDC) aktiv**.
- IP-Adresse des Displays (z. B. im Router oder in der UniFi-Clientliste).

## Start mit Bedienseite (empfohlen)
```
python mdc_tool.py
```
Der Browser öffnet `http://127.0.0.1:8765`. Dort IP-Adresse eintragen (Display-ID normalerweise `0`) und zuerst **„Status abfragen“** klicken. Antwortet das Display nicht, Display-ID `254` oder `1` versuchen. Der Server lauscht nur auf dem eigenen PC (127.0.0.1). Beenden mit `Strg+C`.

Unter Windows: Eingabeaufforderung öffnen (`cmd`), in den Ordner wechseln (`cd C:\mdc`), `python mdc_tool.py` – oder `py mdc_tool.py`.

## Kommandozeile
```
python mdc_tool.py <IP> <befehl> [display-id]
```

| Befehl | Wirkung | MDC-Befehl |
|---|---|---|
| `status` | Strom, Lautstärke, Stumm, Quelle abfragen | `0x00` |
| `locks` | Safety Lock, Panel Lock, All Keys Lock, Touch-Admin-Sperre anzeigen | `0x5D`, `0x5F`, `0x77`, `0xCA 0x92` |
| `reset-picture` / `reset-sound` / `reset-setup` / `reset-all` / `reset-screen` | Bild / Ton / Setup (System) / alles / Bildschirmanzeige zurücksetzen | `0x9F` + `0x00`…`0x04` |
| `input-hdmi1` / `input-hdmi2` / `input-internal` / `input-url` / `input-browser` | Quelle umschalten (HDMI 1, HDMI 2, Internal/USB, URL Launcher, Web Browser) | `0x14` + `0x21` / `0x23` / `0x62` / `0x63` / `0x65` |
| `safetylock-off` / `panellock-off` / `allkeys-off` | Sperren lösen | `0x5D`, `0x5F`, `0x77` |
| `adminlock-off` / `adminlock-on` | Touch-Admin-Menü-Sperre (aus = langes Berühren öffnet Admin-Menü) | `0xCA 0x92` |
| `power-on` / `power-off` | Ein-/Ausschalten | `0x11` |

Beispiele:
```
python mdc_tool.py 192.168.1.50 status
python mdc_tool.py 192.168.1.50 input-hdmi1
python mdc_tool.py 192.168.1.50 reset-all
```

## Wenn der Reset abgelehnt wird (NAK)
Das Display antwortet dann z. B. `Vom Display abgelehnt (NAK), Fehlercode 0x1`. Laut Samsung-Protokoll sind Fehlercodes modellabhängig.

**Bestätigte Lösung (QB13R-T):** Zuerst die **Quelle auf HDMI umschalten** (`input-hdmi1`, in der Bedienseite „HDMI 1“) und **danach** den Reset senden (`reset-all`). Vorher wurde der Reset mit NAK `0x1` abgelehnt, solange das Display auf einer internen Quelle (z. B. URL Launcher) stand. Danach die Quelle bei Bedarf wieder zurückstellen (`input-url` bzw. `input-internal`).

Weitere Schritte, falls das nicht reicht (nicht allgemein bestätigt):
1. Mit **„Sperren anzeigen“** (`locks`) prüfen, ob eine Sperre aktiv ist, und sie lösen.
2. Anderen Reset-Typ versuchen (`reset-all`, `reset-screen`, `reset-sound`).
3. Display neu starten und etwa eine Minute warten.
4. Touch-Admin-Menü: Sperre mit `adminlock-off` lösen, dann am Display den Bildschirm 3–5 Sekunden berühren und halten (funktioniert nur, wenn der Touch am Display aktiv ist).

## Hinweise
- Ein ausgeschaltetes Display ist über MDC nicht immer erreichbar. Laut Protokoll ist zum Einschalten teils Wake-on-LAN nötig.
- Bei Display-ID `254` (alle Geräte) antwortet das Display nicht – das Tool meldet dann „Keine Antwort“.
- Das Umstellen des Touch-Eingangs („Device to Control“ auf USB) ist im MDC-Dokument nicht als eigener Befehl beschrieben. Es wird nur über Reset oder Menü zurückgenommen.

## Technik
Rahmen: `0xAA | Befehl | Display-ID | Datenlänge | Daten… | Prüfsumme`; die Prüfsumme ist die Summe aller Bytes ab dem Befehl, nur das untere Byte. Antworten beginnen mit `0xAA 0xFF`, danach `'A'` (ACK) oder `'N'` (NAK). Details: [docs/PROTOKOLL.md](docs/PROTOKOLL.md).

## Testen ohne Display
```
python tests/mock_display.py        # simuliert ein Display auf 127.0.0.1:1515
python mdc_tool.py 127.0.0.1 status
```

## Lizenz
MIT, siehe [LICENSE](LICENSE).
