# Kejtu changelog

## 0.1.10

- **Tasks** can be shown as a **List**, a **Timeline** or a **Board**, and Kejtu remembers your choice. Timeline hangs each task on its due date with the time reserved in Calendar. Board gives each project or module a column.
- Kejtu can show pictures in a finished reply, such as a screenshot you sent earlier. To find a picture, mention the conversation, the date or words you sent with it.
- **GreenPT EU** is a new provider in **Settings → Models**, with GLM 5.3 Flash and GLM 5.3 through its EU-only endpoint. **GPT-6.1 Terra** can be chosen for OpenAI and the ChatGPT plan.
- Tables in replies, research findings and documents keep words whole. A table that is too wide scrolls sideways.
- With the **Development** skill, GPT-6.3 Astra, GPT-6.2 Astra and GPT-6.2 Sol use more of the saved context window before older steps are compacted.
- **Help → Coding and Bash** walks through building a small page beside chat, then fixing and testing a bug.
- The first start after the update moves your archive to format 46 and saves a backup of it first. Kejtu 0.1.9 and older cannot open the updated archive.

## 0.1.9

- **Browser** beside chat shows the page itself: scroll, select and copy, find with Ctrl+F and zoom. One toolbar row holds Back, Forward, Reload and an address field that names the site. Words typed there are searched with DuckDuckGo. A switch button reopens the page in Chromium.
- **Quote** adds selected text from a page to your draft. With nothing selected, click a part of the page instead: a paragraph or table arrives as a quote, a figure as a picture. The globe beside a link in a reply opens it beside chat, and **Add link** puts the open page's address in your draft.
- In **Settings → Models** a pick is the whole change: provider, model and thinking level are saved and used for new conversations at once. A provider that is not set up yet shows its sign-in or key field right below.
- While Kejtu works, click the status to see each step as it happens. Click the thin context line under a finished reply to see how long it took and what it did.
- A link to a log, plain text or source file in a reply opens beside chat with line numbers and **Find**, without a project.
- **Attach images** below the message box picks PNG or JPEG files. A bitmap picture on the clipboard can be pasted into a message.
- Kimi K3 models accept images, and **Context details** shows how much of a Kimi request was read from cache.
- When a model prints tool instructions as text, Kejtu says so and does not run them. **Settings → Help** was checked against the app and corrected.

## 0.1.8

- Links in a reply open inside Kejtu. An HTML or Markdown file opens beside chat, without a project. Pictures open together in **Images**, with zoom and thumbnails. Other files open in a local preview.
- **Browser** beside chat: click the globe below the message box to visit a page in a temporary session, or click a local app's address in a reply. **Show Kejtu** adds a screenshot of the visible page to your draft.
- Kejtu can notice a repeated choice and keep it as a preference. Under **Settings → Privacy & access → Preference recall** you choose the **Always preferences** that every chat with memory receives.
- **Help → Coding and Bash** explains how to review, change and test code with Kejtu. Long coding tasks on OpenAI and ChatGPT plan models compact their context and keep working. An interrupted model request is retried without running tools again.
- **GPT-6.3 Astra** can be chosen for OpenAI and the ChatGPT plan.
- Copying chat text uses the Linux desktop clipboard. Dark Ink replies are softer, and labels are brighter in Ink and Default.

## 0.1.7

- Notices appear as a quiet line by the message field instead of coloured bands across the window. Sending pauses only when Kejtu cannot tell whether a message went out. A refused message keeps your draft and shows the reason. Without a model set up, Kejtu says so at once.
- **Settings → Appearance** adds the Ash, Stone and Ink palettes, shown as tiles, and a conversation text size in four steps (Ctrl with +, − or 0). The Default palette uses Ink's colours in dark.
- A chosen skill shows as a bubble with its icon beside the project. Choose **Automatic** to remove it.
- A local Ollama model can be used at its saved context window once Kejtu has seen the local runtime itself refuse input that is too long. Kejtu checks this again after each start.
- Kejtu acts on due reminders only when the app cues them.

## 0.1.6

- The message field stays visible at the bottom of the conversation when you scroll up. Adding a line with Shift+Enter keeps your reading position steady. The project and skill controls sit below the field.
- Conversations, Home, Tasks, Projects, Research, Shelf and Calendar stay centered when you open or close the sidebar.
- First-run setup can enable PDFs alongside the other included tools. The Linux packages also update GridCraft, PdfCraft and WordCraft.

## 0.1.5

This release covers changes since the November 22 public preview.

### Research and web reading

- Scheduled searches can run in the background while Kejtu is open, even while you chat. Your reply gets priority if both need the local model. Searches use the model selected for new chats unless you choose one under **Research → Research model**.
- When you compare sources in chat, the page reader can open up to three independent links in parallel. Each page keeps its own source reference.

### Around the workspace

- Home’s daybook puts today’s conversations, completed tasks and research findings above **Now**, with upcoming plans below.
- You can open an interactive HTML preview or read a Git patch beside your project chat. During a reply, recent tool actions stay on the chat status line long enough to read.
- The sidebar stays steady when lists refresh, and the reading margins adjust smoothly as you resize the window.
- **Models**, **Web** and **Privacy & access** open directly from the Settings sidebar. The gear in Calendar opens time zone and external calendar settings in place. **Settings → About** shows the running version, homepage, source and credits.

### Shelf and Linux packages

- Shelf opens with 11 offline listings. With Web access enabled, clicking **Shelf → Browse → Refresh** downloads the signed catalogue. Search and paging use your saved list. You choose which packages to install or update.
- Fedora now has an x86-64 RPM alongside the Debian and Arch packages. All three include desktop software catalogue metadata. The bundled browser runtime works on Ubuntu 24.04.
- Linux upgrades back up and verify an older supported archive on first reopen. Chats, notes and permissions carry forward.

[Downloads and install commands](https://github.com/MiroAtDavid/kejtu/releases/tag/v0.1.5-preview.1) · [Installation and upgrades](docs/install.md) · [Report a bug](https://github.com/MiroAtDavid/kejtu/issues) · [Report a security issue privately](SECURITY.md)
