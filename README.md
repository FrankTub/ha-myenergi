# Myenergi for Home Assistant

[![GitHub Release][releases-shield]][releases]
[![GitHub Activity][commits-shield]][commits]
[![License][license-shield]](LICENSE)

[![pre-commit][pre-commit-shield]][pre-commit]
[![Black][black-shield]][black]

[![Community Forum][forum-shield]](https://community.home-assistant.io/t/myenergi-zappi-eddi-harvi/908261)

Myenergi custom component for [Home Assistant](https://home-assistant.io).
This component will make all supported [myenergi](https://myenergi.com) devices connected to your myenergi hub accessible in Home Assistant.
The energy sensors are fully compatible with the energy dashboard in Home Assistant.

It will create HA devices depending on what you have installed:

- Hub

  - Grid power sensor (W)
  - Grid voltage sensor (V)
  - Grid frequency sensor (Hz)
  - Generation power sensor (W)
  - Charging/heating power sensor (W)
  - Home power sensor (W); consumed power that is not charging, heating, generation and export
  - Energy generated today sensor (kWh)
  - Energy exported today sensor (kWh)
  - Energy imported today sensor (kWh)
  - Green energy today sensor (kWh); this is the amount of generated energy that was used for charging or heating instead of being exported

- Zappi

  - Charge mode selector (Stopped, Fast, Eco and Eco+)
  - Phase setting (Automatic, 1 phase, 3 phase); Used in Eco+ charge mode
  - Charge added this session sensor (kWh)
  - Energy consumed today sensor (kWh)
  - Energy diverted today sensor (kWh)
  - Power sensors for internal and external CT clamps (W)
  - Plug status sensor (EV Connected, Waiting for EV, Charging, EV Disconnected)
  - Charger status sensor (Paused, Charging, Boosting, Completed)
  - Minimum green level number input (%); how much power must be sourced from green sources (local generation) to do diversion charging
  - Service to start boost (provide boost amount in kWh as parameter)
  - Service to start smart boost (provide boost amount in kWh and desired finished time as parameters)
  - Service to stop boost
  - Service to unlock the Zappi
  - Sensor for PIN Lock Status (This is not very useful in the real world)
  - Sensor for Charge when Locked Status (This is the sensor that relates to the "unlock" service call and is the one you will want to use)
  - Sensor for lock when plugged in status
  - Sensor for lock when unplugged status

- Eddi

  - Operating mode selector that let you switch between Stopped (no heating will take place) and Normal modes
  - Power sensors for internal and external CT clamps (W)
  - Temperature sensors if fitted
  - Service to start boost (provide boost amount in minutes as parameter)
  - Heater priority; whether the first or second heater should be used first

- Harvi

  - Power sensors for internal and external CT clamps (W)

- Libbi
  - With API Key only
    - Battery discharge today (kWh)
    - Battery size (kW)
    - Frequency (Hz)
    - Grid CT2
    - Grid export today (kWh)
    - Grid import today (kWh)
    - Internal Load CT1
    - Inverter size
    - Operating Mode
    - power ct dcpv (W)
    - power ct internal load (W)
    - SoC (State of Charge) (%)
    - Solar generation today (kWh)
    - Status
    - Voltage (V)
  - With App Credentials (assumed)
    - Battery charge today (kWh)
    - Charge from grid (kWh)
    - Charge target (kWh)

Common sensor entities may also include:

- Serial number
- Firmware version
- Device priority; used for deciding which gets power first

This Home Assistant integration talks to the myenergi API using the [pymyenergi python library](https://github.com/cjne/pymyenergi).

**This component will set up the following platforms.**

| Platform        | Description                                         |
| --------------- | --------------------------------------------------- |
| `sensor`        | Provides various readings for your myenergi devices |
| `select`        | Configure devices                                   |
| `number`        | Configure devices                                   |
| `switch`        | Turn the minimum charge level on or off             |
| `binary_sensor` | Shows when a minimum charge is active               |

![example][logo]

## Installation

This fork isn't listed in the Marketplace, so add it as a custom repository:

1. In the Marketplace, add `https://github.com/FrankTub/ha-myenergi` as a custom repository of type Integration.
2. Install myenergi from it.
3. Restart Home Assistant.

### Switching from the community version

The Marketplace won't install this fork while the community version (CJNE/ha-myenergi) owns the `myenergi` folder, and it won't uninstall that version while myenergi is still set up. So you set myenergi up again:

1. Make a full backup under `Settings` > `System` > `Backups`.
2. Write down any entity or device you renamed, gave another entity ID, put in an area, or disabled. Those changes are lost.
3. Uninstall myenergi in the Marketplace and let it delete the setup.
4. Install this fork as described above and restart.
5. Add myenergi again with the same serial number and API key (see Configuration).
6. Redo the changes from step 2.

The entities come back with the same entity IDs, so history, automations and dashboards keep working.

## Configuration

Request an API key from myenergi. You can generate one at your [myenergi account page](https://myaccount.myenergi.com).
See the [myenergi support article](https://support.myenergi.com/hc/en-gb/articles/5069627351185-How-do-I-get-an-API-key-) for more information.

1. Go to `Settings` > `Devices & Services` > `+ Add Integration` button at bottom right
2. Search for `myenergi` and select it.
3. Enter the Serial number (`12345678`) and API key.

The serial number and API key can both be found under Products at
[myenergi account page](https://myaccount.myenergi.com)

## Minimum charge level

This fork can fast charge your car to a minimum battery level after you plug in, then leave the rest to solar. The Zappi doesn't know the car's battery level, so you give the integration a sensor that does.

### Set it up

1. Go to `Settings` > `Devices & Services` > `myenergi` > `Configure`.
2. Pick your car's battery sensor in **Car battery sensor** and submit.
3. On the Zappi device, turn on the **Minimum charge level** switch.
4. Set the **Minimum charge level** number (20 to 100 %, default 60 %).

Without a battery sensor the three entities below don't exist. Clear the option to remove them again. The feature works with a single Zappi; with several it does nothing and logs a warning.

| Entity                | Type          | What it does                                                           |
| --------------------- | ------------- | ---------------------------------------------------------------------- |
| Minimum charge level  | switch        | Turns the feature on or off. Off by default, restored after a restart. |
| Minimum charge level  | number        | The minimum battery level in %. Restored after a restart.              |
| Minimum charge active | binary sensor | On only while the integration fast charges toward the minimum.         |

### How it behaves

- **Start:** with the switch on, the car connected (any plug status except EV Disconnected) and the battery below the minimum, the integration sets the Zappi to Fast and the phase setting to Automatic. This happens when you plug in, when you turn the switch on, and when the battery drops below the minimum.
- **Handover:** when the battery reaches the minimum, you turn the switch off, or the battery sensor becomes unavailable, the integration sets the Zappi to Eco+. It leaves the phase setting alone.
- **Stale battery level:** if the battery level hasn't changed for 30 minutes during the fast charge, the integration assumes the car stopped reporting and sets the Zappi to Eco+. The 30 minutes count from the start of the fast charge or the last change of the level, whichever is later. No new fast charge starts until the level changes or you plug in again; turning the switch off and on doesn't clear this. A restart of Home Assistant forgets the stale level, so after a restart the same level gets another 30 minutes.
- **Override:** if you or an automation change the charge mode during the fast charge, the integration stops and doesn't start again until the next plug-in. A Zappi status of Completed followed by your automation setting Stopped counts as an override too.
- **Missing sensor:** if the battery sensor is unavailable or unknown, no fast charge starts.

The integration only changes the charge mode (Fast and Eco+). Switching between Stopped and Eco+ on surplus, and choosing 1 or 3 phases, stay in your automations.

### Use it in automations

Use the **Minimum charge active** binary sensor to keep your automations out of the way:

- Keep the car's own charge limit off while it is on, so the car doesn't stop below the minimum.
- Skip surplus-based phase switching while it is on, so the phase stays Automatic.
- Trigger on it turning off to re-evaluate your Stopped/Eco+ and phase logic right after the handover.

## Commonly used helpers and automations

### Plugged in (binary sensor)

Helpers > Create Helper > Template > Template a binary sensor

- Name: Zappi Plugged in
- Template: `{{ is_state('sensor.zappi_plug_status', ['Waiting for EV', 'EV Connected', 'Charging']) }}`
- Device class: Plug
- Device: Myenergi Zappi

### Charging (binary sensor)

Helpers > Create Helper > Template > Template a binary sensor

- Name: Charging
- Template: `{{ is_state('sensor.zappi_charger_status', 'Charging') or (
is_state('sensor.zappi_charger_status', 'Boosting') and is_state('binary_sensor.zappi_plugged_in', 'on'))}}`
- Device class: Charging
- Device: Myenergi Zappi

## Troubleshooting

Perform all of the following steps before submitting an issue:

#### Pick up the phone

1. Check the MyEnergi app first to ensure everything works in the MyEnergi eco system.
2. No support can be provided when Octopus is used. Maybe it works, but it can cause unexpected issues which cannot be fixed.

#### Have you tried turning it off and on again?

3. Update the integration to the latest (beta) version
4. Restart Home Assistant.

#### Have you tried forcing an unexpected reboot?

5. Disconnect the Zappi from the car.
6. Force a device reboot: https://support.myenergi.com/hc/en-gb/articles/26093410495121-How-do-I-Reboot-zappi

#### If all else fails

7. Check the (closed) issues and [Community Forum](https://community.home-assistant.io/t/myenergi-zappi-eddi-harvi/908261)

### Updating to the latest (beta) version

go to:

- `Marketplace` > `myenergi`.
- from the 3-dot menu, select `Redownload`.
- select `Need a different version`.
- Choose the latest (beta) version.

### Updating API key

If you need to change your API key for any reason, you will need to remove the device from "Integration entries", and re-add it again with the new API key.

If the master device is changed or replaced, a new API key is needed.

If an additional device is added, it can take a few hours before it shows up.

This integration is incompatible with Octopus. If Octopus controls your devices, this integration will no longer function correctly.

<!---->

## Contributions are welcome!

If you want to contribute to this please read the [Contribution guidelines](CONTRIBUTING.md).

## Credits

This project was generated from [@oncleben31](https://github.com/oncleben31)'s [Home Assistant Custom Component Cookiecutter](https://github.com/oncleben31/cookiecutter-homeassistant-custom-component) template.

Code template was mainly taken from [@Ludeeus](https://github.com/ludeeus)'s [integration_blueprint][integration_blueprint] template.

---

[integration_blueprint]: https://github.com/custom-components/integration_blueprint
[black]: https://github.com/psf/black
[black-shield]: https://img.shields.io/badge/code%20style-black-000000.svg?style=for-the-badge
[buymecoffee]: https://www.buymeacoffee.com/cjne.coffee
[buymecoffeebadge]: https://img.shields.io/badge/buy%20me%20a%20coffee-donate-yellow.svg?style=for-the-badge
[commits-shield]: https://img.shields.io/github/commit-activity/y/cjne/ha-myenergi.svg?style=for-the-badge
[commits]: https://github.com/cjne/ha-myenergi/commits/main
[discord]: https://discord.gg/Qa5fW2R
[discord-shield]: https://img.shields.io/discord/330944238910963714.svg?style=for-the-badge
[logo]: logo@2x.png
[forum-shield]: https://img.shields.io/badge/community-forum-brightgreen.svg?style=for-the-badge
[forum]: https://community.home-assistant.io/
[license-shield]: https://img.shields.io/github/license/cjne/ha-myenergi.svg?style=for-the-badge
[maintenance-shield]: https://img.shields.io/badge/maintainer-%40cjne-blue.svg?style=for-the-badge
[pre-commit]: https://github.com/pre-commit/pre-commit
[pre-commit-shield]: https://img.shields.io/badge/pre--commit-enabled-brightgreen?style=for-the-badge
[releases-shield]: https://img.shields.io/github/release/cjne/ha-myenergi.svg?style=for-the-badge
[releases]: https://github.com/cjne/ha-myenergi/releases
[user_profile]: https://github.com/cjne
[myenergi_library]: https://github.com/cjne/pymyenergi
