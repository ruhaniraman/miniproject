"""Scores in one SQLite file, so they survive a restart."""
import sqlite3
from contextlib import closing
from pathlib import Path

DB = Path(__file__).parent / "leaderboard.db"


def _query(sql, values=()):
    with closing(sqlite3.connect(DB)) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS scores (player_name TEXT, scenario_id TEXT, total INTEGER, level TEXT)")
        if "level" not in [column[1] for column in db.execute("PRAGMA table_info(scores)")]:
            # made before levels existed, when everyone played what is now intermediate
            db.execute("ALTER TABLE scores ADD COLUMN level TEXT DEFAULT 'intermediate'")
        return db.execute(sql, values).fetchall()


def save(player_name, scenario_id, total, level):
    _query("INSERT INTO scores VALUES (?, ?, ?, ?)", (player_name, scenario_id, total, level))


def top(limit=10):
    """Each player's best score per scenario and level, highest first."""
    rows = _query("SELECT player_name, scenario_id, MAX(total), level FROM scores "
                  "GROUP BY player_name, scenario_id, level ORDER BY 3 DESC LIMIT ?", (limit,))
    return [{"player_name": p, "scenario_id": s, "total": t, "level": l} for p, s, t, l in rows]
