# lizaIP User Guide

A screenshot-illustrated walkthrough: installing lizaIP, setting up your remote's
pages and buttons, the image schemes you can use for icons, and live entity values on
the remote face. For the condensed reference (settings table, troubleshooting,
support), see [`README.md`](https://github.com/liza-home/home-assistant/blob/main/README.md).

## Contents

- [Getting started](#getting-started)
  - [Install](#install)
  - [Provisioning a new device](#provisioning-a-new-device)
  - [Scanning / adding devices](#scanning--adding-devices)
  - [Devices and services](#devices-and-services)
  - [Config](#config)
- [What can you do](#what-can-you-do)
  - [Linking to a remote, a page or a button](#linking-to-a-remote-a-page-or-a-button)
  - [Define pages](#define-pages)
  - [Showing and hiding a page](#showing-and-hiding-a-page)
  - [Assigning actions to buttons](#assigning-actions-to-buttons)
  - [Let an AI assistant build pages](#let-an-ai-assistant-build-pages)
  - [Config (gear tab)](#config-gear-tab)
  - [Themes](#themes)
  - [Debug (bug tab)](#debug-bug-tab)
  - [Reporting a problem](#reporting-a-problem)
  - [Restoring a configuration](#restoring-a-configuration)
  - [Letting somebody else configure a remote](#letting-somebody-else-configure-a-remote)
- [How to use mdi, text, media](#how-to-use-mdi-text-media)
  - [Adding your own logos](#adding-your-own-logos)
  - [Options for a `media:` picture](#options-for-a-media-picture)
  - [Spreading one picture over several buttons](#spreading-one-picture-over-several-buttons)
  - [Combining several things in one picture](#combining-several-things-in-one-picture)
- [How to use variables with examples](#how-to-use-variables-with-examples)
  - [Track names: current, previous, next](#track-names-current-previous-next)
  - [Calculating with variables](#calculating-with-variables)
  - [Using a variable to generate an icon](#using-a-variable-to-generate-an-icon)
- [Reference](#reference)
  - [Supported devices](#supported-devices)
  - [Entities](#entities)
  - [Actions](#actions)
  - [How data is updated](#how-data-is-updated)
  - [Use cases](#use-cases)
  - [Known limitations](#known-limitations)
  - [Troubleshooting](#troubleshooting)

---

## Getting started

### Install

Requires Home Assistant 2026.11.0+. The
[Installation section of `README.md`](https://github.com/liza-home/home-assistant/blob/main/README.md#installation)
has a button that opens the Marketplace with this repository filled in. Or open
the Marketplace in Home Assistant, choose **⋮ → Custom repositories**, add
`https://github.com/liza-home/home-assistant` with type **Integration**, then
search for **lizaIP** and install it. After installation, restart Home Assistant.

### Provisioning a new device

A brand-new remote is not on your network yet, so there is nothing for Home Assistant
to discover. The remote opens its own Wi-Fi network instead, and you hand it your home
network from a page it serves itself. The panel links to a step-by-step guide for
iPhone and Android while no device has been added; the same three steps are below.

1. **Find the lizaIP Wi-Fi.** Open the Wi-Fi settings on your phone or computer and
   look for an open network named `lizaIP-xxxxxx`, where the suffix is the remote's
   own.
2. **Connect to it.** The network is open, so no Wi-Fi password is needed for this
   step. Your phone may warn that the network has no internet access; that is expected.
3. **Open the setup page.** If it isn't shown automatically, go to `172.16.10.1` in
   a browser. Then pick your home Wi-Fi, enter its password and confirm the IP
   settings.

The remote then leaves its own network and joins yours, at which point it announces
itself and the next section takes over.

The per-platform walkthrough — iPhone, Android, anything else — lives at
[lizaip.api.ruwido.com/setup](https://lizaip.api.ruwido.com/setup/).

### Scanning / adding devices

Once the integration is installed, a **lizaIP** device on your network announces
itself and Home Assistant discovers it automatically — no manual IP entry needed.

You do not have to leave the panel to add it, and you do not have to go looking
either. When a remote turns up on the network, a row for it appears under
**Discovered** at the top of the panel's device list, above the remotes you have
already set up. The row carries **Add**, which sets it up in one click. There is
nothing to start, and nothing is there when nothing has been found.

If you have ignored a remote from **Settings → Devices & Services**, it stops being
offered here too. To bring it back, switch on **Show ignored integrations** in the
filter menu beside the search box and select **Stop ignoring**.

If you are inside a remote when one turns up, the back arrow appears in the toolbar
to take you to the list — including when that remote is your only one, which the
panel otherwise opens straight onto.

A discovered device also still shows up as a card under **Settings → Devices &
Services**, the same place any other auto-discovered integration appears; confirming
it there does exactly the same thing.

![Settings → Devices & Services, where a discovered lizaIP turns up](images/scanning-devices.png)

### Devices and services

The device's own page (**Settings → Devices & Services → lizaIP → *device name***) is
where you see everything Home Assistant knows about the remote: its entities, firmware
version, IP address, and recent activity.

![The integration's device list](images/integration-detail.png)

![A device's detail page — sensors, controls, diagnostics](images/device-page.png)

It lists:

- **Controls / Sensors** — one event entity per button, the sliders, battery level
  and charging state.
- **Configuration** — brightness, automatic brightness and the firmware update.
- **Diagnostic** — the remote's IP address, the Home Assistant address it uses, and
  whether it is in your hand.

[Entities](#entities) describes each of them.

### Config

Nothing needs to be configured for the remote to work, but **Settings → Devices &
Services → lizaIP → Configure** has a few options worth knowing about: device language,
optimistic updates, the slider update interval, and demo mode. See the
[Settings table in `README.md`](https://github.com/liza-home/home-assistant/blob/main/README.md#settings) for what each one
does.

![The lizaIP Options / Configure dialog](images/configure-dialog.png)

---

## What can you do

Everything below happens in the **lizaIP** panel in the Home Assistant sidebar, which
opens the editor with its four tabs: **🎛️ Buttons**, **⚡ Actions**, **🐞 Debug** and
the gear.

![The Buttons tab — remote face and pages](images/panel-overview.png)

The tabs sit at the right of the toolbar, above the remote face, next to the gear,
the **?** that opens this guide, and the **⋮** menu:

![The toolbar's tabs, gear, guide and ⋮ menu](images/toolbar-tabs.png)

The **?** opens this guide beside the editor, so you can read it while you work. It
searches, remembers where you were, and its pictures open full size when clicked:

![The guide, open beside the editor](images/guide-in-panel.png)

A page holds **12 freely assignable buttons** plus fixed controls (power, back, voice,
volume, and a vertical slider). The strip beside the remote face shows every page —
click a thumbnail to edit it, drag to reorder.

### Linking to a remote, a page or a button

The address bar follows what you have open, so any of it can be bookmarked or
pasted to someone else:

| What you are looking at | URL |
| --- | --- |
| The device list | `/lizaip` |
| One remote | `/lizaip/<id>` |
| A tab of it | `/lizaip/<id>/actions`, `…/settings`, `…/debug` |
| A page | `/lizaip/<id>/buttons/<page_id>` |
| A button on that page | `/lizaip/<id>/buttons/<page_id>/button_3` |

`<id>` is the remote's own short id — the hex in its name, for example
`1c63499a7193` — so you can tell from a link which remote it opens. The long
config-entry id works too, which is what links written by older versions carry,
and capitalisation does not matter either way.

If a link names a remote, page or button that is no longer there, the panel
opens as much of it as still exists rather than failing: an unknown page falls
back to the remote's first page, and an unknown remote to whichever remote you
already had open, or the one you last worked on, or the only one you have. You
land on the device list only when there is genuinely nothing to prefer.

Leaving the panel for another part of Home Assistant and coming back returns
you where you were, including the page and button. Clicking **lizaIP** in the
sidebar while the panel is already open goes back to the device list instead —
that click is how you get out of a remote without hunting for the back arrow.
If you only have one remote paired there is no list to show, so that click
takes you to its pages, cleared of whatever you had selected.

### Define pages

A remote with no pages configured does not sit blank. It shows a stand-in page
instead, headed by the Home Assistant logo and **welcome!** in your language. With
[variables](#how-to-use-variables-with-examples) switched on in the remote's settings,
its buttons show the remote's own IP address, its firmware version, the address of
your Home Assistant and its battery; with them off, the greeting is all it shows.
It is a placeholder, not a page — the panel still
shows an empty page strip with nothing but the **+** tile, and there is nothing there
to edit or delete. Add your first page and it is gone; delete your last one and it
comes back. Its buttons do nothing, as they only show values.

Click the **+** tile at the end of the page strip to add a page: start **blank**, or
pick a **template** — a ready-made page for a device you already have in Home Assistant
(for example, a Sonos speaker with its favourites already laid out). A Sonos page is
titled with the Sonos logo and the speaker's name, and its Previous, Play/Pause and
Next buttons show the previous, current and next track as their tooltips (see
[Track names](#track-names-current-previous-next)).

> A page **template** here is a ready-made page. It has nothing to do with Home
> Assistant's **template helpers** (the Jinja sensors further down this guide), which
> share the word.

![The Add page dialog — blank page or template](images/add-page-dialog.png)

The templates on offer, and the Home Assistant integration each one needs — a template
only lists devices of its integration. Templates for the same device family share one
card: the Sonos templates are behind a single **Sonos** card, which opens them, with
the three-page **Sonos** first.
Those cards come from folders under `assets/templates/`, and they nest as
deeply as the folders do.

| Template | For | What the page holds |
|---|---|---|
| **Table of contents** | — (needs no device) | A button for each of this remote's pages, on buttons 1–12 |
| **Sonos** | Sonos | Three pages: the album art on buttons 1, 2, 5 and 6, Playlists and Radio on 3 and 4, Previous, Play/Pause, Next and Mute on 9–12; behind it a Playlists and a Radio page, eleven favourites to a page with button 12 leading to the next (twelve on the last) (more pages come and go with your favourites, up to three); Back goes back a page, and from the first to Now Playing |
| **Sonos Control** | Sonos | One page: your favourites on buttons 1–8; Previous, Play/Pause, Next and Mute on 9–12; volume |
| **Sonos Radio** | Sonos | Only your favourite radio stations, on buttons 1–12; volume. More stations get more pages, swiped to (up to three) |
| **Sonos Playlists** | Sonos | Only your favourite playlists, on buttons 1–12; volume. More playlists get more pages, swiped to (up to three) |
| **Sonos Albums**, **Tracks**, **Podcasts**, **Audiobooks** | Sonos | Only your favourites of that kind, on buttons 1–12; volume. More get more pages, swiped to (up to three). Each is offered only for a speaker that has favourites of its kind |
| **Sonos Cover** | Sonos | The album art of what is playing across buttons 1–3, 5–7 and 9–11; Previous, Play/Pause and Next on 4, 8 and 12; volume |
| **Sonos Options** | Sonos | Mute, shuffle, repeat, volume presets and a sleep timer for one speaker (**Add options…** only) |
| **Philips Hue** | Hue | Every lamp on a bridge, one per button; a bridge with more than twelve gets more pages, swiped to (up to three) |
| **Hue Lamp Options** | Hue | Brightness and colour-temperature presets for one lamp (**Add options…** only) |
| **Android TV** | Android TV Remote | Laid out as the LG webOS TV template: remote keys and volume, with an **Apps** subpage (the apps configured in the integration's options) on button 4 and a **Digits** keypad with Channel up and down on button 8. The integration lists no inputs, so button 12 opens the TV's own input menu. Back returns to the remote keys |
| **Apple TV** | Apple TV | Laid out as the LG webOS TV template: remote keys, volume and play/pause, with an **Apps** subpage (its apps, with their App Store icons — App Store and Arcade show their own logos; Computers, Settings and Search, which the store does not list, get a lookalike in their home-screen colours) on button 4. An Apple TV has no digit keys and no inputs. Back returns to the remote keys |
| **Amazon Fire TV** | fireTV (firetv_dial) | Laid out as the LG webOS TV template: remote keys, volume and play/pause, with an **Apps** subpage (the apps it lists as sources) on button 4. Back returns to the remote keys |
| **Roku** | Roku | Laid out as the LG webOS TV template: remote keys, volume and play/pause, with an **Apps** subpage (its apps and channels) on button 4 and, for a Roku TV, an **Inputs** subpage (Antenna TV, HDMI 1–4, AV) on button 12. A Roku has no digit keys. Back returns to the remote keys |
| **Samsung TV** | Samsung Smart TV | Laid out as the LG webOS TV template: remote keys and volume, with an **Apps** subpage on button 4 (its apps, with the icons from Samsung's TV app store — a newer Samsung TV does not list its apps, so it is asked about every app of the store; the first look takes about half a minute, and an app built into the TV, such as Samsung TV Plus, does not show), an **Inputs** subpage (TV and HDMI) on button 12 and a **Digits** keypad with Channel up and down on button 8. Back returns to the remote keys |
| **Sony Bravia TV** | Sony Bravia TV | Laid out as the LG webOS TV template: the TV's remote keys and volume, with an **Apps** subpage (its apps) on button 4, an **Inputs** subpage (its inputs, as named on the TV) on button 12 and a **Digits** keypad with Channel up and down on button 8. Back returns to the remote keys |
| **Hisense TV (Vidaa)** | Hisense TV ([HACS](https://github.com/sehaas/ha_hisense_tv)) | Laid out as the LG webOS TV template: the TV's remote keys and volume, with an **Apps** subpage (the apps in the integration's media browser) on button 4, an **Inputs** subpage (its sources) on button 12 and a **Digits** keypad with Channel up and down on button 8. The keys are MQTT messages on the integration's default prefix `hisense`; a TV set up with another prefix needs it changed in a copy of the template |
| **LG webOS TV** | LG webOS TV | The TV's remote keys and volume, Power toggling it (turning it on needs a Wake-on-LAN automation); then subpages reached from the remote: **Apps** (button 4) with the TV's installed apps alphabetically on buttons 1–11 (and a twelfth on button 12) — a TV with more gets another Apps page for every eleven more (up to three), button 12 leading on to the next and Back to the one before; the pages come and go as apps are installed and removed — **Inputs** (button 12) with the TV's HDMI and other inputs, and a **Digits** keypad (button 8) with Channel up and down. The TV's own tools (app store, browser, camera, Multi View, Teletext, …) are left off the Apps pages; the list is the template's `exclude:`. Back returns to the page you came from |

Every TV's **Apps** page holds eleven apps, and the last one a twelfth on button 12; a TV with more gets more Apps pages (up to
three), button 12 leading on to the next and Back going back a page, and from the first
to the remote keys. Pages like these come and go as their items do: they are counted
whenever the remote refreshes, and while the device cannot be reached, nothing changes. A TV
that is off keeps the apps, and their icons, it showed last. Where a TV lists Android's own
launcher, store and settings, or its maker's demo and help tiles, among its apps, those are
left off the page, so the apps you installed are not crowded out.

A template is only offered while Home Assistant has a device it can be bound to — without
a Sonos speaker, the Sonos templates are simply not in the list.

A template may bring **several pages at once** — the dialog shows how many after its
name, as in **Sonos (3 pages)**: the page you land on plus subpages, already linked, for the same device. They belong together — **Change device…** on the
page you land on moves the whole set, and deleting it deletes its subpages, which nothing
else would lead to, and the dialog says so before you confirm. Each page is ordinary otherwise: change any
button, or delete a subpage on its own.

**Table of contents** lists the remote's pages: each of buttons 1–12 goes to one of
its pages, in the order the pages have, and shows the picture from that page's title (its
logo or icon) — or, for a title of words alone, a short text of the page's name. Subpages
are not listed. It keeps up by itself: add, remove or rename a page and the table of
contents follows; moving pages around does not reorder it until the next page is added,
removed or renamed. Delete one of its buttons and it stays empty — the table of contents
leaves that button alone from then on.

**Showcase** sits beside Template in the same dialog: pages that show off what a tile can
do with [variables](#how-to-use-variables-with-examples) and
[pictures](#how-to-use-mdi-text-media). Add one, then open any button to see how it
is written, and copy what you like.

| Showcase | For | What it shows |
|---|---|---|
| **This remote** | nothing — added straight away | The remote's own battery as a value, a fill level, an icon picked by arithmetic and a history graph; whether it is charging or in a hand; its address and firmware |
| **Weather** | nothing — added straight away | Home Assistant's weather as its icon, in words, in °C and °F; humidity and cloud cover as fill levels; wind, pressure — no template helpers |
| **Picture lab** | nothing — added straight away | Logos, tints, backgrounds, the state colours, fill levels and combined pictures side by side |
| **Light studio** | a lamp from Hue, HomeKit or Nanoleaf | Live brightness and colour temperature, brightness presets drawn as fill levels, tinted colour-temperature presets, the lamp's model and firmware |
| **Media wall** | Sonos | The cover over a 2×2 block, volume and track progress as fill levels, the artist as words, previous and next track names |

A showcase that needs no device looks up what it shows when you add it — this remote's
own sensors, the first weather service — and writes those into its tiles; something your
home does not have leaves its tile empty.
After that the tiles are ordinary values — point one at another sensor in its Icon field.

The favourites on the Sonos pages stay live: rename or reorder one in the Sonos app and
the buttons follow. On **Sonos Cover** the nine tiles are a picture, not buttons —
pressing one does nothing, and the picture changes with the track (see
[Spreading one picture over several buttons](#spreading-one-picture-over-several-buttons)
for how it is cut). Every template page is an ordinary page once added: change any button
as you like.

Right-click (or long-press) a page in the strip for its menu: **Make subpage** (or
**Make main page**), **Assign device…** for a page that has no device yet — or
**Change device…** for one that has — then **Duplicate** and **Delete**.

**Assign device…** gives a page you built yourself a device, as a template page has
one. The dialog offers every device and proposes the one most of the page's buttons
already control. From then on `${_device}` and `${_device.…}` in the page's title and
buttons read that device, the page card names it, and **Change device…** moves the
page to another device: buttons aimed at the old device's entities are pointed at the
new device's, everything else stays as it is.

With no button selected, the card for that page shows **Page settings** — its
**title**, and the page's device if it has one. Click the title to open its own editor: plain text, an
`mdi:` icon, a `logo:` name, or an image URL (see
[How to use mdi, text, media](#how-to-use-mdi-text-media) below).

![Editing a page title — here set to `logo:sonos ${_device}`](images/page-title-editor.png)

### Showing and hiding a page

A hidden page is taken off the remote: it is not sent to the device, so it does not
appear when swiping and a button cannot lead to it. Nothing about it is calculated while
it is hidden — its [variables](#how-to-use-variables-with-examples) are not evaluated or
updated, and the table of contents and other overview pages leave it out. The page and
its buttons stay stored in Home Assistant; showing it again sends it back and refreshes
its variables at once. If the remote is showing the page when it is hidden, it moves to
the next visible page (else the one before).

**In the editor:** right-click a page in the strip (long-press on a phone) and choose
**Hide page** or **Show page**. A hidden page is dimmed and carries an eye badge, so you
can see its state at a glance.

**Subpages follow their main page.** A [subpage](#showing-and-hiding-a-page) that is opened
only from hidden pages is hidden with them and comes back when one of them is shown (or
when another visible page links to it). The editor dims such a subpage too; to keep it
independent, link it from a page that stays visible.

**From an automation:** use `lizaip.set_page_visibility`. `visible` is `true`, `false`
or `toggle`; the page id is listed in the panel. The editor and the automation change the
same setting, so each sees what the other did.

```yaml
automation:
  - alias: "Garden page only while at home"
    triggers:
      - trigger: state
        entity_id: person.me
    actions:
      - action: lizaip.set_page_visibility
        target:
          device_id: 0123456789abcdef0123456789abcdef
        data:
          page_id: 4
          visible: "{{ is_state('person.me', 'home') }}"
```

Hiding every page leaves the remote with none. Hidden pages count toward the page limit.

### Assigning actions to buttons

Click any button on the remote face to select it. The card below shows that button's
**Icon** and **Tooltip** fields, and the action it performs.

![A button selected, with its image, tooltip and action](images/assign-action.png)

Before you click anything, you can also just **point at a button** — rest the mouse on
a shape on the open page (or tab to it with the keyboard) and a small card appears
beside it summarising that button: its tooltip and icon, every press it runs (a toggle
cycle is listed in the order it cycles — the first four, then a count of the rest),
its long touch, what entity it acts on, and
which page it opens. A button that opens a page that no longer exists says so, which
is worth knowing because the remote ignores such a press. A button with nothing on it
simply says *No action assigned*. Move away or press <kbd>Esc</kbd> to dismiss it.

Sliders get the same card, worded for what they are: it says whether the slider
follows the selected button or is fixed to one device, and names that device and
the property it moves.

- **Icon** — what the button shows: an `mdi:` icon, a `logo:`, static `text:`, or a
  live `media:` thumbnail. See [the image schemes section](#how-to-use-mdi-text-media).
- **Tooltip** — what is shown on long-press / hover, and what screen readers announce.
  Usually words, but it takes every image scheme the Icon field does (an `mdi:`
  icon, a `logo:`, …).
  It can reference a live entity value, as this screenshot's hint line shows
  (`Now reads **goto page: subpage**`) — see
  [How to use variables](#how-to-use-variables-with-examples).
  A tooltip is shown as it is written, with nothing put in front of it: if it is
  only placeholders and they read as nothing right now, the tooltip is empty. Left
  empty, a button's tooltip is worked out for you from what it does ("Mute", "Off",
  "CH+"); a button with nothing to say stays empty.
- Expand the action row to pick what the button does — call any Home Assistant
  service, or a built-in action such as **goto page**.
- **Key repeat** — holding the button runs its action again and again, like
  the arrow keys of a TV remote: after half a second, 30 times a second until you let
  go; a short tap still runs it once. Both numbers are set per remote in the gear tab,
  under **Buttons** (initial delay 100–2000 ms, rate 1–50 per second). Each press waits
  for the one before it, so a device that answers slowly repeats more slowly rather
  than falling behind. The TV templates switch it on for their arrow and volume keys.
  A button with a long touch does not repeat: holding it is its long touch.
- **Add options…** — right-click (or long-press) a button on the face to give it an
  options page: a subpage right after the current page, which the button's
  **long touch** opens. Only the options its own device answers are offered —
  **Hue Lamp Options** for a Hue lamp, **Sonos Options** for a speaker — and the
  page is bound to that device without asking. When only one fits, it is added
  straight away, with no dialog. Those options templates are
  offered here only; they are not pages to swipe to, so the **Add page** button
  leaves them out. The new page's hardware **Back** button leads back to the
  page the button sits on, whatever the template itself puts there. Offered while
  **Long touch** and **Options pages** are both switched on for the remote (gear
  tab → Buttons), the button has no long touch yet, and an options template fits
  its device. Delete the options page and the long touch goes with it, so the
  button can be given a new one.

Every action you assign is also listed in the **Actions** tab, the library of actions
in use across all buttons and pages:

![The Action Library tab](images/action-library.png)

Open a row to rename it (the name tooltips are derived from), set its default icons, or
see every button it's assigned to. This is where you curate actions, not where you
create new ones — new actions are created by assigning them to a button first.

The vertical slider has its own card when selected: pick the entity it drives, what it
controls (brightness, volume, cover position — options depend on what the entity
supports). Its **Advanced** panel holds the **sensitivity**, 1–100 %: how far a full drag
moves the level. Left unset, lights use 100 % and volume 50 %. The slider is relative —
where you first touch it is the current level, and the level follows your drag from there.

![The vertical slider's own configuration](images/slider-config.png)

### Let an AI assistant build pages

lizaIP offers its own tools to the AI assistants in Home Assistant, so you can ask for a
page in your own words instead of building it button by button:

- *"Make me a page to control my shades."*
- *"Create a page which lets me control my Sonos in the Wohnzimmer."*
- *"Put the bedroom lamp on button 5 of the Licht page."*
- *"Call button 3 'Kino' and give it the Netflix logo."* — only the tooltip and the
  picture change; the button still does what it did.
- *"Swap buttons 1 and 4"*, *"move the Sonos page to the front"*, *"rename the Licht page
  to Lampen"*.

**Setting it up.** In Home Assistant, open **Settings → Voice assistants**, open the
conversation agent you use (Anthropic Claude, OpenAI, Google, Ollama …), and under
**Control Home Assistant** tick **liza** beside **Assist**. To use Claude Desktop or
Claude Code instead, add Home Assistant's **Model Context Protocol Server** integration and
choose **liza** as its API there.

**What the assistant does.** For a speaker, a TV or Hue lights
it uses the matching [template](#define-pages), bound to the device you named — "in the
Wohnzimmer" picks the speaker in that room. Otherwise it builds an ordinary page button by
button: each button gets an action, the entity it acts on, a short tooltip and an icon, and a
shade or lamp button can steer the vertical slider while it is selected. Either way the page
is added at the end of the remote's pages, as if you had made it yourself, and you can edit
it in the panel like any other.

**What it may not do.** It only sees and uses the entities you exposed to that assistant
(**Settings → Voice assistants → Expose**). Changing a remote needs an administrator account
behind the request. It never changes a page you did not name, and it deletes a page only
when it names both the page's number and its title.

### Config (gear tab)

The gear tab picks the remote's **theme** — which is where the page title and tooltip
font and size live — and a couple of button-wide behaviours, such as whether buttons
support **long touch** (a second action on press-and-hold).

![The Settings / gear tab — theme and long touch](images/settings-tab.png)

### Themes

A **theme** is one named set of the defaults the remote draws with: the colour
swatches you pick a tint from, the colours an on, off or unavailable button is
drawn in (and the default for one whose state says nothing), the font and size of titles and tooltips, and the default
on/off icons. You pick one per remote at the top of the gear tab's
**Appearance** page.

A theme only replaces what the integration would otherwise decide on its own.
A page's default colour, a button's own picture, colour or font, and the live
colour a lamp's brightness gives its icon all keep winning, so switching a
theme never overwrites a choice you made about a button or a page.

**Default** is built in and is what a remote that has never picked one uses.
Two more presets ship with the integration, and each changes something you
can see before you have coloured a single button: **Monochrome** draws
everything in grey and **High Contrast** uses bolder colours and larger text.

A palette on its own is invisible on a remote whose buttons you have not
coloured by hand, because an ordinary tile is drawn in `on`. A theme
meant to look different therefore sets that, not only its swatches.

#### Picking one

The card offers one row of themes. Each is shown as what it draws — its
colours, its title text at its own size, and its own on/off glyphs — so the
choice is made by looking rather than by reading a name. Click one and the
remote is given it at once.

**Result** underneath shows the whole remote under the theme you are trying:
the page title, a row of buttons in each colour, and the tooltip. Every
picture in it is drawn by the integration for this remote, so it is what the
device will show rather than an impression of it.

The pick is the whole gesture: there is no **Apply** to press afterwards and
no **Cancel**. Clicking the theme the remote is already on writes nothing, and
picking the one you came from puts it back.

A shipped theme is never changed. Each one carries only an eye and a copy
icon: the eye opens it read-only, the copy opens the custom editor with that
theme already loaded, so your changes become a theme of your own and the
original stays as it was. A theme of your own carries a copy icon, a pencil,
a download icon and a bin. The download saves the theme as `<id>.yaml`, the
same file it is kept as.

To add a theme file you were given, drag it onto the dashed **Create…**
tile at the end of the row: it lights up while the file is over it, and the
theme is added as one of your own. It never replaces a theme already there —
a name in use is taken up a number (*Monochrome 2*) — and a file that is not
a theme is refused with the reason. Clicking the tile still opens the editor
on a new theme.

The title and tooltip are the theme's, so there are no per-remote **Page
title** and **Tooltip** cards — there would be nothing to decide. Their fonts
and sizes are set in the theme's own **Text size** section.

#### Reading a theme that came with the integration

A preset shows three of its colours and a line of its text on the tile, which
is enough to pick one but not enough to copy it. Clicking the **eye** on a
preset opens it in the editor headed **View theme — <name>**, with every value
filled in and nothing editable: the palette with its hex codes, the three
state colours, both fonts and sizes, and the on/off icons. The sections still
open and close, so you can read the part you came for.

Nothing there can be saved, because the file ships with the integration and an
update would write over it. **Make a copy I can change** at the bottom hands
straight to the editor on a new theme of your own, started from what you were
reading.

#### Building one of your own

**Create…** at the end of the row opens the editor on a new theme, headed
**New theme** and ending in **Create theme**. It always starts a new file,
whatever the remote is wearing at the time. Make as many as you like. Pointing
at one of yours and clicking the pencil opens the same editor headed
**Edit theme — <name>**, ending in **Save**, so the two are never confused.

**Start from** picks the theme the draft begins as — any of the presets, or
**Blank** to start under no other theme's name. Either way the draft opens on
a full set of colours, sizes and icons, so every field is there to change.
Then name it: the name has to be free, and the editor says so under the field
while it is not.

Underneath are three sections, one per part: **Colours**, **Text size** and
**Icons**. Each opens to the fields that set that part by hand.
Setting one part leaves the other two alone, so a theme can take the colours
it started from and still have sizes of its own.

**Colours** sets two different things, and names them apart.

*Tile colour by state* is the tint a button takes by itself from what the
entity behind it is doing — **On**, **Off**, **Unavailable**, and **Anything
else** for a button with no entity at all.

These are what a button *falls back to*, not the last word. A theme sits below
every choice already made:

    built-in defaults → theme → settings → a page's icon colour
      → the button's own icon colour → the live entity

So a page given an icon colour draws in that colour rather than in the state
colour; an icon written with a colour of its own (`mdi:lightbulb?fg=blue`)
keeps it; and with **Tint icons with the light's colour** switched on, a lit
lamp's own colour wins over all of them. Picking a theme never overrides
something you set by hand — it only replaces what would otherwise be a
constant.

*Colours a page can be given* are the six swatches offered under a page's icon
colour. The caption above each says what colour it now holds, so a swatch
painted red reads **Red**. Behind them the integration keeps six fixed keys —
`white`, `yellow`, `blue`, `green`, `red`, `inactive` — which is what a
hand-written icon asks for, as `mdi:lightbulb?fg=white` does. A theme repaints
a key but never renames it. A page stores the colour it picked, not the key,
so repainting a swatch here leaves pages already set alone.

**Icons** follows the same rule: the glyph is the one a button falls
back to when it names none of its own. An icon set on
the button wins, and an empty field keeps the built-in glyph.

Rather than list every icon the integration knows, the section asks **which
action** you want to change the icons for, and then shows that action's own
icons only. A lamp offers **On** and **Off**; a mute button offers muted and
unmuted; an action that has no states of its own offers the one icon its
domain falls back to. The action is only a way of finding the icon — what the
theme stores is the icon itself, so a theme stays portable between remotes
that have entirely different actions.

Because you are looking through one action at a time, everything the theme
changes is listed under the fields as well, each with a cross to put it back.
That list is the record of what the theme does to icons, whichever action you
happen to be looking through.

**Save** writes it to `config/lizaip/themes/` as a file you can also edit by
hand, and applies it to the remote straight away, so **Result** shows what you
just built. Every remote already drawing with that theme is redrawn with the
edit. A theme of your own can be deleted from the editor or with its bin; the
remotes that were using it fall back to the default look at once.

A remote set up before the picker was simplified may still hold a mix of three
themes. It keeps drawing exactly as it did, and is shown as **Your earlier
mix** so the card tells the truth; its copy icon lifts the mix into a theme of
your own. Picking any theme replaces it.

#### Writing one by hand

Put a `.yaml` file in `config/lizaip/themes/` and restart Home Assistant. The
file name, without the extension, is the theme's id; `name:` is what the picker
shows. Every section is optional — leave one out and that part stays as it is.

```yaml
name: My Theme

colors:
  # The swatches the colour picker offers, in this order. A name of your own
  # invention is re-pointed everywhere, so a button set to `amber` follows the
  # theme; the built-in hues keep their colour so old pages do not change.
  palette:
    - { name: white, hex: "FFFFFF" }
    - { name: amber, hex: "FFB347" }
  # How an on, off or unavailable button is drawn, and `default` for one whose
  # state says nothing (no entity, or an action such as Next track). Quote
  # "on" and "off": YAML reads them bare as true and false.
  states:
    "on": "FFFFFF"
    "off": "8C8FA6"
    unavailable: "964A4C"
    default: "FFFFFF"

text:
  title:   { font: roboto-light, font_size: 48 }
  tooltip: { font: roboto-light, font_size: 24 }

icons:
  # Only the rows you want changed; everything else keeps its usual icon.
  domain_state_icons:
    light:
      "on": mdi:lightbulb-on
      "off": mdi:lightbulb-outline
  domain_icons:
    light: mdi:lightbulb
```

A theme can re-colour a name but never remove one, so a button already set to
a colour your palette leaves out still draws. A font a theme names but that is
not installed falls back to the default font until you add the file, exactly
as it does when you pick one yourself.

#### One colour for the whole remote

To put everything in a single colour, name a `tint:` instead of listing nine
colours:

```yaml
name: Forest
tint: "2ECC71"
```

The tint is what icons draw in, and every other colour name becomes a shade of
it — so a button already set to `blue` joins in rather than staying the one odd
colour on the page. The shades descend in brightness, and *unavailable* is the
dimmest of them: with one hue, a dead button can only be told apart by being
darker than everything else.

Anything you spell out under `colors:` still wins over the tint, so you can
take the ramp and pin one colour by hand:

```yaml
name: Forest
tint: "2ECC71"
colors:
  states:
    unavailable: "EA5A5C"
```

**Always put quotes around a hex colour.** YAML reads an unquoted `859900` as
a number and an unquoted `001122` as octal, and in both cases the colour never
arrives — the built-in one is kept and a warning naming the theme and the
colour is written to the Home Assistant log.

### Debug (bug tab)

The bug tab is where you look when the remote does not answer. **Reachability** pings
it and says whether it came back. **Traffic** counts every message between Home
Assistant and the remote since the panel was opened — how many were asked and
answered, how many timed out or were lost, and how long the round trip took — with
the most recent messages listed underneath, newest first. Nothing here changes the
remote; it only reports.

### Reporting a problem

Every screen of the panel has a **⋮** button — in the toolbar, and on each device in
the list. It offers two downloads and the way back:

![The ⋮ menu — two downloads and the way back](images/reporting-a-problem.png)

- **Download diagnostics** — everything a bug report needs, in one ZIP you can attach
  to a mail. There is nothing to assemble by hand and nothing to copy out of a log.
- **Download configuration** — a copy of your pages, buttons, action library,
  settings and your own themes, byte for byte as they are stored. No logs, nothing
  about your network, and nothing added: this is the one to keep as a backup, to
  compare against another remote, or to send when the question is about a template.
  It arrives at once, with no window to watch.
- **Restore configuration** — reads such a ZIP back in, so a configuration that was
  lost does not have to be built a second time. See below.

The ⋮ is the only place these live; there is no button in the gear tab.

While diagnostics are being collected, a window lists each part and ticks it off when
it lands, grouped by where it comes from: your configuration, the remote, Home
Assistant, the logs. Collecting takes a few seconds, most of it spent waiting on the
remote — which is why each of its requests is a line of its own, so you can see which
one is being waited on. You can close the window and carry on; collecting continues,
the download still starts on its own, and a small marker in the corner shows how far
it has come and brings the window back when you click it. When the bundle is ready
the download starts and the window closes itself, with a short message naming the
file.

Asking for diagnostics twice does not start a second collection — it brings the
running one's window back, and the ⋮ says how far it has come. A configuration
download can be started at any time, including while diagnostics are still running.

If something goes wrong, the window says what and offers **Try again**. Closing it
puts the matter away and the ⋮ offers the download again as usual. Closing the panel
or reloading the page stops a collection in progress — the bundle would have had
nobody to go to — so start it again when you come back.

The diagnostics ZIP contains:

- the configuration of this remote: its pages, what each button is bound to, and the
  action library — both as it is read and as the YAML files sit on disk;
- every setting that is not a page: the device entry's own data and options, the
  fonts installed, the icon rendering settings, the custom icon sets in use, and the
  model's blueprint and available templates;
- the remote's own report — its read-only endpoints, its log, which modules log at
  which level, and whether its HTTP API answered at all;
- the messages recently exchanged with the remote, including their content;
- the lines from Home Assistant's log that mention lizaip, plus the errors and
  warnings Home Assistant is currently holding;
- this remote's entities with their current state, the versions of Home Assistant,
  the integration and Python, every other custom integration installed, and how long
  this integration took to set up.

The ZIP unpacks into one folder. The four logs sit at the top, next to a
`summary.txt` that answers the first questions in a few lines — which remote, whether
its HTTP API answered, how large the configuration is, which versions are in play and
what could not be collected:

```
lizaip-diagnostics-…/
  summary.txt           the one-page overview
  README.txt            what every file is, and what is in it about your home
  manifest.json         what was collected, and the reason for anything that was not
  log_homeassistant.txt Home Assistant's log, the lines that mention lizaip
  log_device.txt        the remote's own log, as it reports it
  log_messages.json     the messages exchanged with the remote, with their content
  log_errors.json       the errors and warnings Home Assistant is holding
  remote/               the remote's own answers: report, per-endpoint output,
                        reachability and log levels
  homeassistant/        this remote's entities, the versions in play, and the device
                        page's own report
  configuration/        the stored configuration, every setting, and yaml/ — the
                        configuration files exactly as they sit on disk
```

A configuration download is a different shape: a folder named after the device id,
holding only the YAML files. **Restore configuration** reads it back in; dropping that
folder into `<config>/lizaip/` by hand still works as well. There is no README and no
summary — there is nothing to explain.

**Please read before sending.** The bundle names the entities your buttons act on —
your lights, media players and scripts, by their entity ids, both in the configuration
and in the messages exchanged with the remote. That is what makes a button doing the
wrong thing diagnosable, and it is the one part of the file that says anything about
your home. The Home Assistant log inside it is filtered to lines mentioning lizaip, so
other integrations' messages are not included. A `README.txt` inside the ZIP repeats
all of this.

If the remote is offline the download still works: the parts that could not be
collected are listed in `manifest.json` with the reason, and "the remote did not
answer" is frequently the most useful thing in the file.

The device page (**Settings → Devices & Services → lizaIP → *device name* → ⋮ →
Download diagnostics**) has Home Assistant's own diagnostics button as well. That one
produces a JSON file rather than the ZIP. It now carries nearly everything the ZIP
does — the settings, the fonts and icons, the remote's report and log levels, the
errors Home Assistant holds, and the lizaip lines from its log — and it opens with a
`summary` block that says whether the remote was answering and which parts of the file
were shortened to keep it readable in a browser. It is written to be safe to paste in
public: your entity ids are left out of the configuration and blanked out of the log
lines (`light.kitchen_ceiling` appears as `light.***`), and the content of the messages
exchanged with the remote is not included.

Send the ZIP from the panel if you were asked for diagnostics; it is the complete one.
The JSON is the one to attach to a public issue.

### Restoring a configuration

**⋮ → Restore configuration** opens one window that walks the whole job in three
steps — **Choose**, **Check**, **Restore** — named across the top so you can see how
much is left. The first asks for the file: choose it, or drop the ZIP onto the
window, and a bar shows it going up. It is the
one ZIP **Download configuration** saved: a configuration is many YAML files, but
they travel together inside that single archive, so that is all there is to hand
back. Both shapes are accepted: a configuration download, and a full diagnostics
bundle, which carries the same YAML files under `configuration/yaml/`, so a bundle
you sent in is also one you can come back from.

![The first step — choosing the ZIP to restore from](images/restore-config.png)

The file is read and checked before anything is touched: it has to be a ZIP, it has
to hold lizaIP's YAML, and every file in it has to parse. If it does not, the window
says why and stays open for another file; nothing has changed. What passes takes you
to the second step: a card with the file's name, the date it was downloaded and how
many pages it holds, and the pages themselves drawn in the order the remote shows
them — the real faces, with the icons of the buttons on them, under the page's
title and its number of buttons. An archive from another remote is taken without
comment: restoring across remotes is allowed, and the pages are simply taken
over. **Back** returns you to the picker, and
nothing has been written until you press **Restore**.

A restore **replaces** — it does not merge. Every page, button and the action library
of that remote are the archive's afterwards; anything created since is gone, and no
copy of it is kept. **Download configuration** first if there is anything in the
current one you may want back.

Themes are the one exception, because they are shared by every remote: the archive's
themes are added beside the device folders, and one you already have under the same
name is left exactly as it is.

Nothing is half-written on the way there. The new configuration is written into a
folder beside the live one and only then moved into place, so a restore that cannot
finish leaves the old configuration where it was rather than a mixture of the two.

The last step shows the restore as it happens, as a checklist of what Home Assistant
does in turn: write the configuration files, load them, clear the remote's pages and
send the pages back to it. A bar fills as the steps pass, and while the pages go out —
one device round trip each, so most of the wait — the window counts them ("Page 4 of
12").

The window cannot be closed while the restore runs. Once it is over it says how many
pages came back and waits for you to close it; closing it puts the keyboard back on
the panel rather than on the ⋮ the window was opened from.

Afterwards the panel reads the remote from scratch — pages, buttons, thumbnails and
the open editor all come from the restored configuration rather than from what was on
screen a moment ago — and the remote has been sent the whole thing anew, so its screen
matches without a restart. If the remote is offline the restore still succeeds — Home
Assistant holds the configuration either way — and the window says the remote gets the
pages as soon as it reconnects. If some pages did not reach it, the window says so too;
they are sent again at the next change or reconnect.

What a configuration download does **not** carry: the remote's connection settings,
the icon rendering options, the fonts you uploaded and who the remote is assigned to.
Those belong to the device entry rather than to the pages, and a restore leaves them
exactly as they are.

### Letting somebody else configure a remote

By default only a Home Assistant administrator sees the lizaIP panel. If you want the
person who actually uses a remote to set up its own pages and buttons without making
them an administrator of your whole house, assign the remote to them: open the **⋮**
of the remote and pick **Assign user…**. The window lists the active users without
administrator rights; switch on the ones who should configure this remote and press
**Save**.

Administrators always have access to every remote, so they are not listed. Somebody
with no login of their own cannot be assigned — give them a Home Assistant user
account first. Until there is at least one active user without administrator rights,
**Assign user…** is greyed out.

What changes for an assigned user:

- The **lizaIP** item appears in their sidebar. While somebody is assigned no remote
  at all, the item is hidden from them instead, so the panel is not something they
  have to ignore.
- They see only the remotes assigned to them — their panel's remote list is their
  own, and so is everything they can reach from it.
- They can do everything to those remotes that you can: pages, buttons, actions,
  images, the per-remote settings and the remote's own theme.
- They can download a configuration or a diagnostics bundle for their own remote and
  restore one onto it — it is their remote to look after. A bundle they build
  describes that remote rather than your installation: the log is filtered down to
  it, the error log every integration shares is left out, and the environment report
  keeps the versions without your configuration path or your list of custom
  integrations. The bundle's own README says so, so nobody reads a narrowed one as a
  complete one. If you need the whole picture, build the bundle yourself.
- They cannot add or remove a remote, use the debug tab, change the shared theme
  library, or see who else a remote is assigned to. Those stay with administrators.

Taking a remote away works the same way and takes effect at once: if their panel is
open when you save, the remote disappears from it without a reload.

> **This scopes the panel, not your house.** It decides which remotes somebody can
> configure — it does not narrow what those buttons may then do. An assigned user
> putting an action on a button can target any entity their own Home Assistant
> account is allowed to call a service on, exactly as they could from a dashboard.
> Home Assistant's own user and entity permissions are unchanged by this, and are
> still the thing that decides what anyone can actually switch on.

---

## How to use mdi, text, media

A button's **Icon**, its **Tooltip** and a page's **title** are edited the same way
and accept the same values: one plain text box, so anything in it can be copied and
pasted into another field. It accepts one of these schemes:

| Scheme | Shows | Example |
|---|---|---|
| `mdi:<icon-name>` | A [Material Design Icon](https://pictogrammers.com/library/mdi/) | `mdi:lightbulb`, `mdi:page-next` |
| `<set>:<icon-name>` | An icon from any icon set a dashboard plugin registered in Home Assistant, such as [custom-brand-icons](https://github.com/elax46/custom-brand-icons) or [hass-hue-icons](https://github.com/arallsopp/hass-hue-icons) | `phu:ceiling-fan`, `hue:bulb-group` |
| `logo:<name>` | A bundled brand logo or one of your own, in its native colours | `logo:sonos`, `logo:netflix`, `logo:my_logo` |
| `text:<content>` | Plain text, rendered as an image. Plain words need no prefix: `Kitchen` is stored as you typed it and drawn as text | `text:22°C`, `Kitchen` |
| `media:<url-or-path>` | A live thumbnail — album art, a camera snapshot, anything HA can fetch. Takes [options](#options-for-a-media-picture) such as `?size=200x200` | `media:${media_player.living_room.entity_picture}` |
| `history:<entity-id>` | A graph of an entity's recent history. `?hours=` or `?days=` sets how far back it looks | `history:sensor.outdoor_temperature`, `history:sensor.house_power?days=7` |
| `http(s)://…`, `/local/…` | A picture from a URL or from Home Assistant's `www` folder | `/local/kitchen.png` |

Editing works the same in all three fields:

- **Enter, or leaving the field, saves it.** Escape undoes the edit.
- **A suggestion list opens once you type an icon prefix** Home Assistant knows —
  `mdi:`, plus any icon set a dashboard plugin registered, such as `phu:`.
  Typing `logo:` lists bundled logos and your own files.
  Click a suggestion, or pick one
  with the arrow keys and Enter, and it is saved straight away. For anything else
  (words, a URL) no list gets in the way.
- **In a title naming several things, the list follows the caret.** Typing
  `logo:hue mdi:li` suggests lightbulbs for the part being typed, and picking one
  replaces only that part and leaves the field open, because a title of several
  parts is not finished by a single pick. Move the caret back into an earlier part
  to complete that one instead. A field holding one thing is still saved
  straight away.

A plain `mdi:` icon, as seen on an actual button here (next to the Sonos pages, this one
uses `mdi:page-next` for "go to the next page"):

![An mdi: icon button, next to logo: pages](images/panel-overview.png)

Notes:

- **An icon set needs its plugin.** A `<set>:` name only works if that set's
  dashboard plugin is installed; without it the request falls back to nothing
  (a blank icon).
- **Icon sets reach the remote through the editor.** Their shapes live in
  the browser (that is where the plugin runs), so the editor hands each one to
  the integration as you save it. A name a
  [variable](#how-to-use-variables-with-examples)
  makes up at run time (`hue:battery-${…}`) is fetched the next time you open
  the editor; until then the remote shows nothing for it.
- **`logo:` includes bundled brands and your own files.** Type `logo:` to see
  the available names, including `hue`, `netflix`, `sonos` and `spotify`.
  Add a colour (`logo:sonos?fg=white`) to render an SVG monochrome instead of in
  its original colours. See [Adding your own logos](#adding-your-own-logos).
- **`text:` always keeps room for accents and tails.** The image is cut to the highest
  any letter of the font can reach (`Ä`) and the lowest (`g`), whether or not the text
  contains such letters, so two short labels of different shape (`Hi` vs `Hg`) stay the
  same height, stand on the same line, and a row of text buttons doesn't jitter.
- **A space puts things next to each other** — `logo:sonos Küche` draws the brand
  mark *and* the room. See
  [Combining several things in one picture](#combining-several-things-in-one-picture).
- **`media:`** is how live thumbnails — a Sonos page's album art, for instance — get
  onto a button; it is usually filled in automatically by a template page rather than
  typed by hand. To scale it or change how it is drawn, see
  [Options for a `media:` picture](#options-for-a-media-picture).

### Adding your own logos

Logos go beside your custom fonts: fonts live in `/config/www/fonts/`, and
logos in **`/config/www/logos/`**. If your Home Assistant configuration directory
is elsewhere, use its `www/logos/` folder instead.

1. Create `www/logos/` inside your Home Assistant configuration directory if it
   does not exist.
2. Copy an SVG or PNG into it, for example `my_logo.png`. Keep files directly in
   this folder, not in subfolders.
3. In a button's **Icon**, its **Tooltip**, or a page's **title**, type
   `logo:my_logo`, or start with `logo:` and choose it from the suggestions.
   Leave off the filename extension.

```text
/config/www/
  fonts/
  logos/
    my_logo.png
    my_logo_wide.png
```

New files are available without restarting Home Assistant and survive integration
updates. Names are case-sensitive; use ASCII letters, digits, `_`, `-`, `+` or
`.` without spaces, a leading dot or `..`. Use lowercase `.svg` and `.png`
extensions. A transparent background usually works best.

**Colours and shapes.** PNG files keep their own colours; SVGs are drawn
monochrome (for example `logo:my_logo?fg=white`, or the default foreground
colour). An optional `my_logo_wide.png` or `my_logo_wide.svg` is chosen
automatically when its proportions fit the canvas better. Write
`logo:my_logo_wide` to select it explicitly.

**Replacing a bundled logo.** A user file with the same name wins over the
bundled logo, including its whole upright/wide family. Supply any variants you
want to keep; missing variants are not borrowed from the bundle. Remove your
override files to use the bundled logo again.

**After replacing a file**, the next uncached request reads the new image.
Existing images can remain cached by clients for up to an hour.

> **Public files:** Home Assistant also serves these files under
> `/local/logos/`, just as it serves fonts under `/local/fonts/`. Do not put
> private images in this directory.

### Options for a `media:` picture

A `media:` picture is drawn as large as fits the field's size (a tile is 50×52), keeping
its own proportions: a square cover in a title stays square. Add options after a `?`,
joined with `&`, like any web address:

```
media:https://cdn-profiles.tunein.com/s8007/images/logoq.png?t=160780&size=200x200
media:${_device.entity_picture}?size=200x200&bg=black
```

| Option | Does | Example |
|---|---|---|
| `size` | Draws the picture at exactly that size, in pixels — stretched to it unless `fit=contain` | `size=200x200`, `size=200` |
| `fit` | `contain` keeps the picture's proportions inside the size, `fill` stretches it to the size. Without a `size` it is `contain`, with one `fill` | `fit=contain` |
| `box` | Answers with one piece of it: `x,y,w,h` of the sized picture | `box=60,62,60,62` |
| `mode` | `dark` (the default) or `light` background rendering | `mode=light` |
| `fg` | Tint colour, for a monochrome picture; a gradient runs through its colours, evenly spaced, top to bottom | `fg=white`, `fg=FF8800`, `fg=linear_gradient(FFD700,FF4500)` |
| `bg` | Background colour behind the picture; a gradient runs through its colours, evenly spaced, top to bottom and rounds the corners | `bg=black`, `bg=linear_gradient(FBE3A0,F2B14C)` |
| `crop` | `0` keeps the padding around the picture | `crop=0` |
| `alpha` | `1` keeps the picture's transparency | `alpha=1` |
| `percent` | Fill level `0`–`100`: the lower part stays solid, the part above is dimmed | `percent=40` |

These options are taken out of the address before the picture is fetched, so the
picture's own server never sees them. Everything else in the address goes to that server
unchanged (`t=160780` above).

- **A second `?` is fine.** A variable such as `${_device.entity_picture}` usually
  already ends in a query of its own (`…?token=…`). Write `?` anyway; a second one
  counts as `&`.
- **Quotes keep an address exactly as written.** If the picture's server uses one of
  the option names itself — say it takes its own `size=` — put the address in quotes,
  `"…"` or `'…'` (the same at both ends). Everything inside goes to that server; only
  what follows the closing quote is an option:

  ```
  media:'https://host/logo.png?size=2000'?size=200x200&percent=50
  ```

  Here `size=2000` is sent to `host`, and the picture is drawn at 200×200, half filled.
- **`size` takes pixels or a name.** `200x200`, `200`, or one of the sizes the
  remote itself uses: `tile` (50×52), `title` (200×50), `tooltip` (200×40). Anything
  else — `size=large` — is not an option and goes to the picture's server as part of
  the address.
- **A `percent` written here wins** over the fill level the button would show on its
  own (a lamp's brightness, for instance).
- **`box` spreads one picture over several buttons.** See
  [Spreading one picture over several buttons](#spreading-one-picture-over-several-buttons).
- **The options work on any picture, not only `media:`.** `mdi:battery?size=tile`,
  `logo:hue?fg=white`, and the words a variable resolves to:
  `${sensor.kitchen_battery}?size=tile` draws the battery level at tile size. Words
  that merely end in a question mark stay a question — only a `?` followed by at
  least one option is read as one. Anything in that query the remote does not
  know — a typo such as `?size=tile&1rea` — is dropped, and the options beside it
  still apply.
- **Words are made to fit the size asked for.** "91 %" at tile size is drawn
  smaller so all of it shows, rather than running off the side. The lettering is
  only ever made smaller, never bigger, so two tiles beside each other keep the
  same size, and it stops where it would become unreadable. Write a `font_size=` to
  say the size yourself — words wider than their strip are then left wide, which is
  what lets the remote scroll a long page title.

**Colour names.** `fg=` and `bg=` take a 6- or 8-digit hex (`FF8800`, `FF880080`) or one
of these names: `white`, `black`, `yellow`, `blue`, `green`, `red`, `inactive`,
`transparent` — plus four named for a *state* rather than a hue, for tinting a tile by
what the thing behind it is doing:

| You write | Draws | Means |
|---|---|---|
| `fg=on` | plain white | on, running, open |
| `fg=off` | a grey | off, idle, closed |
| `fg=unavailable` | a dimmed red | not answering |
| `fg=default` | plain white | nothing to say: no entity, or an action like Next track |

`on` is simply the default foreground, white: a tile that is on is the normal case,
and a page reads calmer when only the departures from normal carry a hue. `unavailable`
is deliberately duller than `red`: an entity that has gone missing is not an alarm, and
at alarm strength every dead tile shouts louder than the one thing that is actually
wrong. The three are not offered as one-click swatches in the panel's colour picker —
each draws a colour already on offer there — but they are accepted wherever a colour is
typed.

### Spreading one picture over several buttons

One picture can cover a block of buttons: each button carries the same address and
takes a different piece of it. Two options do the work — `size` scales the whole
picture, `box` says which piece to show:

```
media:/local/art.png?size=180x186&box=60,62,60,62
```

`box` is four numbers, `x,y,w,h`: `x,y` is where the piece starts, counted from the
top left of the scaled picture, and `w,h` is how big it is.

**Laying out a grid.** Decide the tile size first, then multiply:

1. A tile on the remote is 60×62. For a 3×3 block, scale the picture to
   3 × 60 = 180 wide and 3 × 62 = 186 high: `?size=180x186`.
2. The tile in column *c*, row *r* (both counted from 0) starts at
   `x = c × 60`, `y = r × 62`.

| | Column 0 | Column 1 | Column 2 |
|---|---|---|---|
| **Row 0** | `box=0,0,60,62` | `box=60,0,60,62` | `box=120,0,60,62` |
| **Row 1** | `box=0,62,60,62` | `box=60,62,60,62` | `box=120,62,60,62` |
| **Row 2** | `box=0,124,60,62` | `box=60,124,60,62` | `box=120,124,60,62` |

The same works for any block — two buttons side by side are `?size=120x62` with
`box=0,0,60,62` and `box=60,0,60,62`.

The **Sonos Cover** template is this grid ready-made: the playing track's cover across
buttons 1–3, 5–7 and 9–11, each tile `${_device.entity_picture}?size=180x186&box=…`.

**Good to know**

- **The piece always comes back in the size the box named.** Where it reaches past
  the picture it is empty rather than short, so a picture whose size does not divide
  evenly still gives a grid that lines up.
- **The piece is never trimmed to what is drawn on it.** A tile that is mostly empty
  keeps its size, so it stays in line with the tiles beside it.
- **A `bg=` fills the piece**, not the picture it was cut from.
- **The pieces are separate pictures to the remote**, each cached under its own
  address — changing one button's box leaves the others alone.
- **It is not only for `media:`.** Any picture takes a box, so `/local/art.png` or a
  variable resolving to an address works the same way.
- **`box` needs four whole numbers.** Anything else is not read as an option, and
  goes to the picture's own server as part of the address.

### Combining several things in one picture

An Image, a tooltip or a page title may name several things separated by spaces; they
are drawn side by side in one picture, in the order written.
Existing titles that use `+` or `-` as a separator need it removed; it is
now displayed as text.

| You write | The remote shows |
|---|---|
| `logo:sonos Küche` | the Sonos mark, then the word "Küche" |
| `mdi:lightbulb Wohnzimmer` | a bulb, then "Wohnzimmer" |
| `logo:hue text:Hue mdi:lightbulb` | the Hue mark, the word "Hue" and a bulb |
| `phu:ceiling-fan text:Fan` | the fan icon, then "Fan" |
| `logo:sonos ${_device}` | the Sonos mark, then the name of the page's device |
| `${_device.entity_picture} logo:sonos ${_device.friendly_name}` | the cover now playing, the Sonos mark and the player's name |
| `mdi:thermometer ${sensor.outdoor_temperature}` | a thermometer, then "21.5 °C" |
| `mdi:play mdi:pause` | two icons sharing the space |

**Where a part starts.** A word shaped like a source — `mdi:`, `logo:`, `text:`,
`media:`, `phu:` or any other icon set — always starts a new part. After `logo:` and
`mdi:` (whose names never contain a space) plain words start a `text:` part on their
own, so `logo:sonos Küche` needs no `text:`. After anything else, spell the words out
with `text:`: `phu:ceiling-fan Fan` would be read as one icon named "ceiling-fan Fan",
and a picture — `media:`, an HA path such as `/local/a.png`, or an `http(s)://` address —
ends at the first space (write a space inside an address as `%20`). Words that follow a `text:` part belong to it,
so `text:Living room` is one phrase. A variable is replaced before the picture is
split, so a device name with spaces stays one name.

**How the parts are laid out.**

- **The words always keep room for accents and tails.** A picture with words is as tall
  as the font can reach above and below the line the letters sit on, whether or not
  the name has an `Ä` or a `g`, so titles and buttons line up.
- **Icons and logos stand on that baseline and are as tall as a capital letter**
  in the font size the words are drawn at, plus one pixel above and one below so
  they do not look smaller than the letters. The words themselves do not matter:
  next to `.` or `--` a bulb is as big as next to `Wohnzimmer`.
- **Beside a logo or icon the words have a fixed size** (32 px in a page title, or the
  title font size if that is smaller), so a name looks the same next to any mark. A row
  wider than the title bar is simply wider, and the remote scrolls it; only a very long
  name is cut short with `…`. Words on their own still shrink to fit the bar, down to
  32 px.
- **On a square button** a single mark followed by words is stacked instead: the mark
  on top, the words below, shrunk and cut short with `…` to fit the width. Anything
  else — three parts, or the words first — is drawn in a row.
- **Marks without words** (`mdi:play mdi:pause`) share the space evenly and are
  centred.
- **Colour.** The page or button colour applies to the words and to the icons; a
  `logo:` beside other parts keeps its brand colours.

For the full technical reference — query parameters, available fonts, icon tinting —
see the
[Image Server section of the developer README](https://github.com/liza-home/home-assistant/blob/main/custom_components/lizaip/README.md#image-server-imgserv).

---

## How to use variables with examples

A button's **Tooltip**, a button's **Icon**, and a page **title** can all show the
current value of any Home Assistant entity, by writing its entity ID inside `${…}`:

```
${sensor.outdoor_temperature}        → 21.5 °C   (state, with its unit)
${weather.home.temperature}          → 18        (one attribute, no unit)
${weather.forecast_home}             → Partly cloudy (a weather condition, in your language)
```

**Worked examples**

| Field | You write | The remote shows |
|---|---|---|
| Tooltip | `Outside ${sensor.outdoor_temperature}` | Outside 21.5 °C |
| Tooltip | `Battery ${sensor.lizaip_1c63499a7193_battery}` | Battery 85 % |
| Tooltip | `${media_player.living_room.media_title}` | the song that is playing |
| Icon | `text:${weather.home.temperature}°` | 18° |
| Icon | `mdi:battery ${sensor.lizaip_1c63499a7193_battery}` | a battery mark beside 85 % |
| Icon | `${weather.forecast_home}` | the current weather as an icon (`mdi:weather-partly-cloudy`, …) |
| Tooltip | `Today ${weather.forecast_home}` | Today Partly cloudy |
| Icon | `mdi:${sensor.lizaip_battery_icon}` | an icon chosen by a template helper |
| Page title | `Living room ${sensor.living_room_temperature}` | Living room 22 °C |
| Page title (template page) | `${_device}` | the name of the device (or hub) the page is bound to |
| Page title (template page) | `Vol ${round(_device.volume_level * 100)}%` | Vol 12% |
| Tooltip (Sonos template page) | `${_device.media_title_prev}` | Endless Summer — the previous track (see [Track names](#track-names-current-previous-next)) |
| Tooltip (template page) | `${_device} ${round(_device.volume_level * 100)}%` | Living Room TV 12% |
| Tooltip (Hue template page) | `${_device} ${_device.sw_version}` | Hue Bridge 1.56.0 |
| Tooltip (template page) | `${_device} · ${_device.area_name}` | Living Room TV · Living Room |
| Tooltip (page you made yourself, on a play/pause button) | `${_device.media_title}` | the song the button's player is playing |

**On a template page, `${_device}` is always the page's own device.** Whatever page it is written on,
and whichever field — the title, a button's image, its tooltip, an action's icon —
it means the one device that page is bound to: the Sonos speaker, the Android TV,
the Hue bridge. It never means the light a particular button happens to switch.

**On a page you made yourself**, which is bound to nothing, a button's
`${_device…}` means what that button controls: on a play/pause button for the
living-room speaker, `${_device.media_title}` is the song it plays and
`${_device}` the speaker's name. A button that controls nothing reads nothing.

One rule decides where each one is read from: **what only the device knows
comes from the device; everything an entity can answer comes from the
entity.**

These are facts about the device itself — nothing but the device knows them —
and they answer on *every* template page:

| You write | Shows |
|---|---|
| `${_device.area_name}` | the room it is filed under, `Office` |
| `${_device.friendly_name}` | its name, `Living Room` — the same as `${_device}` |
| `${_device.label_names}` | the labels stuck on it, `Favourites, Test` |
| `${_device.manufacturer}` | who made it, `Signify` |
| `${_device.model}` | the model, `BSB002` |
| `${_device.sw_version}` | the firmware it runs, `1.56.0` |

Home Assistant leaves rooms unassigned unless you set them, so
`${_device.area_name}` is often blank. Set one under **Settings → Areas** and
it fills in. Where a single entity is filed somewhere other than its device,
the entity's room wins.

A **room is also where a zone from your lights lands**: a Hue room or zone is
imported by Home Assistant as an area, so `${_device.area_name}` is what names
it. A Sonos zone is the speaker itself, so that is `${_device}`. A Home
Assistant **zone** is a different thing again — a circle drawn on a map, which
a phone moves in and out of — and nothing a remote page is bound to can be in
one, so there is no token for it.

`${_device.label_names}` reads the labels you set under **Settings → Areas,
labels & zones → Labels**. Several are listed alphabetically, separated by
commas. A label on the entity itself wins over one on its device. It is
plural, and spelled apart from Home Assistant's own `label_name`, which takes
one label and gives back its name.

Everything else — `${_device.volume_level}`, `${_device.source}`,
`${_device.media_title}` — is an **attribute of the page's entity**. A page bound
to a hub has no entity of its own (a bridge is not a thing with a state), so
attributes stay blank there while the facts above still answer: on a Hue page
`${_device}` names the bridge and `${_device.sw_version}` gives its firmware.

Type `${_device.` in any of these fields and the editor lists them with
what each one says beside it, so you can see that `model` is `BSB002` before
you pick it. They are listed alphabetically. A fact the integration never
filled in is listed with nothing beside it — which is what it will draw.

### The name

`${_device}` is the name of the device the page is bound to. It reads the same
on every page — a Sonos page, a Hue page, any other — so the same thing
written on two pages answers the same way.

`${_device.friendly_name}` is the same name written out in full, and is
offered in the list of facts above beside the room and the model. Use
whichever reads better: `${_device}` where the line is already crowded,
`${_device.friendly_name}` where it sits next to its neighbours and you want
to see at a glance what it is.

| You write | Reads | On a Sonos page |
|---|---|---|
| `${_device}` | the device's name | Living Room |
| `${_device.friendly_name}` | the same, written out | Living Room |
| `${media_player.kueche.friendly_name}` | that entity's own name | Living Room Media Player |

An entity can be named differently from its device — rename the player alone
and the two part ways. When you want the entity's name rather than the
device's, name the entity in full, as the last row does.

The device's name is the one the user gave it, then the integration's. A hub
whose bridge cannot be found falls back to its config entry's title, which is
a label over the integration and often carries a serial (`Hue Bridge
ecb5fa2ae5d6`).

> Either way the name is the page's own. To name some *other* entity, write it
> out in full: `${media_player.kitchen.friendly_name}`.

### Track names: current, previous, next

On a page built around a media player (a template page such as Sonos), these name the
tracks. Type `${_device.` in a tooltip and the editor offers them.

| You write | Shows |
|---|---|
| `${_device.media_title}` / `${_device.media_artist}` | the track playing now, its artist |
| `${_device.media_title_prev}` / `${_device.media_artist_prev}` | the track before it (where **Previous** goes) |
| `${_device.media_title_next}` / `${_device.media_artist_next}` | the track after it (where **Next** goes) |
| `${_state} - ${_device.media_title}` | Pause - Bohemian Rhapsody |

- **Previous and next are Sonos only** — no other kind of player tells Home Assistant
  what is in its queue. For each Sonos speaker a button or template page points at,
  lizaIP keeps a sensor named after it, `sensor.<speaker>_queue` (for
  `media_player.kitchen`: `sensor.kitchen_queue`), with `next_song`, `next_artist`,
  `prev_song` and `prev_artist`. You can use it anywhere, like any sensor:
  `${sensor.kitchen_queue.next_song}`.
- **On any page**, `${_queue.next_song}`, `${_queue.next_artist}`, `${_queue.prev_song}`
  and `${_queue.prev_artist}` read the queue of the speaker the *button* points at,
  rather than the page's player.
- **Empty rather than wrong.** With shuffle on, on radio or line-in, or at either end of
  a queue that does not repeat, there is nothing honest to name, and the value is
  empty — and so is a tooltip that holds nothing else. With **repeat one**, the next
  track is the one playing.

### Words in the remote's language

`{translate: …}` writes a word in the language the remote is set to (its **Language**
option, else Home Assistant's), in a **Tooltip**, an **Icon** or a page **title**:

| Field | You write | The remote shows (German) |
|---|---|---|
| Tooltip | `{translate: volume}` | Lautstärke |
| Tooltip | `{translate: Volume Up} ${sensor.tv_volume}` | Lauter 40 |
| Icon | `text:{translate: volume}` | Lautstärke, drawn as the tile |

The word inside is the English one or its key — `{translate: Volume Up}` and
`{translate: volume_up}` are the same. It works for the words the integration already
translates for buttons and page titles (Volume, Next, Power, Playlists, …); a word it does
not know is shown as you wrote it. Change the remote's language and the words follow.

### Calculating with variables

Inside `${…}` you can calculate with numbers and variables. The result is a plain
number, without a unit, so you add the unit yourself:

| You write | Reads (for the values shown) | What it does |
|---|---|---|
| `${sensor.power / 1000} kW` | 1.25 kW (power 1250) | divide |
| `${sensor.outdoor_temperature * 9 / 5 + 32} °F` | 70.7 °F (21.5) | `* / %` before `+ -`, as usual |
| `${(sensor.a + sensor.b) / 2}` | 20.5 (19 and 22) | brackets |
| `${sensor.minutes % 60}` | 15 (75 minutes) | `%` is the remainder of a division |
| `${-sensor.offset}` | -3 (3) | a leading minus |
| `${round(sensor.outdoor_temperature)}°` | 22° (21.5) | round to a whole number |
| `${round(sensor.outdoor_temperature, 1)}` | 21.8 (21.75) | round to 1 decimal (0–6) |
| `${min(sensor.x, 100)}`, `${max(sensor.x, 0)}` | the smaller / larger value | any number of values, at least two |
| `${abs(sensor.x - 20)}` | 1.5 (21.5) | the distance from 20, without the sign |
| `${round(light.desk.brightness * 100 / 255)}%` | 50% (brightness 128) | an attribute in a calculation |
| `Vol ${round(_device.volume_level * 100)}%` | Vol 12% | the page's own device, on a template page |

- **Functions:** `round(x)` or `round(x, decimals)`, `min(…)`, `max(…)`, `abs(x)`.
  `round` rounds half away from zero, the way people do: 2.5 becomes 3, -2.5 becomes
  -3. Function names are not case-sensitive; other functions (`floor`, `int`, …) are
  not available.
- **Operators:** `+`, `-`, `*`, `/`, `%` and brackets. Without `round`, a result keeps up
  to six decimals: `${light.desk.brightness * 100 / 255}` reads 50.196078.
- **Anything that is not a number reads as nothing:** a state like `on` or `eco`, an
  entity that does not exist or is unavailable, a division by zero, or a typo. The
  calculation then drops out of a tooltip, and an image with it falls back, exactly
  like any variable without a value.
- **Icon names.** Because the result is a bare number, a calculation can pick an icon
  without a template helper: `mdi:battery-${max(10, min(90, round(sensor.battery / 10) * 10))}`
  turns 87 % into `mdi:battery-90` and keeps it between `battery-10` and `battery-90`.
  For anything more involved — choosing between differently named icons, night
  variants — use a template helper, as below.

`${_device}` works the same in a template page's tiles, state icons and tooltips, and in the
icons of the actions its buttons run. Typing `${` in a template page's title, image or tooltip field also suggests `_device`, and after `${_device.`
the attributes of the page's entity. A hub page has no entity, so there only
the facts above are suggested.

The editor itself shows you the live value as you type — the hint line under the field
reads what the text currently resolves to, exactly as seen here while editing a
tooltip:

![The tooltip field's hint line shows the live, resolved value](images/variable-hint.png)

Values stay current (updated within ~2 seconds of a change), missing values are left
out rather than shown as an error, and units are only included in plain text — not
inside an icon name, since `mdi:battery-80 %` isn't a valid icon.

### Using a variable to generate an icon

Every icon field reads variables the same way — the button's **Icon**, its per-state
**Button icons**, and the icons of an action (its own icon and one per state, edited in
the action editor). The hint line under each field shows what it reads right now. A
variable with no value never leaves a broken icon: a per-state icon falls back to the
action's icon for that state, and that in turn to the icon the action would show anyway.

A variable can sit inside an **Icon** field, not just a tooltip — `${sensor.x}` as the
whole Image makes the button draw that value as a picture, and `${sensor.x}` inside an
`mdi:` name picks a different icon depending on the value. The catch: an icon name has
to match an existing icon *exactly*. Battery icons, for example, only exist in steps of
ten (`mdi:battery-10` … `mdi:battery-90`, plus `mdi:battery` for full and
`mdi:battery-outline` for empty), while a battery sensor reports every percent — so
`mdi:battery-${sensor.…_battery}` would ask for `mdi:battery-87`, which doesn't exist
and falls back to a blank icon.

The fix is a small Home Assistant **template helper**: an entity whose whole job is to
turn a raw value into the icon name you actually want, which the button's Icon field
then just references.

1. In Home Assistant open **Settings → Devices & services → Helpers → Create helper →
   Template → Template a sensor**.
2. **Name:** `lizaIP battery icon` — this creates the entity `sensor.lizaip_battery_icon`.
3. **State template** — replace `sensor.lizaip_1c63499a7193_battery` with your remote's
   own battery sensor:

   ```jinja
   {% set b = states('sensor.lizaip_1c63499a7193_battery') | int(-1) %}
   {% if b < 0 %}android
   {% elif b >= 95 %}battery
   {% elif b < 5 %}battery-outline
   {% else %}battery-{{ ((b / 10) | round(0) | int) * 10 }}
   {% endif %}
   ```

   Leave unit, device class and state class empty. The preview at the bottom of the
   dialog should show something like `battery-80`. A sensor with no value names
   `android` instead, so a missing reading shows a placeholder rather than a blank.
4. **Submit**, then in the lizaIP editor set the button's **Icon** (or a page title) to

   ```
   mdi:${sensor.lizaip_battery_icon}
   ```

   The helper returns the name only, so `mdi:` goes in front of it. (A helper that
   returns the whole `mdi:battery-80` works too — then write
   `${sensor.lizaip_battery_icon}` on its own.) Add a tooltip such as
   `Battery ${sensor.lizaip_1c63499a7193_battery}` alongside it for the exact number.

If you prefer YAML, the same helper in `configuration.yaml` — this version also shows a
charging icon while the remote sits in its charger:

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

#### Template: Wi-Fi signal icon

Wi-Fi icons come in four bars (`mdi:wifi-strength-1` … `mdi:wifi-strength-4`), plus
`mdi:wifi-strength-outline` for no bars and `mdi:wifi-strength-off-outline` when the
device is offline. A signal sensor (ESPHome's *WiFi Signal*, a router's per-client
sensor, …) reports dBm — a negative number, closer to 0 is better — so the helper maps
it onto bars. Replace `sensor.living_room_wifi_signal` with your own sensor:

```jinja
{% set s = states('sensor.living_room_wifi_signal') %}
{% if s in ['unavailable', 'unknown', 'none', ''] %}mdi:wifi-strength-off-outline
{% else %}
  {% set dbm = s | float %}
  {% if dbm >= -55 %}mdi:wifi-strength-4
  {% elif dbm >= -67 %}mdi:wifi-strength-3
  {% elif dbm >= -75 %}mdi:wifi-strength-2
  {% elif dbm >= -85 %}mdi:wifi-strength-1
  {% else %}mdi:wifi-strength-outline
  {% endif %}
{% endif %}
```

Name the helper e.g. `lizaIP wifi icon` (entity `sensor.lizaip_wifi_icon`) and set the
button's **Icon** to `${sensor.lizaip_wifi_icon}`; a tooltip of
`${sensor.living_room_wifi_signal}` adds the exact reading.

If your sensor reports signal **quality in %** instead of dBm, replace the inner
`if` block with:

```jinja
  {% set q = s | int %}
  {% if q >= 80 %}mdi:wifi-strength-4
  {% elif q >= 60 %}mdi:wifi-strength-3
  {% elif q >= 40 %}mdi:wifi-strength-2
  {% elif q >= 20 %}mdi:wifi-strength-1
  {% else %}mdi:wifi-strength-outline
  {% endif %}
```

As YAML in `configuration.yaml`:

```yaml
template:
  - sensor:
      - name: "lizaIP wifi icon"
        state: >
          {% set s = states('sensor.living_room_wifi_signal') %}
          {% if not has_value('sensor.living_room_wifi_signal') %}mdi:wifi-strength-off-outline
          {% else %}
            {% set dbm = s | float %}
            {% if dbm >= -55 %}mdi:wifi-strength-4
            {% elif dbm >= -67 %}mdi:wifi-strength-3
            {% elif dbm >= -75 %}mdi:wifi-strength-2
            {% elif dbm >= -85 %}mdi:wifi-strength-1
            {% else %}mdi:wifi-strength-outline
            {% endif %}
          {% endif %}
```

#### Weather: no template needed

A `weather.*` entity is understood directly. Its state is a condition code such as
`partlycloudy`, so lizaIP translates it for you:

| Where the variable sits | `${weather.home}` becomes |
|---|---|
| Icon, on its own: `${weather.home}` | `mdi:weather-partly-cloudy` — the condition's icon |
| Icon, after `mdi:` or `mdi:weather-` | the same icon (`mdi:weather-${weather.home}` works for every condition, `clear-night` included) |
| Tooltip, page title text, `text:` image | `Partly cloudy` — the condition as Home Assistant names it, in your language |
| An attribute, e.g. `${weather.home.temperature}` | the value as stored (`18`) |

`exceptional` is drawn as `mdi:weather-cloudy-alert`. A condition lizaIP doesn't know
is shown as-is.

#### Template: weather icon with night variants

Only if you want more than the built-in mapping — e.g. a moon instead of a sun after
sunset, or your own icon choices — use a template helper. It looks the condition up
and swaps in the night variants once the sun has set. Replace `weather.home` with your
own weather entity:

```jinja
{% set icons = {
  'clear-night': 'weather-night',
  'cloudy': 'weather-cloudy',
  'exceptional': 'weather-cloudy-alert',
  'fog': 'weather-fog',
  'hail': 'weather-hail',
  'lightning': 'weather-lightning',
  'lightning-rainy': 'weather-lightning-rainy',
  'partlycloudy': 'weather-partly-cloudy',
  'pouring': 'weather-pouring',
  'rainy': 'weather-rainy',
  'snowy': 'weather-snowy',
  'snowy-rainy': 'weather-snowy-rainy',
  'sunny': 'weather-sunny',
  'windy': 'weather-windy',
  'windy-variant': 'weather-windy-variant',
} %}
{% set night = is_state('sun.sun', 'below_horizon') %}
{% set c = states('weather.home') %}
{% if night and c == 'sunny' %}{% set c = 'clear-night' %}{% endif %}
{% if night and c == 'partlycloudy' %}mdi:weather-night-partly-cloudy
{% else %}mdi:{{ icons.get(c, 'weather-cloudy-alert') }}
{% endif %}
```

`mdi:weather-cloudy-alert` stands in when the entity is unavailable or reports a
condition the table doesn't know. Name the helper e.g. `lizaIP weather icon`
(entity `sensor.lizaip_weather_icon`) and use it like the others:

| Field | You write | The remote shows |
|---|---|---|
| Icon | `${sensor.lizaip_weather_icon}` | the current weather as an icon, a moon at night |
| Tooltip | `${weather.home.temperature}°` | 18° |
| Page title | `${sensor.lizaip_weather_icon}` | the weather icon as the page's title |

As YAML in `configuration.yaml`, paste the same template under `state: >`:

```yaml
template:
  - sensor:
      - name: "lizaIP weather icon"
        state: >
          {% set icons = {'clear-night': 'weather-night', 'cloudy': 'weather-cloudy',
             'exceptional': 'weather-cloudy-alert', 'fog': 'weather-fog',
             'hail': 'weather-hail', 'lightning': 'weather-lightning',
             'lightning-rainy': 'weather-lightning-rainy',
             'partlycloudy': 'weather-partly-cloudy', 'pouring': 'weather-pouring',
             'rainy': 'weather-rainy', 'snowy': 'weather-snowy',
             'snowy-rainy': 'weather-snowy-rainy', 'sunny': 'weather-sunny',
             'windy': 'weather-windy', 'windy-variant': 'weather-windy-variant'} %}
          {% set night = is_state('sun.sun', 'below_horizon') %}
          {% set c = states('weather.home') %}
          {% if night and c == 'sunny' %}{% set c = 'clear-night' %}{% endif %}
          {% if night and c == 'partlycloudy' %}mdi:weather-night-partly-cloudy
          {% else %}mdi:{{ icons.get(c, 'weather-cloudy-alert') }}
          {% endif %}
```

The same pattern — a template helper that maps a raw state to the nearest valid icon
name — works for anything with stepped icons:

| Source value | Stepped icon names | Helper maps … |
|---|---|---|
| Battery % | `mdi:battery-10` … `-90`, `mdi:battery`, `mdi:battery-outline` | percent → nearest ten |
| Wi-Fi signal | `mdi:wifi-strength-outline`, `-1` … `-4`, `mdi:wifi-strength-off-outline` | dBm or % → 0–4 bars ([template](#template-wi-fi-signal-icon)) |
| Weather state | `mdi:weather-sunny`, `mdi:weather-rainy`, `mdi:weather-partly-cloudy`, … | built in: `${weather.home}` alone is its icon ([details](#weather-no-template-needed)); a helper only for night variants ([template](#template-weather-icon-with-night-variants)) |

This same technique — more detail, plus the full battery walkthrough — is also in
[*An icon that follows a value — the battery level*](https://github.com/liza-home/home-assistant/blob/main/README.md#an-icon-that-follows-a-value--the-battery-level)
in the README.

---

## Reference

### Supported devices

- **lizaIP remote** by ruwido austria GmbH (model `3029-000`), with Wi-Fi.
  Each remote is a device of its own.
- **IR devices**, such as a TV, that you add yourself: in **Settings → Devices & services → lizaIP**,
  choose **Add IR device** on the **IR devices** entry. The remote sends their codes through its infrared LED.
  If the TV ignores them, pick another code set of its brand: **Reconfigure** on the device, or
  **Change device… → Try another IR code set** on its page.

Other ruwido remotes and other IR blasters are not supported.

### Entities

Each remote has these entities:

| Entity | Type | What it is |
|---|---|---|
| Button 1–12, Button Power, Button Back, Button Voice Assistant, Button Volume Up, Button Volume Down | Event | Fires `touch`, `click`, `release` and `repeat` when the button is used. Use it as an automation trigger. |
| Slider | Number | One per slider of the remote: its position, 0–100 %. |
| Battery | Sensor | Battery level in %. |
| Charging | Binary sensor | Whether the remote is charging. |
| Brightness | Number (configuration) | Display brightness. |
| Brightness automatic | Switch (configuration) | Lets the remote set its brightness itself. |
| Firmware | Update (configuration) | Installs published firmware releases. |
| IP address | Sensor (diagnostic) | The address the remote connects from. |
| Home Assistant address | Sensor (diagnostic) | The address of Home Assistant the remote uses. |
| In hand | Binary sensor (diagnostic) | Whether somebody is holding the remote. |

Each IR device has a **remote** entity, which `remote.send_command` uses, and one
button per key.

A button that shows what plays next on a Sonos speaker adds a
**`<speaker> queue`** sensor. Its state is the next track's title.

### Actions

The actions the integration adds (`lizaip.goto_page`, `lizaip.set_page_visibility`, `lizaip.send_ir`,
`lizaip.start_voice`, `lizaip.stop_voice`, `lizaip.launch_app`, `lizaip.refresh_dynamic_sources`, `lizaip.firmware_update`) are
listed with their fields in the
[Actions section of `README.md`](https://github.com/liza-home/home-assistant/blob/main/README.md#actions).
Automations can also use the device actions on a remote's device page.

### How data is updated

The remote connects to Home Assistant over a WebSocket and keeps the connection
open, so there is no polling. Button presses, the slider, the battery and the
charging state reach Home Assistant at the moment they change. Changes you make in
the panel, and live values on buttons, are sent to the remote the same way.

If the connection drops, the remote's entities become unavailable until it
reconnects. The **Home Assistant address** sensor is read once when the integration
starts. A Sonos queue sensor is read again when its speaker changes, at most every
30 seconds.

### Use cases

- **One remote for the living room.** Put lights, scenes, the TV and music on pages
  of their own, each with a picture on the button.
- **Show what matters.** A button can show a live value, such as the temperature,
  a battery level or the track that plays next.
- **Control a TV without its own remote.** Add it as an IR device and put its keys
  on a page.
- **Trigger automations.** Every button is an event entity, so a press, a long
  press or a release can start any automation:

```yaml
triggers:
  - trigger: state
    entity_id: event.lizaip_living_room_button_1
    attribute: event_type
    to: click
actions:
  - action: light.toggle
    target:
      entity_id: light.living_room
```

### Known limitations

- A remote belongs to **one Home Assistant**. Another Home Assistant cannot take it
  over until the remote is factory reset.
- The remote and Home Assistant must be on the **same local network**; the remote
  does not use Home Assistant Cloud or an external URL.
- Discovery needs **mDNS (zeroconf)**. Networks that block multicast between Wi-Fi
  and wired devices, or separate them into VLANs, hide the remote.
- The remote only **sends** infrared. It cannot learn codes from another remote;
  they come from the catalogue or from a code you enter.
- The queue sensor works with **Sonos** speakers only.
- **Voice** needs remote firmware that can record, and an Assist pipeline. The
  remote has no speaker, so Assist's answer is not spoken; the remote only shows
  that it is listening or that something went wrong.
- The lizaIP panel is for **administrators**. Other users can be allowed to
  configure a remote; see
  [Letting somebody else configure a remote](#letting-somebody-else-configure-a-remote).

### Troubleshooting

**The remote is not discovered.**
- Check that the remote is on the same network as Home Assistant and that mDNS is
  not blocked (see [Known limitations](#known-limitations)).
- If you ignored it earlier, show the ignored integrations in
  **Settings → Devices & services** and choose **Stop ignoring**.

**The remote is offline, its entities are unavailable.**
- Wake it by picking it up, and check that it is charged.
- Look under **Settings → Repairs**. If Home Assistant changed its address, a repair
  tells you what to do.
- To restart the remote, hold **POWER + BACK** for more than 3 seconds.

**The remote belongs to another Home Assistant.**
- Factory reset it by holding **POWER + button 9** for more than 3 seconds, then set
  it up again as in [Provisioning a new device](#provisioning-a-new-device).

**The lizaIP panel is not in the sidebar.**
- The panel is admin-only. Sign in as an administrator.

**An action fails with "not connected".**
- The remote was offline when the action ran. Check that it is connected, then try
  again.

If none of this helps, download diagnostics as described in
[Reporting a problem](#reporting-a-problem) and attach the file to your report.
