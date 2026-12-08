"""One request to a disposable Kejtu worker process, ended at once by a stop.

Content someone else wrote (a skill folder to read, an archive to download and
unpack) is handled in a process of its own: ``python -m kejtu_next <flag>``
with a bare environment, one JSON request on its input and one answer on its
output. The caller's ``check`` is asked ten times a second. When it raises (the
owner stopped, the time allowance ran out) the worker's whole process group is
killed; it is killed as well once the answer is in and when the caller itself is
cancelled, so nothing the worker started outlives the request.

Used by the skill reader (``skills/packages.py``) and the package trees
(``mcp/trees.py``). Each carried its own copy of this until 7 December 2026,
the same but for the worker's flag, so a correction to one would not have
reached the other. Each still judges the answer itself: how large it may be,
and what a missing or refused one means.

A shared adapter module (see ``adapters/__init__.py``); it imports nothing
that belongs to this package.
"""
import asyncio
import json
import os
from pathlib import Path
import signal
import sys


async def ask(flag, request, check):
    """Run one worker for *request*; return its exit code and its whole output."""
    process = read = None
    try:
        check()
        env = {'PATH': '/usr/bin:/bin', 'HOME': '/tmp', 'LANG': 'C.UTF-8',
               'PYTHONPATH': str(Path(__file__).resolve().parents[3] / 'src'), 'PYTHONDONTWRITEBYTECODE': '1'}
        process = await asyncio.create_subprocess_exec(
            sys.executable, '-B', '-m', 'kejtu_next', flag,
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL,
            env=env, start_new_session=True)
        read = asyncio.create_task(process.communicate(json.dumps(request).encode()))
        while not read.done():
            await asyncio.wait({read}, timeout=.1)
            check()
        data, _ = read.result()
        return process.returncode, data
    finally:
        if process:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            await process.wait()
        if read:
            if not read.done():
                read.cancel()
            await asyncio.gather(read, return_exceptions=True)
