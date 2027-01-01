# Every feature

The keys here are the Mac's, and **(Mac)** means only there. On Linux and Windows, see [their keys](#keys-on-linux-and-windows) and [what works where](INSTALL.md#what-works-where).

**Projects and chats**

| Feature | How |
| --- | --- |
| Start page with a card for each project, or that project's chats | Open a terminal |
| Back to the main menu, from anywhere | **‹ Menu** in the title bar (Mac), **menu** in a block's top line (Linux, Windows) or on the tool bar, `Cmd Shift M`, or `leet back` |
| The main menu's buttons keep working after you type commands | Click one |
| Go on with your last chat | **Continue** on the start page, or `leet continue` |
| Go back into a chat, in its own tab | `resume`, or `leet last` for the latest |
| Copy a Claude chat into a new tab | `! leet chat`, inside the chat |
| Get back a chat that was cut off, with your unsent words | `leet recover` |
| Search everything said in every chat | `leet search WORDS` |
| Find chats, projects, files, notes and commands | `Cmd P` |
| Your day: done, open and next | `Cmd Shift Y` |
| Open a project with its layout | `leet projects` |
| Make, rename or delete a file or folder in any folder of a project. Deleted things go to the Trash, and **Undo** puts the last one back | **+ New** beside the project in `leet projects`, or **+ New file or folder** above the list. Then **Rename** and **Delete** beside each name |
| Keep an idea for later, and see the list | `leet ask "the idea"`, `leet requests` |
| Saved prompts | `leet prompts` |
| Jobs that Claude does one at a time, when your limit has room. It may change files in that project, unless you choose *look only* | `Cmd Opt Y`, or `leet queue` |

**Working with AI**

| Feature | How |
| --- | --- |
| See every agent, also an AI that works in the background: go to it, reply, rename it, stop it, change its AI | `leet agents` |
| The same in a panel that floats over every window (Mac) | `leet agents-panel` |
| Go to the chat that needs you. On a Mac, a notification tells you | `Cmd Shift I` |
| What an AI did, what it changed, and put that back. It warns you if a copy was finished too late to be sure | `leet summary`, `leet review`, `leet undo` |
| Run the project's tests each time an AI finishes | `leet tests on` |
| Every command, inside Claude too: type `/leet`, and more letters to narrow it. `/leet-today` runs `leet today` | `/leet` |
| Explain the command that just failed | `why`, or `Cmd Shift E` |
| Pass a chat to another AI | `leet handover` |
| If Leet can’t read the project privacy settings, it keeps the file and sends no project text for briefs, handovers, summaries or suggested replies | `leet check` shows which file to restore |
| Claude's session, week and context use, when you would reach a limit, and when the battery will be empty | Under each Claude prompt, or `leet usage` |
| Claude Code: cards that explain prompts, files and commands | Point at one |
| Claude Code: Stop, Steer, Go on, Edit and Delete | Under your last prompt |

**Tool bar and blocks**

| Feature | How |
| --- | --- |
| Show or hide the tool bar (other blocks named `widgets` stay open) | `Cmd B` |
| Blocks: AI, files, web, notes, git, computers, system info, processes, usage, terminal, settings | Click a button |
| Web pages inside the terminal (Chrome, Brave, Edge or Chromium) | `leet web ADDRESS` |
| Move the buttons, or put them on other pages | Drag them |
| Choose where each block opens, how big, and lock it there | `leet layout` |
| Split, magnify or close a block | `Cmd D`, `Cmd M`, `Cmd W` |
| Buttons and a right-click menu for tabs (Mac) | On the title bar |
| Buttons for the menu, a new terminal and the tool bar (Linux, Windows) | **menu**, **+ terminal** and **widgets** in the top line of each block at the top; shorter in a narrow one |
| New tabs open with the tool bar and the blocks you locked | `Cmd T` |

**Text box**

| Feature | How |
| --- | --- |
| Attach files, folders, screenshots, the clipboard or a note | The paperclip, `Cmd U`, or drag and drop |
| Select only what you are typing | `Cmd A` |
| Select everything else (Mac) | Click above the box, then `Cmd A` |
| 229 moving effects, matched to the wallpaper; the Pixel theme keeps to its best 54 (in Ghostty) | `leet textbox effect NAME`, `surprise` or `none` |
| Steel only: 13 ready text boxes, or mix a shape and colours yourself | `leet box lamplight`, `leet box shape bevel`, `leet box colour brass`; `Cmd Opt E` for the next |
| Dimmer or brighter effects | `leet glow down`, `leet glow up`; on a Mac also `Cmd Opt -`, `Cmd Opt =` |

**Notes**

| Feature | How |
| --- | --- |
| Markdown notes with sections, checkboxes and search, saved as you type | `Cmd J` |
| A note that deletes itself later | **Delete after**, in the note |
| The same notes on your other computers | List them in `~/.config/ghostty/notes-computers`. With both ends updated, sync restores a missing main Notes folder from a peer but leaves a note deleted on purpose. |

**Looks**

| Feature | How |
| --- | --- |
| Pixel, Clean, Steel and Leet themes: dark, light, or following the Mac (Leet is always dark) | `leet theme steel light` |
| Try a theme for a minute | `leet theme try steel` |
| Save your own look | `leet theme save NAME` |
| 20 wallpapers in four themes, and [144 more](INSTALL.md#more-wallpapers) in an add-on. On a Mac, a new one every 2 hours, or the time you choose in the settings. On Linux and Windows, when you open a window or change the look | `Cmd Opt ]` for the next one |
| One kind of wallpaper, such as mining or places, in a theme that has that kind (Pixel) | `leet kind mining`, `leet kind places` |
| Terminal colours taken from the wallpaper | `leet scheme auto` |
| 59 effects, 25 borders and 18 colour sets for the tool bar | `leet widgets` |

**Looking after it**

| Feature | How |
| --- | --- |
| Show the installed release | `leet --version` |
| Test every button, key, page and computer. After an update of tmux or Claude it also says which layer broke | `leet check` |
| Every command, with what it does; type on to narrow the list. Works with more words too: `/box lamplight` | `/` at the prompt |
| Show 5 to 10 projects in a new terminal; 9 at first | `leet recent 9` |
| Reload the theme, text box, buttons, bar and menus. Chats and programs go on | `Cmd R`, or `leet reload` |
| Update your other computers, or give them the same look | `leet update`, `leet update look` |
| Reading mode: calmer, without the moving parts | `Cmd Opt R` |
| Change the shortcut keys (Mac) | Edit `~/.config/ghostty/leet-keys` |
| On a phone: the menu says so when the computer it needs is asleep | Open Termux |
| Shorter lists of tools and settings | `leet menu simple` |
| Your keys go on if an extra fails. The tab name starts with ⚠ when an extra is turned off or undo could not copy your files | By itself; `leet check` says what and why |
| Simple mode: skips the key relay. Linux and Windows still use `leet-shell` and tmux. Claude still has undo, alerts and recovery, as it tells Leet itself when you send a prompt. Not there: `Cmd A` for only your words, unsent words back, and dropping files on another computer | `leet toggle simple` |
| Every setting, shortcut and command | `leet settings`, `Cmd /`, `leet help` |

## Keys on Linux and Windows

They work in every terminal, and can't be changed in a file yet. `Alt /` lists them all.

| Keys | What they do |
| --- | --- |
| `Alt P`, `Alt Shift M`, `Alt Shift I` | Find anything, main menu, the chat that needs you |
| `Alt B`, `Alt T`, `Alt N` | Tool bar, new tab, new block |
| `Alt D`, `Alt E`, `Alt M`, `Alt W` | Split right, split down, make a block big, close it |
| `Alt U`, `Alt J`, `Alt G` | Attach, notes, your computers |
| `Alt Shift T`, `Alt Shift S`, `Alt Shift R` | Today, summary, what an AI changed |
| `Alt R`, `Ctrl Alt Y`, `Ctrl Alt R` | Reload, job queue, reading mode |
| `Ctrl Alt ]`, `Ctrl Alt Q`, `Ctrl Alt K` | Next wallpaper, keep this one, next kind |

An AI you start at the prompt (`claude`, `codex`, `gemini` and others) runs inside Leet's helper, a small program that passes your keys on; its extras share one second per batch of keys. If time runs out, your keys go on. `leet check` records the stall. A second stall in the same extra within ten minutes turns it off for the chat. An exception turns it off at once. Loading at startup has a longer limit. Before sending a prompt, undo can take another two seconds to copy the files. Unsent words come back, changes can be undone, and you hear when it needs you. Local Claude reports prompts through its hooks in both modes. Until those hooks run, the helper reads the text box instead. Simple mode has no fallback; `leet check` reports missing hooks. `NO_WRAP=1 claude` starts it without.

On a Mac, the shortcuts, the wallpaper and the buttons on the windows are three small programs. If the wallpaper or the buttons fail, they start again by themselves, and your shortcuts go on.

## Pictures

![The Clean theme, light and dark](looks.jpg)

![The 13 text boxes of the Steel theme, dark and light](boxes.jpg)

<sub>The pictures are illustrations, and the projects in them are invented.</sub>

## Battery

![Graphics power: 1.4 W with everything moving, 0.1 W with leet fast on, 0.07 W with leet fast max](battery.jpg)

<sub>Measured on one MacBook Air (M4) with seven tool bars open. Your numbers will differ.</sub>

| Feature | How |
| --- | --- |
| Save power now, or as much as possible | `leet fast on`, `leet fast max` |
| Save power whenever you unplug (Mac) | `leet fast battery`, or `leet fast max battery` for the most |
| Never by itself (otherwise a Mac always does under 20% battery) | `leet fast never` |
| Go back to normal saving, or to the full look | `leet fast normal`, `leet fast off` |
| The question when you unplug a Mac | `leet fast ask on`, `leet fast ask off` |

- The battery and the time it will be empty are next to Claude's session, week and context meters.
- On a Mac, tool bars in other tabs and windows stand still, and so does everything while you use another app.

## The moving parts

![Six of the text box effects, moving](effects.gif)

<img src="bar.gif" alt="The tool bar in six looks, moving" width="700">

Back to the [README](../README.md).
