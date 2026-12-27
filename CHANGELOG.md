# Kejtu changelog

## 0.1.11

### Make and edit pictures

> Recreate Kejtu in a picture, but give him some swag.

Ask for a picture in chat and it appears below the reply. Your usual chat model writes the instructions and a separate image model makes the picture. Click the picture to enlarge it, save it or open **Gallery**.

[![Kejtu reading a book, wearing a navy cap and a gold chain](docs/images/kejtu-picture-in-chat.png)](docs/images/kejtu-picture-in-chat.png)

With the picture open, choose **+ → Discuss this image** to ask about it or **+ → Edit this image** to make a copy with your changes. The original stays in **Gallery**.

If your chat model can see images, you can also ask about pictures you made earlier in the same chat. Open **+ → Gallery** to browse by day, search your pictures or make one directly.

Image generation is off until you set it up. Choose OpenRouter, OpenAI or Google Gemini under **Settings → Models → Image generation**. You need an API key for the provider you choose. Your provider may charge for each picture. The ChatGPT plan does not cover them.

By default, new pictures start automatically once you enable image generation. Choose **Review chat requests before sending** to check the instructions first. Edits you ask for in chat always wait until you click **Generate**.

### Bash in a chat

> Run the tests in ~/projects/reading-list and fix what fails.

Press **>_** under Send and choose **Allow host commands**. In that chat Kejtu can now run Bash commands, read and edit source files and check its own work. Press **>_** again to end it.

- It is off in every chat until you turn it on, and restarting Kejtu ends it. Commands run as you, with your files and network, so use it for work you trust.
- The **Development** skill now uses it. **Help → Coding and Bash** has the details.
- The two sandboxed terminals stay on the Shelf, switched off. If you already use one, it keeps working.

### OpenRouter

Pick **OpenRouter** in **Settings → Models**, enter your API key and choose from its text models that can use tools. It starts with a free model. Kejtu tells OpenRouter which app is sending the request, so Kejtu can appear in its public app rankings.

### Google Workspace

Open **Shelf → Browse → Google Workspace** to let Kejtu read Calendar, Gmail, Drive, Docs, Sheets, Slides, Chat, Tasks and Contacts. Each service starts off and you connect only the ones you want. Kejtu cannot change anything in them.

You need a Google desktop client of your own, which you create once with your Google account. **Help → Web, files, connections and skills** shows the steps.

### 28 more services on the Shelf

- **With your account:** Fastmail, Superhuman Mail, Cal.com, TickTick, Airtable, Atlassian, monday.com, ClickUp, Typeform, Otter.ai, Fireflies.ai, Raindrop.io, Readwise, Consensus, Scite, Lucid, Descript, Mapbox, Travel Code, Stripe and Vercel. Each entry says what the service requires.
- **Without an account:** search flights, hotels, tours, car hire and products with Kiwi.com, Ryanair, Wego, trivago, Viator, CarJet and Shop.

### Smaller changes

- **Settings → Models** lists each provider once, from A to Z. OpenAI shows your ChatGPT plan and your API key as two rows, and each keeps its own model and thinking level.
- Research keeps running when you change your tasks in the meantime.
- A Shelf connection now always closes when its permission ends just as a reply or research finishes.
- **Attach images** is now under **+** in the message box.

### Before you update

The first time you open Kejtu after updating the Linux app, it backs up your archive, then upgrades it to format 47. **Kejtu 0.1.10 and earlier cannot open the upgraded archive.** [Keep the backup in case you need to go back.](docs/install.md#updates-and-backups)

## 0.1.10

### Three ways to see your tasks

Switch between **List**, **Timeline** and **Board** in **Tasks**. Kejtu remembers your choice on this computer.

**Timeline** brings deadlines and work sessions together. The bars under each date show the time booked in **Calendar** for the tasks in view.

In the exhibition below, the frames and hooks need to be ordered by Monday 28 December. The dot on Sunday shows when you’ve set aside time to place the order.

[![Exhibition timeline showing the work leading up to opening night, from 26 December to 6 January](docs/images/kejtu-tasks-timeline.png)](docs/images/kejtu-tasks-timeline.png)

**Board** gives each project a column. Choose one project and each module gets its own column. Here the same 42 tasks are grouped under **Opening night**, **Planning** and **Catalogue**.

[![Exhibition board with 23 tasks for Opening night, 3 for Planning and 16 for Catalogue](docs/images/kejtu-tasks-board.png)](docs/images/kejtu-tasks-board.png)

### Pictures in replies

> Show me the screenshot I sent with the gallery measurements.

Mention the chat, the date or a few words you sent with a picture. Kejtu searches the text around the attachment. With access to the original message, it can show the picture in a reply without sending it back to the model.

Click the picture to zoom in or browse the other images beside chat.

### More model choices

- **GreenPT EU** is now in **Settings → Models**. It connects to **GLM 5.3 Flash** and **GLM 5.3** through GreenPT’s EU-only endpoint. Kejtu shows which models your key can use.
- **GPT-6.1 Terra** is available through the OpenAI API and the ChatGPT plan.

### Coding with Kejtu

What can you read on a 20-minute train ride? The new walkthrough in **Help → Coding and Bash** shows you how to build a page that filters your reading list by the time you have. Try it beside chat, write a test that catches a missing article, then fix the filter.

With the **Development** skill, GPT-6.3 Astra, GPT-6.2 Astra and GPT-6.2 Sol can keep more steps in context before compacting earlier work. Kejtu takes your saved context window and the growth of recent requests into account, leaving room for the reply.

### Smaller changes

- Tables in replies, research findings and documents keep words whole. If a table is wider than the page, you can scroll it sideways.
- In **Tool calls**, **Projects** replaces **University**, even in older conversations.
- Tasks linked directly to a project now appear under **No module** instead of **Whole project**.
- The provider list in **Advanced jobs** now shows the correct names for OpenAI, Anthropic and the ChatGPT plan.

### Before you update

The first time you open Kejtu after updating the Linux app, it backs up your archive, then upgrades it to format 46. **Kejtu 0.1.9 and earlier cannot open the upgraded archive.** [Keep the backup in case you need to go back.](docs/install.md#updates-and-backups)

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
