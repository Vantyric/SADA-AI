"""Atomic request accounting. Amounts are integer microdollars."""

import os
import sqlite3
from contextlib import closing
from datetime import UTC, datetime, timedelta

from ai.hybrid.config import Limits


class BudgetDenied(Exception):
    pass


class Ledger:
    def __init__(self, path, limits: Limits, clock=lambda: datetime.now(UTC)):
        self.path = path
        self.limits = limits
        self.clock = clock

    def _connect(self):
        self.path.parent.mkdir(mode=0o700, exist_ok=True, parents=True)
        if self.path.parent.is_symlink() or self.path.parent.stat().st_mode & 0o077:
            raise OSError("Unsafe usage directory")
        fd = os.open(self.path, os.O_CREAT | os.O_NOFOLLOW | os.O_RDWR, 0o600)
        os.close(fd)
        if self.path.stat().st_mode & 0o077:
            raise OSError("Unsafe usage file")
        con = sqlite3.connect(self.path, timeout=1)
        try:
            con.execute(
                """CREATE TABLE IF NOT EXISTS usage
                (id INTEGER PRIMARY KEY, day TEXT, session TEXT, provider TEXT, task TEXT,
                 reserved INTEGER, actual INTEGER, outcome TEXT, ms INTEGER)"""
            )
        except sqlite3.Error:
            con.close()
            raise
        return con

    @staticmethod
    def _totals(con, condition, value):
        return con.execute(
            f"""SELECT COUNT(*), COALESCE(SUM(MAX(reserved, COALESCE(actual, 0))), 0),
            COALESCE(SUM(COALESCE(actual, reserved)), 0) FROM usage WHERE {condition} = ?""",
            (value,),
        ).fetchone()

    def reserve(self, session, provider, task, cost):
        with closing(self._connect()) as con, con:
            con.execute("BEGIN IMMEDIATE")
            now = self.clock().date()
            con.execute("DELETE FROM usage WHERE day < ?", ((now - timedelta(days=30)).isoformat(),))
            daily = self._totals(con, "day", now.isoformat())
            chat = self._totals(con, "session", session)
            if (
                daily[0] >= self.limits.daily_calls
                or chat[0] >= self.limits.chat_calls
                or daily[1] + cost > self.limits.daily
                or chat[1] + cost > self.limits.chat
            ):
                raise BudgetDenied
            return con.execute(
                "INSERT INTO usage VALUES (NULL, ?, ?, ?, ?, ?, NULL, 'pending', NULL)",
                (now.isoformat(), session, provider, task, cost),
            ).lastrowid

    def complete(self, ticket, actual, outcome, ms):
        with closing(self._connect()) as con, con:
            con.execute(
                "UPDATE usage SET actual=?, outcome=?, ms=? WHERE id=?", (actual, outcome, ms, ticket)
            )

    def totals(self, session):
        zero = (0, 0, 0)
        if not self.path.exists():
            return {"day": zero, "session": zero}
        with closing(self._connect()) as con:
            return {
                "day": self._totals(con, "day", self.clock().date().isoformat()),
                "session": self._totals(con, "session", session) if session else zero,
            }

    def last(self, task=None):
        if not self.path.exists():
            return {}
        with closing(self._connect()) as con:
            return {
                provider: {"outcome": outcome, "task": task, "ms": ms}
                for provider, outcome, task, ms in con.execute(
                    """SELECT provider, outcome, task, ms FROM usage WHERE id IN
                       (SELECT MAX(id) FROM usage WHERE outcome <> 'pending' AND (? IS NULL OR task = ?)
                        GROUP BY provider)""",
                    (task, task),
                )
            }
