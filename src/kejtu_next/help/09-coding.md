# Coding and Bash

For a review, paste a diff or select lines in a code tab and choose
**Ask in chat**. You can discuss code without running a command.

> Review this change for mistakes. Show me the smallest failing example.
> Leave the files alone.

For a change, name the checkout, the outcome you want and how to check it.

> In the checkout for the date picker, fix the failing leap-year test.
> Run that test, then show me the diff and what still needs checking.

## Choose how Kejtu can work

- **Files** lets Kejtu read or edit shared files according to the access you
  saved in **Settings → Files**. Sharing a folder does not enable Bash.
- **Quick Terminal** runs one Bash command per request. **Terminal Use**
  also supports interactive sessions and reading long output in pages. On Linux,
  open **Shelf → Installed → Connections** to set up and enable the one you need.
  Choose its shared folders in **Settings → Files**. These terminals start in
  separate sandboxes with networking off.
- **Host commands** (Host Shell) runs Bash directly as your desktop user. The
  switch appears only in specially configured Linux development builds. The
  ordinary Linux packages do not have it.

## Use the Development skill

Type **/** and choose **Development** to give Kejtu a procedure for reading,
editing and testing code. The skill grants no access. You can also ask for
coding help in **Automatic**.

In a regular chat with Host Shell off, explicitly choosing Development requires
**Terminal Use** and its run, output and cancel tools. Quick Terminal alone
cannot provide those three tools. If you only want advice, click the selected
skill under the message box and choose **Automatic**.

When Host Shell is on, Kejtu can use its built-in coding tools directly.
A dedicated coding profile can also use its available tools without the
Terminal Use setup step. Check which tools the current chat actually has.

## Turn Host commands on or off

**Use this only with work you trust.** Commands have your account’s file and
network access, including outside the starting folder. The folder choices in
Files do not restrict them. There is no separate approval for each command.
Source text, command output and images that reach an online model leave your
computer.

1. Open a saved, writable conversation and wait for any reply to finish.
   The switch is absent on a blank draft and in imported conversations.
2. Press the `>_` switch **Host commands** under Send. Check the chat and
   starting folder, then choose **Allow host commands**. The switch lights up.
3. Press the switch again to end access and stop its commands. **Stop** on a
   running reply also ends access. Switching chats leaves the grant with the
   original chat. Restarting Kejtu clears it.

If the switch is missing, check the type of installation and conversation.
Adding a Shelf connection, selecting a skill or asking in chat cannot enable it.

## Work in the right checkout

Ask Kejtu to confirm the folder, Git branch and pending changes before it edits.
A project or module selection does not move Host Shell. Each command starts a
fresh Bash process. A `cd` lasts only inside that command.

Kejtu can pass a working folder (`cwd`) for one command, source read, edit,
patch or image. It must use that folder again on the next call. Omitting it
returns to the starting folder. An already running command keeps its folder.

For a checked edit, Kejtu reads the relevant lines first. A read in one checkout
cannot authorize an edit in another, even if the files match. If the file changed,
a new reply started or the context was compacted, Kejtu needs a fresh read.
A command that writes files directly in Bash bypasses those edit checks.

## What the Host Shell tools do

- `read_source` reads lines of a UTF-8 file and identifies the version it read.
  `edit_source` checks that version and replaces text it has seen. A verified
  edit can reuse the updated lines in the same reply.
- `patch_source` can create or edit up to eight files in one folder tree.
  Check the result for each file.
- `exec` starts a command or a group of independent commands. `process` uses
  the same command identifier to read output, wait or stop a command.
- `get_media` can send a saved PNG or JPEG to a model that accepts images.
  A reference with a path and dimensions alone contains no picture.

## Watch a command or check a result

Click the current status above a reply, even before a command prints
anything. Click **Ran commands** or **Running commands** to see a group.
Open individual commands to compare their output. Some programs print only
when they finish. While you watch a running command, Kejtu can show recent
CPU or I/O activity and when it last printed output. A quiet sample alone
cannot tell you whether the command is stuck.

Click a command, group or the status again to fold it back up. Folding
leaves the commands running.

Click the thin context line below the reply to see the elapsed time and
reopen the list.
Short command labels omit private arguments. The latest reply can also
show excerpts of Kejtu’s progress updates until the next reply starts.
When the Host commands session ends, its commands and output disappear
from the list. The reply time and other tools remain available.

Kejtu can start up to four independent commands together. Each has its own
result. If a wait ends while a command is still running, ask Kejtu to check
the existing command. Look for its exit code and the relevant test result.
A quiet or shortened log alone cannot tell you whether the command passed.
Ask for a saved log before a long run if you need every line.

A command can be up to 120 KiB of UTF-8 text. For a longer script, ask Kejtu to
save it as a file and run it by name. The source editor supports files up to
2 MiB. The model's available space may be smaller.

Each open command shows its latest 8 KiB of output. A completed command can return
up to 32 KiB directly to the model if it fits. A group shares that allowance.
Kejtu can read more in pages. For long logs the session keeps the first 4 MiB
and up to 64 KiB from the end. The middle may be missing.

## Resume after an interruption

Open the message menu and choose **Tool activity**. If the command session
ended, check the files and any saved logs before repeating anything.
Stopping a reply does not undo changes already made.

If Kejtu reports that the model printed tool instructions, those instructions
did not run. Earlier commands or edits may already have finished.

A patch can update some files and leave others untouched. Ask Kejtu to check
each affected file and the Git diff. If a result names a second file under
`check_also`, another editor may still be saving to it. Keep both copies until
all writers are finished and you have compared their contents. Keep recovery
files out of commits.

For a long task, ask Kejtu to save the checkout, changed files, test results
and next step in a Markdown handoff. A new chat with access can read it.
A saved handoff does not carry over a Host Shell grant or running commands.

## What a coding profile remembers

A dedicated coding profile can have its own archive and instructions.
Some profiles use just the conversation history. Others can recall earlier
chats and notes from that archive when permitted. Selecting a project in an
ordinary chat does not switch profiles.

Changes to the profile’s standing instructions apply to new conversations.
Existing chats keep the instructions they started with. Dedicated coding
profiles and some everyday installations load detailed tool guides as needed.
Reading a guide never turns on a tool.
