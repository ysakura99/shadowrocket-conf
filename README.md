# Shadowrocket 分流配置

先按你所在的位置选方向。首次使用或 VPN 经常断开时，建议先试轻量版。配置只包含分流规则和 DNS，代理节点要单独添加。

| 使用场景 | 推荐配置 | 默认分流 |
|---|---|---|
| **人在国内，出国访问国外网站** | [breakwall 轻量版 · 公共 DNS](https://raw.githubusercontent.com/ysakura99/shadowrocket-conf/main/dist/breakwall-light-public-dns.conf) | 国内网站直连，其余走代理 |
| **人在国外，回国访问国内网站** | [backcn 轻量版 · 公共 DNS](https://raw.githubusercontent.com/ysakura99/shadowrocket-conf/main/dist/backcn-light-public-dns.conf) | 国内网站走回国节点，其余直连 |

## 怎么导入

1. 长按配置链接，复制链接地址。打开 Shadowrocket 的「配置」页。
2. 点右上角「+」，粘贴链接，点「下载」。下载后点文件，选「使用配置」。
3. 回到首页，选好出国或回国节点，把「全局路由」设为「配置」，打开连接。

更新时，在「配置」页左滑远程文件，点「更新」。旧链接 `global-*` 对应出国 `breakwall`，`china-*` 对应回国 `backcn`。旧链接继续更新完整版。要换成轻量版，需要添加新链接。

## 全部下载

普通用户选**公共 DNS**。只有代理节点能访问家里的 `192.168.8.2:53` 时，才选**家庭 DNS**。

| 方向 | DNS | 轻量版 `light` | 完整版 `full` |
|---|---|---|---|
| 出国 `breakwall` | 公共 | [下载](https://raw.githubusercontent.com/ysakura99/shadowrocket-conf/main/dist/breakwall-light-public-dns.conf) | [下载](https://raw.githubusercontent.com/ysakura99/shadowrocket-conf/main/dist/breakwall-full-public-dns.conf) |
| 出国 `breakwall` | 家庭 | [下载](https://raw.githubusercontent.com/ysakura99/shadowrocket-conf/main/dist/breakwall-light-home-dns.conf) | [下载](https://raw.githubusercontent.com/ysakura99/shadowrocket-conf/main/dist/breakwall-full-home-dns.conf) |
| 回国 `backcn` | 公共 | [下载](https://raw.githubusercontent.com/ysakura99/shadowrocket-conf/main/dist/backcn-light-public-dns.conf) | [下载](https://raw.githubusercontent.com/ysakura99/shadowrocket-conf/main/dist/backcn-full-public-dns.conf) |
| 回国 `backcn` | 家庭 | [下载](https://raw.githubusercontent.com/ysakura99/shadowrocket-conf/main/dist/backcn-light-home-dns.conf) | [下载](https://raw.githubusercontent.com/ysakura99/shadowrocket-conf/main/dist/backcn-full-home-dns.conf) |

## 轻量版和完整版怎么选

**先试轻量版。** 如果国内网站走错线路，尤其是小众网站或使用海外 CDN 的网站，换同方向、同 DNS 的完整版对照。

| 规则或功能 | 完整版 `full` | 轻量版 `light` |
|---|---|---|
| 中国域名 | MetaCubeX `geo/geosite/cn.list`，约 11 万条 | MetaCubeX `geo-lite/geosite/cn.list`，约 7 千条 |
| 中国 IPv4 | 配置内列出中国 IPv4 网段 | 用 Shadowrocket 自带的 GeoIP 数据库判断 |
| 出国 `breakwall` | 国内直连，未匹配走代理 | 同完整版 |
| 回国 `backcn` | 国内走代理，未匹配直连 | 同完整版 |
| 回国优先直连的域名 | 非中国区 AI、GFW 列表、下列 11 家厂商 | 同完整版 |
| 单独列出的厂商 IP 网段 | 无 | 无 |
| 家庭网段 | `192.168.8.0/24`、`192.168.18.0/24` 走代理 | 同完整版 |
| DNS | 公共 DNS 或家庭 DNS | 同完整版 |
| IPv6 网段 | 无，`ipv6 = false` | 同完整版 |
| 规则总数（每周变化） | 出国约 11 万条，回国约 12 万条 | 出国约 7 千条，回国约 1.5 万条 |

11 家厂商：Apple、Amazon、Microsoft、Akamai、Fastly、Google、Cloudflare、Netflix、Telegram、Twitter、Facebook。回国时先匹配这些域名，再匹配中国域名。例如，`apple.com.cn` 和 `google.cn` 直连，`baidu.com` 走回国节点。

两版均无需另行下载规则集。规则数和文件大小不代表 iOS 实际内存占用。

## 分流和 DNS 细节

- **出国**：中国域名和已知中国 IP 直连。IP 规则带 `no-resolve`，未命中域名表的请求不会为匹配 IP 额外查 DNS，默认走代理。
- **回国**：未命中域名规则时，按解析出的 IP 判断是否回国。使用 IP 地址直接访问时，域名例外不生效。
- **公共 DNS**：出国时通过代理请求 Cloudflare 和 Google DoH，用阿里和腾讯 DoH 解析节点域名；回国时直连 Cloudflare 和 Google DoH。两种方向的直连域名都使用系统 DNS。
- **家庭 DNS**：通过代理查询 `192.168.8.2`，失败时回退到系统 DNS。节点域名单独解析，避免先连代理才能解析代理地址。

## 构建

GitHub Actions 每周一 03:00 UTC 从 [MetaCubeX/meta-rules-dat](https://github.com/MetaCubeX/meta-rules-dat) 更新规则。也可以在仓库根目录运行：

```sh
uv run build.py
uv run test_profiles.py
```

家庭网段和 DNS 在 `build.py` 顶部设置。产物写入 `dist/`，包括 8 份配置和 4 份旧链接的兼容副本。下载失败时，脚本会提示并使用已有缓存；没有缓存时构建失败。
