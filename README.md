<p align="center"><img src="docs/banner.jpg" alt="Leet Terminal: your projects, and in front of them a list of AIs at work, one of which needs you"></p>

<h3 align="center">Run several AIs at once, know which one needs you, and take back what they got wrong.</h3>

<p align="center">Built on top of <a href="https://ghostty.org">Ghostty</a>, for people who work with Claude Code, Codex, Gemini and Kiro in the terminal.</p>

<p align="center">
<a href="https://github.com/JohnALeet/Leet-Terminal/actions/workflows/tests.yml"><img src="https://github.com/JohnALeet/Leet-Terminal/actions/workflows/tests.yml/badge.svg?branch=main" alt="Tests"></a>
<img src="https://img.shields.io/badge/runs%20on-Mac%20%C2%B7%20Linux%20%C2%B7%20Windows%20(WSL)-3b82f6" alt="Runs on Mac, Linux and Windows (WSL)">
<img src="https://img.shields.io/badge/Python-standard%20library%20only-3776ab?logo=python&logoColor=white" alt="Python, standard library only">
<a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-7fe06a" alt="MIT license"></a>
</p>

<p align="center"><a href="#why-its-useful"><b>Why it's useful</b></a> · <a href="#what-it-does-well"><b>What it does well</b></a> · <a href="#how-it-works"><b>How it works</b></a> · <a href="#install"><b>Install</b></a> · <a href="docs/FEATURES.md"><b>Every feature</b></a></p>

## Why it's useful

Work with AI for a week and you have chats everywhere. One waits for an answer, one got cut off, one changed files you didn't expect. An ordinary terminal shows you text; it doesn't know that an AI is working in it. Leet Terminal does.

| What happens | In an ordinary terminal | In Leet Terminal |
| --- | --- | --- |
| Five AIs work in five tabs | You look through the tabs to see who is waiting | **One list** shows who needs you |
| An AI breaks a file you never committed | You repair it by hand | **Click Undo**, for one file or all of them |
| The window closes in the middle of a chat | You look for the chat, and type your message again | **Go back in**, with the words you hadn't sent |
| "Which chat was that in?" | You search each AI's chats separately | **One search** through all of them |
| Your AI limit is used up | You wait, and come back later | **Queue the work**: it starts when there is room |

Some AIs can do a part of this for their own chats. Leet Terminal does it for all of them together, and uses the AIs you already have. There is no account and no tracking.

## What it does well

### See which AI needs you

Every AI at work is in one list. Answer the one that waits, read what another did, or stop it, without looking for its tab. `leet agents`

![Five AIs in one list: one needs an answer, three are working, one has finished](docs/agents.jpg)

### Undo what an AI changed

Leet remembers your project before each prompt, apart from your own git, for 14 days. So you can take back a change you never committed, and also what a command did that the AI ran. What `.gitignore` leaves out is not remembered. `leet review` · `leet undo`

![A click opens a changed file to show before and now. Another puts it back, and then a deleted file comes back too](docs/undo.gif)

### Pick up where you left off

A new terminal shows your projects: what you did last, and what comes next. One click and you are back in that chat.

![The start page: nine projects, the tools and the tool bar](docs/hero.jpg)

### See what you did today

What got done in each project, what is still open, and what to do tomorrow. Click a suggestion and it is in your text box. `leet today`

![The day in short, what is done and open in two projects, and two suggestions for tomorrow](docs/today.jpg)

### Get back a chat that was cut off

After a crash or a closed window, go on where it stopped, with the words you hadn't sent. `leet recover`

![Three chats that were cut off, one with unsent words](docs/recover.jpg)

### Search every chat

Each AI keeps its chats in its own place. One search goes through all of them. `leet search WORDS`

![A search for two words finds three chats in three projects](docs/search.jpg)

### Queue work for when your limit has room

Line up jobs, and Claude does them one at a time while you do something else. `leet queue`

![The job queue: one job is working, two wait, one is done](docs/queue.jpg)

### And also

- **Switch AIs halfway:** hand a chat to another AI with what it needs to know. `leet handover`
- **Explain an error:** a command failed? Type `why`.
- **Stay in one window:** files, git, notes and web pages open beside your chat.
- **Find any command:** type `/` at the prompt.

**[Every feature and its keys](docs/FEATURES.md)**

![The same start page, light](docs/steel.jpg)

<sub>The projects in the pictures are invented. The pages are the real ones.</sub>

## How it works

### The idea

**What you type takes the shortest road to the AI. Every feature stands beside that road, not in it.**

![Two roads from you to the AI. In the first, every feature stands in the road, and your keys are stuck in front of a broken Undo. In the second, Leet Terminal's, the features stand beside the road: Undo is broken there too, and every key still reaches the AI.](docs/layout.svg)

| Principle | In Leet Terminal |
| --- | --- |
| **Separation of concerns** | Each part has one job and its own file. Search knows nothing about Undo |
| **Small trusted core** | Only one small part passes on what you type, so there is little that can go wrong there |
| **Fault isolation** | A feature that crashes or is too slow is switched off. The chat goes on |
| **Loose coupling** | A helper leaves its news in a small file. Whoever needs it reads it, and nobody waits |

### What happens when you ask an AI something

1. **You type.** Ghostty draws the window and sends each key on. Leet's core, [`relay.py`](src/blocks/relay.py), runs the AI in a *pseudo-terminal*: to the AI it looks like an ordinary terminal. The core passes your keys in and the AI's text back out.
2. **You press Return.** The core says "a question was sent". Undo, [`snap.py`](src/blocks/snap.py), now remembers your project's files in a git store of its own. It never touches the project's git. Then your question goes on to the AI.
3. **The AI works.** Helpers note what each AI is doing: *working*, *waiting for you* or *finished*. Claude reports this itself ([`beside.py`](src/blocks/beside.py)); for the others, Leet watches the terminal and the chats they save ([`watch.py`](src/blocks/watch.py)). It is written in one small file for each terminal ([`states.py`](src/blocks/states.py)).
4. **You look up.** The tool bar, the alerts and the list of agents all read those small files. None of them has to ask the AI, or slow it down.
5. **Something goes wrong.** For each open chat there is a small journal with your last question and the words you hadn't sent. A chat that ends normally removes it. One that is left over was cut off, and [`recover.py`](src/blocks/recover.py) offers it to you.

### Inside the core, and what happens if a feature breaks

![relay.py reads each key, asks the helpers through a guard with a one-second stopwatch, and passes the key on to the AI. The AI's text comes back the same way. If a helper is slow or crashes, your key still goes on.](docs/relay.svg)

The core asks each helper through a guard. All helpers together may hold a key for about a second; sending a question may take two more, while Undo copies your files. A helper that fails, or keeps being slow, is switched off. The tab shows a ⚠, `leet check` says why, and **you keep typing**.

You can also go without Leet at any time: your AIs and their chats stay as they are.

### What it is made of

| Part | Made with |
| --- | --- |
| Window, text, tabs and splits | [Ghostty](https://ghostty.org) on Mac and Linux, Windows Terminal on Windows. Leet is not a fork of either |
| The core and the pages | Python and its standard library, no packages |
| The buttons on the window, on a Mac | A small Swift program |
| Blocks and tabs on Linux and Windows | [tmux](https://github.com/tmux/tmux) |
| What it remembers | Small files on your own computer, and one SQLite index for search |

Two additions, to be exact. On Linux and Windows your keys also pass tmux and a second small part of Leet. On a Mac, the Swift program looks at clicks first, for the buttons on the window.

### How it is tested

More than 300 tests must pass on Linux and macOS before a change reaches the version you download. Many use it as you would, in pretend terminals: they type, click, drag, close a window halfway and damage its files. When one of its own files is damaged, Leet tells you and keeps what was in it.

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
