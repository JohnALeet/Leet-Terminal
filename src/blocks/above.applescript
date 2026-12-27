-- Selects everything in a Ghostty terminal except its last rows: above.applescript TTY ROWS
on run argv
  tell application id "com.mitchellh.ghostty"
    repeat with x in terminals
      if (tty of x) is (item 1 of argv) then
        perform action "select_all" on x
        repeat ((item 2 of argv) as integer) times
          perform action "adjust_selection:up" on x
        end repeat
        perform action "adjust_selection:end_of_line" on x
        perform action "copy_to_clipboard" on x
        return
      end if
    end repeat
  end tell
end run
