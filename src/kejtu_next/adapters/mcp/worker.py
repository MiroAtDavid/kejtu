"""Disposable MCP SDK process; one serial connection per server and chat job.

Only this module imports the optional SDK. Its standard MCP transport handles
version negotiation; stdout is reserved for the application IPC envelope.
"""
from __future__ import annotations

import asyncio
from contextlib import AsyncExitStack
import json
import os
from pathlib import Path
import sys

from ...core import google_workspace
from ...core.mcp import MAX_TOOLS, digest
from ...core.records import Failure

MAX_BYTES = 2_000_000


def sandbox(row):
    if sys.platform == 'win32':
        raise Failure('mcp_unavailable', 'Local connected tools are not available in this Windows test build yet. No tool was started.')
    from ..linux_sandbox import ROOT, browser_identity, browser_node_mount, command
    from .runtime_protection import validate_runtime_writes
    # The parent checked inode aliases before launch. Recheck mount authority in
    # this process with its actual import roots before starting any local tool.
    validate_runtime_writes(row, ROOT, check_links=False)
    browser = False
    try:
        if row.get('_browser_identity') is not None:
            identity = browser_identity(ROOT, row)
            if identity is None or identity != row['_browser_identity']:
                raise ValueError('The browser launch identity changed.')
            browser = True
        executable = command(ROOT, browser=browser)
        node_mount = browser_node_mount(ROOT) if browser else []
    except (OSError, ValueError, KeyError, StopIteration):
        raise Failure('mcp_sandbox_installation', 'The Linux tool sandbox or included browser setup is incomplete or changed. Repair this installation before using the connection.') from None
    args = executable + ['--unshare-user', '--unshare-pid', '--unshare-ipc',
            '--unshare-uts', '--die-with-parent', '--new-session', '--cap-drop', 'ALL',
            '--ro-bind', '/usr', '/usr', '--proc', '/proc', '--dev', '/dev',
            '--tmpfs', '/tmp', '--dir', '/etc', '--clearenv',
            '--setenv', 'HOME', '/tmp', '--setenv', 'PATH', '/usr/bin:/bin',
            '--setenv', 'LANG', 'C.UTF-8']
    args += node_mount
    if not row['network']:
        args += ['--unshare-net']
    if row.get('cache'):
        args += ['--bind', row['cache'], '/mcp-cache',
                 '--setenv', 'npm_config_cache', '/mcp-cache/npm',
                 '--setenv', 'UV_CACHE_DIR', '/mcp-cache/uv',
                 '--setenv', 'XDG_CACHE_HOME', '/mcp-cache']
    if row.get('data'):
        # A package's own lasting folder. Its cache above is disposable.
        args += ['--bind', row['data'], '/plugin-data']
    if row.get('shared_root'):
        # Keep scratch separate from user paths under /tmp. A common-root
        # server must not "save" an unshared project into a private shadow tree.
        args += ['--tmpfs', '/mcp-tmp', '--setenv', 'HOME', '/mcp-tmp',
                 '--setenv', 'TMPDIR', '/mcp-tmp']
    for name in ('lib', 'lib64', 'bin', 'sbin'):
        path = Path('/') / name
        if path.is_symlink():
            args += ['--symlink', os.readlink(path), str(path)]
        elif path.exists():
            args += ['--ro-bind', str(path), str(path)]
    for name in ('resolv.conf', 'nsswitch.conf', 'hosts', 'ssl', 'fonts', 'ld.so.cache', 'os-release'):
        path = Path('/etc') / name
        if path.exists():
            args += ['--ro-bind', str(path.resolve()), str(path)]
    def bind(value, flag):
        path=Path(value)
        if not path.is_dir() or str(path.resolve())!=value:
            raise ValueError('An approved MCP directory is unavailable or has changed identity.')
        args.extend([flag,value,value])
    shared=row.get('shared_folders')
    if shared is None:
        for key,flag in (('read_paths','--ro-bind'),('write_paths','--bind')):
            for value in row[key]:bind(value,flag)
    else:
        # Parent mounts must precede children: a read-only child of writable Home
        # stays read-only; a writable workspace inside a read-only parent works.
        for grant in sorted(shared,key=lambda r:len(Path(r['path']).parts)):
            bind(grant['path'],'--bind' if grant['access']=='write' else '--ro-bind')
        # Tool code/dependencies never become writable through a broad Home grant.
        for value in sorted(row['read_paths'],key=lambda p:len(Path(p).parts)):
            bind(value,'--ro-bind')
    # The installed package ships its interpreter outside /usr. Mount its
    # program files only for the independently verified browser wrapper, before
    # the usual private-path masks. Source venvs use their system interpreter.
    bundled_python = ROOT / '.venv'
    if browser and Path(row['command']).parent == bundled_python / 'bin':
        bind(str(bundled_python), '--ro-bind')
    # This applies to legacy connection mounts too, before Files is configured.
    # Mask broad parent grants last, then restore only exact approved program
    # dependencies. The temporary parent stays writable only during mount setup.
    private=row.get('private_paths',[])
    desktop=row.get('desktop_private_paths',{})
    for native,resolved in desktop.items():
        if (not Path(native).is_absolute() or resolved not in private
                or str(Path(native).resolve())!=resolved):
            raise Failure('mcp_private_path',
                'Kejtu’s private desktop folder changed location. Refresh the connection before trying again.')
    # Include translated host mounts: e.g. a connection cache is exposed at
    # /mcp-cache, and a system dependency can have a different canonical source.
    mounts=[(Path(args[i+1]).resolve(),Path(args[i+2]))
            for i,arg in enumerate(args) if arg in ('--bind','--ro-bind')]
    def exposed_at(path):
        for source,target in mounts:
            if path==source or source in path.parents:
                yield target/path.relative_to(source)
            elif path in source.parents:
                yield target
    masks=set()
    absent=[]
    for value in private:
        path=Path(value)
        if str(path.resolve())!=value:
            raise ValueError('A private app directory is unavailable or has changed identity.')
        if not path.is_dir():
            if value in desktop.values() and not path.exists():
                absent.append(path)
                continue
            raise ValueError('A private app directory is unavailable or has changed identity.')
        masks.add(path)
        if value in desktop.values():masks.update(exposed_at(path))
    for path in absent:
        if any(not any(target==mask or mask in target.parents for mask in masks)
               for target in exposed_at(path)):
            # Creating a mount point under a writable host bind would create a
            # real user directory. Skipping it would expose future private data.
            raise Failure('mcp_private_path',
                'This connection cannot safely protect a missing Kejtu desktop folder. '
                'Choose narrower shared folders, such as Documents, or check that '
                'Kejtu’s desktop data and configuration folders are available.')
    masks=sorted(masks,key=lambda path:(len(path.parts),str(path)))
    for path in masks:args.extend(['--tmpfs',str(path)])
    for value in row.get('private_read_paths',[]):
        if value not in row['read_paths'] or not any(Path(p) in Path(value).parents for p in private):
            raise ValueError('An unapproved private program mount was requested.')
        if any(Path(value)==Path(p) or Path(p) in Path(value).parents or Path(value) in Path(p).parents
               for p in desktop.values()):
            raise ValueError('A program mount overlaps private desktop storage.')
        bind(value,'--ro-bind')
    for path in reversed(masks):
        args.extend(['--remount-ro',str(path)])
    for key, value in row['env'].items():
        args += ['--setenv', key, value]
    if row.get('data'):
        # After the saved environment, so an entry cannot point it elsewhere.
        args += ['--setenv', 'PLUGIN_DATA', '/plugin-data']
    start = '/mcp-tmp' if row.get('shared_root') else '/tmp'
    root = row.get('root')
    if root is not None:
        # A package's program: its own tree is its root, and it starts where the launch
        # owner resolved, inside that tree or its data folder. Checked again here.
        start = row.get('cwd')
        inside = lambda place: start == place or isinstance(start, str) and start.startswith(place + '/')
        if (root not in row['read_paths'] or not row.get('data') or not (inside(root) or inside('/plugin-data'))
                or any(part in ('', '.', '..') for part in start.split('/')[1:])):
            raise ValueError('A package program was given a place outside its own folders.')
        args += ['--setenv', 'PLUGIN_ROOT', root]
    if row.get('shared_root') and not any(r['path']=='/tmp' and r['access']=='write' for r in shared):
        # Only this tmpfs mount becomes read-only; explicit child write mounts
        # keep their saved access. An explicitly writable /tmp stays writable.
        args += ['--remount-ro', '/tmp']
    return args + ['--remount-ro', '/', '--chdir', start, '--', row['command'], *row['args']]


def dump(value):
    return value.model_dump(mode='json', by_alias=True, exclude_none=True)


async def catalogue(client):
    from mcp_types import PaginatedRequestParams
    cursor, seen, rows = None, set(), []
    for _ in range(32):
        page = await client.session.list_tools(params=PaginatedRequestParams(cursor=cursor))
        rows.extend(dump(tool) for tool in page.tools)
        if len(rows) > MAX_TOOLS or len(json.dumps(rows).encode()) > MAX_BYTES:
            raise ValueError('MCP tool catalogue exceeds the supported size.')
        cursor = page.next_cursor
        if cursor is None:
            names = [row['name'] for row in rows]
            if len(names) != len(set(names)):
                raise ValueError('MCP server advertised ambiguous duplicate tool names.')
            return rows
        if cursor in seen:
            raise ValueError('MCP server repeated a tool-list cursor.')
        seen.add(cursor)
    raise ValueError('MCP tool catalogue exceeded its page allowance.')


def validate_arguments(schema, arguments):
    from jsonschema import validators
    from referencing import Registry
    from referencing.exceptions import NoSuchResource
    def refuse(uri):
        raise NoSuchResource(ref=uri)
    validator = validators.validator_for(schema)
    validator.check_schema(schema)
    validator(schema, registry=Registry(retrieve=refuse)).validate(arguments)


async def main():
    if sys.platform == 'win32':
        sys.stdout.reconfigure(encoding='utf-8')
    initial = json.loads(sys.stdin.buffer.readline(1_048_577))
    row = initial['server']
    if sys.platform == 'win32':
        from .windows_runtime import is_builtin, own_process_tree
        if not is_builtin(row):
            print(json.dumps(dict(ok=False, fatal=True, not_executed=True, error='Local connected tools are not available in this Windows test build yet. No tool was started.')), flush=True)
            return
        import site
        runtime = Path(__file__).resolve().parents[4] / 'package-runtime/mcp/python'
        site.addsitedir(str(runtime))
        own_process_tree()
    # The parent owns the deadline, cancellation and connection lifetime. No
    # sampling, elicitation or filesystem-roots callback is supplied to a server.
    from importlib.metadata import version
    if version('mcp') != '2.2.0':
        raise ValueError('This MCP integration requires the pinned SDK 2.2.0.')
    from mcp import Client, StdioServerParameters
    from mcp.client.streamable_http import streamable_http_client
    from mcp_types import CallToolResult, Implementation
    import httpx2

    async with AsyncExitStack() as stack:
        if row['transport'] == 'stdio':
            if sys.platform == 'win32':
                from .windows_runtime import launch
                command, args, env = launch(row)
                transport = StdioServerParameters(command=command, args=args, env=env,
                    cwd=row['cache'])
            else:
                try:
                    args = sandbox(row)
                except Failure as error:
                    # These bounded preflight messages contain no tool output,
                    # credential values or arbitrary exception diagnostics.
                    print(json.dumps(dict(ok=False, fatal=True, not_executed=True,
                                          error=error.detail)), flush=True)
                    return
                transport = StdioServerParameters(command=args[0], args=args[1:], env={
                    'HOME': '/tmp', 'PATH': '/usr/bin:/bin', 'LANG': 'C.UTF-8'})
        else:
            http = await stack.enter_async_context(httpx2.AsyncClient(
                headers=row['headers'], trust_env=False, follow_redirects=False,
                timeout=httpx2.Timeout(60, connect=10)))
            transport = streamable_http_client(row['url'], http_client=http)
        client = await stack.enter_async_context(Client(transport, read_timeout_seconds=60,
            client_info=Implementation(name='kejtu', version='A049'), input_required_max_rounds=0,
            # Explicit compatibility is selected before launch, never by replaying a call.
            mode=row.get('protocol_mode', 'auto')))
        while True:
            line = await asyncio.to_thread(sys.stdin.buffer.readline, 65_537)
            if not line:
                break
            dispatched = False
            approval = False
            try:
                if len(line) > 65_536:
                    raise ValueError('MCP request exceeded its allowance.')
                request = json.loads(line)
                tools = google_workspace.permitted(row, await catalogue(client))
                if request['action'] == 'tools':
                    result = {'tools': tools}
                elif request['action'] == 'call':
                    tool = next((t for t in tools if t['name'] == request['tool']), None)
                    if tool is None or digest(tool) != request['schema_revision']:
                        raise ValueError('The server changed this tool. Discover its current definition before calling it.')
                    def self_contained(value):
                        if isinstance(value, dict):
                            for key, item in value.items():
                                if key in ('$ref', '$dynamicRef') and (not isinstance(item, str) or not item.startswith('#')):
                                    raise ValueError('External JSON Schema references are not fetched by this MCP host.')
                                self_contained(item)
                        elif isinstance(value, list):
                            for item in value:
                                self_contained(item)
                    self_contained(tool)
                    validate_arguments(tool['inputSchema'], request['arguments'])
                    google_workspace.check_call(row, request['tool'], request['arguments'])
                    # Drive exactly one call. Input-required responses cannot
                    # cause hidden retries, model requests, logins or consent.
                    dispatched = True
                    response = await client.session.call_tool(request['tool'], request['arguments'],
                        read_timeout_seconds=request['timeout'], meta=request.get('meta'), allow_input_required=True)
                    if not isinstance(response, CallToolResult):
                        approval = True
                        raise ValueError('The server requested additional input; no automatic continuation was executed. Check the service before retrying.')
                    result = {'result': dump(response)}
                else:
                    raise ValueError('Unsupported MCP worker operation.')
                encoded = json.dumps({'ok': True, **result}, ensure_ascii=False, allow_nan=False)
                if len(encoded.encode()) > MAX_BYTES:
                    raise ValueError('MCP response exceeded 2 MB. Completion may have occurred; inspect the service before retrying.')
            except Exception as exc:
                message = str(exc)[:1000]
                approval = approval or 'MissingRequiredClientCapability' in message
                for value in (*row.get('headers', {}).values(), *row.get('env', {}).values()):
                    if value:
                        message = message.replace(value, '[credential]')
                encoded = json.dumps({'ok': False, 'not_executed': not dispatched, 'approval_required': approval,
                    'error': type(exc).__name__ + ': ' + message})
            print(encoded, flush=True)


if __name__ == '__main__':
    try:
        asyncio.run(main())
    except Exception as exc:
        # Connection failures may contain credentials. Keep their raw diagnostics
        # out of command results; endpoint/configuration are known to the operator.
        print(json.dumps({'ok': False, 'fatal': True, 'error': f'MCP connection failed ({type(exc).__name__}). Check the configured server and credentials.'}), flush=True)
