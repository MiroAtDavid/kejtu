# Privacy and practical limits

Kejtu's archive is local. Model requests go to the configured endpoint. A local
Ollama endpoint can keep inference on your machine; a remote endpoint receives
the context sent in each request, including relevant chat, memory and tool data.
Web/search and connected tools contact their own services even when the model is
local. Local storage is not a promise that every action is offline.

After the first completed exchange, Kejtu may make one additional model request
to name the conversation while the chat is idle. It uses short excerpts of that
exchange and the conversation’s saved model connection, so a remote provider
receives those excerpts and the request uses its allowance. Saved titles are
reused; failed attempts are not automatically retried.

Provider credentials belong in Settings and use the supported credential store.
Keys of connections you add are kept in the same system keyring; a connection saved
by an earlier version keeps its key in the settings file until you import it again.
ChatGPT sign-in tokens are kept separately in owner-only files inside the private
application state, and refreshed when needed. Treat state backups as private too.
They are never stored in browser storage or the source release.
Do not put secrets in prompts, profiles committed to Git or shared examples.
Folder sharing, connection/tool permissions and source access limit what tools
can read or change. Sharing a parent folder does not expose Kejtu’s private
archive, launch settings, backups or logs. Project Resources applies the same
private-state boundary. Existing read-only program/dependency mounts may be listed
separately in Connections. Review the actual saved choices.

## Code and command output

Sharing a folder with Files and allowing a Shelf terminal to use that folder
are separate choices. On specially configured Linux development builds,
**Host commands** gives one chat your desktop account’s file and network
access. It can reach private files outside your shares. End it with the
same switch under Send. See **Help → Coding and Bash**.

Commands can print secrets. Review what a program may expose before asking
Kejtu to run it. An online model can receive source, output and images.
Opening activity or a command’s output makes no model request. Commands and
output appear only in the original Host commands session. For troubleshooting,
Kejtu keeps local execution details such as timing and exit codes for seven
days after a reply finishes. These records omit command lines and log text.
Memory search skips them. Idle cleanup leaves open sessions and commands
with uncertain outcomes alone. Messages and saved notes keep their own history.

## What is not promised

- Perfect recall, correctness, document fidelity or semantic understanding.
- Automatic access to all files, accounts, browsers, contacts or email.
- A bundled model, paid API key or fully provisioned optional runtime.
- A permanent background service or desktop notification alarms.
- General document-vault/vector-database ingestion from the older app.
- Arbitrary terminal/script execution merely because a skill contains code.
- Automatic email sending or account login without access to the relevant
  service and a tool that can perform the action.
- Complete erasure of quotations, exports, backups or provider-held data when
  one exchange is deleted.

Kejtu is available as a Linux preview in Debian, Arch and Fedora packages
and as source. Some optional tools depend on Linux services, Bubblewrap or
external providers. Check **Settings → About** for your version.

The published LongMemEval development result concerns a specific history-only
test. It is not a measure of every feature, a reliability guarantee or evidence
that a newly configured local model behaves identically.

## Keep results inspectable

Review meaningful changes and source links. Back up your archive and shared
working files; they are separate stores. The source distribution must not contain
personal archives, credentials or private test data. This manual is part of the
application source and contains no personal installation state.
