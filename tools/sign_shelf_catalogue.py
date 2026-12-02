#!/usr/bin/env python3
"""Stage a signed public list and content-addressed manifests in a new directory."""
import argparse
import json
from pathlib import Path
import tempfile
import sys

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from kejtu_next.adapters.storage.shelf_catalogue import PUBLIC_KEY, signed_list
from kejtu_next.core.shelf_catalogue import PUBLIC, selected, upstream_origin, validate
from kejtu_next.core.skills import encode
from kejtu_next.interfaces.native_wire import matches


def stage(entries, sequence, key, destination):
    if not isinstance(key, Ed25519PrivateKey) or key.public_key().public_bytes_raw() != PUBLIC_KEY:
        raise ValueError('This key does not match the public key distributed with Kejtu.')
    if destination.exists():
        raise ValueError('Choose a new directory for the signed catalogue.')
    summaries = []
    for entry in entries:
        validate(entry)
        if 'bundled' in entry:
            selected(entry['id'], entry['digest'])
        elif any(entry[k] != v for k, v in upstream_origin(entry['source_url']).items()):
            raise ValueError('The upstream source link does not match the manifest.')
        summaries.append({k: entry[k] for k in PUBLIC})
    document = dict(schema=1, sequence=sequence, entries=summaries)
    document['signature'] = key.sign(encode(document).encode()).hex()
    raw = (encode(document) + '\n').encode()
    verified = signed_list(raw, lambda entry: matches(entry, 'shelf_catalogue_entry'))
    with tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
        staged = Path(tmp) / 'release'
        manifests = staged / 'manifests'
        manifests.mkdir(parents=True)
        for entry in entries:
            if 'bundled' not in entry:
                (manifests / (entry['digest'] + '.json')).write_text(encode(entry) + '\n')
        (staged / 'catalogue.json').write_bytes(raw)
        staged.rename(destination)
    return dict(sequence=sequence, revision=verified['revision'], entries=len(entries))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('snapshot', type=Path, help='Reviewed JSON containing full package entries.')
    parser.add_argument('--sequence', type=int, required=True, help='Increasing publication number.')
    parser.add_argument('--key', type=Path, required=True, help='Private Ed25519 PEM stored outside the repository.')
    parser.add_argument('--destination', type=Path, required=True)
    args = parser.parse_args()
    key = serialization.load_pem_private_key(args.key.read_bytes(), password=None)
    print(json.dumps(stage(json.loads(args.snapshot.read_text())['entries'], args.sequence, key, args.destination)))
