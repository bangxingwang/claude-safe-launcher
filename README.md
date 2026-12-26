<div align="center">

# 🛡️ Claude 安全启动器 (Claude Safe Launcher)

**v5.0.0：只允许新加坡原生直连。首次使用必须先绑定新加坡 eSIM 基准；未绑定、出口不是新加坡、开启代理/TUN，或 IP 纯净度不达标时，红灯禁止启动。使用中一旦偏离，立即强制结束 Claude。**

[![Release](https://img.shields.io/github/v/release/bangxingwang/claude-safe-launcher?label=Release&color=blue)](https://github.com/bangxingwang/claude-safe-launcher/releases/tag/v5.0.0)
[![Platform](https://img.shields.io/badge/Platform-macOS%2013%2B%20(Apple%20Silicon)%20%7C%20Windows-lightgrey)](#-立即下载v500)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](./LICENSE)

简体中文 | [English](./README_EN.md)

</div>

---

## v5.0.0 做什么

启动器在打开 Claude Desktop、Claude Duet 或 Claude Code 之前，做 12 项新加坡直连风控体检。它**不会**替你翻墙，也**不会**帮你打开 Clash、Surge 或其他代理。

- **新加坡原生直连**：Cloudflare、ip-api、ipinfo 至少两个源都成功，并且全部判定为新加坡 (SG)，才算出口合格。
- **强制绑定基准**：尚未绑定新加坡 eSIM 基准时为**红灯**，禁止启动。请先连上新加坡直连网络，点击「绑定当前 SG 基准」锁定后再启动。绑定按钮本身不会因为红灯被禁用，所以新用户可以先绑定，再重新体检。
- **严禁代理 / TUN**：系统代理、PAC/WPAD、Clash / Surge / Mihomo 等 TUN 接管、代理环境变量，都会红灯阻断。
- **IP 纯净度**：区分新加坡蜂窝/原生运营商与机房、代理、高风险 IP。机房、代理标记或风险分过高会红灯。
- **非 SG 瞬间强杀**：Mac 版在切网、代理或 TUN 变化时先做本地检查；平时默认每 3 秒复核出口。一旦非 SG、偏离已绑定基准、出现代理/TUN，或尚未绑定基准，会强制结束 Claude 相关进程。
- **其他检查**：IPv6 / DNS 泄漏、核心域名与地区不可用跳转、第三方 `ANTHROPIC_BASE_URL`、第三方 `claude-duet` 会话共享进程、CodexBar / OpenUsage 轮询、时区与时钟偏差、claude.ai 与 api.anthropic.com 出口一致性。

黄灯仍可能出现在国内公共 DNS、时钟偏差、时区偏移不是 UTC+8、附属域名异常等提醒上。黄灯需要确认后才能启动，但**未绑定基准不是黄灯，而是红灯**。

---

## 首次绑定

1. 连接新加坡原生 eSIM 直连网络（例如 ZTE U60 Pro 或手机新加坡热点）。
2. 完全关闭 Clash / Surge 的系统代理和 TUN。
3. 打开「Claude 安全启动器」。此时如果还没绑定基准，顶部会是红灯，启动按钮不可用。
4. 点击「绑定基准」或「绑定当前 SG 基准」。只有当前是无代理、纯净的新加坡直连时才会绑定成功。
5. 重新体检。绿灯可以启动；仍有红灯时按报告处理。
6. 使用期间请保持启动器打开。Mac 版关闭主窗口后仍会在菜单栏继续守护。

---

## ⬇️ 立即下载（v5.0.0）

| 文件 | 适用系统 | 大小 | SHA-256 |
| --- | --- | --- | --- |
| [**Claude-Safe-Launcher-Mac.dmg**](https://github.com/bangxingwang/claude-safe-launcher/releases/download/v5.0.0/Claude-Safe-Launcher-Mac.dmg) | Apple Silicon Mac，macOS 13 及以上 | 1,113,445 字节 | `2cc004ad326c33ad0803da9b16757ceef6f1f2fe5411f946b6060659c196a1ca` |
| [**Claude-Safe-Launcher-Windows.zip**](https://github.com/bangxingwang/claude-safe-launcher/releases/download/v5.0.0/Claude-Safe-Launcher-Windows.zip) | Windows，需先安装 Python 3 | 18,822 字节 | `302fe1637769267e77d7d502aa4db21b86422803ef4c57be78cf99a15acbd794` |

所有版本见 [Releases 页面](https://github.com/bangxingwang/claude-safe-launcher/releases)。

> 🚀 **百度网盘镜像**：[https://pan.baidu.com/s/1YyxmwH5KxOfn_Jz2SkDE1w?pwd=3qbm](https://pan.baidu.com/s/1YyxmwH5KxOfn_Jz2SkDE1w?pwd=3qbm)（提取码：`3qbm`）。网盘目录为 `/Claude安全启动器/`。

下载后建议核对 SHA-256：

```bash
shasum -a 256 Claude-Safe-Launcher-Mac.dmg
```

```powershell
Get-FileHash .\Claude-Safe-Launcher-Windows.zip -Algorithm SHA256
```

Mac 应用为临时签名（adhoc），未经过 Apple 公证。首次打开请在「应用程序」中右键点击 →「打开」。仅支持 Apple Silicon。

---

## 隐私

- 不读取、不上传 Claude 账号、密码、Cookie 或聊天记录。
- 为判断出口，会访问公开的 IP 查询服务（Cloudflare、ip-api、ipinfo、proxycheck.io）以及 Claude / Anthropic 相关域名。
- 基准、设置和守护日志只保存在本机。
- 发布包已检查，不含本机用户名路径。

Windows 版源码在 [`windows/`](./windows/)。
