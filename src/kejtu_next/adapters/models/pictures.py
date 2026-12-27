"""Explicit, single-attempt image transport. Keys travel only over the owned child's stdin."""
import asyncio
import base64
import hashlib
import json
import math
from pathlib import Path
import sys
from urllib.error import HTTPError
from urllib.request import build_opener, ProxyHandler, Request

from ...core.credentials import validate_key
from ...core.pictures import MAX_BYTES, validate_model, validate_prompt
from ...core.records import Failure
from ...core.vision import inspect_image
from . import _openrouter
from ._transport import NoRedirect

GOOGLE = 'https://generativelanguage.googleapis.com/v1beta/interactions'
MAX_WIRE = 4 * ((MAX_BYTES+2)//3) + 2 * 1024 * 1024
ERRORS = {
    'authorization': 'Check the image provider API key and model access.',
    'credits': 'Check credits with the image provider.',
    'limited': 'The image provider is rate limited.',
    'rejected': 'The provider rejected the request. Check the image model and editing support.',
    'missing': 'No supported picture returned. Check provider activity before trying again.',
    'oversize': 'The image response exceeded the picture size limit. Check provider activity.',
    'unknown': 'No confirmed result. A charge is possible. Check provider activity before trying again.',
}


def request(provider, model, key, prompt, source=None):
    validate_model(provider, model)
    validate_prompt(prompt)
    key = validate_key(key)
    headers = {'Content-Type':'application/json','Accept-Encoding':'identity'}
    payload = dict(model=model, prompt=prompt)
    if source:
        mime, encoded = source
        if mime not in ('image/png','image/jpeg'):
            raise ValueError
        url = f'data:{mime};base64,{encoded}'
    if provider == 'google':
        endpoint = GOOGLE
        headers['x-goog-api-key'] = key
        inputs = [dict(type='text', text=prompt)]
        if source:
            inputs.append(dict(type='image', mime_type=mime, data=encoded))
        payload = dict(model=model, input=inputs, store=False,
                       response_format=dict(type='image', mime_type='image/png'))
    else:
        headers['Authorization'] = 'Bearer ' + key
        if provider == 'openrouter':
            headers.update(_openrouter.APP_HEADERS)
            endpoint = 'https://openrouter.ai/api/v1/images'
            payload['provider'] = dict(allow_fallbacks=False)
            if model == 'google/gemini-nano-banana-2.1':
                payload.update(n=1, resolution='1K')
            if source:
                payload['input_references'] = [dict(type='image_url', image_url=dict(url=url))]
        else:
            endpoint = 'https://api.openai.com/v1/images/' + ('edits' if source else 'generations')
            if source:
                payload['images'] = [dict(image_url=url)]
    return Request(endpoint, json.dumps(payload,ensure_ascii=False).encode(),headers,method='POST')


def parse(provider, body, key):
    """Admit one complete raster only. Ignore text, signatures and upstream URLs."""
    if len(body) > MAX_WIRE:
        return dict(error='oversize')
    try:
        envelope = json.loads(body)
        if envelope.get('error'):
            raise ValueError
        if provider == 'google':
            if envelope.get('status') != 'completed':
                raise ValueError
            item, = [part for step in envelope['steps'] if step.get('type')=='model_output'
                     for part in step['content'] if part.get('type') == 'image']
            encoded = item['data']
            mime = item.get('mime_type')
        else:
            item, = envelope['data']
            encoded = item['b64_json']
            mime = item.get('media_type')
        if not isinstance(encoded,str) or len(encoded) > 4*((MAX_BYTES+2)//3):
            return dict(error='oversize')
        mime = mime or ('image/png' if encoded.startswith('iVBOR') else 'image/jpeg')
        checked = inspect_image(mime, encoded, maximum=MAX_BYTES, side=8192)
        raw = base64.b64decode(checked['data'])
        if key.encode() in raw or checked['width'] * checked['height'] > 32*1024*1024:
            raise ValueError
        usage = envelope.get('usage')
        cost = usage.get('cost') if isinstance(usage,dict) else None
        if type(cost) not in (int,float) or not 0 <= cost <= 1000000 or not math.isfinite(cost):
            cost = None
        return dict(image=checked,cost=cost)
    except (ValueError,TypeError,IndexError,KeyError,AttributeError,RecursionError):
        return dict(error='missing')


def exchange(packet, opener=None):
    req = request(**packet)
    try:
        client = opener or build_opener(ProxyHandler({}), NoRedirect())
        with client.open(req, timeout=165) as response:
            if response.headers.get('Content-Encoding','identity') != 'identity':
                return dict(error='missing')
            return parse(packet['provider'], response.read(MAX_WIRE+1), packet['key'])
    except HTTPError as exc:
        exc.close()
        return dict(error={401:'authorization',403:'authorization',402:'credits',429:'limited',
                           400:'rejected',404:'rejected',422:'rejected'}.get(exc.code,'unknown'))
    except OSError:
        return dict(error='unknown')


async def generate(provider, model, key, prompt, source):
    environment = {'PYTHONPATH': str(Path(__file__).resolve().parents[3]), 'PYTHONDONTWRITEBYTECODE':'1'}
    if sys.platform == 'win32':
        from ._windows_transport_deadline import system_environment
        environment.update(system_environment())
    process = None
    try:
        packet = dict(provider=provider, model=model, key=key, prompt=prompt, source=None)
        if source:
            packet['source'] = [source[0],base64.b64encode(source[1]).decode()]
        async with asyncio.timeout(180):
            process = await asyncio.create_subprocess_exec(
                sys.executable,'-B','-S','-P','-m',__name__,'--worker',env=environment,
                stdin=asyncio.subprocess.PIPE,stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.DEVNULL)
            out, _ = await process.communicate(json.dumps(packet).encode())
            if process.returncode or len(out) > MAX_WIRE:
                raise ValueError
            result = json.loads(out)
            if result.get('error'):
                raise Failure('picture_provider', ERRORS[result['error']])
            image = result['image']
            image['raw'] = base64.b64decode(image.pop('data'),validate=True)
            if hashlib.sha256(image['raw']).hexdigest() != image['sha256']:
                raise ValueError
            return image, result['cost']
    except (OSError,ValueError,KeyError,TypeError,TimeoutError,RecursionError):
        raise Failure('picture_provider', ERRORS['unknown']) from None
    finally:
        if process and process.returncode is None:
            try:
                process.kill()
            except ProcessLookupError:
                pass
            await process.communicate()


if __name__ == '__main__' and sys.argv[1:] == ['--worker']:
    try:
        value = exchange(json.loads(sys.stdin.buffer.read(MAX_WIRE+1)))
        sys.stdout.buffer.write(json.dumps(value, allow_nan=False).encode())
    except Exception:
        sys.exit(1)
