"""Offline Chromium for a module document or a single linked file. Host paths stay private."""
import asyncio
import base64
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import signal
import subprocess
import sys
import tempfile

from ...core.records import Failure
from ...core.vision import inspect_image

HELPER = Path(__file__).with_suffix('.cjs')
TYPES = {
    '.html': 'text/html; charset=utf-8', '.htm': 'text/html; charset=utf-8',
    '.css': 'text/css; charset=utf-8', '.js': 'text/javascript; charset=utf-8',
    '.mjs': 'text/javascript; charset=utf-8', '.json': 'application/json',
    '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.gif': 'image/gif',
    '.webp': 'image/webp', '.avif': 'image/avif', '.svg': 'image/svg+xml', '.ico': 'image/x-icon',
    '.woff': 'font/woff', '.woff2': 'font/woff2', '.ttf': 'font/ttf', '.otf': 'font/otf',
    '.mp3': 'audio/mpeg', '.mp4': 'video/mp4', '.webm': 'video/webm',
}
MAX_ASSET = 8 * 1024 * 1024
SPECIAL_KEYS = {'Enter', 'Tab', 'Backspace', 'Delete', 'Escape', 'Space', 'Home', 'End',
                'ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight', 'PageUp', 'PageDown', 'Insert'}
FIELDS = {
    'open': {'width', 'height', 'theme', 'motion', 'sha256'},
    'resize': {'width', 'height', 'theme', 'motion'}, 'frame': set(), 'check': set(), 'close': set(),
    'pointer': {'x', 'y', 'phase'}, 'click': {'x', 'y'}, 'scroll': {'x', 'y', 'dx', 'dy'},
    'key': {'key'}, 'text': {'text'},
}


def fail(detail):
    return Failure('material_preview', detail)


def checked_command(data, *, for_chat=False, linked=False):
    if not isinstance(data, dict) or not isinstance(data.get('action'), str):
        raise fail('Choose a preview action.')
    action = data['action']
    fields = FIELDS.get(action)
    if fields is None or (action == 'click' and not for_chat):
        raise fail('Use the controls for this preview.')
    if linked and action == 'open':
        fields = (fields - {'sha256'}) | {'version_id'}
    if for_chat and action == 'open':
        fields = fields - {'sha256'}  # Chat opens the exact bytes read now; the editor pins its saved revision.
    if set(data) != fields | {'action'}:
        raise fail('Use the controls for this preview.')
    if action in ('open', 'resize'):
        if (any(type(data[k]) is not int or not 1 <= data[k] <= 4096 for k in ('width', 'height'))
                or data['width'] * data['height'] > 8_500_000
                or data['theme'] not in ('light', 'dark') or data['motion'] not in ('reduce', 'no-preference')):
            raise fail('Use a smaller preview viewport.')
    if action == 'open' and not for_chat:
        revision = data['version_id' if linked else 'sha256']
        if not isinstance(revision, str) or not re.fullmatch('[0-9a-f]{64}', revision):
            raise fail('Reload the saved HTML file before previewing it.')
    if action in ('pointer', 'click', 'scroll'):
        if any(type(data[k]) is not int or not 0 <= data[k] < 4096 for k in ('x', 'y')):
            raise fail('The preview pointer is outside the page.')
        if action == 'pointer' and data['phase'] not in ('move', 'up', 'down'):
            raise fail('Choose a preview pointer action.')
        if action == 'scroll' and any(type(data[k]) is not int or abs(data[k]) > 16384 for k in ('dx', 'dy')):
            raise fail('Use a smaller scroll distance.')
    if action == 'text' and (not isinstance(data['text'], str) or not 1 <= len(data['text']) <= 256):
        raise fail('Enter up to 256 characters at a time.')
    if action == 'key':
        key = data['key']
        if not isinstance(key, str) or len(key) > 64:
            raise fail('Use a preview key.')
        *modifiers, key = key.split('+')
        if (len(modifiers) > 4 or any(m not in ('Shift', 'Control', 'Alt', 'Meta') for m in modifiers)
                or key not in SPECIAL_KEYS and not re.fullmatch('[a-zA-Z0-9]', key)):
            raise fail('Use a supported preview key.')
    return action


class ChromiumSession:
    """One bounded private pipe, process group and disposable browser profile."""
    def __init__(self):
        self.lock = asyncio.Lock()
        self.process = self.cache = self.owner = None

    async def _launch(self, root, helper, *, offline):
        if sys.platform == 'linux':
            from .reader import linux_browser_sandbox
            runtime = root / '.state/mcp-runtime'
            module = runtime / 'playwright/node_modules/playwright'
            if not (module / 'package.json').is_file() or not (runtime / 'browsers').is_dir():
                raise fail('The local preview needs Kejtu’s installed Chromium runtime.')
            args = linux_browser_sandbox(root, offline=offline) + ['--', '/usr/bin/node', str(helper), str(module)]
            env = {'PATH': '/usr/bin:/bin', 'HOME': '/tmp', 'LANG': 'C.UTF-8',
                   'PLAYWRIGHT_BROWSERS_PATH': str(runtime / 'browsers')}
            options = {'start_new_session': True}
        elif sys.platform == 'win32' and helper == HELPER:
            from ..mcp.windows_runtime import environment
            self.cache = tempfile.TemporaryDirectory(prefix='kejtu-html-preview-', ignore_cleanup_errors=True)
            env = environment(Path(self.cache.name))
            args = [sys.executable, '-B', '-s', '-m', 'kejtu_next.adapters.web.html_preview']
            options = {'creationflags': subprocess.CREATE_NO_WINDOW, 'cwd': self.cache.name}
        else:
            raise fail('This installation has no packaged local preview browser.')
        self.process = await asyncio.create_subprocess_exec(
            *args, stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL, limit=2_000_000, env=env, **options)

    async def close(self):
        async with self.lock:
            await self._stop()

    async def _stop(self):
        proc, self.process = self.process, None
        self.owner = None
        if proc is not None:
            if proc.stdin is not None:
                proc.stdin.close()
            try:
                await asyncio.wait_for(proc.wait(), 1)
            except TimeoutError:
                try:
                    if sys.platform == 'win32':
                        proc.kill()  # The wrapper owns a kill-on-close Job.
                    else:
                        os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                await proc.wait()
        if self.cache is not None:
            self.cache.cleanup()
            self.cache = None

    async def _write(self, value):
        self.process.stdin.write(json.dumps(value, separators=(',', ':')).encode() + b'\n')
        await self.process.stdin.drain()


class HtmlPreview(ChromiumSession):
    def __init__(self, materials, *, check_access=None):
        super().__init__()
        self.materials = materials
        self.check_access = check_access
        self.scope = None
        self.viewport = self.link_check = self.native_entry = None

    def for_chat(self, check_access):
        # Each foreground turn owns its browser. It cannot steer the user's open tab.
        return HtmlPreview(self.materials, check_access=check_access)

    async def _start(self):
        await self._launch(self.materials.files.host.root, HELPER, offline=True)

    async def _stop(self):
        self.scope = self.viewport = self.link_check = self.native_entry = None
        await super()._stop()

    def _native_asset(self, name, offset, digest):
        # Only the desktop scheme handler pages these bytes. Pin each asset
        # across IPC chunks and use the exact checked entry, never its parent.
        entry_path, entry = self.native_entry
        if (not isinstance(name, str) or not 1 <= len(name) <= 4096
                or any(not part or part in ('.', '..') for part in name.split('/'))
                or type(offset) is not int or not 0 <= offset < MAX_ASSET or not isinstance(digest, str)):
            return {}
        try:
            asset = entry if name == entry_path else self._asset(name)
        except (OSError, Failure):
            return {}
        if not asset:
            return {}
        mime, raw = asset
        current = hashlib.sha256(raw).hexdigest()
        if digest != (current if offset else '') or offset > len(raw):
            return {}
        return dict(mime=mime, sha256=current, size=len(raw),
                    data=base64.b64encode(raw[offset:offset+768*1024]).decode('ascii'))

    def _access(self):
        if self.check_access is not None:
            self.check_access()
        if self.link_check is not None:
            self.link_check()
            return
        course, path, _ = self.owner
        revision, root, _ = self.materials.path(course, path)
        if (revision, root) != self.scope:
            raise fail('The shared folder changed. Reopen the preview.')

    def _asset(self, name):
        if self.link_check is not None:
            return None  # Linked pages have no module and no sibling-file access.
        if not isinstance(name, str) or len(name) > 4096 or '\\' in name or '\x00' in name:
            return None
        rel = PurePosixPath(name)
        if rel.is_absolute() or not rel.parts or any(p.startswith('.') for p in rel.parts):
            return None
        mime = TYPES.get(rel.suffix.lower())
        if mime is None:
            return None
        course, _, _ = self.owner
        revision, root, target = self.materials.path(course, name)
        if (revision, root) != self.scope:
            raise fail('Folder access changed. Reopen the preview.')
        raw, info = self.materials._read(root, target, maximum=MAX_ASSET)
        if info.st_nlink != 1:
            return None
        return mime, raw

    async def _exchange(self, command, entry=None):
        await self._write(command)
        total = count = 0
        while True:
            raw = await self.process.stdout.readline()
            if not raw:
                raise fail('The local browser closed. Reload the preview.')
            msg = json.loads(raw)
            if 'resource' not in msg:
                if 'frame' not in msg:
                    raise fail('The local page could not be rendered. Reload the preview.')
                self._access()
                return msg['frame']
            self._access()
            count += 1
            if count > 256:
                raise fail('The preview requested too many resources at once.')
            result = {'resource': msg['resource']}
            try:
                asset = entry if entry and msg.get('path') == command.get('path') else self._asset(msg.get('path'))
            except (OSError, Failure):
                asset = None
            if asset:
                mime, body = asset
                total += len(body)
                if total > 32 * 1024 * 1024:
                    raise fail('The preview requested more than 32 MiB at once.')
                result.update(mime=mime, data=base64.b64encode(body).decode())
            await self._write(result)

    async def screenshot(self, course, session, payload):
        """Open a saved page or act on the current turn's page, then return its viewport."""
        data = dict(payload)
        action = data.get('action')
        include_image = data.pop('include_image', True)
        if action not in ('open', 'screenshot', 'click', 'scroll', 'key', 'text', 'resize'):
            raise fail('Choose open, screenshot, click, scroll, key, text or resize.')
        if type(include_image) is not bool or (action == 'screenshot' and not include_image):
            raise fail('Use a boolean include_image. The screenshot action always returns an image.')
        if action == 'open':
            path = data.pop('path', None)
            if (not isinstance(path, str) or not path or '\\' in path or
                    PurePosixPath(path).is_absolute() or re.match(r'^[a-zA-Z][a-zA-Z0-9+.-]*:', path)):
                raise fail('Choose an HTML path relative to the current module’s shared folder.')
            data.setdefault('width', 1024)
            data.setdefault('height', 720)
        else:
            if self.owner is None or self.owner[0] != course or self.owner[2] != session:
                raise fail('Open a project HTML page in this turn first.')
            path = self.owner[1]
        if action in ('open', 'resize'):
            data.setdefault('theme', 'light')
            data['motion'] = 'reduce'
        if action == 'screenshot':
            data['action'] = 'frame'
        frame = await self.control(course, path, session, data, for_chat=True, include_image=include_image)
        result = dict(kind='project_screenshot', path=frame['path'], width=frame['width'], height=frame['height'])
        if not include_image:
            return dict(result, visual_status='not_requested')
        header, encoded = frame['image'].split(',', 1)
        image = inspect_image(header.removeprefix('data:').removesuffix(';base64'), encoded)
        if (image['width'], image['height']) != (frame['width'], frame['height']):
            raise fail('The screenshot dimensions changed. Capture the page again.')
        return dict(result, image=image)

    async def control(self, course, path, session, data, *, for_chat=False, include_image=True,
                      conversation_id=None, host=None):
        linked = conversation_id is not None
        if linked and (course is not None or for_chat or self.check_access is not None):
            raise fail('Only the desktop can open a conversation link.')
        native = not for_chat and self.check_access is None and isinstance(data, dict)
        if native and data.get('action') == 'mount':
            checked_command({**data, 'action': 'open'}, linked=linked)
            action = 'mount'
        elif native and data.get('action') == 'asset' and set(data) == {'action', 'name', 'offset', 'digest'}:
            action = 'asset'
        else:
            action = checked_command(data, for_chat=for_chat, linked=linked)
        if not isinstance(session, str) or not re.fullmatch('[a-f0-9]{32}', session):
            raise fail('Reopen the preview.')
        owner = (('link', conversation_id) if linked else course, path, session)
        async with self.lock:
            if action == 'close':
                if owner == self.owner:
                    await self._stop()
                return {}
            if action not in ('open', 'mount') and (owner != self.owner or (
                    self.native_entry is not None and action not in ('check', 'asset')) or (
                    self.native_entry is None and (self.process is None or action == 'asset'))):
                raise fail('This preview has closed. Reopen the saved page.')
            if for_chat and action in ('click', 'scroll') and self.viewport:
                if data['x'] >= self.viewport[0] or data['y'] >= self.viewport[1]:
                    raise fail('Use pixel coordinates inside the latest screenshot.')
            try:
                async with asyncio.timeout(22):
                    entry = None
                    if action in ('open', 'mount'):
                        await self._stop()
                        if PurePosixPath(path).suffix.lower() not in ('.html', '.htm'):
                            raise fail('Choose an HTML file to preview.')
                        self.owner = owner
                        if linked:
                            raw, self.link_check = self.materials.linked_html(
                                host, conversation_id, path, data['version_id'], MAX_ASSET)
                            entry = TYPES['.html'], raw
                        else:
                            revision, root, _ = self.materials.path(course, path)
                            self.scope = revision, root
                            entry = self._asset(path)
                            if not entry:
                                raise fail('Choose a readable HTML file in the shared module folder.')
                            if not for_chat and hashlib.sha256(entry[1]).hexdigest() != data['sha256']:
                                raise fail('The HTML file changed. Reload its source before previewing it.')
                        if action == 'mount':
                            self._access()
                            self.native_entry = ('preview.html' if linked else path, entry)
                            return {'entry': self.native_entry[0]}
                        await self._start()
                    self._access()
                    if action == 'asset':
                        return self._native_asset(data['name'], data['offset'], data['digest'])
                    if action == 'check':
                        if not self.native_entry and self.process.returncode is not None:
                            raise fail('The local browser closed. Reopen the preview.')
                        return {}
                    command = {k: v for k, v in data.items() if k not in ('sha256', 'version_id')}
                    if for_chat:
                        command['capture'] = include_image
                    if action == 'open':
                        command['path'] = 'preview.html' if linked else path
                    frame = await self._exchange(command, entry)
                    if linked:
                        frame['path'] = Path(path).name
                    if for_chat:
                        self.viewport = frame['width'], frame['height']
                    return frame
            except BaseException as error:
                await self._stop()
                if isinstance(error, (TimeoutError, OSError, ValueError)):
                    raise fail('The isolated browser could not complete this preview. Check the Chromium runtime and reload.') from None
                raise


if __name__ == '__main__' and sys.platform == 'win32':
    from ..mcp.windows_runtime import own_process_tree
    from .mcp_browser import windows_inputs
    own_process_tree()
    node, runtime, browser = windows_inputs()
    raise SystemExit(subprocess.call([str(node), str(HELPER), str(runtime / 'node_modules/playwright'),
                                      str(browser)], creationflags=subprocess.CREATE_NO_WINDOW))
