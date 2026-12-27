"""Shared owned-process lifetime, not a second execution or provider-policy owner."""
import asyncio
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import signal
import sys
import time
from urllib.request import HTTPRedirectHandler

from ...core.records import Failure, ModelProgress, Request, message_record
from ...core.diagnostics import WireSample, active_attempt
from ...core.checkpoints import SizeFailure, check_envelope, state_limit
from ._checkpoint_io import CHUNK, guarded_json
from ._failures import failure_record, read_failure


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def measure_wire(packet, payload, field):
    """Compare final JSON input items, ordered tools and other options separately.

    Use the encoder's exact JSON settings. The closing array bracket moves when
    inputs are appended, so serialize the preceding slice as an array too.
    """
    emit = packet.get('_measure')
    if not callable(emit):
        return
    def encoded(value):
        return json.dumps(value, ensure_ascii=False).encode()
    def digest(value):
        return hashlib.sha256(encoded(value)).hexdigest()
    inputs = payload[field]
    raw = encoded(inputs)
    size, fingerprint = len(raw), hashlib.sha256(raw).hexdigest()
    del raw
    prior = packet['_prior_items']
    sample = WireSample(len(inputs), size, fingerprint,
                        fingerprint if prior >= len(inputs) else digest(inputs[:prior]), digest(payload.get('tools')),
                        digest({k: v for k, v in payload.items() if k not in (field, 'tools')}),
                        any(isinstance(i, dict) and i.get('type') == 'compaction' for i in inputs))
    emit({'_wire': asdict(sample)})


async def request_bytes(request: Request, module: str, provider: str, *, spawn, api_key=None, progress=None, extra=None) -> bytes:
    remaining = request.deadline - asyncio.get_running_loop().time()
    if remaining <= 0:
        raise TimeoutError
    packet = {'profile': asdict(request.profile),
        'messages': [message_record(m) for m in request.messages],
        'response_bytes': request.response_bytes, 'timeout': remaining,
        'deadline': request.deadline}
    if request.require_context_rejection:
        packet['require_context_rejection'] = True
    if request.coding_compaction:
        packet['coding_compaction'] = True
        packet['compaction_growth'] = request.compaction_growth
        if request.compaction_remeasure:
            packet['compaction_remeasure'] = True
    if request.tools:
        packet['tools'] = True
        packet['operation_limit'] = request.operation_limit
        packet['allow_tool_calls'] = request.allow_tool_calls
        if request.history:
            packet['history'] = True
            if request.web_only:
                packet['web_only'] = True
            if request.notebook_only:
                packet['notebook_only'] = True
            packet['reference'] = request.reference
            if request.mcp:
                packet['mcp'] = True
            if request.skills:
                packet['skills'] = True
            if request.pictures:
                packet['pictures'] = True
            if request.host_development:
                packet['host_development'] = True
            if request.workspace:
                packet['workspace'] = True
            if request.web:
                packet['web'] = True
                packet['web_provider'] = request.web_provider
            if request.memory:
                packet['memory'] = True
                if request.hybrid_memory:
                    packet['hybrid_memory'] = True
                if request.tasks:
                    packet['tasks'] = True
                if request.people:
                    packet['people'] = True
                    packet['people_write'] = request.people_write
                if request.reminders:
                    packet['reminders'] = True
            if request.notes:
                packet['notes'] = True
                packet['notes_write'] = request.notes_write
    # Credentials never become Profile/Request values, argv, environment or receipts.
    # This pipe and the two processes contain plaintext; this is not a host sandbox.
    if api_key is not None:
        packet['api_key'] = api_key
    measured = module in ('kejtu_next.adapters.models.openai', 'kejtu_next.adapters.models.chat_completions')
    limit = state_limit(request.profile, request.coding_compaction) if module == 'kejtu_next.adapters.models.openai' else 0
    cap = request.response_bytes
    probe = active_attempt.get() if progress is not None and measured else None
    if probe is not None:
        packet['_prior_items'] = probe.previous.sample.items if probe.previous else 0
    if progress is not None:
        packet['stream'] = True
        packet['operation_limit'] = request.operation_limit
    # Adapter-private runtime observations only; never a way to override the
    # request's own fields above.
    for name in ('self_test', 'evidence', 'context_evidence', 'session_id', 'prompt_cache_key'):
        if extra and extra.get(name) is not None:
            packet[name] = extra[name]
    encoded = json.dumps(packet, ensure_ascii=False).encode('utf-8')
    process = None
    try:
        environment = {'PYTHONPATH': str(Path(__file__).resolve().parents[3]),
                       'PYTHONDONTWRITEBYTECODE': '1'}
        if sys.platform == 'win32':
            from ._windows_transport_deadline import system_environment
            environment.update(system_environment())
        async with asyncio.timeout_at(request.deadline):
            process = await spawn(sys.executable, '-B', '-S', '-P', '-m', module, '--worker',
                stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.DEVNULL,
                env=environment)
            # Keep backpressure on a large checkpoint, including when a child
            # is cancelled before reading its entire input.
            for start in range(0, len(encoded), CHUNK):
                process.stdin.write(encoded[start:start + CHUNK])
                await process.stdin.drain()
            del encoded
            process.stdin.close()
            body = bytearray()
            frames = bytearray()
            wire_bytes = 0
            progress_bytes = 0
            final = None
            failed_frame = False
            while True:
                chunk = await process.stdout.read(CHUNK if progress is not None else min(CHUNK, cap + limit + 1 - len(body)))
                if not chunk:
                    break
                if progress is not None:
                    # Text bounds and transport framing overhead are distinct.
                    # Never accumulate snapshots of the entire growing answer.
                    wire_bytes += len(chunk)
                    wire_cap = cap * 64 + 65536
                    if wire_bytes > wire_cap + limit:
                        raise SizeFailure('worker', wire_bytes, wire_cap + limit)
                    frames.extend(chunk)
                    frame_cap = cap * 6 + 65536
                    if len(frames) > frame_cap + limit:
                        raise SizeFailure('worker', len(frames), frame_cap + limit)
                    if b'\n' not in chunk:
                        continue  # Avoid quadratic rescans of a long result.
                    while b'\n' in frames:
                        if frames.find(b'\n') == len(frames) - 1:
                            line, frames = frames, bytearray()
                            line.pop()
                        else:
                            line, _, frames = frames.partition(b'\n')
                        try:
                            event = guarded_json(line, frame_cap, limit)
                            if not isinstance(event, dict):
                                raise ValueError
                            if wire_bytes - len(frames) > wire_cap and event.get('kind') != 'result':
                                raise SizeFailure('worker', wire_bytes - len(frames), wire_cap)
                            if len(line) > frame_cap and event.get('kind') != 'result':
                                raise SizeFailure('worker', len(line), frame_cap)
                            if final is not None or failed_frame:
                                raise ValueError
                            if set(event) == {'_wire'} and probe is not None and probe.sample is None:
                                probe.sample = WireSample(**event['_wire'])
                                continue
                            if '_failure' in event and set(event) == {'_failure'}:
                                failed_frame = True
                                body = bytearray(line)
                                continue
                            kind = event.get('kind')
                            if kind == 'result' and set(event) == {'kind', 'value'}:
                                final = json.dumps(event['value'], ensure_ascii=False).encode()
                                credit = check_envelope(event['value'], len(final), cap, limit, 'worker')
                                if wire_bytes - credit > wire_cap:
                                    raise SizeFailure('worker', wire_bytes - credit, wire_cap)
                            elif kind in ('text', 'reset', 'phase') and set(event) == {'kind', 'text'}:
                                text = event['text']
                                if (not isinstance(text, str) or len(text.encode()) > request.response_bytes
                                        or kind == 'reset' and text != ''
                                        or kind == 'phase' and text not in ModelProgress.PHASES):
                                    raise ValueError
                                if (probe is not None and probe.first_output_ms is None
                                        and (kind == 'text' and text or kind == 'phase' and text == 'tools')):
                                    probe.first_output_ms = probe.elapsed()
                                    probe.first_output_kind = 'text' if kind == 'text' else 'tools'
                                if kind == 'text':
                                    progress_bytes += len(text.encode())
                                    if progress_bytes > request.response_bytes:
                                        raise Failure('response_size', 'Provider progress exceeded the inherited byte bound.')
                                progress(ModelProgress(kind, text))
                            else:
                                raise ValueError
                        except (ValueError, TypeError, UnicodeError, RecursionError):
                            raise Failure('invalid_response', 'Provider stream framing was invalid.') from None
                    continue
                body.extend(chunk)
                if len(body) > cap + limit:
                    raise SizeFailure('worker', len(body), cap + limit)
            code = await process.wait()
            if code:
                alarm = getattr(signal, 'SIGALRM', None)
                if (alarm is not None and code == -alarm
                        or sys.platform == 'win32' and code == 124):
                    raise TimeoutError
                error = read_failure(body, provider, request.profile.generation_limit)
                if probe is not None and getattr(error, 'subscription_event', None):
                    probe.failure = dict(failure_event=error.subscription_event, failure_code=error.subscription_code,
                                         http_status=error.status)
                raise error
            if progress is not None:
                if frames or final is None or failed_frame:
                    raise Failure('invalid_response', 'Provider stream ended without a complete result.')
                return final
            if len(body) > cap:
                try:
                    check_envelope(guarded_json(body, cap, limit), len(body), cap, limit, 'worker')
                except (ValueError, RecursionError):
                    raise Failure('invalid_response', 'Provider framing was invalid.') from None
            return bytes(body)
    except TimeoutError:
        raise
    except OSError:
        if process is None:
            raise Failure('provider_worker_start',
                'Kejtu could not start its local model worker. No model request was sent.') from None
        raise Failure('provider_worker_io',
            'Kejtu lost contact with its local model worker. The request’s outcome is unknown.') from None
    finally:
        if process is not None and process.returncode is None:
            # Only our child is signalled, and repeated cancellation cannot abandon it.
            try:
                process.kill()
            except ProcessLookupError:
                pass
            reaped = asyncio.create_task(process.wait())
            cancelled = False
            while not reaped.done():
                try:
                    await asyncio.shield(reaped)
                except asyncio.CancelledError:
                    cancelled = True
            reaped.result()
            if cancelled:
                raise asyncio.CancelledError


def worker(exchange) -> int:
    guard = None
    code = 1
    try:
        # The private wire is UTF-8 bytes, independent of Windows console locale.
        # Text-only stdin remains injectable for the existing synthetic controls.
        packet = json.load(getattr(sys.stdin, 'buffer', sys.stdin))
        # Socket idle timeouts alone cannot bound a trickling provider response.
        # Inherit the original monotonic deadline even after a parent crash.
        remaining = packet['deadline'] - time.monotonic()
        if remaining <= 0:
            raise Failure('provider_unavailable', 'Transport deadline expired.')
        if sys.platform == 'win32':
            from ._windows_transport_deadline import Deadline
            guard = Deadline(packet['deadline'])
        else:
            signal.signal(signal.SIGALRM, signal.SIG_DFL)
            signal.setitimer(signal.ITIMER_REAL, remaining)
        remaining = packet['deadline'] - time.monotonic()
        if remaining <= 0:
            raise TimeoutError
        packet['timeout'] = remaining
        if packet.get('stream'):
            def emit(value):
                sys.stdout.buffer.write(json.dumps(value, ensure_ascii=False).encode() + b'\n')
                sys.stdout.buffer.flush()
            if '_prior_items' in packet:
                packet['_measure'] = emit
            body = exchange(packet, progress=lambda event: emit({'kind': event.kind, 'text': event.text}))
            if packet.get('coding_compaction') and len(body) > packet['response_bytes'] and b'\n' not in body:
                # The Responses worker already encoded and validated this single
                # JSON line. Write the wrapper separately, avoiding three copies.
                sys.stdout.buffer.write(b'{"kind": "result", "value": ')
                sys.stdout.buffer.write(body)
                sys.stdout.buffer.write(b'}\n')
            else:
                emit({'kind': 'result', 'value': json.loads(body)})
        else:
            body = exchange(packet)
            sys.stdout.buffer.write(body)
        code = 0
    except TimeoutError:
        if sys.platform == 'win32':
            code = 124
        else:
            # Retain the pre-existing Unix exchange-error mapping. Its absolute
            # watchdog still terminates with SIGALRM, independently of Python.
            print(json.dumps({'_failure': 'invalid_response'}))
    except Failure as error:
        print(json.dumps({'_failure': failure_record(error)}))
    except Exception:
        print(json.dumps({'_failure': 'invalid_response'}))
    finally:
        # Keep protection armed through success AND failure output, including
        # buffered text/binary flushes when a parent stops reading the pipe.
        try:
            sys.stdout.flush()
        except Exception:
            code = 1
        finally:
            if guard is not None:
                try:
                    guard.close()
                except Exception:
                    # Output is already final: never append a second frame or
                    # raw cleanup exception. A failed close cannot report success.
                    code = 1
    return code
