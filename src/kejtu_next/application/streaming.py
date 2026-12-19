"""One bounded foreground display buffer; durable bodies retain final authority."""
from collections import deque
import hashlib
import time
import uuid

from ..core.records import Failure, ModelProgress, Reply


class ForegroundStream:
    def __init__(self, clock=time.monotonic):
        self.clock = clock
        self.turn_id = None
        self.conversation_id = None
        self.epoch = None
        self.revision = 0
        self.call = 0
        self.phase = 'preparing'
        self.compacted_until = None
        self.action = {}
        self.recent_tools = deque(maxlen=6)
        self.preambles = {}
        self.preamble_bytes = 0
        self.action_started = clock()
        self.cap = 0
        self.body = bytearray()
        self.closed = False
        self.narration = False
        self.partial_valid = False

    def start(self, turn_id, conversation_id):
        # Native admission permits one foreground owner. Retain only this turn,
        # never a second conversation archive or an unbounded event history.
        if self.turn_id == turn_id and not self.closed:
            return
        self.turn_id, self.conversation_id = turn_id, conversation_id
        self.closed = False
        self.call = 0
        self.recent_tools.clear()
        self.preambles.clear()
        self.preamble_bytes = 0
        self.compacted_until = None
        self._reset('preparing')

    def _reset(self, phase, *, retain=False):
        self.epoch = uuid.uuid4().hex
        self.track_stream = False
        self.last_thinking = None
        if not retain:
            self.content_epoch = self.epoch
            self.body.clear()
            self.narration = False
        self.partial_valid = False
        self.revision += 1
        self._phase(phase, restart=True)

    def _phase(self, phase, action=None, *, restart=False):
        action = action or {}
        if restart or (self.phase, self.action) != (phase, action):
            # The first thinking signal continues the Thinking… status for this call.
            if restart or (self.phase, phase) != ('waiting', 'thinking'):
                self.action_started = self.clock()
            self.phase = phase
            self.action = action

    def begin(self, turn_id, call, request, *, visible=True):
        if self.turn_id != turn_id or self.closed:
            raise Failure('stream_owner', 'Progress does not belong to the active turn.')
        self.cap, self.call = request.response_bytes, call
        # A validated tool-call preamble remains readable during tool IO and
        # the next thinking/private-summary gap. Only new visible text replaces
        # it. This stays one bounded buffer, never an accumulated reasoning log.
        self._reset('waiting' if visible else 'preparing', retain=self.narration)
        profile = getattr(request, 'profile', None)
        self.track_stream = visible and profile is not None and profile.provider == 'kimi'
        epoch = self.epoch

        def publish(event):
            # A late callback from an old attempt can neither append nor retract
            # the next attempt. Tool dispatch still requires the complete Reply.
            if self.closed or self.turn_id != turn_id or self.epoch != epoch or not visible:
                return
            if event.kind == 'text':
                raw = event.text.encode('utf-8')
                if raw and self.narration:
                    self.body.clear()
                    self.content_epoch = uuid.uuid4().hex
                    self.narration = False
                if len(self.body) + len(raw) > self.cap:
                    raise Failure('response_size', 'Provisional answer exceeded the inherited response bound.')
                self.body.extend(raw)
                if raw:
                    self.partial_valid = True
                    self._phase('writing')
                    self.revision += 1
            elif event.kind == 'reset':
                # Keep this callback's attempt epoch; issue a new revision and
                # a separate content epoch so readers cannot append to old text.
                self.body.clear()
                self.narration = False
                self.partial_valid = False
                self.revision += 1
                self.content_epoch = uuid.uuid4().hex
            elif event.kind == 'phase' and event.text in ModelProgress.PHASES:
                self._phase(event.text)
                if self.track_stream and event.text == 'thinking':
                    self.last_thinking = self.clock()
                if event.text == 'tools':
                    self.partial_valid = False
                self.revision += 1
            else:
                raise Failure('invalid_response', 'Unknown provider progress event.')
        return publish

    def accept(self, turn_id, reply, *, visible=True, next_operation=None):
        if self.turn_id != turn_id or self.closed or not visible:
            return
        raw = reply.text.encode('utf-8')
        if len(raw) > self.cap:
            raise Failure('response_size', 'Answer exceeded the inherited response bound.')
        if reply.tool_calls and not raw and self.narration:
            # A silent intervening tool call does not erase the last visible
            # explanation, or turn it into a saved partial/final answer.
            self._phase('tools')
            self.revision += 1
            return
        if raw != self.body:
            # Fallback complete-only models and validated final corrections share
            # the same exact text contract, with explicit replacement identity.
            self.content_epoch = uuid.uuid4().hex
            self.body = bytearray(raw)
            self.revision += 1
        self._phase('tools' if reply.tool_calls else 'finishing')
        self.narration = bool(reply.tool_calls and raw)
        # Index only accepted public text by the first operation of its batch.
        # Never save reasoning, provider deltas or these excerpts in the archive.
        room = min(2048, 65536 - self.preamble_bytes)
        if self.narration and next_operation is not None and room >= 4:
            excerpt = reply.text if len(raw) <= room else raw[:room-3].decode('utf-8', 'ignore') + '…'
            self.preambles[next_operation] = (reply.tool_calls[0].id, excerpt)
            self.preamble_bytes += len(excerpt.encode('utf-8'))
        self.partial_valid = bool(raw and not reply.tool_calls)
        self.revision += 1

    def activity(self, turn_id, phase, *, operation=None, action=None, connection=None, skill=None, count=1):
        if self.turn_id != turn_id or self.closed or phase not in ('preparing', 'tools', 'reading', 'searching', 'connecting'):
            return
        # Only dispatch identities belong in progress. Arguments, command text,
        # paths, search terms, tool output and provider prose never enter the page.
        identifiers = {key: value for key, value, limit in (
            ('operation', operation, 64), ('action', action, 128), ('connection', connection, 64), ('skill', skill, 256))
            if isinstance(value, str) and value and len(value.encode('utf-8', errors='surrogatepass')) <= limit
            and value.isprintable()}
        if 'operation' in identifiers and operation != 'tool_result':
            # Tool IO can start and finish between two native stream polls.
            # Keep only recent dispatch names, scoped to this live turn.
            if self.recent_tools and self.recent_tools[-1][0] == identifiers:
                previous, repeats = self.recent_tools.pop()
                self.recent_tools.append((previous, repeats + count))
            else:
                self.recent_tools.append((identifiers, count))
        self._phase(phase, identifiers, restart=True)
        self.revision += 1

    def compacted(self, turn_id):
        # A checkpoint can arrive fully formed between polls. Keep a brief
        # confirmation across the next call without changing its phase or clock.
        if self.turn_id == turn_id and not self.closed:
            self.compacted_until = self.clock() + 3
            self.revision += 1

    def partial(self, turn_id):
        if self.turn_id == turn_id and self.body and self.partial_valid and not self.narration:
            return Reply(self.body.decode('utf-8'), 'interrupted')
        return None

    def reject(self, turn_id):
        if self.turn_id == turn_id:
            self.body.clear()
            self.narration = False
            self.partial_valid = False
            self.content_epoch = uuid.uuid4().hex
            self.revision += 1

    def terminal(self, turn_id, status):
        if self.turn_id == turn_id:
            self.closed = True
            self._phase({'completed': 'complete', 'cancelled': 'stopped',
                         'interrupted': 'interrupted'}.get(status, 'failed'))
            self.revision += 1

    def page(self, store, row, epoch, offset, maximum):
        body_id = row.get('answer_id') or row.get('partial_id')
        final = None
        if body_id:
            final = store.body_page(row['conversation_id'], row['id'], body_id, 0, 4)
        owned = self.turn_id == row['id']
        if owned and final and hashlib.sha256(self.body).hexdigest() != final['sha256']:
            owned = False
        if owned and (row['status'] == 'running' or final):
            current = getattr(self, 'content_epoch', self.epoch)
            reset = epoch != current
            offset = 0 if reset else offset
            if not 0 <= offset <= len(self.body):
                raise Failure('invalid_offset', 'Stream position is outside the current revision.')
            try:
                self.body[:offset].decode('utf-8')
                content = self.body[offset:offset + maximum].decode('utf-8', errors='ignore')
            except UnicodeError:
                raise Failure('invalid_offset', 'Stream position splits a Unicode character.') from None
            end = offset + len(content.encode('utf-8'))
            active = row['status'] == 'running' and not self.closed
            now = self.clock()
            activity = dict(self.action, elapsed_seconds=int(now - self.action_started))
            if self.track_stream and self.phase in ('waiting', 'thinking'):
                activity['stream_idle_seconds'] = (None if self.last_thinking is None
                                                   else int(now - self.last_thinking))
            return {'turn_id': row['id'], 'conversation_id': row['conversation_id'],
                    'epoch': current, 'revision': self.revision, 'reset': reset,
                    'mode': 'live', 'phase': self.phase, 'status': row['status'],
                    **({'narration': True} if active and self.narration else {}),
                    **({'activity': activity} if active else {}),
                    **({'context_compacted': True}
                       if active and self.compacted_until is not None and now < self.compacted_until else {}),
                    **({'recent_tools': [dict(tool, count=count) for tool, count in self.recent_tools]}
                       if active and self.recent_tools else {}),
                    'offset': offset, 'end': end, 'total_bytes': len(self.body),
                    'content': content, 'caught_up': end == len(self.body),
                    'body_id': body_id, 'sha256': final['sha256'] if final else None}
        if final:
            reset = epoch != body_id
            page = store.body_page(row['conversation_id'], row['id'], body_id, 0 if reset else offset, maximum)
            return {'turn_id': row['id'], 'conversation_id': row['conversation_id'],
                    'epoch': body_id, 'revision': 0, 'reset': reset, 'mode': 'stored',
                    'phase': 'complete' if row['status'] == 'completed' else 'stopped' if row['status'] == 'cancelled' else 'failed',
                    'status': row['status'], 'offset': page['offset'], 'end': page['end'],
                    'total_bytes': page['total_bytes'], 'content': page['content'],
                    'caught_up': page['complete'], 'body_id': body_id, 'sha256': page['sha256']}
        return {'turn_id': row['id'], 'conversation_id': row['conversation_id'],
                'epoch': row['id'], 'revision': 0, 'reset': epoch != row['id'],
                'mode': 'none', 'phase': 'preparing' if row['status'] == 'running' else 'failed',
                'status': row['status'], 'offset': 0, 'end': 0, 'total_bytes': 0,
                'content': '', 'caught_up': True, 'body_id': None, 'sha256': None}
