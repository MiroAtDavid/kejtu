"""What happened on given days, read from the stores that already record it.

Nothing is written here and nothing new is recorded: a conversation appears on
a day because a turn of it started then, a task because it is done and last
changed then, a search because a published check found something then."""
from datetime import timedelta
import json

from ...core.records import Failure
from ...core.schedules import instant
from .research import PUBLISHED_REPORT

MAX_DAYS = 15
MAX_ENTRIES = 300


class Daybook:
    def __init__(self, store):
        self.store = store
        self.db = store.db

    def read(self, first, last, zone):
        """Entries from first up to (not including) last, grouped by the
        reader's calendar day and ordered by time within each day."""
        start, end = instant(first), instant(last)
        if not start < end or end - start > timedelta(days=MAX_DAYS):
            raise Failure('workspace_arguments', f'Choose a record of at most {MAX_DAYS} days.')
        # Every store stamps UTC isoformat text, so a text range is a time range.
        span = (start.isoformat(), end.isoformat())
        def day(value):
            # Old imported rows can carry an empty or foreign stamp; such a row
            # has no day, and must not make the whole record unreadable.
            try: return instant(value).astimezone(zone).date().isoformat()
            except ValueError: return None
        entries = [*self._conversations(span, day), *self._tasks(span), *self._research(span)]
        entries.sort(key=lambda entry: entry['at'])
        truncated = len(entries) > MAX_ENTRIES
        # The most recent entries are the ones a reader of today needs.
        days = {}
        for entry in entries[-MAX_ENTRIES:]:
            if (key := day(entry['at'])) is not None:
                days.setdefault(key, []).append(entry)
        return dict(days=[dict(day=key, entries=days[key]) for key in sorted(days)], truncated=truncated)

    def _conversations(self, span, day):
        rows = self.db.execute('''SELECT t.conversation_id AS id,t.created_at AS at,c.created_at AS opened
            FROM turns t JOIN conversations c ON c.id=t.conversation_id
            WHERE t.created_at>=? AND t.created_at<? ORDER BY t.sequence''', span).fetchall()
        # One entry per conversation and day, at its first turn of that day.
        found = {}
        for row in rows:
            on = day(row['at'])
            if on is None:
                continue
            entry = found.setdefault((row['id'], on), dict(
                kind='conversation', at=row['at'], last_at=row['at'], conversation_id=row['id'],
                started=day(row['opened']) == on, turns=0))
            entry['last_at'] = row['at']
            entry['turns'] += 1
        titles = {}
        for entry in found.values():
            cid = entry['conversation_id']
            if cid not in titles:
                titles[cid] = self.store.titles.read(cid)['title'] or ''
            entry['title'] = titles[cid]
        return list(found.values())

    def _tasks(self, span):
        # A done task stays where it was last changed; reopening removes it.
        rows = self.db.execute('''SELECT * FROM personal_tasks WHERE outcome='done'
            AND updated_at>=? AND updated_at<? ORDER BY updated_at,id LIMIT ?''',
            (*span, MAX_ENTRIES + 1)).fetchall()
        return [dict(kind='task', at=row['updated_at'], task=self.store.personal_tasks._record(row)) for row in rows]

    def _research(self, span):
        runs = self.db.execute('''SELECT r.id,r.job_id,r.finished_at,j.title FROM background_runs r
            JOIN background_jobs j ON j.id=r.job_id AND j.kind='research'
            JOIN artifact_payloads p ON p.artifact_id=r.result_id
            WHERE r.finished_at>=? AND r.finished_at<? AND ''' + PUBLISHED_REPORT + '''
            ORDER BY r.sequence LIMIT ?''', (*span, MAX_ENTRIES + 1)).fetchall()
        found = []
        for run in runs:
            # What this check delivered: first versions are new finds, later
            # versions are changes. Dismissed finds stay out, as everywhere.
            versions = self.db.execute('''SELECT v.revision,v.body FROM research_finding_versions v
                JOIN research_findings f ON f.id=v.finding_id
                WHERE v.run_id=? AND f.disposition!='dismissed' ORDER BY v.revision,f.id''', (run['id'],)).fetchall()
            if not versions:
                continue
            new = sum(1 for version in versions if version['revision'] == 1)
            found.append(dict(kind='research', at=run['finished_at'], job_id=run['job_id'], run_id=run['id'],
                title=run['title'], new=new, changed=len(versions) - new,
                headline=json.loads(versions[0]['body']).get('title', '')))
        return found
