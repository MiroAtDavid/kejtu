# Coding and Bash

You can build a tool in the same conversation where you thought of it.
Describe what you want, try it beside chat and point to what you’d change.
In an existing project, Kejtu can trace a bug across files, edit the code,
run your tests and show you the diff.

> My train ride takes 20 minutes. Turn my reading list into a page that shows
> what I can finish before my stop. Start with three articles that take 8, 20
> and 35 minutes. Give me a slider for the time I have. Save it as a single
> `reading.html` file and send me the link.

Give Kejtu **Read & write** access to a folder in **Settings → Files** and
name that folder in your request. Click the link in the reply. The page runs
beside chat, with no server or terminal to set up. Move the slider to 20.
Both the 8-minute and the 20-minute articles should fit.

## Try a change while the page is open

> Keep the longer articles visible, but dim them. Put the ones I have time
> for at the top.

When Kejtu saves the file, the preview refreshes in place. Drag the divider
to see how the page feels on a narrow screen.

For a page with several files, open it from your project module’s
**Resources** and choose **Preview**. Switch to **Source** to make an edit
yourself, then choose **Save & preview**. Use **Show Kejtu** to attach the
view to your next question.

With the module selected, its folder shared and workspace reading enabled,
a model that accepts images can also try the saved page in Kejtu’s offline
browser. Ask it to move the slider and check the page at two widths.

## Review a change

Open a source file in **Resources**, select a few lines and choose **Ask in
chat**. Your draft includes the code, path and line numbers. Kejtu marks an
unsaved selection so you can discuss an edit before saving it.

> Walk me through this filter. What happens when the article takes exactly
> as long as the train ride?

You can also paste a Git diff and ask for a review. Leave the skill on
**Automatic** for either approach. With an online model, the provider
receives the code, images and command output you send.

## Fix a bug and test it

Suppose the filter leaves out the 20-minute article. Give Kejtu write access
to the project, enable a terminal and save any edits you want the tests to
use. Ask for a test that fails before the fix and passes afterwards.

> In my reading list project, the 20-minute article disappears when I have
> exactly 20 minutes. Check the branch and my pending changes. Add a test
> that catches the bug, run it, then fix the filter. Show me the diff and
> the test results before and after the change.

## Choose how Kejtu can work

Use **Settings → Files** to share a folder. Choose **Read only** for a review
or **Read & write** for edits. Choose a terminal separately when you want
Kejtu to run commands.

- **Quick Terminal** runs one Bash command per request. Pair it with
  **Automatic** for a quick check. It uses the Python that comes with Kejtu.
- **Terminal Use** also supports interactive sessions and reading long logs
  one page at a time. It uses system Node.js 22.12 or newer.

Both terminals in the Linux packages start in separate sandboxes with
networking off. Use a project with its test tools installed.

1. In **Shelf → Installed → Connections**, set up and enable the terminal.
2. In **Settings → Files**, choose the project folder and its access level.
   Some tests need to write temporary files.
3. Expand **Tools using these folders**, select the terminal and choose
   **Save changes**. Check the folders it can use before running a command.

## Use the Development skill

Type **/** and choose **Development** to guide Kejtu through reading, editing
and testing code. You control access separately. In a regular chat in the
Linux packages, this skill uses **Terminal Use** with the run, output and
cancel tools enabled. For Quick Terminal or advice alone, click the skill
below the message box and choose **Automatic**.

## Watch a command or check a result

Ask for the command, exit code and relevant test output. If a command is
still running, ask Kejtu to follow that run. Some programs stay quiet until
they finish. Ask for a saved log before a long run if you need every line.

## Resume after an interruption

To pick up the work tomorrow, ask Kejtu to save the folder, changed files,
test results and next step in a Markdown file. Reopen this conversation or
give a new chat access to the file. Check its folder and tool access.
Running commands stay with the original session.

If a reply stopped midway, open the message menu and choose **Tool activity**.
Check the files, Git diff and any saved logs before repeating work. Stopping a
reply leaves completed edits in place. If the model printed tool instructions,
those instructions did not run. Earlier steps may already have finished.

## Turn Host commands on or off

Specially configured Linux development builds offer **Host commands**
(Host Shell). The switch gives one conversation direct Bash access as your
desktop user, along with Kejtu’s built-in coding tools. The Linux downloads
use the two Shelf terminals described above.

<details>
<summary>Start and end a Host commands session</summary>

**Use this only with work you trust.** Commands have your account’s file and
network access, including outside the starting folder. The folder choices in
Files do not restrict them. There is no separate approval for each command.
Source text, command output and images sent to an online model leave your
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

With the switch off, choosing Development in a regular chat requires
Terminal Use. A dedicated coding profile can use its available tools directly.

</details>

<details>
<summary>Work in the right checkout</summary>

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

</details>

<details>
<summary>Read, edit and patch source files</summary>

- `read_source` reads lines of a UTF-8 file and identifies the version it read.
  `edit_source` checks that version and replaces text it has seen. A verified
  edit can reuse the updated lines in the same reply.
- `patch_source` can create or edit up to eight files in one folder tree.
  Check the result for each file.
- `exec` starts a command or a group of independent commands. `process` uses
  the same command identifier to read output, wait or stop a command.
- `get_media` can send a saved PNG or JPEG to a model that accepts images.
  A reference with a path and dimensions alone contains no picture.

A patch can update some files and leave others untouched. Ask Kejtu to check
each affected file and the Git diff. If a result names a second file under
`check_also`, another editor may still be saving to it. Keep both copies until
all writers are finished and you have compared their contents. Keep recovery
files out of commits.

</details>

<details>
<summary>Follow commands and understand output limits</summary>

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

Kejtu can start up to four independent commands together. Each has its own result.

A command can be up to 120 KiB of UTF-8 text. For a longer script, ask Kejtu to
save it as a file and run it by name. The source editor supports files up to
2 MiB. The model's available space may be smaller.

Each open command shows its latest 8 KiB of output. A completed command can return
up to 32 KiB directly to the model if it fits. A group shares that allowance.
Kejtu can read more in pages. For long logs the session keeps the first 4 MiB
and up to 64 KiB from the end. The middle may be missing.

</details>

<details>
<summary>What a coding profile remembers</summary>

A dedicated coding profile can have its own archive and instructions.
Some profiles use just the conversation history. Others can recall earlier
chats and notes from that archive when permitted. Selecting a project in an
ordinary chat does not switch profiles.

Changes to the profile’s standing instructions apply to new conversations.
Existing chats keep the instructions they started with. Dedicated coding
profiles and some everyday installations load detailed tool guides as needed.
Reading a guide never turns on a tool.

</details>
