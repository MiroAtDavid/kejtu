# Start with one useful conversation

Kejtu is a personal AI workspace: conversations, inspectable memory, projects,
documents and tools you choose to enable. A model supplies its replies; no model
or paid account is bundled. This guide is available offline from **Settings → Help**, even
before a model is connected.

## 1. Connect a model

Open **Settings → Models** and pick a provider (Anthropic, DeepSeek, GreenPT EU,
Kimi, Local, OpenAI or OpenRouter), its model and the thinking level under
**New conversations**. A pick is saved and used at once; there is nothing else
to press. The row below the provider says how Kejtu is connected to it.
**Manage** opens it to replace or remove an API key. A provider that is not set
up yet opens that row by itself and comes into use once the key or sign-in is
there. With Local, the Ollama address
below the fields determines where the model runs. For DeepSeek, OpenRouter and Local,
**Advanced → Model name** takes a model the list does not offer; type its
exact name. Use the context and reply limits supported by the model. You can
read Help before connecting one.

### Use your ChatGPT subscription

OpenAI can be used in two ways, shown as two rows below the provider: your
**ChatGPT plan** or an **API key**, which is billed per use. Click a row to use
it for new conversations. Each keeps its own model, thinking level and context
window.

In Models, pick **OpenAI** as the provider and **ChatGPT plan** below it, choose
**Continue with ChatGPT** and approve the connection in your browser. No Codex installation or
API key is needed. Once the sign-in is verified the plan is used for new
conversations; pick one of its models. Existing conversations retain their
original provider. Kejtu continues to manage memory, skills and tools itself.

Picking a provider or a model reads that provider's model list without
generating an answer; Kejtu says so by the fields when the list cannot be read
or the model is not in it. Send a short new conversation to verify inference.
Once signed in, **Manage** in that row holds the account: **Usage** for
account/app limits, sign-out and additional accounts. When both ways are set up,
picking OpenAI starts with the plan. Requests never fall back to API billing.

Under **Advanced**, **Output tokens per model call (includes thinking)**
sets how much room Kejtu reserves each time it asks the model. ChatGPT can generate
more. When a call finishes, Kejtu checks the reported count before using the
response or running its tools. An overrun shows both counts. If the count is
missing, the chat explains that Kejtu could not verify it. Time and response-size
bounds still apply. Only the models supported by this Kejtu version can be
selected. ChatGPT conversations and ChatGPT memory are not imported.

## The welcome window

On a fresh installation the welcome window has five steps.

- **Welcome to Kejtu**. Choose **Let’s begin** or **Skip setup**.
- **Choose a model**: **Open Models** opens **Settings → Models**, where you choose
  a model and enter its key. The window shows whether a key is saved; it never
  asks for one, and Kejtu never asks for keys in a chat. **Later** moves on.
- **A folder for Kejtu?**: **Create folder** makes a Kejtu folder in your home
  folder, or in the place you choose, with read & write access. It is the same as
  **Set up working folder** in **Settings → Files**. Other folders stay private
  until you share them there. **Not now** moves on without any file access.
- **Tools for Kejtu?**: Browser, PDFs, Spreadsheets and Documents are ticked.
  **Turn on** sets up and switches on the ticked tools, the same as **Set up** on their cards in **Shelf →
  Installed**. The document tools work in your Kejtu folder, or in the folders you
  share in **Settings → Files**. Each tool keeps its own switch in the Shelf.
  **Not now** moves on without turning anything on.
- **Help is always close**. **Open Help** opens this guide. **Done** closes the window.

**Skip setup**, the close button or Escape ends the window on any step. It does not
come back after Done or Skip, even after restarting; everything it offers stays in
Settings and the Shelf. If you close Kejtu halfway, it opens again on the next start, with the
steps already done marked.

## A short guided introduction

On the welcome window’s last step, **Or let Kejtu show you around in a
conversation** opens a conversation and prepares a first message for you to review
and send. It appears once a model is ready. Kejtu asks what you want help with and
guides one useful task.

Choose **I’m ready** above that conversation when you are comfortable. The
introduction and its temporary instructions disappear, even after restarting. Your
conversation stays. Setup instructions are not saved as a notebook note, and the
introduction does not grant access to files or other tools. You can always return
to **Settings → Help**.

## 2. Try a small request

Start a conversation with **+** at the top left of the window (or **Ctrl+N**), and
send something like:

> Help me break this afternoon's work into three manageable steps.

A normal reply checks the conversation connection. It does not prove that search,
file access, reminders or document editing are configured. You can also ask:

> Read your Kejtu help guide and explain what I can do here. Start with the
> settings relevant to working with my documents.

Kejtu has a built-in help skill in tool-enabled conversations. It can read this
version's guide without web access or access to your folders. If the selected
model cannot use tools, read Help directly. Help's **Ask Kejtu** action prepares
a draft for you to send; it does not make a model request by itself.

## 3. Enable what your task needs

- For current information, check **Settings → Web** for search and page
  reading. For interactive browsing, enable **Browser** in the welcome window
  or under **Shelf → Installed → Connections**. The **topic-research** skill
  offers a procedure for source research and comparisons.
- For code, open **Settings → Help → Coding and Bash**. You can start with
  a pasted example before choosing whether to allow commands.
- For your documents: configure **Settings → Files**, select only the
  folders you want to share, and choose read or write access.
- Open **Projects** or **Calendar** directly from the sidebar. To change what
  Kejtu can do there in chat, open **Settings → Privacy & access**.
- For People, reminders or personal tasks: review **Settings → Privacy & access**. Local controls and model permissions are distinct.

The Linux packages and the source installer set up the programs for Files,
page reading, the browser and the document tools.
An enabled checkbox cannot install a missing browser, MCP worker or file server.
Open **Shelf → Installed → Connections** to see your connected tools.

## 4. Find your way around

**Home** is in the sidebar above **Conversations**. The sidebar also opens
Calendar, Projects, Research, Shelf and Tasks. In narrow windows, use the sidebar toggle.

Home is the page of today. One line runs through the day: what already happened
(conversations you were in, tasks you finished, what a search found) sits above
**Now**, what is still planned sits below it. When nothing more is planned, Home
offers one open task at a time under **Whenever you like**; **Another task** turns
to the next. The strip above shows this week: filled marks for what happened,
open circles for tasks due and diamonds for exams and deadlines. Choose an
earlier day of the week to read its page, and today to come back.

- In **Projects**, open a project to see its modules and open tasks, or switch to **Conversations** for its chats.
- In **Tasks**, open a saved task to read its description in Preview. **New task** opens in Write.
- In **Research**, choose a saved search for findings, criteria and reports. **New research** starts a chat draft.
- Open **Shelf** to browse optional packages. Choose **Installed** to manage your packages, skills and connections.

**Settings** is at the bottom of the sidebar, beside a gear icon. It opens a dialog
on Appearance. Choose another page from the list to change preferences or permissions. Choose **Close** to return to the
same conversation or project, with your scroll position and draft retained.
To work on a file, open **Projects**, choose a project, expand its module and
choose **Conversation**. Or select the module below the message field of an
existing chat. Open **Resources** in the chat sidebar and click a file to open
it on the right. You can edit Markdown there or mark a PDF paragraph and ask
about it in the same conversation.
**Settings → Help** can be reopened at any time. There is no setup wizard that silently
shares folders, imports personal data or enables scheduled work.

## Images and skills in a message

Choose **+ → Attach images** in the message box to pick PNG or JPEG files. You can
also paste or drag images where your desktop supports it.
Each image must be at most 1.4 MB and 4096 × 4096 pixels, with at most 32 per message.
The **combined** images and text must also fit this conversation's saved model
profile. The composer shows the approximate total image allowance for the current
text and rejects a batch that will not fit, keeping the existing draft. A smaller
model profile can allow much less than 1.4 MB in total. Use smaller images or
separate messages. Images are preserved exactly; Kejtu does not silently compress
them. The selected model must support image input.

Kejtu can show pictures in a finished reply. Try “Show the screenshot I sent
with the meeting notes.” An earlier attachment stays with its original
message. A picture from a tool, such as a screenshot of a document, is saved
with the reply when Kejtu includes it. A link to a file still needs access
to that file when you open it.

Click a thumbnail or a local screenshot link in a reply to open
**Images** beside chat. If Kejtu links three pictures in one answer, clicking
the second opens picture 2 of 3. Use the side arrows or press the left and
right keys while the picture has focus. Click the image counter in the tab bar
to show thumbnails. Links need Files access or Host Shell in this chat.

Use **Fit** for the whole picture or **100%** for its original size. On a
narrow pane, click the zoom percentage for original size. Zoom in and drag
to inspect details. Move over the picture and click **Enlarge image** in the
upper right. Escape returns to the same picture beside chat. Closing the tab
leaves the draft intact.

Type **/** or **/skill** to choose an enabled skill in the compact picker. Select a
name with the arrow keys and Enter or with a click. Selecting does not send the
message. The chosen skill appears under the message box; select it there and
choose **Automatic** to let Kejtu choose again.
