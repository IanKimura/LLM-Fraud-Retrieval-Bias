"""Persistent Phase 3 on-demand API attempt ledger. Amounts are USD picodollars."""

from contextlib import closing
import json
from pathlib import Path
import sqlite3

CEILING = 4_000_000_000_000
CONTEXT = 131_072
COMPLETION_CAP = 2_048
RATES = {"openai/gpt-oss-20b": (75_000, 300_000),
         "openai/gpt-oss-120b": (150_000, 600_000)}


class SpendLimitExceeded(RuntimeError):
    """The request must not be sent."""


class Phase3Spend:
    """Use one database across experiments, retries, processes, and billing periods."""

    def __init__(self, path: Path):
        self.path = path
        with closing(sqlite3.connect(path)) as db, db:
            db.execute("""CREATE TABLE IF NOT EXISTS attempts (
                id TEXT PRIMARY KEY, model TEXT NOT NULL, input_bound INTEGER NOT NULL,
                reserved INTEGER NOT NULL, charge INTEGER, prompt_tokens INTEGER,
                completion_tokens INTEGER)""")

            db.execute("""CREATE TABLE IF NOT EXISTS group_slots (
                id TEXT PRIMARY KEY, group_id TEXT NOT NULL, claimed INTEGER NOT NULL DEFAULT 0,
                outcome TEXT)""")
            db.execute("CREATE INDEX IF NOT EXISTS slots_by_group ON group_slots(group_id)")
            db.execute("CREATE TABLE IF NOT EXISTS finished_groups (id TEXT PRIMARY KEY)")

    def hold_group(self, group_id, attempt_ids, model):
        ids = tuple(attempt_ids)
        if not ids or len(set(ids)) != len(ids):
            raise ValueError("Group must have distinct attempt IDs")
        input_rate, output_rate = RATES[model]
        amount = CONTEXT * input_rate + COMPLETION_CAP * output_rate
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("SELECT 1 FROM finished_groups WHERE id=?", (group_id,)).fetchone():
                return False
            held = {r[0] for r in db.execute("SELECT id FROM group_slots WHERE group_id=?", (group_id,))}
            if held:
                if held != set(ids):
                    raise ValueError("Checkpoint group differs from the frozen attempt IDs")
                return True
            total = db.execute("SELECT COALESCE(SUM(COALESCE(charge,reserved)),0) FROM attempts")
            if total.fetchone()[0] + amount * len(ids) > CEILING:
                raise SpendLimitExceeded("Insufficient budget for the complete target group")
            db.executemany("INSERT INTO attempts VALUES (?, ?, ?, ?, NULL, NULL, NULL)",
                           [(i, model, CONTEXT, amount) for i in ids])
            db.executemany("INSERT INTO group_slots (id,group_id) VALUES (?,?)",
                           [(i, group_id) for i in ids])
        return True

    def claim(self, attempt_id, model):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            changed = db.execute(
                "UPDATE group_slots SET claimed=1 WHERE id=? AND claimed=0 AND "
                "EXISTS (SELECT 1 FROM attempts WHERE id=? AND model=?)",
                (attempt_id, attempt_id, model),
            )
            if changed.rowcount != 1:
                raise SpendLimitExceeded("Attempt has no unused reservation. Inspect the checkpoint.")

    def record(self, attempt_id, outcome):
        with closing(sqlite3.connect(self.path)) as db, db:
            changed = db.execute("UPDATE group_slots SET outcome=? WHERE id=? AND claimed=1 AND outcome IS NULL",
                                 (json.dumps(outcome), attempt_id))
            if changed.rowcount != 1:
                raise ValueError("Attempt outcome already recorded or no attempt claimed")

    def outcome(self, attempt_id):
        with closing(sqlite3.connect(self.path)) as db:
            row = db.execute("SELECT outcome FROM group_slots WHERE id=?", (attempt_id,)).fetchone()
            return json.loads(row[0]) if row and row[0] else None

    def finish_group(self, group_id, completed_attempts):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            rows = db.execute("SELECT id, claimed, outcome FROM group_slots WHERE group_id=?", (group_id,)).fetchall()
            pairs = tuple(completed_attempts)
            outcomes = {i: result for i, _, result in rows}
            if {i for pair in pairs for i in pair} != set(outcomes):
                raise ValueError("Cannot close an incomplete target group")
            for first, retry in pairs:
                if not (outcomes.get(first) or outcomes.get(retry)):
                    raise ValueError("Cannot close an incomplete target group")
            if not rows or any(claimed and not result for _, claimed, result in rows):
                raise ValueError("Unresolved claimed attempt without a durable outcome")
            for attempt_id, claimed, _ in rows:
                if not claimed:
                    db.execute("DELETE FROM attempts WHERE id=?", (attempt_id,))
                    db.execute("DELETE FROM group_slots WHERE id=?", (attempt_id,))
            db.execute("INSERT INTO finished_groups VALUES (?)", (group_id,))

    def reserve(self, attempt_id, model, *, input_bound=CONTEXT):
        """Commit before transport. A duplicate ID cannot authorize a second send."""
        if not attempt_id or type(input_bound) is not int or not 0 < input_bound <= CONTEXT:
            raise ValueError("Expected an attempt ID and a positive verified input bound")
        input_rate, output_rate = RATES[model]
        amount = input_bound * input_rate + COMPLETION_CAP * output_rate
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            total = db.execute("SELECT COALESCE(SUM(COALESCE(charge, reserved)), 0) FROM attempts")
            if total.fetchone()[0] + amount > CEILING:
                raise SpendLimitExceeded("Phase 3 cumulative $4 ceiling reached")
            db.execute("INSERT INTO attempts VALUES (?, ?, ?, ?, NULL, NULL, NULL)",
                       (attempt_id, model, input_bound, amount))
        return amount

    def reconcile(self, attempt_id, *, prompt_tokens, completion_tokens, total_tokens):
        """Record complete successful usage at full on-demand prices, ignoring cache credits."""
        if any(type(value) is not int or value < 0
               for value in (prompt_tokens, completion_tokens, total_tokens)):
            raise ValueError("Complete nonnegative usage required")
        if prompt_tokens + completion_tokens != total_tokens:
            raise ValueError("Usage total does not reconcile")
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT model, input_bound, charge, prompt_tokens, completion_tokens "
                             "FROM attempts WHERE id = ?", (attempt_id,)).fetchone()
            if row is None:
                raise ValueError("Missing attempt reservation")
            model, input_bound, recorded, old_prompt, old_completion = row
            if prompt_tokens > input_bound or completion_tokens > COMPLETION_CAP:
                raise ValueError("Reported usage exceeds reservation. Stop the run.")
            if recorded is not None and (old_prompt, old_completion) != (prompt_tokens, completion_tokens):
                raise ValueError("Conflicting usage for an already reconciled attempt")
            input_rate, output_rate = RATES[model]
            charge = prompt_tokens * input_rate + completion_tokens * output_rate
            db.execute("UPDATE attempts SET charge=?, prompt_tokens=?, completion_tokens=? WHERE id=?",
                       (charge, prompt_tokens, completion_tokens, attempt_id))
        return charge

    def committed(self):
        with closing(sqlite3.connect(self.path)) as db:
            return db.execute("SELECT COALESCE(SUM(COALESCE(charge, reserved)), 0) FROM attempts").fetchone()[0]
