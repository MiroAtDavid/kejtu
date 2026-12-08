"""Narrow no-loss contract for Ollama; metadata is not a tokenizer or setting.

R028 observed exact full-GUIDE fit and typed overflow refusal for one version /
model digest / operating profile: the table entry below. Any other combination
qualifies only through evidence this process collected itself: one synthetic
oversized request, holding no user content, which the runtime refused with the
typed context error at the saved window. Do not extend either path from version
labels or advertised model capacity alone.
"""
import json
import re
import sys
from urllib.error import HTTPError, URLError
from urllib.request import ProxyHandler, Request as HttpRequest, build_opener

from ...core.records import Failure, Profile
from ._transport import NoRedirect, worker as transport_worker

VERSION = '0.30.11'
MODEL = 'qwen3.5:9b'
DIGEST = '6488c96fa5faab64bb65cbd30d4289e20e6130ef535a93ef9a49f42eda893ea7'
METADATA_BYTES = 262144
REJECTION_BYTES = 8192
# The oldest runtime with an observed typed refusal (R028). Older or oddly
# labelled runtimes are not tried: a server that cuts instead of refusing would
# read a whole window for nothing. The label only permits the attempt; the
# observed refusal is the evidence.
SELF_TEST_VERSION = (0, 30, 11)
SELF_TEST_SECONDS = 60
SELF_TEST_FACTOR = 8
SELF_TEST_BYTES = 8 * 1024 * 1024
SELF_TEST_VARIANTS = 4
_LINE = 'line {:06d}: alpha beta gamma delta epsilon zeta eta theta iota kappa lambda\n'


def characterized(profile):
    return (profile.provider == 'ollama' and profile.model == MODEL
            and profile.context_limit == 16384 and profile.generation_limit == 4096
            and profile.thinking_level is True)


def chat_payload(profile, messages):
    """The fixed part of every chat request, shared by generation and the self-test."""
    return {'model': profile.model, 'messages': messages, 'stream': False,
        'think': profile.thinking_level,
        # Preserve the reference runtime's no-loss request contract. Server
        # defaults may discard history/shift context; never request that fallback.
        # These flags alone are NOT validated runtime capability or token counts:
        # unknown servers still receive conservative admission, never blind probes.
        'truncate': False, 'shift': False,
        # Saved request policy, not exclusive server ownership or a billing timer.
        'keep_alive': -1 if profile.keep_loaded else 600,
        'options': {'num_ctx': profile.context_limit, 'num_predict': profile.generation_limit}}


def context_rejection(raw: bytes):
    """Decode only the explicit typed context rejection, not arbitrary HTTP 400.

    Some Ollama runtimes wrap the runner's JSON envelope in an error string.
    Unwrap at most that one known layer, with a fixed total byte bound. Returns
    (input tokens, context tokens) or None. Counts corroborate input overflow;
    they never become request accounting anchors.
    """
    if len(raw) > REJECTION_BYTES:
        return None
    try:
        envelope = json.loads(raw)
        error = envelope.get('error') if isinstance(envelope, dict) else None
        if isinstance(error, str):
            nested = json.loads(error)
            error = nested.get('error') if isinstance(nested, dict) else None
        if not isinstance(error, dict):
            return None
        size, capacity = error.get('n_prompt_tokens'), error.get('n_ctx')
        if (type(error.get('code')) is int and error['code'] == 400
                and error.get('type') == 'exceed_context_size_error'
                and type(size) is int and type(capacity) is int and size > capacity > 0):
            return size, capacity
        return None
    except (ValueError, UnicodeError, RecursionError):
        return None


def _get(profile, path, timeout, opener):
    request = HttpRequest(profile.endpoint.rstrip('/') + path,
        headers={'Accept-Encoding': 'identity'}, method='GET')
    try:
        with opener.open(request, timeout=timeout) as response:
            if response.headers.get('Content-Encoding', 'identity') != 'identity':
                raise Failure('invalid_response', 'Runtime metadata used unsupported compression.')
            raw = response.read(METADATA_BYTES + 1)
        if len(raw) > METADATA_BYTES:
            raise Failure('response_size', 'Runtime metadata exceeded its fixed transport bound.')
        value = json.loads(raw)
        if not isinstance(value, dict):
            raise ValueError
        return value
    except HTTPError as error:
        error.close()
        raise Failure('provider_http', 'Runtime metadata request failed; no generation or retry was sent.') from None
    except (URLError, TimeoutError, OSError):
        raise Failure('provider_unavailable', 'Runtime metadata transport failed.') from None
    except (ValueError, UnicodeError, RecursionError):
        raise Failure('invalid_response', 'Runtime metadata was not a bounded JSON object.') from None


def _selected(profile, models):
    # Alias disagreement or duplicate names are ambiguous, not validation.
    if not isinstance(models, list):
        return None
    selected = [entry for entry in models if isinstance(entry, dict)
                and (entry.get('name') == profile.model or entry.get('model') == profile.model)]
    if (len(selected) == 1 and selected[0].get('name') == profile.model
            and selected[0].get('model') == profile.model):
        return selected[0]
    return None


def _variants(profile, models):
    """Sorted digests of every installed entry carrying exactly this name, else None.

    Observed on Ollama 0.40.0 (6 December 2026): one name is listed once per
    engine, each entry with its own digest. Outside the characterized table such
    a name is one model, bound to all of its digests together. Alias
    disagreement, a missing or repeated digest, or more entries than a few
    engines stay ambiguous.
    """
    if not isinstance(models, list):
        return None
    selected = [entry for entry in models if isinstance(entry, dict)
                and (entry.get('name') == profile.model or entry.get('model') == profile.model)]
    digests = [entry.get('digest') for entry in selected]
    if (not 0 < len(selected) <= SELF_TEST_VARIANTS
            or any(entry.get('name') != profile.model or entry.get('model') != profile.model for entry in selected)
            or any(not isinstance(digest, str) or not re.fullmatch(r'[0-9a-f]{64}', digest) for digest in digests)
            or len(set(digests)) != len(digests)):
        return None
    return sorted(digests)


def profile_key(profile):
    """What a self-collected observation is bound to, besides the runtime itself."""
    return [profile.endpoint, profile.model, profile.context_limit,
            profile.generation_limit, profile.thinking_level]


def _evidence(value, profile):
    """A well-formed observation for exactly this operating profile, else None."""
    if (isinstance(value, dict) and set(value) == {'version', 'digests', 'profile'}
            and isinstance(value['version'], str) and 0 < len(value['version']) <= 64
            and isinstance(value['digests'], list) and 0 < len(value['digests']) <= SELF_TEST_VARIANTS
            and all(isinstance(digest, str) and re.fullmatch(r'[0-9a-f]{64}', digest) for digest in value['digests'])
            and all(a < b for a, b in zip(value['digests'], value['digests'][1:]))
            and value['profile'] == profile_key(profile)):
        return value
    return None


def observed(profile, timeout, opener):
    """Current (version, digests) of one unambiguously named installed model, else None."""
    version = _get(profile, '/api/version', timeout, opener).get('version')
    if not isinstance(version, str) or not 0 < len(version) <= 64:
        return None
    digests = _variants(profile, _get(profile, '/api/tags', timeout, opener).get('models'))
    if digests is None:
        return None
    return version, digests


def verified(profile, timeout, *, opener=None, evidence=None):
    if characterized(profile):
        opener = opener or build_opener(ProxyHandler({}), NoRedirect())
        if _get(profile, '/api/version', timeout, opener).get('version') != VERSION:
            return False
        entry = _selected(profile, _get(profile, '/api/tags', timeout, opener).get('models'))
        return entry is not None and entry.get('digest') == DIGEST
    # Outside the table only this process's own observation counts, and only
    # while the runtime still reports the version and digests it was made with.
    evidence = _evidence(evidence, profile)
    if evidence is None or profile.provider != 'ollama':
        return False
    opener = opener or build_opener(ProxyHandler({}), NoRedirect())
    if _get(profile, '/api/version', timeout, opener).get('version') != evidence['version']:
        return False
    return _variants(profile, _get(profile, '/api/tags', timeout, opener).get('models')) == evidence['digests']


def testable(version):
    match = re.fullmatch(r'(\d{1,4})\.(\d{1,4})\.(\d{1,4})', version)
    return match is not None and tuple(int(part) for part in match.groups()) >= SELF_TEST_VERSION


def self_test(profile, timeout, opener):
    """One synthetic oversized request. True: typed refusal at the saved window.

    False: the runtime answered, refused differently or reported another window.
    None: transport failure or timeout, which says nothing either way. The
    request holds generated filler only: no instructions, user text or tools, so
    a runtime that cuts it loses nothing. One reply token bounds what such a
    runtime may write; it is never used.
    """
    size = SELF_TEST_FACTOR * profile.context_limit
    if size > SELF_TEST_BYTES:
        return False
    count = size // len(_LINE.format(0)) + 1
    payload = chat_payload(profile, [{'role': 'user', 'content': ''.join(_LINE.format(n) for n in range(count))}])
    payload['options']['num_predict'] = 1
    request = HttpRequest(profile.endpoint.rstrip('/') + '/api/chat',
        data=json.dumps(payload, ensure_ascii=False).encode('utf-8'),
        headers={'Content-Type': 'application/json', 'Accept-Encoding': 'identity'}, method='POST')
    try:
        with opener.open(request, timeout=min(timeout, SELF_TEST_SECONDS)):
            # Any completed answer means the runtime did not refuse. Nothing is read.
            return False
    except HTTPError as error:
        try:
            raw = (error.read(REJECTION_BYTES + 1)
                   if error.code == 400 and error.headers.get('Content-Encoding', 'identity') == 'identity' else b'')
        except (OSError, ValueError, TypeError, AttributeError):
            raw = b''
        finally:
            error.close()
        found = context_rejection(raw)
        return found is not None and found[1] == profile.context_limit
    except (URLError, TimeoutError, OSError):
        return None


def exchange(packet):
    profile = Profile(**packet['profile'])
    if characterized(profile):
        return json.dumps({'verified': verified(profile, packet['timeout'])}).encode()
    if packet.get('self_test') is not True or profile.provider != 'ollama':
        return json.dumps({'verified': False, 'decided': True}).encode()
    opener = build_opener(ProxyHandler({}), NoRedirect())
    current = observed(profile, packet['timeout'], opener)
    if current is None:
        return json.dumps({'verified': False, 'decided': False}).encode()
    known = _evidence(packet.get('evidence'), profile)
    if known is not None and (known['version'], known['digests']) == current:
        return json.dumps({'verified': True, 'evidence': known}).encode()
    if not testable(current[0]):
        return json.dumps({'verified': False, 'decided': True}).encode()
    outcome = self_test(profile, packet['timeout'], opener)
    if outcome is True:
        return json.dumps({'verified': True, 'evidence': {
            'version': current[0], 'digests': current[1], 'profile': profile_key(profile)}}).encode()
    if outcome is False:
        return json.dumps({'verified': False, 'decided': True}).encode()
    # The request left and nothing came back. The owner counts these; a runtime
    # that could not be reached at all never gets here and is not counted.
    return json.dumps({'verified': False, 'decided': False, 'sent': True}).encode()


if __name__ == '__main__':
    if sys.argv[1:] != ['--worker']:
        raise SystemExit('This module is an internal metadata worker.')
    raise SystemExit(transport_worker(exchange))
