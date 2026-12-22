from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

import uvicorn

from persona_forge.api.app import create_app
from persona_forge.config import AppConfig
from persona_forge.manager import LaunchBlockedError, ProfileManager
from persona_forge.models import ProfileCreateRequest, ProxyConfigInput, SeedGenerateRequest


def _print_json(data: object) -> None:
    print(json.dumps(data, indent=2, ensure_ascii=False))


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="persona-forge",
        description="Consistency-first open-source fingerprint browser orchestration platform",
    )
    parser.add_argument("--data-dir", default=None, help="Directory for SQLite DB, keys, logs, and profiles")
    sub = parser.add_subparsers(dest="command", required=True)

    # serve
    p_serve = sub.add_parser("serve", help="Start Web UI & REST API server")
    p_serve.add_argument("--host", default="127.0.0.1", help="Bind host (default: 127.0.0.1)")
    p_serve.add_argument("--port", type=int, default=8787, help="Bind port (default: 8787)")
    p_serve.add_argument("--token", default=None, help="API token (mandatory when binding non-loopback)")
    p_serve.add_argument("--data-dir", dest="serve_data_dir", default=None, help="Data directory override")
    p_serve.add_argument("--max-concurrent", type=int, default=None, help="Max concurrent running browser profiles (default: 3)")

    # engines
    p_eng = sub.add_parser("engines", help="List or install pluggable browser engine adapters")
    esub = p_eng.add_subparsers(dest="engines_cmd")
    esub.add_parser("list", help="List engine adapter statuses")
    p_einst = esub.add_parser("install", help="Download/install an engine binary for this architecture")
    p_einst.add_argument("engine_name", choices=["camoucat", "clearcote"])

    # profile
    p_prof = sub.add_parser("profile", help="Manage browser profiles")
    psub = p_prof.add_subparsers(dest="profile_cmd", required=True)

    p_create = psub.add_parser("create", help="Create a profile with deterministic seed identity")
    p_create.add_argument("--name", required=True)
    p_create.add_argument("--seed", default=None)
    p_create.add_argument("--os", choices=["windows", "macos", "linux"], default=None)
    p_create.add_argument("--engine", choices=["camoucat", "clearcote"], default="camoucat")
    p_create.add_argument("--timezone", default=None)
    p_create.add_argument("--locale", default=None)
    p_create.add_argument("--proxy-scheme", choices=["http", "https", "socks5", "socks5h"], default="http")
    p_create.add_argument("--proxy-host", default="")
    p_create.add_argument("--proxy-port", type=int, default=0)
    p_create.add_argument("--proxy-user", default=None)
    p_create.add_argument("--proxy-pass", default=None)

    psub.add_parser("list", help="List profiles")

    p_get = psub.add_parser("get", help="Get profile details")
    p_get.add_argument("profile_id")

    p_del = psub.add_parser("delete", help="Delete profile")
    p_del.add_argument("profile_id")

    p_gen = psub.add_parser("generate", help="Preview deterministic identity for a seed")
    p_gen.add_argument("--seed", default=None)
    p_gen.add_argument("--os", choices=["windows", "macos", "linux"], default=None)
    p_gen.add_argument("--engine", choices=["camoucat", "clearcote"], default="camoucat")
    p_gen.add_argument("--timezone", default=None)
    p_gen.add_argument("--locale", default=None)

    p_val = psub.add_parser("validate", help="Run consistency validation rules on a profile")
    p_val.add_argument("profile_id")

    p_probe = psub.add_parser("probe", help="Probe exit IP and GeoIP suggestions through profile proxy")
    p_probe.add_argument("profile_id")

    p_launch = psub.add_parser("launch", help="Validate & launch profile (stays open until Ctrl-C)")
    p_launch.add_argument("profile_id")
    p_launch.add_argument("--headless", action="store_true", default=False)
    p_launch.add_argument("--mode", choices=["local", "server"], default="local")
    p_launch.add_argument("--url", default=None)

    p_audit = psub.add_parser("audit", help="Run built-in local fingerprint & Worker/iframe audit")
    p_audit.add_argument("profile_id")
    p_audit.add_argument("--compare-restart", action="store_true", default=False)

    p_cexp = psub.add_parser("cookies-export", help="Export profile cookies as JSON or Netscape format")
    p_cexp.add_argument("profile_id")
    p_cexp.add_argument("--format", choices=["json", "netscape"], default="json")
    p_cexp.add_argument("--out", default=None, help="Output file path (prints to stdout if omitted)")

    p_cimp = psub.add_parser("cookies-import", help="Import cookies into a profile from JSON or Netscape file")
    p_cimp.add_argument("profile_id")
    p_cimp.add_argument("--format", choices=["json", "netscape"], default="json")
    p_cimp.add_argument("--file", required=True, help="Path to cookie file")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.command == "serve":
        cfg = AppConfig.from_env(
            data_dir=args.serve_data_dir or args.data_dir,
            host=args.host,
            port=args.port,
            api_token=args.token,
            max_concurrent_profiles=args.max_concurrent,
        )
        try:
            cfg.validate_network_security()
        except ValueError as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 2
        app = create_app(cfg)
        uvicorn.run(app, host=cfg.host, port=cfg.port, log_level="info")
        return 0

    cfg = AppConfig.from_env(data_dir=args.data_dir)
    manager = ProfileManager(config=cfg)

    if args.command == "engines":
        if args.engines_cmd == "install":
            adapter = manager.registry.get(args.engine_name)
            st = adapter.install()
            _print_json(st.to_dict())
            return 0 if st.available else 1
        _print_json([e.to_dict() for e in manager.registry.list_statuses()])
        return 0

    if args.command == "profile":
        pcmd = args.profile_cmd
        if pcmd == "create":
            proxy = None
            if args.proxy_host:
                proxy = ProxyConfigInput(
                    enabled=True,
                    scheme=args.proxy_scheme,
                    host=args.proxy_host,
                    port=args.proxy_port,
                    username=args.proxy_user,
                    password=args.proxy_pass,
                )
            rec = manager.create_profile(
                ProfileCreateRequest(
                    name=args.name,
                    seed=args.seed,
                    os=args.os,
                    engine=args.engine,
                    timezone=args.timezone,
                    locale=args.locale,
                    proxy=proxy,
                )
            )
            _print_json(rec.model_dump(mode="json"))
            return 0
        if pcmd == "list":
            _print_json([p.model_dump(mode="json") for p in manager.list_profiles()])
            return 0
        if pcmd == "get":
            rec = manager.get_profile(args.profile_id)
            if rec is None:
                print(f"Profile '{args.profile_id}' not found", file=sys.stderr)
                return 1
            _print_json(rec.model_dump(mode="json"))
            return 0
        if pcmd == "delete":
            ok = asyncio.run(manager.delete_profile(args.profile_id))
            if not ok:
                print(f"Profile '{args.profile_id}' not found", file=sys.stderr)
                return 1
            _print_json({"deleted": True, "profile_id": args.profile_id})
            return 0
        if pcmd == "generate":
            identity_dict, report = manager.preview_seed(
                SeedGenerateRequest(
                    seed=args.seed,
                    os=args.os,
                    engine=args.engine,
                    timezone=args.timezone,
                    locale=args.locale,
                )
            )
            _print_json({"identity": identity_dict, "validation": report.model_dump(mode="json")})
            return 0
        if pcmd == "validate":
            report = manager.validate_profile(args.profile_id)
            _print_json(report.model_dump(mode="json"))
            return 0 if report.can_launch else 3
        if pcmd == "probe":
            res = asyncio.run(manager.probe_proxy(args.profile_id))
            _print_json(res.model_dump(mode="json"))
            return 0 if res.ok else 1
        if pcmd == "audit":
            try:
                report = asyncio.run(
                    manager.run_audit(args.profile_id, compare_restart=args.compare_restart)
                )
            except LaunchBlockedError as exc:
                _print_json(exc.report.model_dump(mode="json"))
                return 3
            _print_json(report)
            return 0
        if pcmd == "cookies-export":
            res = asyncio.run(manager.export_cookies(args.profile_id, fmt=args.format))
            if args.out:
                out_p = Path(args.out)
                if args.format == "netscape":
                    out_p.write_text(str(res["data"]), encoding="utf-8")
                else:
                    out_p.write_text(json.dumps(res["data"], indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
                _print_json({"exported": res["count"], "format": args.format, "path": str(out_p)})
            else:
                if args.format == "netscape":
                    print(res["data"], end="")
                else:
                    _print_json(res["data"])
            return 0
        if pcmd == "cookies-import":
            raw_text = Path(args.file).read_text(encoding="utf-8")
            res = asyncio.run(manager.import_cookies(args.profile_id, fmt=args.format, data=raw_text))
            _print_json(res)
            return 0
        if pcmd == "launch":
            async def _run() -> int:
                try:
                    rec = await manager.launch_profile(
                        args.profile_id,
                        headless=args.headless,
                        mode=args.mode,
                        start_url=args.url,
                    )
                    _print_json(rec.model_dump(mode="json"))
                    print("Press Ctrl-C to stop browser session...", file=sys.stderr)
                    while True:
                        await asyncio.sleep(1)
                except LaunchBlockedError as exc:
                    _print_json(exc.report.model_dump(mode="json"))
                    return 3
                except KeyboardInterrupt:
                    await manager.stop_profile(args.profile_id)
                    return 0
            return asyncio.run(_run())

    return 0
