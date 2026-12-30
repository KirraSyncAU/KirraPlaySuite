#!/usr/bin/env python3
"""Mock UPnP/DLNA media renderer for testing KirraCast without real speakers.

Serves a device description (with the renderer as a NESTED device, like
real speakers), AVTransport and RenderingControl SOAP endpoints, and a
test hook to simulate someone else taking over playback:

  GET /mock/external?uri=<uri>&title=<title>   another controller plays
  GET /mock/state                              current mock state as JSON

Run:  python3 tools/mock_renderer.py --port 14099 --name "Kitchen"
Then in KirraCast: add by address  127.0.0.1:14099  ... or point manual-add
at http://127.0.0.1:14099/xml/device_description.xml

Concept, idea, product vision and project management — Rasel Mahmud
(founder, KirraSyncAU). Developers: Ashi and Arizrah. MIT licence.
Copyright contact: KirraSyncAU@gmail.com
Help -> About: python3 tools/mock_renderer.py --about
"""
import argparse, json, re, threading, urllib.parse

VERSION = "0.7.7"
BUILD = "0.7.7+20261230"
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

STATE = {"uri": "", "title": "", "artist": "", "album": "", "art": "",
         "state": "STOPPED", "volume": 25,
         "muted": 0, "position": 0, "duration": 180}
LOCK = threading.Lock()
INSTANCES = {}  # port -> {"state":..., "name":..., "kind":..., "udn":...}

def _inst(handler):
    return INSTANCES.get(handler.server.server_address[1]) or {
        "state": STATE, "name": NAME, "kind": KIND, "udn": UDN}
NAME = "Kitchen Speaker"
UDN = "uuid:RINCON_KIRRAMOCK0001"
KIND = "speaker"  # or "tv": advertises video sink protocols

DESCRIPTION = """<?xml version="1.0"?>
<root xmlns="urn:schemas-upnp-org:device-1-0">
 <specVersion><major>1</major><minor>0</minor></specVersion>
 <device>
  <deviceType>{outer_type}</deviceType>
  <friendlyName>{name}</friendlyName>
  <manufacturer>KirraSyncAU Test</manufacturer>
  <modelName>{model}</modelName>
  <UDN>uuid:kirra-mock-zone-0001</UDN>
  <deviceList>
   <device>
    <deviceType>urn:schemas-upnp-org:device:MediaRenderer:1</deviceType>
    <friendlyName>{name}</friendlyName>
    <manufacturer>KirraSyncAU Test</manufacturer>
    <modelName>{model}</modelName>
    <UDN>{udn}</UDN>
    <serviceList>
     <service>
      <serviceType>urn:schemas-upnp-org:service:AVTransport:1</serviceType>
      <serviceId>urn:upnp-org:serviceId:AVTransport</serviceId>
      <controlURL>/MediaRenderer/AVTransport/Control</controlURL>
      <eventSubURL>/MediaRenderer/AVTransport/Event</eventSubURL>
      <SCPDURL>/xml/AVTransport1.xml</SCPDURL>
     </service>
     <service>
      <serviceType>urn:schemas-upnp-org:service:ConnectionManager:1</serviceType>
      <serviceId>urn:upnp-org:serviceId:ConnectionManager</serviceId>
      <controlURL>/MediaRenderer/ConnectionManager/Control</controlURL>
      <eventSubURL>/MediaRenderer/ConnectionManager/Event</eventSubURL>
      <SCPDURL>/xml/ConnectionManager1.xml</SCPDURL>
     </service>
     <service>
      <serviceType>urn:schemas-upnp-org:service:RenderingControl:1</serviceType>
      <serviceId>urn:upnp-org:serviceId:RenderingControl</serviceId>
      <controlURL>/MediaRenderer/RenderingControl/Control</controlURL>
      <eventSubURL>/MediaRenderer/RenderingControl/Event</eventSubURL>
      <SCPDURL>/xml/RenderingControl1.xml</SCPDURL>
     </service>
    </serviceList>
   </device>
  </deviceList>
 </device>
</root>"""

def hms(seconds):
    seconds = int(seconds)
    return "%d:%02d:%02d" % (seconds // 3600, (seconds % 3600) // 60, seconds % 60)

def parse_hms(text):
    try:
        p = [float(x) for x in text.split(":")]
        return int(p[0] * 3600 + p[1] * 60 + p[2])
    except Exception:
        return 0

def soap_response(action, service, values):
    inner = "".join("<%s>%s</%s>" % (k, v, k) for k, v in values.items())
    return ('<?xml version="1.0"?>'
            '<s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/">'
            '<s:Body><u:%sResponse xmlns:u="%s">%s</u:%sResponse>'
            '</s:Body></s:Envelope>' % (action, service, inner, action)).encode()

def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

class MockHandler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _send(self, body, ctype="text/xml"):
        if isinstance(body, str):
            body = body.encode()
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        qs = urllib.parse.parse_qs(parsed.query)
        if parsed.path == "/xml/device_description.xml":
            inst = _inst(self)
            tv = inst["kind"] == "tv"
            return self._send(DESCRIPTION.format(
                name=inst["name"], udn=inst["udn"],
                outer_type=("urn:schemas-upnp-org:device:TV:1" if tv
                            else "urn:schemas-upnp-org:device:ZonePlayer:1"),
                model="Mock TV" if tv else "Mock Renderer"))
        if parsed.path == "/mock/external":
            STATE = _inst(self)["state"]
            with LOCK:
                STATE["uri"] = qs.get("uri", ["http://elsewhere.example/track.mp3"])[0]
                STATE["title"] = qs.get("title", ["Someone Else's Song"])[0]
                STATE["state"] = "PLAYING"
                STATE["position"] = 5
            return self._send(json.dumps({"ok": True}), "application/json")
        if parsed.path == "/mock/state":
            with LOCK:
                return self._send(json.dumps(_inst(self)["state"]),
                                  "application/json")
        self.send_response(404)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_POST(self):
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length).decode("utf-8", "replace")
        action = ""
        m = re.search(r"<u:(\w+)[ >]", body)
        if m:
            action = m.group(1)
        def arg(tag):
            mm = re.search(r"<%s>(.*?)</%s>" % (tag, tag), body, re.S)
            if not mm:
                return ""
            return (mm.group(1).replace("&lt;", "<").replace("&gt;", ">")
                    .replace("&quot;", '"').replace("&amp;", "&"))
        avt = "urn:schemas-upnp-org:service:AVTransport:1"
        rcs = "urn:schemas-upnp-org:service:RenderingControl:1"
        STATE = _inst(self)["state"]
        with LOCK:
            if action == "SetAVTransportURI":
                STATE["uri"] = arg("CurrentURI")
                meta = arg("CurrentURIMetaData")
                tm = re.search(r"<dc:title>([^<]+)</dc:title>", meta)
                STATE["title"] = tm.group(1) if tm else ""
                for key, tag in (("artist", "upnp:artist"),
                                 ("album", "upnp:album"),
                                 ("art", "upnp:albumArtURI")):
                    mm = re.search(r"<%s>([^<]+)</%s>" % (tag, tag), meta)
                    STATE[key] = mm.group(1) if mm else ""
                STATE["position"] = 0
                return self._send(soap_response(action, avt, {}))
            if action == "Play":
                STATE["state"] = "PLAYING"
                return self._send(soap_response(action, avt, {}))
            if action == "Pause":
                STATE["state"] = "PAUSED_PLAYBACK"
                return self._send(soap_response(action, avt, {}))
            if action == "Stop":
                STATE["state"] = "STOPPED"
                return self._send(soap_response(action, avt, {}))
            if action == "Seek":
                STATE["position"] = parse_hms(arg("Target"))
                return self._send(soap_response(action, avt, {}))
            if action == "GetTransportInfo":
                return self._send(soap_response(action, avt, {
                    "CurrentTransportState": STATE["state"],
                    "CurrentTransportStatus": "OK", "CurrentSpeed": "1"}))
            if action == "GetProtocolInfo":
                sink = ("http-get:*:video/mp4:*,http-get:*:video/x-matroska:*,"
                        "http-get:*:audio/mpeg:*" if _inst(self)["kind"] == "tv" else
                        "http-get:*:audio/mpeg:*,http-get:*:audio/flac:*")
                return self._send(soap_response(
                    action,
                    "urn:schemas-upnp-org:service:ConnectionManager:1",
                    {"Source": "", "Sink": sink}))
            if action in ("Next", "Previous"):
                STATE["position"] = 0
                return self._send(soap_response(action, avt, {}))
            if action == "GetPositionInfo":
                meta = ('&lt;DIDL-Lite&gt;&lt;item&gt;&lt;dc:title&gt;%s'
                        '&lt;/dc:title&gt;&lt;upnp:artist&gt;%s'
                        '&lt;/upnp:artist&gt;&lt;upnp:album&gt;%s'
                        '&lt;/upnp:album&gt;&lt;upnp:albumArtURI&gt;%s'
                        '&lt;/upnp:albumArtURI&gt;&lt;/item&gt;'
                        '&lt;/DIDL-Lite&gt;'
                        % (esc(STATE["title"]), esc(STATE["artist"]),
                           esc(STATE["album"]), esc(STATE["art"])))
                return self._send(soap_response(action, avt, {
                    "Track": "1", "TrackDuration": hms(STATE["duration"]),
                    "TrackMetaData": meta, "TrackURI": esc(STATE["uri"]),
                    "RelTime": hms(STATE["position"]),
                    "AbsTime": hms(STATE["position"]),
                    "RelCount": "0", "AbsCount": "0"}))
            if action == "GetVolume":
                return self._send(soap_response(action, rcs,
                                  {"CurrentVolume": STATE["volume"]}))
            if action == "SetVolume":
                STATE["volume"] = int(float(arg("DesiredVolume") or 0))
                return self._send(soap_response(action, rcs, {}))
            if action == "GetMute":
                return self._send(soap_response(action, rcs,
                                  {"CurrentMute": STATE["muted"]}))
            if action == "BecomeStandaloneGroup":
                STATE["uri"] = ""
                STATE["state"] = "STOPPED"
                return self._send(soap_response(action, avt, {}))
            if action == "SetZoneAttributes":
                _inst(self)["name"] = arg("DesiredZoneName") or _inst(self)["name"]
                return self._send(soap_response(
                    action,
                    "urn:schemas-upnp-org:service:DeviceProperties:1", {}))
            if action == "SetMute":
                STATE["muted"] = int(arg("DesiredMute") or 0)
                return self._send(soap_response(action, rcs, {}))
        self.send_response(500)
        self.send_header("Content-Length", "0")
        self.end_headers()

def serve(port=14099, name="Kitchen Speaker", kind="speaker", udn=None):
    global NAME, KIND, UDN
    NAME = name
    KIND = kind
    if udn:
        UDN = udn
    INSTANCES[port] = {
        "state": {"uri": "", "title": "", "artist": "", "album": "",
                  "art": "", "state": "STOPPED", "volume": 25, "muted": 0,
                  "position": 0, "duration": 180},
        "name": name, "kind": kind, "udn": UDN}
    server = ThreadingHTTPServer(("127.0.0.1", port), MockHandler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=14099)
    ap.add_argument("--name", default="Kitchen Speaker")
    ap.add_argument("--kind", choices=["speaker", "tv"], default="speaker")
    ap.add_argument("--about", action="store_true",
                    help="print Help -> About details and exit")
    a = ap.parse_args()
    if a.about:
        print("KirraCast mock renderer %s (build %s)" % (VERSION, BUILD))
        print("Concept, idea, product vision and project management "
              "— Rasel Mahmud (founder, KirraSyncAU). "
              "Developers: Ashi and Arizrah.")
        print("GitHub: https://github.com/KirraSyncAU/KirraCast "
              "(org https://github.com/KirraSyncAU)")
        print("Releases/updates: "
              "https://github.com/KirraSyncAU/KirraCast/releases")
        print("Changelog: https://github.com/KirraSyncAU/KirraCast/"
              "blob/main/CHANGELOG.md")
        print("Report an issue: "
              "https://github.com/KirraSyncAU/KirraCast/issues")
        print("Licence: MIT. Copyright contact: KirraSyncAU@gmail.com")
        raise SystemExit(0)
    NAME = a.name
    KIND = a.kind
    print("Mock renderer '%s' on http://127.0.0.1:%d/xml/device_description.xml"
          % (NAME, a.port))
    ThreadingHTTPServer(("0.0.0.0", a.port), MockHandler).serve_forever()
