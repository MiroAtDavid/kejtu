"""Version-matched local help through existing exact skill delivery."""
from importlib.resources import files

from .skills import encode, sha


NAME = 'kejtu-app-help'
DESCRIPTION = ('Kejtu help for capabilities, onboarding, settings, memory, projects, modules, tasks, research, Shelf, '
               'documents in the chat sidebar, HTML preview, Browser, Show Kejtu, Markdown editing, PDF passages, Word previews, coding, Bash, '
               'Git, Development, Host Shell, Host commands, Quick Terminal, Terminal Use, terminal setup, '
               'command output, tools, limitations and troubleshooting.')
PATHS = ('SKILL.md', '01-start.md', '02-capabilities.md', '03-memory.md',
         '04-web-files-skills.md', '05-projects-documents.md',
         '06-tasks-background.md', '07-settings-troubleshooting.md', '08-privacy-limits.md',
         '09-coding.md')
PROJECT_GUIDES = 'kejtu-project-guides'


def _package(name, description, bodies):
    manifest = dict(name=name, metadata=dict(name=name, description=description),
                    origin=dict(kind='builtin'),
                    files={path: dict(sha256=sha(body), bytes=len(body)) for path, body in bodies.items()})
    return dict(manifest=manifest, revision=sha(encode(manifest).encode()), files=bodies)


def packages(project_guides=None):
    root = files('kejtu_next').joinpath('help')
    bodies = {path: root.joinpath(path).read_bytes() for path in PATHS}
    result = {NAME: _package(NAME, DESCRIPTION, bodies)}
    if project_guides:
        description = 'Detailed Kejtu guidance for the tools available in this chat.'
        index = 'Read the file for the feature you need. Available files include ' + ', '.join(project_guides) + '.'
        guides = {'SKILL.md': index.encode(), **{path: text.encode() for path, text in project_guides.items()}}
        result[PROJECT_GUIDES] = _package(PROJECT_GUIDES, description, guides)
    return result

