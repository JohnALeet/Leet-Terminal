<h1 align="center">Leet Terminal</h1>

<p align="center"><b>Pick up any AI chat, in any project, right where you left off.</b></p>

![Leet Terminal in the Steel theme: nine projects, the tools and the tool bar](docs/hero.jpg)

Open a terminal and see your last nine projects: what each one is, where you stopped, and what comes next. One click and you are back in.

Works with Claude Code, Kiro, Gemini, Codex and others, on top of the free [Ghostty](https://ghostty.org) terminal, on Mac and Linux. It also runs in Windows Terminal, with fewer looks. No account, no tracking.

## What it does

| | |
| --- | --- |
| **Never lose a chat** | Go on with your last one, search everything said in all of them, or get back one that was cut off, with the words you hadn't sent. `leet continue` · `leet search` · `leet recover` |
| **See every AI agent** | All of them in one list. Reply, stop one, or go to the one that needs you. `leet agents` |
| **Undo what an AI did** | See which files it changed, and put them back. `leet review` · `leet undo` |
| **Queue up work** | Claude does your jobs one at a time, when your limit has room. `leet queue` |
| **Work side by side** | Files, git, notes and web pages open next to your chat. |
| **Find any command** | Type `/` at the prompt, and keep typing to narrow the list. |

**[Every feature and its keys](docs/FEATURES.md)**

## The Steel theme

Minimal, steel gray, dark or light: `leet theme steel light`. Clean, Pixel and Leet are there too: `leet theme try clean` shows one for a minute.

![The Steel theme, light](docs/steel.jpg)

<sub>The pictures are illustrations, and the projects in them are invented.</sub>

## Install

On a Mac (macOS 14 or newer) with [Homebrew](https://brew.sh):

```sh
xcode-select --install
brew install --cask ghostty font-hack-nerd-font
brew install node btop yazi fzf zoxide atuin   # optional: more blocks, smarter history
git clone --depth 1 https://github.com/JohnALeet/Leet-Terminal.git
cd Leet-Terminal
./install.sh                # add --wallpapers for 144 more, --moving for moving ones too
```

Then quit and reopen Ghostty, and say yes if macOS asks about *Accessibility*.

**[Linux, Windows, Android and more](docs/INSTALL.md)** · **Update:** `git pull`, then `./install.sh` · **Remove:** `./uninstall.sh`

## Help

`leet check` finds most problems and says what to do. `Cmd R` (`Alt R` on Linux and Windows) reloads Leet Terminal; your chats go on.
More answers: [common problems](docs/INSTALL.md#common-problems).

**Privacy:** nothing is sent to the makers of Leet Terminal. Some features send short pieces of your chats or screen to an AI you already use:
the cards, project notes and suggested replies (`leet context ai-off` stops these), and Today, Summary and `why` when you ask. Queued jobs run in Claude and may change files in their project.

[MIT license](LICENSE), the wallpapers too.
