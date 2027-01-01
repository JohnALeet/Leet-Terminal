<h1 align="center">Leet Terminal</h1>

<p align="center"><b>Built on top of <a href="https://ghostty.org">Ghostty</a>, for people who work with AI in the terminal.</b></p>

![Leet Terminal: nine projects, the tools and the tool bar](docs/hero.jpg)

Work with AI for a week and you have chats everywhere: one waits for an answer, one got cut off, one changed files you didn't expect. Ghostty is the terminal; Leet Terminal adds what you need to keep track of all that. It works with Claude Code, Codex, Gemini, Kiro and others.

## Pick up where you left off

A new terminal shows your projects: what each one is, where you stopped and what comes next, as in the picture above. One click and you are back in that chat.

## See which AI needs you

Running several at once? They are all in one list. Answer the one that waits, read what another did, or stop it, without looking through your tabs. `leet agents`

![Five AIs in one list: one needs an answer, three are working, one has finished](docs/agents.jpg)

## Undo what an AI changed

Your project's files are remembered before each prompt, also when you haven't committed them. See before and now side by side, and put back one file or all of them. `leet review` · `leet undo`

![Four files an AI changed, each with Keep and Undo, and one open to show before and now](docs/review.jpg)

## Get back a chat that was cut off

After a crash or a closed window, go on where it stopped, with the words you hadn't sent. `leet recover`

![Three chats that were cut off, one with unsent words](docs/recover.jpg)

## Search every chat

Each AI keeps its chats in its own place. One search goes through all of them. `leet search WORDS`

![A search for two words finds three chats in three projects](docs/search.jpg)

## Queue work for when your limit has room

Line up jobs, and Claude does them one at a time while you do something else. `leet queue`

![The job queue: one job is working, two wait, one is done](docs/queue.jpg)

## And also

- **Switch AIs halfway:** hand a chat to another AI with what it needs to know. `leet handover`
- **Explain an error:** a command failed? Type `why`.
- **Stay in one window:** files, git, notes and web pages open beside your chat.
- **Find any command:** type `/` at the prompt.

**[Every feature and its keys](docs/FEATURES.md)**

## How it's built

Leet Terminal is not a new terminal and not a fork. [Ghostty](https://ghostty.org) does what it is good at: drawing text, tabs and splits, fast. Leet Terminal runs on top of it as a set of small parts, each in its own file. One thin layer passes your keys to the AI and its answer back to you; if an extra fails, it is left out and your keys still arrive.

Ghostty runs on Mac and Linux. On Windows, Leet Terminal runs in Windows Terminal, with fewer looks. No account, no tracking.

![The same start page, light](docs/steel.jpg)

<sub>The projects in the pictures are invented.</sub>

## Install

| | What you get |
| --- | --- |
| [Mac](#mac) | Everything. macOS 14 or newer |
| [Linux](#linux) | Nearly everything, best in Ghostty |
| [Windows](#windows-wsl) | Runs in WSL. In Windows Terminal with fewer looks, or in Ghostty inside WSL |
| [Android](#android) | The commands, such as notes and git, in Termux |
| [iPhone and iPad](docs/INSTALL.md#iphone-or-ipad) | Connects to your computer over SSH |

### Mac

With [Homebrew](https://brew.sh) installed, in Terminal:

```sh
xcode-select --install
brew install --cask ghostty font-hack-nerd-font
brew install node btop yazi fzf zoxide atuin   # optional: more blocks, smarter history
git clone --depth 1 https://github.com/JohnALeet/Leet-Terminal.git
cd Leet-Terminal
./install.sh
```

Then quit and reopen Ghostty, and say yes if macOS asks about *Accessibility*.

### Linux

Install [Ghostty](https://ghostty.org/docs/install/binary) first. Then, on Ubuntu or Debian:

```sh
sudo apt update
sudo apt install -y git python3 tmux btop nodejs file
git clone --depth 1 https://github.com/JohnALeet/Leet-Terminal.git
cd Leet-Terminal
./install.sh
```

Close the terminal and open it again. On another Linux, install the same programs your system's way.

### Windows (WSL)

1. Right-click Start, choose **Terminal (Admin)**, and type `wsl --install -d Ubuntu`. Restart if it asks.
2. Open **Ubuntu** from the Start menu and run the commands under [Linux](#linux). You don't need Ghostty for this.
3. Close every Windows Terminal window and open it again. Click the small arrow beside **+** and choose **Leet Terminal**.

### Android

Install **Termux** from [F-Droid](https://f-droid.org/packages/com.termux/), not from the Play Store. Then, in Termux:

```sh
pkg update
pkg install -y git python
git clone --depth 1 https://github.com/JohnALeet/Leet-Terminal.git
cd Leet-Terminal
./install.sh
```

Close Termux, open it again, and type `notes`.

**[More about each, and what works where](docs/INSTALL.md)** · **Update:** `git pull`, then `./install.sh` · **Remove:** `./uninstall.sh`

## Help

`leet check` finds most problems and says what to do. `Cmd R` (`Alt R` on Linux and Windows) reloads Leet Terminal; your chats go on.
More answers: [common problems](docs/INSTALL.md#common-problems).

**Privacy:** nothing is sent to the makers of Leet Terminal. Some features send short pieces of your chats or screen to an AI you already use:
the cards, project notes and suggested replies (`leet context ai-off` stops these), and Today, Summary and `why` when you ask. Queued jobs run in Claude and may change files in their project.

[MIT license](LICENSE), the wallpapers too.
