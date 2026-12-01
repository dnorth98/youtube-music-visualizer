"""Flash config persistence, Soft-AP captive setup portal, and mDNS discovery."""

import asyncio
import gc
import json
import os
import socket
import time

DEFAULT_CONFIG_PATH = "/config.json"
AP_IP = "192.168.4.1"
MDNS_ADDR = "224.0.0.251"
MDNS_PORT = 5353
MDNS_SERVICE = "_ytm-viz._tcp.local."


def _ticks_ms():
    if hasattr(time, "ticks_ms"):
        return time.ticks_ms()
    return int(time.monotonic() * 1000)


def _ticks_diff(a, b):
    if hasattr(time, "ticks_diff"):
        return time.ticks_diff(a, b)
    return a - b


def default_config():
    """Return default device configuration stored in flash."""
    return {
        "ssid": "",
        "password": "",
        "backend_url": "",
        "device_name": "YTM Matrix",
        "brightness": 0.95,
        "rotation": 0,
        "force_setup": False,
    }


def normalize_backend_url(raw):
    """Strip trailing slashes and auto-prepend `http://` when omitted."""
    cleaned = str(raw or "").strip().rstrip("/")
    if not cleaned:
        return ""
    if not cleaned.startswith("http://") and not cleaned.startswith("https://"):
        cleaned = "http://" + cleaned
    return cleaned


def load_config(path=DEFAULT_CONFIG_PATH):
    """Load JSON config from flash, returning defaults on missing or invalid data."""
    cfg = default_config()
    try:
        with open(path, "r") as handle:
            raw = handle.read()
        data = json.loads(raw)
        if isinstance(data, dict):
            for key in cfg:
                if key in data and data[key] is not None:
                    cfg[key] = data[key]
    except (OSError, ValueError):
        return cfg

    try:
        brt = float(cfg["brightness"])
        cfg["brightness"] = max(0.1, min(1.0, brt))
    except (TypeError, ValueError):
        cfg["brightness"] = 0.95

    try:
        rot = int(cfg["rotation"]) % 360
        cfg["rotation"] = rot if rot in (0, 90, 180, 270) else 0
    except (TypeError, ValueError):
        cfg["rotation"] = 0

    cfg["ssid"] = str(cfg.get("ssid") or "")
    cfg["password"] = str(cfg.get("password") or "")
    cfg["backend_url"] = normalize_backend_url(cfg.get("backend_url") or "")
    cfg["device_name"] = str(cfg.get("device_name") or "YTM Matrix")
    cfg["force_setup"] = bool(cfg.get("force_setup", False))
    return cfg


def save_config(cfg, path=DEFAULT_CONFIG_PATH):
    """Persist configuration JSON atomically where filesystem supports rename."""
    merged = default_config()
    if isinstance(cfg, dict):
        for key in merged:
            if key in cfg and cfg[key] is not None:
                merged[key] = cfg[key]
    payload = json.dumps(merged)
    tmp_path = path + ".tmp"
    try:
        with open(tmp_path, "w") as handle:
            handle.write(payload)
        try:
            os.rename(tmp_path, path)
            return
        except OSError:
            try:
                os.remove(path)
                os.rename(tmp_path, path)
                return
            except OSError:
                pass
    except OSError:
        pass

    with open(path, "w") as handle:
        handle.write(payload)


def get_device_id():
    """Return deterministic device ID derived from RP2350 unique board ID."""
    try:
        import machine

        uid = machine.unique_id()
        hex_str = "".join("%02x" % b for b in uid)
        return "i75w-" + hex_str[-8:]
    except Exception:
        return "i75w-00000000"


def get_ap_ssid(device_id=None):
    """Return Soft-AP SSID `YTM-Matrix-XXXX`."""
    did = device_id or get_device_id()
    suffix = did.replace("-", "")[-4:].upper()
    return "YTM-Matrix-" + suffix


def urldecode(text):
    """Decode `application/x-www-form-urlencoded` string without CPython urllib."""
    if not text:
        return ""
    s = text.replace("+", " ")
    out = bytearray()
    i = 0
    n = len(s)
    while i < n:
        ch = s[i]
        if ch == "%" and i + 2 < n:
            hex_part = s[i + 1 : i + 3]
            try:
                out.append(int(hex_part, 16))
                i += 3
                continue
            except ValueError:
                pass
        out.extend(ch.encode("utf-8"))
        i += 1
    try:
        return out.decode("utf-8")
    except UnicodeError:
        return "".join(chr(b) for b in out)


def parse_form_urlencoded(body):
    """Parse HTTP POST `application/x-www-form-urlencoded` body into a dict."""
    if isinstance(body, (bytes, bytearray)):
        try:
            text = body.decode("utf-8")
        except UnicodeError:
            text = "".join(chr(b) for b in body)
    else:
        text = str(body or "")

    result = {}
    if not text:
        return result
    for pair in text.split("&"):
        if not pair:
            continue
        if "=" in pair:
            k, v = pair.split("=", 1)
            result[urldecode(k)] = urldecode(v)
        else:
            result[urldecode(pair)] = ""
    return result


def _html_escape(value):
    s = str(value or "")
    s = s.replace("&", "&amp;")
    s = s.replace("<", "&lt;")
    s = s.replace(">", "&gt;")
    s = s.replace('"', "&quot;")
    return s


def render_setup_html(ap_ssid, config, networks=None, message=""):
    """Render Option A ('Matrix Studio') captive setup HTML page (~3.5-4.5 KB)."""
    ssid_raw = str(config.get("ssid") or "")
    ssid_val = _html_escape(ssid_raw)
    backend_val = _html_escape(config.get("backend_url") or "")
    name_val = _html_escape(config.get("device_name") or "YTM Matrix")
    try:
        rot_val = int(config.get("rotation") or 0) % 360
    except (TypeError, ValueError):
        rot_val = 0
    if rot_val not in (0, 90, 180, 270):
        rot_val = 0

    chips_html = ""
    if networks:
        chips = []
        for net in networks:
            if isinstance(net, (tuple, list)):
                net_ssid = str(net[0] or "")
                rssi = net[1] if len(net) > 1 else None
            else:
                net_ssid = str(net or "")
                rssi = None
            if not net_ssid:
                continue
            esc_ssid = _html_escape(net_ssid)
            cls = "ch on" if net_ssid == ssid_raw else "ch"
            label = esc_ssid
            if rssi is not None:
                label += " <span>" + _html_escape(str(rssi)) + "</span>"
            chips.append(
                '<button type="button" class="' + cls + '" data-s="' + esc_ssid
                + '" onclick="pickNet(this)">' + label + "</button>"
            )
        if chips:
            chips_html = '<div class="lbl">Nearby Wi-Fi</div><div class="chips">' + "".join(chips) + "</div>"

    rot_pills = []
    for deg in (0, 90, 180, 270):
        cls = "rp on" if deg == rot_val else "rp"
        rot_pills.append(
            '<button type="button" class="' + cls + '" data-r="' + str(deg)
            + '" onclick="pickRot(this)">' + str(deg) + "&deg;</button>"
        )

    msg_html = '<div class="msg">' + _html_escape(message) + "</div>" if message else ""

    return (
        "<!DOCTYPE html><html><head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width,initial-scale=1'>"
        "<title>YTM Matrix Setup</title><style>"
        "*{box-sizing:border-box}body{margin:0;padding:16px;background:#090b10;color:#eef2ff;"
        "font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif}"
        ".card{max-width:420px;margin:0 auto;background:#0e1118;border:1px solid #1e2436;"
        "border-radius:14px;padding:18px;box-shadow:0 10px 30px rgba(0,0,0,.45)}"
        ".hdr{display:flex;align-items:center;gap:12px;margin-bottom:14px}"
        ".eq{display:flex;align-items:flex-end;gap:2px;height:28px;padding:5px 6px;"
        "border-radius:8px;background:linear-gradient(135deg,#ff304f,#ff7a2f)}"
        ".eq i{display:block;width:3px;border-radius:2px;background:#fff;animation:b .9s ease-in-out infinite}"
        ".eq i:nth-child(2){animation-delay:.18s}.eq i:nth-child(3){animation-delay:.36s}"
        ".eq i:nth-child(4){animation-delay:.12s}"
        "@keyframes b{0%,100%{height:5px}50%{height:16px}}"
        "h1{margin:0;font-size:17px;letter-spacing:.2px}.ap{font-size:12px;color:#8e99b8;margin-top:2px}"
        ".lbl,label{display:block;font-size:12px;color:#a8b3cf;margin:11px 0 5px;font-weight:600}"
        "input{width:100%;padding:10px 11px;border-radius:9px;border:1px solid #262e45;"
        "background:#090b10;color:#fff;font-size:14px;outline:none}"
        "input:focus{border-color:#ff4b45}"
        ".pw{display:flex;gap:6px}.pw input{flex:1}"
        ".tog{padding:0 12px;border-radius:9px;border:1px solid #262e45;background:#151a27;"
        "color:#cbd5f5;font-size:12px;cursor:pointer}"
        ".chips,.rots{display:flex;flex-wrap:wrap;gap:6px}"
        ".ch,.rp{padding:6px 10px;border-radius:999px;border:1px solid #273049;"
        "background:#141926;color:#cbd5f5;font-size:12px;cursor:pointer}"
        ".ch.on,.rp.on{border-color:#ff4745;background:rgba(255,48,79,.16);color:#fff}"
        ".hint{font-size:11px;color:#74809e;margin-top:4px}"
        "details{margin-top:13px;border:1px solid #1d2334;border-radius:10px;padding:8px 11px;background:#0b0e14}"
        "summary{font-size:12px;color:#9aa6c4;cursor:pointer;font-weight:600}"
        ".rots{margin-top:4px}.rp{flex:1;text-align:center;border-radius:8px}"
        ".go{width:100%;margin-top:16px;padding:12px;border:0;border-radius:10px;"
        "background:linear-gradient(90deg,#ff304f,#ff6338);color:#fff;font-size:15px;font-weight:700;cursor:pointer}"
        ".msg{background:rgba(255,48,79,.14);border:1px solid #ff4745;color:#ffd5dc;"
        "padding:9px 11px;border-radius:9px;margin-bottom:10px;font-size:12px}"
        "</style></head><body><div class='card'>"
        "<div class='hdr'><div class='eq'><i></i><i></i><i></i><i></i></div>"
        "<div><h1>YTM Matrix Setup</h1><div class='ap'>AP: <b>" + _html_escape(ap_ssid) + "</b></div></div></div>"
        + msg_html
        + "<form method='POST' action='/save'>"
        + chips_html
        + "<label for='ssid'>Network Name (SSID)</label>"
        "<input id='ssid' name='ssid' type='text' required value='" + ssid_val + "' placeholder='Home Wi-Fi'>"
        "<label for='password'>Wi-Fi Password</label>"
        "<div class='pw'><input id='password' name='password' type='password' placeholder='Leave blank if open'>"
        "<button type='button' class='tog' onclick='togPw(this)'>Show</button></div>"
        "<label for='backend_url'>Visualizer Server URL</label>"
        "<input id='backend_url' name='backend_url' type='text' required value='" + backend_val + "' "
        "placeholder='http://192.168.1.163:8000'>"
        "<div class='hint'>e.g. http://192.168.1.163:8000</div>"
        "<details><summary>Display Options</summary>"
        "<label for='device_name'>Display Name</label>"
        "<input id='device_name' name='device_name' type='text' value='" + name_val + "'>"
        "<div class='lbl'>Panel Rotation</div>"
        "<input id='rotation' name='rotation' type='hidden' value='" + str(rot_val) + "'>"
        "<div class='rots'>" + "".join(rot_pills) + "</div>"
        "</details>"
        "<button type='submit' class='go'>Save &amp; Connect &rarr;</button>"
        "</form></div><script>"
        "function pickNet(b){document.getElementById('ssid').value=b.getAttribute('data-s');"
        "var c=document.querySelectorAll('.ch');for(var i=0;i<c.length;i++)c[i].classList.remove('on');"
        "b.classList.add('on');}"
        "function togPw(b){var p=document.getElementById('password');"
        "var s=p.type==='password';p.type=s?'text':'password';b.textContent=s?'Hide':'Show';}"
        "function pickRot(b){document.getElementById('rotation').value=b.getAttribute('data-r');"
        "var r=document.querySelectorAll('.rp');for(var i=0;i<r.length;i++)r[i].classList.remove('on');"
        "b.classList.add('on');}"
        "</script></body></html>"
    )


def handle_setup_post(form, cfg, ap_ssid, networks=None, config_path=DEFAULT_CONFIG_PATH):
    """Validate and persist `/save` form submission, returning `(ok, status, html, new_cfg)`."""
    ssid = (form.get("ssid") or "").strip()
    backend_url = normalize_backend_url(form.get("backend_url") or "")
    device_name = (form.get("device_name") or cfg.get("device_name") or "YTM Matrix").strip() or "YTM Matrix"
    try:
        rot = int(form.get("rotation") if form.get("rotation") not in (None, "") else cfg.get("rotation", 0)) % 360
    except (TypeError, ValueError):
        rot = 0
    if rot not in (0, 90, 180, 270):
        rot = 0

    draft_cfg = dict(cfg)
    draft_cfg["ssid"] = ssid
    draft_cfg["backend_url"] = backend_url
    draft_cfg["device_name"] = device_name
    draft_cfg["rotation"] = rot

    if not ssid or not backend_url:
        if not ssid and not backend_url:
            err = "Please enter both a Wi-Fi SSID and Visualizer Server URL."
        elif not ssid:
            err = "Please enter a Wi-Fi Network Name (SSID)."
        else:
            err = "Please enter the Visualizer Server URL (e.g. http://192.168.1.163:8000)."
        err_html = render_setup_html(ap_ssid, draft_cfg, networks=networks, message=err)
        return False, 400, err_html, None

    new_cfg = dict(draft_cfg)
    new_cfg["password"] = form.get("password") or ""
    new_cfg["force_setup"] = False
    save_config(new_cfg, config_path)

    ok_html = (
        "<!DOCTYPE html><html><body style='font-family:sans-serif;"
        "background:#090b10;color:#eef2ff;padding:24px;text-align:center'>"
        "<h2 style='color:#ff4b45'>Settings Saved</h2>"
        "<p>Connecting to <b>" + _html_escape(ssid) + "</b>...</p>"
        "</body></html>"
    )
    return True, 200, ok_html, new_cfg


def build_captive_dns_response(query_bytes, ip=AP_IP):
    """Build a minimal DNS A-record response pointing any queried host to `ip`."""
    if not query_bytes or len(query_bytes) < 12:
        return None
    tx_id = query_bytes[0:2]
    idx = 12
    n = len(query_bytes)
    while idx < n:
        length = query_bytes[idx]
        if length == 0:
            idx += 1
            break
        if (length & 0xC0) == 0xC0:
            idx += 2
            break
        idx += 1 + length
    q_end = idx + 4
    if q_end > n:
        return None

    question = query_bytes[12:q_end]
    octets = bytes(int(part) for part in ip.split("."))
    if len(octets) != 4:
        octets = b"\xc0\xa8\x04\x01"

    header = tx_id + b"\x81\x80\x00\x01\x00\x01\x00\x00\x00\x00"
    answer = b"\xc0\x0c\x00\x01\x00\x01\x00\x00\x00\x3c\x00\x04" + octets
    return header + question + answer


def _encode_dns_name(name):
    clean = name.strip().rstrip(".")
    out = bytearray()
    for part in clean.split("."):
        if not part:
            continue
        raw = part.encode("utf-8")
        out.append(len(raw))
        out.extend(raw)
    out.append(0)
    return bytes(out)


def _read_dns_name(packet, offset):
    """Read a DNS domain name with pointer-compression support."""
    labels = []
    n = len(packet)
    pos = offset
    next_offset = None
    jumps = 0

    while pos < n and jumps < 16:
        length = packet[pos]
        if length == 0:
            if next_offset is None:
                next_offset = pos + 1
            break
        if (length & 0xC0) == 0xC0:
            if pos + 1 >= n:
                return "", n
            ptr = ((length & 0x3F) << 8) | packet[pos + 1]
            if next_offset is None:
                next_offset = pos + 2
            pos = ptr
            jumps += 1
            continue
        pos += 1
        end = pos + length
        if end > n:
            return "", n
        try:
            labels.append(packet[pos:end].decode("utf-8"))
        except UnicodeError:
            labels.append("")
        pos = end

    if next_offset is None:
        next_offset = pos
    joined = ".".join(labels).lower()
    if joined:
        joined += "."
    return joined, next_offset


def build_mdns_ptr_query(service=MDNS_SERVICE):
    """Construct a standard DNS/mDNS PTR query packet for `_ytm-viz._tcp.local.`."""
    header = b"\x00\x00\x00\x00\x00\x01\x00\x00\x00\x00\x00\x00"
    qname = _encode_dns_name(service)
    # QTYPE=12 (PTR), QCLASS=1 (IN)
    return header + qname + b"\x00\x0c\x00\x01"


def parse_mdns_response(packet, service=MDNS_SERVICE):
    """Parse mDNS response RRs (PTR -> SRV -> A) into `http://<ip>:<port>` or None."""
    if not packet or len(packet) < 12:
        return None
    flags = (packet[2] << 8) | packet[3]
    if (flags & 0x8000) == 0:
        return None  # Query, not response

    qdcount = (packet[4] << 8) | packet[5]
    ancount = (packet[6] << 8) | packet[7]
    nscount = (packet[8] << 8) | packet[9]
    arcount = (packet[10] << 8) | packet[11]

    pos = 12
    n = len(packet)
    for _ in range(qdcount):
        _, pos = _read_dns_name(packet, pos)
        pos += 4
        if pos > n:
            return None

    svc_norm = service.strip().lower()
    if not svc_norm.endswith("."):
        svc_norm += "."

    ptrs = []
    srvs = {}
    a_records = {}

    total_rr = ancount + nscount + arcount
    for _ in range(total_rr):
        if pos >= n:
            break
        rr_name, pos = _read_dns_name(packet, pos)
        if pos + 10 > n:
            break
        rtype = (packet[pos] << 8) | packet[pos + 1]
        rdlength = (packet[pos + 8] << 8) | packet[pos + 9]
        pos += 10
        rdata_end = pos + rdlength
        if rdata_end > n:
            break

        if rtype == 12:  # PTR
            target, _ = _read_dns_name(packet, pos)
            if rr_name == svc_norm and target:
                ptrs.append(target)
        elif rtype == 33 and rdlength >= 6:  # SRV
            port = (packet[pos + 4] << 8) | packet[pos + 5]
            target, _ = _read_dns_name(packet, pos + 6)
            if rr_name:
                srvs[rr_name] = (port, target)
        elif rtype == 1 and rdlength == 4:  # A
            ip = "%d.%d.%d.%d" % (
                packet[pos],
                packet[pos + 1],
                packet[pos + 2],
                packet[pos + 3],
            )
            if rr_name and not ip.startswith("127."):
                a_records[rr_name] = ip

        pos = rdata_end

    # First resolve via explicit PTR -> SRV -> A
    for instance in ptrs:
        if instance in srvs:
            port, host = srvs[instance]
            ip = a_records.get(host)
            if ip and port > 0:
                return "http://" + ip + ":" + str(port)

    # Fallback: SRV matching service suffix + matching A record
    for srv_name, (port, host) in srvs.items():
        if srv_name.endswith(svc_norm) and host in a_records and port > 0:
            return "http://" + a_records[host] + ":" + str(port)

    return None


def discover_backend_mdns(service=MDNS_SERVICE, timeout_ms=3000):
    """Synchronously query `_ytm-viz._tcp.local.` over UDP multicast and return URL or None."""
    query = build_mdns_ptr_query(service)
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.settimeout(0.15)
        try:
            sock.bind(("", MDNS_PORT))
        except OSError:
            sock.bind(("", 0))
        try:
            mreq = bytes(int(p) for p in MDNS_ADDR.split(".")) + b"\x00\x00\x00\x00"
            sock.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, mreq)
        except OSError:
            pass

        sock.sendto(query, (MDNS_ADDR, MDNS_PORT))
        start = _ticks_ms()
        last_tx = start
        while _ticks_diff(_ticks_ms(), start) < timeout_ms:
            now = _ticks_ms()
            if _ticks_diff(now, last_tx) >= 900:
                try:
                    sock.sendto(query, (MDNS_ADDR, MDNS_PORT))
                except OSError:
                    pass
                last_tx = now
            try:
                pkt, _ = sock.recvfrom(1500)
                url = parse_mdns_response(pkt, service=service)
                if url:
                    return url
            except OSError:
                pass
    finally:
        sock.close()
    return None


async def async_discover_backend_mdns(service=MDNS_SERVICE, timeout_ms=3000):
    """Async mDNS discovery yielding between UDP polls so display updates stay smooth."""
    query = build_mdns_ptr_query(service)
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.setblocking(False)
        try:
            sock.bind(("", MDNS_PORT))
        except OSError:
            sock.bind(("", 0))
        try:
            mreq = bytes(int(p) for p in MDNS_ADDR.split(".")) + b"\x00\x00\x00\x00"
            sock.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, mreq)
        except OSError:
            pass

        try:
            sock.sendto(query, (MDNS_ADDR, MDNS_PORT))
        except OSError:
            pass

        start = _ticks_ms()
        last_tx = start
        while _ticks_diff(_ticks_ms(), start) < timeout_ms:
            now = _ticks_ms()
            if _ticks_diff(now, last_tx) >= 900:
                try:
                    sock.sendto(query, (MDNS_ADDR, MDNS_PORT))
                except OSError:
                    pass
                last_tx = now
            try:
                pkt, _ = sock.recvfrom(1500)
                url = parse_mdns_response(pkt, service=service)
                if url:
                    return url
            except OSError:
                pass
            await asyncio.sleep(0.05)
    finally:
        sock.close()
    return None


async def connect_wifi(ssid, password, max_retries=3, timeout_sec=12, on_status=None):
    """Connect to WLAN in STA mode with up to `max_retries` attempts. Returns IP or None."""
    if not ssid:
        return None
    import network

    try:
        ap = network.WLAN(network.AP_IF)
        if ap.active():
            ap.active(False)
    except Exception:
        pass

    sta = network.WLAN(network.STA_IF)
    try:
        if sta.active():
            if sta.isconnected():
                sta.disconnect()
            sta.active(False)
            await asyncio.sleep(0.2)
    except Exception:
        pass

    sta.active(True)
    # Disable CYW43439 aggressive Wi-Fi power-saving to avoid silent ETIMEDOUT drops
    try:
        pm_none = getattr(network.WLAN, "PM_NONE", 0xA11140)
        sta.config(pm=pm_none)
    except Exception:
        pass

    for attempt in range(1, max_retries + 1):
        if on_status is not None:
            on_status(attempt, max_retries)
        try:
            if sta.isconnected():
                sta.disconnect()
        except Exception:
            pass
        await asyncio.sleep(0.2)
        sta.connect(ssid, password or "")
        deadline_ms = int(timeout_sec * 1000)
        start = _ticks_ms()
        while _ticks_diff(_ticks_ms(), start) < deadline_ms:
            if sta.isconnected():
                ip = sta.ifconfig()[0]
                if ip and ip != "0.0.0.0":
                    await asyncio.sleep(0.25)
                    return ip
            if on_status is not None:
                on_status(attempt, max_retries)
            await asyncio.sleep(0.2)
    return None


def _scan_nearby_ssids():
    """Scan available Wi-Fi SSIDs before starting AP mode."""
    try:
        import network

        sta = network.WLAN(network.STA_IF)
        sta.active(True)
        raw = sta.scan()
        seen = []
        for entry in raw:
            ssid_bytes = entry[0]
            try:
                name = ssid_bytes.decode("utf-8").strip()
            except Exception:
                name = ""
            if name and name not in seen:
                seen.append(name)
        seen.sort()
        return seen[:20]
    except Exception:
        return []


async def run_captive_portal(display, config_path=DEFAULT_CONFIG_PATH, buttons=None):
    """Run Soft-AP `YTM-Matrix-XXXX` + captive DNS/HTTP portal on 192.168.4.1."""
    import network

    cfg = load_config(config_path)
    device_id = get_device_id()
    ap_ssid = get_ap_ssid(device_id)
    networks = _scan_nearby_ssids()

    sta = network.WLAN(network.STA_IF)
    try:
        if sta.isconnected():
            sta.disconnect()
    except Exception:
        pass
    try:
        sta.active(False)
    except Exception:
        pass
    await asyncio.sleep(0.25)
    gc.collect()

    ap = network.WLAN(network.AP_IF)
    ap.config(essid=ap_ssid, password="ytmsetup")
    ap.active(True)
    try:
        ap.ifconfig((AP_IP, "255.255.255.0", AP_IP, AP_IP))
    except Exception:
        pass

    done_event = asyncio.Event()
    saved_holder = [cfg]

    async def _display_loop():
        start = _ticks_ms()
        while not done_event.is_set():
            t_sec = _ticks_diff(_ticks_ms(), start) / 1000.0
            display.render_setup_screen(
                ap_ssid,
                ip_addr=AP_IP,
                t_sec=t_sec,
                brightness=min(0.85, float(cfg.get("brightness", 0.85))),
            )
            if buttons is not None:
                buttons.poll()
            await asyncio.sleep(0.05)

    async def _dns_loop():
        udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            udp.setblocking(False)
            udp.bind(("0.0.0.0", 53))
        except OSError:
            udp.close()
            return
        try:
            while not done_event.is_set():
                try:
                    pkt, addr = udp.recvfrom(512)
                    resp = build_captive_dns_response(pkt, ip=AP_IP)
                    if resp is not None:
                        udp.sendto(resp, addr)
                except OSError:
                    await asyncio.sleep(0.05)
        finally:
            udp.close()

    async def _handle_http(reader, writer):
        try:
            req_line = await asyncio.wait_for(reader.readline(), timeout=3.0)
            if not req_line:
                return
            parts = req_line.decode("utf-8").strip().split(" ")
            method = parts[0].upper() if len(parts) >= 1 else "GET"
            path = parts[1].split("?", 1)[0] if len(parts) >= 2 else "/"

            content_len = 0
            while True:
                hdr = await asyncio.wait_for(reader.readline(), timeout=2.0)
                if not hdr or hdr in (b"\r\n", b"\n"):
                    break
                line = hdr.decode("utf-8").strip()
                if ":" in line:
                    k, v = line.split(":", 1)
                    if k.strip().lower() == "content-length":
                        try:
                            content_len = int(v.strip())
                        except ValueError:
                            content_len = 0

            body = b""
            if content_len > 0:
                body = await asyncio.wait_for(reader.readexactly(min(content_len, 4096)), timeout=3.0)

            if method == "POST" and path == "/save":
                form = parse_form_urlencoded(body)
                ok, status_code, resp_html, new_cfg = handle_setup_post(
                    form, cfg, ap_ssid, networks=networks, config_path=config_path
                )
                status_line = "200 OK" if status_code == 200 else "400 Bad Request"
                resp = (
                    "HTTP/1.1 " + status_line + "\r\n"
                    "Content-Type: text/html; charset=utf-8\r\n"
                    "Connection: close\r\n\r\n" + resp_html
                )
                writer.write(resp.encode("utf-8"))
                await writer.drain()
                if ok and new_cfg is not None:
                    saved_holder[0] = new_cfg
                    done_event.set()
                return

            if path in ("/generate_204", "/hotspot-detect.html", "/connecttest.txt", "/ncsi.txt"):
                resp = (
                    "HTTP/1.1 302 Found\r\n"
                    "Location: http://" + AP_IP + "/\r\n"
                    "Content-Length: 0\r\n"
                    "Connection: close\r\n\r\n"
                )
                writer.write(resp.encode("utf-8"))
                await writer.drain()
                return

            html = render_setup_html(ap_ssid, cfg, networks=networks)
            resp = (
                "HTTP/1.1 200 OK\r\n"
                "Content-Type: text/html; charset=utf-8\r\n"
                "Connection: close\r\n\r\n" + html
            )
            writer.write(resp.encode("utf-8"))
            await writer.drain()
        except Exception:
            pass
        finally:
            try:
                writer.close()
                await writer.wait_closed()
            except Exception:
                pass

    server = await asyncio.start_server(_handle_http, "0.0.0.0", 80)
    disp_task = asyncio.create_task(_display_loop())
    dns_task = asyncio.create_task(_dns_loop())
    try:
        await done_event.wait()
        await asyncio.sleep(0.4)
    finally:
        done_event.set()
        server.close()
        try:
            await server.wait_closed()
        except Exception:
            pass
        disp_task.cancel()
        dns_task.cancel()
        for t in (disp_task, dns_task):
            try:
                await t
            except (Exception, asyncio.CancelledError):
                pass
        try:
            ap.active(False)
        except Exception:
            pass

    return saved_holder[0]
