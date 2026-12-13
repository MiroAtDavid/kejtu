"""Private foreground events. They are never appended to a conversation or tool result."""
from contextlib import contextmanager
import logging
import time

from ..core.diagnostics import Attempt, PreviousAttempt, active_attempt


def record(store, turn_id, row):
    try:
        store.context_event(turn_id, row)
    except Exception:
        # An ancillary write cannot change delivery or cause an effect to be retried.
        logging.getLogger(__name__).warning('Private timing record unavailable.')


@contextmanager
def measure_attempt(store, turn_id, ledger, phase):
    probe = Attempt(ledger.previous_attempt)
    token = active_attempt.set(probe)
    try:
        yield probe
    finally:
        active_attempt.reset(token)
        ended = time.monotonic()
        ledger.previous_attempt = None
        if probe.sample is not None:
            row = probe.receipt(ledger.calls, phase)
            ledger.previous_attempt = PreviousAttempt(ledger.calls, probe.sample, ended, row['input_tokens'])
            record(store, turn_id, row)


def host_receipt(ordinal, attempt, index, size, name, args, result, timing):
    # Explicit projection only. Never copy a path, command, argument object or log.
    action = args.get('action') if name == 'process' and isinstance(args, dict) else None
    row = dict(kind='host_operation', ordinal=ordinal, model_attempt=attempt, batch_position=index + 1,
               batch_size=size, operation=name, action=action if action in ('read', 'wait', 'stop') else None,
               status=result.get('status'), command_status=result.get('command_status'),
               exit_code=result.get('exit_code'), total_bytes=result.get('total_bytes'),
               offset=result.get('offset'), next_offset=result.get('next_offset'))
    row.update(timing)
    return row
