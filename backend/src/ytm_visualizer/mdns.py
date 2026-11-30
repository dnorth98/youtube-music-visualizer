"""Optional Zeroconf mDNS advertisement for `_ytm-viz._tcp.local.`."""

from __future__ import annotations

import logging
import socket

logger = logging.getLogger(__name__)

MDNS_SERVICE_TYPE = "_ytm-viz._tcp.local."


def _detect_lan_ip(host: str) -> str:
    """Resolve a non-loopback local IPv4 address for mDNS advertisement."""
    cleaned = (host or "").strip()
    if cleaned and cleaned not in {"0.0.0.0", "::", "127.0.0.1", "localhost"}:
        try:
            socket.inet_aton(cleaned)
            return cleaned
        except OSError:
            pass

    sock = None
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.settimeout(0.2)
        sock.connect(("10.255.255.255", 1))
        ip = sock.getsockname()[0]
        if ip and not ip.startswith("127."):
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
        if hostname_ip and not hostname_ip.startswith("127."):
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
    ) -> None:
        self.port = int(port)
        self.host = host
        self.service_name = service_name or f"ytm-visualizer-{self.port}"
        self._zeroconf = None
        self._info = None

    def start(self) -> None:
        if self._zeroconf is not None:
            return
        try:
            from zeroconf import ServiceInfo, Zeroconf

            ip = _detect_lan_ip(self.host)
            host_label = socket.gethostname().split(".")[0] or "ytm-viz"
            info = ServiceInfo(
                type_=MDNS_SERVICE_TYPE,
                name=f"{self.service_name}.{MDNS_SERVICE_TYPE}",
                addresses=[socket.inet_aton(ip)],
                port=self.port,
                properties={"version": "0.1.0", "path": "/api/device/now-playing"},
                server=f"{host_label}.local.",
            )
            zconf = Zeroconf()
            zconf.register_service(info)
            self._zeroconf = zconf
            self._info = info
            logger.info("Advertising mDNS %s at %s:%d", MDNS_SERVICE_TYPE, ip, self.port)
        except Exception as exc:
            logger.warning("mDNS advertisement unavailable: %s", exc)
            self.stop()

    def stop(self) -> None:
        zconf = self._zeroconf
        info = self._info
        self._zeroconf = None
        self._info = None
        if zconf is None:
            return
        try:
            if info is not None:
                zconf.unregister_service(info)
        except Exception as exc:
            logger.warning("Failed to unregister mDNS service: %s", exc)
        finally:
            try:
                zconf.close()
            except Exception:
                pass
