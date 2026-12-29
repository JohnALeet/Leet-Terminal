# hover-explain

Point at things in Claude Code and a small card explains them. Click for a panel.

- **A prompt of yours:** what came of it, why that matters, what it changed in the project.
- **A file or folder** (`~/x/y.py`): what it is, when it changed, what is in it. A click looks inside.
- **A highlighted word:** what it is, why it matters here, what you can do with it now.
- **A tool line** ("Ran 2 shell commands"): what was done, why, and whether it worked. Coloured by kind.
- **Suggested action…** in the panel: three next steps from that point. A click puts one in your text box; nothing is sent until you press Return.

- **Under your last prompt:** Stop, Steer (say something while Claude keeps working), Go on, Edit and Delete. Edit and Delete take the chat back to before that prompt; files stay as they are.

- **`/leet`** lists every Leet Terminal command. `/leet-today` runs `leet today`, and so on; the letters you type narrow the list.

## What it sends and costs
After an answer that did something, the prompt, the names of changed files and the reply go to Claude Haiku, through your own Claude account, for the explanations. Suggested actions ask the model you are using. Both count toward your limits. `leet context ai-off` stops the first; everything else is worked out on your computer.

## Off
`leet context buttons-off` hides the buttons under your prompt. For the cards: `/cards`, `leet context off`, or Leet Terminal's settings.
