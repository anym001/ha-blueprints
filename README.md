# Home Assistant Blueprints

[![Tests](https://img.shields.io/github/actions/workflow/status/anym001/ha-blueprints/validate.yml?label=Tests)](https://github.com/anym001/ha-blueprints/actions/workflows/validate.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

**Ready-made automations for [Home Assistant](https://www.home-assistant.io/), set up in the UI
without writing YAML.** Every blueprint is validated in CI against Home Assistant's own schemas.

## Features

| Blueprint | Domain | Description |
| --- | --- | --- |
| [Appliance cycle monitor](#appliance-cycle-monitor) | automation | Power-based start / finishing phase / end tracking with custom actions |
| [Appliance cleaning reminder](#appliance-cleaning-reminder) | automation | Cycle-based cleaning reminder with a "Cleaned" button |
| [Device offline alert](#device-offline-alert) | automation | Instant alert for important devices, daily report for the rest |
| [Low battery alert](#low-battery-alert) | automation | Scheduled check of all batteries with custom actions |
| [Motion-activated lights and scenes](#motion-activated-lights-and-scenes) | automation | Lights or time-of-day scenes on motion |
| [Zone alert](#zone-alert) | automation | Custom actions when a person arrives in or leaves a zone |

## Requirements

- Home Assistant 2026.11 or newer; the cleaning reminder and the offline alert also run on older versions,
  from 2024.10
- What a blueprint needs beyond that is listed in its section below

## Quick start

1. Open the section of the blueprint you want and click **Import blueprint**.
2. In Home Assistant, go to **Settings → Automations & scenes → Blueprints** and select the
   blueprint to create an automation from it.
3. Fill in the inputs marked with * and save.

## Appliance cycle monitor

Tracks an appliance cycle (washing machine, dryer, dishwasher, …) from its power draw: **start**,
an optional **finishing phase** (e.g. drying or anti-crease) and **end**. The state is kept in a
dropdown helper, counters can be incremented on start, and you add your own actions — with your
own conditions — for each event.

[![Open your Home Assistant instance and show the blueprint import dialog with a specific blueprint pre-filled.](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fanym001%2Fha-blueprints%2Fblob%2Fmain%2Fautomation%2Fappliance_cycle_monitor.yaml)

**Requirements**

- A power sensor (W) for the appliance, e.g. from a smart plug.
- A dropdown helper (`input_select`) for the status. List its options in this order: idle,
  running and, if used, the finishing phase (e.g. `off`, `running`, `finishing`). The option
  fields under "Status" can stay empty; then the options are taken in that order.
- Home Assistant 2026.11 or newer (settings are shown or hidden depending on what you enable).

**Setting it up:** run the appliance once and look at the power sensor's history. Pick a start
value the appliance only exceeds while running, an end value it stays below when finished, and
the delays so that short spikes or pauses don't count. If the power drops for a while mid-cycle
(heating, soaking), set "Ignore drops after start for" accordingly.

Start and end each have an optional **quick** variant as a safeguard: a clearly higher start
power (or lower end power) with a much shorter delay, e.g. start above 10 W for 40 s *or* above
120 W for 3 s. Whichever fires first wins; the other is ignored.

If the appliance draws short power spikes during the finishing phase (fan, pump, automatic door
opener), each spike restarts the end delay. Set **End phase after** to end the cycle a fixed time
after the phase started instead, e.g. 45 minutes of drying for a dishwasher.

Some appliances pause at 0 W mid-cycle (e.g. a dishwasher soaking for an hour) and only draw a
few watts while drying. Use **Phase above** to detect the phase only in that band (e.g. between
1 W and 5 W) and **End only after the finishing phase** so a pause can't end the cycle.
**Back to running above** returns from the phase to running when the power rises again; set it
above anything the phase itself draws (anti-crease tumbling, drying fan), or leave it at 0.

**Custom actions:** there is no built-in notification, so you decide who gets what and when. The
variables `appliance_name`, `event` (`start` / `phase` / `end`) and `power` are available.
Example — on start, notify a person only if they are not home:

```yaml
start_actions:
  - if:
      - condition: not
        conditions:
          - condition: state
            entity_id: person.alex
            state: home
    then:
      - action: notify.mobile_app_alex_phone
        data:
          message: "{{ appliance_name }} has started."
```

Pairs well with the [Appliance cleaning reminder](#appliance-cleaning-reminder): add its counter
to "Counters to increment on start".

## Appliance cleaning reminder

Reminds you to clean an appliance (dishwasher, washing machine, …) once a cycle counter reaches a
threshold, and repeats every X cycles. Your own actions run for each reminder; the prefilled ones
send a notification with a **Cleaned** button that resets the counter and clears the notification on
all devices.

[![Open your Home Assistant instance and show the blueprint import dialog with a specific blueprint pre-filled.](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fanym001%2Fha-blueprints%2Fblob%2Fmain%2Fautomation%2Fappliance_cleaning_reminder.yaml)

**Requirements**

- A `counter` entity that is incremented once per cycle (e.g. by an automation that watches the
  appliance's power draw or state).
- For the **Cleaned** button: the Home Assistant Companion App. Buttons and clearing don't work with
  other notify integrations.

**Options:** counter, appliance name, first reminder (default 30), repeat interval (default 5),
last reminder (0 = unlimited), reminder actions, cleaned actions.

**Custom actions:** both action fields are prefilled with `notify.notify`. Replace it with your own
notify action or a notify group in both fields. The variables `device_name`, `event` (`reminder` /
`cleaned`), `cycles`, `action_id` and `tag` are available. The button needs `action_id` and `tag`:

```yaml
reminder_actions:
  - action: notify.mobile_app_alex_phone
    data:
      title: "{{ device_name }}"
      message: "{{ cycles }} cycles reached – please clean!"
      data:
        tag: "{{ tag }}"
        actions:
          - action: "{{ action_id }}"
            title: Cleaned ✓
cleaned_actions:
  - action: notify.mobile_app_alex_phone
    data:
      message: clear_notification
      data:
        tag: "{{ tag }}"
```

## Device offline alert

Tells you once when an important device (fridge plug, freezer, sump pump, …) goes **offline** and
when it is **back**. A **daily report** lists every Zigbee2MQTT device that has not been seen for a
while, e.g. battery sensors.

[![Open your Home Assistant instance and show the blueprint import dialog with a specific blueprint pre-filled.](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fanym001%2Fha-blueprints%2Fblob%2Fmain%2Fautomation%2Fdevice_offline_alert.yaml)

**Requirements**

- For the instant alert: entities that become `unavailable` when their device is offline. With
  Zigbee2MQTT, the availability feature must be enabled.
- For the daily report: the *Last seen* sensors of Zigbee2MQTT, enabled in Home Assistant (they are
  disabled by default).

**Custom actions:** there is no built-in notification. The variables `event` (`offline` / `online` /
`report`), `devices` (list) and `device_names` (text) are available. Example for the offline actions:

```yaml
offline_actions:
  - action: notify.mobile_app_alex_phone
    data:
      title: Device offline
      message: "{{ device_names }} is not reachable."
```

An outage that began before a Home Assistant restart is not announced instantly, but still shows up
in the daily report.

## Low battery alert

Checks **all batteries** in Home Assistant on the weekdays you choose and runs your own actions once
if some are low, with a list of them. Other actions can run when no battery is low, e.g. as a short
confirmation.

[![Open your Home Assistant instance and show the blueprint import dialog with a specific blueprint pre-filled.](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fanym001%2Fha-blueprints%2Fblob%2Fmain%2Fautomation%2Flow_battery_alert.yaml)

**Requirements**

- Battery entities with device class `battery`; most integrations provide them. They are found
  automatically, including new ones.
- Home Assistant 2026.11 or newer.

**Options:** warning level (default 20 %), excluded batteries (e.g. phones and tablets), time and
weekdays (default Monday, 10:00), actions for low batteries, actions for no low battery.

**Custom actions:** there is no built-in notification. The variables `event` (`low` / `ok`),
`battery_list` (one line per battery with its level, lowest first), `devices` (list) and
`device_names` (text) are available. Example for the low battery actions:

```yaml
low_actions:
  - action: notify.mobile_app_alex_phone
    data:
      title: Low batteries
      message: "{{ battery_list }}"
```

To check right away, run the automation manually, e.g. with the `automation.trigger` action from a
dashboard button.

Batteries without a value are skipped, so a completely empty battery may not be listed. Use the
[Device offline alert](#device-offline-alert) for devices that stopped responding.

## Motion-activated lights and scenes

Turns on lights or one of four time-of-day scenes when motion is detected, and turns them off (or
activates an ambient/default scene) after a wait time. Optional sun elevation check and blocker
entities. Requires Home Assistant 2026.11 or newer.

[![Open your Home Assistant instance and show the blueprint import dialog with a specific blueprint pre-filled.](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fanym001%2Fha-blueprints%2Fblob%2Fmain%2Fautomation%2Fmotion_lights.yaml)

## Zone alert

Runs your own actions when a person **arrives in** or **leaves** one of the zones you choose, e.g.
home or work. A short stay time filters out GPS jumps, so a position that is briefly wrong causes no
alert.

[![Open your Home Assistant instance and show the blueprint import dialog with a specific blueprint pre-filled.](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fanym001%2Fha-blueprints%2Fblob%2Fmain%2Fautomation%2Fzone_alert.yaml)

**Requirements**

- A person with at least one device tracker, e.g. from the Home Assistant Companion App.
- Home Assistant 2026.11 or newer.

**Options:** person, zones (default home), stay time (default 3 minutes), conditions, arrived
actions, left actions. Create one automation per person.

**Custom actions:** there is no built-in notification. The variables `event` (`arrived` / `left`),
`person_name`, `zones` (list) and `zone_names` (text) are available. Example for the arrived actions:

```yaml
arrived_actions:
  - action: notify.mobile_app_alex_phone
    data:
      title: "{{ person_name }} has arrived"
      message: "{{ person_name }} is now in: {{ zone_names }}"
```

Restarting Home Assistant during the stay time discards that arrival or departure.

## Contributing

Bug reports and pull requests are welcome. The conventions are in [CLAUDE.md](CLAUDE.md). Run the
checks before you open a pull request:

```bash
pip install -r requirements.txt   # needs the Python version homeassistant requires
yamllint .
python tools/validate.py
```

Please report security issues privately, as described in
[SECURITY.md](https://github.com/anym001/.github/blob/HEAD/SECURITY.md).

## Credits

The motion lights blueprint is based on
[YAMA (Yet Another Motion Automation)](https://community.home-assistant.io/t/yama-yet-another-motion-automation-scenes-ambient-light-and-some-conditions/257062)
by networkingcat.

The appliance cycle monitor was inspired by ideas (start/end delays, dead zone after start) from
[Appliance Notifications & Actions](https://community.home-assistant.io/t/650166) by Blacky; it is
an independent implementation.

The daily report of the device offline alert was inspired by
[Offline detection for Z2M devices with last_seen](https://community.home-assistant.io/t/offline-detection-for-z2m-devices-with-last-seen/310138)
by Mr-Groch; it is an independent implementation.

The low battery alert was inspired by
[Low Battery Notifications & Actions](https://community.home-assistant.io/t/low-battery-notifications-actions/653754)
by Blacky; it is an independent implementation.

The zone alert was inspired by
[Zone Notification Extended](https://community.home-assistant.io/t/zone-notification-extended/538732)
by panhans; it is an independent implementation.

## License

[MIT](LICENSE). You may use, change and share the blueprints.

Copyright (C) 2026 anym001

---

Built with [Claude Code](https://claude.com/claude-code)
