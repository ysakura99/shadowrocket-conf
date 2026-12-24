#!/usr/bin/env -S uv run
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Build Shadowrocket profiles for both directions, rule sets and DNS options."""

import re
import sys
import urllib.request
from datetime import date
from pathlib import Path

# ---- macros (edit here) -----------------------------------------------------
INTERNAL_PROXY_CIDRS = [
    "192.168.8.0/24", "192.168.18.0/24",
    "192.168.38.0/24", "192.168.39.0/24",
]
INTERNAL_DNS = "192.168.8.2"

# ---- rule data sources (meta-rules-dat, meta branch) -------------------------
BASE = "https://raw.githubusercontent.com/MetaCubeX/meta-rules-dat/meta"
# BackCN matches these companies before the CN rules.
BIGCO = ["apple", "amazon", "microsoft", "akamai", "fastly", "google",
         "cloudflare", "netflix", "telegram", "twitter", "facebook"]
SOURCES = (
    {f"geosite-{c}": f"{BASE}/geo/geosite/{c}.list" for c in ["cn", "gfw", *BIGCO]}
    | {"geosite-ai": f"{BASE}/geo/geosite/category-ai-%21cn.list",
       "lite-cn": f"{BASE}/geo-lite/geosite/cn.list",
       "geoip-cn": f"{BASE}/geo/geoip/cn.list"}
)

ROOT = Path(__file__).parent
CACHE = ROOT / ".cache"
DIST = ROOT / "dist"

PRIVATE_CIDRS = ["10.0.0.0/8", "172.16.0.0/12", "127.0.0.0/8", "192.168.0.0/16"]

GENERAL = """\
bypass-system = true
skip-proxy = 10.0.0.0/8, 172.16.0.0/12, localhost, *.local, captive.apple.com
tun-excluded-routes = 10.0.0.0/8, 100.64.0.0/10, 127.0.0.0/8, 169.254.0.0/16, 172.16.0.0/12, 192.0.0.0/24, 192.0.2.0/24, 192.88.99.0/24, 198.51.100.0/24, 203.0.113.0/24, 224.0.0.0/4, 255.255.255.255/32, 239.255.255.250/32
ipv6 = false
private-ip-answer = true
icmp-auto-reply = true
dns-direct-fallback-proxy = false
udp-policy-not-supported-behaviour = REJECT
always-reject-url-rewrite = false
use-local-host-item-for-proxy = false"""

# DoH by hostname only (IP-literal DoH not usable); [Host] pins bootstrap the
# hostnames for locally-resolved (non-#proxy) DoH. #proxy DoH hostnames resolve
# remotely on the proxy side, no pin needed there.
DNS_PUB_BREAKWALL = """\
dns-server = https://cloudflare-dns.com/dns-query#proxy, https://dns.google/dns-query#proxy
fallback-dns-server = https://dns.alidns.com/dns-query, https://doh.pub/dns-query
proxy-dns-server = https://dns.alidns.com/dns-query, https://doh.pub/dns-query
dns-direct-system = true"""

DNS_PUB_BACKCN = """\
dns-server = https://cloudflare-dns.com/dns-query, https://dns.google/dns-query
fallback-dns-server = system
proxy-dns-server = https://cloudflare-dns.com/dns-query
dns-direct-system = true"""

# home-dns always rides the proxy back home (single path, no at-home special case).
# proxy-dns-server bootstraps the node hostname itself (must NOT loop through #proxy):
# Breakwall (in CN) uses AliDNS and DNSPod. BackCN (abroad) uses Cloudflare.
DNS_HOME_BREAKWALL = f"""\
dns-server = {INTERNAL_DNS}#proxy
fallback-dns-server = system
proxy-dns-server = https://dns.alidns.com/dns-query, https://doh.pub/dns-query
dns-direct-system = false"""

DNS_HOME_BACKCN = f"""\
dns-server = {INTERNAL_DNS}#proxy
fallback-dns-server = system
proxy-dns-server = https://cloudflare-dns.com/dns-query
dns-direct-system = false"""

HOSTS_CN = """\
[Host]
dns.alidns.com = 223.5.5.5
doh.pub = 1.12.12.12"""

HOSTS_ABROAD = """\
[Host]
cloudflare-dns.com = 1.1.1.1
dns.google = 8.8.4.4"""

URL_REWRITE_BREAKWALL = """\
[URL Rewrite]
^https?://(www.)?g.cn($|/.*) https://www.google.com$2 302
^https?://(www.)?google.cn($|/.*) https://www.google.com$2 302"""


def fetch(name: str, url: str) -> str:
    CACHE.mkdir(exist_ok=True)
    cached = CACHE / f"{name}.list"
    try:
        with urllib.request.urlopen(url, timeout=30) as r:
            text = r.read().decode()
        if not text.strip() or text.lstrip().startswith("<"):
            raise ValueError(f"Invalid rule list: {name}")
        cached.write_text(text)
        return text
    except OSError as e:
        if cached.exists():
            print(f"WARN: fetch {name} failed ({e}), using cached copy", file=sys.stderr)
            return cached.read_text()
        raise


def domain_rules(text: str, policy: str) -> list[str]:
    out = []
    for ln in text.splitlines():
        ln = ln.strip()
        if not ln or ln.startswith("#"):
            continue
        if ln.startswith("+."):
            out.append(f"DOMAIN-SUFFIX,{ln[2:]},{policy}")
        elif re.fullmatch(r"[\w.-]+", ln):
            out.append(f"DOMAIN,{ln},{policy}")
        else:
            print(f"WARN: skip unrecognized domain line: {ln}", file=sys.stderr)
    return out


def ip_rules(cidrs, policy: str, no_resolve: bool = True) -> list[str]:
    tail = ",no-resolve" if no_resolve else ""
    out = []
    for ln in cidrs:
        ln = ln.strip()
        if not ln or ln.startswith("#"):
            continue
        # All profiles disable IPv6. Skip IPv6 networks in the upstream lists.
        if ":" in ln:
            continue
        if re.fullmatch(r"[0-9.]+/\d+", ln):
            out.append(f"IP-CIDR,{ln},{policy}{tail}")
        else:
            print(f"WARN: skip unrecognized cidr line: {ln}", file=sys.stderr)
    return out


def render_blocks(blocks: list[tuple[str, list[str]]]) -> list[str]:
    """TOC of all block headers up front, then each block repeats its header."""
    out = ["# " + "=" * 24 + " blocks " + "=" * 24]
    out += [f"# {i}. {desc}" for i, (desc, _) in enumerate(blocks, 1)]
    out.append("# " + "=" * 56)
    seen = set()
    for i, (desc, lines) in enumerate(blocks, 1):
        out += ["", f"# ----- {i}. {desc} -----"]
        for line in lines:
            if line not in seen:
                out.append(line)
                seen.add(line)
    return out


def routing(data: dict[str, str], direction: str, size: str) -> list[str]:
    light = size == "light"
    backcn = direction == "backcn"
    blocks = [(
        "LAN: home and campus networks -> PROXY; other private networks -> DIRECT",
        [*ip_rules(INTERNAL_PROXY_CIDRS, "PROXY"), *ip_rules(PRIVATE_CIDRS, "DIRECT")],
    )]
    if backcn:
        companies = []
        for c in BIGCO:
            companies.append(f"# {c}")
            companies += domain_rules(data[f"geosite-{c}"], "DIRECT")
        blocks += [
            ("AI -> DIRECT", domain_rules(data["geosite-ai"], "DIRECT")),
            ("GFW -> DIRECT", domain_rules(data["geosite-gfw"], "DIRECT")),
            ("Companies -> DIRECT", companies),
        ]

    cn, final = ("PROXY", "DIRECT") if backcn else ("DIRECT", "PROXY")
    # Only BackCN resolves unmatched domains for the CN IP check.
    if light:
        domains = domain_rules(data["lite-cn"], cn)
        ips = [f"GEOIP,CN,{cn}" + ("" if backcn else ",no-resolve")]
    else:
        domains = domain_rules(data["geosite-cn"], cn)
        ips = ip_rules(data["geoip-cn"].splitlines(), cn, no_resolve=not backcn)
    if not domains or not ips:
        raise ValueError(f"Missing CN rules for {direction}-{size}")
    blocks += [
        (f"CN domains and IPs -> {cn}", domains + ips),
        (f"Other traffic -> {final}", [f"FINAL,{final}"]),
    ]
    return render_blocks(blocks)


def main() -> None:
    data = {name: fetch(name, url) for name, url in SOURCES.items()}
    # Raw GitHub URLs need real files at the old paths. Keep them on full rules.
    variants = {
        "breakwall": ("global", HOSTS_CN, URL_REWRITE_BREAKWALL,
                      {"public": DNS_PUB_BREAKWALL, "home": DNS_HOME_BREAKWALL}),
        "backcn": ("china", HOSTS_ABROAD, "",
                   {"public": DNS_PUB_BACKCN, "home": DNS_HOME_BACKCN}),
    }
    DIST.mkdir(exist_ok=True)
    for direction, (legacy, hosts, extra, dns_options) in variants.items():
        for size in ("light", "full"):
            rules = routing(data, direction, size)
            count = sum(1 for r in rules if r and not r.startswith("#"))
            for kind, dns in dns_options.items():
                name = f"{direction}-{size}-{kind}-dns.conf"
                body = "\n".join([
                    f"# {name} generated by build.py on {date.today()}",
                    "# Source: MetaCubeX/meta-rules-dat (meta branch)",
                    "[General]", GENERAL, dns, "", hosts, "", "[Rule]", *rules,
                ])
                if extra:
                    body += f"\n\n{extra}"
                content = (body + "\n").encode()
                (DIST / name).write_bytes(content)
                if size == "full":
                    (DIST / f"{legacy}-{kind}-dns.conf").write_bytes(content)
                print(f"{name}: {count} rules, {len(content)} bytes")


if __name__ == "__main__":
    main()
