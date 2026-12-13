"""One fixed, offline coding job for an explicitly enabled development fake."""
import asyncio
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from ..core.records import Reply
from .coding_snapshot import snapshot

PROMPT = 'Run the simulated coding worker'
_INITIAL = "GREETING = 'Hello, sandbox.'\n"
_EDIT = "GREETING = 'Hello, worker!'\n"
# Approved check lives here, not in the patch. Parse the fixture as data rather
# than importing or executing anything that came back from the worker.
_CHECK = '''
import ast
from pathlib import Path
import unittest

class GreetingCheck(unittest.TestCase):
    def test_default_greeting(self):
        assignment, = ast.parse(Path('greeting.py').read_bytes()).body
        self.assertIsInstance(assignment, ast.Assign)
        target, = assignment.targets
        self.assertEqual(target.id, 'GREETING')
        self.assertEqual(ast.literal_eval(assignment.value), 'Hello, worker!')

unittest.main()
'''


@dataclass(frozen=True)
class Assignment:
    conversation_id: str
    turn_id: str
    project_id: str
    baseline_commit: str


@dataclass(frozen=True)
class Revision:
    assignment: Assignment
    tree: str
    patch_sha256: str


@dataclass(frozen=True)
class Review:
    revision: Revision
    exit_code: int
    output: str


def _git(cwd, env, *args, data=b''):
    return subprocess.run(['/usr/bin/git', *args], cwd=cwd, env=env, input=data,
                          capture_output=True, check=True, timeout=5).stdout


def _head(cwd, env):
    return _git(cwd, env, 'rev-parse', 'HEAD').decode('ascii').strip()


def _clone(seed, dest, env):
    _git(seed, env, 'clone', '--quiet', '--no-hardlinks', str(seed), str(dest))
    # Do not leave the disposable participant with a remote pointing to the seed.
    _git(dest, env, 'remote', 'remove', 'origin')


def _review(checkout, env, revision, patch):
    if _head(checkout, env) != revision.assignment.baseline_commit:
        return None
    _git(checkout, env, 'apply', '--check', '--index', '-', data=patch)
    _git(checkout, env, 'apply', '--index', '-', data=patch)
    replayed = _git(checkout, env, 'write-tree').decode('ascii').strip()
    if replayed != revision.tree:
        return None
    before = _git(checkout, env, 'status', '--porcelain', '--untracked-files=all')
    if before != b'M  greeting.py\n':
        return None  # The fixed fixture scope; also require an unchanged worktree versus the index.
    checked = subprocess.run([sys.executable, '-I', '-B', '-c', _CHECK, '-v'], cwd=checkout, env=env,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=5)
    if (_git(checkout, env, 'write-tree').decode('ascii').strip() != replayed
            or _git(checkout, env, 'status', '--porcelain', '--untracked-files=all') != before):
        return None
    return Review(Revision(revision.assignment, replayed, sha256(patch).hexdigest()),
                  checked.returncode, checked.stdout.decode('utf-8'))


def _result(revision, patch, review):
    if sha256(patch).hexdigest() != revision.patch_sha256:
        return '**Unverified** — the returned patch bytes do not match the reported digest.'
    if review is None:
        verdict = '**Unverified** — no independent review evidence came back.'
    elif review.revision != revision:
        verdict = '**Unverified** — the review belongs to a different assignment or revision.'
    elif type(review.exit_code) is not int or not isinstance(review.output, str) or not review.output.strip():
        verdict = '**Unverified** — the reviewer did not return a complete test result.'
    elif review.exit_code < 0:
        verdict = '**Unverified** — the independent check was interrupted.'
    elif review.exit_code != 0:
        verdict = f'**Failed** — the independent test failed (exit {review.exit_code}).'
    else:
        verdict = '**Verified in the simulation** — the independent test passed (exit 0).'
    answer = (f'{verdict}\n\n'
              f'- Baseline commit: `{revision.assignment.baseline_commit}`\n'
              f'- Result tree: `{revision.tree}`\n'
              f'- Patch SHA-256: `{revision.patch_sha256}`\n\n'
              'Exact simulated worker patch:\n\n'
              f'```diff\n{patch.decode("ascii")}```\n')
    if review is not None and review.revision == revision and isinstance(review.output, str) and review.output.strip():
        answer += '\nIndependent reviewer output:\n\n```text\n' + review.output + '```\n'
    return answer


def _run(state_dir, conversation_id, turn_id, project_id):
    with TemporaryDirectory(prefix='worker-demo-', dir=state_dir) as folder:
        root = Path(folder)
        env = dict(PATH='/usr/bin:/bin', HOME=folder, LC_ALL='C', GIT_CONFIG_NOSYSTEM='1',
                   GIT_CONFIG_GLOBAL='/dev/null', GIT_ATTR_NOSYSTEM='1', GIT_OPTIONAL_LOCKS='0',
                   GIT_AUTHOR_DATE='2026-01-01T00:00:00Z', GIT_COMMITTER_DATE='2026-01-01T00:00:00Z')
        seed, worker, reviewer = (root / name for name in ('seed', 'worker', 'reviewer'))
        seed.mkdir()
        _git(seed, env, 'init', '--quiet', '--template=', '--object-format=sha1', '-b', 'fixture')
        (seed / 'greeting.py').write_text(_INITIAL, encoding='ascii')
        _git(seed, env, 'add', '--', 'greeting.py')
        _git(seed, env, '-c', 'user.name=Fixture', '-c', 'user.email=fixture@localhost',
             'commit', '-qm', 'Baseline')
        assignment = Assignment(conversation_id, turn_id, project_id, _head(seed, env))
        _clone(seed, worker, env)
        if _head(worker, env) != assignment.baseline_commit:
            return '**Unverified** — the worker checkout did not match the assigned baseline.'
        baseline = snapshot(worker)
        (worker / 'greeting.py').write_text(_EDIT, encoding='ascii')
        tree, patch = snapshot(worker, baseline).split(b'\n', 1)
        if not patch:
            return '**Unverified** — the simulated worker returned no patch.'
        revision = Revision(assignment, tree.decode('ascii'), sha256(patch).hexdigest())
        try:
            _clone(seed, reviewer, env)
            review = _review(reviewer, env, revision, patch)
        except (OSError, subprocess.SubprocessError, ValueError):
            review = None
        return _result(revision, patch, review)


def for_store(store, state_dir):
    state_dir = state_dir.resolve()

    async def respond(turn):
        if turn.user.strip() != PROMPT:
            return None
        link = store.planner.conversation_project(turn.conversation_id)
        if not link['available'] or not store.planner.settings()['settings']['university_enabled']:
            answer = 'Open a project chat to run the simulated coding worker. Nothing was dispatched.'
        else:
            try:
                answer = await asyncio.to_thread(_run, state_dir, turn.conversation_id, turn.id, link['project_id'])
            except (OSError, subprocess.SubprocessError, ValueError):
                answer = '**Unverified** — the fixed fixture did not produce usable patch evidence.'
            current = store.planner.conversation_project(turn.conversation_id)
            if (not current['available'] or current['revision'] != link['revision']
                    or not store.planner.settings()['settings']['university_enabled']):
                answer = '**Unverified** — the originating project link changed during the simulation.'
        return Reply(answer, 'stop', output_tokens=max(1, len(answer.encode('utf-8')) // 4))

    return respond
