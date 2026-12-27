# Web, files, connections and skills

## Search and page reading

New desktop installations start with **Web access on** and **Tavily** selected.
Tavily supports free, rate-limited search without a key; add an account key for
your account's quota. Open **Settings → Web** to change the
provider or turn access off. Supported connections include SearXNG, Brave and Tavily. Providers
have their own endpoint/key requirements; enter credentials in the panel.
In chat, Kejtu can read up to three independent links at once using the installed page reader.
Each page keeps its own source. A link discovered on a page can be followed next. A configured search
provider does not guarantee every page is readable: login, blocking, scripts,
timeouts and unsupported content can prevent a complete read.

Search snippets are leads, not the full page. Kejtu can read sources and retain
results with source identities for the current work. It should say when coverage
is partial and distinguish verified page contents from an inference.

## Browse beside chat

For a standalone page, click the HTML file link in the reply. It runs offline
beside chat, including local JavaScript. You can leave Bash off.

For an app that needs a running server, click its address in the reply.
On Linux, HTTP links to localhost or 127.0.0.1 on ports 1024–65535 except
1431 open in **Browser**. Switching between a file link and a local app link
reuses the page tab. Opening a file from Resources, editing its source or
typing an address keeps that tab separate.

Ask Kejtu to include a link in its reply. Click the **globe beside the link**
to open the page alongside your chat. This also works for saved web sources.
**Inspect saved source** still shows the saved copy without visiting the site.
Clicking the public link text opens your default browser. **Shift-click**
opens the page beside chat. To enter an address yourself, click the globe
below the message box.
Public pages require Web access. Use Back, Forward or Reload in the toolbar.
While a page is open the address field shows the site's name. Click it to see
or edit the whole address, and press Enter to go. Words typed there are looked
up with DuckDuckGo, which receives them.
A local app can load resources only from its own address and port. Switching
between local and public pages starts a fresh session.

On Linux, the live view displays the page directly in an isolated WebKit view.
Click inside it to scroll, select text and copy with Ctrl+C. A right-click
offers to copy the selection or a link. Ctrl+F finds text, Ctrl++ and Ctrl+−
zoom, and Ctrl+0 resets the zoom. The size is kept for the pages you open
later. Escape leaves Find or returns to the address bar. **Quote** adds
selected text to the draft, without sending it. With nothing selected, Quote
lets you click a part of the page instead: the part under the pointer is
outlined, and one click adds it. A paragraph or table arrives as a quote, a
figure as a picture. While you point, the click does not reach the page;
Escape or Quote again stops. A site's own search box works,
and a link meant for a new tab opens in the same tab. The live view limits
background requests on public websites. If a site needs them, click the
**switch button** beside Find to reopen it in isolated **Chromium**. The
button stays lit and named while Chromium is in use; click it again to
return. Switching either way starts a new session and loses the current page
state.

The link button inside the address field, **Add link**, puts the loaded
page's full address in your draft. Check the
address for private details, including any query or fragment, before sending.
If you edited the address, press Enter to visit it or Escape to restore it.
When you send an address on its own line, the globe beside it lets you
reopen it from your message.
**Show Kejtu** adds a screenshot of the visible page to the draft. Check it
for private details before sending. You can scroll, take another screenshot
and compare them in **Images**. Browsing alone gives the model no view of
this tab. Sites still receive your requests.

The browser uses a temporary session separate from your usual browser. Closing
the tab or leaving the chat ends it. Downloads, pop-ups, form submissions that
use POST, such as signing in or sending a message, and live connections such
as WebSockets are unavailable. When a page asks for a form, link or file this
tab does not handle, a line above the page says so and offers to open it in
your default browser. When a page cannot be shown at all, Kejtu says why in
its place, with **Try again** and the same offer. If a session reaches its
time or traffic limit, enter the address again.

## Interactive browsing and other MCP connections

The standard setup installs and enables a temporary browser connection.
**Shelf → Installed → Connections** manages it and other MCP servers. MCP is a way
to expose another application's tools to Kejtu. Configure/install the server,
inspect its actual tools, select allowed tools and grant the required network and
folder access. Enabled web access is additionally required for connections marked
as needing the web. Importing a connection is not a successful connection check.

A browser connection lets Kejtu interact with pages in its own session. It
cannot see or control your Browser tab. No login, email sending,
account access or arbitrary desktop control is supplied merely by installing
Kejtu. External effects depend on the actual connection and your permissions.

## Shared folders

In **Files**, choose a new Kejtu working folder, an existing working folder or
no working folder. Add other shared folders with **Read only** or **Read & write**
access. **Save changes** applies the choices; opening the panel shares nothing.
Use **Change…** to change an assigned working folder. The shared file access
switch turns access off immediately, even during a reply. Turning it back on
uses **Save changes** here. The module editor’s Browse/Create folder actions can
also turn it on while sharing the chosen folder for reading and writing.
Folder edits are kept when switching access off.
The working folder is writable. Subfolders inherit access unless a more specific
share overrides it. Expand **Tools using these folders** to choose which local
connections may use them. Separate read-only connection grants remain available
when shared access is off; manage those in Connections → Advanced.

The installed Files server supports listing, searching, reading, creating,
editing and moving files/directories. It does not expose delete/trash. Removing
a share stops access after Save; it does not delete the files. A project folder
assignment does not grant access by itself. Missing drives and revoked access
must produce an explicit unavailable result.

On Linux, share Home read-only and choose Documents or another separate folder
for writing. Writable access cannot include application code, Python packages,
or desktop/shell startup locations such as `.local`, `.config` and `.ssh`.
This also applies when Kejtu is installed outside Home. A writable folder that
could replace any symlinked import/startup component, or could create a directory
named by an existing Python `.pth` path entry, is refused. An unsafe saved choice
stops the connection; it does not silently change your permissions. Python startup
files that cannot be inspected or decoded also stop the connection. `.pth` reads
are limited to one MiB per file and eight MiB in total; oversized files are refused,
not partially interpreted. Executable `.pth` hooks are refused, even when a
hook's condition is currently false. The supported runtime's setuptools 80.9.0
packaging hook is permitted only when its exact contents, shim code, package
metadata and import location match the verified release. A matching filename or
version alone is not enough. Other executable hooks, including benign custom
hooks, remain unsupported. Kejtu never evaluates, deletes or rewrites a hook to
make a connection work.

Before a local tool starts, Kejtu checks writable folders and its private cache.
Hard links are allowed only when all their file names stay within the writable
view; cache links must stay within that connection’s cache. Links to other files
need independent copies or read-only access. Read-only/private subfolders are
excluded; deeper explicit writable grants are checked directly without listing
read-only siblings. Directory entries are checked incrementally, with a limit of
1,000,000 distinct writable names and a cooperative five-second budget including
Python startup inspection. An individual filesystem operation can take longer.
Launch checks run off the request event loop. Cancelling during preflight prevents
worker launch, but a blocked filesystem call may continue until it returns. If a check cannot
finish, choose a smaller accessible folder or read-only access. Kejtu does not
delete or automatically rebuild files or caches to make a connection work.

## Skills

New desktop installations include **topic-research**, enabled and ready to use.
It guides web research, comparisons and checking claims against sources. Kejtu
can choose it for a relevant request, or you can select it in the message box.
Inspect or disable it in **Shelf → Installed → Skills**; reopening preserves your choice.
It uses existing permissions and does not schedule work or save notes by itself.

A skill is a reusable procedure plus reference files. It adds instructions,
not permissions or a new executable tool. **Shelf → Installed → Skills → Add skill**
imports a local SKILL.md folder, pasted instructions or a public GitHub folder.
For GitHub, you can paste a repository link if it contains one skill. When it
contains several, open the skill folder on GitHub and paste that folder's URL.
Use **Import skill** to add it. Folder imports include supporting files and nested
folders; pasted text includes only SKILL.md. The name declared inside SKILL.md
identifies the skill even when the source folder has a different name.
Imported and updated skills start disabled; review them and enable deliberately.
Kejtu can discover enabled skills. To select one yourself, type **/** or **/skill**
in the message box, then type part of its name. Use the arrow keys and Enter,
or click a single-line entry. The selection appears below the message box;
click its name and choose **Automatic** to clear it. Escape closes the picker without sending.

The built-in **kejtu-app-help** skill reads this guide without installing anything.
Kejtu also includes three skill packages. **Projects** helps organize work and find linked
files and conversations. **Learning & study** helps with tutoring, study
planning and course research. **Development** guides code review, changes and
testing. See **Help → Coding and Bash** for how to turn on Host commands for it.
The packages update with Kejtu. In Shelf you can disable a package or individual
skills and keep your projects, conversations and files. Tool permissions still apply.
Installed scripts are preserved as files; the skill library does not execute them.
Complete main instructions must fit the current context or refuse explicitly.

## Shelf

**Shelf** in the main sidebar opens **Browse**, the catalogue of optional packages.
The starter listings are available offline. With Web access enabled, choose
**Refresh** in Browse to download the signed list from Kejtu's public catalogue.
Opening Shelf, searching and paging all use the list on your computer. Each click
sends the same request to GitHub. It carries no account, search, installation
or usage data. GitHub sees your connection's IP address. If the download fails,
the saved list stays available. Choose an individual package to see its source and parts.

Choose **Installed** to see your packages alongside standalone skills and MCP
connections, including ones switched off. Each package appears once.
Use **Find** to search by name or description. Searching for a package part also
finds its package. Open a package to see its parts or choose the **Skills** or
**Connections** filter to go straight to an individual item. A local import appears
on your own Shelf.
Names on the Shelf read as words: a skill called `lab-writing` shows as
**Lab writing**, and a package's own connection shows the package's title. Each
item's page lists its exact **Name**, which the **/** picker also uses.
On the **Skills** and **Connections** filters the button at the top reads
**Add skill** or **Add connection**.
**Install from** also accepts a local package folder.
Choose the whole plugin folder, not its hidden metadata folder. Kejtu reads
Agent Plugins, Claude and Codex plugins, unpacked MCPB bundles and single skill
folders. **Preview package** shows its skills, connections and unsupported parts.

You can find these optional packages by name in **Browse**.

- **Google Workspace** adds nine read-only services. Each starts off. See Google Workspace setup below.
- **Context7** looks up current documentation for programming libraries. Public lookups use Context7’s online service and work without signing in.
- **Anti-AI Writing** helps you review or rewrite formulaic passages in English and Spanish.
- **Obsidian Markdown** helps you write notes with wikilinks, properties and callouts. To save a note into your vault, grant write access to its folder.
- **JSON Canvas** helps you create a `.canvas` diagram of connected notes or ideas. Open the file in Obsidian or another JSON Canvas viewer.

Browse also lists online services:

- **With your own account:** mail and calendars (Fastmail, Superhuman Mail, Cal.com), work (Airtable, Atlassian, monday.com, ClickUp, TickTick, Typeform, Otter.ai, Fireflies.ai), research (Readwise, Consensus, Scite, Raindrop.io), design (Lucid, Descript), travel (Mapbox, Travel Code), Stripe and Vercel. Each entry says what the service requires. Some workspaces need an admin to approve Kejtu first.
- **Without an account:** search flights, hotels, tours, car hire and products with Kiwi.com, Wego, Ryanair, trivago, Viator, CarJet and Shop. Each starts with its search tool. Open its connection to allow other tools.

**Install & enable** sets up the included skills and tools. Account sign-in, when
needed, stays in Shelf. Open an installed package to see its individual skills
and connections. **Advanced** starts expanded and lets you collapse or reopen that list.
Product-specific app registrations, agents and hooks are not imported. Skills
keep their original instructions and files; instructions for tools Kejtu does not
have cannot grant that access. A package cannot replace an existing connection
with saved credentials. The preview warns about existing package, skill or
connection names, and connections using the same remote service host.
A name conflict requires removal first; switching it off does not free the name.
A shared host only suggests similar tools. Review the existing connection before
enabling the new one, and disable or remove it if you are replacing it. New parts
start off; the warning does not decide that the integrations are interchangeable.
Open the existing item to make that choice; no login or ownership transfers.
Use the installed package's **Look for an update** action when you intend an update.
Updating or removing a package uses its recorded parts
and preserves connections independently replaced by the user.

### Google Workspace setup

1. Choose **Shelf → Browse → Google Workspace → Install**. Under **Choose services**, select **Set up** beside the first service you want.
2. Choose **Open Google setup**. Sign in with your Google account and create or select a personal Google Cloud project. Name the Desktop app, keep **Use this client for an AI-powered agent** checked, review the terms and continue. A managed account may require help from its administrator.
3. Choose **Load desktop JSON** for the downloaded client file or enter its client ID and secret here. Keep the file private and out of shared folders and chat. Use **Connect and enable** and approve that service in Google's browser window.
4. For another service, use **Set up** and approve its access. Kejtu reuses your desktop client while a Google service remains connected. To change clients, disconnect every Google service first.

In **Shelf → Installed → Google Workspace**, use **Tools** to limit reads, the switch to pause them or **Manage → Disconnect account** to forget a login. You can also revoke access in your Google account. Turning off Web access prevents tool use. The connection is for chat and permitted background work. It does not import events into Kejtu’s calendar.

Gmail reads messages and threads. Drive can read file contents, including Google documents, spreadsheets and presentations even when their separate tools are off. Docs, Sheets and Slides can also read items by ID. Chat reads conversations and messages, Tasks reads lists and tasks, and Contacts searches personal contacts. Google grants Calendar event access across calendars. Kejtu only lists the primary calendar, up to seven days per request.

Results may reach your selected model and stay in the local conversation archive. Kejtu checks for suspicious instructions and credentials locally. This can miss attacks or block legitimate content. Some Google results may be omitted or blocked when additional approval is required. An empty search may be incomplete.

### Restoring packages

After restoring a backup, connections stay off. **Shelf** lists programs to
reinstall and connections needing a fresh sign-in or keys. Account passwords,
keys and login tokens are not recovered from the backup. Open **Connections** to
sign in or enter keys yourself, then enable the tools you want.

## Connections

**Shelf → Installed → Connections** shows each connection as a card with its
state. Open one to switch it on or off. Spreadsheets, PDFs and Documents are
the included GridCraft, PdfCraft and WordCraft tools. When Browser, Spreadsheets, PDFs or
Documents is missing, its card says **Not set up**; **Set up** checks that tool
and enables its full tool selection. It keeps existing disabled or limited choices. On Linux the setup
uses the folders already shared in Files, with their saved read/write access;
if no folder is shared, choose **Choose folders in Files**, then use
**Set up working folder** there or choose another folder. It does not download a
missing runtime or share any additional folder automatically.

Select a connection and choose **Use all available tools** to enable its complete
checked toolset. **Advanced** contains individual tool choices, repeat-call
controls and technical configuration. Switching a connection off and on keeps
its saved selection. Connection checks discover capabilities; they do not prove
that a particular document operation has succeeded.

### Terminal Use and Quick Terminal on Linux

For Bash in a chat, use **Host commands** (**Help → Coding and Bash**). It runs
directly as your desktop user. These two Shelf connections run in a sandbox
instead. Ending one kind of access leaves the others unchanged.

Open **Shelf → Installed → Connections**, open the terminal you want and turn it
on. Both are included and start off. On an existing installation, a missing
terminal shows as **Not set up**; **Set up** on its card restores the entry
after updating Kejtu.

**Quick Terminal** runs one Bash command per call and reports its output and exit
code. It uses Kejtu’s included Python. **Terminal Use** also supports interactive
terminal sessions and reading long command output in pages. It uses the system
Node.js at `/usr/bin/node`. If Kejtu reports an older version, update the system
Node.js package to **22.12 or newer**, then turn on Terminal Use again. Quick
Terminal works while you keep your current Node.js version.

Each terminal starts in its own sandbox with network access off. To work on your
files, open **Settings → Files**, choose the terminal, and save
your folder choices. If you shared a working folder with it, commands start there.

Terminal Use follows the read and write choices in Files. Removing its access there
also removes its access to your shared folders. Its Shelf page shows the folders
it can use. If an earlier Terminal Use setting limits writing, Files lists the
affected location under **Terminal Use read-only limits**. Choose **Use Files
access** beside it when you want your Files setting to apply.
