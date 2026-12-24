#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Claude Safe Launcher for Windows, with the same three launch buttons as Mac."""

from __future__ import annotations

import glob
import json
import os
import shutil
import socket
import ssl
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import webbrowser
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Dict, List, Optional, Tuple
from urllib.parse import urlparse

_ORIG_GETADDRINFO = socket.getaddrinfo
_FETCH_LOCK = threading.Lock()
_PROXY_URL = ""

SUPPORTED = {
    "AL", "DZ", "AD", "AO", "AG", "AR", "AM", "AU", "AT", "AZ",
    "BS", "BH", "BD", "BB", "BE", "BZ", "BJ", "BT", "BO", "BA",
    "BW", "BR", "BN", "BG", "BF", "BI", "CV", "KH", "CM", "CA",
    "CF", "TD", "CL", "CO", "KM", "CG", "CD", "CR", "CI", "HR",
    "CY", "CZ", "DK", "DJ", "DM", "DO", "EC", "EG", "SV", "GQ",
    "ER", "EE", "SZ", "ET", "FJ", "FI", "FR", "GA", "GM", "GE",
    "DE", "GH", "GR", "GD", "GT", "GN", "GW", "GY", "HT", "HN",
    "HU", "IS", "IN", "ID", "IQ", "IE", "IL", "IT", "JM", "JP",
    "JO", "KZ", "KE", "KI", "KW", "KG", "LA", "LV", "LB", "LS",
    "LR", "LY", "LI", "LT", "LU", "MG", "MW", "MY", "MV", "ML",
    "MT", "MH", "MR", "MU", "MX", "FM", "MD", "MC", "MN", "ME",
    "MA", "MZ", "NA", "NR", "NP", "NL", "NZ", "NI", "NE", "NG",
    "MK", "NO", "OM", "PK", "PW", "PS", "PA", "PG", "PY", "PE",
    "PH", "PL", "PT", "QA", "RO", "RW", "KN", "LC", "VC", "WS",
    "SM", "ST", "SA", "SN", "RS", "SC", "SL", "SG", "SK", "SI",
    "SB", "SO", "ZA", "KR", "SS", "ES", "LK", "SD", "SR", "SE",
    "CH", "TW", "TJ", "TZ", "TH", "TL", "TG", "TO", "TT", "TN",
    "TR", "TM", "TV", "UG", "UA", "AE", "GB", "US", "UY", "UZ",
    "VU", "VA", "VN", "ZM", "ZW",
    "PR", "GU", "VI", "AS", "MP", "UM",
    "GF", "GP", "MQ", "RE", "YT", "NC", "PF", "WF", "PM", "BL", "MF",
    "AW", "CW", "SX", "BQ",
    "GI", "BM", "KY", "VG", "AI", "MS", "TC", "FK", "SH", "IO",
    "GG", "JE", "IM", "AX", "FO", "GL", "SJ", "CK", "NU", "TK",
}

DUET_UNAVAILABLE = {
    "GB", "CH", "AT", "BE", "BG", "HR", "CY", "CZ", "DK", "EE", "FI", "FR",
    "DE", "GR", "HU", "IE", "IT", "LV", "LT", "LU", "MT", "NL", "PL", "PT",
    "RO", "SK", "SI", "ES", "SE", "IS", "LI", "NO",
}

CORE_DOMAINS = [
    "claude.ai", "claude.com", "anthropic.com", "api.anthropic.com",
    "platform.claude.com", "code.claude.com",
]
EXTRA_DOMAINS = [
    "support.claude.com", "downloads.claude.ai", "claudeusercontent.com",
    "cdn.growthbook.io",
]
CN_DNS = {
    "223.5.5.5", "223.6.6.6", "119.29.29.29", "119.28.28.28",
    "114.114.114.114", "114.114.115.115", "180.76.76.76", "1.2.4.8", "210.2.4.8",
}
DATACENTER_WORDS = [
    "cloudflare", "digitalocean", "amazon", "aws", "google cloud", "microsoft",
    "azure", "linode", "akamai", "vultr", "hetzner", "ovh", "alibaba", "aliyun",
    "tencent", "oracle", "datacamp", "m247", "contabo", "leaseweb", "hosting",
    "datacenter", "data center", "vps",
]


def _ipv4_getaddrinfo(host, port, family=0, type=0, proto=0, flags=0):
    return _ORIG_GETADDRINFO(host, port, socket.AF_INET, type, proto, flags)


def is_unsupported(code: str) -> bool:
    value = (code or "").strip().upper()
    return (not value) or (value not in SUPPORTED)


def port_open(port: int) -> bool:
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(0.4)
    try:
        sock.connect(("127.0.0.1", port))
        return True
    except Exception:
        return False
    finally:
        sock.close()


def parse_proxy_url(raw: str) -> str:
    text = (raw or "").strip()
    if not text:
        return ""
    if "://" not in text:
        text = "http://" + text
    parsed = urlparse(text)
    if not parsed.hostname or not parsed.port:
        return ""
    scheme = "http" if parsed.scheme.startswith("socks") else (parsed.scheme or "http")
    if scheme not in ("http", "https"):
        scheme = "http"
    return "%s://%s:%s" % (scheme, parsed.hostname, parsed.port)


def windows_system_proxy() -> str:
    if sys.platform != "win32":
        return ""
    try:
        import winreg
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Internet Settings")
        enable, _ = winreg.QueryValueEx(key, "ProxyEnable")
        if not enable:
            return ""
        server, _ = winreg.QueryValueEx(key, "ProxyServer")
        text = str(server or "")
        if "=" in text:
            parts = {}
            for item in text.split(";"):
                if "=" in item:
                    name, value = item.split("=", 1)
                    parts[name.strip().lower()] = value.strip()
            text = parts.get("https") or parts.get("http") or parts.get("socks") or ""
        return parse_proxy_url(text)
    except Exception:
        return ""


def mac_system_proxy() -> str:
    if sys.platform != "darwin":
        return ""
    try:
        out = subprocess.check_output(["/usr/sbin/scutil", "--proxy"], text=True, errors="replace", timeout=4)
    except Exception:
        return ""
    values = {}
    for line in out.splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            values[key.strip()] = value.strip()
    if values.get("HTTPSEnable") == "1":
        return parse_proxy_url("%s:%s" % (values.get("HTTPSProxy", ""), values.get("HTTPSPort", "")))
    if values.get("HTTPEnable") == "1":
        return parse_proxy_url("%s:%s" % (values.get("HTTPProxy", ""), values.get("HTTPPort", "")))
    if values.get("SOCKSEnable") == "1":
        return parse_proxy_url("%s:%s" % (values.get("SOCKSProxy", ""), values.get("SOCKSPort", "")))
    return ""


def env_proxy() -> str:
    for key in ("HTTPS_PROXY", "https_proxy", "HTTP_PROXY", "http_proxy", "ALL_PROXY", "all_proxy"):
        value = parse_proxy_url(os.environ.get(key) or "")
        if value:
            return value
    return ""


def tun_active() -> bool:
    try:
        if sys.platform == "darwin":
            out = subprocess.check_output(["/sbin/route", "-n", "get", "default"], text=True, errors="replace", timeout=3)
            for line in out.splitlines():
                if "interface:" in line:
                    iface = line.split(":", 1)[-1].strip()
                    return iface.startswith("utun") or iface.startswith("tun") or iface.startswith("ppp")
        elif sys.platform == "win32":
            out = subprocess.check_output(["route", "print", "0.0.0.0"], text=True, errors="replace", timeout=4).lower()
            return ("wintun" in out) or ("clash" in out) or ("meta" in out) or ("sing" in out)
    except Exception:
        return False
    return False


def detect_proxy() -> Dict[str, object]:
    system = windows_system_proxy() or mac_system_proxy()
    env = env_proxy()
    local = ""
    for port in (7897, 7890, 7891, 1080):
        if port_open(port):
            local = "http://127.0.0.1:%d" % port
            break
    tun = tun_active()
    chosen = ""
    summary = "自动 · 当前实际出口"
    if tun:
        summary = "自动 · TUN 全局"
    elif system:
        chosen = system
        summary = "自动 · 系统代理 %s" % system
    elif env:
        chosen = env
        summary = "自动 · 环境变量 %s" % env
    elif local:
        chosen = local
        summary = "自动 · 本机端口 %s" % local
    return {
        "system": system,
        "env": env,
        "local": local,
        "tun": tun,
        "chosen": chosen,
        "summary": summary,
        "gui_covered": bool(tun or system),
        "cli_covered": bool(tun or env or chosen),
    }


def refresh_proxy() -> Dict[str, object]:
    global _PROXY_URL
    info = detect_proxy()
    _PROXY_URL = "" if info.get("tun") else str(info.get("chosen") or "")
    return info


def fetch(url: str, timeout: int = 8, ipv6: bool = False, use_proxy: bool = True) -> Tuple[int, str, str]:
    req = urllib.request.Request(url, headers={"User-Agent": "ClaudeSafeLauncher/4.2"})
    handlers = []
    if use_proxy and _PROXY_URL and not ipv6:
        handlers.append(urllib.request.ProxyHandler({"http": _PROXY_URL, "https": _PROXY_URL}))
    else:
        handlers.append(urllib.request.ProxyHandler({}))
    handlers.append(urllib.request.HTTPSHandler(context=ssl.create_default_context()))
    opener = urllib.request.build_opener(*handlers)
    with _FETCH_LOCK:
        previous = socket.getaddrinfo
        if not ipv6:
            socket.getaddrinfo = _ipv4_getaddrinfo  # type: ignore[assignment]
        try:
            with opener.open(req, timeout=timeout) as resp:
                body = resp.read().decode("utf-8", "replace")
                return resp.getcode() or 0, body, ""
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", "replace") if exc.fp else ""
            return exc.code, body, ""
        except Exception as exc:
            return 0, "", str(exc)
        finally:
            socket.getaddrinfo = previous


def parse_trace(text: str) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for line in text.splitlines():
        if "=" in line:
            key, value = line.split("=", 1)
            out[key.strip()] = value.strip()
    return out


def lookup_ip(ip: str) -> Dict[str, str]:
    code, body, _ = fetch("https://ipinfo.io/%s/json" % ip)
    if code and body:
        try:
            data = json.loads(body)
            return {
                "country": str(data.get("country") or "").upper(),
                "org": str(data.get("org") or ""),
                "timezone": str(data.get("timezone") or ""),
                "city": str(data.get("city") or ""),
            }
        except Exception:
            pass
    return {"country": "", "org": "", "timezone": "", "city": ""}


def current_exit() -> Dict[str, str]:
    info = {"ok": "0", "ip": "", "country": "", "city": "", "org": "", "timezone": "", "error": ""}
    code, body, err = fetch("https://ipinfo.io/json")
    if body:
        try:
            data = json.loads(body)
            info["ip"] = str(data.get("ip") or "")
            info["country"] = str(data.get("country") or "").upper()
            info["city"] = str(data.get("city") or "")
            info["org"] = str(data.get("org") or "")
            info["timezone"] = str(data.get("timezone") or "")
        except Exception:
            pass
    code2, body2, err2 = fetch("https://www.cloudflare.com/cdn-cgi/trace")
    trace = parse_trace(body2)
    info["ip"] = info["ip"] or trace.get("ip", "")
    info["country"] = info["country"] or (trace.get("loc") or "").upper()
    if not info["ip"] or not info["country"]:
        info["error"] = err or err2 or "无法确认当前出口"
        return info
    info["ok"] = "1"
    return info


def ipv6_exit() -> Optional[str]:
    try:
        infos = socket.getaddrinfo("api64.ipify.org", 443, socket.AF_INET6, socket.SOCK_STREAM)
        if not infos:
            return None
    except Exception:
        return None
    _code, body, _err = fetch("https://api64.ipify.org", ipv6=True)
    text = (body or "").strip()
    if ":" in text and " " not in text:
        return text
    return None


def data_dir() -> str:
    if sys.platform == "win32":
        root = os.environ.get("APPDATA") or os.path.expanduser("~")
        path = os.path.join(root, "ClaudeSafeLauncher")
    elif sys.platform == "darwin":
        path = os.path.join(os.path.expanduser("~"), "Library", "Application Support", "ClaudeSafeLauncher")
    else:
        path = os.path.join(os.path.expanduser("~"), ".claude-safe-launcher")
    os.makedirs(path, exist_ok=True)
    return path


def load_last_launch() -> Optional[Dict[str, str]]:
    path = os.path.join(data_dir(), "last-launch.json")
    if not os.path.exists(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
        if isinstance(data, dict):
            return data
    except Exception:
        return None
    return None


def save_last_launch(ip: str, country: str) -> None:
    path = os.path.join(data_dir(), "last-launch.json")
    with open(path, "w", encoding="utf-8") as handle:
        json.dump({"ip": ip, "country": country}, handle, ensure_ascii=False)


def quality_of(ip: str, org: str) -> Dict[str, object]:
    hosting = False
    proxy_flag = False
    mobile = False
    detail = org or "未知运营商"
    code, body, _ = fetch("http://ip-api.com/json/%s?fields=status,country,isp,org,as,hosting,proxy,mobile,query" % ip)
    if body:
        try:
            data = json.loads(body)
            hosting = bool(data.get("hosting"))
            proxy_flag = bool(data.get("proxy"))
            mobile = bool(data.get("mobile"))
            detail = "%s；%s" % (data.get("isp") or "", data.get("org") or org)
        except Exception:
            pass
    text = ("%s %s" % (org, detail)).lower()
    keyword = any(word in text for word in DATACENTER_WORDS)
    if hosting or proxy_flag or keyword:
        return {"tier": "datacenter", "label": "机房 / 云主机 / 公共代理特征", "detail": detail}
    if mobile or org:
        return {"tier": "residential", "label": "住宅 / 运营商", "detail": detail}
    return {"tier": "unknown", "label": "未能确认 IP 类型", "detail": detail}


def probe_domain(host: str) -> Tuple[bool, int, str]:
    code, body, err = fetch("https://%s" % host, timeout=8)
    if code == 0:
        return False, 0, err or "无法连接"
    if host == "claude.ai" and "app-unavailable-in-region" in (body or "").lower():
        return False, code, "地区不可用"
    return True, code, ""


def local_dns_servers() -> List[str]:
    servers: List[str] = []
    if sys.platform == "win32":
        try:
            out = subprocess.check_output(["ipconfig", "/all"], text=True, errors="replace", timeout=5)
        except Exception:
            return servers
        for line in out.splitlines():
            if "DNS" in line.upper() or "DNS Servers" in line or "DNS 服务器" in line:
                parts = line.split(":")
                if len(parts) > 1:
                    value = parts[-1].strip()
                    if value:
                        servers.append(value)
    else:
        try:
            out = subprocess.check_output(["/usr/sbin/scutil", "--dns"], text=True, errors="replace", timeout=5)
            for line in out.splitlines():
                if "nameserver" in line:
                    servers.append(line.split(":")[-1].strip())
        except Exception:
            pass
    return servers


def read_base_url() -> str:
    env_val = (os.environ.get("ANTHROPIC_BASE_URL") or "").strip()
    if env_val:
        return env_val
    home = os.path.expanduser("~")
    for rel in [os.path.join(".claude", "settings.json"), os.path.join(".claude", "settings.local.json")]:
        path = os.path.join(home, rel)
        if not os.path.exists(path):
            continue
        try:
            with open(path, "r", encoding="utf-8") as handle:
                data = json.load(handle)
            direct = str(data.get("ANTHROPIC_BASE_URL") or "").strip()
            nested = str((data.get("env") or {}).get("ANTHROPIC_BASE_URL") or "").strip()
            if direct:
                return direct
            if nested:
                return nested
        except Exception:
            continue
    return ""


def duet_split(ip_a: str, loc_a: str, ip_b: str, loc_b: str) -> bool:
    a = (loc_a or "").strip().upper()
    b = (loc_b or "").strip().upper()
    if not a or not b:
        return ip_a != ip_b
    if is_unsupported(a) or is_unsupported(b):
        return True
    return a != b


def poller_notes() -> List[str]:
    notes: List[str] = []
    try:
        if sys.platform == "win32":
            out = subprocess.check_output(["tasklist"], text=True, errors="replace", timeout=5).lower()
        else:
            out = subprocess.check_output(["ps", "-axo", "comm="], text=True, errors="replace", timeout=5).lower()
        if "codexbar" in out:
            notes.append("CodexBar 正在运行")
        if "openusage" in out:
            notes.append("OpenUsage 正在运行")
    except Exception:
        pass
    return notes


def consistency_light(proxy: Dict[str, object], exit_info: Dict[str, str], direct: Dict[str, str]) -> Tuple[str, str, str]:
    measured = "系统代理=%s；终端环境变量=%s；TUN=%s；本机端口=%s；核验出口 %s %s；直连出口 %s %s" % (
        "是" if proxy.get("system") else "否",
        "是" if proxy.get("env") else "否",
        "是" if proxy.get("tun") else "否",
        proxy.get("local") or "无",
        exit_info.get("country") or "",
        exit_info.get("ip") or "",
        direct.get("country") or "",
        direct.get("ip") or "",
    )
    if proxy.get("local") and not proxy.get("tun") and not proxy.get("system"):
        return "red", measured, "当前只发现本机代理端口，系统代理和 TUN 都没开。桌面版 Claude 可能仍走直连。"
    if (
        exit_info.get("ok") == "1"
        and direct.get("ok") == "1"
        and is_unsupported(direct.get("country") or "")
        and not is_unsupported(exit_info.get("country") or "")
        and not proxy.get("gui_covered")
        and not proxy.get("tun")
    ):
        return "red", measured, "直连出口仍在不支持地区，桌面端可能泄漏"
    if proxy.get("chosen") and not proxy.get("cli_covered"):
        return "yellow", measured, "普通终端可能还没带上代理变量"
    return "green", measured, "当前路径可以覆盖桌面端和命令行，或本机本来就是同一出口"


def run_check() -> Dict[str, object]:
    proxy = refresh_proxy()
    items: List[Dict[str, str]] = []
    red: List[str] = []
    yellow: List[str] = []

    def add(item_id: int, title: str, light: str, measured: str, conclusion: str) -> None:
        items.append({
            "id": str(item_id),
            "title": title,
            "light": light,
            "measured": measured,
            "conclusion": conclusion,
        })
        if light == "red":
            red.append(conclusion)
        elif light == "yellow":
            yellow.append(conclusion)

    exit_info = current_exit()
    if exit_info["ok"] != "1":
        add(1, "代理与出口国家核验", "red", exit_info.get("error") or "", "无法获取出口 IP")
    elif is_unsupported(exit_info["country"]):
        add(1, "代理与出口国家核验", "red", "%s %s" % (exit_info["country"], exit_info["ip"]), "出口位于不支持地区")
    else:
        add(1, "代理与出口国家核验", "green", "%s %s · %s" % (exit_info["country"], exit_info["ip"], proxy.get("summary")), "出口可用，且不在不支持地区名单中")

    if exit_info["ok"] == "1":
        quality = quality_of(exit_info["ip"], exit_info.get("org") or "")
        if quality["tier"] == "datacenter":
            add(2, "IP 纯净度与类型评估", "yellow", str(quality["detail"]), "出口更像机房、云主机或风险偏高")
        elif quality["tier"] == "unknown":
            add(2, "IP 纯净度与类型评估", "yellow", str(quality["detail"]), "未能确认是否为住宅或 ISP")
        else:
            add(2, "IP 纯净度与类型评估", "green", str(quality["detail"]), "出口更像住宅或运营商网络")
    else:
        add(2, "IP 纯净度与类型评估", "red", "无出口 IP", "无法评估纯净度")

    last = load_last_launch()
    if exit_info["ok"] != "1":
        add(3, "出口稳定性记忆", "red", "无出口", "无法比较上次启动记录")
    elif not last:
        add(3, "出口稳定性记忆", "green", "尚无上次成功启动记录", "首次记录将在成功启动后写入")
    elif str(last.get("country") or "").upper() != exit_info["country"]:
        add(3, "出口稳定性记忆", "yellow", "上次 %s，本次 %s" % (last.get("country"), exit_info["country"]), "出口国家与上次启动不同")
    else:
        add(3, "出口稳定性记忆", "green", "上次 %s，本次 %s" % (last.get("country"), exit_info["country"]), "出口国家与上次一致")

    v6 = ipv6_exit()
    if not v6:
        add(4, "IPv6 泄漏检测", "green", "本机当前没有可用的 IPv6 出口", "未发现 IPv6 泄漏")
    else:
        v6_info = lookup_ip(v6)
        v6_country = v6_info.get("country") or ""
        measured = "IPv6 %s %s；IPv4 %s %s" % (v6, v6_country, exit_info.get("ip"), exit_info.get("country"))
        if is_unsupported(v6_country) or (exit_info.get("country") and v6_country and v6_country != exit_info["country"]):
            add(4, "IPv6 泄漏检测", "red", measured, "IPv6 出口异常")
        else:
            add(4, "IPv6 泄漏检测", "green", measured, "IPv6 与 IPv4 出口国家一致")

    domain_notes = []
    critical_fail = []
    extra_fail = []
    claude_loc = ""
    for host in CORE_DOMAINS + EXTRA_DOMAINS:
        ok, code, note = probe_domain(host)
        domain_notes.append("%s=%s" % (host, code))
        if host == "claude.ai":
            _c, body, _e = fetch("https://claude.ai/cdn-cgi/trace")
            claude_loc = (parse_trace(body).get("loc") or "").upper()
        if not ok:
            if host in CORE_DOMAINS:
                critical_fail.append("%s（%s）" % (host, note))
            else:
                extra_fail.append("%s（%s）" % (host, note))
    dns = local_dns_servers()
    measured5 = "DNS %s；域名 %s" % (", ".join(dns) or "未知", "，".join(domain_notes))
    if critical_fail:
        add(5, "DNS 与全域名连通性检查", "red", measured5, "核心域名异常：%s" % "；".join(critical_fail))
    elif claude_loc and is_unsupported(claude_loc):
        add(5, "DNS 与全域名连通性检查", "red", measured5 + "；claude.ai loc=%s" % claude_loc, "claude.ai 看到的出口位于不支持地区")
    elif extra_fail:
        add(5, "DNS 与全域名连通性检查", "yellow", measured5, "主站可达，但附属域名异常")
    elif any(item in CN_DNS for item in dns):
        add(5, "DNS 与全域名连通性检查", "yellow", measured5, "系统 DNS 含国内公共 DNS")
    else:
        add(5, "DNS 与全域名连通性检查", "green", measured5, "核心域名可达")

    direct = {"ok": "0", "ip": "", "country": ""}
    if not proxy.get("tun"):
        saved = _PROXY_URL
        globals()["_PROXY_URL"] = ""
        direct = current_exit()
        globals()["_PROXY_URL"] = saved
        refresh_proxy()
    light6, measured6, conclusion6 = consistency_light(proxy, exit_info, direct if not proxy.get("tun") else exit_info)
    add(6, "浏览器与终端出口一致性", light6, measured6, conclusion6)

    local_offset = datetime.now().astimezone().utcoffset()
    local_hours = int(local_offset.total_seconds() // 3600) if local_offset else 0
    exit_hours = local_hours
    tz_name = exit_info.get("timezone") or ""
    if tz_name:
        try:
            from zoneinfo import ZoneInfo
            exit_delta = datetime.now(ZoneInfo(tz_name)).utcoffset()
            if exit_delta:
                exit_hours = int(exit_delta.total_seconds() // 3600)
        except Exception:
            if exit_info.get("country") in {"SG", "MY", "CN", "TW", "HK"}:
                exit_hours = 8
    measured7 = "本机 UTC%+d；出口 %s UTC%+d" % (local_hours, tz_name or exit_info.get("country"), exit_hours)
    if local_hours != exit_hours:
        add(7, "系统时区与时间同步", "yellow", measured7, "本机时区偏移与出口国家不一致")
    else:
        add(7, "系统时区与时间同步", "green", measured7, "时区偏移一致")

    base = read_base_url()
    pollers = poller_notes()
    if base:
        add(8, "Claude Code 与第三方风险扫描", "red", base, "检测到非官方第三方中转地址")
    elif pollers:
        add(8, "Claude Code 与第三方风险扫描", "yellow", "；".join(pollers), "发现可能频繁查询用量的第三方工具")
    else:
        add(8, "Claude Code 与第三方风险扫描", "green", "未发现 ANTHROPIC_BASE_URL，也未发现 CodexBar / OpenUsage", "Claude Code 走官方接口")

    _c1, body_a, _e1 = fetch("https://claude.ai/cdn-cgi/trace")
    _c2, body_b, _e2 = fetch("https://claude.com/cdn-cgi/trace")
    trace_a = parse_trace(body_a)
    trace_b = parse_trace(body_b)
    duet_found = find_duet()
    duet_note = "已找到 Duet" if duet_found else "未找到 Duet 客户端，将打开网页版"
    if duet_split(trace_a.get("ip", ""), trace_a.get("loc", ""), trace_b.get("ip", ""), trace_b.get("loc", "")):
        add(9, "Claude Duet 专项兼容检查", "yellow", duet_note, "两个官网出口国家不一致")
    elif exit_info.get("country") in DUET_UNAVAILABLE:
        add(9, "Claude Duet 专项兼容检查", "yellow", duet_note, "当前出口位于 Duet 暂未开放地区")
    else:
        add(9, "Claude Duet 专项兼容检查", "green", duet_note, "Duet 可用")

    add(10, "浏览器 WebRTC / DNS 快捷复核", "green", "browserleaks.com/webrtc · browserleaks.com/dns · checkcc.org", "这三项需在浏览器里人工看一眼")

    overall = "green"
    if red:
        overall = "red"
    elif yellow:
        overall = "yellow"
    headline = {
        "green": "体检通过，可以启动",
        "yellow": "检测未通过，不能启动",
        "red": "检测未通过，不能启动",
    }[overall]
    return {
        "passed": overall == "green",
        "overall": overall,
        "ip": exit_info.get("ip", ""),
        "country": exit_info.get("country", ""),
        "reasons": red + yellow,
        "red": red,
        "yellow": yellow,
        "items": items,
        "headline": headline,
        "summary": "%s · %s · %s · 红 %d · 黄 %d" % (exit_info.get("country") or "未知", exit_info.get("ip") or "未取得", proxy.get("summary"), len(red), len(yellow)),
        "proxy": proxy.get("summary"),
        "desktop": find_desktop() or "",
        "duet": find_duet() or "",
        "code": find_code() or "",
    }


def _existing(paths: List[str]) -> Optional[str]:
    for path in paths:
        if path and os.path.exists(path):
            return path
    return None


def find_desktop() -> Optional[str]:
    home = os.path.expanduser("~")
    local = os.environ.get("LOCALAPPDATA", "")
    roaming = os.environ.get("APPDATA", "")
    program_files = os.environ.get("PROGRAMFILES", "")
    program_files_x86 = os.environ.get("PROGRAMFILES(X86)", "")
    candidates = [
        os.path.join(local, "AnthropicClaude", "claude.exe"),
        os.path.join(local, "AnthropicClaude", "Claude.exe"),
        os.path.join(local, "Programs", "Claude", "Claude.exe"),
        os.path.join(local, "Claude", "Claude.exe"),
        os.path.join(program_files, "Claude", "Claude.exe"),
        os.path.join(program_files_x86, "Claude", "Claude.exe"),
        os.path.join(home, "Applications", "Claude.app"),
        "/Applications/Claude.app",
    ]
    found = _existing(candidates)
    if found:
        return found
    versions = glob.glob(os.path.join(local, "AnthropicClaude", "app-*", "claude.exe"))
    versions += glob.glob(os.path.join(local, "AnthropicClaude", "app-*", "Claude.exe"))
    versions = [path for path in versions if os.path.exists(path)]
    if versions:
        versions.sort(key=lambda path: os.path.getmtime(path), reverse=True)
        return versions[0]
    if sys.platform == "darwin":
        try:
            out = subprocess.check_output(
                ["osascript", "-e", 'POSIX path of (path to application id "com.anthropic.claudefordesktop")'],
                text=True,
                timeout=4,
            ).strip()
            if out and os.path.exists(out):
                return out
        except Exception:
            pass
    if sys.platform == "win32":
        try:
            out = subprocess.check_output(
                ["powershell", "-NoProfile", "-Command",
                 "Get-AppxPackage | Where-Object { $_.Name -eq 'Claude' -or $_.Name -eq 'AnthropicPBC.Claude' } | Select-Object -ExpandProperty InstallLocation"],
                text=True,
                timeout=8,
            )
            for line in out.splitlines():
                root = line.strip()
                for rel in [os.path.join("app", "Claude.exe"), "Claude.exe", os.path.join("app", "claude.exe")]:
                    path = os.path.join(root, rel)
                    if os.path.exists(path):
                        return path
        except Exception:
            pass
        for folder in [
            os.path.join(roaming, "Microsoft", "Windows", "Start Menu", "Programs"),
            os.path.join(os.environ.get("PROGRAMDATA", ""), "Microsoft", "Windows", "Start Menu", "Programs"),
        ]:
            for path in glob.glob(os.path.join(folder, "**", "*Claude*.lnk"), recursive=True):
                if "duet" not in os.path.basename(path).lower():
                    return path
    return None


def find_duet() -> Optional[str]:
    home = os.path.expanduser("~")
    local = os.environ.get("LOCALAPPDATA", "")
    candidates = [
        "/Applications/Claude Duet.app",
        os.path.join(home, "Applications", "Claude Duet.app"),
        os.path.join(local, "Claude Duet", "Claude Duet.exe"),
        os.path.join(local, "Programs", "Claude Duet", "Claude Duet.exe"),
        os.path.join(os.environ.get("PROGRAMFILES", ""), "Claude Duet", "Claude Duet.exe"),
    ]
    found = _existing(candidates)
    if found:
        return found
    if sys.platform == "darwin":
        try:
            out = subprocess.check_output(
                ["osascript", "-e", 'POSIX path of (path to application id "com.anthropic.aibo.macOS")'],
                text=True,
                timeout=4,
            ).strip()
            if out and os.path.exists(out):
                return out
        except Exception:
            pass
    return None


def find_code() -> Optional[str]:
    home = os.path.expanduser("~")
    local = os.environ.get("LOCALAPPDATA", "")
    roaming = os.environ.get("APPDATA", "")
    candidates = [
        os.path.join(home, ".local", "bin", "claude"),
        os.path.join(home, ".local", "bin", "claude.exe"),
        os.path.join(home, ".claude", "local", "claude"),
        os.path.join(home, ".claude", "local", "claude.exe"),
        os.path.join(roaming, "npm", "claude.cmd"),
        os.path.join(roaming, "npm", "claude.exe"),
        os.path.join(roaming, "npm", "claude"),
        os.path.join(local, "claude", "claude.exe"),
        os.path.join(local, "Programs", "claude", "claude.exe"),
        os.path.join(home, "AppData", "Roaming", "npm", "claude.cmd"),
        "/usr/local/bin/claude",
        "/opt/homebrew/bin/claude",
    ]
    found = _existing(candidates)
    if found:
        return found
    which = shutil.which("claude") or shutil.which("claude.exe") or shutil.which("claude.cmd")
    return which


def _open_path(path: str) -> None:
    if sys.platform == "darwin":
        subprocess.Popen(["open", "-a", path] if path.endswith(".app") else ["open", path])
    elif sys.platform == "win32":
        os.startfile(path)  # type: ignore[attr-defined]
    else:
        subprocess.Popen(["xdg-open", path])


def launch_desktop() -> str:
    path = find_desktop()
    if path:
        _open_path(path)
        return "已启动 Claude Desktop"
    if sys.platform == "win32":
        try:
            os.startfile("claude://")  # type: ignore[attr-defined]
            return "已尝试用系统入口启动 Claude"
        except Exception:
            pass
    return "没有找到 Claude 客户端。请先安装官方 Claude。"


def launch_duet() -> str:
    path = find_duet()
    if path:
        _open_path(path)
        return "已启动官方 Claude Duet"
    webbrowser.open("https://claude.ai/duet")
    return "未安装官方 Claude Duet，已用默认浏览器打开网页版"


def launch_code() -> str:
    binary = find_code()
    if not binary:
        return "没有找到 Claude Code。请先安装官方终端版 Claude。"
    proxy = detect_proxy()
    chosen = str(proxy.get("chosen") or "")
    if sys.platform == "darwin":
        script_path = os.path.join(data_dir(), "start-code.command")
        with open(script_path, "w", encoding="utf-8") as handle:
            handle.write("#!/bin/zsh\n")
            handle.write("clear\n")
            handle.write('echo "Claude 安全启动器 · 安全终端"\n')
            if chosen:
                handle.write("export HTTP_PROXY='%s'\n" % chosen)
                handle.write("export HTTPS_PROXY='%s'\n" % chosen)
                handle.write("export http_proxy='%s'\n" % chosen)
                handle.write("export https_proxy='%s'\n" % chosen)
            handle.write('echo "即将启动 Claude Code..."\n')
            handle.write('"%s"\n' % binary.replace('"', '\\"'))
        os.chmod(script_path, 0o755)
        subprocess.Popen(["open", "-a", "Terminal", script_path])
        return "已打开 Terminal 安全终端"
    if sys.platform == "win32":
        env = os.environ.copy()
        if chosen:
            env["HTTP_PROXY"] = chosen
            env["HTTPS_PROXY"] = chosen
            env["http_proxy"] = chosen
            env["https_proxy"] = chosen
        subprocess.Popen(
            ["cmd.exe", "/k", "call", binary],
            env=env,
            creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0),
        )
        return "已打开 Claude Code 终端"
    subprocess.Popen([binary])
    return "已启动 Claude Code"


def launch_target(target: str) -> str:
    if target == "duet":
        return launch_duet()
    if target == "code":
        return launch_code()
    return launch_desktop()


def inspect_guard() -> Dict[str, object]:
    refresh_proxy()
    exit_info = current_exit()
    reasons = []
    if exit_info["ok"] != "1":
        reasons.append(exit_info.get("error") or "无法确认当前出口")
    elif is_unsupported(exit_info["country"]):
        reasons.append("出口位于不支持地区 %s" % exit_info["country"])
    _code, body, _err = fetch("https://claude.ai/cdn-cgi/trace")
    loc = (parse_trace(body).get("loc") or "").upper()
    if "app-unavailable-in-region" in (body or "").lower():
        reasons.append("claude.ai 显示当前地区不可用")
    elif loc and is_unsupported(loc):
        reasons.append("claude.ai 看到的出口位于不支持地区 %s" % loc)
    v6 = ipv6_exit()
    if v6:
        v6_country = lookup_ip(v6).get("country") or ""
        if is_unsupported(v6_country) or (exit_info.get("country") and v6_country and v6_country != exit_info["country"]):
            reasons.append("IPv6 出口异常")
    return {
        "ok": exit_info["ok"] == "1",
        "ip": exit_info.get("ip", ""),
        "country": exit_info.get("country", ""),
        "abnormal": bool(reasons),
        "reasons": reasons,
    }


def process_running() -> bool:
    try:
        if sys.platform == "win32":
            out = subprocess.check_output(["tasklist"], text=True, errors="replace", timeout=5).lower()
            return ("claude.exe" in out) or ("claude duet" in out)
        out = subprocess.check_output(["ps", "-axo", "args="], text=True, errors="replace", timeout=5)
        return (
            ("/Claude.app/" in out)
            or ("/Claude Duet.app/" in out)
            or ("/.local/bin/claude" in out)
            or ("/.local/share/claude/versions/" in out)
            or ("/Library/Application Support/Claude/claude-code" in out)
            or ("/claude-code/" in out)
        )
    except Exception:
        return False


def quit_claude() -> None:
    if sys.platform == "win32":
        for name in ["Claude.exe", "claude.exe"]:
            subprocess.run(["taskkill", "/IM", name, "/F"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            out = subprocess.check_output(
                ["powershell", "-NoProfile", "-Command",
                 "Get-CimInstance Win32_Process | Select-Object ProcessId,CommandLine | ConvertTo-Csv -NoTypeInformation"],
                text=True,
                errors="replace",
                timeout=8,
            )
            for line in out.splitlines():
                low = line.lower()
                if "claude_safe_check" in low:
                    continue
                if "claude" in low and ("claude.exe" in low or "claude.cmd" in low or "\\claude" in low or "/claude" in low):
                    parts = line.split(",")
                    pid = parts[0].strip().strip('"')
                    if pid.isdigit():
                        subprocess.run(["taskkill", "/PID", pid, "/F"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception:
            pass
        return
    if sys.platform == "darwin":
        subprocess.run(["osascript", "-e", 'tell application "Claude" to quit'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        subprocess.run(["osascript", "-e", 'tell application "Claude Duet" to quit'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            out = subprocess.check_output(["ps", "-axo", "pid=,args="], text=True, errors="replace", timeout=5)
            me = os.getpid()
            for line in out.splitlines():
                text = line.strip()
                if not text:
                    continue
                pid_text, _, args = text.partition(" ")
                if not pid_text.isdigit() or int(pid_text) == me:
                    continue
                if "claude_safe_check" in args or "ClaudeSafeLauncher" in args:
                    continue
                if "/.local/bin/claude" in args or "/.local/share/claude/versions/" in args or "/claude-code/" in args:
                    try:
                        os.kill(int(pid_text), 15)
                    except Exception:
                        pass
        except Exception:
            pass


def clash_app() -> str:
    home = os.path.expanduser("~")
    local = os.environ.get("LOCALAPPDATA", "")
    candidates = [
        "/Applications/Clash Verge.app",
        os.path.join(home, "Applications", "Clash Verge.app"),
        os.path.join(local, "Programs", "Clash Verge", "Clash Verge.exe"),
        os.path.join(os.environ.get("PROGRAMFILES", ""), "Clash Verge", "Clash Verge.exe"),
        os.path.join(local, "Programs", "Clash for Windows", "Clash for Windows.exe"),
    ]
    return _existing(candidates) or ""


def enable_windows_system_proxy(proxy_url: str) -> str:
    parsed = urlparse(proxy_url)
    if not parsed.hostname or not parsed.port:
        return "代理地址无效，没能打开系统代理。"
    try:
        import winreg
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Internet Settings", 0, winreg.KEY_SET_VALUE)
        winreg.SetValueEx(key, "ProxyEnable", 0, winreg.REG_DWORD, 1)
        winreg.SetValueEx(key, "ProxyServer", 0, winreg.REG_SZ, "%s:%s" % (parsed.hostname, parsed.port))
        winreg.CloseKey(key)
        return "已打开系统代理 %s:%s。" % (parsed.hostname, parsed.port)
    except Exception as exc:
        return "系统代理没能自动打开：%s。请在代理软件里手动打开系统代理或 TUN。" % exc


def repair_now() -> List[str]:
    logs = []
    home = os.path.expanduser("~")
    changed = False
    for rel in [os.path.join(".claude", "settings.json"), os.path.join(".claude", "settings.local.json")]:
        path = os.path.join(home, rel)
        if not os.path.exists(path):
            continue
        try:
            with open(path, "r", encoding="utf-8") as handle:
                data = json.load(handle)
            dirty = False
            if "ANTHROPIC_BASE_URL" in data:
                data.pop("ANTHROPIC_BASE_URL", None)
                dirty = True
            env = data.get("env")
            if isinstance(env, dict) and "ANTHROPIC_BASE_URL" in env:
                env.pop("ANTHROPIC_BASE_URL", None)
                dirty = True
            if dirty:
                backup = path + ".bak-safe-launcher"
                try:
                    shutil.copy2(path, backup)
                except Exception:
                    pass
                with open(path, "w", encoding="utf-8") as handle:
                    json.dump(data, handle, ensure_ascii=False, indent=2)
                logs.append("已清除 %s 里的第三方中转地址" % rel)
                changed = True
        except Exception as exc:
            logs.append("无法处理 %s：%s" % (rel, exc))

    proxy = detect_proxy()
    if proxy.get("local") and not proxy.get("system") and not proxy.get("tun"):
        app = clash_app()
        if app:
            _open_path(app)
            logs.append("已打开代理软件。")
            changed = True
        if sys.platform == "win32" and proxy.get("local"):
            logs.append(enable_windows_system_proxy(str(proxy.get("local"))))
            changed = True
        elif sys.platform == "darwin":
            logs.append("请在 Clash 里打开系统代理或 TUN，然后再检测一次。")
    if not changed and not logs:
        logs.append("没有需要改动的项目。")
    return logs


def self_test() -> int:
    checks = [
        (not is_unsupported("SG"), "新加坡应判定为支持"),
        (not is_unsupported("US"), "美国应判定为支持"),
        (not is_unsupported("IN"), "印度应判定为支持"),
        (is_unsupported("CN"), "中国大陆应判定为不支持"),
        (is_unsupported("HK"), "香港应判定为不支持"),
        (is_unsupported("XX"), "未列出地区应判定为不支持"),
        (is_unsupported(""), "空地区应判定为不支持"),
        (not duet_split("1.1.1.1", "SG", "8.8.8.8", "SG"), "同一国家不应判为出口分裂"),
        (duet_split("1.1.1.1", "SG", "8.8.8.8", "US"), "不同国家应判为出口分裂"),
        (consistency_light({"local": "http://127.0.0.1:7897", "tun": False, "system": "", "env": "", "chosen": "http://127.0.0.1:7897", "gui_covered": False, "cli_covered": True}, {"ok": "1", "ip": "1.1.1.1", "country": "SG"}, {"ok": "1", "ip": "8.8.8.8", "country": "CN"})[0] == "red", "只开本机端口时应判定桌面端可能直连"),
        (consistency_light({"local": "", "tun": False, "system": "", "env": "", "chosen": "", "gui_covered": False, "cli_covered": False}, {"ok": "1", "ip": "1.1.1.1", "country": "SG"}, {"ok": "1", "ip": "1.1.1.1", "country": "SG"})[0] == "green", "没有代理且出口一致时应通过一致性检查"),
        ("启动 Claude" in UI_HTML and "Duet" in UI_HTML and "Code" in UI_HTML and "作者：小兴兴" in UI_HTML, "启动器页面包含作者和三个启动按钮"),
        (callable(find_desktop) and callable(find_duet) and callable(find_code), "会自动查找 Claude、Duet 和 Code"),
    ]
    fail = 0
    for ok, title in checks:
        print(("PASS  " if ok else "FAIL  ") + title)
        if not ok:
            fail += 1
    print("自测汇总：失败 %d 项" % fail)
    return 1 if fail else 0


def print_report(result: Dict[str, object]) -> None:
    print("========================")
    print("作者：小兴兴")
    print("========================")
    print(result["headline"])
    print("出口：%s %s" % (result.get("country") or "未知", result.get("ip") or "未取得"))
    for reason in result.get("reasons") or []:
        print("- %s" % reason)


UI_HTML = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<title>Claude 安全启动器 · 作者：小兴兴</title>
<style>
body { margin:0; font-family:"Microsoft YaHei","PingFang SC",sans-serif; background:#f4f6f8; color:#1d1d1f; }
.wrap { width:440px; margin:24px auto; background:#fff; border-radius:12px; overflow:hidden; box-shadow:0 8px 24px rgba(0,0,0,.08); }
.author { background:#dbe7ff; font-size:18px; font-weight:700; padding:12px 16px; }
.banner { padding:12px 16px; }
.headline { font-size:18px; font-weight:700; }
.summary,.detail,.note { font-size:13px; color:#444; white-space:pre-wrap; }
.detail { padding:0 16px 8px; min-height:120px; }
.row { padding:8px 16px; display:flex; gap:8px; flex-wrap:wrap; }
button { border:0; border-radius:8px; padding:8px 12px; font-size:14px; cursor:pointer; background:#e8eef8; }
button.primary { background:#2f6fed; color:#fff; }
button:disabled { opacity:.5; cursor:default; }
.note { padding:0 16px 16px; }
</style>
</head>
<body>
<div class="wrap">
  <div class="author">作者：小兴兴</div>
  <div class="banner">
    <div class="headline" id="headline">准备检测</div>
    <div class="summary" id="summary">打开 Claude 前会先检查出口</div>
  </div>
  <div class="detail" id="detail">打开后会自动检测。只有检测通过，才会启动。</div>
  <div class="detail" id="guard">IP 异常秒退：待命</div>
  <div class="detail" id="action"></div>
  <div class="row">
    <button onclick="post('/api/check')">重新检测</button>
    <button onclick="post('/api/repair')">一键修复</button>
    <button onclick="showReport()">报告</button>
  </div>
  <div class="row">
    <button class="primary" onclick="launch('desktop')">启动 Claude</button>
    <button onclick="launch('duet')">Duet</button>
    <button onclick="launch('code')">Code</button>
  </div>
  <div class="note">每次启动前都会重新检测。不通过就不会打开。使用中如果出口异常，会马上退出 Claude。请保持启动器窗口打开。</div>
</div>
<script>
async function post(url, body) {
  await fetch(url, {method:'POST', headers:{'Content-Type':'application/json'}, body: body ? JSON.stringify(body) : '{}'});
  await refresh();
}
async function launch(target) { await post('/api/launch', {target: target}); }
async function refresh() {
  const data = await (await fetch('/api/status')).json();
  document.getElementById('headline').textContent = data.busy ? '正在处理…' : (data.headline || '准备检测');
  document.getElementById('summary').textContent = data.summary || '';
  document.getElementById('detail').textContent = data.detail || '';
  document.getElementById('guard').textContent = data.guard || '';
  document.getElementById('action').textContent = data.action || '';
  document.querySelectorAll('button').forEach(btn => btn.disabled = !!data.busy);
}
function showReport() {
  fetch('/api/status').then(r => r.json()).then(data => {
    const win = window.open('', 'report');
    const items = (data.items || []).map(item => item.light + '  ' + item.title + '\\n' + item.measured + '\\n' + item.conclusion).join('\\n\\n');
    win.document.write('<pre style="white-space:pre-wrap;font-family:sans-serif;padding:16px">' + items.replace(/</g,'&lt;') + '</pre>');
  });
}
refresh();
setInterval(refresh, 1000);
</script>
</body>
</html>
"""

STATE_LOCK = threading.Lock()
STATE = {
    "busy": False,
    "report": None,
    "headline": "准备检测",
    "summary": "打开 Claude 前会先检查出口",
    "detail": "打开后会自动检测。只有检测通过，才会启动。",
    "guard": "IP 异常秒退：待命",
    "action": "",
    "fail_streak": 0,
}


def state_snapshot() -> Dict[str, object]:
    with STATE_LOCK:
        report = STATE.get("report") or {}
        return {
            "busy": STATE.get("busy"),
            "headline": STATE.get("headline"),
            "summary": STATE.get("summary"),
            "detail": STATE.get("detail"),
            "guard": STATE.get("guard"),
            "action": STATE.get("action"),
            "items": report.get("items") if isinstance(report, dict) else [],
            "passed": report.get("passed") if isinstance(report, dict) else False,
        }


def apply_report(result: Dict[str, object], action: Optional[str] = None) -> None:
    lines = []
    if result.get("passed"):
        lines.append("检测通过，可以启动。")
    else:
        lines.append("检测未通过，不能启动。")
    for reason in result.get("reasons") or []:
        lines.append("• %s" % reason)
    lines.append("出口：%s %s" % (result.get("country") or "未知", result.get("ip") or "未取得"))
    lines.append("Claude：%s" % (result.get("desktop") or find_desktop() or "未找到客户端"))
    lines.append("Duet：%s" % (result.get("duet") or find_duet() or "未找到客户端，将打开网页"))
    lines.append("Code：%s" % (result.get("code") or find_code() or "未找到终端命令"))
    with STATE_LOCK:
        STATE["report"] = result
        STATE["headline"] = result.get("headline") or ""
        STATE["summary"] = result.get("summary") or ""
        STATE["detail"] = "\n".join(lines)
        if action:
            STATE["action"] = action
        STATE["busy"] = False


def start_job(kind: str, target: str = "") -> bool:
    with STATE_LOCK:
        if STATE.get("busy"):
            return False
        STATE["busy"] = True
        if kind == "check":
            STATE["headline"] = "正在检测…"
            STATE["action"] = ""
        elif kind == "repair":
            STATE["action"] = "正在一键修复…"
        else:
            STATE["action"] = "启动前正在重新检测…"
    threading.Thread(target=job_worker, args=(kind, target), daemon=True).start()
    return True


def job_worker(kind: str, target: str) -> None:
    try:
        if kind == "repair":
            logs = repair_now()
            result = run_check()
            note = "；".join(logs)
            if result.get("passed"):
                note += " 修复完成，当前可以启动。"
            else:
                note += " 已处理能自动修好的项目。检测仍未通过。"
            apply_report(result, note)
            return
        result = run_check()
        if kind == "launch":
            if not result.get("passed"):
                apply_report(result, "检测未通过，Claude 启动失败。")
                return
            message = launch_target(target)
            if result.get("ip") and result.get("country"):
                save_last_launch(str(result["ip"]), str(result["country"]))
            apply_report(result, message)
            return
        apply_report(result, None)
    except Exception as exc:
        with STATE_LOCK:
            STATE["busy"] = False
            STATE["action"] = "处理失败：%s" % exc


def guard_loop() -> None:
    while True:
        try:
            snap = inspect_guard()
            running = process_running()
            with STATE_LOCK:
                if not snap.get("abnormal"):
                    STATE["fail_streak"] = 0
                    STATE["guard"] = "IP 异常秒退：守护中 · 当前出口正常" if running else "IP 异常秒退：已开启 · 当前出口正常"
                elif not snap.get("ok"):
                    STATE["fail_streak"] = int(STATE.get("fail_streak") or 0) + 1
                    streak = int(STATE["fail_streak"])
                    STATE["guard"] = "IP 异常秒退：出口探测失败 %d/3" % streak
                    if streak < 3:
                        time.sleep(2)
                        continue
                    if running:
                        quit_claude()
                        STATE["guard"] = "已秒退 · 出口异常"
                        STATE["action"] = "出口异常，已退出 Claude。"
                elif running:
                    quit_claude()
                    STATE["guard"] = "已秒退 · 出口异常"
                    STATE["action"] = "出口异常，已退出 Claude。"
        except Exception:
            pass
        time.sleep(2)


class LauncherHandler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args) -> None:
        return

    def _send(self, code: int, body: bytes, content_type: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        if self.path.startswith("/api/status"):
            payload = json.dumps(state_snapshot(), ensure_ascii=False).encode("utf-8")
            self._send(200, payload, "application/json; charset=utf-8")
            return
        self._send(200, UI_HTML.encode("utf-8"), "text/html; charset=utf-8")

    def do_POST(self) -> None:
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b"{}"
        try:
            data = json.loads(raw.decode("utf-8") or "{}")
        except Exception:
            data = {}
        if self.path.startswith("/api/check"):
            start_job("check")
        elif self.path.startswith("/api/repair"):
            start_job("repair")
        elif self.path.startswith("/api/launch"):
            start_job("launch", str(data.get("target") or "desktop"))
        payload = json.dumps({"ok": True}, ensure_ascii=False).encode("utf-8")
        self._send(200, payload, "application/json; charset=utf-8")


def run_gui(open_browser: bool = True) -> int:
    server = ThreadingHTTPServer(("127.0.0.1", 0), LauncherHandler)
    port = server.server_address[1]
    url = "http://127.0.0.1:%d/" % port
    threading.Thread(target=server.serve_forever, daemon=True).start()
    threading.Thread(target=guard_loop, daemon=True).start()
    start_job("check")
    print("Claude 安全启动器 · 作者：小兴兴")
    print("启动器页面：%s" % url)
    print("请保持这个窗口打开。")
    if open_browser:
        webbrowser.open(url)
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        server.shutdown()
    return 0



def main() -> int:
    args = sys.argv[1:]
    if "--self-test" in args:
        return self_test()
    if "--find" in args:
        print(json.dumps({
            "desktop": find_desktop(),
            "duet": find_duet(),
            "code": find_code(),
        }, ensure_ascii=False, indent=2))
        return 0
    launch_flag = None
    if "--launch-duet" in args:
        launch_flag = "duet"
    elif "--launch-code" in args:
        launch_flag = "code"
    elif "--launch" in args or "--launch-desktop" in args:
        launch_flag = "desktop"
    if "--serve" in args:
        return run_gui(open_browser=False)
    if "--gui" in args or (not args):
        return run_gui(open_browser=True)
    result = run_check()
    if "--json" in args:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print_report(result)
    if launch_flag:
        if not result.get("passed"):
            print("检测未通过，Claude 启动失败。")
            return 2
        print(launch_target(launch_flag))
        if result.get("ip") and result.get("country"):
            save_last_launch(str(result["ip"]), str(result["country"]))
    return 0 if result.get("passed") else 2


if __name__ == "__main__":
    sys.exit(main())
