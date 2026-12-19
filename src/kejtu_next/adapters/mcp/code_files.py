"""User-initiated, compare-before-save edits to an existing project text file."""
import base64
from contextlib import contextmanager
from pathlib import Path
import sys
import hashlib
import os
import re
import stat
import time
import uuid

from ...core.host_development import MAX_TEXT_BYTES
from ...core.records import Failure

MAX_FILE_BYTES = 32 * 1024 * 1024
CODE_SUFFIXES = frozenset((
    '.py', '.pyi', '.js', '.jsx', '.mjs', '.cjs', '.ts', '.tsx', '.svelte',
    '.json', '.yaml', '.yml', '.toml', '.sh', '.bash', '.zsh', '.css', '.html',
    '.htm', '.rs', '.go', '.c', '.h', '.cpp', '.hpp', '.java', '.sql', '.r', '.txt',
))


def validate_text(raw):
    if len(raw) > MAX_TEXT_BYTES:
        raise Failure('material_size', 'The text editor supports files up to 2 MiB.')
    try:
        raw.decode('utf-8')
    except UnicodeError:
        raise Failure('material_encoding', 'Choose a UTF-8 text file.') from None
    if b'\0' in raw:
        raise Failure('material_encoding', 'This file contains binary data.')


def changed():
    return Failure('material_changed', 'The file changed on disk. Your draft is still open. Reload to use the disk version.')


def version(info):
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns, info.st_mode, info.st_nlink)


def write_stage(materials, root, target, original, raw, fd):
    with os.fdopen(fd, 'wb') as out:
        out.write(raw)
        out.flush()
        if original is not None and os.name != 'nt':
            if os.fstat(fd).st_gid != original.st_gid:
                os.fchown(fd, -1, original.st_gid)
            os.fchmod(fd, stat.S_IMODE(original.st_mode))
            # Preserve user metadata and access ACLs of the original.
            with materials._open(root, target) as (source, current):
                if version(current) != version(original):
                    raise changed()
                if hasattr(os, 'listxattr'):
                    for name in os.listxattr(source):
                        if name.startswith('user.') or name == 'system.posix_acl_access':
                            os.setxattr(fd, name, os.getxattr(source, name))
        os.fsync(fd)
        return os.fstat(fd)


def replace_checked(materials, root, target, original, raw, authorize):
    # Stage independently of the original. A short write or interruption before
    # publication leaves the original intact. Unix operations use a held parent.
    with materials._open(root, target.parent, directory=True) as (parent, parent_info):
        windows = os.name == 'nt'
        directory = {} if windows else {'dir_fd': parent}
        temporary = '.kejtu-edit-' + uuid.uuid4().hex
        stage = target.parent / temporary if windows else temporary
        leaf = target if windows else target.name
        fd = os.open(stage, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, 'O_BINARY', 0), 0o600, **directory)
        published = False
        try:
            staged = write_stage(materials, root, target, original, raw, fd)
            authorize()
            current = os.stat(leaf, follow_symlinks=False, **directory)
            if version(current) != version(original) or not os.path.samestat(target.parent.stat(), parent_info):
                raise changed()
            check = os.stat(stage, follow_symlinks=False, **directory)
            if not os.path.samestat(check, staged) or check.st_size != staged.st_size or check.st_nlink != 1:
                raise changed()
            if windows:
                # ReplaceFile preserves the existing file's ACL and attributes.
                import ctypes
                replace = ctypes.WinDLL('kernel32', use_last_error=True).ReplaceFileW
                replace.argtypes = [ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_uint32,
                                    ctypes.c_void_p, ctypes.c_void_p]
                if not replace(str(target), str(stage), None, 0, None, None):
                    raise ctypes.WinError(ctypes.get_last_error())
            else:
                os.replace(stage, leaf, src_dir_fd=parent, dst_dir_fd=parent)
            published = True
            if not windows:
                os.fsync(parent)
        finally:
            if not published:
                try:
                    os.unlink(stage, **directory)
                except FileNotFoundError:
                    pass


class ProjectFiles:
    """Read originals through held directories without following path links."""
    @staticmethod
    def writable_original(target, info):
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_mode & (stat.S_ISUID | stat.S_ISGID):
            return False
        if os.name != 'nt' and (info.st_uid != os.geteuid()
                or (hasattr(os, 'listxattr') and 'security.capability' in os.listxattr(target, follow_symlinks=False))):
            return False
        return os.access(target, os.W_OK) and os.access(target.parent, os.W_OK)

    @contextmanager
    def _open(self,root,target,*,directory=False):
        """Open originals without following links; directory policy is platform-specific."""
        if sys.platform == 'win32':
            from ..safe_files import open_regular
            try:
                if directory:
                    from ..safe_files import held_windows_directory
                    with held_windows_directory(target):
                        yield target, target.stat(follow_symlinks=False)
                else:
                    with open_regular(target) as source:
                        info=os.fstat(source.fileno())
                        if info.st_nlink != 1: raise OSError('Multiply linked file is not shared.')
                        yield source.fileno(),info
            except OSError:
                raise Failure('material_unavailable','The selected path is unavailable or changed. Check the path and read it again.') from None
            return
        descriptors=[]
        try:
            fd=os.open('/',os.O_RDONLY|os.O_DIRECTORY)
            descriptors.append(fd)
            parts=target.parts[1:]
            for index,part in enumerate(parts):
                flags=os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK
                if index<len(parts)-1 or directory:flags|=os.O_DIRECTORY
                fd=os.open(part,flags,dir_fd=fd)
                descriptors.append(fd)
            info=os.fstat(fd)
            if not (stat.S_ISDIR(info.st_mode) if directory else stat.S_ISREG(info.st_mode)):
                raise Failure('material_type','Choose a regular file or directory.')
            yield fd,info
        except OSError:
            raise Failure('material_unavailable','The selected path is unavailable or changed. Check the path and read it again.') from None
        finally:
            for descriptor in reversed(descriptors):os.close(descriptor)

    def _read(self,root,target,*,maximum=MAX_FILE_BYTES):
        with self._open(root,target) as (fd,before):
            if before.st_size>maximum:
                raise Failure('material_size',f'Choose a file within the {maximum // (1024 * 1024)} MiB read limit.')
            chunks=[];size=0
            while True:
                chunk=os.read(fd,min(65536,maximum+1-size))
                if not chunk:break
                chunks.append(chunk);size+=len(chunk)
                if size>maximum:
                    raise Failure('material_size','The file grew beyond the local-reader size limit.')
            after=os.fstat(fd)
            if (before.st_ino,before.st_size,before.st_mtime_ns)!=(after.st_ino,after.st_size,after.st_mtime_ns):
                raise Failure('material_changed','The file changed during reading; refresh before continuing.')
        return b''.join(chunks),before



class CodingFiles(ProjectFiles):
    """Source pages and compare-before-save edits for one foreground grant."""
    def __init__(self, root, *, reads=None):
        self.root = Path(root)
        info = self.root.stat()
        self.location = (self.root, info.st_dev, info.st_ino)
        self.reads = {} if reads is None else reads

    def at(self, root):
        # A call gets its own immutable choice of folder. All views share the
        # grant's read ledger so a checkpoint still revokes every range at once.
        return type(self)(root, reads=self.reads)

    def key(self, path, digest):
        return path, digest, self.location

    def clear_reads(self):
        self.reads.clear()

    def preflight(self, name, args, *, edit_paths=None):
        seen = set() if edit_paths is None else edit_paths
        for item in (args['files'] if name == 'patch_source' else (args,)):
            path = Path(item['path'])
            if path.is_absolute() or not path.parts or '..' in path.parts or '.git' in path.parts:
                raise Failure('source_path', 'Use a source file relative to the selected folder.')
            if name not in ('read_source', 'get_media'):
                # The same absolute target may be spelled with different cwd/path splits.
                target = self.root / path
                if target in seen:
                    raise Failure('source_edit_batch', 'Use each target path only once per batch; group its edits together.')
                seen.add(target)
                if (name == 'edit_source' or 'content' not in item) and self.key(item['path'], item['sha256']) not in self.reads:
                    raise Failure('source_read_required', 'Read the current lines in the same folder before editing.')

    def image(self, args):
        from ...core.vision import MAX_IMAGE_BYTES, inspect_image
        self.preflight('get_media', args)
        raw, _ = self._read(self.root, self.root / args['path'], maximum=MAX_IMAGE_BYTES)
        if raw.startswith(b'\x89PNG\r\n\x1a\n'):
            mime = 'image/png'
        elif raw.startswith(b'\xff\xd8'):
            mime = 'image/jpeg'
        else:
            raise Failure('host_image_format', 'Choose a saved PNG or JPEG image.')
        try:
            return inspect_image(mime, base64.b64encode(raw).decode('ascii'))
        except ValueError as error:
            raise Failure('host_image_format', str(error)) from None

    @staticmethod
    def _apply_replacements(raw, replacements, read_spans):
        # All offsets refer to the revision that was read, including when a new
        # passage contains the old text of another replacement.
        changes = []
        for edit in replacements:
            before, after = edit['old_text'].encode('utf-8'), edit['new_text'].encode('utf-8')
            start = raw.find(before)
            end = start + len(before)
            if start < 0 or raw.find(before, start + 1) >= 0:
                raise Failure('source_match', 'Each old text must match exactly once. Read a more specific range.')
            if not any(left <= start and end <= right for left, right in read_spans):
                raise Failure('source_read_required', 'Read all the lines containing the proposed change first.')
            changes.append((start, end, after))
        parts = []
        cursor = removed = inserted = 0
        changes.sort(key=lambda change: change[0])
        for start, end, after in changes:
            if start < cursor:
                raise Failure('source_overlap', 'The replacements overlap. Supply disjoint passages from the original file.')
            parts.extend((raw[cursor:start], after))
            cursor = end
            removed += end - start
            inserted += len(after)
        parts.append(raw[cursor:])
        # A group of individually valid replacements can exceed the file
        # limit. Reject the entire edit before joining or publishing bytes.
        size = len(raw) - removed + inserted
        if size > MAX_TEXT_BYTES:
            raise Failure('material_size',
                f'The edited file would have {size} UTF-8 bytes, maximum {MAX_TEXT_BYTES}. No file in this edit was saved.')
        # Every change lies wholly inside one observed interval. Shift the later
        # intervals by the cumulative byte delta, leaving every unread gap intact.
        covered = []
        index = shift = 0
        for left, right in read_spans:
            begin = left + shift
            while index < len(changes) and changes[index][0] < right:
                start, end, after = changes[index]
                shift += len(after) - (end - start)
                index += 1
            if begin < right + shift:
                covered.append((begin, right + shift))
        return b''.join(parts), removed, inserted, covered

    async def patch(self, args, budget, authorize):
        # Only the Linux host session offers this operation, never the material editor.
        from .source_patch import apply_patch
        return await apply_patch(self, args, budget, authorize)

    def _original(self, path):
        raw, info = self._read(self.root, path, maximum=MAX_TEXT_BYTES)
        validate_text(raw)
        if info.st_nlink != 1:
            raise Failure('source_path', 'Choose an ordinary source file with one link.')
        return raw, info, hashlib.sha256(raw).hexdigest()

    def _checked_edit(self, args, path, raw, info, digest):
        try:
            writable = self.writable_original(path, info)
        except OSError:
            writable = False
        if not writable:
            raise Failure('source_read_only', 'This source file is read-only.')
        if digest != args['sha256']:
            self.reads.pop(self.key(args['path'], args['sha256']), None)
            raise Failure('source_changed', 'The file changed. Read the current lines before editing.')
        edited, removed, inserted, covered = self._apply_replacements(
            raw, args.get('edits', (args,)), self.reads[self.key(args['path'], digest)])
        validate_text(edited)
        return edited, removed, inserted, covered

    def operation(self, name, args, budget, authorize):
        self.preflight(name, args)
        relative = args['path']
        path = self.root / relative
        raw, info, digest = self._original(path)
        key = self.key(relative, digest)
        if name == 'read_source':
            # Byte splitlines recognizes LF, CR and CRLF. Form feed and Unicode
            # separators inside source strings must not renumber later lines.
            lines = raw.splitlines(keepends=True)
            first = args.get('start_line', 1)
            if first > max(1, len(lines)):
                raise Failure('source_line', 'The starting line is past the end of the file.')
            end = min(len(lines), first - 1 + args.get('line_count', 80))
            offset = sum(map(len, lines[:first-1]))
            while True:
                body = b''.join(lines[first-1:end]).decode('utf-8')
                page = dict(status='page' if end < len(lines) else 'complete', path=relative,
                            sha256=digest, start_line=first, end_line=end, total_lines=len(lines), byte_offset=offset,
                            next_line=end + 1 if end < len(lines) else None, content=body)
                if budget.fits(page):
                    return page
                if end <= first:
                    return dict(status='not_delivered', reason='source_line_capacity',
                                recovery='The full line did not fit. Use a smaller byte range through the terminal.')
                end = first + (end - first) // 2
        edited, removed, inserted, covered = self._checked_edit(args, path, raw, info, digest)
        result = dict(status='unchanged' if raw == edited else 'committed', path=relative,
                      sha256=hashlib.sha256(edited).hexdigest(), replaced_bytes=removed, inserted_bytes=inserted)
        unknown = dict(status='unconfirmed', path=relative, reason='source_save',
                       recovery='Read the file and verify the change before any further edit.')
        if not budget.fits(result) or (raw != edited and not budget.fits(unknown)):
            return dict(status='not_executed', reason='insufficient_result_capacity')
        if edited != raw:
            published = False
            try:
                replace_checked(self, self.root, path, info, edited, authorize)
                published = True
                if self._original(path)[0] != edited:
                    raise OSError('Published bytes changed before verification.')
            except (OSError, Failure) as error:
                # Publication can precede a directory fsync failure. A fresh
                # read resolves the outcome without repeating an uncertain edit.
                self.reads.pop(key, None)
                if not published and isinstance(error, Failure) and error.code != 'material_unavailable':
                    raise
                return unknown
            self.reads.pop(key, None)
            if covered:
                self.reads[self.key(relative, result['sha256'])] = covered
        return result

    def observe(self, args, result):
        if result.get('status') not in ('complete', 'page') or 'content' not in result:
            return
        if result.get('cwd') != str(self.root) or result.get('path') != args['path']:
            return
        # A digest binds these intervals to the exact snapshot the model saw.
        key = self.key(args['path'], result['sha256'])
        start = result['byte_offset']
        end = start + len(result['content'].encode('utf-8'))
        spans = []
        for left, right in sorted([*self.reads.get(key, ()), (start, end)]):
            if spans and left <= spans[-1][1]:
                spans[-1] = (spans[-1][0], max(spans[-1][1], right))
            else:
                spans.append((left, right))
        self.reads[key] = spans


class CodeSaves:
    """Assemble bounded native request frames in RAM, publish only a complete verified draft."""
    def __init__(self):
        self.pending = {}

    def receive(self, materials, course_id, path, opened_path, sha256, draft_sha256, upload_id, offset, total, chunk_b64):
        if (not isinstance(upload_id, str) or not re.fullmatch('[0-9a-f]{32}', upload_id)
                or not all(isinstance(v, str) and re.fullmatch('[0-9a-f]{64}', v) for v in (sha256, draft_sha256))
                or type(total) is not int or type(offset) is not int or not 0 <= offset <= total <= MAX_TEXT_BYTES
                or not isinstance(chunk_b64, str) or len(chunk_b64) > 48 * 1024):
            raise Failure('material_save', 'Invalid text save frame.')
        try:
            chunk = base64.b64decode(chunk_b64, validate=True)
        except ValueError:
            raise Failure('material_save', 'Invalid text save data.') from None
        end = offset + len(chunk)
        if end > total or (not chunk and total):
            raise Failure('material_save', 'Incomplete text save data.')
        def authorize():
            _, root, target = materials.path(course_id, path)
            if str(target) != opened_path or target.suffix.lower() not in CODE_SUFFIXES:
                raise Failure('material_path', 'Reopen the original code file before saving.')
            if not materials.code_writable(target):
                raise Failure('files_forbidden', 'This file is read-only. Your draft is still open.')
            return root, target

        root, target = authorize()
        key = (course_id, opened_path, sha256, draft_sha256, total)
        now = time.monotonic()
        self.pending = {k:v for k,v in self.pending.items() if now-v[2] < 120}
        if offset == 0:
            if upload_id not in self.pending and len(self.pending) >= 8:
                raise Failure('material_save', 'Other code saves are in progress. Try saving again shortly.')
            self.pending[upload_id] = (key, bytearray(), now)
        state = self.pending.get(upload_id)
        if state is None or key != state[0] or offset != len(state[1]):
            raise Failure('material_save', 'The save was interrupted. Your draft is still open.')
        body = state[1]
        body.extend(chunk)
        if end < total:
            self.pending[upload_id] = (key, body, now)
            return dict(next_offset=end)
        del self.pending[upload_id]
        if hashlib.sha256(body).hexdigest() != draft_sha256:
            raise Failure('material_save', 'Draft verification failed. Your draft is still open.')
        validate_text(body)
        previous, info = materials._read(root, target)
        validate_text(previous)
        digest = hashlib.sha256(previous).hexdigest()
        if digest != draft_sha256:
            if digest != sha256:
                raise changed()
            try:
                replace_checked(materials, root, target, info, body, authorize)
            except OSError:
                raise Failure('material_save', 'Could not confirm the save. Your draft is still open. Check the file before trying again.') from None
        return dict(next_offset=None, sha256=draft_sha256)
