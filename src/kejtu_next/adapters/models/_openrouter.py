"""OpenRouter's additions to Chat Completions, isolated from other suppliers."""
import json

from ...core.providers import provider
from ...core.records import Failure


# Public app identity is constant across users, devices, accounts and chats.
# Send only on OpenRouter generation requests, never on a key check.
APP_HEADERS = {'HTTP-Referer': 'https://kejtu.com', 'X-OpenRouter-Title': 'Kejtu'}


def check_chat_output(message):
    # A provider may emit pictures alongside text. Never claim success after dropping an image.
    if message.get('images'):
        from ._failures import RequestFailure
        raise RequestFailure('openrouter_picture', 'OpenRouter')


def parameters(profile):
    # A model slug owns the route. Do not retry at another supplier or let a
    # remote transform silently remove evidence already admitted by the ledger.
    route = dict(allow_fallbacks=False, require_parameters=True)
    if profile.model.endswith(':free'):
        route['max_price'] = dict(prompt=0, completion=0)
    options = dict(provider=route, plugins=[dict(id='context-compression', enabled=False)])
    # The default leaves reasoning entirely up to the selected model. Sending
    # even a false flag would exclude models without a reasoning parameter.
    if profile.thinking_level is not True:
        options['reasoning'] = dict(effort=profile.thinking_level or 'none')
    return options


def overflow(error):
    if not isinstance(error, dict):
        return False
    metadata = error.get('metadata')
    return (error.get('error_type') == 'context_length_exceeded'
            or isinstance(metadata, dict) and metadata.get('error_type') == 'context_length_exceeded')


def check_event(event):
    if not isinstance(event, dict):
        raise ValueError
    error = event.get('error')
    if error is not None:
        if overflow(error):
            raise Failure('provider_context_limit', 'OpenRouter rejected oversized input.')
        raise Failure('provider_interrupted', 'OpenRouter did not complete this request.')
    metadata = event.get('openrouter_metadata')
    if metadata is not None:
        if not isinstance(metadata, dict) or not isinstance(metadata.get('pipeline', []), list):
            raise ValueError
        for stage in metadata.get('pipeline', []):
            if not isinstance(stage, dict):
                raise ValueError
            if stage.get('type') == 'context_compression' or stage.get('name') == 'context-compression':
                raise Failure('provider_context_limit', 'OpenRouter compressed the supplied context.')


def accounting_only(choice, finish, usage):
    # The shared parser has already verified the event ID, choice index and
    # uniqueness of this usage object. A second finish is never another delta.
    delta = choice['delta']
    return (isinstance(usage, dict) and choice.get('finish_reason') == finish
            and all(type(usage.get(k)) is int and usage[k] >= 0
                    for k in ('prompt_tokens', 'completion_tokens'))
            and set(choice) <= {'index', 'delta', 'finish_reason', 'native_finish_reason', 'logprobs'}
            and choice.get('logprobs') is None
            and delta.get('role') in (None, 'assistant')
            and all(key == 'role' or
                    key in ('content', 'reasoning', 'reasoning_content', 'refusal') and value in (None, '')
                    or key in ('tool_calls', 'reasoning_details', 'function_call') and value is None
                    for key, value in delta.items()))


def reasoning_text(message):
    value = message.get('reasoning')
    if value is None:
        value = message.get('reasoning_content')
    if value is not None and not isinstance(value, str):
        raise ValueError
    return value


def _details(value):
    if value is None:
        return []
    if not isinstance(value, list):
        raise ValueError
    for part in value:
        if not isinstance(part, dict):
            raise ValueError
        field = {'reasoning.text': 'text', 'reasoning.summary': 'summary',
                 'reasoning.encrypted': 'data'}[part['type']]
        if not isinstance(part.get(field), str):
            if field != 'text' or part.get('text') is not None or not part.get('signature'):
                raise ValueError
        if any(part.get(k) is not None and not isinstance(part[k], str)
               for k in ('id', 'signature', 'format')):
            raise ValueError
        if 'index' in part and (type(part['index']) is not int or part['index'] < 0):
            raise ValueError
    return value


class StreamDetails:
    """Join consecutive fragments of one text block. Retain opaque blocks in order."""
    def __init__(self):
        self.items = []
        self.identity = {}

    def observe(self, event):
        check_event(event)
        for key in ('model', 'provider'):
            value = event.get(key)
            if value is not None and (not isinstance(value, str) or self.identity.setdefault(key, value) != value):
                raise ValueError

    def append(self, delta, assembly):
        for part in _details(delta.get('reasoning_details')):
            if part['type'] == 'reasoning.encrypted':
                assembly.charge(json.dumps(part, ensure_ascii=False))
                self.items.append(part)
                continue
            field = 'text' if part['type'] == 'reasoning.text' else 'summary'
            last = self.items[-1] if self.items else None
            text = part.get(field) or ''
            if (last and last['type'] == part['type']
                    and all(k == field or v is None or last.get(k) in (None, v) for k, v in part.items())):
                # Charge the merged block, not the repeated SSE keys and
                # metadata on every token. The SSE reader bounds the raw wire.
                assembly.charge(text)
                extra = {k: v for k, v in part.items() if k != field and v is not None and last.get(k) is None}
                if extra:
                    assembly.charge(json.dumps(extra, ensure_ascii=False))
                    last.update(extra)
                if text:
                    last[field].append(text)
            else:
                assembly.charge(json.dumps(part, ensure_ascii=False))
                self.items.append({**part, field: [text]})

    def finish(self):
        for part in self.items:
            if part['type'] != 'reasoning.encrypted':
                field = 'text' if part['type'] == 'reasoning.text' else 'summary'
                part[field] = ''.join(part[field])
        return self.items


def state(message):
    # Do not send both the plain alias and the signed blocks. The latter are
    # the authoritative continuation when the provider supplies both.
    details = _details(message.get('reasoning_details'))
    text = reasoning_text(message)
    if not details and not text:
        return ''
    fields = dict(reasoning_details=details) if details else dict(reasoning=text)
    return json.dumps(dict(format=provider('openrouter').reasoning_state_format, **fields),
                      separators=(',', ':'), ensure_ascii=False, allow_nan=False)


def replay(value):
    if not value:
        return {}
    try:
        data = json.loads(value)
        if data.pop('format') != provider('openrouter').reasoning_state_format:
            raise ValueError
        if set(data) == {'reasoning_details'} and _details(data['reasoning_details']):
            return data
        if set(data) == {'reasoning'} and isinstance(data['reasoning'], str):
            return data
    except (ValueError, KeyError, TypeError, AttributeError, RecursionError):
        pass
    raise Failure('provider_state_integrity', 'Invalid OpenRouter continuation. No request was sent.')
