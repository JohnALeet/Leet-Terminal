<h1 align="center">Leet Terminal</h1>

<p align="center"><b>Every AI, every project, one terminal. Never lose your place again.</b></p>

![Leet Terminal: your projects, a chat, a living text box and the tool bar](docs/hero.jpg)

<p align="center"><a href="#features"><b>Features</b></a> · <a href="#install"><b>Install</b></a> · <a href="#what-works-where">What works where</a> · <a href="#help">Help</a></p>

Leet Terminal opens on your projects: what each one is, where you stopped, and what comes next. One click and you are back in.
It works with Claude Code, Kiro, Gemini, Codex and others, on top of the free [Ghostty](https://ghostty.org) terminal.
No account, no tracking.

## Features

- **Start where you left off.** A new terminal opens on your projects: what each one is, where you stopped, and what comes next. Click one to go back in.
- **Every AI agent in one place.** See them all, go to the one that needs you, reply, rename or stop it, and get a Mac notification when one is waiting.
- **Never lose a chat.** Open any recent chat in its own tab, search everything said in every chat, and get back a chat that was cut off, with your unsent words.
- **See what an AI did, and undo it.** `leet summary`, `leet review` and `leet undo`. `leet tests on` runs your tests each time an AI finishes.
- **Help when a command fails.** `why` (or `Cmd Shift E`) explains the last error.
- **Your look, if you want it.** Themes, wallpapers, a tool bar with blocks for files, git, notes and web pages, and text box effects. New installs start calm, with the light standing still: `leet toggle motion` turns it on.

That's the main set. **[Every feature and its keys](docs/FEATURES.md)** has the full list.

![Six of the text box effects, moving](docs/effects.gif)

<img src="docs/bar.gif" alt="The tool bar in six looks, moving" width="700">

![Some of the wallpapers, all drawn for this project](docs/wallpapers.jpg)

<sub>The top picture is an illustration, put together from the program's own drawings. The projects in it are invented.</sub>

## Install

<details>
<summary><b>Mac</b> (macOS 14 or newer, about 10 minutes)</summary>

1. Install [Homebrew](https://brew.sh), and paste the lines it prints under "Next steps".
2. In Terminal:

   ```sh
   xcode-select --install
   brew install --cask ghostty font-hack-nerd-font
   brew install fzf zoxide atuin
   brew install node btop yazi        # optional: the web, sysinfo and files blocks
   git clone --depth 1 https://github.com/JohnALeet/Leet-Terminal.git
   cd Leet-Terminal
   ./install.sh
   ```

3. Optional: `./install.sh --moving` also downloads the moving wallpapers (about 60 MB). Without them the wallpapers stand still.
4. Quit Ghostty if it is open, then open **Leet Terminal** from Applications. Say yes when macOS asks about *Accessibility*: the close buttons, the Tools button and the tab menu need it.

**The Leet Terminal app** is a copy of Ghostty with its own name and icon, made by the installer; Ghostty.app stays as it is. It keeps itself up to date: once a day Homebrew checks for a newer Ghostty, and when there is one, or when you change the icon, the app is made again. If it's open, that waits until you quit it, and a notification says so. If you installed Ghostty without Homebrew, run `brew install --cask --adopt ghostty` once so it can be updated.

- Change the icon: replace `~/.config/ghostty/leet-icon.png` (1024 x 1024). The app picks it up within the hour.
- Update now: `leet-app-update --now`. What it did is in `~/Library/Logs/leet-app-update.log`.

</details>

<details>
<summary><b>Linux</b></summary>

1. Install [Ghostty](https://ghostty.org/docs/install/binary). Other terminals work too, with fewer looks.
2. On Ubuntu or Debian:

   ```sh
   sudo apt update
   sudo apt install -y git python3 tmux btop nodejs
   git clone --depth 1 https://github.com/JohnALeet/Leet-Terminal.git
   cd Leet-Terminal
   ./install.sh
   ```

3. Close the terminal and open it again. Many `Cmd` keys are `Alt` here.

</details>

<details>
<summary><b>Windows</b> (runs in Ubuntu, inside Windows)</summary>

1. Right-click Start, choose **Terminal (Admin)**, type `wsl --install -d Ubuntu`, and restart if it asks.
2. Open **Ubuntu** from the Start menu and run the commands under Linux, step 2.
3. Close Ubuntu and open it again. For a plain shell, type `LEET_PLAIN=1 bash`.
4. To make it what Windows Terminal opens: press `Ctrl ,`, add a profile with this command line, and choose it as the default under **Startup**.

   ```
   wsl.exe -d Ubuntu --cd ~ -- bash -lc "~/.local/bin/leet-shell"
   ```

If icons show as squares, install the Hack font from [nerdfonts.com](https://www.nerdfonts.com) and choose it in the terminal's settings.

</details>

<details>
<summary><b>Android</b> (the commands, not the full look)</summary>

1. Install **Termux** from [F-Droid](https://f-droid.org/packages/com.termux/). The one in the Play Store is different.
2. In Termux:

   ```sh
   pkg update
   pkg install -y git python
   git clone --depth 1 https://github.com/JohnALeet/Leet-Terminal.git
   cd Leet-Terminal
   ./install.sh
   ```

3. Close Termux, open it again, and type `notes`.

</details>

<details>
<summary><b>iPhone or iPad</b> (connects to your computer)</summary>

1. Turn on SSH. On a Mac: **System Settings → General → Sharing → Remote Login**. On Linux: `sudo apt install -y openssh-server`.
2. Put [Tailscale](https://tailscale.com/download) on both, signed in to the same account.
3. In an SSH app such as Termius or Blink, add your computer's Tailscale name, your user name and your password.
4. Connect, then type `notes`, `agents` or `claude`. On a Linux computer, `leet-shell` gives the tool bar too.

</details>

**Update:** `git pull`, then `./install.sh`. **Turn it off:** `./uninstall.sh`. Your notes and files stay, and anything the installer replaces is kept in `~/.leet-terminal-backup`.

## What works where

| | Mac | Linux | Windows | Android | iPhone |
| --- | --- | --- | --- | --- | --- |
| Notes, git, attach, resume, agents | yes | yes | yes | yes | yes |
| Tool bar and blocks | yes | yes | yes | no | small |
| Project cards on the start page | yes | not yet | not yet | no | no |
| Themes and wallpapers | yes | in Ghostty | colours only | no | no |
| Text box effects | yes | in Ghostty | no | no | no |
| Moving borders, floating agents panel | yes | no | no | no | no |

| | Claude Code | Kiro | Codex, Gemini and others |
| --- | --- | --- | --- |
| Recent chats | yes | yes | Codex and Gemini |
| Attach, text box | yes | yes | Gemini; others not all tried |
| Agents: see, go to, tell, stop | yes | yes | yes |
| Agents: what it is doing, files changed | yes | no | no |
| Cards and prompt buttons | yes | no | no |

The installer was tested on a Mac, Ubuntu 24.04, Debian 12, and Ubuntu inside Windows 11. An iPhone connection and a second person's Mac are not yet tried.

**Next:** cards and prompt buttons for every AI, and the same look on every computer.

## Help

`leet check` finds most problems and says what to do.

| What you see | What to do |
| --- | --- |
| `command not found: leet` | Open a new terminal |
| Squares for icons | `brew install --cask font-hack-nerd-font`, then reopen Ghostty |
| No close buttons or tab menu | System Settings → Privacy & Security → Accessibility → turn on Leet Terminal (or Ghostty), then reopen it |
| Leet Terminal didn't update | `leet-app-update --now`, then read `~/Library/Logs/leet-app-update.log` |
| "Skipped: install Apple's command line tools" | `xcode-select --install`, then `./install.sh` again |
| Slow or warm | `leet fast on` |

<details>
<summary><b>More than one computer</b></summary>

On the one that leads, list the others in `~/.config/ghostty/leet-computers`. You must be able to reach them with `ssh` without a password.

```
# name   | ssh name | kind: mac, linux, wsl, windows or phone
laptop   | laptop   | mac
desktop  | desktop  | wsl
```

`leet update --dry` shows what would change. `leet update back laptop` and `leet update look back laptop` undo an update.

</details>

**Privacy:** nothing is sent to the makers of Leet Terminal. Notes and the chat search index stay on your computers.
Some features send short pieces of your chats, or of what is on the screen, to an AI you already use, which counts toward your limit with it:
the cards, the project notes on the start page and suggested replies (`leet context ai-off` stops these), and Today, Summary and `why`, which ask when you use them.

**Editing Claude prompts:** *Edit* and *Delete* change the conversation. They do not undo changes to your files.

## License

[MIT](LICENSE), the wallpapers too: use it, change it, share it, and keep John Leet's name on it.
