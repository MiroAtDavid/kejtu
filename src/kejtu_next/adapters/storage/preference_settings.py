"""Recall sensitivity and owner-selected revisions. No note bodies live here."""
import json
import os
from ..safe_files import open_regular, atomic_write
from ...core.notes import identity
from ...core.preferences import STRENGTHS, STATED, MAX_ALWAYS_WORDS, MAX_ALWAYS_BYTES, MAX_PREFERENCE_BYTES
from ...core.records import Failure

# At most one revision ID per word, including JSON quotes and separators.
MAX_SETTINGS_BYTES = 4096 + 36 * MAX_ALWAYS_WORDS


def valid_selection(ids):
    return (isinstance(ids, list) and len(ids) <= MAX_ALWAYS_WORDS
            and all(identity(i) for i in ids) and len(set(ids)) == len(ids))


def check_size(items):
    texts = [item['preview'] for item in items]
    if (sum(len(text.split()) for text in texts) > MAX_ALWAYS_WORDS
            or sum(len(text.encode()) for text in texts) > MAX_ALWAYS_BYTES):
        raise Failure('preference_limit', f'Always fits {MAX_ALWAYS_WORDS} words and {MAX_ALWAYS_BYTES:,} bytes. '
                      'Shorten or deselect a preference.')


class PreferenceSettings:
    def __init__(self, store):
        self.store = store
        self.path = store.path.parent / 'preference-settings.json'
        self.always = ()
        self.value = dict(strength='balanced', revision=0)
        try:
            source = open_regular(self.path)
        except FileNotFoundError:
            return
        except OSError:
            raise Failure('preference_settings', 'Preference settings could not be opened.') from None
        try:
            with source:
                raw = source.read(MAX_SETTINGS_BYTES + 1)
            value = json.loads(raw)
            if not isinstance(value, dict):
                raise ValueError
            ids = value.pop('always') if value.get('version') == 2 else []
            if (len(raw) > MAX_SETTINGS_BYTES or set(value) != {'version', 'state_id', 'strength', 'revision'}
                    or type(value['version']) is not int or value['version'] not in (1, 2)
                    or not valid_selection(ids)
                    or value['state_id'] != store.state_id or value['strength'] not in STRENGTHS
                    or type(value['revision']) is not int or value['revision'] < 1):
                raise ValueError
            self.value = dict(strength=value['strength'], revision=value['revision'])
            self.always = tuple(ids)
        except (ValueError, TypeError, KeyError, OSError):
            raise Failure('preference_settings', 'Preference settings are invalid; no fallback was used.') from None

    def _item(self, snapshot, ledger, revision, *, for_settings=False):
        # A pin approves this exact text. Never follow edits, replacements or
        # excluded revisions and never promote an inferred habit automatically.
        memory = self.store.memory
        row = memory.query(ledger, '''SELECT v.record_id FROM memory_revisions v
            JOIN memory_records r ON r.id=v.record_id AND r.head_revision=v.id
            WHERE v.id=? AND r.bank_id=? AND r.validity='current' AND r.readable=1 AND v.readable=1
            AND NOT EXISTS(SELECT 1 FROM excluded_memory_revisions e WHERE e.revision_id=v.id)''',
            (revision, snapshot.bank_id)).fetchone()
        if not row:
            return None
        source = memory._revision(snapshot, row['record_id'], revision, ledger)
        fields = self.store.notes.metadata(snapshot, revision, ledger)
        if (not source['owned_note'] or fields.get('purpose') != 'about_user'
                or not fields.get('preference_scope') or fields.get('workspace')
                or fields.get('basis') not in STATED or not fields.get('attribution')
                or 'user-rejected' in fields.get('flags', [])):
            return None
        meta = memory._meta(snapshot, source['payload_id'], 'memory', ledger)
        if meta['bytes'] > MAX_PREFERENCE_BYTES:
            return None
        page = memory._page(meta, 0, MAX_PREFERENCE_BYTES, ledger)
        if page['status'] != 'complete' or not page['content'].strip():
            return None
        item = dict(record_id=row['record_id'], revision_id=revision, sha256=meta['sha256'],
                    preview=page['content'])
        if for_settings:
            item['title'] = fields.get('title', '')
        return item

    def _resolve(self, snapshot, ledger, ids, *, for_settings=False):
        items = [item for rev in ids if (item := self._item(snapshot, ledger, rev, for_settings=for_settings))]
        check_size(items)
        return items

    def admitted(self, snapshot, ledger):
        if not self.always or self.value['strength'] == 'off' or snapshot.job_run_id is not None:
            return []
        with self.store.memory.bounded(ledger):
            self.store.memory._check(snapshot, ledger)
            return self._resolve(snapshot, ledger, self.always)

    def read(self, conversation=None, cursor=None):
        if conversation is None and cursor is None:
            return dict(self.value)
        snapshot, ledger = self.store.notebook._scope(conversation)
        memory = self.store.memory
        def choice(item):
            return dict(note_id=item['record_id'], revision_id=item['revision_id'], title=item['title'],
                        text=item['preview'], words=len(item['preview'].split()))
        with self.store.notes._transaction(ledger):
            key = memory._check(snapshot, ledger)['handle_key']
            before = 2**63 - 1
            if cursor is not None:
                token = memory._decode(snapshot, key, cursor)
                if (not isinstance(token, list) or len(token) != 2 or token[0] != 'preferences'
                        or type(token[1]) is not int or not 0 < token[1] < before):
                    raise Failure('preference_settings', 'Preferences changed. Reload before continuing.')
                before = token[1]
            rows = memory.query(ledger, '''SELECT v.id, v.sequence FROM note_metadata n
                JOIN memory_revisions v ON v.id=n.revision_id
                JOIN memory_records r ON r.id=v.record_id AND r.head_revision=v.id
                WHERE n.bank_id=? AND json_extract(n.body,'$.purpose')='about_user'
                AND coalesce(json_extract(n.body,'$.preference_scope'),'')!=''
                AND json_extract(n.body,'$.basis') IN ('user_statement','user_summary')
                AND v.sequence<? ORDER BY v.sequence DESC LIMIT 21''', (snapshot.bank_id, before)).fetchall()
            return dict(self.value,
                always=[choice(i) for i in self._resolve(snapshot, ledger, self.always, for_settings=True)],
                choices=[choice(i) for row in rows[:20] if row['id'] not in self.always
                         and (i := self._item(snapshot, ledger, row['id'], for_settings=True))],
                next_cursor=memory._token(snapshot, key, ['preferences', rows[19]['sequence']]) if len(rows)>20 else None)

    def save(self, strength, expected_revision, conversation=None, always=None):
        if strength not in STRENGTHS or type(expected_revision) is not int or expected_revision < 0:
            raise Failure('preference_settings', 'Choose an available preference sensitivity.')
        if self.store.active_turn_id() is not None:
            raise Failure('busy', 'Wait for the current reply before changing preference sensitivity.')
        if expected_revision != self.value['revision']:
            raise Failure('settings_conflict', 'Preference settings changed. Reload before saving.')
        ids = self.always
        if always is not None or conversation is not None:
            if not valid_selection(always):
                raise Failure('preference_settings', 'Choose current preferences from the notebook.')
            snapshot, ledger = self.store.notebook._scope(conversation)
            with self.store.notes._transaction(ledger):
                self.store.memory._check(snapshot, ledger)
                if len(self._resolve(snapshot, ledger, always)) != len(always):
                    raise Failure('settings_conflict', 'A preference changed or is unavailable. Reload before saving.')
            ids = tuple(always)
        if strength == self.value['strength'] and ids == self.always:
            return self.read()
        value = dict(strength=strength, revision=expected_revision + 1)
        def publish():
            self.value = value
            self.always = ids
        document = dict(version=1, state_id=self.store.state_id, **value)
        if ids:
            document.update(version=2, always=ids)
        try:
            atomic_write(self.path, json.dumps(document).encode(),
                         prefix='.preference-settings-', published=publish)
        except OSError:
            raise Failure('preference_settings', 'Save could not be confirmed. Reload to inspect the saved setting.') from None
        return self.read()
