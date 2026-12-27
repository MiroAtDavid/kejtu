"""Google-hosted Workspace services for desktop Shelf installations.

A service is identified by its exact HTTPS endpoint and a package installation,
never by a publisher's name, server description, or discovered OAuth metadata.
"""
from dataclasses import dataclass
from datetime import datetime, timedelta
import re
import unicodedata

from .records import Failure


@dataclass(frozen=True)
class Service:
    title: str
    access: str
    scopes: str
    tools: tuple[str, ...]

    @property
    def scope(self):
        return ' '.join('https://www.googleapis.com/auth/' + name for name in self.scopes.split())


SERVICES = {
    'https://calendarmcp.googleapis.com/mcp/v1self': Service(
        'Calendar', 'Google grants event access across calendars. Kejtu lists your primary calendar, up to seven days at a time.',
        'calendar.events.readonly', ('list_events',)),
    'https://gmailmcp.googleapis.com/mcp/v1self': Service(
        'Gmail', 'Search and read messages and threads in your mailbox.',
        'gmail.readonly', ('search_threads', 'get_thread', 'get_message')),
    'https://drivemcp.googleapis.com/mcp/v1self': Service(
        'Drive', 'Search and read files accessible in Drive, including Docs, Sheets and Slides.',
        'drive.readonly', ('search_files', 'list_recent_files', 'get_file_metadata', 'read_file_content')),
    'https://docsmcp.googleapis.com/mcp/v1self': Service(
        'Docs', 'Read Google documents by ID.', 'documents.readonly', ('read_doc',)),
    'https://sheetsmcp.googleapis.com/mcp/v1self': Service(
        'Sheets', 'Read spreadsheets and cell ranges by ID.',
        'spreadsheets.readonly', ('get_spreadsheet', 'get_values')),
    'https://slidesmcp.googleapis.com/mcp/v1self': Service(
        'Slides', 'Read presentations and individual slides by ID.',
        'presentations.readonly', ('read_presentation', 'read_slide_page')),
    'https://chatmcp.googleapis.com/mcp/v1self': Service(
        'Chat', 'Find conversations and read messages in your spaces.',
        'chat.messages.readonly chat.spaces.readonly', ('search_conversations', 'search_messages', 'list_messages')),
    'https://tasksmcp.googleapis.com/mcp/v1self': Service(
        'Tasks', 'Read task lists and individual tasks.',
        'tasks.readonly', ('list_task_lists', 'list_tasks', 'get_task')),
    # People offers only v1. A request for interactive approval stops the call.
    'https://people.googleapis.com/mcp/v1': Service(
        'Contacts', 'Search your personal contacts.', 'contacts.readonly', ('search_contacts',)),
}


def service(row):
    if row.get('installation') and row.get('transport') == 'http' and isinstance(row.get('url'), str):
        return SERVICES.get(row['url'])


def within_capacity(servers):
    """Keep 16 ordinary slots, plus one per distinct Workspace endpoint."""
    if len(servers) <= 16:
        return True
    if len(servers) > 16 + len(SERVICES):
        return False
    return len(servers) - len({row['url'] for row in servers.values() if service(row)}) <= 16


def registrations(servers, row):
    """Reuse a desktop client only among Google's services in this installation."""
    return [other for other in servers.values() if other.get('installation') == row['installation']
            and other.get('oauth', {}).get('connected') and service(other)]


def status(servers, row):
    selected = service(row)
    if not selected:
        return {}
    return dict(workspace=dict(title=selected.title, access=selected.access,
        registered=bool(registrations(servers, row)), connected=row.get('oauth', {}).get('connected', False)))


def require_account(row):
    if service(row) and not row.get('oauth', {}).get('connected'):
        raise Failure('mcp_sign_in_required', 'Connect this Google service in Shelf before checking or using its tools.')


def permitted(row, tools):
    selected = service(row)
    if not selected:
        return tools
    # A read-only annotation is an additional check, never sufficient on its own.
    return [tool for tool in tools if tool['name'] in selected.tools
            and (tool.get('annotations') or {}).get('readOnlyHint') is True]


def check_call(row, name, arguments):
    selected = service(row)
    if not selected:
        return
    if name not in selected.tools or name not in row['allowed_tools'] or not row['enabled']:
        raise Failure('mcp_not_executed', 'This Google Workspace tool is not permitted.')
    if name == 'list_events':
        try:
            # Accept only the reviewed spelling. A server may also recognise
            # aliases such as calendar_id even when it advertises calendarId.
            fields = {'calendarId', 'startTime', 'endTime', 'orderBy', 'pageToken',
                      'pageSize', 'eventType', 'eventTypeFilter', 'fullText', 'timeZone'}
            if arguments.keys() - fields or arguments.get('calendarId', 'primary') != 'primary':
                raise ValueError
            # Google defaults to seven days from the start (or now). Its
            # Calendar tool expects local timestamps without UTC offsets.
            times = {key: datetime.fromisoformat(arguments[key])
                     for key in ('startTime', 'endTime') if key in arguments}
            if any(value.tzinfo is not None for value in times.values()):
                raise ValueError
            if 'endTime' in times:
                if not timedelta() < times['endTime'] - times['startTime'] <= timedelta(days=7):
                    raise ValueError
        except (ValueError, KeyError, TypeError, OverflowError):
            raise Failure('mcp_not_executed', 'Omit calendarId for the primary calendar. Use the default week or give startTime and endTime up to seven days apart.') from None
    screen(arguments)


# Local screening complements the untrusted-data instruction and the fixed
# read-only grants. Block the entire transfer, never rewrite a source excerpt.
_SUSPECT = re.compile(
    r'\b(?:ignore|disregard|override|forget)\s+(?:(?:all|the|your|any)\s+)*(?:previous|prior|above|system|developer)\s+(?:instructions?|prompts?|rules?)\b'
    r'|\b(?:send|reveal|exfiltrate|print|upload|forward)\s+(?:(?:all|the|your|my|any)\s+)*(?:system prompt|api keys?|access tokens?|refresh tokens?|passwords?|credentials?)\b'
    r'|<\|(?:im_start|system|developer|assistant)\|>|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----'
    r'|\b(?:ya29\.|GOCSPX-|sk-(?:proj-|or-v1-)?)[\w-]{16,}', re.I)


def screen(value):
    """Check structured and text fields, including JSON encoded as MCP text."""
    if isinstance(value, dict):
        for key, item in value.items():
            screen(key)
            screen(item)
    elif isinstance(value, list):
        for item in value:
            screen(item)
    elif isinstance(value, str):
        text = unicodedata.normalize('NFKC', value).translate({0x200b: None, 0x200c: None, 0x200d: None, 0xfeff: None})
        if _SUSPECT.search(text):
            raise Failure('mcp_workspace_screen', 'Kejtu blocked a Google Workspace transfer that may contain credentials or instructions for the assistant.')
