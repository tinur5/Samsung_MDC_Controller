# MDC-Protokoll – verwendete Befehle

Dieses Dokument fasst nur die in diesem Projekt genutzten Teile des Samsung-MDC-Protokolls zusammen (eigene Zusammenfassung; das Samsung-Originaldokument ist nicht Teil dieses Repos). Welche Befehle ein Gerät unterstützt, hängt vom Modell ab.

## Verbindung
- TCP, Standard-Port **1515** (Auslieferungs-IP laut Dokument `192.168.0.10`).
- Display-ID `0`–`253`; `0xFE` (254) = alle Geräte, dann gibt es keine Antwort (ACK).

## Rahmenaufbau
| Byte | Inhalt |
|---|---|
| 1 | Header `0xAA` |
| 2 | Befehl |
| 3 | Display-ID |
| 4 | Datenlänge |
| 5… | Daten |
| letztes | Prüfsumme = (Summe der Bytes 2 bis vorletztes) & 0xFF |

Beispiel „Power On, ID 0xFE“: `AA 11 FE 01 01 11`.

Antwort: `AA FF <ID> <Länge> <'A'=0x41 | 'N'=0x4E> <Befehl> <Wert…> <Prüfsumme>`. Bei NAK steht ein Fehlercode im Wert (modellabhängig).

## Genutzte Befehle
| Befehl | Zweck | Daten (Set) |
|---|---|---|
| `0x00` | Status (Get) | – ; Antwort: Power, Lautstärke, Stumm, Quelle, Aspect, … |
| `0x11` | Power | `00` aus, `01` an, `02` Neustart |
| `0x14` | Quelle | z. B. `21` HDMI1, `23` HDMI2, `62` Internal/USB, `63` URL Launcher, `65` Web Browser |
| `0x5D` | Safety Lock | `00` aus, `01` an |
| `0x5F` | Panel Lock (Tastensperre) | `00` aus, `01` an |
| `0x77` | All Keys Lock | `00` aus, `01` an |
| `0x9F` | Reset Control | `00` Bild, `01` Ton, `02` Setup/System, `03` Alles, `04` Bildschirmanzeige |
| `0xCA 0x92` | Touch-Admin-Menü-Sperre | `00` aus, `01` an |

Beispiel „Reset All, ID 0“: `AA 9F 00 01 03 A3`.
