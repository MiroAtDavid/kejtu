<p align="center">
  <img src="desktop/src-tauri/icons/icon.svg" width="76" alt="">
</p>
<h1 align="center">Kejtu</h1>
<p align="center">A personal AI workspace. Give the work a home.</p>
<p align="center">
  <a href="https://github.com/MiroAtDavid/kejtu/releases">Download for Linux</a> ·
  <a href="https://kejtu.com">kejtu.com</a> ·
  <a href="docs/README.md">Documentation</a> ·
  <a href="CHANGELOG.md">Changelog</a>
</p>

<p align="center">
  <a href="docs/images/kejtu-marked-passage.webp"><img src="docs/images/kejtu-marked-passage.webp" width="100%" alt="Kejtu in dark mode. In a study module, a conversation asks to verify a passage marked in a PDF; the reply gives the calculation with its sources, and the PDF is open beside it with the paragraph outlined."></a>
</p>

Kejtu is a desktop app for work that outlasts a chat. Start with a half-formed
thought, talk it through, keep a note, and pick it up again tomorrow. It is open
source, your conversations and notes are stored on your own computer, and you
choose the model.

## What is in it

- **Conversations.** Say it in ordinary words and talk it through. The
  conversation is still there tomorrow.
- **Projects.** A project holds its modules, with their files, tasks and
  conversations. Ask something inside one and that project's memories come first.
- **Tasks.** Ask to be reminded, in a conversation or on a task. When the time
  comes, Kejtu mentions it in a reply. No pop-up, no sound.
- **Documents.** Open Markdown, Word, code or a PDF beside the conversation. Mark
  a paragraph of a PDF and your question travels with the exact words, the file
  and the page.
- **[Coding and Bash](src/kejtu_next/help/09-coding.md).** Review a diff, ask
  about selected lines or run tests with a terminal you enable.
- **Research.** Kejtu searches and reads the web and keeps where each finding
  came from. A search can repeat on a schedule and leave a report for you to
  review.
- **Memory.** Ask what you decided. When Kejtu recalls a note, it can read the
  exact original back to you.

## Memory you can check

Kejtu keeps a versioned notebook beside your conversations. Each note records how
it came about: saved by you, written during a conversation, or added by Kejtu's
own reflection. Earlier versions and corrections are kept. You can exclude any
exchange from recall or delete it.

In a full run of LongMemEval-S, a benchmark of 500 questions about long chat
histories, 466 of Kejtu's answers passed automatic grading (93.2%). Every case
was counted, with no retries or manual corrections.
[Results, setup and caveats](docs/evaluation.md)

## Install

Kejtu runs on 64-bit Intel or AMD Linux. Download the package for your system
from [Releases](https://github.com/MiroAtDavid/kejtu/releases) and run the
matching command in the folder where you saved it. The same command upgrades.

| System | Install or upgrade |
| --- | --- |
| Debian or Ubuntu | `sudo apt install ./kejtu_<version>_amd64.deb` |
| Arch or Manjaro | `sudo pacman -U ./kejtu-<version>-x86_64.pkg.tar.zst` |
| Fedora | `sudo dnf install ./kejtu-<version>.x86_64.rpm` |

Each release page has these commands with the exact file names. The Debian
package requires glibc 2.39 or newer. This is an early preview: keep backups of
important files.

[Installation, upgrades and backups](docs/install.md)

## Models

Kejtu works with local models through Ollama and with online services: DeepSeek,
Kimi, the Anthropic and OpenAI APIs, and your ChatGPT plan. No model or paid
account is included. An online service receives the messages and context needed
for each reply.

Keyword search of your history works without a GPU. To search older
conversations by meaning,
[set up the local embedding model](docs/install.md#memory-search-requires-a-separate-gpu-setup)
on a compatible GPU.

## Permissions

Folders, web access, tools, notes, tasks and People each have their own setting.
You choose which folders to share through Files. Specially configured Linux
development builds can also offer **Host commands**, which runs as your desktop
user and can reach files outside those shares.

## The Shelf

Teach Kejtu a routine, such as turning meeting notes into a checklist. Paste your
own `SKILL.md` into the Shelf or import a skill from a local folder or GitHub; a
skill brings instructions, not permissions. MCP connections let Kejtu use tools
from other apps.
[Shelf guide](src/kejtu_next/help/04-web-files-skills.md#skills)

---

Community ports and contributions are welcome.

[Documentation](docs/README.md) · [Credits](CREDITS.md) · [Security](SECURITY.md) · [MIT license](LICENSE)
