"""Optional Zeroconf mDNS advertisement for `_ytm-viz._tcp.local.`."""

from __future__ import annotations

import array
import logging
import os
import socket
import struct

logger = logging.getLogger(__name__)

MDNS_SERVICE_TYPE = "_ytm-viz._tcp.local."

_EXCLUDED_IFACE_PREFIXES = (
    "lo",
    "tun",
    "tap",
    "wg",
    "utun",
    "ipsec",
    "ppp",
    "sl",
    "sit",
    "gre",
    "ipip",
    "tailscale",
    "zt",
    "docker",
    "br-",
    "veth",
    "virbr",
    "vmnet",
)

_PREFERRED_IFACE_PREFIXES = (
    "eth",
    "en",
    "wlan",
    "wl",
)


def _is_valid_lan_ipv4(ip: str) -> bool:
    """Return True if ip is a non-loopback, non-unspecified, non-link-local IPv4 address."""
    if not ip:
        return False
    try:
        packed = socket.inet_aton(ip)
    except OSError:
        return False
    first = packed[0]
    second = packed[1]
    if first == 127 or first == 0:
        return False
    if first == 169 and second == 254:
        return False
    return True


def _is_excluded_iface(iface_name: str) -> bool:
    lower = iface_name.lower()
    return any(lower.startswith(prefix) for prefix in _EXCLUDED_IFACE_PREFIXES)


def _iface_priority(iface_name: str) -> int:
    lower = iface_name.lower()
    if _is_excluded_iface(lower):
        return 999
    for idx, prefix in enumerate(_PREFERRED_IFACE_PREFIXES):
        if lower.startswith(prefix):
            return idx
    return 50


def _list_linux_ipv4_interfaces() -> list[tuple[str, str]]:
    """Return `(iface_name, ipv4_str)` pairs on Linux using SIOCGIFCONF."""
    try:
        import fcntl
    except ImportError:
        return []

    results: list[tuple[str, str]] = []
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        max_possible = 128
        bytes_len = max_possible * 40
        names = array.array("B", b"\0" * bytes_len)
        outbytes = struct.unpack(
            "iL",
            fcntl.ioctl(
                sock.fileno(),
                0x8912,  # SIOCGIFCONF
                struct.pack("iL", bytes_len, names.buffer_info()[0]),
            ),
        )[0]
        namestr = names.tobytes()
        step = 40 if struct.calcsize("P") == 8 else 32
        for i in range(0, outbytes, step):
            name = namestr[i : i + 16].split(b"\0", 1)[0].decode("utf-8", errors="ignore")
            ip = socket.inet_ntoa(namestr[i + 20 : i + 24])
            if name and _is_valid_lan_ipv4(ip):
                results.append((name, ip))
    except OSError:
        pass
    finally:
        sock.close()
    return results


def _private_lan_rank(ip: str) -> int:
    """Rank standard home/office LAN subnets ahead of CGNAT/VPN ranges."""
    parts = [int(p) for p in ip.split(".")]
    if parts[0] == 192 and parts[1] == 168:
        return 0
    if parts[0] == 172 and 16 <= parts[1] <= 31:
        return 1
    if parts[0] == 10:
        return 2
    return 3


def _find_lan_ip_from_interfaces() -> str | None:
    """Pick the best non-VPN LAN IPv4 address from local interfaces."""
    candidates: list[tuple[int, int, str, str]] = []

    if os.name == "posix" and hasattr(os, "uname") and os.uname().sysname == "Linux":
        for iface_name, ip in _list_linux_ipv4_interfaces():
            if not _is_excluded_iface(iface_name):
                candidates.append(
                    (_iface_priority(iface_name), _private_lan_rank(ip), iface_name, ip)
                )
    else:
        try:
            infos = socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)
            seen: set[str] = set()
            for info in infos:
                ip = info[4][0]
                if ip not in seen and _is_valid_lan_ipv4(ip):
                    seen.add(ip)
                    candidates.append((10, _private_lan_rank(ip), "host", ip))
        except OSError:
            pass

    if not candidates:
        return None

    candidates.sort(key=lambda item: (item[0], item[1]))
    _, _, chosen_iface, chosen_ip = candidates[0]
    logger.debug("Selected LAN interface %s (%s) for mDNS", chosen_iface, chosen_ip)
    return chosen_ip


def _detect_lan_ip(host: str = "0.0.0.0", advertise_ip: str | None = None) -> str:
    """Resolve a non-loopback, non-VPN local IPv4 address for mDNS advertisement."""
    if advertise_ip:
        cleaned_adv = advertise_ip.strip()
        if _is_valid_lan_ipv4(cleaned_adv):
            return cleaned_adv
        logger.warning("Ignoring invalid --advertise-ip value: %r", advertise_ip)

    cleaned_host = (host or "").strip()
    if cleaned_host and cleaned_host not in {"0.0.0.0", "::", "127.0.0.1", "localhost"}:
        if _is_valid_lan_ipv4(cleaned_host):
            return cleaned_host

    iface_ip = _find_lan_ip_from_interfaces()
    if iface_ip:
        return iface_ip

    sock = None
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.settimeout(0.2)
        sock.connect(("192.0.2.1", 1))
        ip = sock.getsockname()[0]
        if _is_valid_lan_ipv4(ip):
            return ip
    except OSError:
        pass
    finally:
        if sock is not None:
            try:
                sock.close()
            except OSError:
                pass

    try:
        hostname_ip = socket.gethostbyname(socket.gethostname())
        if _is_valid_lan_ipv4(hostname_ip):
            return hostname_ip
    except OSError:
        pass

    return "127.0.0.1"


class BackendMDNSAdvertiser:
    """Advertises the FastAPI backend over mDNS as `_ytm-viz._tcp.local.`."""

    def __init__(
        self,
        port: int,
        host: str = "0.0.0.0",
        service_name: str | None = None,
        advertise_ip: str | None = None,
    ) -> None:
        self.port = int(port)
        self.host = host
        self.advertise_ip = advertise_ip
        self.service_name = service_name or f"ytm-visualizer-{self.port}"
        self._aiozc = None
        self._info = None

    async def start(self) -> None:
        if self._aiozc is not None:
            return
        try:
            from zeroconf import ServiceInfo
            from zeroconf.asyncio import AsyncZeroconf

            ip = _detect_lan_ip(self.host, advertise_ip=self.advertise_ip)
            host_label = socket.gethostname().split(".")[0] or "ytm-viz"
            info = ServiceInfo(
                type_=MDNS_SERVICE_TYPE,
                name=f"{self.service_name}.{MDNS_SERVICE_TYPE}",
                addresses=[socket.inet_aton(ip)],
                port=self.port,
                properties={"version": "0.1.0", "path": "/api/device/now-playing"},
                server=f"{host_label}.local.",
            )
            aiozc = AsyncZeroconf(interfaces=[ip])
            await aiozc.async_register_service(info, allow_name_change=True)
            self._aiozc = aiozc
            self._info = info
            logger.info("Advertising mDNS %s at %s:%d", MDNS_SERVICE_TYPE, ip, self.port)
        except Exception as exc:
            logger.warning("mDNS advertisement unavailable: %r", exc)
            await self.stop()

    async def stop(self) -> None:
        aiozc = self._aiozc
        info = self._info
        self._aiozc = None
        self._info = None
        if aiozc is None:
            return
        try:
            if info is not None:
                await aiozc.async_unregister_service(info)
        except Exception as exc:
            logger.warning("Failed to unregister mDNS service: %r", exc)
        finally:
            try:
                await aiozc.async_close()
            except Exception:
                pass
