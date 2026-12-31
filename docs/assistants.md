# Your Ghost and your AI assistants

Start a task, walk away, and let your Ghost call you.

| It happens | The Ghost says | Its lights |
|---|---|---|
| Your assistant works | with Claude, the step it is on, at most once a minute | the outer lights breathe |
| It has a question or needs your permission | what it needs, and once more after 10 minutes | the red light blinks |
| It is done | that it is done, with a short summary if it gives one | all bright, then back to normal |

Tasks under 20 seconds stay silent, because you are still sitting there. From 22:00 to 8:00 only the lights tell you.

<img src="pictures/claude.jpg" alt="The AI assistants page: Claude is working on step 3 of 5; Codex and Cursor are connected, Copilot and Antigravity can be" width="100%">

## Connect them

1. Open Ghostlight on the PC where you use the assistant.
2. Choose **AI assistants**, then **Connect** next to its name. Only the ones on this PC are shown.

*Disconnect* in the same place undoes it.

| Assistant | Working | Needs you | Done | One more step |
|---|---|---|---|---|
| **Claude Code** | yes, with its steps | yes | yes | none |
| **Codex** | yes | yes | yes | type `/hooks` in Codex once and trust Ghostlight |
| **GitHub Copilot CLI** | yes | yes | yes | start Copilot again |
| **Cursor** | yes | it does not tell | yes | none |
| **Google Antigravity** | yes | it does not tell | yes | none |

Claude Code is the one we use every day. The others follow their makers' documentation and pass our tests with pretend messages, but have
had little real use. If one stays silent, please [send a report](../../../issues/new/choose).

## Good to know

- Summaries are read aloud, so others in the room hear them.
- What your assistant sends stays on your PC, except the voice that goes to your Ghost. Ghostlight does not keep it.
- The button adds entries to the assistant's own settings file in your user folder. Everything else in it stays, and the previous
  version is saved next to it, with a name that ends in `before-ghostlight`.
- When Ghostlight is not running, your assistants work as usual.
- It covers assistants on this PC, not chats on a website or tasks that run in the cloud.
- `apps/assistants.py` connects them and `apps/claudelink.py` turns their events into lines and lights. `apps/test_assistants.py` and
  `apps/test_claude.py` test it.
