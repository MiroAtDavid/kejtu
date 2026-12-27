<p align="center">
  <a href="docs/images/kejtu-card.png"><img src="docs/images/kejtu-card.png" width="100%" alt="Kejtu — A home for work that outlasts a chat. A local AI workspace for conversations, notes and research. kejtu.com"></a>
</p>

<p align="center">
  <a href="https://github.com/MiroAtDavid/kejtu/releases"><strong>Download</strong></a> ·
  <a href="docs/README.md">Guides</a> ·
  <a href="https://kejtu.com">kejtu.com</a>
</p>

## Pick up where you left off

> What was the title we picked for the photo book? I remember something about a tram.

Start a new chat with just that detail. Kejtu can look through your earlier
conversations for “tram” and find the moment you settled on the title.

> Let’s call the book *After the Last Tram*. That’s when the streets finally felt like ours.

Keep conversations, notes and files together in a project. Kejtu searches
that project’s memories first. You can trace a note to its source, see how
it changed or leave an exchange out of future recall.

[How memory works](src/kejtu_next/help/03-memory.md) · [How we tested recall](docs/evaluation.md)

## Work with Kejtu

- **[Read and write](src/kejtu_next/help/05-projects-documents.md).** Mark a passage in a PDF and ask about it. The original words, file and page travel with your question.
- **[Follow a question](src/kejtu_next/help/06-tasks-background.md#research-tasks-are-work-kejtu-performs).** Schedule a weekly search for new papers. Kejtu runs it while the app is open and saves a report with sources.
- **[Plan your week](src/kejtu_next/help/06-tasks-background.md).** Keep tasks with their project, reserve time on your calendar and ask for a reminder in chat.
- **[Browse the web](src/kejtu_next/help/04-web-files-skills.md#browse-beside-chat).** Open a source beside chat and use **Show Kejtu** to add a screenshot to your draft.
- **[Work on code](src/kejtu_next/help/09-coding.md).** Build a page and try it beside chat, or track down a bug and test the fix.

## Choose what to share

**Models.** Run a model locally with Ollama, use your ChatGPT plan or connect
to OpenAI, Anthropic, DeepSeek, Kimi, GreenPT EU (GLM) or OpenRouter by API. Online
providers receive the context sent for each reply. Web searches and connected tools can contact
their own services even with a local model.

**Memory.** Kejtu saves chats and notes on your computer. Keyword search
works without a GPU. Search by meaning uses [a separate local embedding
model and a compatible GPU](docs/install.md#memory-search-requires-a-separate-gpu-setup).

**[Files and tools](src/kejtu_next/help/08-privacy-limits.md).** Choose which
folders each tool can use. Add a skill to the
[Shelf](src/kejtu_next/help/04-web-files-skills.md#skills)
to teach Kejtu a routine, or connect another app through MCP.

## Get Kejtu for Linux

[Download the preview](https://github.com/MiroAtDavid/kejtu/releases) for
64-bit Intel or AMD computers. Each release includes [what’s new](CHANGELOG.md)
and the install and upgrade commands for its packages.

- [Debian or Ubuntu](docs/install.md#debian-based-systems) · `.deb`
- [Arch or Manjaro](docs/install.md#arch-based-systems) · `.pkg.tar.zst`
- [Fedora](docs/install.md#fedora) · `.rpm`

Bring your own model or account. Keep backups of important work during the preview.

[First conversation](src/kejtu_next/help/01-start.md) · [Updates and backups](docs/install.md#updates-and-backups) · [Troubleshooting](src/kejtu_next/help/07-settings-troubleshooting.md)

---

Kejtu is open source. Contributions and community ports are welcome.

[Report a bug](https://github.com/MiroAtDavid/kejtu/issues) · [Report a security issue privately](SECURITY.md) · [Credits](CREDITS.md) · [MIT license](LICENSE)
