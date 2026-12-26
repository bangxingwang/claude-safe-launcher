<div align="center">

# 🛡️ Claude Safe Launcher (Claude 安全启动器)

**v5.0.0: only a native Singapore direct connection is allowed. Bind the Singapore eSIM baseline before the first launch. If the baseline is missing, the exit is not Singapore, a proxy/TUN is on, or IP purity fails, launch is blocked with a red light. If the exit drifts while Claude is running, Claude is force-quit.**

[![Release](https://img.shields.io/github/v/release/bangxingwang/claude-safe-launcher?label=Release&color=blue)](https://github.com/bangxingwang/claude-safe-launcher/releases/tag/v5.0.0)
[![Platform](https://img.shields.io/badge/Platform-macOS%2013%2B%20(Apple%20Silicon)%20%7C%20Windows-lightgrey)](#-download-v500)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](./LICENSE)

[简体中文](./README.md) | English

</div>

---

## What v5.0.0 does

Before opening Claude Desktop, Claude Duet, or Claude Code, the launcher runs a 12-point Singapore direct-connection check. It does **not** provide a proxy, and it does **not** turn on Clash, Surge, or any other proxy.

- **Native Singapore exit**: at least two of Cloudflare, ip-api, and ipinfo must succeed, and every successful source must report Singapore (SG).
- **Baseline is mandatory**: if the Singapore eSIM baseline has not been bound, the result is **red** and launch is blocked. Connect to the Singapore direct network, click **绑定当前 SG 基准** (Bind current SG baseline), then launch. The bind button stays available while the light is red, so a new user can bind first and check again.
- **No proxy / TUN**: system proxy, PAC/WPAD, Clash / Surge / Mihomo TUN takeover, and proxy environment variables are red and block launch.
- **IP purity**: Singapore mobile/native carrier exits are distinguished from datacenter, proxy, and high-risk IPs.
- **Kill switch**: on Mac, network, proxy, and TUN changes are checked locally first; otherwise the exit is rechecked about every 3 seconds. A non-SG exit, a drift from the bound baseline, a proxy/TUN, or a missing baseline force-quits Claude processes.
- **Other checks**: IPv6/DNS leaks, core domains and region-unavailable redirects, unofficial `ANTHROPIC_BASE_URL`, third-party `claude-duet` session-sharing processes, CodexBar / OpenUsage pollers, time zone and clock skew, and whether claude.ai and api.anthropic.com see the same exit.

A yellow light can still appear for domestic public DNS, clock skew, a UTC offset other than UTC+8, or a secondary domain error. Yellow requires confirmation. **A missing baseline is red, not yellow.**

---

## First bind

1. Connect to a native Singapore eSIM direct network (for example ZTE U60 Pro or a Singapore phone hotspot).
2. Fully turn off Clash / Surge system proxy and TUN.
3. Open Claude Safe Launcher. Before the baseline is bound, the light is red and launch is blocked.
4. Click the bind-baseline button. Binding succeeds only on a clean, proxy-free Singapore direct connection.
5. Run the check again. Green can launch. If it is still red, follow the report.
6. Keep the launcher open while using Claude. On Mac, closing the main window leaves the menu-bar guard running.

---

## ⬇️ Download (v5.0.0)

| File | Platform | Size | SHA-256 |
| --- | --- | --- | --- |
| [**Claude-Safe-Launcher-Mac.dmg**](https://github.com/bangxingwang/claude-safe-launcher/releases/download/v5.0.0/Claude-Safe-Launcher-Mac.dmg) | Apple Silicon Mac, macOS 13 or later | 1,113,445 bytes | `2cc004ad326c33ad0803da9b16757ceef6f1f2fe5411f946b6060659c196a1ca` |
| [**Claude-Safe-Launcher-Windows.zip**](https://github.com/bangxingwang/claude-safe-launcher/releases/download/v5.0.0/Claude-Safe-Launcher-Windows.zip) | Windows, Python 3 required | 18,822 bytes | `302fe1637769267e77d7d502aa4db21b86422803ef4c57be78cf99a15acbd794` |

See all versions on the [Releases page](https://github.com/bangxingwang/claude-safe-launcher/releases).

> 🚀 **Baidu Netdisk mirror**: [https://pan.baidu.com/s/1YyxmwH5KxOfn_Jz2SkDE1w?pwd=3qbm](https://pan.baidu.com/s/1YyxmwH5KxOfn_Jz2SkDE1w?pwd=3qbm) (access code: `3qbm`). Folder: `/Claude安全启动器/`.

The Mac app is ad-hoc signed and not notarized by Apple. On first launch, right-click it in Applications and choose Open. Apple Silicon only.

---

## Privacy

- The launcher does not read or upload Claude account data, passwords, cookies, or chats.
- Exit checks query public IP services (Cloudflare, ip-api, ipinfo, proxycheck.io) and Claude / Anthropic domains.
- Baseline, settings, and guard logs stay on the local machine.
- Release packages were checked and do not contain the local username path.

Windows source is in [`windows/`](./windows/).
