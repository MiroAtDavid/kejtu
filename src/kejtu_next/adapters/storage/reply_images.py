"""Resolve only pictures actually offered to this answer. Never open a path."""
import base64
import hashlib
import json
import re

from ...core.records import Failure
from ...core.vision import MAX_IMAGE_BYTES, VISUAL_TOOLS, inspect_image

# The Markdown renderer also requires a real image node. An arbitrary link,
# path, pasted data URL or a well-shaped but unoffered ID conveys no authority.
MARKER = re.compile(r'!\[[^\]\n]{0,512}\]\((attachment:(?:[0-9a-f]{32}|current):(?:[0-9]|[12][0-9]|3[01])|visual:[0-9a-f]{64})\)')


def unavailable():
    return Failure('image_unavailable', 'This picture is unavailable for this answer.')


class ReplyImages:
    def __init__(self, store):
        self.store = store
        self.db = store.db
        self.pending = {}

    def prepare(self, tid, ordinal, result):
        if not result.get('image_refs') or not result.get('visual_inputs'):
            return
        # The operation loop bounds the staged bytes before offering references.
        # Keep a reference to the original result only until this turn ends.
        for ref, image in zip(result['image_refs'], result['visual_inputs']):
            if ref == 'visual:' + image['sha256']:
                self.pending.setdefault(tid, {})[ref] = (ordinal, image)

    def finish(self, tid, answer):
        pending = self.pending.pop(tid, {})
        if not answer or not pending:
            return
        for match in MARKER.finditer(answer):
            ref = match[1]
            if ref not in pending:
                continue
            ordinal, image = pending.pop(ref)
            receipt = self.db.execute("""SELECT name,result FROM history_operations WHERE turn_id=? AND ordinal=?
                    AND state='submitted' AND name IN ('get_media','university','mcp_call','mcp_read')""",
                    (tid, ordinal)).fetchone()
            if receipt is None:
                continue
            record = json.loads(receipt['result'])
            if record.get('domain') != VISUAL_TOOLS[receipt['name']][0] or ref not in record.get('image_refs', []):
                continue
            # Only explicitly cited tool snapshots become part of the answer.
            # Existing user images always remain with their original message.
            data = base64.b64decode(image['data'], validate=True)
            if len(data) > MAX_IMAGE_BYTES or hashlib.sha256(data).hexdigest() != ref[7:]:
                raise Failure('store_integrity', 'The tool image changed before it could be saved.')
            self.db.execute('INSERT INTO reply_images VALUES(?,?,?,?)', (tid, ref[7:], image['mime_type'], data))

    def _offered(self, tid, aid, sha, index, same_chat):
        rows = self.db.execute("""SELECT name,result FROM history_operations WHERE turn_id=?
            AND state='submitted' AND name IN ('search_memory','read_memory','search_history','read_history')
            UNION ALL SELECT 'automatic',record FROM recall_admissions WHERE turn_id=?""", (tid, tid))
        for name, encoded in rows:
            receipt = json.loads(encoded)
            history = name in ('search_history', 'read_history')
            if history and not same_chat:
                continue
            for record in receipt.get('admissions', [receipt]):
                for item in record.get('results', [record]):
                    if (item.get('sha256') == sha and item.get('record_id', item.get('artifact_id')) == aid
                            and (item.get('image_ref') == f'attachment:{aid}:{index}' or
                                 f'attachment:{aid}:{index}' in item.get('image_refs', []))):
                        yield history

    def _original(self, turn, ref):
        _, aid, raw_index = ref.split(':')
        cid, tid, index = turn['conversation_id'], turn['id'], int(raw_index)
        if aid == 'current':
            aid = turn['user_id']
            sha = self.store._images.source(cid, tid, aid)['sha256']
        else:
            row = self.db.execute("""SELECT h.conversation_id,h.turn_id,a.sha256 FROM history_sources h
                JOIN recall_turns t ON h.turn_id=t.id AND h.sequence=t.sequence AND h.conversation_id=t.conversation_id
                JOIN artifacts a ON a.id=t.user_id AND a.kind='user_message'
                WHERE h.artifact_id=? AND h.role='user' AND t.user_id=h.artifact_id AND t.sequence<?
                AND NOT EXISTS(SELECT 1 FROM imported_messages m WHERE m.artifact_id=h.artifact_id AND m.excluded=1)""",
                (aid, turn['sequence'])).fetchone()
            if row is None:
                raise unavailable()
            source, origin, sha = row
            for history in self._offered(tid, aid, sha, index, source == cid):
                if history or self.db.execute("""SELECT 1 FROM memory_grants g JOIN memory_grants s ON s.bank_id=g.bank_id
                        WHERE g.conversation_id=? AND g.enabled=1 AND s.conversation_id=? AND s.enabled=1""",
                        (cid, source)).fetchone():
                    break
            else:
                raise unavailable()
            cid, tid = source, origin
        return self.store._images.image(cid, tid, aid, index, sha)

    def read(self, cid, tid, ref):
        turn = self.db.execute("""SELECT * FROM recall_turns WHERE conversation_id=? AND id=? AND status='completed'
            AND NOT EXISTS(SELECT 1 FROM imported_messages WHERE artifact_id IN (user_id,answer_id) AND excluded=1)""",
            (cid, tid)).fetchone()
        if turn is None or not any(m[1] == ref for m in MARKER.finditer(self.store._body(turn['answer_id']))):
            raise unavailable()
        if ref.startswith('attachment:'):
            image = self._original(turn, ref)
            return {k: v for k, v in image.items() if k not in ('body_id','source_sha256','index')}
        row = self.db.execute('SELECT mime,data FROM reply_images WHERE turn_id=? AND digest=? AND length(data)<=?',
                              (tid, ref[7:], MAX_IMAGE_BYTES)).fetchone()
        if row is None:
            raise unavailable()
        try:
            image = inspect_image(row[0], base64.b64encode(row[1]).decode())
            if image['sha256'] != ref[7:]:
                raise ValueError()
        except ValueError:
            raise Failure('store_integrity', 'The saved reply image failed verification.') from None
        return image
