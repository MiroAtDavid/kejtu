"""Explicit, non-persistent Linux desktop authority. Never given to a worker."""
import asyncio
from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from uuid import uuid4

from ..core.host_development import MAX_COMMANDS, SOURCE_TOOLS, PatchCancelled
from ..core.records import Failure

MAX_LOG = 4 * 1024 * 1024
MAX_RUNNING = MAX_COMMANDS
_DEFAULT_PAGE = 2048
_INSPECT_AFTER = 2.0
_DISPLAY_TAIL = 8192
# This is a plain-text view, never a terminal emulator. Drop CSI formatting,
# other controls and directional overrides from the display copy only.
_DISPLAY_CONTROLS = re.compile(r'\x1b\[[0-?]*[ -/]*[@-~]|[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069]')
_COMPLETED_INLINE = 32 * 1024
_PREVIEW_HEAD = 128
_PREVIEW_EXCERPT = 384
_DIAGNOSTIC_WINDOW = 64 * 1024
_DIAGNOSTIC = re.compile(rb'\bAssertionError\b|^E[ \t]+assert\b|\berror(?:\[\w+\]| TS\d+)?:|\bpanicked at\b',
                         re.MULTILINE | re.IGNORECASE)
_FAILURE_HEADER = re.compile(rb'^(?:FAIL(?:ED)?[ :]|ERROR[ :]|Traceback \()', re.MULTILINE)
_HELPER = Path(__file__).with_name('_host_command.py').resolve()
# Preserve the desktop/toolchain, not provider tokens or Kejtu control settings.
_ENV = {'HOME', 'USER', 'LOGNAME', 'PATH', 'LANG', 'LC_ALL', 'LC_CTYPE', 'DISPLAY', 'WAYLAND_DISPLAY',
        'XAUTHORITY', 'XDG_RUNTIME_DIR', 'XDG_DATA_HOME', 'XDG_CONFIG_HOME', 'XDG_CACHE_HOME', 'XDG_STATE_HOME',
        'DBUS_SESSION_BUS_ADDRESS', 'XDG_CURRENT_DESKTOP', 'XDG_SESSION_TYPE', 'CARGO_HOME', 'RUSTUP_HOME'}


# Hints, not a shell parser. Only these fixed classes survive a launch; never
# keep command lines, hashes or paths for prediction. Unknown work stays at 10 s.
_WAIT_MS = {'git': 3000, 'other': 10000, 'build': 30000, 'test': 45000}

# A display hint, never a sanitised copy of arbitrary shell input. Only fixed
# words can cross the inspection boundary, even for scripts and compound lines.
_COMMAND_HINT = re.compile(
    r'^\s*(?:[^\s;|&]*/)?(git(?: (?:status|log|diff|show|branch|rev-parse))?'
    r'|(?:npm|pnpm|yarn)(?: (?:run )?(?:test|check|build|lint|format|dev))?'
    r'|cargo(?: (?:test|build|fmt|check|clippy))?|python3?(?: -m (?:unittest|pytest))?'
    r'|pytest|vitest|make|cmake|node|bash|sh|rg|grep|find|cat|sed|head|tail|ls|pwd|wc|printf|echo|sleep)'
    r'(?=$|[\s;|&<>])')


def _command_hint(command):
    match = _COMMAND_HINT.match(command)
    if match:
        return match[1] + (' …' if command[match.end():].strip() else '')
    return ''


def _workload(command):
    kind = 'other'
    for segment in re.split(r'&&|[;|\n]', command[:2048], maxsplit=16):
        words = segment.split()
        for i, word in enumerate(words):
            if '=' in word or word in ('env', 'time'):
                continue
            program = word.rsplit('/', 1)[-1]
            args = words[i+1:i+5]
            if program in ('pytest', 'vitest', 'jest', 'ctest') or (
                    program.startswith('python') and args[:2] in (['-m', 'unittest'], ['-m', 'pytest'])):
                return 'test'
            if program in ('npm', 'pnpm', 'yarn', 'npx', 'go', 'cargo', 'make', 'cmake', 'ninja', 'gradle', 'gradlew'):
                if any(a in ('test', 'pytest', 'vitest', 'jest') or a.startswith('test:') for a in args):
                    return 'test'
                kind = 'build'
            elif (program == 'git' and kind == 'other' and args
                  and args[0] in ('status', 'log', 'show', 'diff', 'rev-parse', 'branch')):
                kind = 'git'
            break
    return kind


# Process observations live only on commands owned by this host session.
def _children(parent):
    # Follow the guardian's own children. Never scan the process table, inspect
    # arguments or include the guardian's logging activity in the measurements.
    with Path(f'/proc/{parent}/task/{parent}/children').open('rb') as child_list:
        return [int(pid) for pid in child_list.read(512).split()[:16]]


def _sample(guardian):
    pending = [(guardian, pid) for pid in _children(guardian)]
    counters = {}
    # Best effort for ordinary shells, pipelines and their children. Sampling
    # cannot prove a command is stuck. Ignore inaccessible or recycled PIDs.
    for _ in range(16):
        if not pending:
            break
        parent, pid = pending.pop()
        root = Path(f'/proc/{pid}')
        try:
            fields = (root / 'stat').read_bytes().rsplit(b') ', 1)[1].split()
            if int(fields[1]) != parent:
                continue
            ticks = int(fields[11]) + int(fields[12])
            counts = dict(line.split(b': ') for line in (root / 'io').read_bytes().splitlines())
            counters[pid, fields[19]] = (ticks, int(counts[b'rchar']) + int(counts[b'wchar']))
            pending.extend((pid, child) for child in _children(pid))
        except (OSError, KeyError, ValueError, IndexError):
            continue
    return counters


class CommandActivity:
    def __init__(self):
        self.at = None
        self.sample = {}
        self.observed = None

    def observe(self, guardian):
        now = time.monotonic()
        # The same command may be open in chat and in the document pane.
        if self.at is not None and now - self.at < 0.5:
            return self.observed
        try:
            current = _sample(guardian)
        except (OSError, ValueError):
            current = {}
        common = current.keys() & self.sample.keys()
        self.observed = None
        if common and self.at is not None and now - self.at <= 3:
            cpu = any(current[key][0] > self.sample[key][0] for key in common)
            io = any(current[key][1] > self.sample[key][1] for key in common)
            self.observed = 'both' if cpu and io else 'cpu' if cpu else 'io' if io else 'quiet'
        self.at, self.sample = now, current
        return self.observed


@dataclass
class Command:
    guard: subprocess.Popen | None
    log_path: Path
    log_id: tuple[int, int]
    cwd: Path
    outcome: dict | None = None
    number: int = 0
    workload: str = 'other'
    turn_id: str | None = None
    started: float = 0.0
    hint: str = ''
    activity: CommandActivity | None = None

    def stop(self):
        if self.guard is not None:
            self.guard.stdin.close()

    def status(self):
        if self.guard is not None and self.guard.poll() is not None:
            try:
                self.outcome = json.loads(self.guard.stdout.read(256))
            except (ValueError, OSError):
                self.outcome = dict(status='unknown', exit_code=None)
            finally:
                self.guard.stdout.close()
                self.stop()
                self.guard = None
        return self.outcome or dict(status='running', exit_code=None)

    def page(self, offset, limit):
        # Reopen the original private log only for the duration of a read.
        # Handles remain pageable without pinning a file descriptor per finished job.
        try:
            fd = os.open(self.log_path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
            with os.fdopen(fd, 'rb', buffering=0) as log:
                info = os.fstat(log.fileno())
                if (info.st_dev, info.st_ino) != self.log_id:
                    raise Failure('host_log_unavailable', 'The original output file is unavailable.')
                # The rolling tail is published once, before the final receipt.
                # Until then only the append-only prefix has stable offsets.
                outcome = self.outcome or {}
                total = outcome.get('stream_bytes', min(info.st_size, MAX_LOG))
                tail_start = outcome.get('tail_start', MAX_LOG)
                if offset > total:
                    raise Failure('host_offset', 'Byte offset beyond the current log; no action taken.')
                if tail_start == MAX_LOG:
                    return total, os.pread(log.fileno(), min(limit, total - offset), offset)
                if offset < MAX_LOG:
                    return total, os.pread(log.fileno(), min(limit, total - offset, MAX_LOG - offset), offset)
                if offset < tail_start:
                    return total, b''
                return total, os.pread(log.fileno(), min(limit, total - offset), MAX_LOG + offset - tail_start)
        except OSError:
            raise Failure('host_log_unavailable', 'The original output file is unavailable.') from None

    def display(self, observed):
        code = observed['exit_code']
        running = observed['status'] == 'running'
        elapsed = int((time.monotonic() - self.started) * 1000) if running else observed.get('duration_ms')
        row = dict(number=self.number, status=observed['status'], elapsed_ms=elapsed,
                   exit_code=code if code is not None and code >= 0 else None,
                   signal=-code if code is not None and code < 0 else None, trimmed=False, at_limit=False)
        if running and self.guard:
            if self.activity is None:
                self.activity = CommandActivity()
            if activity := self.activity.observe(self.guard.pid):
                row['activity'] = activity
        try:
            total, _ = self.page(0, 0)
            offset = max(0, total - _DISPLAY_TAIL)
            if observed.get('tail_start', MAX_LOG) > MAX_LOG:
                offset = max(offset, observed['tail_start'])
            _, data = self.page(offset, total - offset)
        except Failure:
            return row  # Missing/replaced log, not an empty or successful command.
        text = data.decode('utf-8', 'replace').replace('\r\n', '\n').replace('\r', '\n')
        row.update(output=_DISPLAY_CONTROLS.sub('', text), trimmed=offset > 0,
                   at_limit=running and total >= MAX_LOG)
        if running and text and not row['at_limit']:
            try:
                info = self.log_path.stat(follow_symlinks=False)
                if (info.st_dev, info.st_ino) == self.log_id and info.st_size == total:
                    row['last_output_ms'] = max(0, (time.time_ns() - info.st_mtime_ns) // 1_000_000)
            except OSError:
                pass  # The display copy is still valid without a timestamp.
        return row

    def excerpt(self, head_end, total, failed, limit):
        """Return the raw offset, sample and focal byte to keep when space is tight."""
        size = _DIAGNOSTIC_WINDOW if failed else limit
        offset = max(head_end, total - size)
        tail_start = (self.outcome or {}).get('tail_start', MAX_LOG)
        if tail_start > MAX_LOG:
            offset = max(offset, tail_start)
        _, window = self.page(offset, min(size, total - offset))
        if failed:
            match = _DIAGNOSTIC.search(window) or _FAILURE_HEADER.search(window)
            if match:
                # Include nearby source/traceback lines without crowding out the diagnostic.
                before = window[max(0, match.start() - limit // 2):match.start()].splitlines(keepends=True)
                start = match.start() - sum(len(line) for line in before[-2:])
                lines = window[start:start + limit].splitlines(keepends=True)
                return offset + start, b''.join(lines[:3]), match.start() - start
        tail = b''.join(window[-limit:].splitlines(keepends=True)[-3:])
        return offset + len(window) - len(tail), tail, len(tail)


@dataclass(frozen=True)
class _FolderBudget:
    """Reserve the actual directory in every possible receipt before publication."""
    budget: object
    cwd: str

    def fits(self, result):
        return self.budget.fits(dict(result, cwd=self.cwd))


def _git_info(cwd, deadline):
    # Read just the checkout identity. Don't run status, filters, hooks or a
    # working-tree scan as a side effect of a source read. No provider env.
    timeout = min(.15, deadline - time.monotonic())
    if timeout <= 0:
        return None
    try:
        result = subprocess.run(
            ['/usr/bin/git', '--no-optional-locks', '--no-pager', 'rev-parse',
             '--show-toplevel', 'HEAD', '--abbrev-ref', 'HEAD'],
            cwd=cwd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            env=dict(PATH='/usr/bin', LC_ALL='C', GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL='/dev/null',
                     GIT_NO_LAZY_FETCH='1', GIT_TERMINAL_PROMPT='0'), timeout=timeout, check=True)
        root, head, branch = result.stdout.decode('utf-8').splitlines()
        if (Path(root).is_absolute() and cwd.is_relative_to(root) and len(branch) <= 256
                and re.fullmatch('[a-f0-9]{40}|[a-f0-9]{64}', head)):
            return dict(root=root, branch=None if branch == 'HEAD' else branch, commit=head)
    except (OSError, ValueError, subprocess.SubprocessError):
        pass  # Non-repositories and unavailable Git never change the tool outcome.
    return None


class HostSession:
    def __init__(self, owner, cid):
        self.owner, self.cid = owner, cid
        self.epoch = uuid4().hex
        self.logs = TemporaryDirectory(prefix='host-session-', dir=owner.state)
        self.commands = {}
        self.by_number = {}
        self.by_operation = {}
        self.running = {}
        self.waits = _WAIT_MS.copy()
        self.turn_id = None
        # A grant can span several turns. A new grant must never inherit them.
        self.turn_ids = set()
        self.files = owner.source_files(owner.root)

    def bind_turn(self, turn_id):
        self.turn_id = turn_id
        self.turn_ids.add(turn_id)
        self.files.clear_reads()

    def check(self):
        if self.owner.sessions.get(self.cid) is not self:
            raise Failure('host_disabled', 'This host Development session ended. No further host operations are allowed.')

    def _folder(self, args):
        try:
            cwd = (self.owner.root / args.get('cwd', '.')).resolve(strict=True)
            if cwd.is_dir() and os.access(cwd, os.X_OK):
                str(cwd).encode('utf-8')
                return cwd
        except (OSError, ValueError, RuntimeError):
            pass
        raise Failure('host_cwd', 'Use an existing accessible directory.')

    def _source_files(self, args):
        cwd = self._folder(args)
        if '.git' in cwd.parts or '.git' in Path(args.get('cwd', '.')).parts:
            raise Failure('source_path', 'Choose a source folder outside Git metadata.')
        try:
            return self.files.at(cwd)
        except OSError:
            raise Failure('host_cwd', 'The selected source folder is unavailable.') from None

    def preflight(self, name, args, *, edit_paths=None):
        self.check()
        if name in SOURCE_TOOLS:
            files = self._source_files(args)
            files.preflight(name, args, edit_paths=edit_paths)
            return files
        if name == 'exec':
            return self._folder(args)
        if name == 'process':
            cmd = self.commands.get(args['handle'])
            if cmd is None:
                raise Failure('host_handle', 'Unknown handle in this Development session.')
            if args.get('offset', 0):
                cmd.page(args['offset'], 0)
            return cmd.cwd

    def visible_jobs(self, turn_id):
        # Piggyback on existing foreground progress. Never open a log or send
        # tool handles, arguments or output with the transcript.
        if self.turn_id != turn_id:
            return []
        cutoff = time.monotonic() - _INSPECT_AFTER
        return [dict(number=c.number, workload=c.workload) for c in self.running.values()
                if c.turn_id == turn_id and c.started <= cutoff and c.guard is not None and c.guard.poll() is None]

    def inspect_output(self, turn_id, numbers):
        self.check()
        if (not 1 <= len(numbers) <= MAX_RUNNING or any(type(n) is not int for n in numbers)
                or len(set(numbers)) != len(numbers)):
            raise Failure('invalid_request', 'Choose up to four distinct commands.')
        jobs = [self.by_number.get(n) for n in numbers]
        if any(c is None or c.turn_id != turn_id for c in jobs):
            raise Failure('host_changed', 'This command is unavailable.')
        # Pin the jobs chosen at click time, including their final receipts.
        # Do not follow unrelated launches or advance any model read cursor.
        return [c.display(self._status(c)) for c in jobs]

    def describe_command(self, turn_id, item):
        # A number can be recycled in another grant. Only an exact launch in
        # this session can be linked to live output. No log read on expansion.
        self.check()
        cmd = self.by_operation.get((turn_id, item['ordinal']))
        if not cmd:
            return
        observed = self._status(cmd)
        item.update(job=dict(number=cmd.number, workload=cmd.workload), number=cmd.number,
                    command_status=observed['status'], workload=cmd.workload)
        if cmd.hint:
            item['command_hint'] = cmd.hint
        if (code := observed['exit_code']) is not None:
            item['exit_code' if code >= 0 else 'signal'] = abs(code)
        if observed['status'] == 'running':
            item['elapsed_ms'] = max(0, int((time.monotonic() - cmd.started) * 1000))
        elif 'duration_ms' in observed:
            item['elapsed_ms'] = observed['duration_ms']

    async def close(self):
        for c in self.running.values():
            c.stop()
        while any(c.status()['status'] == 'running' for c in self.running.values()):
            await asyncio.sleep(.02)
        self.running.clear()
        self.commands.clear()
        self.by_number.clear()
        self.by_operation.clear()
        self.turn_ids.clear()
        self.logs.cleanup()

    async def operation(self, name, args, allowance, budget, deadline, *, image_input=False, timing=None, prepared=None,
                        ordinal=None):
        self.check()
        try:
            if name in SOURCE_TOOLS:
                files = self._source_files(args)
                cwd = files.root
                if prepared is not None and files.location != prepared.location:
                    return dict(status='not_executed', reason='host_cwd')
            else:
                cwd = self.preflight(name, args)
                if prepared is not None and cwd != prepared:
                    return dict(status='not_executed', reason='host_cwd')
        except Failure as error:
            if error.code == 'host_cwd':
                return dict(status='not_executed', reason=error.code)
            if error.code == 'source_path':
                return dict(status='rejected', reason=error.code, recovery=error.detail)
            raise

        located = _FolderBudget(budget, str(cwd))
        if name in SOURCE_TOOLS:
            def authorize():
                self.check()
                if deadline <= time.monotonic():
                    raise Failure('turn_deadline', 'The turn deadline expired.')
                if self._source_files(args).location != files.location:
                    raise Failure('host_cwd', 'The selected source folder changed.')
            if deadline <= time.monotonic():
                return dict(status='not_executed', reason='turn_deadline')
            try:
                if name == 'get_media':
                    result = self._media(files, args, located, image_input)
                elif name == 'patch_source':
                    result = await files.patch(args, located, authorize)
                else:
                    result = files.operation(name, args, located, authorize)
            except PatchCancelled as stop:
                stop.receipt['cwd'] = str(cwd)
                raise
            except Failure as error:
                if error.code == 'host_disabled':
                    raise
                result = dict(status='rejected', reason=error.code, recovery=error.detail)
        else:
            # The fixed starting folder already travels in the system message.
            # Never displace a handle or diagnostic just to echo that default.
            shell_budget = budget if cwd == self.owner.root else located
            result = await self._shell(name, args, cwd, allowance, shell_budget, deadline, timing, ordinal)

        # The whole parallel batch shares one directory. A process page always
        # refers to its original launch, even if the directory no longer exists.
        if not located.fits(result):
            return result  # A refusal or a tight page from the known default.
        result = dict(result, cwd=str(cwd))
        if name != 'process' and result['status'] in ('complete', 'page', 'committed', 'unchanged'):
            git = _git_info(cwd, deadline)
            if git and budget.fits(dict(result, git=git)):
                result['git'] = git
        return result

    def _media(self, files, args, budget, image_input):
        from ..core.vision import HOST_IMAGE
        image = files.image(args)
        self.check()
        result = dict(domain='host', encoding=HOST_IMAGE, status='complete', path=args['path'],
                      source={k: v for k, v in image.items() if k != 'data'}, visual_status='reference')
        if args.get('mode', 'view') == 'view':
            if image_input:
                view = dict(result, visual_status='included', visual_inputs=[image])
                if budget.fits(view):
                    return view
            result.update(visual_status='not_included', reason='insufficient_result_capacity'
                          if image_input else 'model_image_input_unavailable')
        return result if budget.fits(result) else dict(status='not_delivered', reason='insufficient_result_capacity')

    async def _shell(self, name, args, cwd, allowance, budget, deadline, timing, ordinal):
        batch = 'commands' in args
        if name == 'exec':
            commands = args['commands'] if batch else [args['command']]
            handles = [uuid4().hex for _ in commands]
        else:
            handles = [args['handle']]

        def response(rows):
            return dict(domain='host', status='complete', results=rows) if batch else rows[0]

        # Reserve a recoverable receipt for EVERY job before any effect. Fit
        # later output against the real, escaped envelope including its siblings.
        rows = [dict(domain='host', handle=h, status='output_unavailable', reason='insufficient_result_capacity',
                     command_status='not_started', exit_code=-999999) for h in handles]
        envelopes = [dict(domain='host', handle=h, status='complete', command_status='completed', exit_code=-999999,
                          offset=args.get('offset', 0), next_offset=MAX_LOG, total_bytes=MAX_LOG, output='') for h in handles]
        if not budget.fits(response(envelopes)) or not budget.fits(response(rows)):
            return dict(status='not_executed', reason='insufficient_result_capacity')
        if name == 'exec':
            self.running = {key: c for key, c in self.running.items() if self._status(c)['status'] == 'running'}
            if len(self.running) + len(handles) > MAX_RUNNING:
                refusal = dict(status='not_executed', reason='host_running_limit')
                details = dict(refusal, running_handles=list(self.running),
                               recovery='Not enough free command slots. Wait for a running handle with process.')
                return details if budget.fits(details) else refusal
            # No await between checking the grant/slots and registering the jobs.
            # OS launches are not atomic. A failed launch gets its own receipt.
            for i, (handle, command) in enumerate(zip(handles, commands)):
                if deadline <= time.monotonic():
                    rows[i] = dict(status='not_executed', reason='turn_deadline')
                else:
                    try:
                        self._start(handle, command, cwd, deadline)
                        if self.turn_id and ordinal is not None:
                            self.by_operation[self.turn_id, ordinal + i] = self.commands[handle]
                    except OSError:
                        rows[i] = dict(status='not_executed', reason='host_spawn_failed')
        elif args['action'] == 'stop':
            self.commands[handles[0]].stop()

        jobs = [self.commands[h] for h in handles if h in self.commands]
        if not jobs:
            return response(rows)
        wait = self._wait_ms(args, jobs)
        wait_start = time.monotonic()
        end = min(deadline, wait_start + wait / 1000)
        while any(self._status(c)['status'] == 'running' for c in jobs) and time.monotonic() < end:
            await asyncio.sleep(min(.05, max(0, end - time.monotonic())))
            self.check()
        if timing is not None:
            timing.update(requested_wait_ms=args.get('wait_ms'),
                          effective_wait_ms=max(0, round((end - wait_start) * 1000)),
                          waited_ms=round((time.monotonic() - wait_start) * 1000))
            if batch:
                timing['commands'] = [{} for _ in handles]
        remaining = min(allowance, _COMPLETED_INLINE)
        for i, handle in enumerate(handles):
            cmd = self.commands.get(handle)
            if cmd is None:
                continue
            observed = self._status(cmd)
            part = timing['commands'][i] if timing is not None and batch else timing
            if part is not None:
                part.update(command_number=cmd.number, command_duration_ms=observed.get('duration_ms'),
                            workload=cmd.workload)

            def fits(row):
                return budget.fits(response(rows[:i] + [row] + rows[i+1:]))

            # Keep a preview share for subsequent jobs, not four full pages.
            later = len(handles) - i - 1
            reserve = min(_PREVIEW_HEAD + _PREVIEW_EXCERPT, remaining // (later + 1))
            row, used = self._output(cmd, rows[i], observed, args, remaining - later * reserve, fits, part)
            rows[i] = row
            remaining -= used
        return response(rows)

    def _start(self, handle, command, cwd, deadline):
        log_path = Path(self.logs.name) / (handle + '.log')
        with log_path.open('xb', buffering=0) as log:
            info = os.fstat(log.fileno())
            started = time.monotonic()
            guard = subprocess.Popen([sys.executable, '-I', '-S', '-B', str(_HELPER), command,
                                      str(deadline), str(log.fileno()), str(MAX_LOG), str(_DIAGNOSTIC_WINDOW)],
                                     cwd=cwd, env={k: v for k, v in os.environ.items() if k in _ENV},
                                     stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                     pass_fds=(log.fileno(),), start_new_session=True)
        cmd = Command(guard, log_path, (info.st_dev, info.st_ino), cwd, number=len(self.commands) + 1,
                      workload=_workload(command), turn_id=self.turn_id, started=started, hint=_command_hint(command))
        self.by_number[cmd.number] = cmd
        self.commands[handle] = cmd
        self.running[handle] = cmd

    def _status(self, cmd):
        fresh = cmd.outcome is None
        result = cmd.status()
        if fresh and result['status'] == 'completed' and 'duration_ms' in result:
            # A slow completion increases patience for its class. Decay once
            # per finished job, not on subsequent reads of the same handle.
            key = cmd.workload
            estimate = result['duration_ms'] * 3 // 2 + 500
            self.waits[key] = min(60000, max(_WAIT_MS[key], self.waits[key] * 3 // 4, estimate))
        return result

    def _wait_ms(self, args, jobs):
        if 'wait_ms' in args:
            return args['wait_ms']
        if args.get('action') == 'read':
            return 0
        if args.get('action') == 'stop':
            return 10000
        delay = max(self.waits[c.workload] for c in jobs)
        return max(10000, delay) if args.get('action') == 'wait' else delay

    @staticmethod
    def _output(cmd, compact, observed, args, allowance, fits, timing):
        offset = args.get('offset', 0)
        handle = compact['handle']
        result = dict(domain='host', handle=handle, status='complete', offset=offset)
        result.update(command_status=observed['status'], exit_code=observed['exit_code'])
        tail_start = observed.get('tail_start', MAX_LOG)
        if tail_start > MAX_LOG:
            result['omitted_range'] = [MAX_LOG, tail_start]
        excerpt = b''
        try:
            automatic = args.get('action') != 'read' and 'offset' not in args and 'max_bytes' not in args
            limit = _COMPLETED_INLINE if automatic and observed['status'] == 'completed' else _DEFAULT_PAGE
            total, data = cmd.page(offset, min(args.get('max_bytes', limit), allowance))
            # A large result may still exceed the remaining context after escaping.
            # Keep the diagnostic preview in that case, without advancing past unseen bytes.
            if automatic and total > _DEFAULT_PAGE and (len(data) < total or not fits(
                    dict(result, total_bytes=total, next_offset=None, output=data.decode('utf-8', 'replace')))):
                data = b''.join(data[:_PREVIEW_HEAD].splitlines(keepends=True)[:2])
                limit = min(_PREVIEW_EXCERPT, allowance - len(data))
                if observed['status'] != 'running' and limit > 0:
                    failed = observed['status'] == 'completed' and observed['exit_code'] not in (None, 0)
                    excerpt_offset, excerpt, focus = cmd.excerpt(len(data), total, failed, limit)
        except Failure as error:
            # Execution already has a handle and an outcome even if its output was removed.
            return dict(domain='host', handle=handle, status='output_unavailable', reason=error.code,
                        command_status=observed['status'], exit_code=observed['exit_code']), 0
        while True:
            nxt = offset + len(data)
            if MAX_LOG <= nxt < tail_start:
                nxt = tail_start
            result.update(total_bytes=total, output=data.decode('utf-8', 'replace'),
                          next_offset=nxt if nxt < total or result['command_status'] == 'running' else None)
            # The cursor skips only an explicitly reported gap. The excerpt
            # has its own offset and never advances the contiguous page.
            if excerpt:
                result['excerpt'] = dict(offset=excerpt_offset, output=excerpt.decode('utf-8', 'replace'))
            if fits(result) and (data or nxt != offset or offset == total):
                if timing is not None:
                    timing.update(output_bytes=len(data), excerpt_bytes=len(excerpt),
                                  excerpt_offset=excerpt_offset if excerpt else None)
                return result, len(data) + len(excerpt)
            if not (data or excerpt):
                return dict(compact, command_status=observed['status'], exit_code=observed['exit_code']), 0
            if excerpt:
                del result['excerpt']
                width = len(excerpt) // 2
                # Keep the diagnostic in view, or the end of a successful log.
                start = min(max(0, focus - width // 4), len(excerpt) - width)
                excerpt = excerpt[start:start + width] if width >= 32 else b''
                excerpt_offset += start
                focus -= start
            else:
                data = data[:len(data)//2]


class HostDevelopment:
    def __init__(self, root, state, *, source_files):
        if sys.platform != 'linux' or not Path(root).is_absolute() or not Path(root).is_dir():
            raise ValueError('Host Development requires an existing absolute Linux working folder.')
        self.root, self.state = Path(root).resolve(strict=True), Path(state)
        self.source_files = source_files
        self.sessions = {}
        self.revision = uuid4().hex

    @property
    def running(self):
        """Whether any command is still running, including one that outlived its reply."""
        return any(c.guard is not None and c.guard.poll() is None
                   for session in self.sessions.values() for c in session.running.values())

    def enable(self, cid):
        if cid not in self.sessions:
            if self.sessions:
                raise Failure('host_busy', 'End Host Development in the other conversation first.')
            self.sessions[cid] = HostSession(self, cid)
            self.revision = uuid4().hex
        return self.sessions[cid]

    async def revoke(self, cid):
        session = self.sessions.pop(cid, None)
        if session is not None:
            self.revision = uuid4().hex
            await session.close()

    async def close(self):
        for cid in list(self.sessions):
            await self.revoke(cid)
