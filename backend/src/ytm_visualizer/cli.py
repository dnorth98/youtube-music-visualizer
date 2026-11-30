"""CLI entrypoints for running the backend/emulator server and scanning Nest speakers."""

from __future__ import annotations

import argparse
import sys

import uvicorn

from .cast_monitor import CastMonitor
from .config import default_config_path
from .models import SourceMode
from .server import create_app


def _cmd_serve(args: argparse.Namespace) -> int:
    source = SourceMode.MOCK if args.mock else None
    ytm_only = False if args.all_apps else None
    cfg_path = args.config or default_config_path()
    app = create_app(
        initial_source=source,
        youtube_music_only=ytm_only,
        enable_cast=True,
        config_path=cfg_path,
        advertise_mdns=not args.no_mdns,
        mdns_port=args.port,
        advertise_ip=args.advertise_ip,
    )
    uvicorn.run(app, host=args.host, port=args.port, log_level="info")
    return 0


def _cmd_scan(args: argparse.Namespace) -> int:
    print(f"Scanning network for Google Nest / Cast speakers ({args.timeout:.1f}s)...")
    speakers = CastMonitor.scan_once(timeout=args.timeout)
    if args.all_apps is False:
        # Still show all discovered speakers in scan, but highlight YouTube Music ones
        pass

    if not speakers:
        print("No Cast / Google Nest speakers discovered.")
        return 0

    headers = ("NAME", "MODEL", "GROUP", "STATE", "APP", "TRACK")
    rows: list[tuple[str, str, str, str, str, str]] = []
    for sp in speakers:
        if args.all_apps is False and sp.app_name and not sp.is_youtube_music:
            app_label = f"{sp.app_name} (other)"
        else:
            app_label = sp.app_name or "-"
        track_parts = [p for p in (sp.title, sp.artist) if p]
        track_label = " - ".join(track_parts) if track_parts else "-"
        rows.append(
            (
                sp.name,
                sp.model,
                "yes" if sp.is_group else "no",
                sp.player_state.value,
                app_label,
                track_label,
            )
        )

    widths = [len(h) for h in headers]
    for row in rows:
        for i, col in enumerate(row):
            widths[i] = max(widths[i], min(38, len(col)))

    def fmt_row(cols: tuple[str, ...]) -> str:
        return "  ".join(col[:38].ljust(widths[i]) for i, col in enumerate(cols))

    print(fmt_row(headers))
    print(fmt_row(tuple("-" * w for w in widths)))
    for row in rows:
        print(fmt_row(row))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ytm-visualizer",
        description="YouTube Music + Google Nest now-playing capture and 32x32 LED matrix emulator.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    serve_p = sub.add_parser("serve", help="Run the FastAPI backend and local 32x32 emulator UI")
    serve_p.add_argument("--host", default="127.0.0.1", help="Bind host (default: 127.0.0.1)")
    serve_p.add_argument("--port", type=int, default=8000, help="Bind port (default: 8000)")
    serve_p.add_argument(
        "--advertise-ip",
        default=None,
        help="Explicit LAN IPv4 address to advertise via mDNS (overrides auto-detection)",
    )
    serve_p.add_argument(
        "--mock",
        action="store_true",
        help="Start in offline Mock / Demo mode instead of live Google Nest Cast mode",
    )
    serve_p.add_argument(
        "--all-apps",
        action="store_true",
        help="Show any active Cast app rather than filtering to YouTube Music only",
    )
    serve_p.add_argument(
        "--config",
        default=None,
        help="Path to persistent config.json (default: ~/.config/ytm-visualizer/config.json or YTM_VIZ_CONFIG)",
    )
    serve_p.add_argument(
        "--no-mdns",
        action="store_true",
        help="Disable _ytm-viz._tcp.local. mDNS service advertisement",
    )
    serve_p.set_defaults(func=_cmd_serve)

    scan_p = sub.add_parser("scan", help="Scan LAN for Google Nest / Cast speakers and exit")
    scan_p.add_argument(
        "--timeout",
        type=float,
        default=8.0,
        help="Discovery duration in seconds (default: 8.0)",
    )
    scan_p.add_argument(
        "--all-apps",
        action="store_true",
        help="Display all Cast apps identically without flagging non-YouTube Music apps",
    )
    scan_p.set_defaults(func=_cmd_scan)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())