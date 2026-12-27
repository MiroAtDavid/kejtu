# Offline archive upgrades

The installed Linux app runs the backed-up upgrade on first reopen when your
archive needs it. The recovery directory is named `archive-upgrade-*` and
sits beside the user's `runtime` directory. The package manager only replaces
the program. Each user upgrades their own archive when they next open Kejtu.
See the [installation guide](docs/install.md).

Use the commands below for a source checkout, a separately selected archive,
or recovery from a saved pre-upgrade backup.

The current archive schema is **47**. Schema 47 adds picture generation settings,
request records and original images to core.sqlite3. Existing conversations, images,
search entries and permissions remain unchanged. Generation starts disabled.
Backups include originals and may grow. Older builds require a pre-upgrade backup.
The upgrade command accepts known Kejtu schemas **16–46** and preserves existing
records while adding the missing schema structures. A matching schema 47 archive
returns `already_current` without an upgrade.

Schema 46 added attachment locations and images shared in replies. When upgrading
from a schema earlier than 46, the first open refreshes search entries for image
messages without changing originals or sending images to a model. Upgrading
from 46 to 47 leaves the existing search index in place.

Schema 45 adds a per-request cache usage table. Existing requests keep
their original input and output totals and have unknown cache usage. The older
companion application's `companion.sqlite3` is a different archive format.

## Before upgrading

Save drafts, finish active work and stop the selected installation through its
managed `./kejtu` commands. Keep its backup and the matching older source/runtime.
The upgrader requires the exact archive identity and exclusive owner lock. It
refuses unsettled turns/background runs, foreign or mismatched schemas, linked
paths, and WAL archives needing a separate checkpoint procedure.

Use a new recovery directory outside the archive, with an existing parent. The
command creates a private `before.sqlite3` backup and `prepared.json` receipt
before changing the schema. It verifies the backup, typed fingerprints of every
existing table, SQLite integrity and foreign keys. Schema changes and the version
commit together. Existing prompts, saved configuration and permission intent are
preserved; the upgrade does not enable tools, schedules or background work.

## Commands

From the selected source checkout, using its own environment:

```sh
PYTHONPATH=src .venv/bin/python -B -m kejtu_next upgrade-store \
  --state-dir /explicit/closed/state \
  --expected-state-id EXACT_ID \
  --backup-dir /explicit/new/recovery-directory
```

A completed upgrade writes `completed.json`. If it fails before commit, changes
roll back. If the commit succeeds but the completion receipt cannot be written,
inspect the selected archive and its prepared backup before deciding what to do.
A repeated upgrade command validates a current archive and returns
`already_current`; it does not restore older data or resend uncertain operations.

## Restore a pre-upgrade backup

The restore command accepts prepared backups from schemas **16–46**. Keep the
original backup and matching older runtime. Restoration creates a separate
archive; it does not downgrade or overwrite the running installation.

Select a new, absent destination directory:

```sh
PYTHONPATH=src .venv/bin/python -B -m kejtu_next restore-upgrade-backup \
  --state-dir /explicit/new/restored-state \
  --expected-state-id EXACT_ID \
  --backup-dir /explicit/existing/recovery-directory
```

Restore verifies the backup identity, digest, schema and saved table fingerprints.
It creates a separate archive and owner lock; it never overwrites the upgraded
archive. Use the matching older runtime to inspect the restored schema. Preserve
any work saved after the upgrade before choosing a rollback. Desktop storage,
credentials, external settings and shared documents need their own backups as
described in the installation guide.

[Read the upgrade and restore implementation](src/kejtu_next/adapters/storage/upgrade.py).
