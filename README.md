<p align="center"><img src="custom_components/battery_watch/brand/logo.png" alt="Battery Watch" width="520"></p>

# Battery Watch for Home Assistant

Watches every battery in your system and notifies you when one drops below a threshold you choose.

## Install
1. Copy `custom_components/battery_watch` into your HA config folder (`/config/custom_components/battery_watch`).
2. Restart Home Assistant.
3. Settings → Devices & services → Add integration → **Battery Watch**.

## What it tracks
- `sensor` entities with device class **battery** (numeric %)
- `binary_sensor` entities with device class **battery** (`on` = low)

## Settings (changeable any time via the integration's Configure button)
| Setting | Default | Notes |
|---|---|---|
| Low battery threshold | 20% | Alerts when a battery falls **below** this |
| Notify services | – | Any `notify.*` service: mobile app, Telegram, SMTP, Alexa, etc. (multi-select) |
| Notify entities | – | `notify` platform entities, via `notify.send_message` |
| HA notifications | on | Persistent notification in the HA sidebar |
| Repeat reminder | 24 h | 0 = only alert once per low event |
| Ignore these batteries | – | Entities that never alert |

You get one alert when a battery first drops below the threshold, optional reminders while it stays low, and the sidebar notification clears itself when everything recovers. Alert state survives restarts, so you won't be re-spammed.

## Entities and services
- `sensor.battery_watch_low_batteries` – count, with attributes listing each low device
- `sensor.battery_watch_lowest_battery` – lowest % and which device
- `battery_watch.check_now` – scan immediately
- `battery_watch.send_report` – send every battery's level to your notifiers
- `battery_watch.send_test` – send a test notification
- Three buttons on the device page: **Send test notification**, **Send battery report**, **Check batteries now**

## Home dashboard (sidebar)
Battery Watch also adds a full-screen **Home** dashboard to the Home Assistant sidebar: your house photo with a live sky
(real sun and moon position, sunset colours, stars, clouds, rain, snow, lightning), plus alarm, door, climate, roof-light and
battery cards. Toggle it in Configure → *Show the Home dashboard in the sidebar*.
Entity ids are set in the `CFG` block at the top of `custom_components/battery_watch/dashboard/index.html`.
The **Lights & outlets** card opens a panel with every light and smart outlet grouped by area (toggle, dimmer, per-room and all-lights-off; outlets are never switched by the "off" buttons, and printer-like outlets ask first).
Replace `dashboard/house.png` to use a different photo (sky cut out with a transparent background).

### Dashboard settings (gear icon, top right)
Saved per device, so a 7" wall tablet can differ from your phone: text size (auto-picks a larger size on small screens), weather summary on/off,
24-hour clock, text backdrop, card order and visibility, which entities feed each card, lights to hide, animations, glow mode, scene brightness,
and a time-of-day / weather preview.

### House picture
The dashboard now uses a clean digital render of the house (no trees). `dashboard/house_digital_source.svg` is the editable source;
switch back to the original photo in Settings → Scene → *House picture*.
