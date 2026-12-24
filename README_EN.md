<div align="center">

# 🛡️ Claude Safe Launcher (Claude 安全启动器)

**Run a 10-point check on your network exit before opening Claude, Duet, or Claude Code. Launch only when everything is green, and Claude is quit automatically if the exit goes bad while you work.**

[![Release](https://img.shields.io/github/v/release/bangxingwang/claude-safe-launcher?label=Release&color=blue)](https://github.com/bangxingwang/claude-safe-launcher/releases/tag/v4.1.0)
[![Platform](https://img.shields.io/badge/Platform-macOS%2013%2B%20(Apple%20Silicon)%20%7C%20Windows-lightgrey)](#-download-v410)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](./LICENSE)
[![Stars](https://img.shields.io/github/stars/bangxingwang/claude-safe-launcher?style=social)](https://github.com/bangxingwang/claude-safe-launcher/stargazers)
[![Source](https://img.shields.io/badge/Windows%20source-open-orange)](./windows/)

[简体中文](./README.md) | English

[Download](#-download-v410) · [Why](#-why-you-need-it) · [Features](#-features) · [How it works](#-how-it-works) · [Quick start](#-quick-start) · [Privacy](#-privacy--security) · [FAQ](#-faq)

</div>

---

## 😣 Why you need it

For many Claude users the risk is not the account itself but a **network exit that quietly changes without warning**: you joined the wrong Wi-Fi, the proxy app crashed, IPv6 bypassed the proxy, or the terminal never picked up the proxy variables. By the time you notice, Claude may already have been running on an unsupported exit for a while.

| Scenario | Opening Claude directly | With Claude Safe Launcher |
| --- | --- | --- |
| 📶 Joined the wrong Wi-Fi / switched networks | Connects right away, possibly on a different exit | Re-checks the exit country and IP before launch and **blocks with a red light** if the exit is in an unsupported region |
| 🔌 Proxy dropped / only the local proxy port is on, no system proxy or TUN | The desktop app may silently go direct | Compares the checked exit with the direct exit and **blocks with a red light** if the desktop app may be going direct; quits Claude automatically if the exit goes bad while running |
| 🌐 IPv6 or DNS leak | Invisible to the eye | Checks whether the IPv6 exit country matches IPv4 and is supported; checks core-domain reachability and the exit seen by claude.ai, and flags domestic public DNS servers |
| 🕒 Computer time zone differs from the exit region | No warning at all | **Yellow light** when the time-zone offsets differ (launch is still held until resolved) |
| 🔁 Claude Code pointed at a third-party relay | Requests may be forwarded to an unofficial endpoint | Checks `ANTHROPIC_BASE_URL` and **blocks with a red light** if an unofficial relay is configured |

> Note: the launcher **checks, launches, and watches**. It does not provide a proxy and does not change your proxy nodes.

---

## ✨ Features

Everything below comes from the published Windows source (`windows/claude_safe_check.py`). The Mac build offers the same three launch buttons and the same "IP anomaly auto-quit" guard.

- **🚦 10 pre-launch checks with green / yellow / red results**
  1. Proxy and exit-country verification (exit IP and country/region)
  2. IP purity and type (residential / ISP vs. datacenter / cloud host / public proxy signals)
  3. Exit stability memory (compares with the exit country of the last successful launch)
  4. IPv6 leak detection
  5. DNS and domain reachability (core domains such as claude.ai, claude.com, anthropic.com, plus auxiliary domains)
  6. Browser and terminal exit consistency (system proxy, terminal environment variables, TUN, local proxy ports, direct exit comparison)
  7. System time zone (local UTC offset vs. exit UTC offset)
  8. Claude Code and third-party risk scan (`ANTHROPIC_BASE_URL`, usage pollers such as CodexBar / OpenUsage)
  9. Claude Duet compatibility (whether claude.ai and claude.com see the same country, and whether Duet is available in the current region)
  10. Browser WebRTC / DNS manual review (links to browserleaks and checkcc.org for you to check in a browser)
- **🔒 Launch only on all green**: every launch click **runs the checks again**, and any yellow or red result blocks the launch.
- **🖱️ One-click launch for three targets**: "启动 Claude" (Claude), "Duet", and "Code". On Windows, if the official Duet client is not installed, Duet opens the web version in your default browser. When launching Code, detected proxy settings are injected into the new terminal.
- **🛡️ Runtime guard (IP anomaly auto-quit)**: while the launcher window stays open, the exit is re-checked about every 2 seconds. Claude is quit if the exit lands in an unsupported region, claude.ai reports the region as unavailable, or the IPv6 exit is abnormal; it is also quit after 3 consecutive failed exit probes.
- **🧰 One-click repair (Windows)**: removes a third-party `ANTHROPIC_BASE_URL` from `~/.claude/settings.json` / `settings.local.json` (backing the file up as `*.bak-safe-launcher` first). If only a local proxy port is found and neither the system proxy nor TUN is on, it tries to open Clash Verge / Clash for Windows and, on Windows, enables the system proxy. It re-runs the checks afterwards.
- **📄 Detailed report**: the "报告" (Report) button shows the measured value and conclusion of every check.
- **⌨️ Command line**: `--json` prints the result, `--find` shows the detected Claude / Duet / Code paths, `--self-test` runs the built-in self-test, and `--launch` / `--launch-duet` / `--launch-code` launch after a passing check.

---

## 🧭 How it works

```mermaid
flowchart TD
    A["Open Claude Safe Launcher"] --> B["Detect proxy path<br/>TUN / system proxy / env vars / local port"]
    B --> C["10-point network check<br/>exit IP & country · IP type · last exit · IPv6<br/>DNS & domains · consistency · time zone · relays · Duet"]
    C --> D{"Overall result"}
    D -- "🟢 All green" --> E["Allowed: click Launch Claude / Duet / Code"]
    D -- "🟡 Any yellow" --> F["Blocked: reasons listed<br/>use One-click repair or fix manually, then re-check"]
    D -- "🔴 Any red" --> F
    F --> C
    E --> G["Re-check right before launch"]
    G -- "Still all green" --> H["Launch target<br/>remember this exit IP and country"]
    G -- "Yellow or red appeared" --> F
    H --> I["Runtime guard: re-check exit about every 2 s<br/>(keep the launcher window open)"]
    I -- "Exit OK" --> I
    I -- "Exit abnormal / 3 failed probes in a row" --> J["Quit Claude automatically"]
```

---

## ⬇️ Download (v4.1.0)

| File | Platform | Size | SHA-256 |
| --- | --- | --- | --- |
| [**Claude-Safe-Launcher-Mac.dmg**](https://github.com/bangxingwang/claude-safe-launcher/releases/download/v4.1.0/Claude-Safe-Launcher-Mac.dmg) | Apple Silicon (M1–M4) Mac, macOS 13 or later | 819 KB | `7c0a6b538dffca84aba0442f93a9202825089fab2e93353074844bc3f31206a2` |
| [**Claude-Safe-Launcher-Windows.zip**](https://github.com/bangxingwang/claude-safe-launcher/releases/download/v4.1.0/Claude-Safe-Launcher-Windows.zip) | Windows, Python 3 required | 16.3 KB | `079b1e5dcbf43591605a9150dfdc68af355cafa03485e9074d7f17cd8cdb7d1c` |

See all versions on the [Releases page](https://github.com/bangxingwang/claude-safe-launcher/releases).

> 🚀 **Baidu Netdisk mirror (China, no expiry)**: [https://pan.baidu.com/s/1YyxmwH5KxOfn_Jz2SkDE1w?pwd=3qbm](https://pan.baidu.com/s/1YyxmwH5KxOfn_Jz2SkDE1w?pwd=3qbm) (access code: `3qbm`). Contains both the Mac and Windows packages.

**Verify the SHA-256 after downloading:**

```bash
# macOS Terminal
shasum -a 256 Claude-Safe-Launcher-Mac.dmg
```

```powershell
# Windows PowerShell
Get-FileHash .\Claude-Safe-Launcher-Windows.zip -Algorithm SHA256
```

The output must match the table exactly. If it does not, do not run the file; download it again.

---

## 🔐 Privacy & security

- **No account data**: the program does not read, collect, or upload your Claude account, password, cookies, or chat history. The source contains no logic that reads any of these.
- **No telemetry**: there is no analytics, tracking, or reporting back to the author.
- **Which sites are contacted**: to determine your exit, a check queries the public IP lookup services `ipinfo.io`, `www.cloudflare.com/cdn-cgi/trace`, `ip-api.com`, and `api64.ipify.org`, and visits Claude / Anthropic domains to test reachability. Like any website you visit, these services see your exit IP; nothing else is sent.
- **One local record**: the exit IP and country of the last successful launch are stored in `%APPDATA%\ClaudeSafeLauncher\last-launch.json` (Windows), used only for the exit stability check.
- **What it may change**: only when you click One-click repair, the Windows build may edit `ANTHROPIC_BASE_URL` in the Claude Code settings (after a backup) and the Windows system proxy settings. Normal checks change nothing.
- **Clean build**: the released packages were checked and contain no local build paths or personal information.
- **Auditable source**: the full Python source of the Windows build is published in [`windows/`](./windows/) under the MIT License. The Swift source of the macOS build is not yet included in this repository; the Mac build is distributed as a SHA-256-verified Apple Silicon `.dmg`.

---

## 🚀 Quick start

### macOS (Apple Silicon)

1. Download [`Claude-Safe-Launcher-Mac.dmg`](https://github.com/bangxingwang/claude-safe-launcher/releases/download/v4.1.0/Claude-Safe-Launcher-Mac.dmg) and open it.
2. Drag "Claude 安全启动器" into Applications.
3. First launch: the app is ad-hoc signed and not notarized by Apple. If macOS says the developer cannot be verified, **right-click the app in Applications → Open**, then confirm Open once more.
4. The check starts automatically. Once **everything is green**, click "启动 Claude", "Duet", or "Code".
5. Keep the launcher window open while you use Claude so the guard keeps running.

### Windows

1. Install [official Python 3](https://www.python.org/downloads/) and tick **Add python.exe to PATH** during setup.
2. Download and unzip [`Claude-Safe-Launcher-Windows.zip`](https://github.com/bangxingwang/claude-safe-launcher/releases/download/v4.1.0/Claude-Safe-Launcher-Windows.zip).
3. Double-click "打开启动器.bat" ("开始检测.bat" and "启动Claude.bat" do the same thing). The launcher opens a page on local `127.0.0.1` and starts checking automatically.
4. Once **everything is green**, click "启动 Claude", "Duet", or "Code".
5. Keep the launcher's console window and page open while using Claude. Claude is quit if the exit goes bad.

---

## ❓ FAQ

<details>
<summary><b>macOS says the developer cannot be verified, or the app "is damaged and can't be opened". What do I do?</b></summary>

The app is ad-hoc signed and not notarized by Apple. This does not mean the file is damaged.

1. In Applications, **right-click "Claude 安全启动器" → Open**, then click Open in the dialog. After that you can open it with a normal double-click.
2. If it still says the app is damaged, clear the download quarantine flag in Terminal and open it again:

```bash
xattr -cr "/Applications/Claude 安全启动器.app"
```

Verifying the SHA-256 first, as described above, is recommended.
</details>

<details>
<summary><b>What do green, yellow, and red mean?</b></summary>

- 🟢 **Green**: every check passed; the launcher shows that the check passed and launching is allowed.
- 🟡 **Yellow**: something deserves attention, e.g. the exit looks like a datacenter / cloud host, the exit country differs from the last launch, system DNS includes domestic public DNS, time-zone offsets differ, an auxiliary domain fails, a usage poller is running, or Duet is not available in the current region.
- 🔴 **Red**: a clear risk, e.g. the exit cannot be determined, the exit is in an unsupported region, the IPv6 exit is abnormal, a core domain fails, claude.ai sees an exit in an unsupported region, the desktop app may be going direct, or a third-party relay address is configured.

**Note: in the current version, launching is allowed only when everything is green. Any yellow or red result blocks the launch.** Fix the listed reasons (or click One-click repair) and check again.
</details>

<details>
<summary><b>Does it read my Claude password or chat history?</b></summary>

No. It does not read your account, password, cookies, or chat history, and it has no telemetry. It only contacts public IP lookup services and Claude-related domains to determine your exit; see [Privacy & security](#-privacy--security). The Windows source is published, so you can check for yourself.
</details>

<details>
<summary><b>Are Intel Macs supported? What does Windows need?</b></summary>

- **Intel Macs: not supported.** The Mac build supports Apple Silicon (M1–M4) only and requires macOS 13 or later.
- **Windows:** install official Python 3 first (tick Add python.exe to PATH). The program uses only the Python standard library; no third-party packages are needed.
</details>

<details>
<summary><b>Am I still protected after closing the launcher?</b></summary>

No. The runtime guard works only while the launcher stays open, so keep the launcher window open while using Claude.
</details>

<details>
<summary><b>My proxy is on, so why do I still get a red light?</b></summary>

A common cause is that only the proxy app's local port is running while the system proxy or TUN is off; the Claude desktop app may then still connect directly. Click One-click repair, or enable the system proxy / TUN in your proxy app and check again. The Report button shows the measured value of every check.
</details>

---

## 📂 Repository layout

```
.
├── README.md          # Chinese README
├── README_EN.md       # English README
├── LICENSE            # MIT
└── windows/           # Full Windows source (Python 3, standard library only)
    ├── claude_safe_check.py
    ├── 打开启动器.bat
    ├── 开始检测.bat
    ├── 启动Claude.bat
    └── 使用说明.txt
```

Run the Windows source locally:

```powershell
py -3 windows\claude_safe_check.py --gui
py -3 windows\claude_safe_check.py --self-test
```

---

## ⚠️ Disclaimer

- This is an unofficial third-party tool. It is not affiliated with or endorsed by Anthropic. Claude is a trademark of Anthropic.
- Results rely on public IP databases and network probes, may be inaccurate, and are for reference only.
- This tool cannot guarantee account safety and does not replace your obligation to follow the Claude / Anthropic terms of service and the laws of your region. You use it at your own risk.

## 📄 License

Released under the [MIT License](./LICENSE).

## ⭐ Star History

If this tool helped you, a Star ⭐ is appreciated.

<a href="https://www.star-history.com/#bangxingwang/claude-safe-launcher&Date">
  <img src="https://api.star-history.com/svg?repos=bangxingwang/claude-safe-launcher&type=Date" alt="Star History Chart" width="600">
</a>

## 👤 Author

**小兴兴 / [@bangxingwang](https://github.com/bangxingwang)**
