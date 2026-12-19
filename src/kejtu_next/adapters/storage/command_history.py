"""Idle retention of private shell diagnostics. Never opens a command log."""
import asyncio
from collections import defaultdict
from datetime import datetime, timedelta, timezone


_PAGE = 64
_TERMINAL = ('completed', 'stopped', 'timed_out')


def _expire(db, expired):
    # Other tools can share both the turn and the provider call ID. Keep
    # their ordinals intact and remove only the corresponding timing events.
    for (turn, name), ordinals in expired.items():
        db.execute(f"""DELETE FROM context_events WHERE turn_id=?
            AND json_valid(record) AND json_extract(record,'$.kind')='host_operation'
            AND json_extract(record,'$.operation')=?
            AND json_extract(record,'$.ordinal') IN ({','.join('?' for _ in ordinals)})""",
            (turn, name, *ordinals))
        db.executemany("""DELETE FROM history_operations
            WHERE turn_id=? AND name=? AND ordinal=? AND state='submitted'""",
            ((turn, name, ordinal) for ordinal in ordinals))


async def maintain_commands(db, protected, *, now=None):
    """Forget settled receipts seven days after a turn finishes, outside its grant."""
    cutoff = ((now or datetime.now(timezone.utc)) - timedelta(days=7)).isoformat()
    pending = defaultdict(list)
    after = 0
    while True:
        # Bound the scan even across long stretches of unrelated operations.
        end = db.execute("""SELECT max(rowid) FROM
            (SELECT rowid FROM history_operations WHERE rowid>? ORDER BY rowid LIMIT ?)""",
            (after, _PAGE)).fetchone()[0]
        if end is None:
            return
        rows = db.execute("""SELECT o.turn_id,o.ordinal,o.name,o.state,t.conversation_id,
                t.status!='running' AND julianday(t.finished_at)<julianday(?) AS expired,
                CASE WHEN json_valid(o.result) THEN json_extract(o.result,'$.status') END AS outcome,
                CASE WHEN json_valid(o.result) THEN json_extract(o.result,'$.command_status') END AS command_status,
                CASE WHEN json_valid(o.result) THEN json_extract(o.result,'$.handle') END AS handle
            FROM history_operations o JOIN turns t ON t.id=o.turn_id
            WHERE o.rowid>? AND o.rowid<=? AND o.name IN ('exec','process')
            ORDER BY o.rowid""", (cutoff, after, end)).fetchall()
        expired = defaultdict(list)
        for row in rows:
            turn, ordinal, name = row['turn_id'], row['ordinal'], row['name']
            if row['state'] != 'submitted' or turn in protected:
                continue
            status, handle = row['command_status'], row['handle']
            key = (row['conversation_id'], handle) if isinstance(handle, str) and handle else None
            # A wait may establish the outcome of an earlier launch, even
            # across turns. Delete it with its proof so cancellation is safe.
            if key and status in _TERMINAL:
                for tid, tool, number in pending.pop(key, ()):
                    expired[tid, tool].append(number)
            if row['expired']:
                if (status in _TERMINAL or status == 'not_started' or
                        status is None and row['outcome'] in ('not_executed', 'rejected')):
                    expired[turn, name].append(ordinal)
                elif key and status == 'running':
                    pending[key].append((turn, name, ordinal))
        if rows:
            with db:
                # The delete trigger cleans expired receipts. Older versions
                # also indexed recent or unsettled receipts. Remove those
                # projections without changing the underlying diagnostics.
                _expire(db, expired)
                ids = [(f"{row['turn_id']}:{row['ordinal']}",) for row in rows]
                db.executemany("DELETE FROM recall_dirty WHERE kind='operation' AND source_id=?", ids)
                db.executemany("DELETE FROM recall_segments WHERE kind='operation' AND source_id=?", ids)
        after = end
        await asyncio.sleep(0)
