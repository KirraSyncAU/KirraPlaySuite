import os, sys, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app

SONOS_DESC = b"""<?xml version="1.0"?>
<root xmlns="urn:schemas-upnp-org:device-1-0"><specVersion><major>1</major><minor>0</minor></specVersion>
<device><deviceType>urn:schemas-upnp-org:device:ZonePlayer:1</deviceType>
<friendlyName>192.168.11.110 - Sonos Play:1</friendlyName><manufacturer>Sonos, Inc.</manufacturer>
<modelName>Sonos Play:1</modelName><UDN>uuid:RINCON_5CAAFD4FC31E01400</UDN>
<serviceList><service><serviceType>urn:schemas-upnp-org:service:ZoneGroupTopology:1</serviceType>
<controlURL>/ZoneGroupTopology/Control</controlURL></service></serviceList>
<deviceList><device><deviceType>urn:schemas-upnp-org:device:MediaRenderer:1</deviceType>
<friendlyName>Den</friendlyName><manufacturer>Sonos, Inc.</manufacturer>
<modelName>Sonos Play:1</modelName><UDN>uuid:RINCON_5CAAFD4FC31E01400_MR</UDN>
<serviceList>
<service><serviceType>urn:schemas-upnp-org:service:AVTransport:1</serviceType><controlURL>/MediaRenderer/AVTransport/Control</controlURL></service>
<service><serviceType>urn:schemas-upnp-org:service:RenderingControl:1</serviceType><controlURL>/MediaRenderer/RenderingControl/Control</controlURL></service>
<service><serviceType>urn:schemas-upnp-org:service:ConnectionManager:1</serviceType><controlURL>/MediaRenderer/ConnectionManager/Control</controlURL></service>
</serviceList></device></deviceList></device></root>"""

class SonosDiscovery(unittest.TestCase):
    def test_targets_include_zoneplayer(self):
        self.assertIn("urn:schemas-upnp-org:device:ZonePlayer:1", app.SSDP_TARGETS)
        self.assertIn("urn:schemas-upnp-org:service:AVTransport:1", app.SSDP_TARGETS)
        self.assertIn("ssdp:all", app.SSDP_TARGETS)

    def test_parse_sonos_nested_description(self):
        devs = app.parse_device_description(
            SONOS_DESC, "http://192.168.11.110:1400/xml/device_description.xml")
        self.assertEqual(len(devs), 1)
        self.assertEqual(devs[0]["name"], "Den")
        self.assertEqual(devs[0]["kind"], "speaker")
        self.assertTrue(devs[0]["avtransport_url"].endswith("/MediaRenderer/AVTransport/Control"))

    def test_ssdp_sends_zoneplayer_on_each_interface_and_dedupes(self):
        sent = []
        class FakeSock:
            def setsockopt(self, *a): pass
            def settimeout(self, t): pass
            def sendto(self, msg, addr): sent.append(msg.decode())
            def recvfrom(self, n):
                if not hasattr(self, "done"):
                    self.done = True
                    return (b"HTTP/1.1 200 OK\r\nLOCATION: http://192.168.11.110:1400/xml/device_description.xml\r\nST: urn:schemas-upnp-org:device:ZonePlayer:1\r\n\r\n", ("192.168.11.110", 1900))
                raise app.socket.timeout()
            def close(self): pass
        dev = {"id": "uuid:RINCON_X_MR", "name": "Den", "kind": "speaker"}
        with mock.patch.object(app.socket, "socket", return_value=FakeSock()), \
             mock.patch.object(app, "_local_ipv4_addresses", return_value=["192.168.11.12", "192.168.22.12"]), \
             mock.patch.object(app, "fetch_description", return_value=[dev, dict(dev)]), \
             mock.patch.object(app.time, "sleep", return_value=None):
            found = app.ssdp_discover(timeout=0.6)
        self.assertTrue(any("ZonePlayer:1" in m for m in sent))
        self.assertGreaterEqual(len(sent), len(app.SSDP_TARGETS) * 3)
        self.assertEqual(len(found), 1)  # deduped by UDN

    def test_probe_host_sonos_description_candidate(self):
        dev = {"id": "uuid:RINCON_Y_MR", "name": "Kitchen", "kind": "speaker"}
        def fake_fetch(url, timeout=3):
            return [dev] if url == "http://192.168.11.144:1400/xml/device_description.xml" else []
        class Conn:
            def __enter__(self): return self
            def __exit__(self, *a): pass
        with mock.patch.object(app, "_unicast_ssdp_locations", return_value=set()), \
             mock.patch.object(app.socket, "create_connection", return_value=Conn()), \
             mock.patch.object(app, "fetch_description", side_effect=fake_fetch):
            self.assertEqual(app.probe_host("192.168.11.144"), [dev])

if __name__ == "__main__":
    unittest.main()

class ScanTargetsAndTv(unittest.TestCase):
    def test_cidr_ip_and_range_mixed(self):
        labels, hosts = app.parse_scan_subnets(
            "192.168.22.0/24, 192.168.11.110, 192.168.11.100-120")
        self.assertIn("192.168.11.110", hosts)
        self.assertIn("192.168.11.100", hosts)
        self.assertIn("192.168.11.120", hosts)
        self.assertIn("192.168.22.50", hosts)
        self.assertEqual(hosts.count("192.168.11.110"), 1)  # deduped

    def test_full_range_and_rejections(self):
        _, hosts = app.parse_scan_subnets("192.168.11.110-192.168.11.112")
        self.assertEqual(hosts, ["192.168.11.110", "192.168.11.111", "192.168.11.112"])
        for bad in ("8.8.8.8", "192.168.11.120-100", "192.168.11.100-999", "hello"):
            with self.assertRaises(ValueError):
                app.parse_scan_subnets(bad)

    def test_tv_description_candidates(self):
        ports = {(p, path) for p, path in app.DESCRIPTION_CANDIDATES}
        self.assertIn((9197, "/dmr"), ports)          # TV description port
        self.assertIn((55000, "/nrc/ddd.xml"), ports)  # TV description port
        self.assertIn((1400, "/xml/device_description.xml"), ports)  # Sonos

    def test_ui_examples(self):
        html = open(os.path.join(os.path.dirname(__file__), "..", "static", "index.html")).read()
        self.assertIn("192.168.11.100-120", html)
        self.assertIn("192.168.11.110", html)

class LinuxTv(unittest.TestCase):
    def test_linuxtv_classified_tv(self):
        self.assertEqual(app.classify_device("LinuxTV", "LinuxTV", ""), "tv")
        devs = app.parse_device_description(
            SONOS_DESC.replace(b"Den", b"LinuxTV").replace(
                b"Sonos Play:1", b"LinuxTV"),
            "http://192.168.11.124:49152/description.xml")
        self.assertEqual(devs[0]["kind"], "tv")
