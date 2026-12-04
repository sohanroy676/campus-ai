"""The inbox log in SQLite: notices, proposals and decisions, each table append-only.

It sits beside the event log (default `var/inbox.db` next to `var/campus.db`) and never changes
simulation state. A proposal is decided at most once (a unique key on the decision).
"""

import sqlite3
from pathlib import Path
from types import TracebackType
from typing import Self

from smartcampus.inbox.model import Decision, Notice, Proposal

_TABLES = ("notices", "proposals", "decisions")

_SCHEMA = """
CREATE TABLE IF NOT EXISTS notices (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    at_min  INTEGER NOT NULL,
    kind    TEXT NOT NULL,
    payload TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS proposals (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    at_min  INTEGER NOT NULL,
    payload TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS decisions (
    proposal_id INTEGER PRIMARY KEY REFERENCES proposals(id),
    payload     TEXT NOT NULL
);
"""

_GUARDS = "".join(
    f"""
CREATE TRIGGER IF NOT EXISTS {table}_no_{op} BEFORE {op.upper()} ON {table}
BEGIN SELECT RAISE(ABORT, 'the inbox log is append-only'); END;"""
    for table in _TABLES
    for op in ("update", "delete")
)


class AlreadyDecidedError(Exception):
    """The proposal already has a decision."""


class UnknownProposalError(Exception):
    """No proposal with that id."""


def _is_inbox(path: Path) -> bool:
    if not path.is_file():
        return False
    if path.stat().st_size == 0:
        return True
    try:
        conn = sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)
        try:
            return (
                conn.execute(
                    "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'proposals'"
                ).fetchone()
                is not None
            )
        finally:
            conn.close()
    except sqlite3.DatabaseError:
        return False


class InboxStore:
    def __init__(self, path: str | Path = ":memory:") -> None:
        if str(path) != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(path)
        self._conn.execute("PRAGMA foreign_keys = ON")
        self._conn.executescript(_SCHEMA + _GUARDS)

    @classmethod
    def create_fresh(cls, path: str | Path) -> Self:
        """A new, empty inbox at `path`; an earlier inbox there is replaced, any other file is
        left alone and raises `ValueError`."""
        target = Path(path)
        if target.exists():
            if not _is_inbox(target):
                raise ValueError(f"{target} exists and is not an inbox; not replacing it")
            target.unlink()
        return cls(target)

    # notices
    def add_notice(self, notice: Notice) -> Notice:
        with self._conn:
            cur = self._conn.execute(
                "INSERT INTO notices (at_min, kind, payload) VALUES (?, ?, ?)",
                (notice.at_min, notice.kind, notice.model_dump_json(exclude={"id"})),
            )
        return notice.model_copy(update={"id": cur.lastrowid})

    def notices(self) -> list[Notice]:
        rows = self._conn.execute("SELECT id, payload FROM notices ORDER BY id").fetchall()
        return [
            Notice.model_validate_json(payload).model_copy(update={"id": row_id})
            for row_id, payload in rows
        ]

    # proposals and decisions
    def add_proposal(self, proposal: Proposal) -> Proposal:
        with self._conn:
            cur = self._conn.execute(
                "INSERT INTO proposals (at_min, payload) VALUES (?, ?)",
                (proposal.at_min, proposal.model_dump_json(exclude={"id"})),
            )
        return proposal.model_copy(update={"id": cur.lastrowid})

    def proposal(self, proposal_id: int) -> Proposal:
        row = self._conn.execute(
            "SELECT payload FROM proposals WHERE id = ?", (proposal_id,)
        ).fetchone()
        if row is None:
            raise UnknownProposalError(f"no proposal {proposal_id}")
        return Proposal.model_validate_json(row[0]).model_copy(update={"id": proposal_id})

    def proposal_ids(self) -> list[int]:
        return [r[0] for r in self._conn.execute("SELECT id FROM proposals ORDER BY id")]

    def decide(self, decision: Decision) -> Decision:
        self.proposal(decision.proposal_id)  # raises for an unknown id
        try:
            with self._conn:
                self._conn.execute(
                    "INSERT INTO decisions (proposal_id, payload) VALUES (?, ?)",
                    (decision.proposal_id, decision.model_dump_json()),
                )
        except sqlite3.IntegrityError as error:
            raise AlreadyDecidedError(
                f"proposal {decision.proposal_id} is already {self.decision(decision.proposal_id)}"
            ) from error
        return decision

    def decision(self, proposal_id: int) -> str | None:
        found = self.decision_record(proposal_id)
        return None if found is None else found.decision

    def decision_record(self, proposal_id: int) -> Decision | None:
        row = self._conn.execute(
            "SELECT payload FROM decisions WHERE proposal_id = ?", (proposal_id,)
        ).fetchone()
        return None if row is None else Decision.model_validate_json(row[0])

    def pending(self) -> list[Proposal]:
        """Proposals with no decision yet, oldest first."""
        rows = self._conn.execute(
            "SELECT p.id FROM proposals p LEFT JOIN decisions d ON d.proposal_id = p.id "
            "WHERE d.proposal_id IS NULL ORDER BY p.id"
        ).fetchall()
        return [self.proposal(r[0]) for r in rows]

    def close(self) -> None:
        self._conn.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        self.close()
