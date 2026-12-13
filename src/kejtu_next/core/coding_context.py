"""Stateless Responses continuation for foreground coding tasks."""
import json

from .context import input_window
from .records import Message
from .shell_evidence import shell_replacements
from .vision import HOST_IMAGE, projection
from .reply_presentation import response_text


def coding_compaction_threshold(profile):
    if profile.provider not in ('openai', 'chatgpt') or profile.model not in (
            'gpt-6.3-astra', 'gpt-6.2-astra', 'gpt-6.2-sol'):
        return None
    # Leave room for a tool result to cross the boundary before admission.
    target = 240000 if profile.provider == 'chatgpt' else 128000
    threshold = min(target, input_window(profile) * 4 // 5)
    return threshold if threshold >= 1000 else None


def compacted_assistant(profile, reply):
    """Keep the newest native boundary that preserves every pending function call."""
    if not reply.reasoning:
        return None
    state, _, _ = response_text(reply.reasoning, profile)
    items = state['output']
    start = next((i for i in reversed(range(len(items))) if items[i]['type'] == 'compaction'), None)
    if start is None:
        return None
    # The server may compact between parallel calls. Their outputs still
    # need the original call IDs. Preserve those pending calls intact.
    state['output'] = [item for item in items[:start] if item['type'] == 'function_call'] + items[start:]
    encoded = json.dumps(state, ensure_ascii=False, separators=(',', ':'))
    _, _, text = response_text(encoded, profile)
    return Message('assistant', text, tool_calls=reply.tool_calls, reasoning=encoded)


def _past_terminal(call, result):
    if call.name != 'mcp_call':
        return call.name == 'read_source'
    try:
        page = json.loads(result.content)
        args = json.loads(call.arguments)
        if args.get('server') != 'terminal-use' or args.get('tool') not in (
                'terminal_run', 'terminal_output', 'terminal_cancel'):
            return False
        # A partial page or an unknown outcome still carries the original
        # receipt/command identity. Preserve it for mcp_read/terminal_output.
        if page.get('status') != 'complete':
            return False
        parts = json.loads(page['content'])['content']
        if len(parts) != 1 or parts[0]['type'] != 'text':
            return False
        command = json.loads(parts[0]['text'])
        return command.get('next_offset') is None and command.get('status') in ('completed', 'cancelled', 'timed_out')
    except (KeyError, TypeError, ValueError, AttributeError, RecursionError):
        # A recoverable tool refusal can contain malformed original arguments.
        # Preserve its exact call and receipt when terminal completion is uncertain.
        return False


class _CheckpointReceipt(Message):
    """Local checkpoint evidence, serialized as plain text, never a native call."""


def _finished_patch(call, result):
    # Compact only a complete success receipt for these exact ordered paths.
    # Partial, uncertain and unrecognized results keep their original pair.
    try:
        page = json.loads(result.content)
        status = page['status']
        if status not in ('committed', 'unchanged'):
            return None
        rows = page['files']
        paths = [item['path'] for item in json.loads(call.arguments)['files']]
        if not paths or [row['path'] for row in rows] != paths:
            return None
        states = {row['status'] for row in rows}
        if not states <= {'applied', 'unchanged'} or ('applied' in states) != (status == 'committed'):
            return None
    except (KeyError, TypeError, ValueError, RecursionError):
        return None
    # Do not invent a function call with shortened arguments or attach an
    # orphaned function_call_output. Keep the receipt on the data side of the
    # checkpoint, including recovery paths, without elevating it to instructions.
    return _CheckpointReceipt('assistant', json.dumps({'tool_receipt': call.name, 'call_id': call.id,
                         'result': page}, ensure_ascii=False, separators=(',', ':')))


def _viewed_image(call, result):
    # The model already received these exact pixels before this checkpoint.
    # Keep their source and digest available for an explicit new read.
    try:
        visible, images = projection('tool', result.content, call.name)
        if len(images) != 1:
            return None
        page = json.loads(visible)
        image = images[0]
        source = {k: v for k, v in image.items() if k != 'data'}
        if (page.get('encoding') != HOST_IMAGE or page.get('status') != 'complete'
                or page.get('visual_status') != 'included' or page.get('source') != source
                or page.get('path') != json.loads(call.arguments)['path']):
            return None
    except (KeyError, TypeError, ValueError, RecursionError):
        return None
    return _CheckpointReceipt('assistant', json.dumps({'tool_receipt': call.name, 'call_id': call.id,
        'previously_viewed': page['path'], 'source': source,
        **({'cwd': page['cwd']} if 'cwd' in page else {})}, ensure_ascii=False, separators=(',', ':')))


def retained_inputs(messages):
    """Pin current user text, instructions and complete structured evidence.

    Earlier terminal transcripts are represented by the native compaction.
    Pinned tool receipts are replay data; they never enter the dispatcher.
    """
    user_index = max(i for i, m in enumerate(messages) if m.role == 'user')
    user = (messages[user_index],)
    pins = [m for m in messages if m.role == 'system']
    exchanges = []
    for i in range(user_index + 1, len(messages)):
        assistant = messages[i]
        if not assistant.tool_calls and not isinstance(assistant, _CheckpointReceipt):
            continue
        delivered = {}
        for result in messages[i+1:i+1+len(assistant.tool_calls)]:
            if result.role != 'tool':
                break
            delivered[result.tool_call_id] = result
        exchanges.append((assistant, [(call, delivered.get(call.id)) for call in assistant.tool_calls]))

    shell = shell_replacements(pair for _, pairs in exchanges for pair in pairs)
    for assistant, pairs in exchanges:
        if isinstance(assistant, _CheckpointReceipt):
            pins.append(assistant)
            continue
        calls, results = [], []
        for call, result in pairs:
            if call.id in shell:
                result = shell[call.id]
                if result is None:
                    continue
            if result is not None and result.tool_name == call.name:
                if call.name in ('patch_source', 'get_media'):
                    receipt = _finished_patch(call, result) if call.name == 'patch_source' else _viewed_image(call, result)
                    if receipt is not None:
                        pins.append(receipt)
                        continue
                if _past_terminal(call, result):
                    continue
            calls.append(call)
            if result is not None:
                results.append(result)
        if calls:
            native = None
            if assistant.reasoning:
                # Preserve native item IDs as well as call IDs when reattaching
                # exact tool pages. Old reasoning belongs to its original prefix.
                state = json.loads(assistant.reasoning)
                keep = {call.id for call in calls}
                state['output'] = [item for item in state['output']
                                   if item['type'] == 'function_call' and item['call_id'] in keep]
                native = json.dumps(state, ensure_ascii=False, separators=(',', ':'))
            pins.append(Message('assistant', '', tool_calls=tuple(calls), reasoning=native))
            pins.extend(results)
    return user, tuple(pins)
