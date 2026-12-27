# Leet Terminal

A friendlier terminal for working with AI. It shows you where you left off, what every AI agent is doing,
and what needs you, and it looks good while it does it.

It works with Claude Code, Kiro, Gemini, Codex and others, and is built on the free
[Ghostty](https://ghostty.org) terminal. By John Leet.

**[Install on a Mac](#install-on-a-mac)** · [Linux](#install-on-linux) · [Windows](#install-on-windows) · [Android](#install-on-android) · [iPhone](#use-it-from-an-iphone-or-ipad)

![Sixteen of the text box effects](docs/effects.jpg)

## What stands out

- **Pick up where you left off.** A new terminal opens with your recent chats, from any AI. Point at one to read what the
  project is, where you stopped, what is next and why it matters.
- **Nothing gets lost.** If a chat is cut off, `leet recover` brings it back, with the words you had not sent yet.
- **One page for every agent.** See who is working, who is finished and who needs you. Reply, rename, stop or switch AI right there.
- **See what an AI changed, and undo it.** `leet review` shows the changes. `leet undo` puts them back.
- **A Today page.** What got done, where each project stands and what to do next. Ideas go on a list while the AI works.
- **Attach anything.** Click the paperclip in the text box, then search by file name or by words inside the file.
- **A text box that is alive.** 217 effects, from candles to tsunamis to mushroom forests. Each terminal gets its own, matched to its wallpaper.
- **Colours that follow the wallpaper.** Moving pixel-art wallpapers change by themselves, and the whole colour scheme follows.
- **Plain explanations.** In Claude Code, point at a command to see what it is, what caused it, what it affects and why that matters.
- **It looks after itself.** `leet check` tests every button and key. `leet update` brings your other computers up to date, with a way back.

![Some of the wallpapers, all drawn for this project](docs/wallpapers.jpg)

## What works where

| | Mac | Linux | Windows | Android | iPhone |
| --- | --- | --- | --- | --- | --- |
| **How** | Ghostty | Ghostty and tmux | Ubuntu inside Windows | Termux | an SSH app, into your computer |
| Notes, git, attach, resume, agents commands | yes | yes | yes | yes | yes |
| Tool bar and blocks side by side | yes | yes | yes | no | yes, small |
| Recent chats as windows on the start page | yes | not yet | not yet | no | no |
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

You should now see your recent chats and a list of tools. If you don't, type `leet check`: it says what is wrong and what to do.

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

**4.** Close Ghostty and open it again. No Ghostty? Any terminal works: type `leet-shell`.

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

**4.** Close that window, open **Ubuntu** again, and type `leet-shell`.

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
| Open a recent chat | Click its window |
| Get a cut off chat back | `leet recover` |
| Show or hide the tools | The button at the top right, or `Cmd B` |
| Find anything | `Cmd P` |
| Attach a file or picture | Click the paperclip in the text box, or `Cmd U` |
| See every AI agent | `leet agents` |
| See your day, and what is next | `Cmd Shift Y` |
| Keep an idea for later | `leet ask "the idea"` |
| Quieter or brighter text box | `Cmd Opt -` or `Cmd Opt =` |
| Choose the text box effect | `leet textbox effect tsunami`, or `surprise`, or `none` |
| One kind of wallpaper | `leet kind mining` |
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
