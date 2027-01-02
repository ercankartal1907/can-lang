"""Network (1.6.0, decision 0075): NE2000 driver, ARP and ICMP echo against a fake peer in v86."""
import unittest

from can.native import emulate
from tests.test_apps import ESC, HAVE_NASM, _image, _IMAGE


def _net(steps, net="1", until="\nbitis\n"):
    _image()
    keys = [(300, steps[0], "can>")] + [(250, s, "") for s in steps[1:]] + [(300, "yanki bitis\n", "")]
    return emulate.boot(_IMAGE[0], seconds=90, keys=keys, until=until, net=net)


@unittest.skipUnless(HAVE_NASM and emulate.available(), "nasm or the v86 emulator is not available")
class NetworkTests(unittest.TestCase):
    def test_ag_shows_mac_and_addresses(self):
        out = _net(["ag\n"])["serial"]
        self.assertIn("ne2000", out)
        self.assertIn("ip  10.0.2.15", out)
        self.assertIn("gecit 10.0.2.2", out)
        self.assertRegex(out, r"mac [0-9A-F]{2}(:[0-9A-F]{2}){5}")

    def test_ping_gets_four_replies(self):
        r = _net(["ping 10.0.2.2\n"])
        self.assertIn("4 gonderildi, 4 alindi", r["serial"])
        self.assertEqual(r["serial"].count("yanit 10.0.2.2: sira="), 4)
        self.assertGreaterEqual(r["net"]["arp"], 1)
        self.assertEqual(r["net"]["echo"], 4)

    def test_ping_times_out_without_replies(self):
        r = _net(["ping 10.0.2.3\n"], net="drop")
        self.assertIn("4 gonderildi, 0 alindi", r["serial"])
        self.assertIn("zaman asimi", r["serial"])

    def test_bad_address(self):
        out = _net(["ping\n"])["serial"]
        self.assertIn("kullanim: ping", out)

    def test_dns_resolves_a_name(self):
        r = _net(["dns ornek.com\n"])
        self.assertIn("adres 93.184.216.34", r["serial"])
        self.assertEqual(r["net"]["dns"], 1)

    def test_dhcp_changes_the_address(self):
        r = _net(["dhcp\n", "ag\n"])
        self.assertIn("dhcp: ip 10.0.2.77, gecit 10.0.2.2, dns 10.0.2.3", r["serial"])
        self.assertIn("ip  10.0.2.77", r["serial"])
        self.assertEqual(r["net"]["dhcp"], 2)

    def test_ping_by_name(self):
        r = _net(["ping ornek.com\n"])
        self.assertIn("adres 93.184.216.34", r["serial"])
        self.assertIn("4 gonderildi, 4 alindi", r["serial"])

    def test_http_fetches_a_page(self):
        r = _net(["http ornek.com /merhaba\n"])
        self.assertIn("HTTP/1.0 200 OK", r["serial"])
        self.assertIn("merhaba CAN OS", r["serial"])
        self.assertTrue(r["net"]["http"].startswith("GET /merhaba HTTP/1.0\r\nHost: ornek.com\r\n\r\n"))
        self.assertEqual(r["net"]["syn"], 1)

    def test_http_without_server_fails_cleanly(self):
        r = _net(["http 10.0.2.9 /\n"], net="drop")
        self.assertIn("baglanti kurulamadi", r["serial"])

    def test_program_downloads_a_page(self):
        r = _net(["edit p\n", 's = indir("ornek.com", "/x")\nyaz uzunluk(s)\nyaz s\n', ESC, "calistir p\n"], until="[bitti]")
        self.assertIn("\n16\nmerhaba CAN OS", r["serial"])
        self.assertTrue(r["net"]["http"].startswith("GET /x HTTP/1.0"))

    def test_program_gets_an_error_when_the_network_is_down(self):
        r = _net(["edit p\n", 's = indir("10.0.2.9", "/")\nyaz "olmaz"\n', ESC, "calistir p\n"], net="drop", until="[bitti]")
        self.assertIn("ag hatasi", r["serial"])
        self.assertNotIn("olmaz", r["serial"])


if __name__ == "__main__":
    unittest.main()
