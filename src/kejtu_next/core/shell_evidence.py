"""Project already delivered Host Shell pages at a native coding checkpoint."""
from collections import defaultdict
import json
import re

from .host_development import arguments
from .records import Failure, Message


_TERMINAL = ('completed', 'stopped', 'timed_out', 'output_limit')


class _BatchReceipt(Message):
    """Only a local projection can attest to output delivered before this checkpoint."""


def _jobs(call, page, projected):
    """Match one complete host envelope to its exact launch or process request."""
    args = arguments(call)
    if page['domain'] != 'host' or page['status'] != 'complete':
        return ()
    if 'commands' in args:
        jobs = page['results']
        if not isinstance(jobs, list) or len(jobs) != len(args['commands']):
            return ()
    else:
        jobs = [page]
        if 'results' in page or (call.name == 'process' and page['handle'] != args['handle']):
            return ()
    if len({job['handle'] for job in jobs}) != len(jobs):
        return ()
    for job in jobs:
        if (job['domain'] != 'host' or job['status'] != 'complete'
                or not re.fullmatch('[0-9a-f]{32}', job['handle'])):
            return ()
        if job.get('output_delivered') is True:
            if not projected or job['next_offset'] is not None or 'output' in job or 'offset' in job:
                return ()
        elif job['offset'] != args.get('offset', 0):
            return ()
    return jobs


def _span(row, gap):
    if row.get('output_delivered') is True:
        return 0, row['total_bytes']
    start = row['offset']
    end = row['total_bytes'] if row['next_offset'] is None else row['next_offset']
    if type(start) is not int or type(end) is not int or not 0 <= start <= end <= row['total_bytes']:
        raise ValueError
    if gap and end == gap[1] and start < end:
        end = max(start, gap[0])  # next_offset stepped over the gap, not over output.
    # Offsets are raw. A displayed replacement can stand for 1–3 input bytes.
    text = row['output']
    encoded = len(text.encode('utf-8'))
    if not encoded - 2 * text.count('\ufffd') <= end - start <= encoded:
        raise ValueError
    return start, end


def _delivered(rows):
    """Prove a single terminal outcome and full coverage of its readable bytes.

    Old pins can follow a newer read in the prompt. No ordering of the rows,
    an excerpt, or a read at EOF alone establishes delivery of the prefix.
    """
    final = next((r for r in rows if r['next_offset'] is None), None)
    if final is None or final['command_status'] not in _TERMINAL or type(final['exit_code']) is not int:
        return None
    total = final['total_bytes']
    gap = final.get('omitted_range')
    spans = []
    if gap is not None:
        left, right = gap
        if type(left) is not int or type(right) is not int or not 0 < left < right < total:
            return None
        spans.append((left, right))  # The host explicitly discarded this interval.
    for row in rows:
        size = row['total_bytes']
        if type(size) is not int or not 0 <= size <= total:
            return None
        if row['command_status'] == 'running':
            if (row['next_offset'] is None or row['exit_code'] is not None
                    or 'omitted_range' in row or (gap and size > gap[0])):
                return None
        elif (row['command_status'] != final['command_status'] or type(row['exit_code']) is not int
              or row['exit_code'] != final['exit_code'] or size != total or row.get('omitted_range') != gap):
            return None
        spans.append(_span(row, gap))
    covered = 0
    for start, end in sorted(spans):
        if start > covered:
            return None
        covered = max(covered, end)
    if covered != total:
        return None
    receipt = {key: final[key] for key in ('domain', 'handle', 'status', 'command_status', 'exit_code',
                                         'total_bytes', 'next_offset')}
    if gap:
        receipt['omitted_range'] = gap
    return dict(receipt, output_delivered=True)


def shell_replacements(pairs):
    """Map call IDs to shorter tool results, or None to retire the whole pair."""
    pages = defaultdict(list)
    groups = []
    for call, result in pairs:
        if call.name not in ('exec', 'process') or result is None or result.tool_name != call.name:
            continue
        try:
            page = json.loads(result.content)
            jobs = _jobs(call, page, isinstance(result, _BatchReceipt))
        except (Failure, KeyError, TypeError, ValueError, RecursionError):
            continue  # Refusals, invalid arguments and partial launches stay exact.
        if jobs:
            groups.append((call.id, result, page, jobs))
            for job in jobs:
                pages[job['handle']].append(job)

    done = {}
    for handle, rows in pages.items():
        try:
            receipt = _delivered(rows)
        except (KeyError, TypeError, ValueError, AttributeError):
            continue
        if receipt is not None:
            done[handle] = receipt

    changes = {}
    for identity, result, page, jobs in groups:
        if all(job['handle'] in done for job in jobs):
            changes[identity] = None
        elif any(job['handle'] in done for job in jobs):
            # Never split a native pair or change its arguments. Keep job order,
            # unfinished rows and the original tool channel, not assistant text.
            page['results'] = [done.get(job['handle'], job) for job in jobs]
            content = json.dumps(page, ensure_ascii=False, separators=(',', ':'))
            changes[identity] = _BatchReceipt('tool', content, tool_call_id=identity, tool_name='exec')
    return changes
