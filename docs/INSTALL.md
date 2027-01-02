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

In the Dock, Ghostty gets the Leet Terminal icon. On Linux it gets it in the menu and the dock, and in Windows Terminal the Leet Terminal profile has it. To use your own on a Mac, replace `~/.config/ghostty/leet-icon.png` (1024 x 1024) and run `./install.sh` again. Ghostty updates itself as usual.

## Linux

1. Install [Ghostty](https://ghostty.org/docs/install/binary). Leet Terminal is made for it. Other terminals work too, with fewer looks. Web pages in a block also need Chrome, Chromium, Brave or Edge.
2. On Ubuntu 24.04 or newer, or another Linux with tmux 3.4 or newer (`tmux -V`):

   ```sh
   sudo apt update
   sudo apt install -y git python3 tmux btop nodejs file
   git clone --depth 1 https://github.com/JohnALeet/Leet-Terminal.git
   cd Leet-Terminal
   ./install.sh
   ```

3. Close the terminal and open it again. Many `Cmd` keys are `Alt` here: see [the list](FEATURES.md#keys-on-linux-and-windows).

- **zsh:** it starts from zsh too. The blocks themselves run bash.
- **VS Code:** it doesn't start by itself in the terminal there. Type `leet-shell`.
- **A plain shell:** `LEET_PLAIN=1 bash`, or `LEET_PLAIN=1 zsh`.

## Windows

Runs in Ubuntu, inside Windows. For the full look, with wallpapers and web pages in blocks, install [Ghostty](https://ghostty.org/docs/install/binary) in that Ubuntu and start it with `ghostty`. Or use Windows Terminal:

1. Right-click Start, choose **Terminal (Admin)**, type `wsl --install -d Ubuntu`, and restart if it asks.
2. Open **Ubuntu** from the Start menu and run the commands under Linux, step 2.
3. Close every Windows Terminal window and open it again. Click the small arrow beside **+** and choose **Leet Terminal**.
4. To open it every time: press `Ctrl ,`, and under **Startup** choose **Leet Terminal** as the default profile.

The installer adds that profile and its font (Hack Nerd Font, 18 MB) for your Windows account. Your other profiles stay as they are.

- **Attach a file:** `Alt U`, the **attach** button, or drag it into the window.
- **Update:** `cd ~/Leet-Terminal && git pull && ./install.sh`, then close and reopen Windows Terminal.
- **Keys:** `Alt /` lists them. `Alt E` splits down, because Windows Terminal keeps `Alt Shift D` for itself.
- **Windows Terminal shows less than Ghostty:** the wallpaper is a still picture, and each new window gets the newest one. There are no text box effects or moving wallpapers. Web pages open in your normal browser.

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

`leet update --dry` shows what would change. For Windows, write `wsl`. Update a phone on the phone itself: `git pull`, then `./install.sh`. `leet update back laptop` and `leet update look back laptop` undo an update.

## What works where

| | Mac | Linux, in Ghostty | Linux, in another terminal | Windows Terminal | Android | iPhone |
| --- | --- | --- | --- | --- | --- | --- |
| Notes, git, attach, resume, agents | yes | yes | yes | yes | yes | yes |
| Tool bar and blocks | yes | yes | yes | yes | no | small |
| Project cards on the start page | yes | yes | yes | yes | no | no |
| Shortcut keys | `Cmd` | `Alt` | `Alt` | `Alt` | no | no |
| Buttons in a block's top line | title bar | yes | yes | yes | no | yes |
| Theme colours | yes | yes | yes | yes | no | no |
| Wallpapers | yes, also moving | yes | no | still picture | no | no |
| Text box effects | yes | yes | no | no | no | no |
| Web pages in a block | yes | yes | in your browser | in your browser | no | no |
| Changes wallpaper by itself | every 2 hours | when you open a window | no | when it is opened again | no | no |
| Moving borders, floating agents panel, tab menu | yes | no | no | no | no | no |

| | Claude Code | Kiro | Codex, Gemini and others |
| --- | --- | --- | --- |
| Recent chats | yes | yes | Codex and Gemini |
| Attach, text box | yes | yes | Gemini; others not all tried |
| Agents: see, go to, tell, stop | yes | yes | yes |
| Agents: what it is doing, files changed | yes | no | no |
| Cards and prompt buttons | yes | no | no |

The installer was tested on a Mac, Ubuntu 24.04, and Ubuntu inside Windows 11. An iPhone connection and a second person's Mac are not yet tried.

## Common problems

`leet check` finds most of them and says what to do.

| What you see | What to do |
| --- | --- |
| `command not found: leet` | Open a new terminal |
| Squares for icons | Mac: `brew install --cask font-hack-nerd-font`, then reopen Ghostty. Linux: install Hack from [nerdfonts.com](https://www.nerdfonts.com) and choose it in your terminal. Windows: run `./install.sh` again |
| No close buttons or tab menu (Mac) | System Settings → Privacy & Security → Accessibility → turn on Ghostty, then reopen it |
| Tool bar or blocks missing in VS Code | Type `leet-shell` |
| "Skipped: install Apple's command line tools" | `xcode-select --install`, then `./install.sh` again |
| Slow, warm, or a short battery life | `leet fast on`, or `leet fast max` |
| Keys or clicks go wrong and you can't tell why | `leet check` tries each layer by itself and names the faulty one. To leave one out: `leet toggle simple` for AIs, or once `NO_WRAP=1 claude`, or on Linux and Windows `LEET_PLAIN=1 bash` |
| *Edit* and *Delete* in Claude | They change the conversation, not your files |

## Changing the code

`python3 tests/run.py` runs every test, in pretend terminals with pretend home folders: your own files aren't touched. With words behind it, only the tests with those words in their name, such as `python3 tests/run.py toolbar`. Run it before and after a change.
`src/bin/leet` reads the command; `src/blocks` has the rest: `tabs.py` (blocks), `looks.py` (themes, wallpapers), `toolbar.py` (the bar: its pages and the mouse) and `toolbar_draw.py` (how its buttons look), `wrap.py` (starts an AI), `relay.py` (passes its keys on, and nothing else), `extras.py` (the text box), `beside.py` (undo, status and alerts for Claude, started by Claude itself), `watch.py` (the same for other AIs, and if Claude can't), `moments.py` (what those two do when a prompt is sent or an AI is done), `probe.py` (tries the layers). `base.py` is the only one that reads and writes your settings, and `themes.py` the looks and private words of your projects.
On Linux and Windows `src/linux/leet-shell` passes your keys to tmux, and nothing else; `src/linux/tmux.conf` has the keys and the look; `shell.py`, `clicks.py` and `startpage.py` in `src/blocks` are the extras around it.
Every page you can click is a file of its own, such as `git.py`, `settings.py` or `find.py`; `blocks.py` has the list and opens one. What they share: `page.py` (what every page has), `ui.py` (drawing, keys, questions), `programs.py` (run something, open a tab), `opener.py` (the block a page came from), `projects.py`, `saved.py` (Claude's chats), `recent_sessions.py` (the last chats of every AI) and `disk.py` (files and folders). Two big pages are divided: `agents.py` finds the AIs, `agents_page.py` is the page and `agents_markdown.py` shows their answers; `notes.py` keeps the notes, `note_markdown.py` shows them and `note_editor.py` edits them.
GitHub runs the same tests on Linux and macOS after every push, and `main` only takes a commit that passed both. So push to a branch first, and to `main` when it is green:

```sh
git push origin HEAD:try                       # the tests start
gh run watch                                   # wait until both are green
git push origin HEAD:main                      # the same commit
```

Back to the [README](../README.md).
