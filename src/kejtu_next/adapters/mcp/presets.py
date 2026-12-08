"""Configuration for the reviewed document runtimes, never an installer.

Linux uses the existing isolated Craft layouts. Windows delegates to its
packaged-runtime owner. Neither route creates a personal folder grant.
"""
import os
from pathlib import Path
import sys

from .config import connection
from ..package_launch import SHARED_ROOT
from ...core.records import Failure


DOCUMENTS = {
    'gridcraft': ('0.20.0', 'Create and edit spreadsheets.'),
    'pdfcraft': ('0.23.2', 'Read, edit and export PDFs.'),
    'wordcraft': ('0.20.1', 'Create and edit documents.'),
}

# Earlier Linux releases saved the bundled program and its read mount by version.
_PREVIOUS = {'gridcraft': '0.6.1', 'pdfcraft': '0.7.1', 'wordcraft': '0.6.1'}


def _linux_preset(root, name, version):
    directory = Path(root) / '.state/apps' / name / f'{name}-{version}-linux-x86_64'
    args = ['mcp']
    if name == 'pdfcraft':
        args += ['--root', SHARED_ROOT]
    elif name == 'wordcraft':
        args += ['--author', 'Kejtu', '--automation-read-root', SHARED_ROOT,
                 '--automation-write-root', SHARED_ROOT]
    return dict(command=str(directory / 'bin' / f'{name}-cli'), args=args,
                read_paths=[str(directory if name == 'pdfcraft' else directory / 'bin')])


def _installed(command):
    executable = Path(command)
    return executable.is_file() and os.access(executable, os.X_OK) and executable.resolve() == executable


def resolve_saved_document(root, name, row):
    """Resolve the previous bundled launch entry while preserving every saved grant."""
    if sys.platform != 'linux' or name not in _PREVIOUS or row.get('transport') != 'stdio':
        return
    old = _linux_preset(root, name, _PREVIOUS[name])
    if (row.get('command') != old['command'] or row.get('args') != old['args'] or row.get('env')
            or row.get('network') or 'installation' in row or 'secrets' in row
            or row.get('protocol_mode', 'auto') != 'auto'
            or old['read_paths'][0] not in row.get('read_paths', [])):
        return
    new = _linux_preset(root, name, DOCUMENTS[name][0])
    if _installed(new['command']):
        row['command'] = new['command']
        row['read_paths'] = [new['read_paths'][0] if path == old['read_paths'][0] else path
                             for path in row['read_paths']]


def document(root, name):
    if name not in DOCUMENTS:
        raise Failure('mcp_configuration', 'Unknown included connection.')
    version, description = DOCUMENTS[name]
    if sys.platform == 'win32':
        from .windows_connections import resolve
        raw = dict(command=f'@kejtu/{name}', network=True, description=description)
        try:
            resolve(root, raw)
        except (ValueError, OSError):
            raise Failure('mcp_installation', f'{name.title()} is missing from this installation. Repair the included document tools.') from None
        return connection(raw)
    if sys.platform != 'linux':
        raise Failure('mcp_installation', 'Included document tool setup is not available on this platform yet.')
    preset = _linux_preset(root, name, version)
    # Do not discover arbitrary programs on PATH or follow a replaced install
    # directory outside the application's explicit runtime area.
    if not _installed(preset['command']):
        raise Failure('mcp_installation', f'{name.title()} is not installed in this Kejtu runtime. Install the supported document tools first.')
    return connection(dict(preset, description=description, network=False))
