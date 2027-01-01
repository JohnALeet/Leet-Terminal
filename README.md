<h1 align="center">Leet Terminal</h1>

<p align="center"><b>Built on top of <a href="https://ghostty.org">Ghostty</a>, for people who work with AI in the terminal.</b></p>

<p align="center"><a href="https://github.com/JohnALeet/Leet-Terminal/actions/workflows/tests.yml"><img src="https://github.com/JohnALeet/Leet-Terminal/actions/workflows/tests.yml/badge.svg?branch=main" alt="Tests"></a></p>

![Leet Terminal: nine projects, the tools and the tool bar](docs/hero.jpg)

Work with AI for a week and you have chats everywhere: one waits for an answer, one got cut off, one changed files you didn't expect. Ghostty is the terminal; Leet Terminal adds what you need to keep track of all that.

## Why use it

- **All your AIs in one place.** Claude Code, Codex, Gemini and Kiro each keep to themselves. Here they share one list, one search and one undo, and you can hand a chat from one to another.
- **You can let an AI work without watching it.** You hear when one needs you, and can take back what it did, also what a command it ran did to your project, and also when you never committed.
- **A crash doesn't lose your place.** Go back into the chat, with the words you hadn't sent.
- **It stays out of your way.** If one of its extras breaks, you can keep typing. You can also go without it at any time: your AIs and their chats stay as they are.
- **Nothing new to sign up for.** It uses the AIs you already have. No account, no tracking, and nothing is sent to the makers of Leet Terminal.

## How it works

Think of a road with helpers beside it. What you type takes the road, straight to the AI. The helpers watch from the side.

![What you type goes from you, through the window and one thin layer, to the AI and your files. Undo, alerts, recovery and the pages are helpers beside that path.](docs/layout.svg)

**Why build it like this?** If every feature stood *in* the road, each one could slow you down, and one mistake could block everything. Here only one small part of Leet is in the road to an AI, and its job is to pass your keys on. All the extras together may hold a key for about a second (sending a question may take two more, while undo copies your files); one that fails, or keeps being slow, is switched off. Programmers call this *separation of concerns*: each part has one job and can be changed, tested or fail without taking the others with it.

Two examples:

- **You send a question.** Undo hears about it and remembers your files. Then the AI starts.
- **Undo breaks.** You see a warning, and the chat simply goes on.

Two additions, to be exact. On Linux and Windows, blocks and tabs come from [tmux](https://github.com/tmux/tmux), so your keys also pass tmux and a second small part of Leet. On a Mac, a small program looks at clicks first, for the buttons on the windows.

Leet Terminal is not a new terminal and not a fork. [Ghostty](https://ghostty.org) draws the text, tabs and splits, fast, on Mac and Linux. On Windows, Windows Terminal does that, with fewer looks.

**Can you trust it with your work?** More than 300 tests check it on Linux and macOS before a change reaches the version you download. Many use it as you would, in pretend terminals: they type, click, drag, close a window halfway and damage its files. And when one of its own files is damaged, Leet tells you (`leet check`) and keeps what was in it.

## Pick up where you left off

A new terminal shows your projects: what each one is, where you stopped and what comes next, as in the first picture. One click and you are back in that chat.

## See which AI needs you

Running several at once? They are all in one list. Answer the one that waits, read what another did, or stop it, without looking through your tabs. `leet agents`

![Five AIs in one list: one needs an answer, three are working, one has finished](docs/agents.jpg)

## Undo what an AI changed

Your project's files are remembered before each prompt, for 14 days, apart from your own git. What `.gitignore` leaves out is not. See before and now side by side, and put back one file or all of them. `leet review` · `leet undo`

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

Install [Ghostty](https://ghostty.org/docs/install/binary) first. Then, on Ubuntu 24.04 or newer:

```sh
sudo apt update
sudo apt install -y git python3 tmux btop nodejs file
git clone --depth 1 https://github.com/JohnALeet/Leet-Terminal.git
cd Leet-Terminal
./install.sh
```

Close the terminal and open it again. On another Linux, install the same programs your system's way; tmux must be 3.4 or newer.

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
