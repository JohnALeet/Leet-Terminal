<h1 align="center">Leet Terminal</h1>

<p align="center"><b>Pick up any AI chat, in any project, right where you left off.</b></p>

![Leet Terminal: your projects, the tools and the tool bar](docs/hero.jpg)

<p align="center"><a href="#install"><b>Install</b></a> · <a href="docs/FEATURES.md"><b>Every feature</b></a> · <a href="#battery">Battery</a> · <a href="#wallpapers">Wallpapers</a> · <a href="#help">Help</a></p>

A new terminal opens on your projects: what each one is, where you stopped, and what comes next. One click and you are back in.
It works with Claude Code, Kiro, Gemini, Codex and others, on top of the free [Ghostty](https://ghostty.org) terminal. No account, no tracking.

## What it does

- **Every AI agent in one place.** Go to the one that needs you, reply, rename or stop it. A Mac notification says when one is waiting.
- **Never lose a chat.** Search everything said in every chat, and get back one that was cut off, with your unsent words.
- **See what an AI did, and undo it.** `leet summary`, `leet review` and `leet undo`.
- **Help when a command fails.** `why` explains the last error.
- **The main menu is one click away.** Press **‹ Menu** or `Cmd Shift M`. Its buttons keep working while you type.
- **Files, git, notes and web pages** open beside your chat, from the tool bar.

**[Every feature and its keys](docs/FEATURES.md)**

![The Clean theme, light and dark](docs/looks.jpg)

<sub>The pictures of the terminal are illustrations, and the projects in them are invented.</sub>

## Battery

New installs start with the light standing still. `leet toggle motion` turns the movement on.

![Graphics power: 1.4 W with everything moving, 0.1 W with leet fast on, 0.07 W with leet fast max](docs/battery.jpg)

| Mode | What you get | Graphics power | Leet's own programs |
| --- | --- | --- | --- |
| Everything moving | The full look | 1.4 W | 14% + 3% |
| `leet fast on` | The same look, standing still | 0.1 W | 4% + 2% |
| `leet fast max` | A plain look; everything rests until you use it | 0.07 W | 2% + 0.2% |

<sub>Measured on one MacBook Air (M4) with seven tool bars open. The last column is the share of one processor core for the tool bars and the Mac helper. Your numbers will differ.</sub>

A MacBook under 20% battery saves by itself, unless you say `leet fast never`. On Linux and Windows, turn it on yourself. [All the choices](docs/FEATURES.md#battery)

## Install

On a Mac (macOS 14 or newer) with [Homebrew](https://brew.sh):

```sh
xcode-select --install
brew install --cask ghostty font-hack-nerd-font
brew install node btop yazi fzf zoxide atuin   # optional: web, sysinfo and files blocks, and smarter history
git clone --depth 1 https://github.com/JohnALeet/Leet-Terminal.git
cd Leet-Terminal
./install.sh
```

Then quit and reopen Ghostty, and say yes if macOS asks about *Accessibility*.

**[Linux, Windows, Android, iPhone, and more than one computer](docs/INSTALL.md)**. The full look is on the Mac: [what works where](docs/INSTALL.md#what-works-where).

**Update:** `git pull`, then `./install.sh`. **Turn it off:** `./uninstall.sh`. Your notes and files stay, and anything the installer replaces is kept in `~/.leet-terminal-backup`.

## Wallpapers

The package has 8. The add-on has 170 more, all drawn for this project:

```sh
./install.sh --wallpapers   # 8 MB
./install.sh --moving       # the same, and the moving versions: 91 MB
```

![The 8 wallpapers in the package, and 12 of the 170 in the add-on](docs/wallpapers.jpg)

All 217 moving effects for the text box are in the package already: they are a few lines of code each.

## Help

`leet check` finds most problems and says what to do.

| What you see | What to do |
| --- | --- |
| `command not found: leet` | Open a new terminal |
| Squares for icons | `brew install --cask font-hack-nerd-font`, then reopen Ghostty |
| No close buttons or tab menu | System Settings → Privacy & Security → Accessibility → turn on Ghostty, then reopen it |
| "Skipped: install Apple's command line tools" | `xcode-select --install`, then `./install.sh` again |
| Slow, warm, or a short battery life | `leet fast on`, or `leet fast max` |

**Privacy:** nothing is sent to the makers of Leet Terminal. Notes and the chat search index stay on your computers.
Some features send short pieces of your chats, or of what is on the screen, to an AI you already use, which counts toward your limit with it:
the cards, the project notes on the start page and suggested replies (`leet context ai-off` stops these), and Today, Summary and `why`, which ask when you use them.

**Editing Claude prompts:** *Edit* and *Delete* change the conversation. They do not undo changes to your files.

## License

[MIT](LICENSE), the wallpapers too: use it, change it, share it, and keep John Leet's name on it.
