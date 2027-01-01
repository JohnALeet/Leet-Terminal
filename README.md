<h1 align="center">Leet Terminal</h1>

<p align="center"><b>For people who work with AI in the terminal, in more than one project at a time.</b></p>

![Leet Terminal: nine projects, the tools and the tool bar](docs/hero.jpg)

Work with AI for a week and you have chats everywhere: one is waiting for an answer, one got cut off, one changed files you didn't expect, and you forgot where you stopped. Leet Terminal keeps track of all that for you.

## Why it's useful

- **You know where you were.** A new terminal shows your projects: what each one is, where you stopped and what comes next. One click and you are back in that chat.
- **You see who needs you.** Every AI that is working, waiting or done is in one list. Answer it, stop it or go to it from there. `leet agents`
- **You can undo what an AI did.** Your project's files are remembered before each prompt. See what changed, and put back one file or all of them. `leet review` · `leet undo`
- **Your chats don't get lost.** After a crash or a closed window, get the chat back, with the words you hadn't sent. `leet recover`
- **You can find what was said.** Search every chat in every project at once. `leet search WORDS`
- **Work goes on without you.** Line up jobs, and Claude does them one at a time when your limit has room. `leet queue`
- **You can switch AIs halfway.** Hand a chat to another AI with what it needs to know. `leet handover`
- **Errors get explained.** A command failed? Type `why`.

Files, git, notes and web pages open beside your chat, so you stay in one window. Type `/` at the prompt to find any command.

![The same start page in a light theme](docs/steel.jpg)

<sub>The pictures are illustrations, and the projects in them are invented.</sub>

It works with Claude Code, Kiro, Gemini, Codex and others, on top of the free [Ghostty](https://ghostty.org) terminal on Mac and Linux, and in Windows Terminal. No account, no tracking.

**[Every feature and its keys](docs/FEATURES.md)**

## Install

On a Mac (macOS 14 or newer) with [Homebrew](https://brew.sh):

```sh
xcode-select --install
brew install --cask ghostty font-hack-nerd-font
brew install node btop yazi fzf zoxide atuin   # optional: more blocks, smarter history
git clone --depth 1 https://github.com/JohnALeet/Leet-Terminal.git
cd Leet-Terminal
./install.sh
```

Then quit and reopen Ghostty, and say yes if macOS asks about *Accessibility*.

**[Linux, Windows, Android and more](docs/INSTALL.md)** · **Update:** `git pull`, then `./install.sh` · **Remove:** `./uninstall.sh`

## Help

`leet check` finds most problems and says what to do. `Cmd R` (`Alt R` on Linux and Windows) reloads Leet Terminal; your chats go on.
More answers: [common problems](docs/INSTALL.md#common-problems).

**Privacy:** nothing is sent to the makers of Leet Terminal. Some features send short pieces of your chats or screen to an AI you already use:
the cards, project notes and suggested replies (`leet context ai-off` stops these), and Today, Summary and `why` when you ask. Queued jobs run in Claude and may change files in their project.

[MIT license](LICENSE), the wallpapers too.
