# Home Assistant

The Ghost speaks the same language as ESPHome devices, so nothing extra has to be installed.

1. Get the Ghost onto your Wi-Fi ([install.md](install.md)).
2. Home Assistant should show a discovered **ESPHome** device. If not: *Settings, Devices & services, Add integration,
   ESPHome*, then the Ghost's address and port `6053`. There is no password or encryption key.
3. You get a media player and the lights *Inner light*, *Outer lights* and *Red light*.

> The connection is not encrypted. Use it on a home network you trust, not on a shared one.

## Speak

```yaml
action: tts.speak
target: { entity_id: tts.home_assistant_cloud }      # or any other voice you have
data: { media_player_entity_id: media_player.YOUR_GHOST, message: "The washing machine is done." }
```

The lights follow the voice by themselves. Set a light's effect to *Sound* to have it follow music too.

## Use the Ghost-like voice, or ask it something

These need the [PC program](destiny.md). Its code is in `apps/config.json`. Add this to `configuration.yaml`, with the PC's
IP address for `YOUR_PC` (other names are refused), and restart Home Assistant:

```yaml
rest_command:
  ghost_say:
    url: "http://YOUR_PC:8750/api/say"
    method: post
    timeout: 60
    content_type: application/json
    headers: { X-Ghostlight-Code: !secret ghostlight_code }
    payload: '{"text": {{ text | tojson }}, "chime": true}'
  ghost_ask:
    url: "http://YOUR_PC:8750/api/ask"
    method: post
    timeout: 60
    content_type: application/json
    headers: { X-Ghostlight-Code: !secret ghostlight_code }
    payload: '{"text": {{ text | tojson }}}'
```

## A companion for your home

Four ready-made automations are in `homeassistant/blueprints/automation/ghostlight/`. Copy the `ghostlight` folder to
`config/blueprints/automation/` in Home Assistant, then *Settings, Automations, Blueprints*, reload, and fill in the form.

| Blueprint | Says |
|---|---|
| Tell me when something happens | somebody is at the door, somebody came home, a leak was found |
| The machine is done | the laundry or the dishes are done, from a power sensor |
| Something was left open | the garage or the fridge has been open too long, and again until it is closed |
| Ask your Ghost aloud | the answer to "ask Ghost ...", spoken to any Home Assistant voice device |

The first three also work without a PC: turn *Use the Ghost-like voice* off and choose a Home Assistant voice.

## Talk with an AI, in character

The Ghost has no microphone of its own. You speak to a Home Assistant voice device or phone, or to [your PC](destiny.md#ask-with-your-voice), and the Ghost answers.

1. In Home Assistant, set up a conversation agent you like (Anthropic, OpenAI, Google, Ollama...). Give it these instructions:
   > You are a small, loyal machine companion floating beside a Guardian. Dry humour, warm heart. Answer in one to three short
   > sentences, as speech: no lists, no symbols. Never claim to have done something you did not do.
2. In your profile, *Security*, create a long-lived access token.
3. In Ghostlight on your PC, *Settings*, *Home Assistant*, enter Home Assistant's address, the token and the agent, such as `conversation.claude`.
4. Add the *Ask your Ghost aloud* blueprint.

The Ghost answers what it knows itself (Destiny 2, reminders, focus) and passes everything else to your agent.
