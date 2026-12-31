# Bionaire Window Fan

Home Assistant custom integration for the Bionaire BWF0910AR window fan. It
replays infrared commands learned from the fan's own remote through Home
Assistant's `infrared` entities.

**Not yet tested with a physical fan.** The automated tests pass, but no real
remote has been learned with this version.

**The fan reports nothing back.** Home Assistant only assumes whether it is on.

## Use cases

- Turn the window fan on and off from automations, dashboards or voice.
- Send the remote's other keys without finding the remote.

## Supported devices and functions

Only the Bionaire BWF0910AR has been targeted. You also need, in Home Assistant:

- an infrared **emitter** entity aimed at the fan,
- an infrared **receiver** entity that can hear the remote,
- a **button** entity that puts that infrared device into learn mode.

| Entity | Remote key | Notes |
| --- | --- | --- |
| Fan (on/off) | Power/fan | Assumed state |
| Button: Temperature up | Temperature up | |
| Button: Temperature down | Temperature down | |
| Button: Mode | Mode | |
| Button: Air flow | Air flow | |

Speed, airflow direction and temperature are not shown, because they cannot be
known.

## Installation

Requires Home Assistant 2026.12 or newer. Tested with 2026.12.4.

1. In **Settings > Marketplace** (or HACS), add `https://github.com/n8detar/bionaire-window-fan-home-assistant`
   as a custom repository of type Integration and download it. Or copy
   `custom_components/bionaire_window_fan` into the `custom_components`
   folder of your Home Assistant configuration.
2. Restart Home Assistant.
3. Go to **Settings > Devices & services > Add integration** and choose
   **Bionaire Window Fan**.

### Setup parameters

| Field | Meaning |
| --- | --- |
| Infrared emitter | Emitter aimed at the fan; commands are sent through it |
| Infrared receiver | Receiver that hears the remote while learning |
| Learn button | Button that puts the infrared device into learn mode |

All three must exist and be available. One fan can use each emitter. To change
them later, open the integration and choose **Reconfigure**; learned commands
are kept. There is no options flow.

## Learning the remote

Entities stay unavailable until their command is learned. You need the physical
remote. Do this once per key, starting with Power/fan:

1. Open **Developer tools > Actions** and select
   **Bionaire Window Fan: Learn command**.
2. Pick the fan and the command, then run it. The integration presses the learn
   button for you.
3. Within 30 seconds, point the remote at the receiver and press that key once.
4. The action finishes and the entity becomes available. Try it.

If it times out, nothing is stored. The infrared device may still be in learn
mode; a later key press is ignored unless another learn is already waiting, in
which case it is stored under that command. Run the action again. Learning a command again
replaces it.

The first signal heard after arming is stored, so do not press other remotes
while learning. If a key does the wrong thing, learn it again.

## Actions

| Action | Fields | What it does |
| --- | --- | --- |
| `bionaire_window_fan.learn_command` | `config_entry_id`, `command` | Learn one key |
| `bionaire_window_fan.send_command` | `config_entry_id`, `command` | Send one learned key |
| `bionaire_window_fan.set_assumed_state` | target fan, `is_on` | Correct the assumed state without sending infrared |

`command` is one of `power_fan`, `temperature_up`, `temperature_down`, `mode`,
`air_flow`.

## When the assumed state is wrong

The power key is a toggle. If someone uses the remote or the fan's panel, or the
fan misses a signal, Home Assistant's belief is inverted. Look at the fan, then
run **Set assumed state** with what you see:

```yaml
action: bionaire_window_fan.set_assumed_state
target:
  entity_id: fan.bionaire_bwf0910ar
data:
  is_on: true
```

Nothing is transmitted. The action does nothing while the fan entity is
unavailable. `send_command` with `power_fan` toggles the fan **without**
changing the assumed state.

## Example

```yaml
automation:
  - alias: Window fan on when the room is warm
    triggers:
      - trigger: numeric_state
        entity_id: sensor.bedroom_temperature
        above: 25
    actions:
      - action: fan.turn_on
        target:
          entity_id: fan.bionaire_bwf0910ar
```

## How data is updated

Nothing is polled and the fan sends nothing. The assumed state changes only when
Home Assistant turns the fan on or off or you correct it, and is restored after
a restart. Availability follows the emitter.

## Known limitations

- On/off is a guess, as described above.
- Only one command can be learned at a time.
- If the receiver reports no carrier frequency, 38 kHz is assumed.
- Sending does not confirm that the fan received anything.
- Learned commands live in the config entry and are deleted with it.

## Troubleshooting

| Problem | What to try |
| --- | --- |
| Entities unavailable | Learn the command; check the emitter is online |
| Learning times out | Move the remote closer to the receiver; check the learn button works |
| Learned key has no effect | Aim the emitter at the fan; learn it again |
| Repair: an infrared entity is missing | **Reconfigure** and pick a replacement |

**Download diagnostics** on the integration lists the configured entities and
learned command names. It never contains the captured signals.

## Removal

Open **Settings > Devices & services > Bionaire Window Fan**, choose the three
dots next to the entry and **Delete**. Learned commands are deleted too. Then
remove the `custom_components/bionaire_window_fan` folder and restart.

## Development

PHCC does not yet support Home Assistant 2026.12, so plain `pytest` fails; use
the wrapper.

```sh
uv sync
. .venv/bin/activate
python scripts/run_tests.py --cov=custom_components.bionaire_window_fan
ruff check . && ruff format --check .
mypy --strict custom_components/bionaire_window_fan
```
