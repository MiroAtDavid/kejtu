#!/usr/bin/env python3
"""Build the shipped Shelf metadata from original, pinned public GitHub sources.

No package code runs. Every selected package must pass the existing reader and
have recorded licence evidence. Failure leaves the last catalogue untouched.
Use --refresh to resolve newer commits explicitly, then review the resulting diff.
Kejtu's own connection packages can be read from a local clone with --packages, so
their commit can be prepared and tested before it is pushed.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import time
from urllib.parse import quote, unquote

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'src'))
from kejtu_next.adapters.skills.bundles import read_files
from kejtu_next.adapters.skills.catalogue import digest, validate, MAX_FILES, PACKAGES, bundled_file
from kejtu_next.adapters.web.skill_github import fetch
from kejtu_next.core.shelf_catalogue import MAX_ENTRIES
from kejtu_next.core.skills import MAX_FILE, MAX_PACKAGE, path as relative
from kejtu_next.interfaces.native_wire import matches


def build(source, get=fetch, *, refresh=False):
    if 'bundled' in source:
        if (not isinstance(source.get('id'), str) or
                not re.fullmatch(r'[a-z0-9][a-z0-9-]{0,63}', source['id']) or
                source['bundled'] != source['id'] or source['path'] != ''):
            raise ValueError('Invalid bundled Shelf package identity.')
        upstream = relative(source['upstream_path'])
        if not upstream or upstream != source['upstream_path']:
            raise ValueError('Invalid upstream package path.')
        root = ROOT / 'src/kejtu_next/shelf' / source['id']
        files = {name: bundled_file(root, name, MAX_FILE) for name in ('LICENSE', 'PROVENANCE.md', 'SKILL.md')}
        total = sum(map(len, files.values()))
        if total > MAX_PACKAGE:
            raise ValueError('Package exceeds 8 MiB.')
        phrase = {'MIT': 'Permission is hereby granted, free of charge', 'Apache-2.0': 'Apache License', 'ISC': 'Permission to use, copy, modify'}[source['license']]
        if source['license_files'] != ['LICENSE'] or phrase not in files['LICENSE'].decode('utf-8'):
            raise ValueError('Licence evidence does not match the selected declaration.')
        pins = [dict(path=p, bytes=len(b), sha256=hashlib.sha256(b).hexdigest(),
                     git_blob=hashlib.sha1(b'blob ' + str(len(b)).encode() + b'\0' + b).hexdigest(),
                     mode='100644') for p, b in files.items()]
        found = read_files(files, dict(kind='bundled', catalogue_id=source['id'], path=''))['description']
        if not matches(found, 'shelf_description') or not found['installable']:
            raise ValueError('The package preview is not supported or installable.')
        entry = dict(source, files=pins, bytes=total, package=found,
                     source_url=source['repository']+'/tree/'+source['commit']+'/'+upstream)
        entry['digest'] = digest(entry)
        return validate(entry)
    repo = source['repository']
    if not re.fullmatch(r'https://github.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', repo):
        raise ValueError('Use an original public GitHub repository.')
    api = repo.replace('https://github.com/', 'https://api.github.com/repos/')
    deadline = time.monotonic() + 240
    def read(url, limit):
        return get(url, limit, check=lambda: None, deadline=deadline)
    commit = source['commit']
    if refresh:
        commit = json.loads(read(api + '/commits/HEAD', 1_000_000))['sha']
    if not re.fullmatch(r'[a-f0-9]{40}', commit):
        raise ValueError('A full immutable commit is required.')
    tree = json.loads(read(api + '/git/trees/' + commit + '?recursive=1', 8_000_000))
    if tree.get('truncated'):
        raise ValueError('The repository tree is incomplete.')
    prefix = relative(source['path']) + '/' if source['path'] else ''
    entries = [e for e in tree['tree'] if e['type'] != 'tree' and
               (e['path'].startswith(prefix) or e['path'] in source['license_files'])]
    if (not 1 <= len(entries) <= MAX_FILES or
            any(e.get('mode') not in ('100644', '100755', '120000') or e['type'] != 'blob' for e in entries)):
        raise ValueError('Package has too many files, symbolic links or submodules.')
    files, pins = {}, []
    for item in entries:
        path = relative(item['path'])
        count = item.get('size')
        if type(count) is not int or not 0 <= count <= MAX_FILE:
            raise ValueError('Unbounded package file.')
        body = read(f'https://raw.githubusercontent.com/{repo.removeprefix("https://github.com/")}/{commit}/' + quote(path, safe='/'), count)
        blob = hashlib.sha1(b'blob ' + str(len(body)).encode() + b'\0' + body).hexdigest()
        if len(body) != count or blob != item['sha'] or path in files:
            raise ValueError('Upstream file identity or length mismatch.')
        files[path] = body
        pins.append(dict(path=path, bytes=count, sha256=hashlib.sha256(body).hexdigest(), git_blob=blob, mode=item['mode']))
    total = sum(len(b) for b in files.values())
    if total > MAX_PACKAGE:
        raise ValueError('Package exceeds 8 MiB.')
    licences = [files[p].decode('utf-8') for p in source['license_files']]
    phrase = {'MIT': 'Permission is hereby granted, free of charge', 'Apache-2.0': 'Apache License', 'ISC': 'Permission to use, copy, modify'}[source['license']]
    if not licences or not all(phrase in text for text in licences):
        raise ValueError('Licence evidence does not match the selected declaration.')
    found = read_files({p[len(prefix):]: b for p, b in files.items() if p.startswith(prefix)},
                      dict(kind='github', repository=repo, commit=commit, path=source['path']),
                      links=[e['path'][len(prefix):] for e in entries if e['mode'] == '120000' and e['path'].startswith(prefix)])['description']
    if not matches(found, 'shelf_description'):
        raise ValueError('The package preview is not supported by the native contract.')
    if not found['installable']:
        raise ValueError('Package not installable: ' + json.dumps(found['unsupported']))
    entry = dict(source, commit=commit, files=pins, bytes=total, package=found,
                 source_url=repo+'/tree/'+commit+('/'+source['path'] if source['path'] else ''))
    entry['digest'] = digest(entry)
    return validate(entry)


def from_clone(clone, get=fetch):
    """Answer for Kejtu's own packages from a local clone; everything else stays public.

    The commit must hold exactly the copy shipped with the app: the same bytes are
    installed from either place, and the pins describe both.
    """
    base = PACKAGES.removeprefix('https://github.com/')
    tree = f'https://api.github.com/repos/{base}/git/trees/'
    raw = f'https://raw.githubusercontent.com/{base}/'

    def git(*args):
        return subprocess.run(['git', '-C', str(clone), *args], check=True, capture_output=True).stdout

    def read(url, limit, **options):
        if url.startswith(tree):
            commit = re.fullmatch(r'([a-f0-9]{40})\?recursive=1', url.removeprefix(tree))[1]
            rows = [line.split(b'\t', 1) for line in git('ls-tree', '-r', '-l', '-z', commit).split(b'\0') if line]
            return json.dumps(dict(truncated=False, tree=[
                dict(zip(('mode', 'type', 'sha', 'size'), (*parts[:3], int(parts[3]) if parts[3].isdigit() else None)),
                     path=name.decode()) for parts, name in ((meta.decode().split(), name) for meta, name in rows)])).encode()
        if url.startswith(raw):
            commit, name = url.removeprefix(raw).split('/', 1)
            body = git('cat-file', 'blob', f'{commit}:{unquote(name)}')
            shipped = ROOT / 'src/kejtu_next/shelf' / unquote(name)
            if len(body) > limit or bundled_file(shipped.parent, shipped.name, MAX_FILE) != body:
                raise ValueError('The clone and the shipped copy differ: ' + unquote(name))
            return body
        return get(url, limit, **options)
    return read


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sources', type=Path, default=ROOT/'catalogue/sources.json')
    parser.add_argument('--output', type=Path, default=ROOT/'src/kejtu_next/shelf/catalogue.json')
    parser.add_argument('--refresh', action='store_true')
    parser.add_argument('--packages', type=Path, help="Local clone holding the commit of Kejtu's own packages.")
    args = parser.parse_args()
    get = from_clone(args.packages) if args.packages else fetch
    feed = json.loads(args.sources.read_text())
    entries, failures = [], []
    for source in feed['entries']:
        try:
            entry = build(source, get, refresh=args.refresh)
            entries.append(entry)
            print(f'{entry["id"]}: {len(entry["package"]["components"])} parts, {entry["bytes"]} bytes')
        except Exception as error:
            failures.append(dict(id=source.get('id'), error=str(error)))
    if failures:
        print(json.dumps(dict(failures=failures), indent=2), file=sys.stderr)
        return 1
    if not 1 <= len(entries) <= MAX_ENTRIES or len({e['id'] for e in entries}) != len(entries):
        raise ValueError(f'The starter shelf requires 1–{MAX_ENTRIES} distinct packages.')
    revision = hashlib.sha256(''.join(e['digest'] for e in entries).encode()).hexdigest()
    value = dict(schema=1, revision=revision, after_sequence=feed['after_sequence'], entries=entries)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    staging = args.output.with_suffix('.tmp')
    staging.write_text(json.dumps(value, ensure_ascii=False, indent=2)+'\n')
    staging.replace(args.output)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
