# Your Ghost and Claude

Start a task in Claude Code, walk away, and let your Ghost call you.

| It happens | The Ghost says | Its lights |
|---|---|---|
| Claude works | the step it is on, at most once a minute | the outer lights breathe |
| Claude has a question or needs your permission | what it needs, and once more after 10 minutes | the red light blinks |
| Claude is done | that it is done, with a short summary | all bright, then back to normal |

Tasks under 20 seconds stay silent, because you are still sitting there. From 22:00 to 8:00 only the lights tell you.

<img src="pictures/claude.jpg" alt="The Claude section of the control page, with the Connect Claude button" width="100%">

## Connect it

1. Open Ghostlight on the PC where you use Claude Code.
2. Choose **Claude**, then **Connect Claude**.

That is all. *Disconnect* in the same place undoes it. The section only appears when Claude Code is on the PC.

## Good to know

- Summaries are read aloud, so others in the room hear them.
- Nothing leaves your PC, except the voice that goes to your Ghost. Ghostlight does not keep what Claude sends.
- The button adds entries to Claude's own settings file (`.claude/settings.json` in your user folder). Everything else in it stays,
  and the previous version is saved next to it as `settings.json.before-ghostlight`.
- When Ghostlight is not running, Claude works as usual.
- It covers Claude Code on this PC, not chats on claude.ai or tasks that run in the cloud.
- `apps/claudelink.py` turns Claude's events into lines and lights; `apps/test_claude.py` tests it with a pretend Claude.
