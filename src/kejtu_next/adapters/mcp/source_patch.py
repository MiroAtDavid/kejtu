"""Bounded, ordered publication for the opted-in Linux host source editor."""
import asyncio
import ctypes
from dataclasses import dataclass, field
import errno
import hashlib
import os
from pathlib import Path
from uuid import uuid4

from ...core.host_development import PatchCancelled
from ...core.records import Failure
from .code_files import validate_text, version, write_stage


@dataclass
class Target:
    path: str
    parent: os.stat_result
    original: os.stat_result | None
    digest: str | None
    body: bytes | None  # None is a checked no-op, not an empty file.
    covered: list[tuple[int, int]] = field(default_factory=list)
    stage: str = field(default_factory=lambda: '.kejtu-edit-' + uuid4().hex)
    attempted: bool = False


def _missing(parent, leaf):
    try:
        os.stat(leaf, dir_fd=parent, follow_symlinks=False)
    except FileNotFoundError:
        return
    raise Failure('source_exists', 'The create target is already occupied.')


def _prepare(files, items):
    plans, seen, originals = [], set(), set()
    for index, item in enumerate(items, 1):
        path = files.root / item['path']
        try:
            with files._open(files.root, path.parent, directory=True) as (parent, info):
                identity = (info.st_dev, info.st_ino, path.name)
                if identity in seen:
                    raise Failure('source_edit_batch', 'Two entries identify the same target.')
                seen.add(identity)
                original = digest = None
                covered = []
                if 'content' in item:
                    _missing(parent, path.name)  # includes dangling symlinks
                    if not os.access('.', os.W_OK | os.X_OK, dir_fd=parent):
                        raise Failure('source_read_only', 'The parent directory is not writable.')
                    body = item['content'].encode('utf-8')
                    validate_text(body)
                else:
                    raw, original, digest = files._original(path)
                    inode = (original.st_dev, original.st_ino)
                    if inode in originals:
                        raise Failure('source_edit_batch', 'Two entries identify the same original file.')
                    originals.add(inode)
                    body, _, _, covered = files._checked_edit(item, path, raw, original, digest)
                    if body == raw:
                        body = None
                plans.append(Target(item['path'], info, original, digest, body, covered))
        except Failure as error:
            raise Failure(error.code, f'File {index}: {error.detail}') from None
    return plans


# Linux renameat2 flags. NOREPLACE never clobbers a racing create. EXCHANGE
# leaves the displaced inode at a known sibling, even if a different writer
# wins the last stat/rename race. Do not emulate either with check + replace.
_NOREPLACE, _EXCHANGE = 1, 2


def _rename(parent, source, dest, flag):
    try:
        rename = ctypes.CDLL(None, use_errno=True).renameat2
    except AttributeError:
        raise Failure('source_rename_unavailable', 'Checked Linux rename is unavailable.') from None
    rename.argtypes = (ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint)
    rename.restype = ctypes.c_int
    if rename(parent, os.fsencode(source), parent, os.fsencode(dest), flag) != 0:
        code = ctypes.get_errno()
        if code in (errno.ENOSYS, errno.EOPNOTSUPP, errno.EINVAL):
            raise Failure('source_rename_unavailable', 'Checked rename is not supported for this target.')
        raise OSError(code, os.strerror(code))


def _check_leaf(parent, leaf, plan):
    if plan.original is None:
        _missing(parent, leaf)
    elif version(os.stat(leaf, dir_fd=parent, follow_symlinks=False)) != version(plan.original):
        raise Failure('source_changed', 'The edit target changed before publication.')


def _renamed_version(info):
    # Moving a name changes ctime; the rest of the original must still match.
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns,
            info.st_uid, info.st_gid, info.st_mode, info.st_nlink)


def _publish(files, plan, authorize):
    path = files.root / plan.path
    with files._open(files.root, path.parent, directory=True) as (parent, parent_info):
        if not os.path.samestat(plan.parent, parent_info):
            raise Failure('source_changed', 'The parent directory changed.')
        _check_leaf(parent, path.name, plan)
        if plan.body is None:
            return
        fd = os.open(plan.stage, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600, dir_fd=parent)
        owned_stage = os.fstat(fd)
        renamed = False
        try:
            staged = write_stage(files, files.root, path, plan.original, plan.body, fd)
            with files._open(files.root, path.parent, directory=True) as (_, current):
                if not os.path.samestat(current, parent_info):
                    raise Failure('source_changed', 'The parent directory changed.')
            _check_leaf(parent, path.name, plan)
            if version(os.stat(plan.stage, dir_fd=parent, follow_symlinks=False)) != version(staged):
                raise Failure('source_changed', 'The staged file changed.')
            authorize()
            plan.attempted = True
            try:
                _rename(parent, plan.stage, path.name, _NOREPLACE if plan.original is None else _EXCHANGE)
            except Failure:  # no checked rename available, no effect
                plan.attempted = False
                raise
            except (FileExistsError, FileNotFoundError):
                plan.attempted = False
                raise Failure('source_changed', 'The target changed at publication.') from None
            renamed = True
            installed, current, _ = files._original(path)
            if _renamed_version(current) != _renamed_version(staged) or installed != plan.body:
                raise Failure('source_changed', 'The published file could not be verified.')
            if plan.original is not None:
                # An editor may still have the original open for writing. Verify
                # what was displaced, but leave that inode named even on success:
                # a buffered save can land after this method or this grant ends.
                _, old, digest = files._original(path.with_name(plan.stage))
                if _renamed_version(old) != _renamed_version(plan.original) or digest != plan.digest:
                    raise Failure('source_displaced', 'A concurrent revision was displaced; inspect the retained sibling.')
                if version(os.stat(plan.stage, dir_fd=parent, follow_symlinks=False)) != version(old):
                    raise Failure('source_displaced', 'The displaced revision changed; inspect the retained sibling.')
            os.fsync(parent)
        finally:
            # An ambiguous exchange may also have displaced a live original.
            # Only clean our unpublished stage when no exchange can have landed.
            if not renamed and not (plan.original is not None and plan.attempted):
                try:
                    leftover = os.stat(plan.stage, dir_fd=parent, follow_symlinks=False)
                except FileNotFoundError:
                    pass
                else:
                    if os.path.samestat(leftover, owned_stage):
                        os.unlink(plan.stage, dir_fd=parent)


def _receipt(plans, completed, reason=None, uncertain=False):
    rows = []
    for index, plan in enumerate(plans):
        status = ('unchanged' if plan.body is None else 'applied') if index < completed else 'not_applied'
        row = dict(path=plan.path, status=status)
        if reason is None and plan.original is not None:
            row['sha256'] = hashlib.sha256(plan.body).hexdigest() if plan.body is not None else plan.digest
        if index == completed and uncertain:
            row['status'] = 'unconfirmed'
        if row['status'] in ('applied', 'unconfirmed') and plan.original is not None:
            row['check_also'] = str(Path(plan.path).with_name(plan.stage))
        rows.append(row)
    applied = any(row['status'] == 'applied' for row in rows)
    if reason is None:
        return dict(status='committed' if applied else 'unchanged', files=rows)
    return dict(status='unconfirmed' if uncertain else 'partial' if applied else 'not_executed',
                reason=reason, files=rows)


async def apply_patch(files, args, budget, authorize):
    files.preflight('patch_source', args)
    plans = _prepare(files, args['files'])
    success = _receipt(plans, len(plans))
    # Fit the *actual* finite set of possible receipts, including escaped paths,
    # before the first write. Token budgets need not be monotone in byte length.
    refused = dict(status='not_executed', reason='insufficient_result_capacity')
    if not budget.fits(success):
        return refused
    for index, plan in enumerate(plans):
        reasons = ['stopped', 'target_unavailable']
        if plan.body is not None:
            reasons.extend(('source_rename_unavailable', 'source_save'))
        if any(not budget.fits(_receipt(plans, index, why, uncertain=(why == 'source_save'))) for why in reasons):
            return refused
    for index, plan in enumerate(plans):
        try:
            # Only yield between publications. No orphaned writer continues after Stop.
            await asyncio.sleep(0)
            authorize()
            _publish(files, plan, authorize)
        except asyncio.CancelledError:
            raise PatchCancelled(_receipt(plans, index, 'stopped')) from None
        except (Failure, OSError) as error:
            if plan.attempted:
                return _receipt(plans, index, 'source_save', uncertain=True)
            reason = 'target_unavailable'
            if isinstance(error, Failure):
                if error.code in ('host_disabled', 'turn_deadline'):
                    reason = 'stopped'
                elif error.code == 'source_rename_unavailable':
                    reason = error.code
            return _receipt(plans, index, reason)
        finally:
            if plan.attempted:
                files.reads.pop(files.key(plan.path, plan.digest), None)
    # Only a wholly verified patch can transfer coverage. Early returns and
    # cancellation leave every published file requiring a fresh read.
    for plan, row in zip(plans, success['files']):
        if plan.attempted and plan.covered:
            files.reads[files.key(plan.path, row['sha256'])] = plan.covered
    return success
