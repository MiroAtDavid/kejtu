"""The signed Shelf list is a replaceable local file, shared by local reads only."""
import hashlib
import json
import re
import time

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from ...core import shelf_catalogue as starter
from ...core.skills import encode
from ..safe_files import atomic_write, open_regular

PUBLIC_KEY = bytes.fromhex('91bdb0a094fac05b385f59f0ac9358406d04263b976a155e300201cc1006cf30')
MAX_LIST = 8 * 1024 * 1024
MAX_ENTRIES = 2048


def unique_object(pairs):
    value = {}
    for key, item in pairs:
        if key in value:
            raise ValueError('The catalogue contains a repeated field.')
        value[key] = item
    return value


def signed_list(raw, valid_entry, public_key=PUBLIC_KEY):
    if len(raw) > MAX_LIST:
        raise ValueError('The Shelf catalogue exceeds its size limit.')
    data = json.loads(raw, object_pairs_hook=unique_object)
    if not isinstance(data, dict) or set(data) != {'schema', 'sequence', 'entries', 'signature'}:
        raise ValueError('Unrecognised signed Shelf catalogue.')
    signature = data.pop('signature')
    if not isinstance(signature, str) or not re.fullmatch('[0-9a-f]{128}', signature):
        raise ValueError('Invalid Shelf signature.')
    message = encode(data).encode()
    try:
        Ed25519PublicKey.from_public_bytes(public_key).verify(bytes.fromhex(signature), message)
    except InvalidSignature:
        raise ValueError('The Shelf catalogue signature did not verify.') from None
    if (type(data['schema']) is not int or data['schema'] != 1
            or type(data['sequence']) is not int or not 1 <= data['sequence'] <= 2**53 - 1
            or not isinstance(data['entries'], list) or len(data['entries']) > MAX_ENTRIES):
        raise ValueError('Unsupported Shelf catalogue format or size.')
    identities = set()
    for entry in data['entries']:
        if (not valid_entry(entry) or not re.fullmatch('[a-z0-9][a-z0-9-]{0,63}', entry['id'])
                or entry['id'] in identities or not re.fullmatch('[a-z0-9-]{1,64}', entry['icon'])
                or not entry['title'].strip() or not entry['category'].strip()
                or entry['license'] not in ('MIT', 'Apache-2.0', 'ISC')
                or not entry['package']['installable']
                or len(json.dumps(entry, ensure_ascii=True, separators=(',', ':'))) > 48 * 1024):
            raise ValueError('The Shelf catalogue contains an invalid or repeated listing.')
        starter.upstream_origin(entry['source_url'])
        identities.add(entry['id'])
    return dict(sequence=data['sequence'], revision=hashlib.sha256(message).hexdigest(), entries=data['entries'])


class ShelfCatalogue:
    def __init__(self, path, fetch, valid_entry, *, public_key=PUBLIC_KEY):
        self.path, self.fetch, self.valid_entry = path, fetch, valid_entry
        self.public_key = public_key
        self.current = None

    def verify(self, raw):
        return signed_list(raw, self.valid_entry, self.public_key)

    def local(self):
        if self.current is None:
            try:
                with open_regular(self.path) as stream:
                    self.current = self.verify(stream.read(MAX_LIST + 1))
            except (OSError, ValueError, TypeError, KeyError, RecursionError):
                self.current = dict(sequence=0, **starter.public())
        return self.current

    def selected(self, identity, expected):
        entry = next((e for e in self.local()['entries'] if e['id'] == identity and e['digest'] == expected), None)
        if entry is None:
            raise ValueError('The Shelf entry changed. Reopen it before installing.')
        # Only the matching shipped manifest can grant offline installation.
        try:
            shipped = starter.selected(identity, expected)
        except ValueError:
            return dict(entry, **starter.upstream_origin(entry['source_url']))
        if starter.preview_digest(shipped) != starter.preview_digest(entry):
            raise ValueError('The Shelf preview differs from the shipped package.')
        return shipped

    def download(self):
        raw = self.fetch(starter.FEED_URL, MAX_LIST, check=lambda: None, deadline=time.monotonic() + 30)
        return raw, self.verify(raw)

    def accept(self, raw, verified):
        current = self.local()
        if (verified['sequence'] < current['sequence']
                or verified['sequence'] == current['sequence'] and verified['revision'] != current['revision']):
            raise ValueError('The published Shelf catalogue is older or conflicts with the saved revision.')
        if verified['revision'] != current['revision']:
            atomic_write(self.path, raw, prefix='.shelf-list-', published=lambda: setattr(self, 'current', verified))
        return self.current
