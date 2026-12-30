# Install

[Mac](#mac) · [Linux](#linux) · [Windows](#windows) · [Android](#android) · [iPhone or iPad](#iphone-or-ipad) · [More wallpapers](#more-wallpapers) · [More than one computer](#more-than-one-computer) · [What works where](#what-works-where)

## Mac

macOS 14 or newer, about 10 minutes.

1. Install [Homebrew](https://brew.sh), and paste the lines it prints under "Next steps".
2. In Terminal:

   ```sh
   xcode-select --install
   brew install --cask ghostty font-hack-nerd-font
   brew install node btop yazi fzf zoxide atuin   # optional: web, sysinfo and files blocks, and smarter history
   git clone --depth 1 https://github.com/JohnALeet/Leet-Terminal.git
   cd Leet-Terminal
   ./install.sh
   ```

3. Optional: [more wallpapers](#more-wallpapers).
4. Quit and reopen Ghostty. Say yes if macOS asks about *Accessibility*: the close buttons, the Tools button and the tab menu need it.

Ghostty's Dock icon becomes the Leet Terminal icon. To use your own, replace `~/.config/ghostty/leet-icon.png` (1024 x 1024) and run `./install.sh` again. Ghostty updates itself as usual.

## Linux

1. Install [Ghostty](https://ghostty.org/docs/install/binary). Leet Terminal is made for it. Other terminals work too, with fewer looks. Web pages in a block also need Chrome, Chromium, Brave or Edge.
2. On Ubuntu or Debian:

   ```sh
   sudo apt update
   sudo apt install -y git python3 tmux btop nodejs file
   git clone --depth 1 https://github.com/JohnALeet/Leet-Terminal.git
   cd Leet-Terminal
   ./install.sh
   ```

3. Close the terminal and open it again. Many `Cmd` keys are `Alt` here.

## Windows

Runs in Ubuntu, inside Windows. For the full look, with wallpapers and web pages in blocks, install [Ghostty](https://ghostty.org/docs/install/binary) in that Ubuntu and start it with `ghostty`. Or use Windows Terminal, with plain colours:

1. Right-click Start, choose **Terminal (Admin)**, type `wsl --install -d Ubuntu`, and restart if it asks.
2. Open **Ubuntu** from the Start menu and run the commands under Linux, step 2.
3. Close every Windows Terminal window and open it again. Click the small arrow beside **+** and choose **Leet Terminal**.
4. To open it every time: press `Ctrl ,`, and under **Startup** choose **Leet Terminal** as the default profile.

The installer adds that profile and its font (Hack Nerd Font, 18 MB) for your Windows account. Your other profiles stay as they are.

- **Attach a file:** `Alt U`, the **attach** button, or drag it into the window.
- **Update:** `cd ~/Leet-Terminal && git pull && ./install.sh`, then close and reopen Windows Terminal.
- **A plain shell:** type `LEET_PLAIN=1 bash`.
- **Keys:** `Alt /` lists them. `Alt E` splits down, because Windows Terminal keeps `Alt Shift D` for itself.
- **Not in Windows Terminal:** wallpapers and moving effects (it shows plain colours). Web pages open in your normal browser.

## Android

The commands, not the full look.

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

## iPhone or iPad

Connects to your computer.

1. Turn on SSH. On a Mac: **System Settings → General → Sharing → Remote Login**. On Linux: `sudo apt install -y openssh-server`.
2. Put [Tailscale](https://tailscale.com/download) on both, signed in to the same account.
3. In an SSH app such as Termius or Blink, add your computer's Tailscale name, your user name and your password.
4. Connect, then type `notes`, `agents` or `claude`. On a Linux computer, `leet-shell` gives the tool bar too.

## More wallpapers

The package has 20. The add-on has 144 more, all drawn for this project. In the `Leet-Terminal` folder:

| Command | What you get | Download |
| --- | --- | --- |
| `./install.sh --wallpapers` | The 144 wallpapers, standing still | 7 MB |
| `./install.sh --moving` | The same, and the moving versions (they move on a Mac) | 80 MB |

- Run it again whenever you like. Lines you changed in the lists of wallpapers stay as they are, and one you took out stays out.
- To take a wallpaper out, delete its line in `~/.config/ghostty/backgrounds/pictures.txt` (or `pictures-clean-dark.txt`, `pictures-clean-light.txt`, `pictures-steel-dark.txt`, `pictures-steel-light.txt`, `pictures-leet.txt`).
- For movement, also turn it on: `leet toggle motion`.

![8 of the wallpapers in the package, and 12 of the 144 in the add-on](wallpapers.jpg)

## More than one computer

On the one that leads, list the others in `~/.config/ghostty/leet-computers`. You must be able to reach them with `ssh` without a password.

```
# name   | ssh name | kind: mac, linux, wsl, windows or phone
laptop   | laptop   | mac
desktop  | desktop  | wsl
```

`leet update --dry` shows what would change. `leet update back laptop` and `leet update look back laptop` undo an update.

When a phone is on the list, its menu says so if the computer it needs is asleep.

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

## Common problems

`leet check` finds most of them and says what to do.

| What you see | What to do |
| --- | --- |
| `command not found: leet` | Open a new terminal |
| Squares for icons | `brew install --cask font-hack-nerd-font`, then reopen Ghostty |
| No close buttons or tab menu | System Settings → Privacy & Security → Accessibility → turn on Ghostty, then reopen it |
| "Skipped: install Apple's command line tools" | `xcode-select --install`, then `./install.sh` again |
| Slow, warm, or a short battery life | `leet fast on`, or `leet fast max` |
| *Edit* and *Delete* in Claude | They change the conversation, not your files |

Back to the [README](../README.md).
