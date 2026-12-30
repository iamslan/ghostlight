# Home Assistant

The Ghost speaks the same language as ESPHome devices, so nothing extra has to be installed.

1. Get the Ghost onto your Wi-Fi ([install.md](install.md)).
2. Home Assistant should show a discovered **ESPHome** device. If not: *Settings, Devices & services, Add integration,
   ESPHome*, then the Ghost's address and port `6053`. There is no password or encryption key.
3. You get a media player and the lights *Inner light*, *Outer lights* and *Red light*.

> The connection is not encrypted. Use it on a home network you trust, not on a shared one.
> Tested against a program that speaks the protocol, not yet inside Home Assistant itself.

## Speak

```yaml
action: tts.speak
target: { entity_id: tts.home_assistant_cloud }      # or any other voice you have
data: { media_player_entity_id: media_player.YOUR_GHOST, message: "The washing machine is done." }
```

The lights follow the voice by themselves. Set a light's effect to *Sound* to have it follow music too.

## Use the Ghost-like voice, or ask about Destiny 2

These need the [PC program](destiny.md). Its code is in `apps/config.json`.

```yaml
rest_command:
  ghost_say:
    url: "http://YOUR_PC:8750/api/say"
    method: post
    content_type: application/json
    headers: { X-Ghostlight-Code: !secret ghostlight_code }
    payload: '{"text": {{ text | tojson }}, "chime": true}'
  ghost_ask:
    url: "http://YOUR_PC:8750/api/ask"
    method: post
    content_type: application/json
    headers: { X-Ghostlight-Code: !secret ghostlight_code }
    payload: '{"text": {{ text | tojson }}}'

automation:
  - alias: "Ask the Ghost by voice"                   # with any Home Assistant voice device
    triggers: [{ trigger: conversation, command: "ask [my] ghost {question}" }]
    actions: [{ action: rest_command.ghost_ask, data: { text: "{{ trigger.slots.question }}" } }]
```

Use the PC's IP address for `YOUR_PC`: other names are refused.
