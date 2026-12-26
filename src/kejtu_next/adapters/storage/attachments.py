"""Derived byte ranges for original user attachments, never a second copy.

A range always addresses the saved UTF-8 body. Search must not join the two
sides of an attachment into a synthetic quote or renumber the original bytes.
"""
import hashlib
import json

from ...core.records import Failure
from ...core.recall import segments
from ...core.vision import DATA_URL, MAX_IMAGES, inspect_image

BODY_CHUNK_BYTES = 32768


def block_parts(start, end):
    """Split at the same fixed boundaries as the archive's chunk reader."""
    while start < end:
        stop = min(end, (start // BODY_CHUNK_BYTES + 1) * BODY_CHUNK_BYTES)
        yield start, stop
        start = stop


IMAGE_SCHEMA = '''
CREATE TABLE message_images(artifact_id TEXT PRIMARY KEY REFERENCES artifacts(id) ON DELETE CASCADE,
 source_sha256 TEXT NOT NULL, manifest TEXT NOT NULL, pending INTEGER NOT NULL);
CREATE INDEX image_refresh ON message_images(artifact_id) WHERE pending=1;
CREATE TABLE reply_images(turn_id TEXT NOT NULL REFERENCES turns(id) ON DELETE CASCADE,
 digest TEXT NOT NULL, mime TEXT NOT NULL, data BLOB NOT NULL, PRIMARY KEY(turn_id,digest));
'''


def register(db, aid, body, digest, *, legacy=False):
    if 'data:image/' not in body:
        return
    images = []
    pos = start = 0
    for match in DATA_URL.finditer(body):
        try:
            image = inspect_image(match[1], match[2])
        except ValueError:
            continue  # Same policy as ImageViews for malformed legacy text.
        pos += len(body[start:match.start()].encode())
        length = len(match[0].encode())
        images.append(dict(index=len(images), offset=pos, length=length,
                           **{k: v for k, v in image.items() if k != 'data'}))
        start = match.end()
        pos += length
    if images:
        # Keep hashes only for block fragments adjacent to a media boundary.
        # This lets a verified caption read touch zero bytes of the picture.
        raw = body.encode()
        boundaries = {}
        extents = list(ranges(images, len(raw))) + [(i['offset'], i['offset']+i['length']) for i in images]
        for lo, hi in extents:
            for start, end in block_parts(lo, hi):
                if start % BODY_CHUNK_BYTES or (end < len(raw) and end % BODY_CHUNK_BYTES):
                    boundaries[str(start)] = hashlib.sha256(digest.encode()+raw[start:end]).hexdigest()
        record = dict(images=images, boundaries=boundaries)
        db.execute('INSERT INTO message_images VALUES(?,?,?,?)',
                   (aid, digest, json.dumps(record, separators=(',', ':')), int(legacy)))


def prepare_upgrade(db):
    # The offline upgrader checks every old table against its backup. Only
    # populate the new manifest here. Existing indexes change on first open.
    for aid, sha, body in db.execute("""SELECT a.id,a.sha256,p.body FROM artifacts a
            JOIN artifact_payloads p ON p.artifact_id=a.id
            WHERE a.kind='user_message' AND instr(p.body,'data:image/')"""):
        if hashlib.sha256(body.encode()).hexdigest() != sha:
            raise Failure('upgrade_integrity', 'An image message failed source verification.')
        register(db, aid, body, sha, legacy=True)


def manifest(db, aid, digest, *, ledger=None):
    if ledger is not None:
        ledger.spend_sql()
    row = db.execute('SELECT source_sha256,manifest FROM message_images WHERE artifact_id=?', (aid,)).fetchone()
    if not row:
        return [], {}
    if row[0] != digest:
        raise Failure('store_integrity', 'The image index no longer matches the original message.')
    try:
        index = json.loads(row[1])
        if not isinstance(index['images'], list) or not index['images'] or not isinstance(index['boundaries'], dict):
            raise ValueError()
        last = 0
        for n, item in enumerate(index['images']):
            if (item['index'] != n or type(item['offset']) is not int or type(item['length']) is not int
                    or item['offset'] < last or item['length'] <= 0):
                raise ValueError()
            last = item['offset'] + item['length']
        return index['images'], index['boundaries']
    except (ValueError, KeyError, TypeError):
        raise Failure('store_integrity', 'The saved attachment index is invalid.') from None


def ranges(images, size):
    start = 0
    for index, image in enumerate(images):
        end = image['offset']
        if not (image['index'] == index and start <= end < end + image['length'] <= size):
            raise Failure('store_integrity', 'The saved attachment ranges are invalid.')
        if start < end:
            yield start, end
        start = end + image['length']
    if start < size:
        yield start, size


def prose(body, images):
    raw = body.encode()
    return [(lo, raw[lo:hi].decode()) for lo, hi in ranges(images, len(raw))]


def history_text(db, aid, body):
    if 'data:image/' not in body:
        return body
    images, _ = manifest(db, aid, hashlib.sha256(body.encode()).hexdigest())
    return '\n'.join(text for _, text in prose(body, images)) if images else body


def passages(spans):
    found = False
    for start, text in spans:
        if text.strip():
            for offset, part in segments(text):
                found = True
                yield start + offset, part
    if not found:
        # Browsable by attachment and date. No fake quotation or vector.
        yield 0, ''


def refresh_legacy(db):
    """Only the image messages marked by the backed-up upgrade, atomically."""
    pending = db.execute('SELECT artifact_id FROM message_images WHERE pending=1').fetchall()
    for (aid,) in pending:
        source = db.execute("""SELECT h.id,h.conversation_id,a.sha256,a.created_at,p.body
            FROM history_sources h JOIN artifacts a ON a.id=h.artifact_id
            JOIN artifact_payloads p ON p.artifact_id=h.artifact_id
            WHERE h.artifact_id=? AND h.role='user'""", (aid,)).fetchone()
        if source:
            ident, cid, digest, created, body = source
            if hashlib.sha256(body.encode()).hexdigest() != digest:
                raise Failure('store_integrity', 'An image message changed during index refresh.')
            images, _ = manifest(db, aid, digest)
            spans = prose(body, images)
            db.execute("INSERT INTO history_fts(history_fts,rowid,scope,body) VALUES('delete',?,?,?)",
                       (ident, 'c' + cid, body))
            db.execute('INSERT INTO history_fts(rowid,scope,body) VALUES(?,?,?)',
                       (ident, 'c' + cid, '\n'.join(text for _, text in spans)))
            # Remove stale vectors through the normal projection triggers. Do
            # not create new searchable sources outside existing history grants.
            previous = db.execute("DELETE FROM recall_segments WHERE kind='message' AND source_id=?", (aid,))
            if not previous.rowcount:
                # Leave previously unindexed sources to the grant-aware queue.
                db.execute('UPDATE message_images SET pending=0 WHERE artifact_id=?', (aid,))
                continue
            for offset, part in passages(spans):
                row = db.execute("""INSERT INTO recall_segments
                    (kind,source_id,record_id,conversation_id,source_hash,offset,body,role,created_at,label)
                    VALUES('message',?,?,?,?,?,?,'user',?,'image')""",
                    (aid, aid, cid, digest, offset, part, created or None))
                if not part:
                    db.execute('DELETE FROM recall_pending WHERE segment_id=?', (row.lastrowid,))
            db.execute("DELETE FROM recall_dirty WHERE kind='message' AND source_id=?", (aid,))
        db.execute('UPDATE message_images SET pending=0 WHERE artifact_id=?', (aid,))
    if pending:
        db.execute('UPDATE recall_epoch SET epoch=epoch+1')


def hints(aid, images):
    if not images:
        return {}
    result = dict(image_count=len(images), image_ref=f'attachment:{aid}:0')
    if len(images) > 1:
        result['image_refs'] = [f'attachment:{aid}:{i}' for i in range(min(MAX_IMAGES, len(images)))]
    return result
