"""Bounded input for Responses calls that can carry opaque compaction items."""
import json
import re
from http.client import IncompleteRead

from ...core.checkpoints import SizeFailure, encrypted_bytes
from ...core.records import Failure
from ._streaming import invalid


# Before decoding an unusually large JSON container, bound its structural
# material. Only unescaped ciphertext strings can justify a larger allocation.
# The decoded item's type, position, identity and actual size are checked again.
_CIPHERTEXT = re.compile(rb'"encrypted_content"\s*:\s*"([^"\\\x00-\x1f]++)"')
CHUNK = 64 * 1024


def _append(data, part, ordinary, limit):
    before = len(data)
    data.extend(part)
    if len(data) > ordinary + limit:
        raise SizeFailure('stream', len(data), ordinary + limit)
    if before <= ordinary < len(data) and b'"encrypted_content"' not in data:
        # A later key cannot justify bytes that already exceeded the normal
        # bound. Stop here even if a large checkpoint would have been allowed.
        raise SizeFailure('stream', len(data), ordinary)


def guarded_json(data, ordinary, limit):
    if len(data) > ordinary + limit:
        raise SizeFailure('stream', len(data), ordinary + limit)
    if len(data) > ordinary:
        payload = sum(m.end(1) - m.start(1) for m in _CIPHERTEXT.finditer(data))
        if len(data) - payload > ordinary:
            raise SizeFailure('stream', len(data) - payload, ordinary)
    return json.loads(data)


def _interrupted(data, cap, error=None):
    # A truncated terminal snapshot can be the very first checkpoint signal.
    # This heuristic only suppresses retries. It cannot grant an allowance.
    partial = error.partial if isinstance(error, IncompleteRead) else b''
    if (b'"compaction"' in data or b'"compaction"' in partial
            or len(data) + len(partial) > cap and (b'"encrypted_content"' in data or b'"encrypted_content"' in partial)):
        raise Failure('checkpoint_interrupted', 'Connection lost during compaction. No retry was sent.') from None


def read_body(response, ordinary, limit):
    maximum = ordinary + limit
    body = bytearray()
    while True:
        try:
            chunk = response.read(min(CHUNK, maximum + 1 - len(body)))
        except (IncompleteRead, OSError) as exc:
            if limit:
                _interrupted(body, ordinary, exc)
            raise
        if not chunk:
            return body
        _append(body, chunk, ordinary, limit)


def _event(data, normal, limit, eof=None):
    try:
        value = guarded_json(data, normal, limit)
    except (UnicodeError, json.JSONDecodeError):
        if eof is not None:
            _interrupted(data, normal)
            raise eof from None
        raise invalid() from None
    if not isinstance(value, dict):
        raise invalid()
    kind = value.get('type')
    if kind == 'response.completed' and isinstance(value.get('response'), dict):
        items = value['response'].get('output')
    elif kind in ('response.output_item.added', 'response.output_item.done'):
        items = [value.get('item')]
    else:
        items = []
    # An open item is a progress hint, never a completed checkpoint.
    credit = 0
    if len(data) > normal or kind != 'response.output_item.added':
        credit = encrypted_bytes(items, limit)
    if len(data) - credit > normal:
        raise SizeFailure('stream', len(data) - credit, normal)
    return value, credit


def checkpoint_events(response, cap, limit, eof):
    """Read large SSE data lines in pieces. Hold at most one event here.

    Added, done and terminal snapshots can repeat a checkpoint. Bound wire
    duplication separately from assembled state. Comments, text, unknown
    events and ordinary JSON framing retain their original allowances.
    """
    normal = cap * 6 + 65536
    wire = cap * 64 + 65536
    ciphertext = 3 * limit
    data = bytearray()
    continued = False
    while True:
        try:
            part = response.readline(CHUNK)
        except (IncompleteRead, OSError) as exc:
            _interrupted(data, cap, exc)
            raise
        wire -= len(part)
        if wire < -min(ciphertext, limit):
            raise SizeFailure('stream', cap * 64 + 65536 - wire, cap * 64 + 65536 + min(ciphertext, limit))
        if not part or (not continued and part in (b'\n', b'\r\n')):
            if data:
                event, credit = _event(data, normal, limit, None if part else eof)
                data.clear()
                if credit > ciphertext:
                    raise SizeFailure('stream', 3 * limit - ciphertext + credit, 3 * limit)
                ciphertext -= credit
                wire += credit
                if wire < 0:
                    raise SizeFailure('stream', cap * 64 + 65536 - wire, cap * 64 + 65536)
                yield event
                del event
            if not part:
                return
            continue
        complete = part.endswith(b'\n')
        if not continued:
            field, _, value = part.partition(b':')
            if field in (b'', b'event', b'id', b'retry'):
                if wire < 0 and not data:
                    raise SizeFailure('stream', cap * 64 + 65536 - wire, cap * 64 + 65536)
                if not complete and len(part) == CHUNK:
                    raise invalid()
                part.decode('utf-8')
                continue
            if field != b'data':
                if not complete and any(name.startswith(field) for name in (b'data', b'event', b'id', b'retry')):
                    raise eof
                raise invalid()
            if data:
                data.append(10)
            part = value.removeprefix(b' ')
        _append(data, part, normal, limit)
        continued = not complete
        if complete:
            data.pop()
            if data.endswith(b'\r'):
                data.pop()
