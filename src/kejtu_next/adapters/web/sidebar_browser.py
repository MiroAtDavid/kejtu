"""A user-operated, temporary browser. No planner, model, file or archive access."""
import asyncio
import base64
from contextlib import ExitStack
from http.client import HTTPConnection, HTTPException
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

from ...core.records import Failure
from .html_preview import ChromiumSession, MAX_ASSET, checked_command
from .network import public_proxy, public_url

HELPER = Path(__file__).with_suffix('.cjs')


def fail(detail):
    return Failure('sidebar_browser', detail)


def destination(address):
    """Only address-bar navigation can choose the local origin for a fresh sandbox."""
    if (not isinstance(address, str) or not 1 <= len(address) <= 2048
            or re.search(r'[\x00-\x20\x7f\\]', address)):
        raise fail('Enter a complete HTTP or HTTPS address without spaces.')
    try:
        parsed = urlsplit(address)
        if (parsed.scheme == 'http' and re.fullmatch(r'(?:localhost|127\.0\.0\.1):[0-9]{4,5}', parsed.netloc)
                and 1024 <= parsed.port <= 65535 and parsed.port != 1431):
            return parsed.netloc
        public_url(address)
        if parsed.port == 0:
            raise ValueError()
    except (ValueError, UnicodeError):
        raise fail('Use a public web address or a local development address such as http://localhost:5173.') from None
    return None


def local_resource(origin, address):
    # This Chromium process has no network. Forward only a read of the exact
    # loopback origin typed by the user, without cookies, credentials or redirects.
    if not origin or destination(address) != origin:
        return {}
    parsed = urlsplit(address)
    path = parsed.path or '/'
    if path.startswith('//'):
        return {}
    if parsed.query:
        path += '?' + parsed.query
    connection = HTTPConnection('127.0.0.1', parsed.port, timeout=4)
    try:
        connection.request('GET', path, headers={'Host': origin, 'Connection': 'close'})
        response = connection.getresponse()
        if response.status not in (200, 404):
            return {}
        body = response.read(MAX_ASSET + 1)
        if len(body) > MAX_ASSET:
            return {}
        return {'status': response.status, 'mime': response.getheader('Content-Type', 'text/plain'),
                'data': base64.b64encode(body).decode('ascii')}
    finally:
        connection.close()


def command(data):
    if not isinstance(data, dict) or not isinstance(action := data.get('action'), str):
        raise fail('Choose a browser action.')
    if action in ('back', 'forward', 'reload') and set(data) == {'action'}:
        return action
    if action == 'navigate' and set(data) == {'action', 'url'}:
        return action
    if action == 'open':
        if 'url' not in data:
            raise fail('Enter a web address.')
        checked_command({**{k: v for k, v in data.items() if k != 'url'}, 'action': 'resize'})
        return action
    return checked_command(data)


class SidebarBrowser(ChromiumSession):
    def __init__(self, root, web_enabled):
        super().__init__()
        self.root = root
        self.web_enabled = web_enabled
        self.origin = self.viewport = self.proxy = None
        self.resources = ExitStack()

    async def _stop(self):
        self.resources.close()
        self.origin = self.viewport = self.proxy = None
        await super()._stop()

    def _access(self):
        if self.origin is None:
            if not self.web_enabled():
                raise fail('Enable Web in Settings to browse public pages.')
            if self.proxy and not self.proxy.consume():
                raise fail('This browsing session reached its limit. Enter the address to start a new one.')

    async def _exchange(self, data):
        await self._write(data)
        total = 0
        for _ in range(257):
            msg = json.loads(await self.process.stdout.readline())
            self._access()
            if 'resource' not in msg:
                if 'frame' not in msg:
                    raise fail('That page could not be displayed. Check the address and try again.')
                frame = msg['frame']
                if destination(frame['url']) != self.origin:
                    raise fail('This page left the selected site. Enter a new address to continue.')
                # Never turn the address (including query tokens) into a chat caption.
                return dict(frame, path='')
            if not self.origin:
                raise fail('This browsing session cannot read local resources.')
            try:
                reply = await asyncio.to_thread(local_resource, self.origin, msg.get('url'))
            except (OSError, ValueError, HTTPException, Failure):
                reply = {}
            total += len(reply.get('data', ''))
            if total > 44_740_000:
                raise fail('The page requested too much data at once.')
            await self._write(dict(reply, resource=msg['resource']))
        raise fail('The page requested too many resources at once.')

    async def control(self, session, data):
        if not isinstance(session, str) or not re.fullmatch('[a-f0-9]{32}', session):
            raise fail('Reopen the browser tab.')
        action = command(data)
        async with self.lock:
            if action == 'close':
                if self.owner == session:
                    await self._stop()
                return {}
            if action != 'open' and (session != self.owner or not self.process or self.process.returncode is not None):
                raise fail('The browser closed. Enter an address to start again.')
            try:
                async with asyncio.timeout(18):
                    if action in ('open', 'resize'):
                        self.viewport = {k: data[k] for k in ('width', 'height', 'theme', 'motion')}
                    if action in ('open', 'navigate'):
                        origin = destination(data['url'])
                        if action == 'open' or origin != self.origin:
                            viewport = self.viewport
                            await self._stop()
                            self.owner, self.origin, self.viewport = session, origin, viewport
                            self._access()
                            await self._launch(self.root, HELPER, offline=origin is not None)
                            data = dict(viewport, action='open', url=data['url'], origin=origin)
                            if origin is None:
                                self.proxy = self.resources.enter_context(public_proxy(timeout=1800))
                                data.update(port=self.proxy.server_port, password=self.proxy.password)
                    self._access()
                    if action == 'check':
                        return {}
                    return await self._exchange(data)
            except BaseException as error:
                await self._stop()
                if isinstance(error, (TimeoutError, OSError, ValueError)):
                    raise fail('The browser could not load this page. Check the address and Chromium runtime.') from None
                raise
