"""A generated picture has its own budget. No picture bytes belong in a chat receipt."""
import json
import re

from .records import Failure

MAX_BYTES = 24 * 1024 * 1024
CHUNK = 768 * 1024
MAX_PROMPT = 8192
PROVIDERS = ('openrouter', 'openai', 'google')


def validate_prompt(prompt):
    if (not isinstance(prompt, str) or not prompt.strip() or '\0' in prompt
            or len(prompt.encode('utf-8', 'replace')) > MAX_PROMPT
            or re.search('data:image/', prompt, re.I)):
        raise Failure('picture_prompt', 'Enter a text prompt up to 8,192 bytes without embedded pictures.')
    try:
        prompt.encode()
    except UnicodeError:
        raise Failure('picture_prompt', 'Use valid text in the picture prompt.') from None
    return prompt


def validate_model(provider, model):
    pattern = {'openrouter': r'[\w.-]+/[\w.:-]+', 'openai': r'gpt-image-[\w.-]+',
               'google': r'gemini-[\w.-]+'}.get(provider)
    if (not pattern or not isinstance(model, str) or len(model) > 160
            or not re.fullmatch(pattern, model, re.ASCII) or '..' in model
            or model in ('openrouter/auto', 'openrouter/free')):
        raise Failure('picture_model', 'Choose a named image model for this provider.')


TOOLS = ('create_picture', 'list_pictures', 'read_picture')


def _tool(name, description, fields, required):
    return {'type': 'function', 'function': {
        'name': name, 'description': description,
        'parameters': {'type': 'object', 'additionalProperties': False, 'properties': fields,
                       'required': required}}}


SCHEMA = _tool('create_picture',
    'Generate or edit only when requested. One picture per message. Never use to inspect. '
    'Send only visual instructions. Respect approval status. Never invent a link.',
    {'prompt': {'type': 'string', 'description': 'Self-contained image instructions, up to 8192 UTF-8 bytes.'},
     'source': {'type': 'string', 'description': 'new, previous (last inspected or latest), or exact picture_id '
                'from this chat to edit that original. Explicit user selection takes priority.'}},
    ['prompt', 'source'])

LIST = _tool('list_pictures',
    'Earlier generated pictures in this chat, oldest first. Use for first/older versions. '
    'Prompts describe requests only. Use read_picture to see the actual result.',
    {'after': {'type': 'string', 'description': 'Empty for first page, then next_after.'}}, ['after'])

READ = _tool('read_picture',
    'Inspect one generated picture in this chat as a preview. Use before answering about appearance, '
    'including colours. No generation. Get IDs from the current picture list or list_pictures.',
    {'picture_id': {'type': 'string'}}, ['picture_id'])


def arguments(call):
    try:
        args = json.loads(call.arguments)
        if isinstance(args, dict):
            if call.name == 'list_pictures' and set(args) <= {'after'}:
                after = args.get('after', '')
                if isinstance(after, str) and (not after or re.fullmatch('[a-f0-9]{32}', after)):
                    return dict(after=after)
            if call.name == 'read_picture' and set(args) == {'picture_id'}:
                if isinstance(args['picture_id'], str) and re.fullmatch('[a-f0-9]{32}', args['picture_id']):
                    return args
            if call.name == 'create_picture' and set(args) == {'prompt', 'source'}:
                source = args['source']
                if isinstance(source, str) and (source in ('new', 'previous') or re.fullmatch('[a-f0-9]{32}', source)):
                    validate_prompt(args['prompt'])
                    return args
    except (ValueError, TypeError, RecursionError):
        pass
    raise Failure('picture_arguments', 'Use the named picture tool fields and an exact ID from this chat.')
