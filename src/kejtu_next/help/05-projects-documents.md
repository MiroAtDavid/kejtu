# Projects, documents and learning

## Open a file beside chat

1. Open **Projects** in the main sidebar. It opens the project you used last; choose another one from the list beside it. On **Overview**, click a module’s name to expand it. Choose **Conversation** in that module to start a new chat linked to both the project and the module.
2. To use the conversation you are already in, open the project selector below the message field and choose the project and its module. The conversation sidebar shows **Current module** and a collapsible **Resources** file list.
3. Expand **Resources** and click a file. It opens in a tab to the right of the conversation. If you just added a file to the module folder, use **Refresh folder**. The plus button, **New Markdown document**, opens a blank draft.

Git patch files (`.patch` and `.diff`) open as read-only text. Large diffs have numbered pages. Use the arrows or enter a page number to move through the file.

For a code review, start with the diff. To run tests or make checked edits in
another checkout, see **Help → Coding and Bash**. Changing the selected
module changes Resources. It does not change the Host Shell starting folder.

The file list shows the module’s assigned folder. If the list is empty, check which module the conversation is linked to and which Resources folder that module uses. Drag the divider to resize the document pane, or focus it and use the arrow keys. **Close document pane** hides the pane and keeps its open tabs and drafts. Drag tabs to reorder them, or focus a tab and press Alt+Shift+Left or Right.

## Open a file link from a reply

Click the filename in a reply. Supported files in your module can open in
Resources. Local picture links in the same reply open together in **Images**.
Opening a file link does not send its contents to the model. If the file is
in another checkout, ask for a link with the full
path. A previous command’s working folder does not carry over to links.

Logs, plain text and source files open beside chat, even without a project.
Outside Resources the tab is read-only. Use **Find** or press Ctrl+F
(Command+F on Mac) in the file to search. Line numbers help you refer to an
entry in chat. Supported source languages also show syntax highlighting.
For large files, **Previous** and **Next** move between sections. Find
searches the current section. **Reload** reads the latest saved version.
Choose **Pop out** to open the separate file preview.

Click a local `.md` or `.markdown` link in a reply to read it beside chat,
even without a project. Outside Resources this is a read-only preview. The
file needs Files access or Host Shell in this chat. Click the link again or
use **Reload** to update the same tab. **Source** shows the original text,
including for files too large to format. Switching chats closes linked previews.

## Preview an HTML page

Ask Kejtu for a single HTML file and click its `.html` or `.htm` link.
Interactive pages work without a project, Bash or a server. If the app needs
a development server, use its running address in **Browser** instead.
Outside Resources, the preview uses just the linked file
(up to 8 MiB), so include styles, images and scripts in the page itself. The
file must be shared under Files or accessible through Host Shell in this chat.
When the saved HTML changes, the open preview checks the new version and
refreshes in place. Click the link again or choose **Reload** to refresh
manually. **Source** shows the text without running it. Switching chats closes
these preview tabs.

Open an HTML file in Resources for editing and multi-file pages. **Preview**
runs the page and its local JavaScript in a separate offline browser. Styles,
scripts and images can load from the module’s shared folder. Click the page to
interact, use Tab to move through it, and press Escape to return to the toolbar.
On Linux, the live view supports Ctrl+C to copy selected text and Ctrl+F to
find text. **Quote** adds the selection to your draft without sending it. With
nothing selected, Quote lets you click a part of the page: it arrives as a
picture of that part with a line naming it, such as `button.primary · Save`.
Click
the **switch button** beside Find for Chromium compatibility mode; it stays lit
and named **Chromium** while that mode is on, and a second click returns.
Both modes stay offline. Switching restarts the page from the saved file.

Drag the divider to try a narrower layout. After a reply, the active HTML
preview checks for changes to the saved HTML file. Unsaved source edits stay
intact. Use **Reload from disk** in the file menu to pick up changes to other assets.

Choose **Source** to edit the HTML. **Save & preview** saves your edits and
opens the updated page. **Show Kejtu** attaches the view you are looking at to
the chat draft. Add a question and send it with a model that accepts images.

You can also ask Kejtu to check a page itself. For example, “Open
`site/index.html`, click Return, and check how it looks at phone width.”
Select the module in chat, share its Resources folder under Files, and use a
model that accepts images. Workspace read access is enough. Kejtu opens the
saved page in its own offline browser, runs local JavaScript, and sends each
requested view to that model. It can click, scroll, type, and resize the page
throughout the reply. The browser closes when the reply ends.

## Edit Markdown or ask about a passage

Open a Markdown file and type directly in **Write**, the formatted editor. **Preview** shows the formatted result and **Compare** shows changes against the opened document. For raw Markdown, open **Document options** (···) and choose **Edit Markdown source** or **Source and preview**.

- **Ask a question.** Select text in the editor and choose **Conversation** from the selection menu. In Preview you can also right-click a paragraph; its menu adds **Edit paragraph**. Both choices put the passage in the ordinary conversation composer. Type a question such as “What does the author mean here?” and send it. The answer appears in chat.
- **Ask for an edit.** Select the passage the same way and send an instruction such as “Shorten this paragraph and keep the dates.” **Insert after** targets the position after the passage. An edit Kejtu can apply updates the open draft. Check the result with **Compare** or use **Undo**. If an edit conflicts with the current draft, open **Document options → Unapplied change** to read the proposal.
- **Discuss the whole draft.** Choose **Discuss document in chat** in the toolbar. If a passage is already targeted, choose **Document options → Use whole document**.
- **Save your work.** Use **Save a Markdown copy** or Ctrl+S (⌘S on Mac), then choose an unused filename. The original stays on disk. Cancelling the chooser keeps the draft open. Save before restarting Kejtu.

## Read a PDF and ask about it

In the PDF reader, hover over a paragraph on the rendered page and click to mark it. To include adjoining paragraphs on that page, Shift-click another paragraph or drag across them. The **Marked passage** card in the chat composer identifies the file, page and quoted text. Type your question and send it. Marking text leaves your question editable until you send it. Click the marked paragraph again or remove the card to clear it.

For a whole page, choose **Explain** or **Practise**. These prepare a source-linked request in chat for you to send. **Exact text** shows the extracted page text. An image-only scan may have no paragraphs Kejtu can mark. If a question needs another page, open that page and mark the relevant text there.

Marking a passage gives the conversation a reference. To save a highlight in the PDF itself, change its contents, fill a form, or combine pages, ask in chat. The operation requires a connected PDF tool that supports it and a writable destination. Scanned text may need OCR from that tool. Ask where the result was saved and reopen it to check.

## Word, code and text files

- **Word (.docx).** Open the file for a read-only preview. Select a passage and choose **Discuss in chat** to put it in the composer. To change the Word file, ask Kejtu to use an available document tool with write access. **Reload document** shows changes saved to disk.
- **Code and plain text.** Edit the file in its tab and save with the toolbar button or Ctrl+S (⌘S on Mac). Select lines and choose **Ask in chat**, or choose **Use whole file in chat** from the file’s ··· menu. Read-only files can still be discussed. If another program saves the file first, your draft stays open and **Reload from disk** lets you load the disk version.

## Projects, modules and conversations

**Projects** opens the project you used last. The list beside it holds your other active projects, **Without a project** for modules on their own, and **Finished** for projects whose end date has passed; choose **New project** there to create one. In a narrow window the list is the **Projects** chooser beside the tabs. The line under the project title shows its dates, the current or next break and its number of modules. Its **Overview** contains **Modules** and **Open tasks**. Expand a module to see its schedule, **Schedule work time**, **Add event**, or start a **Conversation**. **Project tasks** opens the task list filtered to the project and its modules. Click a task title to open that task. The project’s **Conversations** view lists linked chats. Choose **New conversation** there to start one for the project as a whole.

Use **Add module** to divide work that needs its own materials or schedule. Existing modules without a project are under **Without a project** in the Projects list and **No project** in the chat selector. Project dates and breaks are optional under **Schedule**. Creating a project or module record grants no file access.

Below the message field, the project selector lets you choose a whole project or one of its modules. A saved conversation changes at once. A new chat keeps its choice through the first message. Kejtu gives accessible memories from the linked module and then the project priority. Moving a conversation leaves older memories attached to their original context.

## Folders and permissions

When editing a module on Linux, **Browse folder…** selects an existing Resources folder and **Create folder…** makes one immediately. Both share the chosen folder with read/write access. If Files access was off, these actions turn it back on for saved folders too. A folder already in the dropdown keeps its saved access. **Save module** stores the link. Cancelling leaves any folder you already created on disk.

A new document’s save dialog starts in the assigned module folder when available. For a module without a folder, **Choose or create a module folder…** lets you assign one. **Save elsewhere…** starts in the system Documents folder when available, otherwise in your home folder. Choosing a destination for a copy grants no additional Files access.

Open **Settings → Privacy & access → Projects and calendar** to choose what Kejtu can do in conversation. New installations allow Kejtu to read and update the workspace. You can choose read-only access or turn it off. You can always open Projects and Calendar yourself. External calendar appointments and shared files have their own permissions. The included **Projects** and **Learning & study** packages provide guidance you can switch off in Shelf.

## Calendar and practice

The local Calendar holds commitments, project schedules and work or study sessions. Suggested slots become commitments when saved. Open **Calendar → Calendar settings** to set the break or travel buffer, choose which desktop calendars Kejtu may read, or change the time zone.

New installations follow the computer’s time zone, including when you travel. You can choose a fixed zone instead. Upgrades keep previously saved zones. Choose **Follow computer time zone** to switch an existing calendar to automatic. Events you already scheduled keep their own time zones.

To allow read-only access to desktop appointments, open **External calendars** in Calendar settings, enable access, save and find calendars, then choose the calendars Kejtu may read. The Calendar grid and scheduling conflict checks use Kejtu events. You can describe preferred work hours in chat.

To practise, open material beside chat and ask for a hint, a source-linked question or feedback on your attempt. In a PDF, **Practise** starts from the displayed page. Confidence ratings record how the practice felt to you.
