"""Command line entry point."""
from __future__ import annotations

import argparse
import asyncio
import sys

from .config import ConfigError, load_config
from .db import Store
from .util.log import get_logger, setup_logging


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="factory", description="Gmail factory, zero budget build")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("doctor", help="check environment, deps and proxy yield")
    sub.add_parser("harvest", help="pull proxy lists from all sources")

    e = sub.add_parser("enqueue", help="queue signup jobs")
    e.add_argument("-n", "--count", type=int, default=1)

    sub.add_parser("run", help="start the adaptive worker")
    sub.add_parser("report", help="print run statistics")
    sub.add_parser("reap", help="requeue stale running jobs")
    return p


async def _init(cfg):
    store = Store(cfg.db_path)
    store.init()
    return store


async def cmd_enqueue(cfg, count: int) -> int:
    from .identity import generate

    store = await _init(cfg)
    rows = [generate() for _ in range(count)]
    for r in rows:
        await store.execute(
            """INSERT INTO jobs (engine, email, password, first_name, last_name,
                                 birthday, gender, username)
               VALUES (?,?,?,?,?,?,?,?)""",
            (cfg.engine, r["email"], r["password"], r["first_name"],
             r["last_name"], r["birthday"], r["gender"], r["username"]),
        )
    print(f"queued {count} job(s)")
    return 0


async def cmd_reap(cfg) -> int:
    store = await _init(cfg)
    n = await store.query(
        """UPDATE jobs SET status='pending',
                  last_error='reaped: stale running job',
                  updated_at=datetime('now')
           WHERE status='running'
             AND updated_at < datetime('now','-45 minutes')
           RETURNING id"""
    )
    print(f"reaped {len(n)} stale job(s)")
    return 0


async def cmd_doctor(cfg) -> int:
    from scripts.doctor import run_doctor

    return await run_doctor(cfg)


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        cfg = load_config()
    except ConfigError as exc:
        print(f"config error: {exc}", file=sys.stderr)
        return 2

    setup_logging(cfg.log_level, cfg.log_file)

    handlers = {
        "doctor": cmd_doctor,
        "enqueue": lambda c: cmd_enqueue(c, args.count),
        "reap": cmd_reap,
    }
    handler = handlers.get(args.cmd)
    if handler is None:
        get_logger().error("command %s not implemented yet", args.cmd)
        return 3
    return asyncio.run(handler(cfg))


if __name__ == "__main__":
    raise SystemExit(main())
