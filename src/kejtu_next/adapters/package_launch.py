"""The words a package uses to say how its tool is started.

A package's launch line (command, arguments, settings, working folder) may name
three places and may declare account fields. Two adapter families read those
words: skills reads a package folder and decides whether the line can be used
at all, and the tool connections save the line and start the program. Both must
agree on the spelling and on what a valid account field is, so both read them
in this module. Until 7 December 2026 the tool connections owned them and the
skills family imported them across (``mcp.config.input_fields``,
``mcp.files.SHARED_ROOT``) and repeated the three names as text.

Only the vocabulary and its shape check live here. What each place resolves to
(the package's tree, its data folder, the folders the owner shared in Files) and
when it is filled in stay with the tool connections, which own launching.

A shared adapter module (see ``adapters/__init__.py``); it imports nothing from
this package.
"""
import re

# The package's own tree, and the folder its programs keep their data in.
PLACES = ('${PLUGIN_ROOT}', '${PLUGIN_DATA}')

# The folders the owner shared in Files. A package may ask for this root as one
# whole argument or setting; which folders stand behind it is decided in Files,
# never by the package.
SHARED_ROOT = '${KEJTU_SHARED_ROOT}'

# The names behind the three places. A package cannot declare an account field
# under one of them, and none of them is a setting someone has to fill in.
RESERVED_NAMES = ('PLUGIN_ROOT', 'PLUGIN_DATA', 'KEJTU_SHARED_ROOT')


def input_fields(value):
    """Package-declared environment inputs. Values are never part of this metadata."""
    if not isinstance(value, list) or not 1 <= len(value) <= 16:
        raise ValueError('A package declares 1–16 account fields.')
    names = set()
    for field in value:
        if (not isinstance(field, dict) or set(field) != {'name', 'label', 'secret'}
                or not isinstance(field['name'], str)
                or not re.fullmatch('[A-Za-z_][A-Za-z0-9_]{0,79}', field['name'])
                or field['name'] in names or field['name'] in RESERVED_NAMES
                or not isinstance(field['label'], str) or not 1 <= len(field['label']) <= 100
                or any(ord(c) < 32 for c in field['label']) or type(field['secret']) is not bool):
            raise ValueError('Invalid package account field.')
        names.add(field['name'])
    return value
