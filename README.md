# Leet Terminal

A friendlier terminal for working with AI. You get your recent chats as little windows, a bar of
tool buttons, themes, a text box you can see, and one place to watch every AI agent at work.

It is built on the free [Ghostty](https://ghostty.org) terminal. By John Leet.

![New terminal: recent chats, then the tools](docs/start.png)

## What works where

| | Mac | Linux | Windows | Android | iPhone |
| --- | --- | --- | --- | --- | --- |
| **How** | Ghostty | Ghostty and tmux | Ubuntu inside Windows | Termux | an SSH app, into your computer |
| Notes, git, attach, resume, agents commands | yes | yes | yes | yes | yes |
| Tool bar and blocks side by side | yes | yes | yes | no | yes, small |
| Recent chats as windows on the start page | yes | not yet | not yet | no | no |
| Pixel, Clean and Leet themes, wallpapers | yes | colours only | colours only | no | no |
| Moving borders, shimmer, box around your text | yes | no | no | no | no |
| Agents panel that floats over every window | yes | no | no | no | no |

| | Claude Code | Kiro | Codex, Gemini and others |
| --- | --- | --- | --- |
| Recent chats | yes | yes | Codex and Gemini: yes. Others: not yet |
| Attach arrow, text box | yes | yes | Gemini: yes. Others: not yet |
| Agents: is it working, go to it, tell it, stop it | yes | yes | yes |
| Agents: what it is doing, helpers, files changed | yes | no | no |
| Cards on hover, Stop / Steer / Edit / Delete buttons | yes | no | no |

On Linux and Windows, dark themes look right; light ones are not finished.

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
brew install node btop yazi fzf zoxide atuin gh
```

If the first line says the tools are already installed, that is fine.

**4. Get Leet Terminal and install it:**

```sh
gh auth login
gh repo clone JohnALeet/Leet-Terminal
cd Leet-Terminal
./install.sh
```

**5. Quit Ghostty if it is open, then open Ghostty.** macOS asks to let it use *Accessibility*.
Say yes: the close buttons, the Tools button and the tab menu need it.

You should now see the page in the picture above. If you don't, go to [Problems](#problems).

**To make it your Mac's default terminal:** in Ghostty's menu, choose **Make Ghostty the Default Terminal**.

## Install on Linux

**1.** Install [Ghostty](https://ghostty.org/docs/install/binary) for your system.

**2.** Install the rest. On Ubuntu or Debian:

```sh
sudo apt update
sudo apt install -y git python3 tmux btop nodejs gh
```

**3.** Get Leet Terminal and install it:

```sh
gh auth login
gh repo clone JohnALeet/Leet-Terminal
cd Leet-Terminal
./install.sh
```

**4.** Close Ghostty and open it again. No Ghostty? Any terminal works: type `wave-shell`.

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
sudo apt install -y git python3 tmux btop nodejs gh
gh auth login
gh repo clone JohnALeet/Leet-Terminal
cd Leet-Terminal
./install.sh
```

**4.** Close that window, open **Ubuntu** again, and type `wave-shell`.

**5. To make it what Windows opens:** in Windows Terminal press `Ctrl ,`, choose **Add a new profile**, and name it
Leet Terminal. As its command line put `wsl.exe -d Ubuntu --cd ~ -- bash -lc "~/.local/bin/wave-shell"`. Save, then under
**Startup** choose it as the default profile. PowerShell stays in the menu beside the tabs.

If icons show as squares, install a font from [nerdfonts.com](https://www.nerdfonts.com) (Hack) in Windows and choose it in the terminal's settings.

Your Windows files are in `/mnt/c/Users/YOUR-NAME`.

## Install on Android

You get the commands (`notes`, `changes`, `attach`, `resume`, `agents`), not the full look.

**1.** Install **Termux** from [F-Droid](https://f-droid.org/packages/com.termux/). The one in the Play Store is different.

**2.** In Termux:

```sh
pkg update
pkg install -y git python gh
gh auth login
gh repo clone JohnALeet/Leet-Terminal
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

**4.** Connect. Type `notes`, `agents` or `claude`. On a Linux computer, `wave-shell` gives the tool bar too.

---

## Using it

| To do this | Do this |
| --- | --- |
| Open a recent chat | Click its window |
| Keep a chat on the start page | Click its ☆. It stays until you click ★ |
| Take a chat off the start page | Click its ×. `wave recent hide` brings all back |
| Pin an older chat | `wave resume`, then **pin to the start list** |
| Show or hide the tools | The **Tools** button at the top right, or `Cmd B` |
| See every AI agent | `wave agents` |
| Keep that over all your windows | `wave agents-panel`. The same again closes it |
| Attach a file or picture | Click the gray arrow, or `Cmd U` |
| Change the look | `wave theme clean light`, `wave theme leet`, `wave theme auto` |
| Save your look | `wave theme save NAME`, later `wave theme NAME` |
| Change anything else | `wave settings` |
| See every command | `wave help` |

`Cmd` shortcuts are for the Mac. On Linux the same keys use `Alt`.

![The Silk wallpapers](docs/silk.jpg)

These come with the Clean theme.

**In Claude Code** you also get cards when you point at a prompt, a file or a command, and buttons under your last prompt.
*Edit* and *Delete* change the conversation. They do not undo changes to your files.

**The agents list** shows each agent, which AI and model it is, what it is doing, and what waits for you.
You can go to it, tell it something, stop it, or change its model. A helper is directed through the chat that
started it. For AIs other than Claude, "working" is a guess from how busy the program is.

## What has been tested

The installer: on a Mac, on Ubuntu 24.04 and Debian 12, and on Ubuntu inside Windows 11.
Not yet tried: a real Android phone, an iPhone connection, and the full look in Ghostty on Linux.

## Privacy

- Nothing is sent to the makers of Leet Terminal. There is no account and no tracking.
- Your notes are plain files in `~/Notes`.
- In Claude Code, the cards can ask Claude for short explanations, which uses a little of your own Claude allowance.
  Turn that off with `wave context ai-off`.

## Problems

| What you see | What to do |
| --- | --- |
| `command not found: wave` | Close the terminal and open a new one |
| Squares or question marks for icons | `brew install --cask font-hack-nerd-font`, then reopen Ghostty |
| No close buttons, Tools button or tab menu | System Settings → Privacy & Security → Accessibility → turn on Ghostty, then reopen it |
| "Skipped: install Apple's command line tools" | `xcode-select --install`, then `./install.sh` again |
| Slow or warm | `wave theme clean`: it has no moving wallpaper |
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
| `src/bin` | The `wave` command and `ai-usage` |
| `src/blocks` | Notes, git, attach, resume, agents, settings, themes: Python, nothing to install |
| `src/ghostty` | Ghostty's settings, the shader that draws the moving parts, wallpapers and the programs that draw them |
| `src/mac` | The Mac helper and the floating agents panel, in Swift |
| `src/linux` | The tmux version |
| `src/claude-mod` | Cards and buttons for Claude Code |
