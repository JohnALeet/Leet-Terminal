# Every feature

The full set is on the Mac. See [what works where](INSTALL.md#what-works-where) for the rest.

**Projects and chats**

| Feature | How |
| --- | --- |
| Start page with a card for each project, or that project's chats | Open a terminal |
| Back to the main menu, from anywhere | **‹ Menu** in the title bar, **menu** on the tool bar, `Cmd Shift M`, or `leet back` |
| The main menu's buttons keep working after you type commands | Click one |
| Go on with your last chat | **Continue** on the start page, or `leet continue` |
| Go back into a chat, in its own tab | `resume`, or `leet last` for the latest |
| Copy a Claude chat into a new tab | `! leet chat`, inside the chat |
| Get back a chat that was cut off, with your unsent words | `leet recover` |
| Search everything said in every chat | `leet search WORDS` |
| Find chats, projects, files, notes and commands | `Cmd P` |
| Your day: done, open and next | `Cmd Shift Y` |
| Open a project with its layout | `leet projects` |
| Keep an idea for later, and see the list | `leet ask "the idea"`, `leet requests` |
| Saved prompts | `leet prompts` |
| Jobs that Claude does one at a time, when your limit has room. It may change files in that project, unless you choose *look only* | `Cmd Opt Y`, or `leet queue` |

**Working with AI**

| Feature | How |
| --- | --- |
| See every agent: go to it, reply, rename it, stop it, change its AI | `leet agents` |
| The same in a panel that floats over every window | `leet agents-panel` |
| Go to the chat that needs you, with a Mac notification | `Cmd Shift I` |
| What an AI did, what it changed, and put that back | `leet summary`, `leet review`, `leet undo` |
| Run the project's tests each time an AI finishes | `leet tests on` |
| Every command, inside Claude too: type `/leet`, and more letters to narrow it. `/leet-today` runs `leet today` | `/leet` |
| Explain the command that just failed | `why`, or `Cmd Shift E` |
| Pass a chat to another AI | `leet handover` |
| Claude's session, week and context use, when you would reach a limit, and when the battery will be empty | Under each Claude prompt, or `leet usage` |
| Claude Code: cards that explain prompts, files and commands | Point at one |
| Claude Code: Stop, Steer, Go on, Edit and Delete | Under your last prompt |

**Tool bar and blocks**

| Feature | How |
| --- | --- |
| Show or hide the tool bar | `Cmd B` |
| Blocks: AI, files, web, notes, git, computers, system info, processes, usage, terminal, settings | Click a button |
| Web pages inside the terminal (Chrome, Brave, Edge or Chromium) | `leet web ADDRESS` |
| Move the buttons, or put them on other pages | Drag them |
| Choose where each block opens, how big, and lock it there | `leet layout` |
| Split, magnify or close a block | `Cmd D`, `Cmd M`, `Cmd W` |
| Buttons and a right-click menu for tabs | On the title bar |

**Text box**

| Feature | How |
| --- | --- |
| Attach files, folders, screenshots, the clipboard or a note | The paperclip, `Cmd U`, or drag and drop |
| Select only what you are typing | `Cmd A` |
| Select everything else | Click above the box, then `Cmd A` |
| 229 moving effects, matched to the wallpaper | `leet textbox effect NAME`, `surprise` or `none` |
| Steel only: 13 ready text boxes, or mix a shape and colours yourself | `leet box lamplight`, `leet box shape bevel`, `leet box colour brass`; `Cmd Opt E` for the next |
| Dimmer or brighter effects | `Cmd Opt -`, `Cmd Opt =` |

**Notes**

| Feature | How |
| --- | --- |
| Markdown notes with sections, checkboxes and search, saved as you type | `Cmd J` |
| A note that deletes itself later | **Delete after**, in the note |
| The same notes on your other computers | List them in `~/.config/ghostty/notes-computers` |

**Looks**

| Feature | How |
| --- | --- |
| Pixel, Clean, Steel and Leet themes: dark, light, or following the Mac (Leet is always dark) | `leet theme steel light` |
| Try a theme for a minute | `leet theme try steel` |
| Save your own look | `leet theme save NAME` |
| 20 wallpapers in four themes, and [144 more](INSTALL.md#more-wallpapers) in an add-on. A new one every 2 hours; choose another time in the settings | `Cmd Opt ]` for the next one |
| One kind of wallpaper, such as mining or places | `leet kind mining`, `leet kind places` |
| Terminal colours taken from the wallpaper | `leet scheme auto` |
| 59 effects, 25 borders and 18 colour sets for the tool bar | `leet widgets` |

**Looking after it**

| Feature | How |
| --- | --- |
| Test every button, key, page and computer | `leet check` |
| Every command, with what it does; type on to narrow the list. Works with more words too: `/box lamplight` | `/` at the prompt |
| Show 5 to 10 projects in a new terminal; 9 at first | `leet recent 9` |
| Reload the theme, text box, buttons, bar and menus. Chats and programs go on | `Cmd R`, or `leet reload` |
| Update your other computers, or give them the same look | `leet update`, `leet update look` |
| Reading mode: calmer, without the moving parts | `Cmd Opt R` |
| Change the shortcut keys | Edit `~/.config/ghostty/leet-keys` |
| On a phone: the menu says so when the computer it needs is asleep | Open Termux |
| Shorter lists of tools and settings | `leet menu simple` |
| Every setting, shortcut and command | `leet settings`, `Cmd /`, `leet help` |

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
| Never by itself (otherwise it always does under 20% battery) | `leet fast never` |
| Go back to normal saving, or to the full look | `leet fast normal`, `leet fast off` |
| The question when you unplug a Mac | `leet fast ask on`, `leet fast ask off` |

- The battery and the time it will be empty are next to Claude's session, week and context meters.
- Tool bars in other tabs and windows stand still, and so does everything while you use another app.

## The moving parts

![Six of the text box effects, moving](effects.gif)

<img src="bar.gif" alt="The tool bar in six looks, moving" width="700">

Back to the [README](../README.md).
