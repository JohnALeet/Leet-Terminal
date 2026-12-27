<h1 align="center">Leet Terminal</h1>

<p align="center"><b>Every AI, every project, one terminal. Never lose your place again.</b></p>

![Leet Terminal: your projects, a chat, a living text box and the tool bar](docs/hero.jpg)

<p align="center">
<a href="#install-on-a-mac"><b>Install on a Mac</b></a> · <a href="#install-on-linux">Linux</a> · <a href="#install-on-windows">Windows</a> · <a href="#install-on-android">Android</a> · <a href="#use-it-from-an-iphone-or-ipad">iPhone</a>
</p>

You work with AI in a terminal. Chats pile up, a window closes, and you forget where you were. Leet Terminal opens on
**your projects**: what each one is, where you stopped, and what comes next. One click and you are back in.

It works with Claude Code, Kiro, Gemini, Codex and others, on top of the free [Ghostty](https://ghostty.org) terminal.
No account, no tracking.

![What it does for you, in nine cards](docs/info.jpg)

### A text box that is alive

![Six of the text box effects, moving](docs/effects.gif)

217 effects. Each terminal gets its own, matched to its wallpaper. Too much? `leet textbox effect none`.

### A tool bar with a life of its own

<img src="docs/bar.gif" alt="The tool bar in six looks, moving" width="700">

One click opens a chat, your files, the web, your notes or your day. Drag the buttons into the order you like. The agents
button turns amber when one needs you. 59 effects, 25 borders and 18 colour sets, or let it follow the wallpaper.
Prefer it calm? `leet widgets effect none`.

### Why people would want it

| Without it | With it |
| --- | --- |
| Which chat was that in? | `leet search login page` finds the words in every chat, with any AI |
| The window closed and my long prompt is gone | `leet recover` brings back the chat and the unsent words |
| Is any agent waiting for me? | An amber button, and one page to answer them all |
| What did the AI just change? | `leet review` shows it, `leet undo` puts it back |
| It says it's done. Is it? | `leet tests on` runs the project's tests each time an AI finishes, and shows pass or fail on its card |
| My limit ran out in the middle | `leet handover` passes the chat to another AI |
| What did I even do today? | The Today page: done, open, and what to do next |
| Dragging files in, typing paths | Click the paperclip, search by name or by words inside |

![Some of the wallpapers, all drawn for this project](docs/wallpapers.jpg)

<sub>The top picture is an illustration, put together from the program's own drawings. The projects in it are invented.</sub>

## What works where

| | Mac | Linux | Windows | Android | iPhone |
| --- | --- | --- | --- | --- | --- |
| **How** | Ghostty | Ghostty and tmux | Ubuntu inside Windows | Termux | an SSH app, into your computer |
| Notes, git, attach, resume, agents commands | yes | yes | yes | yes | yes |
| Tool bar and blocks side by side | yes | yes | yes | no | yes, small |
| Your projects as cards on the start page | yes | not yet | not yet | no | no |
| Themes and wallpapers | yes | in Ghostty | colours only | no | no |
| Moving borders and shimmer | yes | no | no | no | no |
| Text box effects | yes | in Ghostty | no | no | no |
| Attach window with search | yes | in the terminal | in the terminal | in the terminal | no |
| Agents panel that floats over every window | yes | no | no | no | no |

| | Claude Code | Kiro | Codex, Gemini and others |
| --- | --- | --- | --- |
| Recent chats | yes | yes | Codex and Gemini: yes. Others: not yet |
| Attach, text box | yes | yes | Gemini: yes. Others: made to work, not all tried |
| Agents: is it working, go to it, tell it, stop it | yes | yes | yes |
| Agents: what it is doing, helpers, files changed | yes | no | no |
| Cards on hover, Stop / Steer / Edit / Delete buttons | yes | no | no |

The gaps are real, and closing them is the plan: see [What is next](#what-is-next).

---

## Install on a Mac

You need macOS 14 or newer. It takes about 10 minutes, mostly downloads.

**1. Open Terminal.** Press `Cmd Space`, type `Terminal`, press `Return`.

**2. Get Homebrew**, if you don't have it. Paste this and press `Return`:

```sh
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
```

At its end it prints two lines under "Next steps". Paste those too.

**3. Get the programs Leet Terminal uses:**

```sh
xcode-select --install
brew install --cask ghostty font-hack-nerd-font
brew install node btop yazi fzf zoxide atuin
```

If the first line says the tools are already installed, that is fine.

**4. Get Leet Terminal and install it:**

```sh
git clone https://github.com/JohnALeet/Leet-Terminal.git
cd Leet-Terminal
./install.sh
```

**5. Quit Ghostty if it is open, then open Ghostty.** macOS asks to let it use *Accessibility*.
Say yes: the close buttons, the Tools button and the tab menu need it.

You should now see your projects and a list of tools. If you don't, type `leet check`: it says what is wrong and what to do.

**To make it your Mac's default terminal:** in Ghostty's menu, choose **Make Ghostty the Default Terminal**.

## Install on Linux

**1.** Install [Ghostty](https://ghostty.org/docs/install/binary) for your system.

**2.** Install the rest. On Ubuntu or Debian:

```sh
sudo apt update
sudo apt install -y git python3 tmux btop nodejs
```

**3.** Get Leet Terminal and install it:

```sh
git clone https://github.com/JohnALeet/Leet-Terminal.git
cd Leet-Terminal
./install.sh
```

**4.** Close Ghostty and open it again. No Ghostty? Any terminal works: a new one opens Leet Terminal by itself.

## Install on Windows

Leet Terminal runs in Ubuntu, inside Windows.

**1.** Right-click the Start button, choose **Terminal (Admin)**, and type:

```powershell
wsl --install -d Ubuntu
```

**2.** Restart if it asks. Open **Ubuntu** from the Start menu. Choose a name and a password when it asks.

**3.** In the Ubuntu window:

```sh
sudo apt update
sudo apt install -y git python3 tmux btop nodejs
git clone https://github.com/JohnALeet/Leet-Terminal.git
cd Leet-Terminal
./install.sh
```

**4.** Close that window and open **Ubuntu** again. It opens Leet Terminal by itself. For a plain shell, type `LEET_PLAIN=1 bash`.

**5. To make it what Windows opens:** in Windows Terminal press `Ctrl ,`, choose **Add a new profile**, and name it
Leet Terminal. As its command line put `wsl.exe -d Ubuntu --cd ~ -- bash -lc "~/.local/bin/leet-shell"`. Save, then under
**Startup** choose it as the default profile. PowerShell stays in the menu beside the tabs.

If icons show as squares, install a font from [nerdfonts.com](https://www.nerdfonts.com) (Hack) in Windows and choose it in the terminal's settings.

Your Windows files are in `/mnt/c/Users/YOUR-NAME`.

## Install on Android

You get the commands (`notes`, `changes`, `attach`, `resume`, `agents`), not the full look.

**1.** Install **Termux** from [F-Droid](https://f-droid.org/packages/com.termux/). The one in the Play Store is different.

**2.** In Termux:

```sh
pkg update
pkg install -y git python
git clone https://github.com/JohnALeet/Leet-Terminal.git
cd Leet-Terminal
./install.sh
```

**3.** Close Termux and open it again. Type `notes`.

## Use it from an iPhone or iPad

Apple doesn't let an app run programs like these, so nothing installs on the iPhone. It connects
to your computer instead, and the work happens there.

**1.** On your Mac: **System Settings → General → Sharing → Remote Login**, on.
On Linux: `sudo apt install -y openssh-server`.

**2.** Put [Tailscale](https://tailscale.com/download) on the computer and the iPhone, signed in to the same
account. Then it works away from home too, without opening your network to the internet.

**3.** Install an SSH app, such as Termius or Blink. Add a host with your computer's Tailscale name,
your user name there, and your password.

**4.** Connect. Type `notes`, `agents` or `claude`. On a Linux computer, `leet-shell` gives the tool bar too.

---

## Using it

You can click everything. These are the quick ways:

| To do this | Do this |
| --- | --- |
| Go on with a project | Click its card. In a project's own folder you see that project's chats |
| Get a cut off chat back | `leet recover` |
| Show or hide the tools | The button at the top right, or `Cmd B` |
| Find anything | `Cmd P` |
| Find what was said in any chat | `leet search WORDS`, or type the words in `Cmd P` |
| Attach a file or picture | Click the paperclip in the text box, or `Cmd U` |
| See every AI agent | `leet agents` |
| See your day, and what is next | `Cmd Shift Y` |
| Test when an AI finishes | `leet tests on`, inside the project. `leet tests off` stops it |
| Keep an idea for later | `leet ask "the idea"` |
| Quieter or brighter text box | `Cmd Opt -` or `Cmd Opt =` |
| Choose the text box effect | `leet textbox effect tsunami`, or `surprise`, or `none` |
| Change the bar's buttons | `leet widgets effect Space`, `leet widgets border comet`, `leet widgets colour ocean`, or `auto` |
| Move a button on the bar | Drag it |
| One kind of wallpaper | `leet kind mining` |
| The same look on all your computers | `leet update look` (see below) |
| Change the look | `leet theme clean light`, `leet theme leet`, `leet theme auto` |
| Save your look | `leet theme save NAME`, later `leet theme NAME` |
| Save power | `leet fast on` |
| Change anything else | `leet settings` |
| See every key | `Cmd /` |
| See every command | `leet help` |

`Cmd` shortcuts are for the Mac. On Linux many of the same keys use `Alt`.
To change a key, edit `~/.config/ghostty/leet-keys`. It works a few seconds later.

![The Silk wallpapers](docs/silk.jpg)

These come with the Clean theme.

**In Claude Code** you also get cards when you point at a prompt, a file or a command, and buttons under your last prompt.
*Edit* and *Delete* change the conversation. They do not undo changes to your files.

**The agents page** shows each agent, which AI and model it is, what it is doing, and what waits for you.
You can go to it, read its report and reply, choose a ready-made answer, rename it, stop it, or change its AI. A helper is directed through the chat that
started it. For AIs other than Claude, "working" is a guess from how busy the program is.

## What has been tested

The installer: on a Mac, on Ubuntu 24.04 and Debian 12, and on Ubuntu inside Windows 11.
Not yet tried: an iPhone connection, and a second person's Mac. If something is off, `leet check` says what.

## Privacy

- Nothing is sent to the makers of Leet Terminal. There is no account and no tracking.
- Your notes are plain files in `~/Notes`.
- Chat search keeps its index on your computer, readable only by you.
- In Claude Code, the cards can ask Claude for short explanations, which uses a little of your own Claude allowance.
  Turn that off with `leet context ai-off`. The start page's short project notes and the Today page use it in the same way.

## Problems

| What you see | What to do |
| --- | --- |
| `command not found: leet` | Close the terminal and open a new one |
| Squares or question marks for icons | `brew install --cask font-hack-nerd-font`, then reopen Ghostty |
| No close buttons, Tools button or tab menu | System Settings → Privacy & Security → Accessibility → turn on Ghostty, then reopen it |
| "Skipped: install Apple's command line tools" | `xcode-select --install`, then `./install.sh` again |
| Slow or warm | `leet fast on`, or `leet theme clean`: it has no moving wallpaper |
| Anything else | `leet check` tests everything and says what to do |
| Something is missing | `./install.sh --check` lists what your computer still needs |

## Update, or take it off

```sh
cd Leet-Terminal
git pull
./install.sh       # update: your settings and notes stay
./uninstall.sh     # turn it off: your notes and files stay
```

**More than one computer?** Let one lead. On that one, write the others in `~/.config/ghostty/leet-computers`, one on each line.
You must be able to reach them with `ssh` without a password:

```
# name   | ssh name | kind: mac, linux, wsl, windows or phone
laptop   | laptop   | mac
desktop  | desktop  | wsl
```

- `leet update --dry` says what would change. `leet update` does it, and `leet update back laptop` undoes it.
- `leet update look` gives them this computer's look: theme, text box, tool bar and wallpapers. They all change to the same
  wallpaper at the same moment. Windows Terminal shows one still wallpaper. `leet update look back laptop` gives a computer its own look back.

Files the installer replaces are copied to `~/.leet-terminal-backup` first.

## What is next

1. **The same for every AI.** Cards and prompt buttons live inside Claude Code now. They will move to `src/blocks/wrap.py`,
   which sits between the terminal and any AI program.
2. **The same on every computer.** The start page's windows and borders are drawn by Ghostty on a Mac now.
   A Leet Terminal app of its own would draw them everywhere.

## What is where

| Folder | What it holds |
| --- | --- |
| `src/bin` | The `leet` command and `ai-usage` |
| `src/blocks` | Notes, git, attach, resume, agents, settings, themes: Python, nothing to install |
| `src/ghostty` | Ghostty's settings, the shader that draws the moving parts, wallpapers and the programs that draw them |
| `src/mac` | The Mac helper and the floating agents panel, in Swift |
| `src/linux` | The tmux version |
| `src/claude-mod` | Cards and buttons for Claude Code |

## License

[MIT](LICENSE), the wallpapers too: use it, change it, share it, and keep John Leet's name on it.
