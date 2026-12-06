# ha-blueprints

Home Assistant blueprints.

## Appliance cleaning reminder

Reminds you to clean an appliance (dishwasher, washing machine, …) once a cycle counter reaches a threshold, and repeats every X cycles. The notification has a **Cleaned** button that resets the counter and clears the notification on all devices.

[![Open your Home Assistant instance and show the blueprint import dialog with a specific blueprint pre-filled.](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fanym001%2Fha-blueprints%2Fblob%2Fmain%2Fautomation%2Fappliance_cleaning_reminder.yaml)

**Requirements**

- A `counter` entity that is incremented once per cycle (e.g. by an automation that watches the appliance's power draw or state).
- The Home Assistant Companion App. The notify action must be a `mobile_app` action or a notify group of such devices; buttons and clearing don't work with other notify integrations.

**Options:** counter, appliance name, first reminder (default 30), repeat interval (default 5), last reminder (0 = unlimited), notify action, message text (`{{ cycles }}` = current count), button label.

## Yet Another Motion Automation (Custom)

Motion-activated lights with time-of-day scenes, ambient scene, sun elevation check and blockers. Customized fork of [YAMA by networkingcat](https://community.home-assistant.io/t/yama-yet-another-motion-automation-scenes-ambient-light-and-some-conditions/257062), updated to the current Home Assistant syntax (requires 2024.10+).

[![Open your Home Assistant instance and show the blueprint import dialog with a specific blueprint pre-filled.](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fanym001%2Fha-blueprints%2Fblob%2Fmain%2Fautomation%2Fyet_another_motion_automation.yaml)

## License

[MIT](LICENSE), except `automation/yet_another_motion_automation.yaml`, which is third-party work published without a license (see [LICENSE](LICENSE)).
