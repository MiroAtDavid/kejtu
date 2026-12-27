"""Originals live in the backed-up archive. Metadata reads never materialize the pixels."""
import asyncio
import base64
import hashlib
import json
from datetime import datetime, timezone

from ...core.pictures import CHUNK, MAX_BYTES, validate_model, validate_prompt
from ...core.records import Failure

PICTURE_SCHEMA = '''
CREATE TABLE picture_settings(singleton INTEGER PRIMARY KEY CHECK(singleton=1), revision INTEGER NOT NULL,
 provider TEXT NOT NULL, model TEXT NOT NULL, mode TEXT NOT NULL CHECK(mode IN ('off','review','automatic')));
CREATE TABLE pictures(sequence INTEGER PRIMARY KEY AUTOINCREMENT, id TEXT NOT NULL UNIQUE,
 turn_id TEXT REFERENCES turns(id) ON DELETE CASCADE, conversation_id TEXT REFERENCES conversations(id) ON DELETE CASCADE,
 project_id TEXT, parent_id TEXT REFERENCES pictures(id) ON DELETE SET NULL, prompt TEXT NOT NULL,
 provider TEXT NOT NULL, model TEXT NOT NULL, created_at TEXT NOT NULL,
 status TEXT NOT NULL CHECK(status IN ('draft','running','ready','failed','interrupted','deleted')),
 error TEXT, cost REAL, mime TEXT, width INTEGER, height INTEGER, bytes INTEGER, sha256 TEXT, original BLOB);
CREATE INDEX pictures_conversation ON pictures(conversation_id,sequence);
CREATE INDEX pictures_turn ON pictures(turn_id);
CREATE UNIQUE INDEX one_picture_request ON pictures(status) WHERE status='running';
'''

COLUMNS = ('id,turn_id,conversation_id,project_id,parent_id,prompt,provider,model,created_at,status,'
           'error,cost,mime,width,height,bytes,sha256')


def missing():
    return Failure('picture_missing', 'This picture is no longer available.')


class PictureStore:
    def __init__(self, store):
        self.store, self.db = store, store.db

    def recover(self):
        # Remote completion after process loss is uncertain. Never reissue a paid call.
        self.db.execute("""UPDATE pictures SET status='interrupted',
                        error='The app closed during generation. The provider may have charged. No retry was sent.'
                        WHERE status='running'""")

    def settings(self):
        row = self.db.execute('SELECT revision,provider,model,mode FROM picture_settings').fetchone()
        return dict(row) if row else dict(revision=0, mode='off', provider='openrouter',
                                          model='google/gemini-nano-banana-2.1')

    def configure(self, provider, model, mode, revision):
        validate_model(provider, model)
        if mode not in ('off', 'review', 'automatic') or self.settings()['revision'] != revision:
            raise Failure('picture_conflict', 'Reload the picture settings before saving.')
        with self.db:
            self.db.execute('INSERT OR REPLACE INTO picture_settings VALUES(1,?,?,?,?)',
                            (revision+1, provider, model, mode))
        return self.settings()

    def get(self, identity):
        row = self.db.execute(f"SELECT {COLUMNS} FROM pictures WHERE id=? AND status!='deleted'", (identity,)).fetchone()
        if row is None:
            raise missing()
        return dict(row)

    def exists(self, identity):
        return bool(self.db.execute('SELECT 1 FROM pictures WHERE id=?', (identity,)).fetchone())

    # A Gallery-only edit can inherit the chat ID. Only a picture actually
    # requested in this chat is visible without an explicit user selection.
    _chat = """FROM pictures p JOIN turns t ON t.id=p.turn_id AND t.conversation_id=p.conversation_id
        WHERE p.conversation_id=? AND t.sequence<? AND p.turn_id=p.id AND p.status='ready'
        AND NOT EXISTS (SELECT 1 FROM exchange_exclusions x WHERE x.turn_id=p.turn_id)"""

    def chat_page(self, snapshot, ledger, after=None, *, identity=None):
        """Newest first for the optional hint, oldest first for explicit paging."""
        history = self.store._history
        scope = (snapshot.conversation_id, snapshot.before_sequence)
        fields = """SELECT p.id AS picture_id,p.created_at,p.sha256,p.bytes,
            substr(p.prompt,1,161) AS prompt_excerpt,
            (SELECT a.id FROM pictures a JOIN turns b ON b.id=a.turn_id
             WHERE a.id=p.parent_id AND a.id=a.turn_id AND a.status='ready'
             AND a.conversation_id=p.conversation_id AND b.conversation_id=p.conversation_id
             AND b.sequence<t.sequence AND NOT EXISTS
                (SELECT 1 FROM exchange_exclusions x WHERE x.turn_id=a.id)) AS parent_id """
        with history.bounded(ledger):
            condition, args = '', scope
            if identity:
                condition, args = ' AND p.id=?', (*scope, identity)
            elif after:
                row = history.query(ledger, 'SELECT p.sequence ' + self._chat + ' AND p.id=?',
                                    (*scope, after)).fetchone()
                if not row:
                    raise missing()
                condition, args = ' AND p.sequence>?', (*scope, row[0])
            order = 'DESC' if after is None else 'ASC'
            rows = history.query(ledger, fields + self._chat + condition +
                                 f' ORDER BY p.sequence {order} LIMIT 7', args).fetchall()
        entries = []
        for row in rows[:6]:
            item = dict(row)
            text = item['prompt_excerpt']
            ledger.spend_payload(len(text.encode()) + 256)
            if len(text) > 160:
                item['prompt_excerpt'] = text[:160] + '…'
            entries.append(item)
        return entries, len(rows) > 6

    def last_inspection(self, snapshot, ledger):
        # Resolve "that one" only across the immediately preceding exchange.
        # An intervening generation or failed read cancels the reference.
        history = self.store._history
        with history.bounded(ledger):
            row = history.query(ledger, """SELECT CASE WHEN o.name='read_picture'
                AND json_extract(o.result,'$.status')='complete' THEN json_extract(o.result,'$.picture_id') END
                FROM history_operations o JOIN turns t ON t.id=o.turn_id
                WHERE o.turn_id=(SELECT id FROM turns WHERE conversation_id=? AND sequence<?
                    ORDER BY sequence DESC LIMIT 1) AND t.status='completed'
                AND NOT EXISTS (SELECT 1 FROM exchange_exclusions x WHERE x.turn_id=t.id)
                AND o.name IN ('read_picture','create_picture') AND o.state='submitted'
                ORDER BY o.ordinal DESC LIMIT 1""", (snapshot.conversation_id, snapshot.before_sequence)).fetchone()
        return row[0] if row else None

    def check_chat(self, snapshot, ledger, identities):
        if not identities:
            return
        history = self.store._history
        with history.bounded(ledger):
            rows = history.query(ledger, 'SELECT p.id,p.sha256 ' + self._chat +
                ' AND p.id IN (SELECT value FROM json_each(?))',
                (snapshot.conversation_id, snapshot.before_sequence, json.dumps(list(identities))))
            if dict(rows) != identities:
                raise missing()

    async def chat_preview(self, snapshot, ledger, item):
        from .picture_preview import preview
        identity = item['picture_id']
        self.check_chat(snapshot, ledger, {identity: item['sha256']})
        ledger.spend_image(item['bytes'])
        with self.store._history.bounded(ledger):
            mime, raw = self.original(identity)
        # Keep SQLite on its owning thread. Only pixels go to the resizer.
        return await asyncio.to_thread(preview, mime, raw)

    def page(self, *, before=None, turn_id=None, query=''):
        # Only the local Gallery searches instructions. Ordinary recall never indexes prompts or images.
        where, values = ["status!='deleted'"], []
        if before is not None:
            where.append('sequence < (SELECT sequence FROM pictures WHERE id=?)')
            values.append(before)
        if turn_id:
            where.append('turn_id=?')
            values.append(turn_id)
        if query.strip():
            where.append("instr(lower(prompt||' '||model||' '||created_at),lower(?))>0")
            values.append(query.strip())
        rows = self.db.execute(f"SELECT {COLUMNS} FROM pictures WHERE {' AND '.join(where)} "
                               'ORDER BY sequence DESC LIMIT 13', values).fetchall()
        return dict(items=[dict(r) for r in rows[:12]], before=rows[11]['id'] if len(rows)>12 else None)

    def create(self, identity, prompt, settings, *, parent_id=None, turn_id=None):
        validate_prompt(prompt)
        if self.exists(identity):
            raise Failure('picture_duplicate', 'This request was already recorded. Check Gallery.')
        cid = project = None
        if turn_id:
            row = self.store._row(turn_id)
            if row['status'] != 'running':
                raise Failure('picture_source', 'The requesting turn has finished.')
            cid = row['conversation_id']
            project = self.store.planner.conversation_project(cid)['project_id']
        if parent_id:
            parent = self.get(parent_id)
            if parent['status'] != 'ready' or (cid and parent['conversation_id'] not in (None, cid)):
                raise missing()
            if not cid:
                cid, project = parent['conversation_id'], parent['project_id']
        with self.db:
            self.db.execute("""INSERT INTO pictures
                (id,turn_id,conversation_id,project_id,parent_id,prompt,provider,model,created_at,status)
                VALUES(?,?,?,?,?,?,?,?,?,'draft')""",
                (identity, turn_id, cid, project, parent_id, prompt, settings['provider'],
                 settings['model'], datetime.now(timezone.utc).isoformat()))
        return self.get(identity)

    def start(self, identity, prompt):
        validate_prompt(prompt)
        with self.db:
            result = self.db.execute("UPDATE pictures SET status='running',prompt=? WHERE id=? AND status='draft'",
                                     (prompt, identity))
            if result.rowcount != 1:
                raise Failure('picture_duplicate', 'Check the existing request in Gallery.')

    def finish(self, identity, image, cost):
        with self.db:
            self.db.execute("""UPDATE pictures SET status='ready',mime=?,width=?,height=?,bytes=?,sha256=?,
                original=?,cost=? WHERE id=? AND status='running'""",
                (image['mime_type'],image['width'],image['height'],image['bytes'],image['sha256'],
                 image['raw'],cost,identity))

    def fail(self, identity, error):
        with self.db:
            self.db.execute("UPDATE pictures SET status='failed',error=? WHERE id=? AND status='running'",
                            (error,identity))

    def delete(self, identity):
        # Retain only the mutation identity so a late replay cannot spend again.
        with self.db:
            if self.db.execute("SELECT 1 FROM pictures WHERE parent_id=? AND status IN ('draft','running')",
                               (identity,)).fetchone():
                raise Failure('picture_busy', 'Finish or discard the pending edit first.')
            self.db.execute("""UPDATE pictures SET status='deleted',original=NULL,prompt='',parent_id=NULL,
                turn_id=NULL,conversation_id=NULL,project_id=NULL,error=NULL,cost=NULL,sha256=NULL,
                bytes=NULL,mime=NULL,width=NULL,height=NULL,model='',provider=''
                WHERE id=? AND status NOT IN ('running','deleted')""", (identity,))
            if self.db.execute('SELECT changes()').fetchone()[0] != 1:
                raise missing()
            self.db.execute("UPDATE pictures SET parent_id=NULL WHERE parent_id=?", (identity,))

    def original(self, identity):
        item = self.get(identity)
        if item['status'] != 'ready':
            raise missing()
        row = self.db.execute('''SELECT original FROM pictures WHERE id=? AND typeof(original)='blob'
            AND length(original)=bytes AND bytes BETWEEN 1 AND ?''', (identity, MAX_BYTES)).fetchone()
        if row is None or hashlib.sha256(row[0]).hexdigest() != item['sha256']:
            raise Failure('store_integrity', 'The original picture did not pass verification.')
        return item['mime'], row[0]

    def read(self, identity, offset):
        # Each response stays below the existing native frame bound.
        row = self.db.execute("""SELECT substr(original,?,?),bytes FROM pictures
            WHERE id=? AND status='ready'""", (offset+1,CHUNK,identity)).fetchone()
        if row is None or offset < 0 or offset >= row[1] or not row[0]:
            raise missing()
        return dict(data=base64.b64encode(row[0]).decode(), next_offset=offset+len(row[0]))
