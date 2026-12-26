"""One bounded exception for completed Responses compaction ciphertext.

Bytes outside encrypted_content (including the item's envelope, reasoning,
metadata, text and tool arguments) still use the ordinary response budget.
This is never an estimate of tokens or permission to dispatch an operation.
"""
import json

from .context import byte_count, input_window
from .providers import provider
from .records import Failure


def compaction_limits(profile, expected_step_growth=0):
    policy = provider(profile.provider).compaction_for(profile.model)
    if policy:
        # input_window already protects generation, safety and framing. Both
        # buffers cover the same crossing step, so use the larger one once.
        usable = input_window(profile)
        threshold = min(usable * 18 // 19, usable - expected_step_growth)
        if threshold >= 1000:
            return threshold, policy.state_bytes
    return None, 0


def state_limit(profile, enabled):
    return compaction_limits(profile)[1] if enabled is True else 0


class SizeFailure(Failure):
    """Body-free details safe to transfer from an owned worker and archive."""
    stages = frozenset(('stream', 'items', 'envelope', 'worker', 'accounting',
                        'checkpoint', 'request'))

    def __init__(self, stage, size, limit):
        if (stage not in self.stages or any(type(n) is not int or not 0 <= n < 2**63 for n in (size, limit))
                or size <= limit):
            raise ValueError('Invalid size measurement.')
        self.stage, self.size, self.limit = stage, size, limit
        super().__init__('request_size' if stage == 'request' else 'response_size',
            f'Provider data exceeded the {stage} limit ({size:,} bytes, limit {limit:,}). No retry was sent.')


def encrypted_bytes(items, limit):
    """Only direct, completed compaction items qualify. Never search arbitrary JSON."""
    if not limit or not isinstance(items, list):
        return 0
    size = 0
    for item in items:
        if not isinstance(item, dict) or item.get('type') != 'compaction':
            continue
        value = item.get('encrypted_content')
        ident = item.get('id')
        if (not isinstance(ident, str) or not 1 <= len(ident) <= 256
                or item.get('status') not in (None, 'completed')
                or not isinstance(value, str) or not value):
            raise Failure('invalid_response', 'Invalid completed compaction item.')
        size += byte_count(value)
        if size > limit:
            raise SizeFailure('checkpoint', size, limit)
    return size


def check_envelope(value, size, ordinary, limit, stage):
    if size <= ordinary and not limit:
        return 0
    items = (value.get('output') if isinstance(value, dict) and value.get('object') == 'response'
             and value.get('status') == 'completed' and not value.get('error') else None)
    state = encrypted_bytes(items, limit)
    if size - state > ordinary:
        raise SizeFailure(stage, size - state, ordinary)
    return state


def check_reply(text, reasoning, profile, ordinary, enabled):
    """Validate the private state independently of the transport envelope."""
    total = byte_count(text) + byte_count(reasoning)
    if total <= ordinary and (not enabled or '"compaction"' not in reasoning):
        return 0
    limit = state_limit(profile, enabled)
    size = 0
    if limit:
        try:
            state = json.loads(reasoning)
        except (ValueError, RecursionError):
            state = None
        if (isinstance(state, dict) and set(state) == {'format', 'output'}
                and state['format'] == provider(profile.provider).reasoning_state_format):
            size = encrypted_bytes(state['output'], limit)
    if total - size > ordinary:
        raise SizeFailure('accounting', total - size, ordinary)
    return size
