"""Linux-only command guardian. EOF on stdin means the owning backend stopped.

The command cannot inherit the control pipe or log descriptor. Keep its group
leader unreaped until group cleanup: never signal a recycled PID. This owns
ordinary foreground commands, not intentionally detached services or malware.
"""
import json
import os
import selectors
import signal
import subprocess
import sys
import time


def supervise(command, deadline, logfile, cap, tail_capacity):
    size = 0
    tail = bytearray()
    reason = 'completed'
    child = None
    with selectors.DefaultSelector() as events:
        events.register(0, selectors.EVENT_READ, 'owner')
        if time.monotonic() >= deadline or events.select(0):
            return dict(status='not_started', exit_code=None)
        try:
            started = time.monotonic()
            child = subprocess.Popen(['/bin/bash', '--noprofile', '--norc', '-c', command], stdin=subprocess.DEVNULL,
                                     stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=True)
            events.register(child.stdout, selectors.EVENT_READ, 'log')
            while True:
                left = deadline - time.monotonic()
                if left <= 0:
                    reason = 'timed_out'
                    break
                done = os.waitid(os.P_PID, child.pid, os.WNOHANG | os.WNOWAIT | os.WEXITED) is not None
                ready = events.select(0 if done else min(left, .1))
                if any(key.data == 'owner' for key, _ in ready):
                    reason = 'stopped'
                    break
                if not ready and done:
                    break
                for key, _ in ready:
                    data = os.read(key.fd, 65536)
                    if not data:
                        events.unregister(key.fd)
                    else:
                        keep = min(len(data), max(0, cap - size))
                        if keep:
                            logfile.write(data[:keep])
                        # The reader can page the stable prefix while the process
                        # runs. Keep a bounded tail in memory until its offsets
                        # are final. Log volume never determines the exit status.
                        if keep < len(data):
                            tail.extend(data[keep:])
                            if len(tail) > tail_capacity:
                                del tail[:-tail_capacity]
                        size += len(data)
        finally:
            if child is not None:
                try:
                    os.killpg(child.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                child.wait()
                child.stdout.close()
    receipt = dict(status=reason, exit_code=child.returncode, duration_ms=round((time.monotonic() - started) * 1000))
    if tail:
        logfile.write(tail)
        receipt.update(stream_bytes=size, tail_start=size - len(tail))
    return receipt


if __name__ == '__main__':
    with os.fdopen(int(sys.argv[3]), 'wb', buffering=0) as out:
        receipt = supervise(sys.argv[1], float(sys.argv[2]), out, int(sys.argv[4]), int(sys.argv[5]))
    print(json.dumps(receipt), flush=True)
