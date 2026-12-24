"""Check the generated profiles before publishing a weekly refresh."""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).parent
DIST = ROOT / "dist"


def rules(text):
    section = text.split("[Rule]\n", 1)[1].split("\n[", 1)[0]
    return [line for line in section.splitlines() if line and not line.startswith("#")]


def first_domain_match(lines, host):
    for line in lines:
        if line.startswith("DOMAIN"):
            kind, name, policy = line.split(",")
            if host == name or (kind == "DOMAIN-SUFFIX" and host.endswith("." + name)):
                return policy


class Profiles(unittest.TestCase):
    def test_downloads(self):
        links = set(re.findall(r"/dist/([a-z-]+\.conf)\)", (ROOT / "README.md").read_text()))
        for direction, legacy in (("breakwall", "global"), ("backcn", "china")):
            for dns in ("home", "public"):
                full = f"{direction}-full-{dns}-dns.conf"
                light = f"{direction}-light-{dns}-dns.conf"
                self.assertTrue({full, light} <= links)
                self.assertTrue((DIST / full).read_bytes() == (DIST / f"{legacy}-{dns}-dns.conf").read_bytes())
                self.assertLess((DIST / light).stat().st_size, 1_000_000)

    def test_routes(self):
        for direction in ("breakwall", "backcn"):
            for size in ("light", "full"):
                with self.subTest(direction=direction, size=size):
                    public = (DIST / f"{direction}-{size}-public-dns.conf").read_text()
                    home = (DIST / f"{direction}-{size}-home-dns.conf").read_text()
                    for profile in (public, home):
                        self.assertIn("\nipv6 = false\n", profile)
                        self.assertFalse(re.search(r"(?m)^IP-CIDR6?,[^,\n]*:", profile))
                    self.assertIn("dns-server = 192.168.8.2#proxy\n", home)
                    self.assertNotIn("192.168.8.2#proxy", public)
                    self.assertTrue(public.split("[Rule]")[1] == home.split("[Rule]")[1])
                    lines = rules(public)
                    self.assertEqual(len(lines), len(set(lines)))
                    self.assertFalse(any("192.168.28.0/24" in r or "192.168.123.0/24" in r for r in lines))
                    private = lines.index("IP-CIDR,192.168.0.0/16,DIRECT,no-resolve")
                    for subnet in (8, 18, 38, 39):
                        self.assertLess(lines.index(f"IP-CIDR,192.168.{subnet}.0/24,PROXY,no-resolve"), private)
                    backcn = direction == "backcn"
                    self.assertEqual(lines[-1], "FINAL,DIRECT" if backcn else "FINAL,PROXY")
                    for host in ("www.baidu.com", "www.bilibili.com", "example.cn"):
                        self.assertEqual(first_domain_match(lines, host), "PROXY" if backcn else "DIRECT")
                    if backcn:
                        for host in ("google.cn", "apple.com.cn", "chatgpt.com"):
                            self.assertEqual(first_domain_match(lines, host), "DIRECT")
                        self.assertFalse(any(r.startswith("IP-CIDR,") and ",DIRECT" in r
                                             for r in lines[private + 1:]))
                    if size == "light":
                        self.assertEqual(lines[-2], "GEOIP,CN,PROXY" if backcn else "GEOIP,CN,DIRECT,no-resolve")
                    else:
                        self.assertGreater(len(lines), 50_000)
                        self.assertTrue(lines[-2].startswith("IP-CIDR,"))
                        self.assertTrue(lines[-2].endswith(",PROXY" if backcn else ",DIRECT,no-resolve"))


if __name__ == "__main__":
    unittest.main()
