"""Optional authored-note organisation; no inferred topics or approvals."""
import re
import unicodedata

PURPOSES = ('about_user','shared_experience','knowledge','notebook','open_thread')
THREAD_STATES = ('open','parked','done')
BASES = ('unspecified','user_statement','user_summary','observation','hypothesis','reference')
FLAGS = ('coverage-partial','user-rejected')
FIELDS = frozenset(('title','purpose','tags','thread_status','basis','source_quote','source_ref','correction_reason','basis_refs','flags','preference_scope','workspace_scope'))
METADATA_FIELDS = frozenset(('title','purpose','tags','thread_status','flags','preference_scope','workspace_scope'))

def tag_key(value):
    return unicodedata.normalize('NFKC',value).strip().casefold()

# Calendar-shaped labels, not an NLP classifier: ISO/numeric dates, bare
# modern years and English month/day/year labels. Product numbers such as
# 3090, software versions and event dates in note text remain untouched.
_MONTH = r'(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)'
_SEP = r'[\s_./-]*'
_CALENDAR = re.compile(
    r'(?<!\w)(?:19|20|21)\d{2}[-/._](?:0?[1-9]|1[0-2])(?:[-/._](?:0?[1-9]|[12]\d|3[01]))?(?!\d)'
    r'|(?<!\w)(?:0?[1-9]|[12]\d|3[01])[-/._](?:0?[1-9]|1[0-2])[-/._](?:\d{2}|(?:19|20|21)\d{2})(?!\d)'
    r'|^(?:19|20|21)\d{2}$'
    r'|^(?:19|20|21)\d{2}(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01])$'
    r'|^(?:(?:0?[1-9]|1[0-2])[-/](?:0?[1-9]|[12]\d|3[01])|(?:0?[1-9]|[12]\d|3[01])[-/](?:0?[1-9]|1[0-2]))$'
    r'|^\d{1,4}'+_SEP+_MONTH+r'(?:'+_SEP+r'\d{1,4})?$'
    r'|^'+_MONTH+r'(?:'+_SEP+r'\d{1,4}){1,2}$'
    r'|^'+_MONTH+r'$'
    r'|^(?:today|yesterday|tomorrow)$')

def topic_error(value):
    if (not isinstance(value,str) or not tag_key(value) or '\x00' in value
            or len(value.encode())>80 or len(tag_key(value).encode())>80):
        return 'tags'
    key=tag_key(value)
    if _CALENDAR.search(key): return 'tags_date'
    if key.replace('-','_') in {*PURPOSES,*BASES,*THREAD_STATES} or key.replace('_','-') in FLAGS:
        return 'tags_state'
    return None

def usable_topic(value):
    try: return topic_error(value) is None
    except (ValueError,TypeError,UnicodeError): return False

def validate_fields(args):
    def text(value,maximum):
        return isinstance(value,str) and '\x00' not in value and len(value.encode())<=maximum
    if 'workspace_scope' in args and args['workspace_scope'] not in ('global','project','module'):
        raise ValueError('workspace_scope')
    if 'title' in args and not text(args['title'],240): raise ValueError('title')
    if 'preference_scope' in args and (not text(args['preference_scope'],240)
            or args['preference_scope'] and not args['preference_scope'].strip()):
        raise ValueError('preference_scope')
    for name,allowed in (('purpose',PURPOSES),('basis',BASES),('thread_status',THREAD_STATES)):
        if name in args and args[name] not in allowed: raise ValueError(name)
    if 'tags' in args:
        tags=args['tags']
        if not isinstance(tags,list) or len(tags)>5: raise ValueError('tags_limit')
        for tag in tags:
            reason=topic_error(tag)
            if reason: raise ValueError(reason)
        if len({tag_key(tag) for tag in tags})!=len(tags): raise ValueError('tags_duplicate')
    if 'flags' in args:
        flags=args['flags']
        if (not isinstance(flags,list) or len(flags)>len(FLAGS) or
                any(flag not in FLAGS for flag in flags) or len(set(flags))!=len(flags)):
            raise ValueError('flags')
    if 'source_quote' in args and (not text(args['source_quote'],2048) or not args['source_quote'].strip()):
        raise ValueError('source_quote')
    observation = args.get('basis') == 'observation' and args.get('preference_scope')
    if 'source_ref' in args and (not text(args['source_ref'],512) or not args['source_ref']
            or not (args.get('source_quote') or observation)):
        raise ValueError('source_ref')
    if 'correction_reason' in args and (not text(args['correction_reason'],256) or
            not args['correction_reason'].strip() or not args.get('source_quote') or not args.get('read_ref')):
        raise ValueError('correction_reason')
    if 'basis_refs' in args:
        refs=args['basis_refs']
        if (not isinstance(refs,list) or len(refs)>4 or
                any(not text(ref,512) or not ref for ref in refs) or len(set(refs))!=len(refs)):
            raise ValueError('basis_refs')

def field_schemas():
    return {**{name:{'type':'string'} for name in
        ('title','source_quote','correction_reason')},
        'source_ref':{'type':'string','description':
            'Earlier user message read_ref from search_memory. For adoption on request, quote it exactly and link the unchanged '
            'old note in basis_refs. Corrections quote the current message without source_ref.'},
        **{name:{'type':'string','enum':list(values)} for name,values in
           (('purpose',PURPOSES),('basis',BASES),('thread_status',THREAD_STATES))},
        'tags':{'type':'array','items':{'type':'string'}},
        'flags':{'type':'array','items':{'type':'string'}},
        'basis_refs':{'type':'array','items':{'type':'string'}},
        'workspace_scope':{'type':'string','enum':['global','project','module'],'description':
            'Discovery context only: new notes inherit the turn; about_user defaults global. '
            'Edits preserve context unless supplied.'},
        'preference_scope':{'type':'string','description':
            'Save durable preferences as short about_user notes scoped to the specific activity. '
            'Explicit: user_statement/user_summary + source_quote. For repeated choices or corrections, '
            'use observation + source_ref (same choice and workspace now and 1–90 days ago, no quote). '
            'Never infer from moods, one-offs, silence or your own replies. Revise on changed patterns. '
            'Empty clears scope, omission preserves it.'}}
