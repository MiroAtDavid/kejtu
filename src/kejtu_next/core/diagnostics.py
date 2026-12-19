"""Turn-local measurements. No requests, credentials or message digests in the archive."""
from contextvars import ContextVar
from dataclasses import dataclass
import re
import time
from .providers import PROVIDERS


_MAX_STATE = max(p.compaction.state_bytes for p in PROVIDERS.values() if p.compaction)


@dataclass(frozen=True)
class WireSample:
    items: int
    size: int
    inputs: str
    prefix: str
    tools: str
    settings: str
    has_compaction: bool = False

    def __post_init__(self):
        if (type(self.has_compaction) is not bool
                or type(self.items) is not int or not 0 <= self.items <= 48 * 1024 * 1024
                or type(self.size) is not int or not 0 <= self.size <= 48 * 1024 * 1024 + (_MAX_STATE if self.has_compaction else 0)
                or any(not isinstance(s, str) or not re.fullmatch('[a-f0-9]{64}', s)
                       for s in (self.inputs, self.prefix, self.tools, self.settings))):
            raise ValueError('Invalid request measurement.')


@dataclass(frozen=True)
class PreviousAttempt:
    ordinal: int
    sample: WireSample
    ended: float
    input_tokens: int | None


class Attempt:
    """The worker sends fixed-size comparisons on its private pipe, never to the supplier."""
    def __init__(self, previous):
        self.started = time.monotonic()
        self.previous = previous
        self.sample = None
        self.input_tokens = self.cached_input_tokens = None
        self.first_output_ms = None
        self.first_output_kind = None
        self.failure = None

    def elapsed(self):
        return round((time.monotonic() - self.started) * 1000)

    def receipt(self, ordinal, phase):
        current = self.sample
        row = dict(kind='request_comparison', ordinal=ordinal, phase=phase, elapsed_ms=self.elapsed(),
                   first_output_ms=self.first_output_ms, first_output_kind=self.first_output_kind,
                   input_items=current.items, input_bytes=current.size, has_compaction=current.has_compaction,
                   input_tokens=self.input_tokens, cached_input_tokens=self.cached_input_tokens)
        if self.failure:
            row.update(self.failure)
        if self.previous is not None:
            last = self.previous.sample
            match = current.items >= last.items and current.prefix == last.inputs
            row.update(previous_ordinal=self.previous.ordinal, previous_input_tokens=self.previous.input_tokens,
                       gap_ms=round((self.started - self.previous.ended) * 1000), prefix_match=match,
                       matched_input_bytes=last.size if match else None,
                       tools_match=current.tools == last.tools, settings_match=current.settings == last.settings)
        return row


# Scoped to the active async request. Concurrent turns never share the previous sample.
active_attempt = ContextVar('active_attempt', default=None)
