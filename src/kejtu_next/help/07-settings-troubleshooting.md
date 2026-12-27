# Settings and troubleshooting

## Where to look

Open **Settings** from the gear at the bottom of the sidebar. Its **Close** button
returns to your workspace; Escape also closes it when no save or recovery is pending.

| Settings page | What you can do there |
| --- | --- |
| Appearance | Choose a theme, spacing, conversation text size, palette, profile pictures and activity animation. |
| Models | Connect a model and adjust its settings. Under **Advanced → Limits per message**, set the time and number of operations available for one message across conversations. |
| Web | Choose a search provider and manage web access and search keys. |
| Background work | Manage notebook tidy, reflection, interests and scheduled jobs. |
| This conversation | Read notes, load earlier turns and inspect a turn. Appears when a conversation is open. |
| Privacy & access | Set conversational access to projects, calendar, people, reminders, tasks and memory. |
| Files | Choose a working folder and grant read or write access to shared folders. |
| Help | Read the guide and find diagnostics for this installation. |
| About | Check the running version, homepage, source and credits. |

Open **Shelf → Installed** to manage skills and connections. For the time zone and optional external calendars, open **Calendar → Calendar settings**.

**Research** and **Tasks** are in the main sidebar. Open them directly to review
research findings or manage personal commitments.

Some panels appear only with a selected conversation or an available runtime.
Settings may refuse navigation while a save or recovery is pending, so a draft
or uncertain operation cannot disappear behind another panel.

During a reply, the status follows Kejtu’s current action. You might see
**Thinking**, **Writing** or **Reading terminal output**.
After ten seconds on the same action, its elapsed time appears beside **Stop**.
The clock starts again when the next action begins.

During long coding tasks, **Compacting context** means the model is making
room to keep working. If the provider reports only the result, you may just
see **Context compacted**. Your original messages stay in the conversation.

Quick tool calls stay on the same status line for about three seconds so you
can read them before **Thinking** returns. Click the status to see the work
as it happens. Open a group, then click any operation for details.

Click the thin context line under a finished reply to see how long it took
and any available activity. Click again to fold it away. **Tool activity**
in the message menu opens the same list, including on interrupted replies.
Host commands appear only during their original session. If you were already
reading the list when the reply finished, it stays in place until you
close it. **Context details** in the menu shows the separate record of
model requests and context use.

For **OpenRouter**, create an API key at [OpenRouter](https://openrouter.ai/keys).
Choose **Settings → Models → OpenRouter** and enter the key in the API key
field. Saving a key uses the desktop keyring. A backend started with
`OPENROUTER_API_KEY` can also use it for that session. Never send a key in chat.

Search the list of text models with tools or enter a named model slug under
**Advanced → Model name**. The initial model is
`nvidia/nemotron-3.5-lightning:free`. Free models can be rate limited.
A failed request does not automatically switch to another model. Other models
can spend credits. OpenRouter and its upstream provider receive the context
sent with each request, including any selected history, notes and tool results.

Chat and picture requests to OpenRouter identify the app as Kejtu with its
website, `https://kejtu.com`. OpenRouter can show aggregate app usage in
its public rankings. A key check only reads your model list.

Kejtu sends OpenRouter a separate session ID for each chat. OpenRouter uses
it to group requests in its logs and can route follow-ups to the same provider
to reuse cached input. The ID stays the same when you reopen the chat with
the same API key. Changing the key gives the chat a different ID.

Keep **Thinking** on **Model default** unless the model supports a specific
effort. Check the context and output limits for the chosen model. The output
limit includes reasoning. Start a new conversation to try your selection.
Existing conversations keep their original profile.

For **GreenPT EU**, choose **glm-5.3-flash** or **glm-5.3** in **Settings →
Models**. A GreenPT API credits key works with both models. A Pro Max plan
key covers Flash only. Kejtu checks the key’s model list without generating
a reply. Start a new conversation after switching. Existing chats keep
their saved profiles.

Both options use text and permitted tools. GreenPT receives the context
included in each request, which can include earlier messages, notes and
tool results. Key checks and chat use GreenPT’s EU-only endpoint at
`https://api.eu.greenpt.ai/v1`.

For **Kimi**, the model capacity in Settings shows the provider’s advertised
window. Your saved context window controls how much Kejtu can use. K3 models
accept PNG and JPEG images. K2 models are labelled **Legacy** and may be
unavailable to new accounts.

Each tool round can send earlier material again. In **Context details**, Kimi
can report how many input tokens it read from cache, wrote to cache and left
uncached. Those parts add up to the request’s input. A cache hit can still cost
money. Kejtu uses Kimi’s default five-minute cache, which refreshes on reuse.
Kejtu sends Kimi a stable key derived from the conversation ID to help it
reuse cached input when you reopen a chat. The ID itself stays on your device.
The key cannot extend the cache lifetime or guarantee a hit.
The total below the requests counts each round, including repeated input. If
some calls omitted cache reads, the displayed percentage is a lower bound.

During normal streaming you see **Thinking**. If the first update takes ten
seconds, you see **Waiting for Kimi**. After a ten-second pause in the stream,
Kejtu shows how long ago the last update arrived. The extra text disappears
when updates resume. This sends no extra requests and reveals no reasoning text.

In **Appearance → Conversation**, **Show your thumbnail** and **Show Kejtu’s
thumbnail** control the pictures beside chat messages independently. Hiding your
thumbnail keeps the saved picture available to show again. **Animate Kejtu**
switches all of Kejtu’s animations on or off: Kejtu gathers its thoughts while
preparing, then thinks, searches, reads or writes along with the reply, works at
a laptop while using tools and blinks once when an answer is finished. A long
reply can finish with a hop. The same switch controls the daily hello, dozing
while away and spinning on a double click. A single click does not animate Kejtu.
When animation or Kejtu’s thumbnail is off, three dots
indicate ongoing work. These local choices apply immediately and
are remembered across restarts. The computer’s reduced-motion preference stops
the animation. Turning off a picture or animation does not stop a reply.

## Make and edit pictures

Leave your usual chat model selected. Open **Settings → Models → Image
generation** and choose an image provider and model. OpenRouter and OpenAI
use their saved API keys. For Google Gemini, enter a Gemini API key here.
Pictures through OpenAI use its API key; the ChatGPT plan does not cover them. For Nano Banana 2.1 on
OpenRouter, use `google/gemini-nano-banana-2.1`.

Image generation is **Off** until you click **Save picture settings**. **Start
new pictures automatically** is already selected the first time. Choose
**+ → Create image** in the message box, describe what you want and send. You
can also ask in a chat with tools. Your usual chat model uses the conversation
to prepare the instructions, and the picture appears below the reply. Each new
picture can incur charges without asking again. Choose **Review chat requests
before sending** to check the instructions first: open the draft beside chat
and click **Generate**. Edits asked for in chat always wait for that click.

While image generation is on and connected, you can ask questions in the
same chat, such as “Was the first bike red?” Kejtu gives the chat model
dates, short prompt excerpts and version links for recent pictures when space
allows. The model can list older versions and request a preview of a specific
picture. A vision model receives a copy up to 512 pixels on its longest side.
Image input may cost money. A prompt alone cannot confirm how a picture
turned out. Use the original to check fine details.

This lookup covers pictures generated in that chat. Pictures made directly
in Gallery and those in other conversations stay outside it. Switch image
generation **Off** to disable this lookup.

Click a finished picture to enlarge it in chat. The icons on it save it, open
Gallery and close it. Looking at a picture does not share it. With the picture
large, choose **+ → Discuss this image** and ask a question. While the preview
is attached, each message sends a smaller copy to the chat model, which may
charge for image input. Clear it with **×** or change conversations to stop
attaching it automatically. Use a chat model that can see images. Supported choices include
DeepSeek Flash and, on OpenRouter, `mistralai/mistral-5-flash` and
`google/gemini-4-carbon`.

Choose **+ → Edit this image** with the picture large, or while discussing it,
to make a new version. The selected original is used even if you have since
created a different picture. **+ → Gallery** opens the collection beside chat.
You can also make pictures there directly, without asking the chat model to
write instructions.

The image provider receives the picture instructions and, for an edit, the
selected original. Check the instructions for private details from your chat.
Kejtu saves the original and the instructions locally in Gallery. Gallery
entries do not enter ordinary memory search. Your chat messages still follow
your usual history settings.

In Gallery, click a picture to see it large and click it again to go back.
**•••** below it holds **Edit a copy**, which keeps the original, and **View
full size**. Search Gallery by instructions, date or model. Keep Kejtu open until the
picture finishes. Stopping a request locally may still incur a charge.
Kejtu never retries it automatically. Check the provider's activity before
sending a new request.

## Following interests

**Background work → Interests** starts off. Turning it on permits occasional
public-information checks based on accessible “about you” notes with verifiable
supporting words from you. A question by itself is not an established interest.
The list shows the supporting quote, last check and next eligible check.
**Not now** keeps that topic quiet for a week; **Stop following** stops it.
You can also use those words directly after an aside. Stopped topics are remembered
after their supporting note is deleted, so deleting a note does not start following
that topic again. Saved answers retain their attribution records.

Checks run only while Kejtu is open and idle, with Web enabled. The daily allowance
is shared across topics, including failed and interrupted attempts. Each check
permits up to two model requests, one search and two page reads within two minutes.
These are work limits, not a guaranteed price. The configured model receives the
supporting notes and original words; search queries contain a public topic rather
than those personal quotes.

Kejtu may add a brief sourced aside to a casual reply. It never starts a conversation
for this feature. There is no daily target: silence is normal, including during
focused or sensitive conversation. Findings expire; “mentioned” requires a completed
answer with a server-checked reference to the finding admitted to that turn.
Interrupted delivery is kept uncertain and is not counted as a completed mention.

## Connect Anthropic

In **Settings → Models**, pick **Anthropic** as the provider and save an API key
created for a single workspace in the
[Claude Console](https://platform.claude.com/settings/keys) in the field below.
Anthropic is then used for new conversations; pick a Claude model. Existing
conversations keep their model.
The key stays in your system keyring; never paste it into a conversation.

This uses Anthropic API billing, separately from a Claude subscription. Signing
in with a Claude subscription is not supported. The default is Opus 5.5 at Medium
effort; Sonnet 5.5, Haiku 5.5 and Fable 5.2 are also available. The per-call output limit
includes thinking. Text streaming, image input and Kejtu's permitted tools use the
same conversation controls as other providers.

## A reply will not start

Check Models for the active connection, credentials, model and compatible limits.
An endpoint may be unreachable, the key missing, or the configured input/reply
reserve too large. Pick the intended provider and model. Do not paste keys into chat.
If a pending-operation notice is shown, use its recovery control first; do not
repeatedly submit the same request.

## Progress connection interrupted

The reply can continue while the desktop reconnects. Kejtu automatically tries
to read progress again after a brief local connection failure. If **Reconnect
response** appears, use it to check the same reply. This keeps your draft and
does not resend the message or repeat tool calls. Check the saved answer and
**Tool activity** before deciding whether to send another message.

## A tool is missing or fails

For Bash, check **Help → Coding and Bash** first. If the `>_` switch is missing,
send a first message: a blank draft and an imported conversation do not show it.
The **Development** skill needs **Host commands** in the chat, or **Terminal
Use** if you turned that on in **Shelf → Installed → Connections**. Without
either it stops before contacting the model. Choose **Automatic** to discuss
code without running a command.

If a host command is still running, click the activity label and open the
command to see recent output. After an interruption check **Tool activity** and the
files before deciding whether to run it again.

Check the specific feature's panel. Distinguish permission off, runtime not
installed, missing credentials, an unavailable service and a partial result.
A Files grant does not install its server; Web does not create a browser MCP;
a skill does not grant its requested tools. Tool activity beside the message
shows actual calls and results. A timeout is not evidence that an external
write failed safely, so uncertain actions should not be repeated automatically.
In Connections, **Needs attention** means that connection's program is missing:
only that connection stops, and its saved tool choices apply again once the
program is back. Reinstall it or remove the connection.

## Kejtu cannot recall something

Check whether the original conversation or note exists, its current access and
whether it was excluded. Ask Kejtu to search and read the relevant original.
A failed search is not proof of absence, and stored history is not unlimited
model context. A saved note may be mistaken or out of date; inspect its sources
and revisions rather than treating it as ground truth.

## Deletion does not complete

Use **Message actions → Delete exchange** and read the confirmation. Finish or
stop active work first if the app reports it is busy. A maintenance-limit or
storage error means deletion was not confirmed; repeating it indefinitely is not
a fix. Record the exact error and whether it was an exchange, notebook note or
research assignment. Those are different removal paths. After an uncertain
response, use the pending-operation recovery control before a new intent.

## Why a model call stopped

| What the chat reports | What it means and what to do |
| --- | --- |
| Context window exceeded | The instructions, conversation, tool results and reserved output need more room. Narrow the request or start a conversation with a larger supported context window. |
| Output token count exceeded the saved limit | One model call used more output tokens, including thinking, than its profile allowed. The message shows the reported count and saved limit. For a new conversation, adjust **Models → Advanced → Output tokens per model call (includes thinking)** if needed. Increasing it leaves less room for input. |
| Missing output token count | ChatGPT finished without reporting its output usage. Kejtu could not verify the limit and stopped before running that response’s tools. Raising the limit cannot supply a missing count. |
| Plan usage limit or rate limit | For plan usage, choose **Manage** beside **ChatGPT plan** in **Models**, then **Usage**. A rate limit means the service is temporarily limiting requests. Wait before continuing. |
| Connection or service error | A connection error means Kejtu did not receive a complete response. A service error means the provider reported a problem. Check connectivity or wait for the service to recover, then review tool activity before continuing. |
| Sign-in or permission error | Check the selected account and workspace in **Models**: **Manage** beside **ChatGPT plan**. If the service rejected the saved sign-in, sign out there and continue with ChatGPT again. |
| Operation limit or turn deadline | **Models → Advanced → Limits per message** controls the operations and time for a whole message. Each model call within that message has its own output limit. |

After an interruption, check the turn’s tool activity for work that already
finished. Follow any pending-operation recovery notice before repeating a command.

Kejtu can explain this manual and the tool results it receives. It cannot see all
local Settings, hidden errors or arbitrary source files merely because it is the
assistant inside the app. If it cannot verify a setting, it should name the
specific control to check rather than invent a diagnosis.


## A file is missing from the conversation sidebar

Check the module name below the message field. Expand **Resources** under
**Current module** and choose **Refresh folder** after adding a file. If the
folder is missing or wrong, open **Projects**, choose the project, use the
module’s edit button, check its **Resources folder** and choose **Save module**.
Click the file in the conversation sidebar to open its tab beside chat.

## Shelf

Open **Shelf** in the main sidebar. **Installed** lists your packages, standalone
skills and MCP connections. Use the **Skills** and **Connections** filters to see individual items, including those that are turned off. **Browse** offers packages from
original public repositories and Kejtu's own connections to online services; use
the search or categories to find one. Each entry shows its publisher, what it adds, account requirements and size.
Choose a package by name to see its original source, licence and parts before installation.
You can still import a package from a folder.

Google Workspace starts with all nine services off. Open its installed entry to set up a personal Google desktop client once, then connect services individually. See **Google Workspace setup** in the Web, files, connections and skills chapter. After a denied sign-in, check that you used the same Google account that owns the personal project and selected the AI agent option.

The list works offline. Installing needs Web access and uses the exact
files shown. **Install & enable** sets up the included skills and all
available tools; a public search service starts with its search tool alone. If an account is needed, sign in within Shelf; setup continues
after sign-in. On an installed package, **Advanced** initially shows its individual parts.
A free plugin can still require a service account or subscription. Installing another app's package never copies
that app's login. Host-specific parts that Kejtu cannot use are listed in preview.

**Installed** holds the existing disable, update, repair, backup and removal
controls. An offered Shelf update is explicit and keeps the existing package
ownership rules. Similar packages and hand-added connections remain separate;
follow the overlap notice instead of replacing them automatically.
