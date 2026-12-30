<h1 align="center">Leet Terminal</h1>

<p align="center"><b>Pick up any AI chat, in any project, right where you left off.</b></p>

![Leet Terminal in the Steel theme: nine projects, the tools and the tool bar](docs/hero.jpg)

A new terminal opens on your last nine projects: what each one is, where you stopped, and what comes next. One click and you are back in.
It works with Claude Code, Kiro, Gemini, Codex and others, on top of the free [Ghostty](https://ghostty.org) terminal, on Mac and Linux. It also runs in Windows Terminal, with fewer looks. No account, no tracking.

## What it does

- **Type `/` to see every command** and what it does. Keep typing to narrow the list, or run one straight away: `/theme steel`.
- **Continue.** One click goes back into your last chat. Search every chat, or get back one that was cut off.
- **Every AI agent in one place.** You hear when one needs you.
- **A job queue.** Claude works through your list when your limit has room.
- **See what an AI changed, and undo it.** `leet review` and `leet undo`.
- **Files, git, notes and web pages** open beside your chat.
- **Easy on the battery.** `leet fast on` cut graphics power from 1.4 W to 0.1 W on a MacBook Air M4.

**[Every feature and its keys](docs/FEATURES.md)**

## Themes

**Steel**, the newest, is what you start with: minimal, steel gray, dark or light (`leet theme steel light`).
There are also Clean, Pixel and Leet. Try one for a minute with `leet theme try clean`.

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
