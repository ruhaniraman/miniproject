"""Scores in one SQLite file, so they survive a restart."""
import sqlite3
from contextlib import closing
from pathlib import Path

DB = Path(__file__).parent / "leaderboard.db"


def _query(sql, values=()):
    with closing(sqlite3.connect(DB)) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS scores (player_name TEXT, scenario_id TEXT, total INTEGER)")
        return db.execute(sql, values).fetchall()


def save(player_name, scenario_id, total):
    _query("INSERT INTO scores VALUES (?, ?, ?)", (player_name, scenario_id, total))


def top(limit=10):
    """Each player's best score per scenario, highest first."""
    rows = _query("SELECT player_name, scenario_id, MAX(total) FROM scores "
                  "GROUP BY player_name, scenario_id ORDER BY 3 DESC LIMIT ?", (limit,))
    return [{"player_name": p, "scenario_id": s, "total": t} for p, s, t in rows]
