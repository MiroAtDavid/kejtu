"""Verify pinned upstream and shipped package bytes before passing them to the bundle reader.

The bootstrap supplies the existing public HTTPS adapter. This reader never owns
network policy, credentials, package execution or durable installation effects.
"""
import hashlib
import os
import stat
from pathlib import Path
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote

from ...core.shelf_catalogue import digest, validate, read, selected, public, MAX_FILES, PACKAGES
from .bundles import read_files

SHELF = Path(__file__).resolve().parents[2] / 'shelf'


def bundled_file(root, name, limit):
    """Read a bounded regular file without following a package or file link."""
    if os.name == 'nt':
        # The native reader holds the inspected directory chain on Windows,
        # where relative opens through directory descriptors are unavailable.
        from ..safe_files import open_regular
        with open_regular(root / name) as stream:
            body = stream.read(limit + 1)
        if len(body) > limit:
            raise ValueError('Bundled package file exceeds its size allowance.')
        return body
    flags = os.O_RDONLY | os.O_NOFOLLOW
    directory = os.open(root, flags | os.O_DIRECTORY)
    try:
        fd = os.open(name, flags | os.O_NONBLOCK, dir_fd=directory)
        try:
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode) or info.st_size > limit:
                raise ValueError('Bundled package file is not a bounded regular file.')
            with os.fdopen(fd, 'rb') as stream:
                fd = -1
                body = stream.read(limit + 1)
            if len(body) > limit:
                raise ValueError('Bundled package file exceeds its size allowance.')
            return body
        finally:
            if fd != -1:
                os.close(fd)
    finally:
        os.close(directory)


def is_pinned(item, body):
    blob = hashlib.sha1(b'blob ' + str(len(body)).encode() + b'\0' + body).hexdigest()
    return (len(body) == item['bytes'] and hashlib.sha256(body).hexdigest() == item['sha256']
            and blob == item['git_blob'])


def shipped_copy(entry, item):
    """The app's own copy of one of Kejtu's packages, or None when it is another version."""
    if entry['repository'] != PACKAGES:
        return None
    path = SHELF / item['path']
    try:
        body = bundled_file(path.parent, path.name, item['bytes'])
    except (OSError, ValueError):
        return None
    return body if is_pinned(item, body) else None


def download(entry, check=lambda: None, *, get):
    """Read or download original bytes, verify both recorded SHA256 and Git blob identity."""
    validate(entry)
    deadline = time.monotonic() + 150
    bundled = "bundled" in entry
    if bundled:
        root = SHELF / entry["bundled"]
    base = entry['repository'].removeprefix('https://github.com/')

    def one(item):
        if time.monotonic() > deadline:
            raise ValueError('The package download exceeded its time allowance.')
        url = f'https://raw.githubusercontent.com/{base}/{entry["commit"]}/' + quote(item['path'], safe='/')
        body = bundled_file(root, item["path"], item["bytes"]) if bundled else shipped_copy(entry, item)
        if body is None:
            body = get(url, item['bytes'], check=lambda: None, deadline=deadline)
        if not is_pinned(item, body):
            raise ValueError('The download does not match the selected upstream package; nothing was installed.')
        return item['path'], body

    # Bounded independent HTTP reads, all killed/joined with the disposable reader.
    with ThreadPoolExecutor(max_workers=4) as pool:
        downloaded = {}
        for path, body in pool.map(one, entry['files']):
            check()
            downloaded[path] = body
    check()
    prefix = entry['path'] + '/' if entry['path'] else ''
    files = {p[len(prefix):]: b for p, b in downloaded.items() if p.startswith(prefix)}
    origin = (dict(kind='bundled', catalogue_id=entry['id'], path='') if bundled else
              dict(kind='github', repository=entry['repository'], commit=entry['commit'], path=entry['path'],
                   repository_licenses=[dict(path=p, text=downloaded[p].decode('utf-8')) for p in entry['license_files']]))
    result = read_files(files, origin, check, links=[e['path'][len(prefix):] for e in entry['files']
                                                   if e['mode'] == '120000' and e['path'].startswith(prefix)])
    expected = dict(entry['package'], directory=result['description']['directory'])
    if result['description'] != expected:
        raise ValueError('The package description no longer matches this Shelf entry; nothing was installed.')
    return result
