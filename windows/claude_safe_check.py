#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Claude 安全启动器 Windows 版（新加坡原生态直连 + 纯净度校验 + 非 SG 瞬间熔断）"""

from __future__ import annotations

import glob
import json
import os
import re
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
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Dict, List, Optional, Tuple

_ORIG_GETADDRINFO = socket.getaddrinfo
_FETCH_LOCK = threading.Lock()

ALLOWED_COUNTRY = "SG"

HIGH_RISK_BANNED = {
    "CN", "HK", "MO", "RU", "BY", "MM", "IR", "KP", "CU", "SY", "AF", "VE"
}

CORE_DOMAINS = [
    "claude.ai",
    "claude.com",
    "anthropic.com",
    "api.anthropic.com",
    "platform.claude.com",
    "code.claude.com",
]

EXTRA_DOMAINS = [
    "claudeusercontent.com",
    "downloads.claude.ai",
    "cdn.growthbook.io",
]

CN_DNS = {
    "114.114.114.114", "114.114.115.115",
    "223.5.5.5", "223.6.6.6",
    "119.29.29.29", "119.28.28.28",
    "180.76.76.76",
    "1.2.4.8", "210.2.4.8",
    "180.184.1.1", "180.184.2.2",
}

CN_IPV6_PREFIXES = ("2408:", "2409:", "240a:", "240e:", "240c:")

SINGAPORE_NATIVE_ISP_WORDS = (
    "singtel", "singapore telecommunications", "starhub", "m1 ", "m1 limited",
    "m1 net", "simba", "tpg telecom", "myrepublic", "viewqwest", "whizcomms",
    "mobileone", "circles.life", "giga",
)

SINGAPORE_NATIVE_ASNS = {
    "AS45143", "AS3758", "AS7473", "AS9506", "AS4657",
    "AS17547", "AS4773", "AS138252", "AS55430", "AS18106",
}

DATACENTER_WORDS = (
    "cloudflare", "digitalocean", "amazon", "aws", "google cloud", "google llc",
    "microsoft", "azure", "linode", "akamai", "vultr", "hetzner", "ovh",
    "alibaba", "aliyun", "tencent", "oracle", "datacamp", "m247", "contabo",
    "leaseweb", "choopa", "datacenter", "data center", "hosting", "vps",
    "colocrossing", "psychz", "zenlayer", "dmit", "bandwagon", "it7",
    "racknerd", "buyvm", "frantech", "sharktech", "quadranet", "hostinger",
    "scaleway", "upcloud", "kamatera", "equinix", "cloud", "vpn", "proxy", "cdn",
)

PROXY_ENV_KEYS = (
    "HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "NO_PROXY",
    "http_proxy", "https_proxy", "all_proxy", "no_proxy",
)


def _ipv4_getaddrinfo(host, port, family=0, type=0, proto=0, flags=0):
    return _ORIG_GETADDRINFO(host, port, socket.AF_INET, type, proto, flags)


def is_allowed_sg(code: str) -> bool:
    return (code or "").strip().upper() == ALLOWED_COUNTRY


def extract_asn(text: str) -> str:
    match = re.search(r"AS\d+", text or "", re.IGNORECASE)
    return match.group(0).upper() if match else ""


def normalized_carrier(text: str) -> str:
    low = (text or "").lower()
    if "singtel" in low or "singapore telecommunications" in low:
        return "singtel"
    if "starhub" in low:
        return "starhub"
    if "m1" in low or "mobileone" in low:
        return "m1"
    if "simba" in low or "tpg" in low:
        return "simba"
    if "myrepublic" in low:
        return "myrepublic"
    if "viewqwest" in low:
        return "viewqwest"
    return re.sub(r"^as\d+\s*", "", low).strip()


def country_name(code: str) -> str:
    names = {
        "SG": "新加坡", "CN": "中国大陆", "HK": "中国香港", "MO": "中国澳门",
        "TW": "台湾", "JP": "日本", "US": "美国", "CA": "加拿大",
        "MY": "马来西亚", "KR": "韩国", "AU": "澳大利亚", "GB": "英国",
        "RU": "俄罗斯", "BY": "白俄罗斯",
    }
    upper = (code or "").strip().upper()
    if upper in names:
        return "%s (%s)" % (names[upper], upper)
    return upper or "未知地区"


def ipv6_is_leak(ipv6_country: str, ipv6_ip: str = "") -> bool:
    low_ip = (ipv6_ip or "").strip().lower()
    if low_ip and any(low_ip.startswith(p) for p in CN_IPV6_PREFIXES):
        return True
    cc = (ipv6_country or "").strip().upper()
    if not cc:
        return bool(low_ip)
    return not is_allowed_sg(cc)


def clean_direct_env(base: Optional[Dict[str, str]] = None) -> Dict[str, str]:
    env = dict(os.environ if base is None else base)
    for key in PROXY_ENV_KEYS:
        env.pop(key, None)
    return env


def detect_system_proxy() -> List[str]:
    details: List[str] = []
    if sys.platform == "win32":
        try:
            import winreg
            key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Internet Settings")
            try:
                enable, _ = winreg.QueryValueEx(key, "ProxyEnable")
                if enable:
                    server, _ = winreg.QueryValueEx(key, "ProxyServer")
                    details.append("Windows 系统代理已开启 (%s)" % (server or "已激活"))
            except FileNotFoundError:
                pass
            try:
                pac, _ = winreg.QueryValueEx(key, "AutoConfigURL")
                if str(pac or "").strip():
                    details.append("Windows PAC 自动代理已开启 (%s)" % pac)
            except FileNotFoundError:
                pass
            winreg.CloseKey(key)
        except Exception:
            pass
    elif sys.platform == "darwin":
        try:
            out = subprocess.check_output(["/usr/sbin/scutil", "--proxy"], text=True, errors="replace", timeout=3)
            vals: Dict[str, str] = {}
            for line in out.splitlines():
                if ":" in line:
                    k, v = line.split(":", 1)
                    vals[k.strip()] = v.strip()
            if vals.get("HTTPEnable") == "1":
                details.append("系统 HTTP 代理已开启 (%s:%s)" % (vals.get("HTTPProxy", ""), vals.get("HTTPPort", "")))
            if vals.get("HTTPSEnable") == "1":
                details.append("系统 HTTPS 代理已开启 (%s:%s)" % (vals.get("HTTPSProxy", ""), vals.get("HTTPSPort", "")))
            if vals.get("SOCKSEnable") == "1":
                details.append("系统 SOCKS 代理已开启 (%s:%s)" % (vals.get("SOCKSProxy", ""), vals.get("SOCKSPort", "")))
            if vals.get("ProxyAutoConfigEnable") == "1":
                details.append("系统 PAC 代理已开启")
        except Exception:
            pass
    return details


def detect_tun_hijack() -> List[str]:
    details: List[str] = []
    try:
        if sys.platform == "win32":
            out = subprocess.check_output(["route", "print", "0.0.0.0"], text=True, errors="replace", timeout=4).lower()
            for kw in ("wintun", "clash", "mihomo", "sing-box", "tun", "198.18."):
                if kw in out:
                    details.append("检测到代理 TUN 虚拟网卡路由接管 (%s)" % kw)
                    break
        elif sys.platform == "darwin":
            out = subprocess.check_output(["/sbin/route", "-n", "get", "default"], text=True, errors="replace", timeout=3)
            for line in out.splitlines():
                if "interface:" in line:
                    iface = line.split(":", 1)[-1].strip()
                    if iface.startswith(("utun", "tun", "ppp")):
                        details.append("默认路由被虚拟网卡 %s 接管" % iface)
    except Exception:
        pass
    return details


def detect_env_proxy(env: Optional[Dict[str, str]] = None) -> List[str]:
    source = os.environ if env is None else env
    details: List[str] = []
    for key in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "all_proxy"):
        val = (source.get(key) or "").strip()
        if val:
            details.append("代理环境变量 %s=%s" % (key, val))
    return details


def detect_hijack() -> Dict[str, object]:
    sys_p = detect_system_proxy()
    tun_p = detect_tun_hijack()
    env_p = detect_env_proxy()
    reasons = sys_p + tun_p + env_p
    return {
        "system": sys_p,
        "tun": tun_p,
        "env": env_p,
        "has_hijack": bool(reasons),
        "reasons": reasons,
        "summary": ("检测到代理/TUN 劫持：" + "；".join(reasons)) if reasons else "纯净直连（无系统代理 · 无 TUN · 无代理环境变量）",
    }


def fetch_direct(url: str, timeout: int = 6, ipv6: bool = False) -> Tuple[int, str, str, str]:
    """强制无代理直连请求，忽略所有系统与环境变量代理。返回 (http_code, body, final_url, err)。"""
    req = urllib.request.Request(url, headers={"User-Agent": "ClaudeSafeLauncher/5.0"})
    opener = urllib.request.build_opener(
        urllib.request.ProxyHandler({}),
        urllib.request.HTTPSHandler(context=ssl.create_default_context()),
    )
    with _FETCH_LOCK:
        previous = socket.getaddrinfo
        if not ipv6:
            socket.getaddrinfo = _ipv4_getaddrinfo  # type: ignore[assignment]
        try:
            with opener.open(req, timeout=timeout) as resp:
                body = resp.read().decode("utf-8", "replace")
                return resp.getcode() or 0, body, resp.geturl() or url, ""
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", "replace") if exc.fp else ""
            return exc.code, body, getattr(exc, "url", url) or url, ""
        except Exception as exc:
            return 0, "", url, str(exc)
        finally:
            socket.getaddrinfo = previous


def parse_trace(text: str) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for line in (text or "").splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            out[k.strip()] = v.strip()
    return out


def aggregate_exit_sources(sources: List[Dict[str, object]]) -> Dict[str, object]:
    ok_list = [s for s in sources if s.get("ok")]
    if not ok_list:
        return {
            "ok": False, "ip": "", "country": "", "city": "", "asn": "", "isp": "", "org": "",
            "timezone": "", "mobile": False, "proxy": False, "hosting": False,
            "all_sg": False, "succeeded": 0, "sources": sources, "error": "无法获取有效直连出口 IP",
        }
    countries = {str(s.get("country") or "").upper() for s in ok_list}
    all_sg = (len(ok_list) >= 2) and (countries == {ALLOWED_COUNTRY})
    non_sg = next((str(s.get("country") or "").upper() for s in ok_list if not is_allowed_sg(str(s.get("country") or ""))), "")
    by_name = {str(s.get("source")): s for s in ok_list}
    ipapi = by_name.get("ip-api") or {}
    ipinfo = by_name.get("ipinfo") or {}
    cf = by_name.get("Cloudflare") or {}

    primary_cc = non_sg or str(ipapi.get("country") or ipinfo.get("country") or cf.get("country") or "").upper()
    ip = str(ipapi.get("ip") or ipinfo.get("ip") or cf.get("ip") or "")
    asn = str(ipapi.get("asn") or ipinfo.get("asn") or "")
    isp = str(ipapi.get("isp") or "")
    org = str(ipinfo.get("org") or ipapi.get("org") or "")
    tz = str(ipapi.get("timezone") or ipinfo.get("timezone") or "")

    err = ""
    if len(countries) > 1:
        err = "多源出口国家不一致（%s）" % " / ".join("%s=%s" % (s.get("source"), s.get("country")) for s in ok_list)
    elif len(ok_list) < 2:
        err = "仅连通 1 个出口源（要求至少 2 个源交叉核验）"
    elif not is_allowed_sg(primary_cc):
        err = "当前出口位于 %s，非唯一允许的新加坡 (SG)" % country_name(primary_cc)

    return {
        "ok": True,
        "ip": ip,
        "country": primary_cc,
        "city": str(ipapi.get("city") or ipinfo.get("city") or ""),
        "asn": asn,
        "isp": isp,
        "org": org,
        "timezone": tz,
        "mobile": bool(ipapi.get("mobile")),
        "proxy": bool(ipapi.get("proxy")),
        "hosting": bool(ipapi.get("hosting")),
        "ipapi_ok": bool(ipapi),
        "server_ts": cf.get("ts"),
        "all_sg": all_sg,
        "succeeded": len(ok_list),
        "sources": sources,
        "error": err,
    }


def fetch_exit_direct(fast: bool = False) -> Dict[str, object]:
    timeout = 4 if fast else 6
    sources: List[Dict[str, object]] = []

    # 源 1: Cloudflare trace
    code, body, _, err = fetch_direct("https://www.cloudflare.com/cdn-cgi/trace", timeout=timeout)
    tmap = parse_trace(body)
    cf_ip = tmap.get("ip", "")
    cf_loc = (tmap.get("loc") or "").upper()
    cf_ts = None
    try:
        cf_ts = float(tmap.get("ts", ""))
    except Exception:
        pass
    sources.append({
        "source": "Cloudflare", "ok": bool(cf_ip and cf_loc),
        "ip": cf_ip, "country": cf_loc, "ts": cf_ts, "error": err,
    })

    # 源 2: ip-api (含 mobile/proxy/hosting)
    url_ipapi = "http://ip-api.com/json/?fields=status,countryCode,regionName,city,isp,org,as,mobile,proxy,hosting,query,timezone"
    _, body2, _, err2 = fetch_direct(url_ipapi, timeout=timeout)
    s2: Dict[str, object] = {"source": "ip-api", "ok": False, "error": err2}
    if body2:
        try:
            d = json.loads(body2)
            if d.get("status") == "success" and d.get("query") and d.get("countryCode"):
                as_field = str(d.get("as") or "")
                s2 = {
                    "source": "ip-api", "ok": True,
                    "ip": str(d.get("query")), "country": str(d.get("countryCode")).upper(),
                    "city": str(d.get("city") or ""), "asn": extract_asn(as_field),
                    "isp": str(d.get("isp") or ""), "org": str(d.get("org") or as_field),
                    "timezone": str(d.get("timezone") or ""),
                    "mobile": bool(d.get("mobile")), "proxy": bool(d.get("proxy")),
                    "hosting": bool(d.get("hosting")), "error": "",
                }
        except Exception:
            pass
    sources.append(s2)

    # 源 3: ipinfo.io（完整体检时构成三源交叉）
    if not fast:
        _, body3, _, err3 = fetch_direct("https://ipinfo.io/json", timeout=timeout)
        s3: Dict[str, object] = {"source": "ipinfo", "ok": False, "error": err3}
        if body3:
            try:
                d3 = json.loads(body3)
                if d3.get("ip") and d3.get("country"):
                    org3 = str(d3.get("org") or "")
                    s3 = {
                        "source": "ipinfo", "ok": True,
                        "ip": str(d3.get("ip")), "country": str(d3.get("country")).upper(),
                        "city": str(d3.get("city") or ""), "asn": extract_asn(org3),
                        "isp": "", "org": org3, "timezone": str(d3.get("timezone") or ""), "error": "",
                    }
            except Exception:
                pass
        sources.append(s3)

    return aggregate_exit_sources(sources)


def classify_purity(
    country: str,
    asn: str,
    isp: str,
    org: str,
    mobile: bool,
    proxy_flag: bool,
    hosting: bool,
    risk_score: Optional[int],
    ipapi_ok: bool,
) -> Dict[str, object]:
    if not is_allowed_sg(country):
        return {"tier": "datacenter", "clean": False, "label": "非新加坡出口（红灯拦截）"}
    blob = ("%s %s %s" % (isp, org, asn)).lower()
    dc_hit = any(w in blob for w in DATACENTER_WORDS)
    if hosting or proxy_flag or dc_hit or (risk_score is not None and risk_score >= 60):
        return {"tier": "datacenter", "clean": False, "label": "机房 / IDC / 代理高风险（红灯拦截）"}
    native_sg = any(w in blob for w in SINGAPORE_NATIVE_ISP_WORDS) or (asn.upper() in SINGAPORE_NATIVE_ASNS)
    if mobile:
        return {"tier": "cellular", "clean": True, "label": "新加坡原生蜂窝移动网络 (SG)"}
    if native_sg:
        return {"tier": "residential", "clean": True, "label": "新加坡本土原生运营商/住宅 (SG)"}
    if ipapi_ok and (isp or org):
        return {"tier": "residential", "clean": True, "label": "新加坡原生住宅/宽带网络 (SG)"}
    return {"tier": "unknown", "clean": False, "label": "无法确认 IP 纯净度（红灯拦截）"}


def assess_purity(exit_info: Dict[str, object]) -> Dict[str, object]:
    if not exit_info.get("ok"):
        return {"tier": "unknown", "clean": False, "label": "无法取得出口（拦截）", "detail": ""}
    ip = str(exit_info.get("ip") or "")
    risk_score: Optional[int] = None
    proxy_flag = bool(exit_info.get("proxy"))
    bits: List[str] = []
    if exit_info.get("isp"):
        bits.append("ISP: %s" % exit_info.get("isp"))
    if exit_info.get("asn"):
        bits.append("ASN: %s" % exit_info.get("asn"))
    _, body, _, _ = fetch_direct("https://proxycheck.io/v2/%s?vpn=1&asn=1&risk=1" % ip, timeout=5)
    if body:
        try:
            data = json.loads(body)
            row = data.get(ip) if isinstance(data, dict) else None
            if isinstance(row, dict):
                if "risk" in row:
                    risk_score = int(row["risk"])
                    bits.append("风险分: %d/100" % risk_score)
                if str(row.get("proxy") or "").lower() == "yes":
                    proxy_flag = True
                t = str(row.get("type") or "").lower()
                if any(k in t for k in ("vpn", "hosting", "proxy", "compromised")):
                    proxy_flag = True
        except Exception:
            pass
    res = classify_purity(
        country=str(exit_info.get("country") or ""),
        asn=str(exit_info.get("asn") or ""),
        isp=str(exit_info.get("isp") or ""),
        org=str(exit_info.get("org") or ""),
        mobile=bool(exit_info.get("mobile")),
        proxy_flag=proxy_flag,
        hosting=bool(exit_info.get("hosting")),
        risk_score=risk_score,
        ipapi_ok=bool(exit_info.get("ipapi_ok")),
    )
    res["detail"] = " · ".join(bits)
    return res


def evaluate_instant_kill(
    exit_info: Dict[str, object],
    hijack: Dict[str, object],
    purity: Dict[str, object],
    baseline: Optional[Dict[str, str]] = None,
    ipv6_leak_reason: str = "",
    claude_trace_non_sg: str = "",
) -> Tuple[bool, str]:
    """零容忍瞬间熔断决策函数：任意一条红线触发立刻返回 (True, reason)，绝不等待多次重试。"""
    if hijack.get("has_hijack"):
        return True, "检测到系统代理或 TUN 接管：%s" % "；".join(hijack.get("reasons") or [])
    if ipv6_leak_reason:
        return True, ipv6_leak_reason
    if not exit_info.get("ok"):
        return True, "无法确认新加坡直连出口，按零容忍铁律立即熔断"
    cc = str(exit_info.get("country") or "").upper()
    if not is_allowed_sg(cc):
        return True, "出口落入非新加坡地区 %s，触发瞬间熔断" % country_name(cc)
    if not exit_info.get("all_sg"):
        return True, "双源交叉核验未全部确认 SG（%s），触发瞬间熔断" % (exit_info.get("error") or "")
    if claude_trace_non_sg:
        return True, claude_trace_non_sg
    if not purity.get("clean"):
        return True, "IP 纯净度不达标（%s），触发瞬间熔断" % (purity.get("label") or "高风险")
    if not baseline:
        return True, "尚未绑定新加坡 eSIM 基准。请先连上新加坡直连网络，点击「绑定当前 SG 基准」锁定后再启动"
    if baseline:
        base_asn = str(baseline.get("asn") or "").upper()
        cur_asn = str(exit_info.get("asn") or "").upper()
        base_c = normalized_carrier("%s %s" % (baseline.get("isp") or "", baseline.get("org") or ""))
        cur_c = normalized_carrier("%s %s" % (exit_info.get("isp") or "", exit_info.get("org") or ""))
        same_asn = bool(base_asn and cur_asn and base_asn == cur_asn)
        same_carrier = bool(base_c and cur_c and base_c == cur_c)
        if (base_asn or base_c) and not (same_asn or same_carrier):
            return True, "出口运营商偏离已绑定新加坡 eSIM 基准"
    return False, "新加坡原生态直连正常 (SG)"


def probe_ipv6_direct() -> Optional[Tuple[str, str]]:
    code, body, _, _ = fetch_direct("https://www.cloudflare.com/cdn-cgi/trace", timeout=4, ipv6=True)
    if code and body:
        t = parse_trace(body)
        if ":" in (t.get("ip") or "") and t.get("loc"):
            return t["ip"], t["loc"].upper()
    try:
        infos = socket.getaddrinfo("api64.ipify.org", 443, socket.AF_INET6, socket.SOCK_STREAM)
        if not infos:
            return None
    except Exception:
        return None
    _, body2, _, _ = fetch_direct("https://api64.ipify.org", timeout=4, ipv6=True)
    ip = (body2 or "").strip()
    if ":" not in ip or " " in ip:
        return None
    if any(ip.lower().startswith(p) for p in CN_IPV6_PREFIXES):
        return ip, "CN"
    _, info_body, _, _ = fetch_direct("https://ipinfo.io/%s/json" % ip, timeout=5)
    cc = ""
    if info_body:
        try:
            cc = str(json.loads(info_body).get("country") or "").upper()
        except Exception:
            pass
    return ip, cc


def probe_domain_direct(host: str) -> Tuple[bool, int, str]:
    code, body, final_url, err = fetch_direct("https://%s/" % host, timeout=7)
    if code == 0:
        low_err = (err or "").lower()
        if "ssl" in low_err or "certificate" in low_err:
            return False, 0, "TLS/证书校验异常"
        return False, 0, err or "直连超时或无法连接"
    if "app-unavailable-in-region" in (final_url or "").lower() or "app-unavailable-in-region" in (body or "").lower():
        return False, code, "跳转到地区不可用页面"
    if code == 403:
        return True, code, "返回 403（Cloudflare 常规校验）"
    if 200 <= code <= 499:
        return True, code, "可达"
    return False, code, "异常状态码 HTTP %d" % code


def local_dns_servers() -> List[str]:
    servers: List[str] = []
    if sys.platform == "win32":
        try:
            out = subprocess.check_output(["ipconfig", "/all"], text=True, errors="replace", timeout=5)
            for line in out.splitlines():
                if "DNS" in line.upper() and ":" in line:
                    val = line.split(":", 1)[-1].strip()
                    if val and val not in servers:
                        servers.append(val)
        except Exception:
            pass
    else:
        try:
            out = subprocess.check_output(["/usr/sbin/scutil", "--dns"], text=True, errors="replace", timeout=4)
            for line in out.splitlines():
                if "for scoped queries" in line:
                    break
                if "nameserver" in line and ":" in line:
                    val = line.split(":", 1)[-1].strip()
                    if val and val not in servers:
                        servers.append(val)
        except Exception:
            pass
    return servers


def read_base_url() -> str:
    official = ("", "https://api.anthropic.com", "https://api.anthropic.com/")
    env_val = (os.environ.get("ANTHROPIC_BASE_URL") or "").strip()
    if env_val.lower() not in official:
        return env_val
    home = os.path.expanduser("~")
    for rel in (os.path.join(".claude", "settings.json"), os.path.join(".claude", "settings.local.json")):
        path = os.path.join(home, rel)
        if not os.path.exists(path):
            continue
        try:
            with open(path, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            for val in (data.get("ANTHROPIC_BASE_URL"), (data.get("env") or {}).get("ANTHROPIC_BASE_URL")):
                s = str(val or "").strip()
                if s.lower() not in official:
                    return s
        except Exception:
            continue
    return ""


def process_scan_text() -> str:
    try:
        if sys.platform == "win32":
            # 读取完整命令行，才能区分官方 Claude Duet 与第三方 claude-duet 会话共享进程
            cmd = [
                "powershell", "-NoProfile", "-Command",
                "Get-CimInstance Win32_Process | Select-Object -ExpandProperty CommandLine",
            ]
            try:
                return subprocess.check_output(cmd, text=True, errors="replace", timeout=6)
            except Exception:
                return subprocess.check_output(["tasklist", "/v"], text=True, errors="replace", timeout=4)
        return subprocess.check_output(["ps", "-axo", "args="], text=True, errors="replace", timeout=4)
    except Exception:
        return ""


def sharing_proxy_risks(process_text: Optional[str] = None) -> List[str]:
    text = process_scan_text() if process_text is None else process_text
    risks: List[str] = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        lower = line.lower()
        if "claudesafelauncher" in lower or "claude_safe_check" in lower or "claude 安全启动器" in lower:
            continue
        # 官方 Claude Duet 客户端路径不含连字符写法 claude-duet
        if "claude-duet" in lower and "claude duet.app" not in lower and "claude duet.exe" not in lower:
            msg = "检测到第三方会话共享代理 (claude-duet) 正在运行"
            if msg not in risks:
                risks.append(msg)
    return risks


def poller_notes() -> List[str]:
    notes: List[str] = []
    try:
        out = process_scan_text().lower()
        if "codexbar" in out:
            notes.append("CodexBar 正在运行")
        if "openusage" in out:
            notes.append("OpenUsage 正在运行")
    except Exception:
        pass
    return notes


def consistency_light(claude_loc: str, api_loc: str) -> Tuple[str, str, str]:
    """第 10 项：任一端地区取不到时不得显示成 SG，也不得亮绿灯。"""
    shown_claude = claude_loc or "无法核验"
    shown_api = api_loc or "无法核验"
    measured = "claude.ai=%s；api.anthropic.com=%s" % (shown_claude, shown_api)
    if (claude_loc and not is_allowed_sg(claude_loc)) or (api_loc and not is_allowed_sg(api_loc)):
        return "red", measured, "存在非新加坡出口"
    if not claude_loc or not api_loc:
        return "yellow", measured, "未能同时取得 claude.ai 与 api.anthropic.com 的完整出口校验"
    if claude_loc != api_loc:
        return "red", measured, "claude.ai 与 api.anthropic.com 出口国家不一致"
    return "green", measured, "全端一致直连新加坡"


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


def load_baseline() -> Optional[Dict[str, str]]:
    path = os.path.join(data_dir(), "esim-baseline.json")
    if not os.path.exists(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        return data if isinstance(data, dict) else None
    except Exception:
        return None


def save_baseline(exit_info: Dict[str, object]) -> None:
    path = os.path.join(data_dir(), "esim-baseline.json")
    payload = {
        "asn": str(exit_info.get("asn") or ""),
        "isp": str(exit_info.get("isp") or ""),
        "org": str(exit_info.get("org") or ""),
        "country": ALLOWED_COUNTRY,
        "bound_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2)


def run_check() -> Dict[str, object]:
    hijack = detect_hijack()
    exit_info = fetch_exit_direct(fast=False)
    purity = assess_purity(exit_info)
    baseline = load_baseline()

    items: List[Dict[str, str]] = []
    red: List[str] = []
    yellow: List[str] = []

    def add(item_id: int, title: str, light: str, measured: str, conclusion: str) -> None:
        items.append({"id": str(item_id), "title": title, "light": light, "measured": measured, "conclusion": conclusion})
        if light == "red":
            red.append("%s：%s" % (title, conclusion))
        elif light == "yellow":
            yellow.append("%s：%s" % (title, conclusion))

    # 1. 新加坡（SG）出口双源交叉核验
    if not exit_info.get("ok") or not exit_info.get("all_sg"):
        add(1, "新加坡（SG）出口双源交叉核验", "red", "%s %s" % (exit_info.get("country") or "未知", exit_info.get("ip") or ""), str(exit_info.get("error") or "非新加坡直连出口"))
    else:
        add(1, "新加坡（SG）出口双源交叉核验", "green", "SG %s · %s" % (exit_info.get("ip"), exit_info.get("isp") or exit_info.get("org")), "多源交叉确认出口为新加坡 (SG)")

    # 2. 新加坡 eSIM 基准锁定
    if not baseline:
        guide = "请先连上新加坡直连网络，点击「绑定当前 SG 基准」锁定后再启动"
        if exit_info.get("ok") and exit_info.get("all_sg"):
            add(2, "新加坡 eSIM 基准锁定", "red", "尚未绑定基准", guide)
        else:
            add(2, "新加坡 eSIM 基准锁定", "red", "尚未绑定基准，且当前非有效新加坡出口", guide)
    else:
        should_kill_b, reason_b = evaluate_instant_kill(exit_info, {"has_hijack": False}, {"clean": True}, baseline=baseline)
        if should_kill_b and "基准" in reason_b:
            add(2, "新加坡 eSIM 基准锁定", "red", "基准 %s (%s)" % (baseline.get("isp"), baseline.get("asn")), reason_b)
        else:
            add(2, "新加坡 eSIM 基准锁定", "green", "基准 %s (%s)" % (baseline.get("isp"), baseline.get("asn")), "与已绑定新加坡 eSIM 运营商一致（允许动态换 IP）")

    # 3. IP 纯净度与反机房/代理检测
    if not purity.get("clean"):
        add(3, "IP 纯净度与反机房/代理检测", "red", str(purity.get("detail") or ""), str(purity.get("label")))
    else:
        add(3, "IP 纯净度与反机房/代理检测", "green", str(purity.get("detail") or ""), str(purity.get("label")))

    # 4. 严格防代理与 TUN 劫持
    if hijack.get("has_hijack"):
        add(4, "严格防代理与 TUN 劫持", "red", str(hijack.get("summary")), "严禁开启系统代理、Clash/Surge TUN 或代理环境变量")
    else:
        add(4, "严格防代理与 TUN 劫持", "green", str(hijack.get("summary")), "未发现任何代理或 TUN 劫持")

    # 5. IPv6 与 DNS 防泄漏核验
    v6 = probe_ipv6_direct()
    dns = local_dns_servers()
    cn_dns = [d for d in dns if d in CN_DNS]
    if v6 and ipv6_is_leak(v6[1], v6[0]):
        add(5, "IPv6 与 DNS 防泄漏核验", "red", "IPv6 %s (%s)；DNS %s" % (v6[0], v6[1], ", ".join(dns)), "IPv6 出口泄漏至非新加坡地区")
    elif any(d.startswith(("198.18.", "198.19.")) for d in dns):
        add(5, "IPv6 与 DNS 防泄漏核验", "red", "DNS %s" % ", ".join(dns), "检测到代理 Fake-IP DNS 劫持")
    elif cn_dns:
        add(5, "IPv6 与 DNS 防泄漏核验", "yellow", "DNS %s" % ", ".join(dns), "检测到国内公共 DNS，建议改为 1.1.1.1 / 8.8.8.8")
    else:
        add(5, "IPv6 与 DNS 防泄漏核验", "green", "无非 SG IPv6 泄漏；DNS %s" % (", ".join(dns) or "自动"), "IPv6 与 DNS 正常")

    # 6. 核心 Claude 域名直连可达性与地区跳转检测
    domain_notes: List[str] = []
    crit_fail: List[str] = []
    extra_fail: List[str] = []
    for host in CORE_DOMAINS + EXTRA_DOMAINS:
        ok, code, note = probe_domain_direct(host)
        domain_notes.append("%s=%s" % (host, code))
        if not ok:
            (crit_fail if host in CORE_DOMAINS else extra_fail).append("%s（%s）" % (host, note))
    _, trace_claude, _, _ = fetch_direct("https://claude.ai/cdn-cgi/trace", timeout=5)
    claude_loc = (parse_trace(trace_claude).get("loc") or "").upper()
    if crit_fail:
        add(6, "核心 Claude 域名直连可达性", "red", "，".join(domain_notes), "关键域名异常：%s" % "；".join(crit_fail))
    elif claude_loc and not is_allowed_sg(claude_loc):
        add(6, "核心 Claude 域名直连可达性", "red", "claude.ai loc=%s" % claude_loc, "claude.ai 识别出口非新加坡")
    elif extra_fail:
        add(6, "核心 Claude 域名直连可达性", "yellow", "，".join(domain_notes), "附属域名异常：%s" % "；".join(extra_fail))
    else:
        add(6, "核心 Claude 域名直连可达性", "green", "，".join(domain_notes), "全部核心域名直连可达")

    # 7. 禁止非官方中转与异常 API 劫持
    base_url = read_base_url()
    if base_url:
        add(7, "禁止非官方中转与异常 API 劫持", "red", base_url, "检测到非官方 ANTHROPIC_BASE_URL")
    else:
        add(7, "禁止非官方中转与异常 API 劫持", "green", "未发现第三方中转配置", "所有 API 走官方端点")

    # 8. 禁止第三方凭据共享与高频轮询风控工具
    sharing = sharing_proxy_risks()
    pollers = poller_notes()
    if sharing:
        add(8, "禁止第三方凭据共享与高频轮询风控工具", "red", "；".join(sharing), "检测到第三方 claude-duet 会话共享代理")
    elif pollers:
        add(8, "禁止第三方凭据共享与高频轮询风控工具", "yellow", "；".join(pollers), "检测到高频查询额度的第三方工具")
    else:
        add(8, "禁止第三方凭据共享与高频轮询风控工具", "green", "未发现第三方 claude-duet 会话共享代理、CodexBar / OpenUsage", "本机进程干净")

    # 9. 时区与时钟一致性
    offset = datetime.now().astimezone().utcoffset()
    local_hours = int(offset.total_seconds() // 3600) if offset else 0
    skew = abs(time.time() - float(exit_info["server_ts"])) if exit_info.get("server_ts") else 0.0
    if skew >= 5.0:
        add(9, "系统时钟与时区一致性", "yellow", "UTC%+d，偏差 %.1f 秒" % (local_hours, skew), "系统时钟偏差 >= 5 秒")
    elif local_hours != 8:
        add(9, "系统时钟与时区一致性", "yellow", "本机 UTC%+d" % local_hours, "与新加坡 UTC+8 偏移不一致")
    else:
        add(9, "系统时钟与时区一致性", "green", "UTC+8，时钟偏差 %.1f 秒" % skew, "时区与时钟同步正常")

    # 10. claude.ai 与 api.anthropic.com 全端一致性
    _, trace_api, _, _ = fetch_direct("https://api.anthropic.com/cdn-cgi/trace", timeout=5)
    api_loc = (parse_trace(trace_api).get("loc") or "").upper()
    light10, measured10, conclusion10 = consistency_light(claude_loc, api_loc)
    add(10, "全端出口一致性核验", light10, measured10, conclusion10)

    # 11. 启动纯净环境隔离
    add(11, "启动纯净环境隔离", "red" if hijack.get("env") else "green", "启动前自动清空代理环境变量", "残留代理环境变量" if hijack.get("env") else "纯净隔离就绪")

    # 12. 浏览器 WebRTC / DNS 快捷复核
    add(12, "浏览器 WebRTC / DNS 快捷复核", "green", "browserleaks.com/webrtc · browserleaks.com/dns · checkcc.org", "可随时在浏览器复核无真实 IP 泄漏")

    overall = "red" if red else ("yellow" if yellow else "green")
    headline = {
        "green": "12 项新加坡直连风控全部通过，可安全启动",
        "yellow": "存在黄灯提醒，确认风险后可启动",
        "red": "触发红灯阻断，严禁启动 Claude",
    }[overall]

    return {
        "passed": overall == "green",
        "can_confirm": overall == "yellow" and not red,
        "overall": overall,
        "ip": exit_info.get("ip", ""),
        "country": exit_info.get("country", ""),
        "carrier": exit_info.get("isp") or exit_info.get("org") or "",
        "purity": purity.get("label", ""),
        "reasons": red + yellow,
        "red": red,
        "yellow": yellow,
        "items": items,
        "headline": headline,
        "summary": "%s · %s · %s · 红 %d · 黄 %d" % (
            country_name(str(exit_info.get("country") or "")),
            exit_info.get("ip") or "未取得",
            purity.get("label"),
            len(red),
            len(yellow),
        ),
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
    candidates = [
        os.path.join(local, "AnthropicClaude", "claude.exe"),
        os.path.join(local, "AnthropicClaude", "Claude.exe"),
        os.path.join(local, "Programs", "Claude", "Claude.exe"),
        os.path.join(os.environ.get("PROGRAMFILES", ""), "Claude", "Claude.exe"),
        os.path.join(home, "Applications", "Claude.app"),
        "/Applications/Claude.app",
    ]
    found = _existing(candidates)
    if found:
        return found
    versions = glob.glob(os.path.join(local, "AnthropicClaude", "app-*", "Claude.exe"))
    versions += glob.glob(os.path.join(local, "AnthropicClaude", "app-*", "claude.exe"))
    if versions:
        versions.sort(key=lambda p: os.path.getmtime(p), reverse=True)
        return versions[0]
    return None


def find_duet() -> Optional[str]:
    home = os.path.expanduser("~")
    local = os.environ.get("LOCALAPPDATA", "")
    return _existing([
        "/Applications/Claude Duet.app",
        os.path.join(home, "Applications", "Claude Duet.app"),
        os.path.join(local, "Claude Duet", "Claude Duet.exe"),
        os.path.join(local, "Programs", "Claude Duet", "Claude Duet.exe"),
    ])


def find_code() -> Optional[str]:
    home = os.path.expanduser("~")
    roaming = os.environ.get("APPDATA", "")
    found = _existing([
        os.path.join(home, ".local", "bin", "claude"),
        os.path.join(home, ".local", "bin", "claude.exe"),
        os.path.join(roaming, "npm", "claude.cmd"),
        os.path.join(roaming, "npm", "claude.exe"),
        "/usr/local/bin/claude",
        "/opt/homebrew/bin/claude",
    ])
    return found or shutil.which("claude") or shutil.which("claude.exe") or shutil.which("claude.cmd")


def launch_target(target: str) -> str:
    env = clean_direct_env()
    if target == "duet":
        path = find_duet()
        if path:
            subprocess.Popen(["open", "-a", path] if sys.platform == "darwin" else [path], env=env)
            return "已以纯净无代理环境启动官方 Claude Duet"
        webbrowser.open("https://claude.ai/duet")
        return "未安装官方 Duet 客户端，已打开网页版"
    if target == "code":
        binary = find_code()
        if not binary:
            return "未找到官方 Claude Code。"
        if sys.platform == "win32":
            subprocess.Popen(
                ["cmd.exe", "/k", "set HTTP_PROXY=&set HTTPS_PROXY=&set ALL_PROXY=&call", binary],
                env=env,
                creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0),
            )
            return "已打开无代理纯净 Claude Code 终端"
        subprocess.Popen([binary], env=env)
        return "已以纯净环境启动 Claude Code"
    path = find_desktop()
    if path:
        subprocess.Popen(["open", "-a", path] if sys.platform == "darwin" else [path], env=env)
        return "已以纯净无代理环境启动 Claude Desktop"
    return "未找到官方 Claude 客户端。"


def process_running() -> bool:
    try:
        if sys.platform == "win32":
            out = subprocess.check_output(["tasklist"], text=True, errors="replace", timeout=4).lower()
            return ("claude.exe" in out) or ("claude duet" in out)
        out = subprocess.check_output(["ps", "-axo", "args="], text=True, errors="replace", timeout=4)
        return any(k in out for k in ("/Claude.app/", "/Claude Duet.app/", "/.local/bin/claude", "/claude-code/"))
    except Exception:
        return False


def quit_claude() -> None:
    """瞬间强杀全部 Claude 相关进程及其子进程（绝不误杀其他程序）。"""
    if sys.platform == "win32":
        for name in ("Claude.exe", "claude.exe", "Claude Duet.exe"):
            subprocess.run(["taskkill", "/IM", name, "/T", "/F"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return
    try:
        out = subprocess.check_output(["ps", "-axo", "pid=,args="], text=True, errors="replace", timeout=3)
        me = os.getpid()
        pids: List[int] = []
        for line in out.splitlines():
            text = line.strip()
            pid_text, _, args = text.partition(" ")
            if not pid_text.isdigit() or int(pid_text) == me:
                continue
            if any(skip in args for skip in ("claude_safe_check", "ClaudeSafeLauncher", "Claude 安全启动器", "/.claude-guard/", "claude-weekly-reset")):
                continue
            if any(hit in args for hit in ("/Claude.app/", "/Claude Duet.app/", "/.local/bin/claude", "/claude-code/")):
                pids.append(int(pid_text))
        for pid in pids:
            try:
                os.kill(pid, 15)
            except Exception:
                pass
        if pids:
            time.sleep(0.3)
            for pid in pids:
                try:
                    os.kill(pid, 9)
                except Exception:
                    pass
    except Exception:
        pass


def disable_windows_system_proxy() -> str:
    if sys.platform != "win32":
        return "请在 macOS 系统设置中关闭系统代理与 TUN。"
    try:
        import winreg
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Internet Settings", 0, winreg.KEY_SET_VALUE)
        winreg.SetValueEx(key, "ProxyEnable", 0, winreg.REG_DWORD, 0)
        try:
            winreg.DeleteValue(key, "AutoConfigURL")
        except FileNotFoundError:
            pass
        winreg.CloseKey(key)
        return "已关闭 Windows 系统代理与 PAC 配置。"
    except Exception as exc:
        return "关闭系统代理失败：%s" % exc


def repair_now() -> List[str]:
    logs: List[str] = []
    home = os.path.expanduser("~")
    for rel in (os.path.join(".claude", "settings.json"), os.path.join(".claude", "settings.local.json")):
        path = os.path.join(home, rel)
        if not os.path.exists(path):
            continue
        try:
            with open(path, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            dirty = False
            if "ANTHROPIC_BASE_URL" in data:
                data.pop("ANTHROPIC_BASE_URL", None)
                dirty = True
            if isinstance(data.get("env"), dict) and "ANTHROPIC_BASE_URL" in data["env"]:
                data["env"].pop("ANTHROPIC_BASE_URL", None)
                dirty = True
            if dirty:
                shutil.copy2(path, path + ".bak-safe-launcher")
                with open(path, "w", encoding="utf-8") as fh:
                    json.dump(data, fh, ensure_ascii=False, indent=2)
                logs.append("已安全备份并清除 %s 中的第三方 ANTHROPIC_BASE_URL" % rel)
        except Exception as exc:
            logs.append("处理 %s 失败：%s" % (rel, exc))

    hijack = detect_hijack()
    if hijack.get("system"):
        logs.append(disable_windows_system_proxy())
    if not logs:
        logs.append("没有可自动修改的本地项目。")
    return logs


def self_test() -> int:
    sg_ok = aggregate_exit_sources([
        {"source": "Cloudflare", "ok": True, "ip": "119.234.57.210", "country": "SG"},
        {"source": "ip-api", "ok": True, "ip": "119.234.57.210", "country": "SG", "asn": "AS45143", "isp": "Singtel Mobile", "org": "SINGTEL", "mobile": True, "proxy": False, "hosting": False},
    ])
    sg_clean = classify_purity("SG", "AS45143", "Singtel Mobile", "SINGTEL", True, False, False, 0, True)
    sg_dc = classify_purity("SG", "AS14061", "DigitalOcean", "DigitalOcean", False, False, True, 0, True)
    sg_high_risk = classify_purity("SG", "AS45143", "Singtel", "Singtel", True, False, False, 80, True)
    cn_exit = aggregate_exit_sources([
        {"source": "Cloudflare", "ok": True, "ip": "114.80.1.1", "country": "CN"},
        {"source": "ip-api", "ok": True, "ip": "114.80.1.1", "country": "CN"},
    ])
    us_exit = aggregate_exit_sources([
        {"source": "Cloudflare", "ok": True, "ip": "8.8.8.8", "country": "US"},
        {"source": "ip-api", "ok": True, "ip": "8.8.8.8", "country": "US"},
    ])
    no_hijack = {"has_hijack": False, "reasons": []}
    with_hijack = {"has_hijack": True, "reasons": ["Windows 系统代理已开启 (127.0.0.1:7897)"]}
    baseline = {"asn": "AS45143", "isp": "Singtel Mobile", "org": "SINGTEL"}

    checks = [
        (is_allowed_sg("SG"), "新加坡 (SG) 是唯一允许出口"),
        (not is_allowed_sg("CN") and not is_allowed_sg("HK") and not is_allowed_sg("US") and not is_allowed_sg("JP"), "CN/HK/US/JP 均判定为非新加坡"),
        (bool(sg_ok["all_sg"]) and bool(sg_clean["clean"]), "新加坡原生蜂窝双源一致应判定为纯净绿灯"),
        (not sg_dc["clean"], "新加坡机房 Hosting IP 必须拦截"),
        (not sg_high_risk["clean"], "风控分 >= 60 必须拦截"),
        (evaluate_instant_kill(sg_ok, no_hijack, sg_clean, baseline=baseline)[0] is False, "正常新加坡蜂窝且符合基准不触发熔断"),
        (evaluate_instant_kill(sg_ok, no_hijack, sg_clean, baseline=None)[0] is True, "未绑定新加坡 eSIM 基准必须触发熔断并禁止继续运行"),
        (consistency_light("", "SG")[0] == "yellow" and "SG" not in consistency_light("", "SG")[1].split("；")[0], "claude.ai 地区取不到时不得显示成 SG 或亮绿灯"),
        (consistency_light("SG", "")[0] == "yellow" and consistency_light("SG", "")[1].endswith("无法核验"), "api.anthropic.com 地区取不到时必须诚实提示无法核验"),
        (consistency_light("SG", "SG")[0] == "green", "两端都核验为 SG 时第 10 项才允许绿灯"),
        (consistency_light("CN", "SG")[0] == "red", "任一端非新加坡时第 10 项必须红灯"),
        (sharing_proxy_risks("node /opt/claude-duet/server.js") != [], "第三方 claude-duet 会话共享进程必须被扫描到"),
        (sharing_proxy_risks(r"C:\Program Files\Claude Duet\Claude Duet.exe") == [], "官方 Claude Duet 客户端不得误判为第三方共享代理"),
        (evaluate_instant_kill(cn_exit, no_hijack, sg_clean)[0] is True, "出口落入 CN 必须瞬间触发熔断"),
        (evaluate_instant_kill(us_exit, no_hijack, sg_clean)[0] is True, "出口落入 US（非 SG）必须瞬间触发熔断"),
        (evaluate_instant_kill(sg_ok, no_hijack, sg_dc)[0] is True, "新加坡机房 IP 必须瞬间触发熔断"),
        (evaluate_instant_kill(sg_ok, with_hijack, sg_clean)[0] is True, "开启 Clash 系统代理必须瞬间触发熔断"),
        (evaluate_instant_kill({"ok": False}, no_hijack, sg_clean)[0] is True, "无法确认新加坡出口按零容忍立即触发熔断"),
        (ipv6_is_leak("CN", "240e:390::1") is True, "大陆 240e:: IPv6 必须判为泄漏"),
        (ipv6_is_leak("SG", "2406:3003::1") is False, "新加坡 IPv6 不应误判为泄漏"),
        (detect_env_proxy({"HTTP_PROXY": "http://127.0.0.1:7897"}) != [], "检测到 HTTP_PROXY 代理环境变量"),
        ("HTTP_PROXY" not in clean_direct_env({"HTTP_PROXY": "http://127.0.0.1:7897", "PATH": "/usr/bin"}), "clean_direct_env 必须清除代理变量"),
    ]
    fail = 0
    for ok, title in checks:
        print(("PASS  " if ok else "FAIL  ") + title)
        if not ok:
            fail += 1
    print("Windows 版自测汇总：通过 %d 项，失败 %d 项" % (len(checks) - fail, fail))
    return 1 if fail else 0


UI_HTML = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<title>Claude 安全启动器（新加坡直连零容忍版）· 作者：小兴兴</title>
<style>
body { margin:0; font-family:"Microsoft YaHei","PingFang SC",sans-serif; background:#f4f6f8; color:#1d1d1f; }
.wrap { width:480px; margin:24px auto; background:#fff; border-radius:12px; overflow:hidden; box-shadow:0 8px 24px rgba(0,0,0,.08); }
.author { background:#dbe7ff; font-size:17px; font-weight:700; padding:12px 16px; }
.banner { padding:12px 16px; border-bottom:1px solid #eee; }
.headline { font-size:17px; font-weight:700; }
.summary,.detail,.note { font-size:13px; color:#444; white-space:pre-wrap; }
.detail { padding:8px 16px; }
.row { padding:8px 16px; display:flex; gap:8px; flex-wrap:wrap; }
button { border:0; border-radius:8px; padding:8px 12px; font-size:13px; cursor:pointer; background:#e8eef8; }
button.primary { background:#2f6fed; color:#fff; }
button.danger { background:#e5484d; color:#fff; }
button:disabled { opacity:.5; cursor:default; }
.note { padding:0 16px 16px; color:#666; }
</style>
</head>
<body>
<div class="wrap">
  <div class="author">Claude 安全启动器 · 新加坡直连零容忍版（作者：小兴兴）</div>
  <div class="banner">
    <div class="headline" id="headline">准备检测</div>
    <div class="summary" id="summary">仅允许新加坡 (SG) 原生直连，严禁 Clash / 代理 / TUN</div>
  </div>
  <div class="detail" id="detail">打开后会自动执行 12 项新加坡直连风控检测。</div>
  <div class="detail" id="guard">瞬间熔断守护：待命（每 3 秒校验）</div>
  <div class="detail" id="action"></div>
  <div class="row">
    <button onclick="post('/api/check')">立即体检</button>
    <button onclick="post('/api/bind')">绑定 SG 基准</button>
    <button onclick="post('/api/repair')">一键修复</button>
    <button onclick="showReport()">12 项报告</button>
  </div>
  <div class="row">
    <button class="primary" onclick="launch('desktop')">启动 Claude</button>
    <button onclick="launch('duet')">Duet</button>
    <button onclick="launch('code')">纯净 Code</button>
    <button class="danger" onclick="post('/api/kill')">紧急全杀</button>
  </div>
  <div class="note">铁律：仅限新加坡原生直连。使用中若出口偏离 SG、开启代理/TUN 或纯净度不达标，将瞬间强杀全部 Claude 进程。</div>
</div>
<script>
async function post(url, body) {
  await fetch(url, {method:'POST', headers:{'Content-Type':'application/json'}, body: body ? JSON.stringify(body) : '{}'});
  await refresh();
}
async function launch(target) { await post('/api/launch', {target: target}); }
async function refresh() {
  const data = await (await fetch('/api/status')).json();
  document.getElementById('headline').textContent = data.busy ? '正在核验新加坡直连…' : (data.headline || '准备检测');
  document.getElementById('summary').textContent = data.summary || '';
  document.getElementById('detail').textContent = data.detail || '';
  document.getElementById('guard').textContent = data.guard || '';
  document.getElementById('action').textContent = data.action || '';
  document.querySelectorAll('button').forEach(btn => btn.disabled = !!data.busy);
}
function showReport() {
  fetch('/api/status').then(r => r.json()).then(data => {
    const win = window.open('', 'report');
    const items = (data.items || []).map(item => '[' + item.light + '] ' + item.id + '. ' + item.title + '\\n实测：' + item.measured + '\\n结论：' + item.conclusion).join('\\n\\n');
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
STATE: Dict[str, object] = {
    "busy": False,
    "report": None,
    "headline": "准备检测",
    "summary": "仅允许新加坡 (SG) 原生直连",
    "detail": "正在执行首次 12 项新加坡直连风控检测…",
    "guard": "瞬间熔断守护：每 3 秒高频校验中",
    "action": "",
}


def apply_report(result: Dict[str, object], action: Optional[str] = None) -> None:
    lines = [
        "出口：%s %s" % (country_name(str(result.get("country") or "")), result.get("ip") or "未取得"),
        "运营商：%s" % (result.get("carrier") or "未知"),
        "纯净度：%s" % (result.get("purity") or "未知"),
    ]
    for r in result.get("red") or []:
        lines.append("• [红灯] %s" % r)
    for y in result.get("yellow") or []:
        lines.append("• [黄灯] %s" % y)
    with STATE_LOCK:
        STATE["report"] = result
        STATE["headline"] = result.get("headline") or ""
        STATE["summary"] = result.get("summary") or ""
        STATE["detail"] = "\n".join(lines)
        if action is not None:
            STATE["action"] = action
        STATE["busy"] = False


def job_worker(kind: str, target: str = "") -> None:
    try:
        if kind == "bind":
            hijack = detect_hijack()
            ex = fetch_exit_direct(fast=False)
            pur = assess_purity(ex)
            if hijack["has_hijack"] or not ex.get("all_sg") or not pur.get("clean"):
                apply_report(run_check(), "拒绝绑定：必须为无代理且纯净的新加坡 (SG) 直连。")
                return
            save_baseline(ex)
            apply_report(run_check(), "已绑定新加坡 eSIM 基准：%s (%s)" % (ex.get("isp"), ex.get("asn")))
            return
        if kind == "kill":
            quit_claude()
            with STATE_LOCK:
                STATE["busy"] = False
                STATE["action"] = "已紧急强杀全部 Claude 相关进程。"
            return
        if kind == "repair":
            logs = repair_now()
            apply_report(run_check(), "；".join(logs))
            return
        res = run_check()
        if kind == "launch":
            if res.get("overall") == "red":
                apply_report(res, "红灯阻断，严禁启动 Claude。")
                return
            msg = launch_target(target)
            apply_report(res, msg)
            return
        apply_report(res, None)
    except Exception as exc:
        with STATE_LOCK:
            STATE["busy"] = False
            STATE["action"] = "处理失败：%s" % exc


def start_job(kind: str, target: str = "") -> None:
    with STATE_LOCK:
        if STATE.get("busy"):
            return
        STATE["busy"] = True
    threading.Thread(target=job_worker, args=(kind, target), daemon=True).start()


def guard_loop() -> None:
    while True:
        try:
            hijack = detect_hijack()
            ex = fetch_exit_direct(fast=True)
            pur = assess_purity(ex)
            v6 = probe_ipv6_direct()
            v6_reason = ("IPv6 泄漏：%s %s" % (v6[0], v6[1])) if (v6 and ipv6_is_leak(v6[1], v6[0])) else ""
            should_kill, reason = evaluate_instant_kill(ex, hijack, pur, baseline=load_baseline(), ipv6_leak_reason=v6_reason)
            running = process_running()
            with STATE_LOCK:
                if should_kill:
                    if running:
                        quit_claude()
                        STATE["guard"] = "已瞬间强杀 Claude · %s" % reason
                        STATE["action"] = "已触发瞬间熔断强杀 Claude：%s" % reason
                    else:
                        STATE["guard"] = "熔断警戒：%s" % reason
                else:
                    STATE["guard"] = "实时守护中（3s）· SG %s 正常" % ex.get("ip")
        except Exception:
            pass
        time.sleep(3)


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
            with STATE_LOCK:
                rep = STATE.get("report") or {}
                payload = {
                    "busy": STATE.get("busy"),
                    "headline": STATE.get("headline"),
                    "summary": STATE.get("summary"),
                    "detail": STATE.get("detail"),
                    "guard": STATE.get("guard"),
                    "action": STATE.get("action"),
                    "items": rep.get("items") if isinstance(rep, dict) else [],
                }
            self._send(200, json.dumps(payload, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")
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
        elif self.path.startswith("/api/bind"):
            start_job("bind")
        elif self.path.startswith("/api/repair"):
            start_job("repair")
        elif self.path.startswith("/api/kill"):
            start_job("kill")
        elif self.path.startswith("/api/launch"):
            start_job("launch", str(data.get("target") or "desktop"))
        self._send(200, b'{"ok":true}', "application/json; charset=utf-8")


def run_gui(open_browser: bool = True) -> int:
    server = ThreadingHTTPServer(("127.0.0.1", 0), LauncherHandler)
    port = server.server_address[1]
    url = "http://127.0.0.1:%d/" % port
    threading.Thread(target=server.serve_forever, daemon=True).start()
    threading.Thread(target=guard_loop, daemon=True).start()
    start_job("check")
    print("Claude 安全启动器（新加坡直连零容忍版）· 作者：小兴兴")
    print("控制面板：%s" % url)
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
    if "--json" in args:
        res = run_check()
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res.get("overall") != "red" else 2
    if "--serve" in args:
        return run_gui(open_browser=False)
    return run_gui(open_browser=True)


if __name__ == "__main__":
    sys.exit(main())
