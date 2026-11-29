"""Preflight. Prints a verdict and exits non-zero if anything is fatal."""
from __future__ import annotations

import asyncio
import importlib.util
import shutil
import socket
import sys
from pathlib import Path

import httpx
from rich.console import Console
from rich.table import Table

from factory.config import Config
from factory.db import Store

console = Console()
FATAL = False


def report(name: str, ok: bool, detail: str, fatal: bool = False) -> None:
    global FATAL
    if fatal and not ok:
        FATAL = True
    mark = "[green]PASS[/]" if ok else ("[red]FAIL[/]" if fatal else "[yellow]WARN[/]")
    console.print(f"{mark}  {name:<26} {detail}")


def check_python() -> None:
    v = sys.version_info
    report("python version", v >= (3, 11), f"{v.major}.{v.minor}.{v.micro}", fatal=True)


def check_imports() -> None:
    for mod, fatal in (("camoufox", True), ("playwright", True), ("httpx", True), ("dotenv", True)):
        ok = importlib.util.find_spec(mod) is not None
        report(f"module {mod}", ok, "installed" if ok else "missing", fatal=fatal)


def check_browsers() -> None:
    cache = Path.home() / "AppData" / "Local" / "camoufox"
    report(
        "camoufox browser",
        cache.exists(),
        str(cache) if cache.exists() else "run: python -m camoufox fetch",
    )


def check_dirs(cfg: Config) -> None:
    for p in (cfg.db_path.parent, cfg.log_file.parent):
        try:
            p.mkdir(parents=True, exist_ok=True)
            probe = p / ".writable"
            probe.write_text("x")
            probe.unlink()
            report(f"writable {p.name}/", True, str(p))
        except OSError as exc:
            report(f"writable {p.name}/", False, str(exc), fatal=True)


def check_disk() -> None:
    free = shutil.disk_usage(Path.cwd()).free / 1e9
    report("free disk", free > 2, f"{free:.1f} GB", fatal=free < 2)


def check_sources() -> None:
    try:
        from factory.harvest import SOURCES
    except ImportError:
        report("proxy sources loaded", False, "harvest module not built yet")
        return
    report("proxy sources loaded", bool(SOURCES), f"{len(SOURCES)} source(s)", fatal=not SOURCES)


async def check_net() -> None:
    for host in ("accounts.google.com", "api.nopecha.com"):
        try:
            socket.create_connection((host, 443), timeout=6).close()
            report(f"reach {host}", True, "ok")
        except OSError as exc:
            report(f"reach {host}", False, str(exc), fatal=host.startswith("accounts"))


async def check_captcha(cfg: Config) -> None:
    if "nopecha" not in cfg.captcha_chain:
        return
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            r = await client.get(
                "https://api.nopecha.com/status", params={"key": cfg.nopecha_key or ""}
            )
        report("nopecha free quota", True, f"HTTP {r.status_code}")
    except httpx.HTTPError as exc:
        report("nopecha free quota", False, str(exc))


async def check_pool(cfg: Config) -> None:
    store = Store(cfg.db_path)
    store.init()
    total = await store.scalar("SELECT COUNT(*) FROM proxies WHERE retired=0") or 0
    trusted = await store.scalar(
        "SELECT COUNT(*) FROM proxies WHERE retired=0 AND google_ok=1"
    ) or 0
    report(
        "proxy pool",
        trusted > 0,
        f"{total} known, {trusted} trusted",
        fatal=total > 0 and trusted == 0,
    )


async def run_doctor(cfg: Config) -> int:
    console.rule("[bold]gmail-factory doctor")
    check_python()
    check_imports()
    check_browsers()
    check_dirs(cfg)
    check_disk()
    check_sources()
    await check_net()
    await check_captcha(cfg)
    await check_pool(cfg)

    table = Table(title="active configuration")
    table.add_column("key")
    table.add_column("value")
    for key in ("engine", "skip_mode", "captcha_chain", "pool_low", "pool_high", "max_concurrency"):
        table.add_row(key, str(getattr(cfg, key)))
    console.print(table)

    console.rule()
    if FATAL:
        console.print("[red]blocking issues found[/] — fix the FAIL lines above")
        return 1
    console.print("[green]environment looks usable[/] — run: run.bat harvest")
    return 0
