from __future__ import annotations

import aiosqlite
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

DB_PATH = Path(__file__).resolve().parent / "votes.db"


@dataclass(frozen=True)
class ActivePoll:
    poll_id: int
    peer_id: int


@dataclass(frozen=True)
class OptionRow:
    option_id: int
    idx: int
    title: str


async def init_db() -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.executescript(
            """
            PRAGMA foreign_keys = ON;
            CREATE TABLE IF NOT EXISTS polls (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                peer_id INTEGER NOT NULL,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                is_open INTEGER NOT NULL DEFAULT 1
            );
            CREATE TABLE IF NOT EXISTS options (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                poll_id INTEGER NOT NULL REFERENCES polls(id) ON DELETE CASCADE,
                idx INTEGER NOT NULL,
                title TEXT NOT NULL,
                UNIQUE(poll_id, idx)
            );
            CREATE TABLE IF NOT EXISTS votes (
                poll_id INTEGER NOT NULL REFERENCES polls(id) ON DELETE CASCADE,
                user_id INTEGER NOT NULL,
                option_id INTEGER NOT NULL REFERENCES options(id) ON DELETE CASCADE,
                voted_at TEXT NOT NULL DEFAULT (datetime('now')),
                PRIMARY KEY (poll_id, user_id)
            );
            CREATE INDEX IF NOT EXISTS idx_polls_peer_open
                ON polls(peer_id, is_open);
            """
        )
        await db.commit()


async def close_open_polls_for_peer(peer_id: int) -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "UPDATE polls SET is_open = 0 WHERE peer_id = ? AND is_open = 1",
            (peer_id,),
        )
        await db.commit()


async def create_poll(peer_id: int, option_titles: list[str]) -> int:
    items = [(i, t) for i, t in enumerate(option_titles, start=1)]
    return await create_poll_with_numbers(peer_id, items)


async def create_poll_with_numbers(
    peer_id: int, numbered_titles: list[tuple[int, str]]
) -> int:
    async with aiosqlite.connect(DB_PATH) as db:
        await close_open_polls_for_peer(peer_id)
        cur = await db.execute(
            "INSERT INTO polls (peer_id, is_open) VALUES (?, 1)",
            (peer_id,),
        )
        poll_id = cur.lastrowid
        for idx, title in numbered_titles:
            await db.execute(
                "INSERT INTO options (poll_id, idx, title) VALUES (?, ?, ?)",
                (poll_id, idx, title),
            )
        await db.commit()
        return int(poll_id)


async def get_active_poll(peer_id: int) -> ActivePoll | None:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute(
            "SELECT id FROM polls WHERE peer_id = ? AND is_open = 1 ORDER BY id DESC LIMIT 1",
            (peer_id,),
        )
        row = await cur.fetchone()
        if row is None:
            return None
        return ActivePoll(poll_id=int(row["id"]), peer_id=peer_id)


async def get_latest_active_poll() -> ActivePoll | None:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute(
            "SELECT id, peer_id FROM polls WHERE is_open = 1 ORDER BY id DESC LIMIT 1"
        )
        row = await cur.fetchone()
        if row is None:
            return None
        return ActivePoll(poll_id=int(row["id"]), peer_id=int(row["peer_id"]))


async def list_options(poll_id: int) -> list[OptionRow]:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute(
            "SELECT id, idx, title FROM options WHERE poll_id = ? ORDER BY idx",
            (poll_id,),
        )
        rows = await cur.fetchall()
        return [
            OptionRow(option_id=int(r["id"]), idx=int(r["idx"]), title=str(r["title"]))
            for r in rows
        ]


VoteOutcome = Literal["ok", "invalid", "already"]


@dataclass(frozen=True)
class CastVoteResult:
    outcome: VoteOutcome
    title: str | None = None


async def cast_vote(
    poll_id: int, user_id: int, option_idx: int
) -> CastVoteResult:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute(
            """
            SELECT o.title AS title
            FROM votes v
            JOIN options o ON o.id = v.option_id AND o.poll_id = v.poll_id
            WHERE v.poll_id = ? AND v.user_id = ?
            """,
            (poll_id, user_id),
        )
        row = await cur.fetchone()
        if row is not None:
            return CastVoteResult("already", str(row["title"]))

        cur = await db.execute(
            "SELECT id, title FROM options WHERE poll_id = ? AND idx = ?",
            (poll_id, option_idx),
        )
        row = await cur.fetchone()
        if row is None:
            return CastVoteResult("invalid")
        option_id = int(row["id"])
        title = str(row["title"])
        await db.execute(
            "INSERT INTO votes (poll_id, user_id, option_id) VALUES (?, ?, ?)",
            (poll_id, user_id, option_id),
        )
        await db.commit()
        return CastVoteResult("ok", title)


async def get_results(
    poll_id: int,
) -> tuple[list[tuple[int, str, int]], int]:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute(
            """
            SELECT o.idx AS idx, o.title AS title, COUNT(v.user_id) AS cnt
            FROM options o
            LEFT JOIN votes v ON v.option_id = o.id AND v.poll_id = o.poll_id
            WHERE o.poll_id = ?
            GROUP BY o.id
            ORDER BY COUNT(v.user_id) DESC, CAST(o.idx AS INTEGER) ASC
            """,
            (poll_id,),
        )
        rows = await cur.fetchall()
        triples = [(int(r["idx"]), str(r["title"]), int(r["cnt"])) for r in rows]
        total = sum(c for _, _, c in triples)
        return triples, total


async def clear_votes_for_poll(poll_id: int) -> int:
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("DELETE FROM votes WHERE poll_id = ?", (poll_id,))
        await db.commit()
        return cur.rowcount if cur.rowcount is not None else 0


async def close_poll(poll_id: int, peer_id: int) -> bool:
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute(
            """
            UPDATE polls SET is_open = 0
            WHERE id = ? AND peer_id = ? AND is_open = 1
            """,
            (poll_id, peer_id),
        )
        await db.commit()
        return cur.rowcount > 0
