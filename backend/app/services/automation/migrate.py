"""Apply the automation schema using asyncpg's simple-query protocol."""

from __future__ import annotations

from pathlib import Path

import asyncpg


def migration_sql() -> str:
    path = Path(__file__).resolve().parents[3] / "migrations" / "0020_automation_studio.sql"
    return path.read_text(encoding="utf-8")


async def apply_automation_migration(pool: asyncpg.Pool) -> None:
    sql = migration_sql()
    async with pool.acquire() as connection:
        await connection.execute("SELECT 1")
        raw = getattr(connection, "_con", None) or getattr(connection, "_connection", None)
        if raw is not None and hasattr(raw, "execute"):
            await raw.execute(sql)
            return
        # Fallback: run statements that do not contain dollar-quoted bodies first,
        # then the trigger block as a single statement.
        for statement in _split_sql(sql):
            if statement.strip():
                await connection.execute(statement)


def _split_sql(script: str) -> list[str]:
    statements: list[str] = []
    current: list[str] = []
    in_dollar = False
    for line in script.splitlines():
        stripped = line.strip()
        if stripped in {"BEGIN;", "COMMIT;"}:
            continue
        if "$$" in line:
            in_dollar = not in_dollar if line.count("$$") % 2 else in_dollar
        current.append(line)
        if not in_dollar and stripped.endswith(";"):
            statements.append("\n".join(current))
            current = []
    if current:
        statements.append("\n".join(current))
    return statements
