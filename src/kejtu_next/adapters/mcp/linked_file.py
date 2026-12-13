"""Local desktop reads for links a person opens in a conversation."""
import codecs
import hashlib
import os
from pathlib import Path, PureWindowsPath
import sys

from ...core.records import Failure
from ...core.vision import MAX_IMAGE_BYTES
from .code_files import CODE_SUFFIXES, MAX_FILE_BYTES, MAX_TEXT_BYTES, version
from .course_material import TEXT_SUFFIXES, image_record


RASTER = {'.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg',
          '.gif': 'image/gif', '.webp': 'image/webp', '.bmp': 'image/bmp', '.avif': 'image/avif'}
MODULE_FORMATS = TEXT_SUFFIXES | {'.docx', '.pdf', '.png', '.jpeg', '.jpg', '.patch', '.diff'}


def linked_target(materials, host, conversation_id, path):
    """Resolve once, then check the same absolute path under the live grant."""
    if not isinstance(path, str) or not path or len(path.encode()) > 4096 or any(ord(c) < 32 or ord(c) == 127 for c in path):
        raise Failure('material_path', 'Choose a local file path.')
    if os.name != 'nt' and PureWindowsPath(path).drive:
        raise Failure('material_path', 'Use a local Linux path. In WSL, Windows drives are under /mnt/.')
    if path.startswith(('//', '\\\\')) or '..' in Path(path).parts:
        raise Failure('material_path', 'Use the original local file path.')
    planner = materials.store.planner
    link = planner.conversation_project(conversation_id)
    module = link.get('module_id') if link.get('module_available') else None
    folder = planner._live('course', module)['data'].get('folder') if module else None
    files = materials.files
    if files is None:
        raise Failure('files_unavailable', 'File access is unavailable in this desktop session.')
    target = Path(path).expanduser() if path.startswith('~/') else Path(path)
    if not target.is_absolute():
        base = host.root if host and conversation_id in host.sessions else folder
        if not base:
            _, config = materials._settings()
            base = config.get('workspace')
        if not base:
            raise Failure('material_path', 'Use an absolute path or choose a working folder in Settings → Files.')
        target = Path(base) / target

    def resolve():
        # Host authority belongs only to the chat whose operator enabled it.
        # Files grants and the private archive exclusions still apply on every other path.
        if host and conversation_id in host.sessions:
            if sys.platform == 'win32':
                from .windows_runtime import folder_input
                folder_input(str(target))
            if (not target.is_absolute() or target.resolve() != target or files.is_private(target)
                    or any(Path(p) in (target, *target.parents) for p in ('/proc', '/sys', '/dev'))):
                raise Failure('material_path', 'Choose an original, non-private local file.')
            return host.sessions[conversation_id], target.parent, target
        return materials.source_path(str(target))

    return resolve, module, folder


def file_identity(info):
    return hashlib.sha256(repr(version(info)).encode()).hexdigest()


def linked_html(materials, host, conversation_id, path, version_id, maximum):
    """Only the clicked file, never a grant to serve its parent directory."""
    if not Path(path).is_absolute() or Path(path).suffix.lower() not in ('.html', '.htm'):
        raise Failure('material_path', 'Reopen the original HTML link.')
    resolve, _, _ = linked_target(materials, host, conversation_id, path)
    authority, root, target = resolve()

    def verify(info):
        if info.st_nlink != 1 or file_identity(info) != version_id:
            raise Failure('material_changed', 'This file changed. Reopen its link to see the current version.')

    def check():
        if resolve()[0] != authority:
            raise Failure('files_changed', 'File access changed. Reopen the link.')
        with materials._open(root, target) as (_, current):
            verify(current)

    check()
    raw, info = materials._read(root, target, maximum=maximum)
    verify(info)
    return raw, check


async def linked_file(materials, host, conversation_id, path, *, page=1, offset=0, version_id=None,
                      prefer_module=False, view='preview', sha256=None):
    if view not in ('preview', 'document') or not 1 <= page <= 100000:
        raise Failure('material_page', 'Choose a valid file view or page.')
    resolve, module, folder = linked_target(materials, host, conversation_id, path)
    authority, root, target = resolve()
    suffix = target.suffix.lower()
    with materials._open(root, target) as (fd, info):
        if info.st_nlink != 1:
            raise Failure('material_path', 'Choose an independent copy of this linked file.')
        identity = file_identity(info)
        if version_id is not None and version_id != identity:
            raise Failure('material_changed', 'This file changed. Reopen its link to see the current version.')
        details = dict(path=str(target), size=info.st_size, version=identity)
        if prefer_module and folder and target.is_relative_to(folder) and suffix in MODULE_FORMATS:
            relative = str(target.relative_to(folder))
            try:
                materials.path(module, relative)
            except Failure as error:
                if error.code not in ('files_disabled', 'files_forbidden'):
                    raise
            else:
                limit = MAX_TEXT_BYTES if suffix in TEXT_SUFFIXES else MAX_FILE_BYTES
                if suffix in RASTER:
                    limit = MAX_IMAGE_BYTES
                if info.st_size <= limit:
                    return dict(**details, kind='module', module=module, relative=relative, code=suffix in CODE_SUFFIXES)
        if view == 'document':
            if suffix not in ('.docx', *RASTER):
                raise Failure('material_format', 'Choose an image or Word document for this view.')
            chunk = materials.document_bytes(resolve, offset=offset, sha256=sha256, linked=True, raster=suffix in RASTER)
            with materials._open(root, target) as (_, current):
                if version(current) != version(info):
                    raise Failure('material_changed', 'This file changed. Reopen its link.')
            return chunk
        if suffix in RASTER and info.st_size <= MAX_FILE_BYTES:
            return dict(**details, kind='image', mime=RASTER[suffix])
        if suffix == '.docx' and info.st_size <= MAX_FILE_BYTES:
            return dict(**details, kind='word')
        if suffix == '.pdf' and info.st_size <= MAX_FILE_BYTES:
            raw, before = materials._read(root, target)
            if version(before) != version(info):
                raise Failure('material_changed', 'This PDF changed. Reopen its link.')
            count, data, _ = await materials.pdf_page(raw, page, 'image')
            result = dict(kind='pdf', image=image_record('image/jpeg', data), page=page, pages=count)
        else:
            if offset > info.st_size:
                raise Failure('material_page', 'This file offset is out of range.')
            os.lseek(fd, offset, os.SEEK_SET)
            data = os.read(fd, 32768)
            try:
                decoder = codecs.getincrementaldecoder('utf-8')()
                content = decoder.decode(data, final=offset + len(data) >= info.st_size)
                is_text = not any(ord(c) < 32 and c not in '\t\r\n\f' for c in content)
            except UnicodeDecodeError:
                is_text = False
            if is_text:
                end = offset + len(data) - len(decoder.getstate()[0])
                result = dict(kind='text', content=content)
            else:
                data = data[:1024]
                end = offset + len(data)
                result = dict(kind='binary', content=data.hex(' ', 1))
            result.update(offset=offset, next_offset=end if end < info.st_size else None)
        if resolve()[0] != authority:
            raise Failure('files_changed', 'File access changed. Reopen the link.')
        with materials._open(root, target) as (_, current):
            if version(current) != version(info):
                raise Failure('material_changed', 'The file changed during reading. Reopen the link.')
        return dict(**details, **result)
