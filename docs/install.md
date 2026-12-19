# Install Kejtu on Linux

[Open Releases](https://github.com/MiroAtDavid/kejtu/releases) and choose the
latest Linux preview. The packages run on 64-bit Intel and AMD computers.
Download the file for your distribution and open a terminal in that folder.
The release page gives the exact command to copy.

If you use an example below, replace the entire filename after `./` with
the name of your download. For an upgrade, [save your work and back it up](#updates-and-backups)
before installing.

The Linux packages include a compatible Node.js runtime for Kejtu’s browser
tools. Other programs continue to use your distribution’s Node.js.

## Debian-based systems

Download the `.deb` file. This build requires glibc 2.39 or newer.

```sh
sudo apt install ./PACKAGE.deb
```

## Arch-based systems

Download the `.pkg.tar.zst` file.

```sh
sudo pacman -U ./PACKAGE.pkg.tar.zst
```

## Fedora

Download the x86-64 RPM. Install it with DNF so Fedora can resolve its dependencies.

```sh
sudo dnf install ./PACKAGE.rpm
```

## First launch

Open **Kejtu** from your applications menu. The welcome screen helps you
[connect a model](../src/kejtu_next/help/01-start.md). You can use keyword search in your permitted
conversation history without setting up an embedding model.

## Memory search requires a separate GPU setup

Searching by meaning can find an earlier conversation even when you use different
words. This optional feature uses Ollama on your computer, including when an
online model writes your replies. The Linux packages leave Ollama and
the embedding model for you to install separately.

1. Install Ollama on the same computer as Kejtu and start it at its default local
   address, `http://127.0.0.1:11434`. Use a GPU and an Ollama runtime that can
   run this exact model. [Ollama for Linux](https://docs.ollama.com/linux).
2. Download the model Kejtu uses to search memory.

   ```sh
   ollama pull embeddinggemma-2:270m-bf16-text
   ```

3. Run `ollama ls`. The model ID should begin with `afeb999480b2`. Leave Ollama
   running and let Kejtu sit idle so it can load the model. Run `ollama ps` to
   see whether the model is loaded and using the GPU.

Kejtu checks the model's full digest before using it. If the model is missing,
has a different digest, or cannot run, keyword search still works. This
prerelease supports search by meaning on a compatible GPU. The installer tests
use a simulated chat model. The release notes describe the separate embedding
checks and the hardware used.
[Required model and digest](../src/kejtu_next/core/recall.py).

## Updates and backups

Save your drafts and finish active work before updating. Install the newer
package with the same `apt install`, `pacman -U` or `dnf install` command, using the new file
name. Reopen Kejtu from your applications menu.

On the first launch after an update that changes the archive format, Kejtu
backs up and checks your archive before opening your conversations. This can
take a few minutes on a large archive. Each user gets their own private
`archive-upgrade-*` folder beside `runtime` in their Kejtu data folder.
It contains the pre-update database and verification receipts. Keep that folder
if you need to recover the earlier version. Later launches open the updated
archive directly. [Archive recovery instructions](../UPGRADE.md).

The packages keep your data under `~/.local/share/kejtu` by default. Run
`kejtu status` to see the location for your installation. With Kejtu closed, run
`kejtu backup` and keep a copy of the backup and any documents in shared
folders. Credentials in the desktop keyring need their own backup. Removing
the package preserves your Kejtu data.

For checkout-specific build commands, backups and removal instructions, see
[Building Kejtu from source on Manjaro](install-from-source.md).
