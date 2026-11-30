#!/usr/bin/env python3
"""Kleines MDC-Werkzeug für Samsung-Displays (z. B. QB13R-T) über das Netzwerk.

Nur Python-Standardbibliothek. Protokoll laut "MDC Protocol": TCP, Port 1515,
Rahmen = 0xAA, Befehl, Display-ID, Datenlänge, Daten..., Prüfsumme (Summe ab Befehl, nur unteres Byte).

Start ohne Argumente  -> kleine Bedienseite im Browser (http://127.0.0.1:8765)
Start mit Argumenten  -> Kommandozeile, z. B.:
    python mdc_tool.py 192.168.1.50 status
    python mdc_tool.py 192.168.1.50 reset-setup
    python mdc_tool.py 192.168.1.50 reset-all
    python mdc_tool.py 192.168.1.50 adminlock-off
    python mdc_tool.py 192.168.1.50 power-on
"""
import json
import socket
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlsplit

PORT_MDC = 1515

POWER = {0x00: "Aus", 0x01: "An", 0x02: "Neustart"}
INPUT = {0x20: "MagicInfo", 0x21: "HDMI1", 0x23: "HDMI2", 0x25: "DisplayPort", 0x31: "HDMI3", 0x60: "Media/MagicInfo S",
         0x62: "Internal/USB", 0x63: "URL Launcher", 0x65: "Web Browser"}

# Name -> (Befehl, Daten, Beschreibung)
COMMANDS = {
    "power-on":      (0x11, [0x01], "Display einschalten"),
    "power-off":     (0x11, [0x00], "Display ausschalten"),
    "reset-picture": (0x9F, [0x00], "Bild zurücksetzen"),
    "reset-sound":   (0x9F, [0x01], "Ton zurücksetzen"),
    "reset-setup":   (0x9F, [0x02], "System-/Setup-Reset"),
    "reset-all":     (0x9F, [0x03], "Alles zurücksetzen (Reset All)"),
    "reset-screen":  (0x9F, [0x04], "Bildschirmanzeige zurücksetzen"),
    "adminlock-off": (0xCA, [0x92, 0x00], "Touch: Admin-Menü-Sperre AUS (langes Drücken öffnet Admin-Menü)"),
    "adminlock-on":  (0xCA, [0x92, 0x01], "Touch: Admin-Menü-Sperre AN"),
    "input-hdmi1":   (0x14, [0x21], "Quelle: HDMI1"),
    "input-hdmi2":   (0x14, [0x23], "Quelle: HDMI2"),
    "input-internal": (0x14, [0x62], "Quelle: Internal/USB"),
    "input-url":     (0x14, [0x63], "Quelle: URL Launcher"),
    "input-browser": (0x14, [0x65], "Quelle: Web Browser"),
    "safetylock-off": (0x5D, [0x00], "Safety Lock AUS"),
    "panellock-off":  (0x5F, [0x00], "Tastensperre (Panel Lock) AUS"),
    "allkeys-off":    (0x77, [0x00], "All Keys Lock AUS"),
}
# Abfragen der Sperren: (Name, Befehl, Unterbefehl oder None)
LOCKS = [("Safety Lock", 0x5D, None), ("Panel Lock", 0x5F, None), ("All Keys Lock", 0x77, None),
         ("Touch-Admin-Sperre", 0xCA, 0x92)]


def build(cmd, disp_id, data):
    body = [cmd, disp_id, len(data)] + list(data)
    return bytes([0xAA] + body + [sum(body) & 0xFF])


def talk(ip, frame, timeout=4.0):
    """Sendet einen Rahmen und liefert die Antwort (bytes, evtl. leer)."""
    with socket.create_connection((ip, PORT_MDC), timeout=timeout) as s:
        s.settimeout(timeout)
        s.sendall(frame)
        buf = b""
        try:
            while True:
                chunk = s.recv(256)
                if not chunk:
                    break
                buf += chunk
                if len(buf) >= 4 and len(buf) >= 4 + buf[3] + 1:
                    break
        except socket.timeout:
            pass
        return buf


def parse(resp):
    """Antwort auswerten -> (ok: bool|None, Text)."""
    if not resp:
        return None, "Keine Antwort (bei Display-ID 254 ist das normal)"
    if len(resp) < 6 or resp[0] != 0xAA or resp[1] != 0xFF:
        return None, "Unerwartete Antwort: " + resp.hex(" ")
    if sum(resp[1:-1]) & 0xFF != resp[-1]:
        return None, "Prüfsumme der Antwort stimmt nicht: " + resp.hex(" ")
    ack = chr(resp[4])
    rcmd = resp[5]
    vals = list(resp[6:-1])
    if ack == "A":
        if rcmd == 0x00 and len(vals) >= 4:
            return True, "Status: %s, Lautstärke %s, Stumm %s, Quelle %s" % (
                POWER.get(vals[0], vals[0]), vals[1], vals[2], INPUT.get(vals[3], "Code " + hex(vals[3])))
        return True, "OK (vom Display bestätigt)"
    return False, "Vom Display abgelehnt (NAK), Fehlercode " + (hex(vals[0]) if vals else "?")


def run(ip, name, disp_id):
    if name == "locks":
        lines, okany = [], False
        for label, cmd, sub in LOCKS:
            try:
                resp = talk(ip, build(cmd, disp_id, [sub] if sub is not None else []))
            except OSError as e:
                return {"ok": False, "text": "Keine Verbindung zu %s:%d (%s)" % (ip, PORT_MDC, e)}
            if len(resp) >= 7 and resp[4] == ord("A"):
                v = resp[-2]
                okany = True
                lines.append("%s: %s" % (label, "AN" if v == 1 else "aus" if v == 0 else "Wert %d" % v))
            elif len(resp) >= 7 and resp[4] == ord("N"):
                lines.append("%s: vom Display nicht unterstützt (NAK %s)" % (label, hex(resp[-2])))
            else:
                lines.append("%s: keine Antwort" % label)
        return {"ok": okany, "text": "\n".join(lines)}
    if name == "status":
        frame = build(0x00, disp_id, [])
    elif name in COMMANDS:
        cmd, data, _ = COMMANDS[name]
        frame = build(cmd, disp_id, data)
    else:
        return {"ok": False, "text": "Unbekannter Befehl: " + name}
    try:
        resp = talk(ip, frame)
    except OSError as e:
        return {"ok": False, "text": "Keine Verbindung zu %s:%d (%s). Ist das Display im Netz und "
                                     "die Netzwerksteuerung aktiv?" % (ip, PORT_MDC, e)}
    ok, text = parse(resp)
    return {"ok": ok, "text": text, "sent": frame.hex(" "), "received": resp.hex(" ")}


# ---------------------------------------------------------------- Bedienseite
PAGE = """<!DOCTYPE html><html lang="de"><meta charset="utf-8"><title>Samsung-Display (MDC)</title>
<style>body{font-family:Arial,sans-serif;max-width:720px;margin:24px auto;padding:0 12px;color:#222}
button{font-size:16px;padding:10px 14px;margin:4px 4px 4px 0;cursor:pointer}
input{font-size:16px;padding:6px;width:150px} .r{background:#fbe9e7} pre{background:#f4f4f4;padding:10px;white-space:pre-wrap}
h3{margin:22px 0 6px}</style>
<h2>Samsung-Display (MDC)</h2>
<p>IP-Adresse des Displays: <input id="ip" placeholder="192.168.1.50">
 &nbsp;Display-ID: <input id="id" value="0" style="width:50px"> <small>(0 = Standard; bei keiner Antwort 254 oder 1 probieren)</small></p>
<h3>Prüfen</h3><button onclick="go('status')">Status abfragen</button>
<h3>Touch</h3>
<button onclick="go('adminlock-off')">Admin-Menü-Sperre aus</button>
<small>Danach: Bildschirm lange berühren → Admin-Menü.</small>
<h3>Quelle umschalten (vor dem Reset probieren)</h3>
<button onclick="go('input-hdmi1')">HDMI 1</button><button onclick="go('input-hdmi2')">HDMI 2</button>
<button onclick="go('input-internal')">Internal/USB</button><button onclick="go('input-url')">URL Launcher</button><button onclick="go('input-browser')">Web Browser</button>
<h3>Sperren (falls Reset abgelehnt wird)</h3>
<button onclick="go('locks')">Sperren anzeigen</button>
<button onclick="go('safetylock-off')">Safety Lock aus</button>
<button onclick="go('panellock-off')">Tastensperre aus</button>
<button onclick="go('allkeys-off')">All Keys Lock aus</button>
<h3>Zurücksetzen</h3>
<button class="r" onclick="go('reset-setup',1)">System-Reset (Setup)</button>
<button class="r" onclick="go('reset-all',1)">Alles zurücksetzen</button>
<br><button onclick="go('reset-picture')">Bild</button><button onclick="go('reset-sound')">Ton</button><button onclick="go('reset-screen')">Bildschirmanzeige</button>
<h3>Strom</h3><button onclick="go('power-on')">Einschalten</button><button class="r" onclick="go('power-off',1)">Ausschalten</button>
<h3>Antwort</h3><pre id="out">–</pre>
<script>
function go(c,ask){var ip=document.getElementById('ip').value.trim();if(!ip){alert('Bitte die IP-Adresse eintragen.');return;}
if(ask&&!confirm('Wirklich ausführen? ('+c+')'))return;
document.getElementById('out').textContent='Sende …';
fetch('/api?ip='+encodeURIComponent(ip)+'&cmd='+c+'&id='+document.getElementById('id').value)
.then(function(r){return r.json()}).then(function(j){document.getElementById('out').textContent=
(j.ok===true?'✔ ':j.ok===false?'✘ ':'? ')+j.text+(j.sent?'\\n\\ngesendet:  '+j.sent+'\\nempfangen: '+(j.received||'-'):'');})
.catch(function(e){document.getElementById('out').textContent='Fehler: '+e;});}
</script></html>"""


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        u = urlsplit(self.path)
        if u.path == "/api":
            q = parse_qs(u.query)
            try:
                did = int(q.get("id", ["0"])[0])
                ip = q["ip"][0]
                res = run(ip, q["cmd"][0], did)
            except (KeyError, ValueError):
                res = {"ok": False, "text": "Ungültige Eingabe"}
            body, ctype = json.dumps(res).encode("utf-8"), "application/json; charset=utf-8"
        else:
            body, ctype = PAGE.encode("utf-8"), "text/html; charset=utf-8"
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def main(argv):
    if len(argv) >= 3:
        did = int(argv[3]) if len(argv) > 3 else 0
        r = run(argv[1], argv[2], did)
        print(r["text"])
        if "sent" in r:
            print("gesendet:  ", r["sent"])
            print("empfangen: ", r["received"] or "-")
        return 0 if r["ok"] is not False else 1
    if len(argv) == 2:
        print(__doc__)
        return 2
    srv = HTTPServer(("127.0.0.1", 8765), Handler)
    url = "http://127.0.0.1:8765/"
    print("Bedienseite:", url, "(Strg+C beendet)")
    threading.Timer(0.5, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
