# Shadowrocket 分流配置

`backcn` 用于人在国外访问国内网站（回国），`breakwall` 用于人在国内访问国外网站（出国）。配置包含分流规则和 DNS，代理节点单独添加。

两张表按 `[Rule]` 的匹配顺序排列，命中第一条后停止。条数来自 2026-12-24 的配置，随每周更新变化。公共 DNS 和家庭 DNS 使用相同的分流规则。

## backcn · 回国

| 匹配项 | Light 轻量版 | Full 完整版 |
|---|---|---|
| 内网地址 | 家庭和校园网段走代理，其他私网直连 | 家庭和校园网段走代理，其他私网直连 |
| 非中国区 AI 域名 | 250 条，直连 | 250 条，直连 |
| GFW 列表中的域名 | 4,434 条，直连 | 4,434 条，直连 |
| 11 家厂商的域名 | 3,786 条，直连 | 3,786 条，直连 |
| 中国域名 | `geo-lite/geosite/cn.list`，6,855 条，走回国节点 | `geo/geosite/cn.list`，108,691 条，走回国节点 |
| 中国 IPv4 | `GEOIP,CN,PROXY`，查 Shadowrocket 内置 GeoIP 库 | `geo/geoip/cn.list`，逐条匹配配置中的 4,111 个 IPv4 网段，命中走回国节点 |
| 以上均未命中 | `FINAL,DIRECT`，直连 | `FINAL,DIRECT`，直连 |
| **规则总数** | **15,335 条** | **121,281 条** |
| 公共 DNS | [下载 backcn-light-public-dns](https://raw.githubusercontent.com/ysakura99/shadowrocket-conf/main/dist/backcn-light-public-dns.conf) | [下载 backcn-full-public-dns](https://raw.githubusercontent.com/ysakura99/shadowrocket-conf/main/dist/backcn-full-public-dns.conf) |
| 家庭 DNS | [下载 backcn-light-home-dns](https://raw.githubusercontent.com/ysakura99/shadowrocket-conf/main/dist/backcn-light-home-dns.conf) | [下载 backcn-full-home-dns](https://raw.githubusercontent.com/ysakura99/shadowrocket-conf/main/dist/backcn-full-home-dns.conf) |

两版都先匹配直连例外，再匹配中国域名。例如，`apple.com.cn` 和 `google.cn` 直连，`baidu.com` 走回国节点。域名未命中时，两版都会解析域名，再按 IPv4 地址判断是否回国。

11 家厂商包括 Apple、Amazon、Microsoft、Akamai、Fastly、Google、Cloudflare、Netflix、Telegram、Twitter 和 Facebook。两版都只列出厂商域名，不单列厂商 IP 网段。

## breakwall · 出国

| 匹配项 | Light 轻量版 | Full 完整版 |
|---|---|---|
| 内网地址 | 家庭和校园网段走代理，其他私网直连 | 家庭和校园网段走代理，其他私网直连 |
| 中国域名 | `geo-lite/geosite/cn.list`，6,855 条，直连 | `geo/geosite/cn.list`，108,691 条，直连 |
| 已知的中国 IPv4 | `GEOIP,CN,DIRECT,no-resolve`，查 Shadowrocket 内置 GeoIP 库 | `geo/geoip/cn.list`，4,111 条 `IP-CIDR` 规则均带 `no-resolve`，命中直连 |
| 以上均未命中 | `FINAL,PROXY`，走代理 | `FINAL,PROXY`，走代理 |
| **规则总数** | **6,865 条** | **112,811 条** |
| 公共 DNS | [下载 breakwall-light-public-dns](https://raw.githubusercontent.com/ysakura99/shadowrocket-conf/main/dist/breakwall-light-public-dns.conf) | [下载 breakwall-full-public-dns](https://raw.githubusercontent.com/ysakura99/shadowrocket-conf/main/dist/breakwall-full-public-dns.conf) |
| 家庭 DNS | [下载 breakwall-light-home-dns](https://raw.githubusercontent.com/ysakura99/shadowrocket-conf/main/dist/breakwall-light-home-dns.conf) | [下载 breakwall-full-home-dns](https://raw.githubusercontent.com/ysakura99/shadowrocket-conf/main/dist/breakwall-full-home-dns.conf) |

两版都不加载回国版的 AI、GFW 和厂商直连例外。`no-resolve` 表示不会为了匹配 IP 规则额外查询 DNS。若请求只提供域名，且该域名只在 Full 的中国域名表里，Light 走代理，Full 直连。

两版的 `[URL Rewrite]` 都将 `g.cn` 和 `google.cn` 重定向到 `www.google.com`。

## 内网和 DNS

- **内网**：家庭网段 `192.168.8.0/24`、`192.168.18.0/24` 和校园网段 `192.168.38.0/24`、`192.168.39.0/24` 走当前选中的代理节点。节点需要能访问目标网段。其余 `192.168.0.0/16` 地址以及 `10.0.0.0/8`、`172.16.0.0/12`、`127.0.0.0/8` 直连。所有配置均设置 `ipv6 = false`，不列出 IPv6 网段。
- **公共 DNS**：出国时通过代理请求 Cloudflare 和 Google DoH，用阿里和腾讯 DoH 解析节点域名；回国时直连 Cloudflare 和 Google DoH。两种方向的直连域名都使用系统 DNS。
- **家庭 DNS**：通过代理查询 `192.168.8.2`，失败时回退到系统 DNS。节点域名单独解析，避免先连代理才能解析代理地址。

## 怎么导入

1. 长按配置链接，复制链接地址。打开 Shadowrocket 的「配置」页。
2. 点右上角「+」，粘贴链接，点「下载」。下载后点文件，选「使用配置」。
3. 回到首页，选好出国或回国节点，把「全局路由」设为「配置」，打开连接。

更新时，在「配置」页左滑远程文件，点「更新」。旧链接 `global-*` 对应出国 `breakwall`，`china-*` 对应回国 `backcn`，均继续更新完整版。

## 构建

GitHub Actions 每周一 03:00 UTC 从 [MetaCubeX/meta-rules-dat](https://github.com/MetaCubeX/meta-rules-dat) 更新规则。也可以在仓库根目录运行：

```sh
uv run build.py
uv run test_profiles.py
```

家庭网段和 DNS 在 `build.py` 顶部设置。产物写入 `dist/`，包括 8 份配置和 4 份旧链接的兼容副本。下载失败时，脚本会提示并使用已有缓存；没有缓存时构建失败。
