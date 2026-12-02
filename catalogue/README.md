# Kejtu's starter Shelf

The app ships an offline catalogue of nine optional upstream packages and two bundled Kejtu adaptations.
These optional packages start uninstalled. Projects, Learning & study and
Development come with Kejtu. Upstream package payloads are downloaded directly
from their original public GitHub repositories only when someone chooses Install.
Improve a process and Project risks are bundled with their licences and provenance.
There is no catalogue model call, account broker or mirrored package service.

## Sources and maintenance

`sources.json` is the maintainer's selection: original repository, exact commit,
package directory, licence evidence, short presentation and setup requirements.
The shipped snapshot lives at `src/kejtu_next/shelf/catalogue.json`. It records every
selected file's size, Git blob identity and SHA256, the upstream licence paths and
the ordinary package reader's description. Original upstream skill files are never rewritten. The bundled adaptations are maintained in
`src/kejtu_next/shelf/kejtu-improve-a-process` and `src/kejtu_next/shelf/kejtu-project-risks`, with their upstream provenance recorded there.

Run `python3 tools/build_shelf_catalogue.py` in an environment with the skills
extra installed. It reads the selected public sources, validates them with the
existing bundle reader, and replaces the snapshot only after every entry passes.
Use `--refresh --output <candidate.json>` to examine newer upstream commits before
updating the maintained selection. Review the diff, update the matching source
pins in `sources.json`, and rebuild. A failure leaves the previous snapshot intact.
No refresh updates installed packages or credentials. New app catalogues can offer
an update only for an installation already recorded as that exact Shelf entry.

### Publishing a catalogue revision

Review and qualify the full manifests for the new list. Give the list a sequence
number greater than the last publication. Run this command locally with the
dedicated signing key stored outside Git.

```sh
python tools/sign_shelf_catalogue.py reviewed-snapshot.json --sequence NUMBER --key /private/path/key.pem --destination staged-shelf
```

Copy the staged `manifests/` files and `catalogue.json` into
`MiroAtDavid/kejtu-packages` on `main` in the same commit. Keep previous
content-addressed manifests available to people who still have an older saved
list. The app verifies the signature before replacing its local list and
checks the selected manifest and upstream blobs at install time.

### Adding a bundled skill

Place the verified `SKILL.md`, `LICENSE` and `PROVENANCE.md` in
`src/kejtu_next/shelf/<id>/`. The skill name and the distinct catalogue ID
must match. Preserve the licence and record the original repository, pinned
commit and upstream directory in the provenance. Add a source record to
`sources.json` with `bundled` equal to the ID, an empty `path`,
`upstream_path`, `license_files: ["LICENSE"]`, and the usual presentation,
repository, commit and licence fields. The builder validates these files and
produces their content pins and package description. Review the snapshot diff
and test Browse installation, including reopening the installed revision with
Web access off. Package data is included by the Shelf package-data rule in
`pyproject.toml`.

The normal builder downloads remote entries. To add local entries offline while
retaining the existing remote pins, build each new bundled source with
`build(source)` from `tools/build_shelf_catalogue.py`, append the validated
results to the existing snapshot in source order, and recompute `revision` as
the SHA256 of the concatenated entry digests encoded as UTF-8. Confirm every
reused entry still corresponds exactly to its source record and review that the
nine existing entries are unchanged. Use the normal builder when refreshing
remote pins.

Admission here means the original files and supported components are verified;
it is not a security audit or a claim that a hosted service is free. Account access,
service subscriptions, client eligibility and provider limits still apply. OAuth
must be checked with each user's own account. Host-specific extras are shown in
preview. Links are never followed or extracted: a link needed by a component is
refused; an unused host shortcut remains inert upstream bytes.

## Reused owners

The existing bundle reader parses local folders and verified online bytes. The
existing disposable import worker owns download lifetime. The existing public
HTTPS adapter owns address validation. The existing Shelf coordinator records
installation/update/removal and component ownership. Skills retain complete source
files and licence evidence; Connections retains sign-in, keys and tool permissions.
The backend import starts with every part off. Shelf’s explicit Install & enable action then enables skills and available tools, with account sign-in when required. There is no new database schema.

Icons are the original ISC-licensed Lucide SVGs, bundled for offline display.
`desktop/static/shelf-icons/SOURCES.json` records their exact upstream revision and
hashes; its adjacent LICENSE preserves attribution. They are decorative category
icons, not claims of publisher endorsement.

## Repeatable package checks

Run `python3 tools/check_shelf_catalogue.py --output .state/shelf-check-YYYYMMDD`
in a repository environment with the runtime and skills dependencies. This downloads
the pinned original packages and checks installation, exact enabled skill/resource
reads, disable/reopen, removal and reinstall through the existing application
owners in disposable synthetic state. Temporary state stays under the output
directory, on disk. Use `--entry todoist` (repeatable) to
check a specific entry. Each package has a bounded run; failures remain failures
in the incremental `results.json` report. Original upstream effects are never
executed by the instruction-file checks.

The report keeps remote account sign-in and live-model quality separate from
package lifecycle results. A remote package installing successfully does not prove
its account works or that its tools can act. Out-of-package Markdown references
are listed for review; importing a skill does not supply those missing files.
Use an isolated test account for live service checks and keep its credentials in
the existing desktop keyring. No mailbox credentials, browser sessions or login
codes belong in catalogue sources or test reports.

## Local publisher-binary mail recipe

Private maintainer checkouts that include `catalogue/recipes/mail-mcp` can import
the IMAP, drafts and SMTP recipe from that folder. It uses the original
mail-mcp v0.6.1 Linux x86-64 binary. Incoming and outgoing account details are
collected together in Shelf; mailbox organisation, drafts and sending are enabled.
Import the recipe through **Shelf → Install from**. An app with local package account support already has the
machinery this recipe needs. The executable is downloaded from the publisher and verified; it is
not bundled or mirrored. This trial is separate from the online starter listing.
Its README records setup, attribution and supported scope.

A recipe can declare `inputs` (name, label and password masking), binding each
whole environment value as `${NAME}`. Only those explicit inputs are collected;
there is no ambient environment lookup or secret interpolation into arguments.
Account values are entered after installation and stored by Connections in the
keyring. Native install requests leave these bindings empty. `network: true` is
shown in preview; tools stay disabled until setup. `protocol_mode: legacy` selects
the SDK compatibility handshake before launch; omitted means its usual auto mode.
