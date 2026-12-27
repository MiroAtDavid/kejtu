"""A shipped metadata shelf; payloads come only from pinned upstream GitHub blobs.

Browsing reads no network and installs nothing. A selected entry is downloaded
once by the existing disposable package reader, verified in full, and described
by the ordinary bundle reader. The coordinator then uses the ordinary owners.
"""
import hashlib
import json
from pathlib import Path
import re

from .skills import encode, path as relative, MAX_FILE, MAX_PACKAGE

SNAPSHOT = Path(__file__).resolve().parents[1] / 'shelf' / 'catalogue.json'
MAX_FILES = 256
FEED_BASE = 'https://raw.githubusercontent.com/MiroAtDavid/kejtu-packages/main'
FEED_URL = FEED_BASE + '/catalogue.json'
PAGE_SIZE = 24
MAX_ENTRIES = 64
# Kejtu's own packages. The app ships a copy of each at the same path below shelf/.
PACKAGES = 'https://github.com/MiroAtDavid/kejtu-packages'


def page(catalogue, offset=0, revision=None, query='', category=None, ids=None):
    if revision is not None and revision != catalogue['revision']:
        raise ValueError('The Shelf list changed. Reopen Browse to read the current revision.')
    all_entries = catalogue['entries']
    entries = all_entries
    if ids is not None:
        wanted = set(ids)
        entries = [e for e in entries if e['id'] in wanted]
    term = query.strip().casefold()
    if term or category is not None:
        entries = [e for e in entries if (category is None or e['category'] == category)
                   and term in ' '.join((e['title'], e['summary'], e['publisher'])).casefold()]
    if type(offset) is not int or not 0 <= offset <= len(entries):
        raise ValueError('Invalid Shelf catalogue page.')
    end = offset + PAGE_SIZE
    result = dict(revision=catalogue['revision'], entries=entries[offset:end])
    if len(all_entries) > PAGE_SIZE and ids is None:
        result.update(total=len(entries), categories=list(dict.fromkeys(e['category'] for e in all_entries)))
    if end < len(entries):
        result['next_offset'] = end
    return result


def preview_digest(entry):
    return hashlib.sha256(encode({k: entry[k] for k in PUBLIC}).encode()).hexdigest()


def upstream_origin(url):
    match = re.fullmatch(r'(https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)/tree/([a-f0-9]{40})(?:/([^?#\s]+))?', url)
    if not match:
        raise ValueError('The Shelf listing needs a pinned upstream source.')
    repository, commit, path = match.groups()
    return dict(repository=repository, commit=commit, path=relative(path) if path else '')


def install_manifest(identity, expected, *, get, check, deadline, preview=None):
    try:
        return selected(identity, expected)
    except ValueError:
        if not isinstance(expected, str) or not re.fullmatch('[0-9a-f]{64}', expected):
            raise ValueError('Invalid Shelf manifest digest.') from None
    raw = get(f'{FEED_BASE}/manifests/{expected}.json', 1024 * 1024, check=check, deadline=deadline)
    entry = validate(json.loads(raw))
    origin = upstream_origin(entry['source_url'])
    if (entry['id'] != identity or entry['digest'] != expected or 'bundled' in entry
            or preview is None or preview_digest(entry) != preview
            or any(entry[k] != v for k, v in origin.items())):
        raise ValueError('The manifest does not match the selected Shelf package.')
    return entry
PUBLIC = ('id', 'title', 'summary', 'publisher', 'category', 'requirements', 'license',
          'source_url', 'icon', 'bytes', 'digest', 'package')


def digest(entry):
    return hashlib.sha256(encode({k: v for k, v in entry.items() if k != 'digest'}).encode()).hexdigest()


def validate(entry):
    if (not isinstance(entry, dict) or not re.fullmatch(r'[a-z0-9][a-z0-9-]{0,63}', entry['id'])
            or not re.fullmatch(r'https://github.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', entry['repository'])
            or not re.fullmatch(r'[a-f0-9]{40}', entry['commit'])
            or not re.fullmatch(r'[a-z0-9-]{1,64}', entry['icon'])
            or entry['license'] not in ('MIT', 'Apache-2.0', 'ISC')
            or digest(entry) != entry['digest']):
        raise ValueError('The Shelf entry has an invalid identity or content pin.')
    if 'bundled' in entry and (entry['id'] != entry['bundled'] or entry['path'] != ''
            or {item['path'] for item in entry['files']} != {'SKILL.md', 'LICENSE', 'PROVENANCE.md'}):
        raise ValueError('Invalid bundled Shelf package.')
    if 'bundled' in entry:
        upstream = relative(entry['upstream_path'])
        if (not upstream or upstream != entry['upstream_path']
                or entry['source_url'] != entry['repository'] + '/tree/' + entry['commit'] + '/' + upstream
                or entry['license_files'] != ['LICENSE']
                or any(item['mode'] != '100644' for item in entry['files'])):
            raise ValueError('Invalid bundled Shelf provenance or file mode.')
    prefix = relative(entry['path']) + '/' if entry['path'] else ''
    files = entry['files']
    if not isinstance(files, list) or not 1 <= len(files) <= MAX_FILES:
        raise ValueError('The Shelf package exceeds its file allowance.')
    seen, total = set(), 0
    for item in files:
        name = relative(item['path'])
        if (name in seen or type(item['bytes']) is not int or not 0 <= item['bytes'] <= MAX_FILE
                or not re.fullmatch(r'[a-f0-9]{64}', item['sha256'])
                or not re.fullmatch(r'[a-f0-9]{40}', item['git_blob'])
                or item['mode'] not in ('100644', '100755', '120000')
                or not name.startswith(prefix) and name not in entry['license_files']):
            raise ValueError('The Shelf package has invalid or overlapping file pins.')
        seen.add(name)
        total += item['bytes']
    if total != entry['bytes'] or total > MAX_PACKAGE or not set(entry['license_files']) <= seen:
        raise ValueError('The Shelf package exceeds its size allowance or is missing its licence.')
    if not entry['license_files'] or not entry['package']['installable']:
        raise ValueError('The Shelf package has no supported installation or licence.')
    return entry


def read(snapshot=SNAPSHOT):
    raw = snapshot.read_bytes()
    if len(raw) > 1024 * 1024:
        raise ValueError('The Shelf catalogue is too large.')
    value = json.loads(raw)
    if value['schema'] != 1 or not 1 <= len(value['entries']) <= MAX_ENTRIES:
        raise ValueError('This Shelf catalogue is not supported.')
    entries, seen = [], set()
    for item in value['entries']:
        checked = validate(item)
        if checked['id'] in seen:
            raise ValueError('Duplicate Shelf package identity.')
        seen.add(checked['id'])
        entries.append(checked)
    after = value['after_sequence']
    if type(after) is not int or after < 0:
        raise ValueError('This Shelf catalogue does not say which published list it follows.')
    return dict(revision=value['revision'], after_sequence=after, entries=entries)


def public():
    value = read()
    return dict(value, entries=[{k: e[k] for k in PUBLIC} for e in value['entries']])


def selected(identity, expected):
    entry = next((e for e in read()['entries'] if e['id'] == identity), None)
    if entry is None or entry['digest'] != expected:
        raise ValueError('The Shelf entry changed. Reopen it before installing.')
    return entry
