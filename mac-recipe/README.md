# mac-recipe: open a sample in TextEdit, then check it is there

One command opens a unique temporary text file of its own in TextEdit, in the background, and then checks through Accessibility that a window for that file is open and its text contains the exact marker line. The check reads app state. It does not trust the return value of the open call and does not read the file back as proof.

Everything is plain Swift (no packages). macOS only.

## Run it

Offline tests (no app is opened, no permission is needed):

```sh
sh mac-recipe/check.sh
```

One live run:

```sh
sh mac-recipe/live-check.sh            # fresh id
sh mac-recipe/live-check.sh myid12345  # same id again: no second open
```

The live run needs Accessibility permission for the terminal app that starts it (System Settings > Privacy & Security > Accessibility). The recipe never asks for it. Without it the answer is `unverified`, never `verified`.

## Commands

```text
dotdive-mac-recipe run [--id ID]     open a fresh sample in TextEdit, then verify
dotdive-mac-recipe verify --id ID    verify only; never opens
dotdive-mac-recipe plan [--id ID]    print marker and path; no side effects
```

The only input is `ID`: 8 to 32 characters of `a-z0-9`. No path, file, app name or command is accepted. The sample lives at `$TMPDIR/dotdive-mac-recipe/dotdive-sample-<id>.txt` (mode 0600) and holds the line `DOTDIVE-SAMPLE-<id>`.

Output is one JSON object. Exit code: `0` verified, `2` unverified, `64` bad usage, `1` internal error.

```json
{"app":"com.apple.TextEdit","file":"/…/dotdive-sample-<id>.txt","id":"<id>","marker":"DOTDIVE-SAMPLE-<id>","matched_by":"document","open_attempted_now":true,"open_callback":"ok","reason":"marker_visible_in_textedit","replay":false,"status":"verified"}
```

## What `verified` means

All of these held when the check ran:

1. Accessibility is granted to the calling process (checked without a prompt).
2. A TextEdit window exists whose AXDocument is exactly our file. There is no match by title: a title can be shared by another document.
3. That window reports minimized = false. An unknown state is not enough.
4. Its text area contains the marker as an exact line.

Reasons for `unverified` include `accessibility_not_granted`, `textedit_not_running`, `no_windows_visible_to_ax`, `document_window_not_found`, `window_minimized`, `minimized_state_unknown`, `marker_text_not_readable`, `marker_not_in_window_text` and `id_not_opened_by_this_recipe`. `open_callback` is reported next to the verdict but never decides it.

## Repeats and lost replies

The id is claimed with an exclusive file create before the open call, and the open happens at most once per id. If the reply is lost, times out, or the same id is run again (also concurrently), the recipe does not open again. It only verifies the existing state, so a retry cannot create a duplicate window. To open a new sample, use a new id.

## What it touches

- Creates two small files of its own in `$TMPDIR/dotdive-mac-recipe/` and leaves them there (a closed document is not deleted behind your back; the OS clears temp files).
- Starts TextEdit if it is not running, without activating it, and leaves it running. It never closes, quits or moves anything and sends no keystrokes or clicks.
- Reads only the document URL of TextEdit windows to find its own, and does not print them. It reads text from its own window only. Other documents' contents are never read.
- No network, no permission prompts, no shell commands, no model calls.

## Limits

- `verified` means the window is in TextEdit's Accessibility window list and not minimized. It does not prove the window is on the current Space, uncovered, or on a visible display. A locked screen may give an empty tree: the answer is then `unverified`.
- Accessibility trust belongs to the calling app (Terminal, an editor, an agent host). A different launcher can get a different answer.
- TextEdit's open-file state restoration, iCloud or a custom default format can change how a `.txt` is shown. The text-area check then fails closed (`unverified`).
- The id claim is local to one temp directory (one macOS user). It does not coordinate across users or machines.
- If the earlier attempt crashed after the claim but before the open, that id stays claimed and reports `unverified`. Use a new id.
- Tested on macOS 26 with Swift 6.3. Only TextEdit is supported.
