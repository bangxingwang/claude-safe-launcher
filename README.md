<div align="center">

# 🛡️ Claude 安全启动器 (Claude Safe Launcher)

**打开 Claude / Duet / Claude Code 之前，先给网络出口做一次 10 项体检：只有全绿灯才放行，使用中出口异常会自动退出 Claude。**

[![Release](https://img.shields.io/github/v/release/bangxingwang/claude-safe-launcher?label=Release&color=blue)](https://github.com/bangxingwang/claude-safe-launcher/releases/tag/v4.1.0)
[![Platform](https://img.shields.io/badge/Platform-macOS%2013%2B%20(Apple%20Silicon)%20%7C%20Windows-lightgrey)](#-立即下载v410)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](./LICENSE)
[![Stars](https://img.shields.io/github/stars/bangxingwang/claude-safe-launcher?style=social)](https://github.com/bangxingwang/claude-safe-launcher/stargazers)
[![Source](https://img.shields.io/badge/Windows%20%E6%BA%90%E7%A0%81-%E5%B7%B2%E5%BC%80%E6%BA%90-orange)](./windows/)

简体中文 | [English](./README_EN.md)

[立即下载](#-立即下载v410) · [为什么需要它](#-为什么需要它) · [核心能力](#-核心能力) · [工作原理](#-工作原理) · [快速上手](#-快速上手) · [隐私承诺](#-隐私与安全承诺) · [FAQ](#-常见问题-faq)

</div>

---

## 😣 为什么需要它

很多人用 Claude 时，风险不在账号本身，而在**网络出口悄悄变了却没人提醒**：换了个 Wi-Fi、代理软件崩了、IPv6 绕过了代理、终端没带上代理变量……等发现时，Claude 往往已经在一个不受支持的出口上跑了一阵子。

| 场景 | 直接打开 Claude | 用 Claude 安全启动器 |
| --- | --- | --- |
| 📶 切错了本地 Wi-Fi / 换了网络 | 直接连上，出口可能已经变了 | 启动前重新核验出口国家和 IP，出口落在不支持地区就**红灯拦截** |
| 🔌 代理意外断开 / 只开了本机端口没开系统代理或 TUN | 桌面版可能悄悄走直连 | 对比「核验出口」和「直连出口」，发现桌面端可能直连就**红灯拦截**；使用中出口异常会**自动退出 Claude** |
| 🌐 IPv6 或 DNS 泄漏 | 肉眼看不到 | 检查 IPv6 出口国家是否与 IPv4 一致、是否落在不支持地区；检查核心域名连通性和 claude.ai 看到的出口，并提示系统 DNS 是否含国内公共 DNS |
| 🕒 电脑时区与出口地区不一致 | 不会有任何提示 | **黄灯提示**时区偏移不一致（同样不放行，处理后再启动） |
| 🔁 Claude Code 被设置了第三方中转地址 | 请求可能被转发到非官方接口 | 检查 `ANTHROPIC_BASE_URL`，发现非官方中转地址就**红灯拦截** |

> 说明：启动器是一个**检查 + 启动 + 守护**工具，它不会替你翻墙，也不会修改你的代理节点。

---

## ✨ 核心能力

以下能力全部来自仓库中公开的 Windows 源码（`windows/claude_safe_check.py`），Mac 版提供同样的三个启动按钮和「IP 异常秒退」守护。

- **🚦 10 项启动前体检，红黄绿灯分级**
  1. 代理与出口国家核验（出口 IP、国家/地区）
  2. IP 纯净度与类型评估（住宅 / 运营商，还是机房 / 云主机 / 公共代理特征）
  3. 出口稳定性记忆（与上次成功启动时的出口国家比较）
  4. IPv6 泄漏检测
  5. DNS 与全域名连通性检查（claude.ai、claude.com、anthropic.com 等核心域名及附属域名）
  6. 浏览器与终端出口一致性（系统代理、终端环境变量、TUN、本机代理端口、直连出口对比）
  7. 系统时区与时间同步（本机时区偏移 vs 出口时区偏移）
  8. Claude Code 与第三方风险扫描（`ANTHROPIC_BASE_URL`、CodexBar / OpenUsage 等用量轮询工具）
  9. Claude Duet 专项兼容检查（claude.ai 与 claude.com 出口国家是否一致、Duet 是否在当前地区开放）
  10. 浏览器 WebRTC / DNS 快捷复核（给出 browserleaks、checkcc.org 链接，需人工在浏览器里看一眼）
- **🔒 只有全绿灯才放行**：每次点击启动都会**重新检测**，只要有黄灯或红灯就不会打开。
- **🖱️ 一键启动三个入口**：「启动 Claude」「Duet」「Code」。Windows 上没装官方 Duet 客户端时，Duet 会用默认浏览器打开网页版；启动 Code 时，如果检测到代理，会自动给新开的终端注入代理环境变量。
- **🛡️ 运行期持续守护（IP 异常秒退）**：启动器窗口保持打开期间，约每 2 秒复查一次出口。出口落到不支持地区、claude.ai 显示地区不可用、IPv6 出口异常时，会退出 Claude；出口探测连续失败 3 次也会退出。
- **🧰 一键修复（Windows）**：清除 `~/.claude/settings.json` / `settings.local.json` 里的第三方 `ANTHROPIC_BASE_URL`（修改前会备份为 `*.bak-safe-launcher`）；如果只发现本机代理端口而系统代理和 TUN 都没开，会尝试打开 Clash Verge / Clash for Windows，并在 Windows 上打开系统代理。修完会自动重新检测。
- **📄 详细报告**：点「报告」可以看到每一项的实测值和结论。
- **⌨️ 命令行模式**：`--json` 输出检测结果，`--find` 查看找到的 Claude / Duet / Code 路径，`--self-test` 运行内置自测，`--launch` / `--launch-duet` / `--launch-code` 检测通过后启动。

---

## 🧭 工作原理

```mermaid
flowchart TD
    A["打开 Claude 安全启动器"] --> B["自动识别代理路径<br/>TUN / 系统代理 / 环境变量 / 本机端口"]
    B --> C["10 项网络体检<br/>出口 IP 与国家 · IP 类型 · 上次出口 · IPv6<br/>DNS 与域名 · 出口一致性 · 时区 · 第三方中转 · Duet"]
    C --> D{"综合结论"}
    D -- "🟢 全绿" --> E["放行：可点击 启动 Claude / Duet / Code"]
    D -- "🟡 有黄灯" --> F["不放行：列出原因<br/>可点「一键修复」或手动处理后重新检测"]
    D -- "🔴 有红灯" --> F
    F --> C
    E --> G["启动前再次重新检测"]
    G -- "仍为全绿" --> H["启动目标程序<br/>记录本次出口 IP 与国家"]
    G -- "出现黄灯或红灯" --> F
    H --> I["运行期守护：约每 2 秒复查出口<br/>（需保持启动器窗口打开）"]
    I -- "出口正常" --> I
    I -- "出口异常 / 连续 3 次探测失败" --> J["自动退出 Claude"]
```

---

## ⬇️ 立即下载（v4.1.0）

| 文件 | 适用系统 | 大小 | SHA-256 |
| --- | --- | --- | --- |
| [**Claude-Safe-Launcher-Mac.dmg**](https://github.com/bangxingwang/claude-safe-launcher/releases/download/v4.1.0/Claude-Safe-Launcher-Mac.dmg) | Apple Silicon（M1–M4）Mac，macOS 13 及以上 | 819 KB | `7c0a6b538dffca84aba0442f93a9202825089fab2e93353074844bc3f31206a2` |
| [**Claude-Safe-Launcher-Windows.zip**](https://github.com/bangxingwang/claude-safe-launcher/releases/download/v4.1.0/Claude-Safe-Launcher-Windows.zip) | Windows，需先安装 Python 3 | 16.3 KB | `079b1e5dcbf43591605a9150dfdc68af355cafa03485e9074d7f17cd8cdb7d1c` |

所有版本见 [Releases 页面](https://github.com/bangxingwang/claude-safe-launcher/releases)。

> 🚀 **百度网盘高速镜像（永久有效）**：[https://pan.baidu.com/s/1YyxmwH5KxOfn_Jz2SkDE1w?pwd=3qbm](https://pan.baidu.com/s/1YyxmwH5KxOfn_Jz2SkDE1w?pwd=3qbm)（提取码：`3qbm`），内含 Mac 和 Windows 两个安装包。

**下载后建议核对 SHA-256：**

```bash
# macOS 终端
shasum -a 256 Claude-Safe-Launcher-Mac.dmg
```

```powershell
# Windows PowerShell
Get-FileHash .\Claude-Safe-Launcher-Windows.zip -Algorithm SHA256
```

输出应与上表完全一致；不一致请不要运行，重新下载。

---

## 🔐 隐私与安全承诺

- **不碰账号数据**：程序不读取、不收集、不上传你的 Claude 账号、密码、Cookie 或聊天记录。源码中没有任何读取这些数据的逻辑。
- **没有遥测**：没有统计、埋点或向作者回传数据的代码。
- **会访问哪些网站**：为了判断出口，检测时会请求公开的 IP 查询服务 `ipinfo.io`、`www.cloudflare.com/cdn-cgi/trace`、`ip-api.com`、`api64.ipify.org`，并访问 Claude / Anthropic 的相关域名检查连通性。这些服务会像你平时访问网站一样看到你的出口 IP；除此之外不会发送其他信息。
- **本机只保存一项记录**：上次成功启动时的出口 IP 和国家，保存在 `%APPDATA%\ClaudeSafeLauncher\last-launch.json`（Windows），仅用于「出口稳定性记忆」。
- **会改动什么**：只有点击「一键修复」时，Windows 版才可能修改 Claude Code 配置中的 `ANTHROPIC_BASE_URL`（先备份）和 Windows 系统代理设置。平时检测不会改任何设置。
- **干净构建**：发布的安装包已检查，不包含本地编译路径或个人信息。
- **源码可审计**：Windows 版完整 Python 源码已在 [`windows/`](./windows/) 公开，采用 MIT 协议。macOS 版的 Swift 源码暂未包含在本仓库，Mac 版以经过 SHA-256 校验的 Apple Silicon `.dmg` 形式发布。

---

## 🚀 快速上手

### macOS（Apple Silicon）

1. 下载 [`Claude-Safe-Launcher-Mac.dmg`](https://github.com/bangxingwang/claude-safe-launcher/releases/download/v4.1.0/Claude-Safe-Launcher-Mac.dmg) 并打开。
2. 把「Claude 安全启动器」拖进「应用程序」。
3. 第一次打开：这个应用是临时签名（adhoc），没有经过 Apple 公证。如果提示无法验证开发者，请在「应用程序」里**右键点击应用 →「打开」**，再确认一次「打开」。
4. 打开后会自动检测。**全绿灯**后，分别点击「启动 Claude」「Duet」「Code」。
5. 使用期间请保持启动器窗口打开，守护才会持续工作。

### Windows

1. 先安装[官方 Python 3](https://www.python.org/downloads/)，安装时勾选 **Add python.exe to PATH**。
2. 下载并解压 [`Claude-Safe-Launcher-Windows.zip`](https://github.com/bangxingwang/claude-safe-launcher/releases/download/v4.1.0/Claude-Safe-Launcher-Windows.zip)。
3. 双击「打开启动器.bat」（「开始检测.bat」「启动Claude.bat」作用相同）。启动器会在本机 `127.0.0.1` 打开一个页面，并自动开始检测。
4. **全绿灯**后，分别点击「启动 Claude」「Duet」「Code」。
5. 使用期间请保持启动器的命令行窗口和页面打开。出口异常时会退出 Claude。

---

## ❓ 常见问题 FAQ

<details>
<summary><b>Mac 提示「无法验证开发者」或「已损坏，无法打开」怎么办？</b></summary>

这是因为应用使用临时签名（adhoc），没有经过 Apple 公证，并不代表文件损坏。

1. 在「应用程序」中**右键点击「Claude 安全启动器」→「打开」**，在弹窗中再点「打开」。之后就可以正常双击打开。
2. 如果仍提示「已损坏」，在终端执行下面的命令清除下载隔离标记，然后再打开：

```bash
xattr -cr "/Applications/Claude 安全启动器.app"
```

打开前建议先按上文核对 SHA-256。
</details>

<details>
<summary><b>绿灯、黄灯、红灯分别代表什么？</b></summary>

- 🟢 **绿灯**：所有检查项通过，显示「体检通过，可以启动」。
- 🟡 **黄灯**：发现需要注意的问题，例如出口像机房 / 云主机、出口国家与上次启动不同、系统 DNS 含国内公共 DNS、时区偏移不一致、附属域名异常、发现用量轮询工具、Duet 在当前地区未开放等。
- 🔴 **红灯**：发现明确风险，例如无法获取出口、出口位于不支持地区、IPv6 出口异常、核心域名异常、claude.ai 看到的出口位于不支持地区、桌面端可能直连、检测到第三方中转地址等。

**注意：当前版本只有全绿灯才允许启动。只要有黄灯或红灯，都会显示「检测未通过，不能启动」。** 请按报告中的原因处理（或点「一键修复」）后重新检测。
</details>

<details>
<summary><b>会不会读取我的 Claude 账号密码或聊天记录？</b></summary>

不会。程序不读取账号、密码、Cookie 或聊天记录，也没有遥测。它只会为了判断出口访问公开的 IP 查询服务和 Claude 相关域名，详见[隐私与安全承诺](#-隐私与安全承诺)。Windows 版源码已公开，可以自行检查。
</details>

<details>
<summary><b>Intel Mac 支持吗？Windows 需要什么环境？</b></summary>

- **Intel Mac：不支持。** Mac 版只支持 Apple Silicon（M1–M4），需要 macOS 13 及以上。
- **Windows：** 需要先安装官方 Python 3（安装时勾选 Add python.exe to PATH）。程序只使用 Python 标准库，不需要额外安装第三方包。
</details>

<details>
<summary><b>关掉启动器窗口后还有保护吗？</b></summary>

没有。运行期守护只在启动器保持打开时工作，所以使用 Claude 期间请保持启动器窗口打开。
</details>

<details>
<summary><b>为什么我明明开了代理，还是红灯？</b></summary>

常见原因是只开了代理软件的本机端口，却没有打开系统代理或 TUN，这时桌面版 Claude 可能仍走直连。可以点「一键修复」，或在代理软件里打开系统代理 / TUN 后重新检测。点「报告」可以看到每一项的实测值。
</details>

---

## 📂 仓库结构

```
.
├── README.md          # 中文说明
├── README_EN.md       # English README
├── LICENSE            # MIT
└── windows/           # Windows 版完整源码（Python 3，仅标准库）
    ├── claude_safe_check.py
    ├── 打开启动器.bat
    ├── 开始检测.bat
    ├── 启动Claude.bat
    └── 使用说明.txt
```

本地运行 Windows 源码：

```powershell
py -3 windows\claude_safe_check.py --gui
py -3 windows\claude_safe_check.py --self-test
```

---

## ⚠️ 免责声明

- 本项目是非官方的第三方工具，与 Anthropic 没有任何关联，也未获得其认可。Claude 是 Anthropic 的商标。
- 检测结果基于公开 IP 数据库和网络探测，可能存在误差，仅供参考。
- 本工具不能保证账号安全，也不能替代你遵守 Claude / Anthropic 的服务条款和所在地区的法律法规。使用本工具产生的任何后果由使用者自行承担。

## 📄 开源协议

本项目基于 [MIT License](./LICENSE) 开源。

## ⭐ Star History

如果这个工具帮到了你，欢迎点一个 Star ⭐

<a href="https://www.star-history.com/#bangxingwang/claude-safe-launcher&Date">
  <img src="https://api.star-history.com/svg?repos=bangxingwang/claude-safe-launcher&type=Date" alt="Star History Chart" width="600">
</a>

## 👤 作者

**小兴兴 / [@bangxingwang](https://github.com/bangxingwang)**
