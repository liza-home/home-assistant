# lizaIP for Home Assistant

[![Home Assistant](https://img.shields.io/badge/Home%20Assistant-2026.11.0%2B-41BDF5.svg)](https://www.home-assistant.io/)
[![GitHub release](https://img.shields.io/github/v/release/liza-home/home-assistant?include_prereleases)](https://github.com/liza-home/home-assistant/releases)
[![Integration type](https://img.shields.io/badge/integration-device-blue.svg)](https://developers.home-assistant.io/docs/creating_integration_manifest#integration-type)
[![IoT class](https://img.shields.io/badge/IoT%20class-local%20push-brightgreen.svg)](https://developers.home-assistant.io/docs/creating_integration_manifest#iot-class)

lizaIP is a smart control for home devices. This integration provides support for Home Assistant:
you decide what every button depicts and what it controls, all from a panel inside Home Assistant.

**This integration requires a physical lizaIP device.**

📸 **New here?** The user guide is a screenshot-illustrated walkthrough: installing,
adding a device, defining pages, assigning button actions, the
`mdi:`/`logo:`/`text:`/`media:` image schemes, and live entity variables.
Read it [here on GitHub](custom_components/lizaip/config/docs/USER_GUIDE.md), or inside
Home Assistant — open a remote in the **lizaIP** panel and press the **?** button
in its toolbar, which needs no second window and works offline.

## Installation

**Requires Home Assistant 2026.11.0 or newer.**

Click the button — it opens the Marketplace with this repository pre-filled:

[![Open your Home Assistant instance and open a repository inside the Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=liza-home&repository=home-assistant&category=integration)

Or install it manually: open the Marketplace in Home Assistant, choose
**⋮ → Custom repositories**, add `https://github.com/liza-home/home-assistant`
with the type **Integration**, then search for **lizaIP** and install it.

After installation, restart Home Assistant.

After installation, connected **lizaIP** devices will be discovered automatically —
confirm the **lizaIP** card under **Settings → Devices & Services**. 

### Settings

Nothing has to be configured to use the remote. What can be changed lives under
**Settings → Devices & Services → lizaIP → Configure**, and the defaults are the
ones most setups want.

| Setting | Default | What it does |
|---|---|---|
| **Device language** | Automatic | Language for the button labels the remote displays. *Automatic* follows Home Assistant's own language. |
| **Optimistic updates** | Off | Update a button's icon the moment it is pressed, before the device confirms the new state. If the action fails, the icon reverts a moment later. Makes the remote feel quicker at the cost of briefly showing a state that did not happen. |
| **Slider update interval** | 250 ms | Shortest gap between two updates while a slider is being dragged. Touch and release are always sent immediately, so the start and the final position are never delayed. `0` removes the limit and forwards every report the device sends. |
| **Demo mode** | Off | Puts the device into its showroom loop. |
| **dwell-time**, **swipe-time** | unset | Timings for that loop. Left empty, the device keeps whatever it already had. |

Renaming the remote is a separate step: **⋮ → Reconfigure** on its entry, then
**Device name**. Left empty, the current name is kept.

### Adding an IR device

A lizaIP remote can also send infrared codes to a television. The first remote
creates an **IR devices** entry; add a TV with **Settings → Devices & Services →
lizaIP → IR devices → Add IR device**.

| Field | Required | What it does |
|---|---|---|
| **Brand** | Yes | Manufacturer of the TV. Its IR codes come from the catalogue, which needs an internet connection while the device is added. |
| **Name** | No | Shown as the device name. Left empty, the brand is used. |

**⋮ → Reconfigure** on the IR device lists the keys it can send.

---

## add **lizaIP** to your local network

- how to add the **lizaIP** to your local network?

## Using it

Everything is configured from the **lizaIP** entry in the Home Assistant sidebar.

The editor has two tabs: **🎛️ Buttons** and **⚡ Actions**.

### The remote

A page holds **12 freely assignable buttons**, plus fixed controls:
**power**, **back**, **voice**, **volume +/−** and a **vertical slider**.

### Buttons — assigning what a button does

The Buttons tab shows the remote face, with that remote's pages beside it.

- Click a button on the face. Its card opens on the right, headed by an **Appearance**
  editor for the two things that decide how the button looks.
- Set what it should do in the **action editor** — the same editor Home Assistant uses
  in automations, so any service call works and you pick the target entity, device or
  area there.
- Set the **Image**. Once the action names a target,  the card offers that target's states 
  and lets you give each one its own icon as it changes. It is one or  the other: a fixed image, or icons per state.
- Give it a **Tooltip** — what is shown when a button is touched: usually words, but
  any picture the Image field takes works too.
  `${_state}` is replaced by what pressing the button does, `${_name}`
  by what it opens, and on a template page `${_device.media_title}` and
  `${_device.media_artist}` by what is
  playing right now. Typing `${` offers the ones that fit that button, each with
  a word explaining it, alongside your entities. The hint under the field shows
  what it currently reads.
  A tooltip can also show a live value from Home Assistant, such as a
  temperature or a battery level — see [Live values on the remote](#live-values-on-the-remote).

The Image, the Tooltip and a page's title are the same kind of field: a plain text
box you can copy from and paste into, saved with Enter or by leaving it. Plain words
need no `text:` in front. Typing `mdi:` — or the prefix of another icon set Home
Assistant has, such as `phu:` or `hue:` — opens a list of matching icons; picking one
saves it. Icons from any installed set are drawn on the remote, not just `mdi:` and `phu:`.

Clicking a button on *another* page's thumbnail jumps to that page and selects that
button in one go.

**Moving a button's configuration.** Drag a configured button onto another one and the
two change places: the action, the image, the tooltip and any overrides travel together,
and whatever was already on the destination goes back to the slot you just emptied, so
nothing is lost. Dropping it anywhere else, or pressing **Escape** mid-drag, calls it
off. A right-click or long-press on the button offers **Move…** for the same thing in
two steps — arm it, then click the destination — which is the route to use on a touch
screen, where dragging a button is not offered.

Every button takes part, the fixed ones included — the volume caps hold an ordinary
button configuration like any other. The two exceptions are the page title bar and the
vertical slider: the title bar has no action behind it, and the slider stores a value
range rather than an action, so neither can trade places with a button.

Configuring a button adds its action to the Action Library automatically — you never
create library entries by hand, and a matching action is reused rather than duplicated.

**Making a fixed button do something different on one page.** Select a configured grid
button and it becomes the *context*: the power, back, voice and volume buttons, and the
vertical slider, then edit as overrides that apply only while that button is selected on
the remote. The card header says which pair you are editing, and **Page default** takes
you back to the page-wide setting. **Delete** in the face menu removes just the
override in this mode, not the page default underneath it.

### Pages

- **Add** a page with the **+** tile at the end of the strip. You are offered a **blank
  page**, or a **template** — a ready-made page for a device you already have in Home
  Assistant.
- **Reorder** by dragging thumbnails, or with the arrows in Page settings.
- **Delete** with the ✕ on a thumbnail. Buttons on other pages that opened it are
  cleared with it.
- With no button selected, the card shows **Page settings**. (The page's
  **icon colour** picker is hidden for now; a colour set earlier still tints
  that page's icons.)
- To rename a page, click its **title** for the editor — plain text, an `mdi:` icon, a `logo:` name or an
  image URL.

**Your own logos:** drop SVG or PNG files into `/config/www/logos/`, alongside
`/config/www/fonts/`. A file named `my_logo.png` is used as `logo:my_logo` in a
button image, tooltip or page title. Type `logo:` for suggestions; new files need
no Home Assistant restart and survive integration updates. User files override
bundled logos with the same name. See
[Adding your own logos](https://github.com/liza-home/home-assistant/blob/main/custom_components/lizaip/docs/USER_GUIDE.md#adding-your-own-logos)
in the user guide for naming, wide variants, colours and caching.
Files under `www` are public through `/local/`, so do not store private images there.

Some template pages stay **live**: a Sonos page follows the speaker's favourites, and
refills itself when you change them. **Sonos Radio** and **Sonos Playlists** do the same
with only your favourite radio stations or only your favourite playlists, twelve to a page,
and so do Sonos Albums, Tracks, Podcasts and Audiobooks for
those kinds of favourite — each offered once your speakers have favourites of its kind. Editing such a button by hand detaches it from the
source.

A new Sonos page is titled with the Sonos logo and the speaker's name, and its
**Previous**, **Play/Pause** and **Next** tooltips name the tracks — the one
before, the one playing, the one after — so you can see where you are going
before you press. The neighbouring tracks are Sonos only: no other kind of
player tells Home Assistant what is in its queue. They stay quiet rather than
guess — on radio, with shuffle on, or at the end of a queue that does not
repeat, the tooltip is empty. Pages you already have keep the tooltips they were
made with; type `${_device.media_title_prev}`, `${_device.media_title}` or
`${_device.media_title_next}` into them to get the same.

To let a button switch pages, give it the built-in **Go to page** action and choose the
destination.

### Live values on the remote

A button's **Tooltip**, a button's **Image** and a page **title** can show the current
value of any Home Assistant entity. Write the entity ID in `${…}`:

| You write | The remote shows |
|---|---|
| `${sensor.outdoor_temperature}` | the state with its unit, e.g. `21.5 °C` |
| `${weather.home.temperature}` | one attribute of the entity, e.g. `18` (no unit) |
| `${weather.home}` | the weather: its icon in an image or page title, "Partly cloudy" in a tooltip |

The entity ID is the one shown under **Settings → Entities** in Home Assistant. Numbers
are rounded the way Home Assistant displays them, so a sensor you set to one decimal
shows one decimal here too.

Home Assistant fills the values in and pushes every change to the remote itself, at once
-- no browser has to be open. Each remote switches this under
**Settings** (the gear tab) **→ Behaviour → Variables → Variables and calculations**; a new
remote starts with it off. Off, no `${…}` variable, calculation or graph is read, including
what a template fills in: text shows a question-mark box in its place and a picture shows a
crossed-out circle, on the remote and in the panel.

**Examples**

| Field | You write | The remote shows |
|---|---|---|
| Tooltip | `Outside ${sensor.outdoor_temperature}` | Outside 21.5 °C |
| Tooltip | `Battery ${sensor.lizaip_1c63499a7193_battery}` | Battery 85 % |
| Tooltip | `${media_player.living_room.media_title}` | the song that is playing |
| Tooltip | `${_state} · ${sensor.desk_lamp_power}` | Off · 12 W |
| Tooltip (template page) | `${_device.media_title}` | Bohemian Rhapsody |
| Tooltip (template page) | `play:5 ${_state} - ${_device.media_title}` | play:5 Pause - Bohemian Rhapsody |
| Tooltip (template page) | `${_device.media_title} – ${_device.media_artist}` | Bohemian Rhapsody – Queen |
| Tooltip (Sonos page) | `${_device.media_title_prev}` | the track before this one, e.g. Endless Summer |
| Tooltip (Sonos page) | `${_device.media_title_next}` – `${_device.media_artist_next}` | Babylon – David Gray |
| Tooltip (any page) | `${_queue.next_song}` | the next track of the speaker the button points at |
| Image | `${sensor.outdoor_temperature}` | the value drawn as the button's picture |
| Image | `mdi:battery ${sensor.lizaip_1c63499a7193_battery}` | a battery mark beside 85 % |
| Image | `text:${weather.home.temperature}°` | 18° |
| Image | `${weather.home}` | the current weather icon (sun, clouds, rain, …) |
| Image | `${sensor.lizaip_battery_icon}` | an icon chosen by a helper — see below |
| Page title | `Living room ${sensor.living_room_temperature}` | Living room 22 °C |
| Page title (template page) | `${_device}` | the name of the page's device, e.g. `Living Room TV` |
| Page title (template page) | `Vol ${_device.volume_level}` | an attribute of the page's own entity |
| Page title (template page) | `Vol ${round(_device.volume_level * 100)}%` | Vol 12% |
| Tooltip (template page) | `${_device} ${round(_device.volume_level * 100)}%` | Living Room TV 12% |
| Tooltip | `Brightness ${round(light.desk.brightness * 100 / 255)}%` | Brightness 50% |
| Tooltip | `${round(sensor.outdoor_temperature)} °C` | 22 °C |

`${_device}` works the same in a template page's tiles, state icons and tooltips, and in the
icons of the actions its buttons run. Typing `${` in a template page's title, image or tooltip field also suggests `_device`, and after `${_device.`
the attributes of the page's entity.

**Calculations.** Inside `${…}` you can calculate with numbers, variables, the operators
`+ - * / %` (`%` is the remainder), brackets and the functions below. The result is a plain number,
without the unit.

| You write | The remote shows (sensor at 85) |
|---|---|
| `${sensor.battery * 2}` | 170 |
| `${(sensor.battery + 5) / 10}` | 9 |
| `${sensor.battery % 10}` | 5 |
| `mdi:battery-${round(sensor.battery / 10) * 10}` | `mdi:battery-90` |
| `${sensor.battery - sensor.battery % 10}` | 80 (rounded down to tens) |
| `mdi:battery-${max(10, min(90, round(sensor.battery / 10) * 10))}` | `mdi:battery-90`, always between 10 and 90 |

| Function | Result |
|---|---|
| `round(X)` | to the nearest whole number; a half rounds away from zero (2.5 → 3, −2.5 → −3) |
| `round(X, N)` | to `N` decimals, 0–6 (`round(21.75, 1)` → 21.8) |
| `min(A, B, …)` / `max(A, B, …)` | the smallest / largest of two or more values |
| `abs(X)` | without its sign (−3.5 → 3.5) |

`X` is a variable, a number or another calculation, so `${round(sensor.power / 1000, 1)}` works.
A value that is not a number, a mistake in the formula, or a division by zero shows nothing,
like a missing value.

**Completion.** In the panel's picture, tooltip and title fields, typing `${` opens a list.
Entities and function names are offered as you type, also after an operator or inside brackets; after a second dot (`${light.desk.`)
the entity's attributes are listed. Picking `round(` writes `${round()}` with the cursor between
the brackets, and the entities and attributes are completed inside them the same way.
Arrow keys and Enter, or a click, pick an entry; nothing is saved until you leave the field.

- **It stays current.** When the value changes, the remote is updated at once. A value
  that keeps changing -- a lamp being dimmed -- is sent at most every 0.5 s. Each remote
  can change that under **Settings → Variables → Update interval** (0.1 s to 5 s).
- **Missing values disappear.** If the entity is `unavailable`, `unknown` or does not
  exist, the variable is left out: "Battery ${…}" then reads just "Battery". An image
  whose variable has no value falls back to the icon the button would show anyway; a
  title stays blank.
- **Units only appear in text.** In an icon name such as `mdi:battery-${…}` the unit is
  left out, because `mdi:battery-80 %` is not an icon.
- The editor shows the current value as well: the preview draws it, and the hint under
  the field says what it reads right now.

#### An icon that follows a value — the battery level

An icon name has to match an existing icon exactly. Battery icons exist in steps of ten
(`mdi:battery-10` … `mdi:battery-90`, plus `mdi:battery` for full and
`mdi:battery-outline` for empty), while the battery sensor reports every percent — so
`mdi:battery-${sensor.…_battery}` would ask for `mdi:battery-87`, which does not exist.
A small **template helper** in Home Assistant turns the level into the right icon name.

1. In Home Assistant open **Settings → Devices & services → Helpers → Create helper →
   Template → Template a sensor**.
2. **Name:** `lizaIP battery icon` — this creates the entity `sensor.lizaip_battery_icon`.
3. **State template** — replace `sensor.lizaip_1c63499a7193_battery` with the battery
   sensor of your remote:

   ```jinja
   {% set b = states('sensor.lizaip_1c63499a7193_battery') | int(-1) %}
   {% if b < 0 %}unavailable
   {% elif b >= 95 %}mdi:battery
   {% elif b < 5 %}mdi:battery-outline
   {% else %}mdi:battery-{{ [[(b + 5) // 10 * 10, 10] | max, 90] | min }}
   {% endif %}
   ```

   Leave unit, device class and state class empty. The preview at the bottom of the
   dialog should show something like `mdi:battery-80`.
4. **Submit**, then in the lizaIP editor set the button's **Image** (or a page title) to

   ```
   ${sensor.lizaip_battery_icon}
   ```

   The helper already returns the full icon name, so nothing goes in front of it. (A
   helper that returns only `battery-80` works too; then write `mdi:${sensor.lizaip_battery_icon}`.) Add a
   tooltip such as `Battery ${sensor.lizaip_1c63499a7193_battery}` for the exact number.

If you prefer YAML, the same helper in `configuration.yaml` — with a charging icon while
the remote sits in its charger:

```yaml
template:
  - sensor:
      - name: "lizaIP battery icon"
        availability: "{{ has_value('sensor.lizaip_1c63499a7193_battery') }}"
        state: >
          {% set b = states('sensor.lizaip_1c63499a7193_battery') | int(0) %}
          {% set charging = is_state('binary_sensor.lizaip_1c63499a7193_charging', 'on') %}
          {% set icon = 'mdi:battery-charging' if charging else 'mdi:battery' %}
          {% if b >= 95 %}{{ icon ~ ('-100' if charging else '') }}
          {% elif b < 5 %}{{ icon }}-outline
          {% else %}{{ icon }}-{{ [[(b + 5) // 10 * 10, 10] | max, 90] | min }}
          {% endif %}
```

The same pattern works for anything with stepped icons, such as Wi-Fi strength
(`mdi:wifi-strength-1` … `-4`). The weather needs no helper: `${weather.home}` alone
is already drawn as the matching `mdi:weather-…` icon.

#### A clock — the time on a button or in a title

There is no built-in time variable, but a **template helper** that holds the time is
one line, and `${…}` shows it like any other value.

1. In Home Assistant open **Settings → Devices & services → Helpers → Create helper →
   Template → Template a sensor**.
2. **Name:** `Clock` — this creates the entity `sensor.clock`.
3. **State template:**

   ```jinja
   {{ now().strftime('%H:%M') }}
   ```

   Leave unit, device class and state class empty. The preview should show the current
   time, e.g. `14:05`.
4. **Submit**, then use it in the lizaIP editor:

   | Field | You write | The remote shows |
   |---|---|---|
   | Page title | `${sensor.clock}` | 14:05 |
   | Page title | `Living room · ${sensor.clock}` | Living room · 14:05 |
   | Image | `text:${sensor.clock}` | the time drawn as the button's picture |
   | Tooltip | `${_state} · ${sensor.clock}` | Off · 14:05 |

A template using `now()` is re-evaluated once a minute, which is exactly what `%H:%M`
needs. Other formats work the same way: `%d.%m.` for the date (`12.11.`), `%a %H:%M` for
the weekday and time (`Thu 14:05`).

**With seconds.** `now()` alone only updates every minute, so `hh:mm:ss` needs a helper
that is triggered every second. That is only possible in YAML (`configuration.yaml`):

```yaml
template:
  - trigger:
      - trigger: time_pattern
        seconds: "/1"
    sensor:
      - name: "Clock seconds"
        state: "{{ now().strftime('%H:%M:%S') }}"
```

Use it as `${sensor.clock_seconds}`. Be aware of the cost: every change is a new page for
the remote, so the page is resent every second, and the **Update interval** under
**Settings → Variables** limits how often that can happen (0.5 s by default). For a
button that merely shows the time, minutes are usually the better choice.

**Tooltips take pictures too.** A tooltip is usually words, but it accepts everything a
button's image or a page's title does — `mdi:…`, `logo:…`, a URL, `history:…` — and reads its
variables the same way: `mdi:battery-${sensor.phone_battery}` shows the battery icon (no unit
in the name), and a variable without a value leaves no picture rather than half an icon.

#### A graph of a value — `history:`

A button's image, its tooltip or a page's title can show how a value moved over the last
hours, drawn from Home Assistant's history: write `history:` and the entity. Typing
`history:` in one of these fields lists the entities; pick one and the preview draws the graph.

| You write | The remote shows |
|---|---|
| `history:sensor.outdoor_temperature` | the last 24 hours as a line, scaled to its lowest and highest value |
| `history:sensor.outdoor_temperature?hours=6` | the last 6 hours (1 to 168) |
| `history:sensor.living_room_power?days=7` | the last 7 days — `days` says the same as `hours`, in days (1 to 7) |
| `history:binary_sensor.front_door?hours=12` | a band, bright while the door was open |
| `history:light.kitchen?hours=24` | a band, bright while the light was on |
| `history:sensor.house_power?start_time=2026-10-10T08:00:00Z&end_time=2026-10-10T20:00:00Z` | one fixed stretch of that day, which stays as it is |

A fixed stretch is written with `start_time` and `end_time`. Either may be left out:
`start_time` alone runs up to now, `end_time` alone ends an `hours`/`days`-long stretch
there. A time without a zone (`2026-10-10T08:00:00`) is read in your own. No stretch may
be longer than a week.

Some places to use it:

- **A button image:** a temperature sparkline next to a tooltip `${sensor.outdoor_temperature}`
  shows the trend and the current value together.
- **A page title:** `history:sensor.house_power?hours=12` across the top of an energy page.
  A title or a tooltip has room for 200 pixels of history; a button for 50.
- **A tooltip:** the graph under the button, with the button's own icon above it.
- **Colour:** the line takes the page colour, like an icon. Add `fg=` for another one:
  `history:sensor.outdoor_temperature?hours=6&fg=66CAB3`.

- **It stays current.** When the entity's state changes, the remote is sent the new graph,
  like a `${…}` value, and at most as often as **Settings → Variables → Update interval**
  allows. A very busy sensor redraws often; raise the interval if that is too much for the
  remote. With **Variables** switched off the graph is not drawn; a crossed-out circle
  takes its place.
- **What it shows.** A sensor with numbers gets a line with a light fill below it. Anything
  else gets a band that is bright while the entity was `on`, `open`, `home` or `playing`.
  Stretches where the entity was `unavailable` or `unknown` stay empty.
- **Needs the recorder.** The graph reads Home Assistant's history, so the entity has to be
  recorded (the default). Without the recorder the picture is not drawn.
- **Private by design.** Only entities you put into a `history:` picture are drawn. Asking
  the image server for any other entity's history is refused.

### The vertical slider

With nothing selected, the slider belongs to the page: pick the **entity** it drives,
**what** it controls (brightness, volume, cover position — the choices follow what the
entity actually supports) and, under **Advanced**, a **sensitivity** of 1–100 % (unset:
lights 100 %, volume 50 %). The slider is relative: the first touch is the current level.
Left empty, it does nothing until you touch a device.

A grid button can **retarget** it, so selecting that button points the slider at its
entity instead. You switch this on in the slider's card while the button is selected.
Giving a button a **toggle** action (e.g. *Light: Toggle*) for a device the slider can
drive — a dimmable lamp, a fan — switches it on for you: select the lamp's button on the
remote and the slider dims that lamp. A device you chose yourself is never replaced, and
once you remove it, it stays removed. This happens only while the page's slider follows
the selected button.

### Actions — the library

The Actions tab lists every action in use. It is where you curate them, not where you
create them. Open a row to:

- **Rename** it — the name is what button tooltips are derived from.
- Set the **Button icons** it uses by default, which every button sharing the action
  inherits unless that button overrides them.
- See **Assigned to** — every page and button using it. Click one to jump straight
  there.

Each row shows how many buttons use it, or **unused** if none do. **Filter** by name,
and delete entries you no longer need.

### Who can configure a remote

Only a Home Assistant administrator sees the lizaIP panel by default. To let the person
who actually uses a remote set up its pages and buttons, assign the remote to them:
open the **⋮** of the remote and pick **Assign user…**. The window lists the active
users without administrator rights; switch on who should configure this remote and
press **Save**. Administrators always have access and are not listed. Somebody with no
Home Assistant login of their own cannot be assigned, so give them a user account
first; until there is such a user, **Assign user…** is greyed out.

An assigned user gets the **lizaIP** item in their sidebar and sees only their own
remotes, with everything those need — pages, buttons, actions, images, the remote's
settings and its theme. They can also download a configuration or a diagnostics bundle
for their own remote and restore one onto it; a bundle they build is narrowed to that
remote and says so in its README, so it is not a copy of your installation. Adding or
removing a remote, the debug tab, the shared theme library and seeing who else holds a
remote stay with administrators. Somebody assigned no remote at all does not get the
sidebar item. Taking a remote away takes effect at once: an open panel drops it
without a reload.

This decides which remotes somebody can *configure*, not what those buttons may do. An
assigned user can put an action on a button targeting any entity their own Home
Assistant account may call a service on, exactly as they could from a dashboard. Home
Assistant's own user and entity permissions are unchanged by this and are still what
decides what anyone can actually switch on.

## Keyboard and accessibility

The panel can be operated entirely from the keyboard. Most of it behaves the way the
rest of Home Assistant does — **Tab** moves between controls, **Enter** or **Space**
activates the one you are on. The remote face is a custom control, though, and its menu
has no visible affordance at all, so what it holds is written out here.

### The remote face

**Tab** moves between the buttons on the face, one at a time, in the order they are
drawn. **←**, **→**, **↑** and **↓** move in the direction you press, which is quicker
across a remote than tabbing, and **Home** and **End** jump to the first and last button.
**Enter** or **Space** selects the button you are on, opens
its configuration below and puts you in its first field. On a button that is already open,
**Enter** takes you back to that first field rather than closing it. Selecting a button
with the mouse focuses its first control that takes no typing instead, so **Delete**
still deletes the button.

Moving between buttons does not select them, so you can explore the face without changing
what the editor is showing. Tabbing back onto the face returns you to the selected button.

**Shift+F10**, or the **Context Menu** key if your keyboard has one, opens that button's
menu — the same menu you get from a right-click or a long-press. Nothing on screen
advertises it, and it is the only way to reach **Move** and **Delete** without a pointer
(for a selected button, the **Delete** key does the second as well).
Inside the menu, **↑** and **↓** move between entries and wrap around, **Home** and
**End** jump to the first and last, **Enter** chooses, and **Escape** closes the menu and
puts focus back on the button you opened it from.

**Move** arms the button; selecting a second button then swaps the two. **Escape** calls
it off. **Delete** empties the button; so does the **Delete** key (or **Backspace**, the
key a Mac labels *delete*) while the button is selected.

### Everywhere else

| Where | Keys |
| --- | --- |
| The tab strip at the top | **←** and **→** move between tabs, **Home** and **End** jump to the first and last. The tab you land on opens as you arrive. |
| An open configuration card | **Escape** closes it and returns focus to the button that opened it. |
| Page order | The **Move left** and **Move right** arrows beside the page name do what dragging a page thumbnail does. |
| A page thumbnail | **Shift+F10**, or the **Context Menu** key, opens that page's menu — the same one a right-click or long-press gives — where a page is duplicated, moved to another device (template pages), deleted, or turned into a subpage, or back. A thumbnail is a tab stop only while its page is not the open one, so to mark the page you are on, step to another page first. |
| The selected button | **Delete**, or **Backspace** (the key a Mac labels *delete*), empties it, as **Delete** in its menu does — unless you are typing in a field, or a dialog or menu is open. |
| The open page | With no button selected, **Delete** or **Backspace** deletes the page after the same confirmation as its ✕ — unless you are typing in a field, or a dialog or menu is open. |
| The user guide | The **?** in the toolbar opens it beside the configuration. In its contents list, **↑** and **↓** move between entries, **Home** and **End** jump to the first and last, and **Enter** or **Space** opens the chapter. In the search box, **Enter** steps to the next match and **Shift+Enter** to the previous. **Escape** closes the guide. |
| A guide screenshot | **Enter** or **Space** opens it full size. Inside the viewer, **←** and **→** step between screenshots, **Home** and **End** jump to the first and last, **+** and **-** zoom in and out, **0** fits the picture to the window again, and **Escape** closes it. |
| Dialogs | **Tab** stays inside the dialog, **Escape** cancels. |

### What else is covered

Colour, contrast and text size follow your Home Assistant theme, so the panel re-themes
and scales along with everything else. A few indicators, such as the keyboard focus ring,
keep a fixed colour so they stay visible on any theme. Controls carry names and roles for
screen readers, and changes with no visible cursor behind them — a page deleted, a template
applied — are announced. Deleting a page always asks for confirmation first, and says how
many configured buttons go with it.

The panel is available in English, German, French, Italian and Spanish, and follows the
language set on your Home Assistant profile.

Two things worth knowing. Because the colours are inherited, a theme with poor contrast
of its own carries that into the panel. And two gestures need a pointer — dragging page
thumbnails, for which the arrows beside the page name do the same job, and dragging a
button's configuration onto another button, for which the face menu's **Move** does.

If something here does not work with your assistive technology, we would like to know:
see **Support** below.

---

## Actions

The integration adds these actions, available in automations, scripts and
**Developer tools → Actions**.

| Action | Fields | What it does |
|---|---|---|
| `lizaip.goto_page` | target: a lizaIP device; `page_id` | Shows that page on the remote. The id is listed in the lizaIP panel. On a button it runs on the remote itself, without Home Assistant. |
| `lizaip.set_page_visibility` | target: a lizaIP device; `page_id`; `visible`: `true`, `false` or `toggle` | Shows or hides a page. A hidden page is taken off the remote and its variables are no longer updated; the remote moves on if it was showing it. The panel's **Hide page** does the same. Subpages only hidden pages link to follow them. |
| `lizaip.send_ir` | `via`: the remote; `entity_id`: a key of an IR device, **or** `ir_blob`: a base64 IR code | Has the remote transmit the key or code. |
| `lizaip.start_voice` | target: a lizaIP device | Has the remote record and passes what it hears to Assist, which carries it out. Run from a button, the recording ends when the button is released, otherwise when you stop talking. The voice key does this on every page that gives it no other action. Needs remote firmware with voice support. |
| `lizaip.stop_voice` | target: a lizaIP device; `cancel` (optional) | Ends the recording. With `cancel`, what was said is dropped instead of carried out. |
| `lizaip.launch_app` | `entity_id`: media players; `app_id` | Starts an app on a TV. A Samsung TV is started over its own API; any other player gets `media_player.play_media`. |
| `lizaip.refresh_dynamic_sources` | `entry_id` (optional) | Re-reads the dynamic template pages (favourites, apps, scenes) and sends the ones that changed. Without `entry_id`, every remote is refreshed. |
| `lizaip.firmware_update` | `url`; `config_entry_id` (optional) | Installs the firmware at that HTTPS URL. Without `config_entry_id`, every connected remote is updated. The **Firmware** update entity does this for published releases. |

An action fails with a message rather than doing nothing when its remote is not
connected, the target is not a lizaIP remote, or the device refuses the request.

```yaml
action: lizaip.goto_page
target:
  device_id: 0123456789abcdef0123456789abcdef
data:
  page_id: 2
```

---

## Troubleshooting

**The panel is not in the sidebar.** It is admin-only. Sign in as an administrator.

## Support

Questions and bug reports go to
[GitHub Issues](https://github.com/liza-home/home-assistant/issues). Diagnostics are
available from the device page under **Settings → Devices & Services**; attaching them
makes a report much easier to act on.

## License

Proprietary
