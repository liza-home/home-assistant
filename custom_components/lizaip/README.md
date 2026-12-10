# lizaIP Integration

Single installable integration for ruwido lizaIP remote controls.

## Structure

```
lizaip/
  __init__.py          # Integration entry point — setup, lifecycle
  config_flow.py       # Zeroconf + WebSocket discovery
  manifest.json
  strings.json
  services.yaml        # HA service definitions
  const.py             # Domain, option keys, bus event and dispatcher signal names
  data.py              # Typed state: LizaIPRuntimeData (entry.runtime_data), LizaIPData (hass.data)
  runtime.py           # Lookups into live runtime state (store, connection, panel, device id)
  optimistic.py        # Short-lived predictions of where a lamp is heading
  state_icon.py        # How a tile is drawn from the bound entity's state
  state_color.py       # Entity-derived icon tint (light rgb_color → fg=)
  state_brightness.py  # Icon fill level from a light's brightness
  diagnostics.py       # Diagnostics support
  event.py, number.py, sensor.py, ...   # Platform wrappers → device/

  shared/              # Helpers used by more than one sub-package
    variables_calc.py  # Calculations inside ${…} variables
    slider_throttle.py # Shared slider rate limiting
    assignment.py      # Keys and helpers for a stored button assignment
    i18n.py            # Languages; ButtonTooltips (translated action wordings)
    icon_defaults.py   # IconDefaults (default icon per domain/state/service)
    icon_urls.py       # URLs the device fetches tiles, tooltips and titles from
    tooltips.py        # ${_state} / ${_name} tooltip placeholders
    numbers.py         # to_float: numbers typed into forms
    preludes.py        # Wake prelude and launch verification steps
    services.py        # What HA services do: state maps, icon scopes
    tokens.py          # ${sensor.x} and ${_device} variables

  device/              # Device connection sub-package
    __init__.py        # Exports: LizaIPConnection, LizaIPWebSocketView, etc.
    connection.py      # WebSocket connection manager
    protocol.py        # Protocol implementation (request/response/event)
    websocket.py       # HTTP WS endpoint (/api/lizaip/ws)
    const.py           # WS_PATH, MODEL, bus event names, etc.
    entity.py          # Shared entity mixin
    event.py           # EventEntity (buttons)
    number.py          # NumberEntity (brightness, sliders)
    sensor.py          # SensorEntity (battery)
    services.py        # Service handlers (send_image)
    page_cache.py      # PageCache: what the remote is known to hold

  action_controller/   # What a press, a slider or a state change does
    _state.py          # RemoteState: selection, gestures, cycle positions per remote
    dispatch.py        # Routes button, slider and page events from the device
    buttons.py         # Compiles and runs the action behind a button press
    state_listener.py  # Watches entity states, sends icon updates
    toggle.py          # Virtual toggle button: one button, several actions
    sliders.py, slider_exec.py   # Slider capabilities and execution
    icons.py           # Matching an entity state to an icon and tooltip

  config/              # Config panel sub-package
    __init__.py         # Exports: async_setup_panel
    const.py            # Panel and storage constants
    panel.py            # Panel registration + per-entry listeners
    panel_entry.py      # PanelEntry: one remote's listeners, closed together
    events.py           # fire_config_changed (the one bus event config sends)
    websocket/          # WS API for the frontend panel, one module per panel area
    page_list.py        # Page order on the device, page links, free page ids
    template_targets.py # Which devices and config entries a template can bind to
    template_pages.py   # Making pages from a template, for the panel and the LLM tools
    template_writes.py  # Storing a template's composed pages (shared with the dynamic refresh)
    listeners.py        # Rebuilding the state listener and push triggers after a save
    log_tail.py         # The tail of Home Assistant's log, our lines only
    blueprint.py        # Button geometry per remote model (reads blueprints/)
    store.py            # YAML store for the remote's configuration
    restore.py          # Validates and applies downloaded configurations
    diagnostics_bundle.py # Builds downloadable configuration/support bundles
    button_rendering.py # What a button says and which icon it shows
    page_payload.py     # What a page contains: the set_page payload
    device_sync.py      # When and how pages are sent to the device
    icon_push.py        # Queued delivery of icon updates to one device
    variables.py        # Keeps ${…} variables current on the remote
    panel/              # Frontend JS assets
    blueprints/         # Button geometry, one file per hardware SKU (3029-000.yaml)

  imgserv/             # On-demand image rendering server
    __init__.py        # Registers HTTP endpoint at /imgserv/
    httpsocket.py      # Request handler — routes source:value URLs
    options.py         # Query-string option parsing and validation
    render.py          # Shared rendering utilities (SVG tessellation, autocrop)
    render_mdi.py      # MDI icon rendering (SVG → PNG via Pillow)
    render_logo.py     # Brand logo rendering (native-colour PNG or monochrome SVG)
    render_media.py    # Media proxy, SSRF guard, caching, and resizing
    render_custom.py    # Browser-registered icon sets (phu:, hue:, ...): store, upload, draw
    render_text.py     # Text-to-image rendering (shrink-to-fit, emoji fallback)
    const.py           # Size IDs, color names, path constants
    fonts.py           # Font files: listing, lookup, opening, glyph probing
    source_parse.py    # Source types and splitting a title into parts
  config/page_templates/       # Dynamic page-template engine
    catalog.py         # Template files: discovery, listing cache, loading, page structure
    resolver.py        # @source[N].field tokens: expansion and bindings
    sources.py         # Where token items come from (registry, browse tree, favourites)
    generate.py        # Buttons → action-library entries and assignments; goto_page links
    parts.py           # A paginate: page's parts as its definition spells them
    paginate.py        # Adds/removes a paginated page's parts on a remote
    compose.py         # One template → the pages it describes
    refresh.py         # Re-resolves stored template pages when their sources change
  assets/
    logos/                     # Bundled SVG/PNG logo assets
    templates/                 # Ready-made page-template presets
    themes/                    # Bundled remote appearances: monochrome, high-contrast
```

## Installation

### Via the Marketplace

1. Settings → Marketplace → **Add from link**
2. Add this repository, type: **Integration**
3. Open **lizaIP** and click **Install**

Or install it manually from the Marketplace: choose **⋮ → Custom
repositories**, add `https://github.com/liza-home/home-assistant` with type
**Integration**, then search for **lizaIP** and install it.

After installation, restart Home Assistant.

### Manual / development

```bash
bash custom_components/lizaip/install.sh
ssh root@homeassistant.local 'ha core restart'
```

## Setup

Once the integration is loaded, Home Assistant discovers lizaIP devices automatically
via mDNS (`_lizaip._tcp`). Confirm the prompt in **Settings → Devices & Services**.

## Configuration parameters

This integration is discovery-only — there are no user-configurable parameters during
setup. The following data is stored automatically per config entry:

| Parameter | Description | Source |
|-----------|-------------|--------|
| `sw_version` | Device firmware version | Auto-detected via mDNS TXT record |

The device name can be changed via **Settings → Devices → (device) → ⋮ → Reconfigure**.

## Entities created per device

| Platform | Entity | Direction |
|---|---|---|
| `event` | One per button (`button_1`…`button_12`, `button_power`, etc.) | Device → HA |
| `number` | Brightness (`1`–`255`) | HA → Device |
| `switch` | Automatic brightness | HA → Device |
| `number` | One per slider (`slider_page`, `slider_volume`) | Device → HA |
| `sensor` | Battery | Device → HA |
| `binary_sensor` | Connectivity | Device → HA |
| `update` | Firmware (with release notes) | HA → Device |

The firmware entity installs the newest release from the card. `update.install` with a
`version` installs any published release instead, which is how a device is rolled back
(**Developer tools → Actions → Update: Install update**, with the version field filled
in):

```yaml
action: update.install
target:
  entity_id: update.living_room_remote_firmware
data:
  version: "11.4.1"
```

The versions come from the release server's published list; one it does not list is
refused with the list of the ones it does.

Sliders are `number` entities in `NumberMode.SLIDER`. Protocol v1 has no slider-set command,
so writes from Home Assistant only update the local value and log a warning — the position
resyncs on the next slider event from the device.

### Slider update rate

A slider reports continuously while it is being touched, and the protocol offers no way to
ask the device for a slower rate — events are fire-and-forget with no return channel. Left
alone, one drag becomes hundreds of service calls at whatever the slider drives *and*
hundreds of recorder rows for the `number` entity.

One option thins that stream, under **Settings → Devices & Services → lizaIP → Configure**,
in the collapsed **Slider Options** section:

| Option | Default | Effect |
|---|---|---|
| Slider update interval | `250 ms` | Shortest gap between two updates during a drag. |

The rate limiting is Home Assistant's own
[`Debouncer`](https://github.com/home-assistant/core/blob/dev/homeassistant/helpers/debounce.py)
with `immediate=True`: the first movement goes through at once and the rest are collapsed
into a single trailing call when the cooldown expires. That trailing call matters — a
movement held back is still applied a quarter-second later, rather than waiting for the
finger to lift.

The setting applies only to the *middle* of a gesture:

- **Touch and release are never delayed.** The grab responds at once, and the position the
  finger lifts at is always written — that is the value that has to be correct.
- **An unchanged position is never sent.** A finger resting on the slider keeps reporting;
  re-sending the same value says nothing.

Set it to `0` to act on every distinct position, which is how the integration behaved
before this option existed.

The device itself keeps reporting at full rate either way: slider events are fire-and-forget
and the protocol has no return channel, so there is no way to ask for less.

### Slider direction

Sliding up raises the value — except for **colour temperature**, where up means *warmer*,
which lowers the kelvin number.

Kelvin runs backwards from the thing being adjusted: warm light is around 2200 K and cool
light around 6500 K, so "more kelvin" is "less warm". This remote's slider is a *blind,
relative* drag — there is no track and no gradient to look at — so the only intuition
available is "up = more", and for a colour control "more" reads as warmer.

Home Assistant is worth comparing, but it does not settle the question:

| Control | Inverted? | Warm end |
| --- | --- | --- |
| `ha-state-control-light-brightness` (vertical) | no | — |
| `light-color-temp-picker` (vertical, more-info) | **yes** | top |
| `hui-light-color-temp-card-feature` (horizontal) | no | left |

So HA's actual rule is "the warm end comes first in the gradient" — left when horizontal,
top when vertical — not a claim that up means warmer. HA can treat direction as a template
choice because its sliders are *absolute* and draw the gradient: you look at the colours and
touch the one you want. A blind relative drag has no equivalent affordance, so direction has
to carry the meaning on its own. The vertical picker agreeing with us is corroboration, not
the reason.

This is a UX judgement rather than something derivable, and there is deliberately **no
opt-out**: direction is a property of the capability, not a per-slider preference, so two
remotes cannot end up disagreeing. It is derived from the control's mechanics on every event
(`sliders.control_inverts`), so configurations written before this existed pick it up with no
migration.

### Slider follows a toggle

A grid button hands the page slider a device only when it says so: its slider block
(`overrides.slider_vertical.entity_id`, set on the slider's card) is the opt-in. When you
give a button a **toggle** action (`light.toggle`, `fan.toggle`, …) for a device the slider
can drive — a dimmable lamp, say — the panel sets that opt-in for you, just as the Hue
template does for its lamp tiles. It only does so while the page slider follows the
selection, never overwrites a device you chose yourself, and stays out once you clear it.
Changing the action to another device moves an automatically set subject along with it.

### Icon tint and fill

A button bound to a light can fill its icon from the bottom, like a gauge, to show how
bright the lamp is, and can take that lamp's colour instead of the page colour. Both are
**off until switched on**, per remote, in the panel's [gear tab](#settings-gear-tab),
under **Icon options** — they repaint every button bound to a light, which is a visible
change to a remote the user has already arranged:

| Option | Default | Effect |
|---|---|---|
| Tint icons with the light's colour | off | A lit lamp's colour replaces the page colour. |
| Fill icons with the light's brightness | off | Fills the icon from the bottom. |
| Fill step | `5 %` | How much the fill advances per level. Range 1–25. |
| Corner radius | `0 %` | Rounding of whole `media:` pictures (covers) and of icons, logos and graphs on a `bg` (Hue scenes), never of words: 0 % square, 100 % round, 1 % steps, applied when the slider is released. Pictures cut into a `box` grid stay square. A `radius=` written on the picture wins. |

The two switches are independent: the fill can be on with the tint off, and the reverse.
The fill step applies only while the fill is on, so the gear tab greys it out otherwise.

The default is measured rather than chosen, but the measurement that decides it is not the
renderer's. A button icon is 50 pixels tall, so 50 levels is every fill that can be drawn
differently, and 2 % lands exactly on that ceiling — which is why the step was 2 for a
while. The ceiling turned out to be the wrong budget. The level is part of the image URL,
so a percent the remote has not cached costs it a fetch before it can paint: a novel
`set_page` measures p50 ~220 ms against ~58 ms for one already in cache. Step 2 mints 50
distinct URLs per lamp per page and spends a whole dimmer sweep paying that penalty; step 5
mints 20, warms the cache 2.5× sooner, and still renders all 20 levels distinctly, so
nothing is lost to aliasing. Lower it toward 1 for a smoother fill if the device keeps up,
raise it if a sweep still feels heavy or to get the older, coarser look back.

The config panel's button previews follow the same setting, so what it shows stays the
image the remote is actually drawing.

## Data update mechanism

This integration uses a **local push** model. The physical device initiates a persistent
WebSocket connection to Home Assistant (`/api/lizaip/ws`). All state updates (button
presses, slider changes, battery level) are pushed by the device in real time — there is
no polling.

When the device disconnects, all entities become `unavailable`. When it reconnects, the
integration performs a `hello` handshake and re-discovers capabilities automatically.

## Supported devices

- **ruwido lizaIP** remote control (all firmware versions supporting protocol v1)
- Virtual Remote (Node.js dev tool in `virtual_remote/`)

## Supported functions

| Function | Description |
|----------|-------------|
| Button events | Touch, click, release, repeat — fired as HA `event` entities |
| Sliders | Touch-slider position tracking (device → HA only) |
| Brightness | Set display brightness on the remote (`1`–`255`, or automatic mode) |
| Page management | Push page/button configuration from HA to device |
| Image sending | Push icon/image URLs to specific buttons via the `send_image` action |
| IR blasting | Send IR codes through the device (via page action config) |
| Diagnostics | Battery level, connection status, protocol/firmware version |
| Image server | On-demand PNG rendering at `/imgserv/` — MDI icons, brand logos, PHU icons, text, static files, media thumbnails, history graphs |
| State-based icons | Automatic button icon updates when watched entity states change |
| Config panel | Sidebar UI for managing Action Library, button assignments, and pages |

## Actions

### `lizaip.send_image`

Push an image to a specific button on a connected device.

| Field | Description |
|-------|-------------|
| `image_url` | URL of the image (see [URL Schemes](#url-schemes) below) |
| `target_device` | Device ID of the target lizaIP remote |
| `target_button` | Button name (e.g. `button_1`) |

### URL Schemes

The following URL schemes are supported in image URLs (`send_image`, page config, icons):

| Scheme | Example | Resolves to |
|--------|---------|-------------|
| `imgserv://` | `imgserv://mdi:home?size=tile` | `https://<ha>:<port>/api/imgserv/mdi:home?size=tile` |
| `ha://` | `ha://api/imgserv/mdi:home?size=tile` | `https://<ha>:<port>/api/imgserv/mdi:home?size=tile` |
| `ha://` | `ha://local/my-icon.png` | `https://<ha>:<port>/local/my-icon.png` |
| `local://` | `local://icons/play.png` | Device-local storage (firmware-bundled or cached) |
| `http://` | `http://example.com/img.png` | Direct HTTP fetch |
| `https://` | `https://example.com/img.png` | Direct HTTPS fetch |
| `data:` | `data:image/png;base64,...` | Inline data URI (passed through) |
| `/path` | `/local/icon.png` | Converted to full HA URL at runtime |

`imgserv://` is the preferred shorthand for the built-in image server.

## AI assistants (LLM API)

`llm_api.py` registers an LLM API shown as **liza** (id `lizaip`, `homeassistant.helpers.llm`) at setup. A
conversation agent given it beside Assist, or an MCP client through Home Assistant's MCP
Server, gets these tools:

| Tool | Does |
| --- | --- |
| `lizaip_list_remotes` | The connected remotes and their pages (`page_id`, `name` -- the readable name `lizaip_delete_page` asks for --, `title` as stored, `subpage`). |
| `lizaip_describe_remote` | The 4×3 grid and fixed keys, the picture forms, the slider controls; with `page_id`, that page's buttons. |
| `lizaip_find_entities` | Entities by domain, area and name -- only those exposed to the assistant. |
| `lizaip_list_templates` | The templates that can be added now, each with its targets (device + area, or hub) and how many `pages` adding it makes. Debug templates are left out. |
| `lizaip_add_template_page` | A template page bound to a named target, through `async_create_page_from_template` -- what **Add page → Template** runs. A template with several pages adds them all; `page_ids` names every one, the page it lands on first. |
| `lizaip_create_page` | An ordinary page from a `name` (and optional `title_icon`), which make its title, and buttons (`slot`, `action`, `entity_id`, `data`, `tooltip`, `icon`, `key_repeat`, `slider`); `dry_run` shows it without saving. |
| `lizaip_update_button` | One slot of one page: rebuilt when an `action` is given, otherwise only its `tooltip`, `icon` (its picture) or `key_repeat` change, marked as the user's own (`tooltip_edited`, `icon_pinned`); `delete: true` empties it. |
| `lizaip_move_button` | Swaps two slots of a page, whole records (bindings and overrides included), as **Move** in the face menu. |
| `lizaip_update_page` | A page's `name`, `title_icon` (the two make its title), position (1 = first; pushed as an order change) or subpage flag -- what `update_page` and a reorder do. |
| `lizaip_delete_page` | One page, only when its `page_id` and `name` agree; never the last. |

A page built button by button is checked first -- the action must exist, the entity must
exist and be exposed, a `slider` control must fit the entity's domain -- then generated by
the template generator from a definition bound to nothing (no `target_selector`), so it is stored as an ordinary page (no
`template:` key) with plain `ai_…` action ids, and a slot the generator cannot fill is
reported back instead of left empty. Writes need an admin user on the request's context.
The tools never write outside the paths the panel uses: `async_add_template_page`
(`config/template_pages.py`, shared with the panel's template handlers) for a new page, the store plus `fire_config_changed` for a button, `_push_page_list` for a deleted
page.

### Showing and hiding a page from an automation

`lizaip.set_page_visibility` (target: a lizaIP device, `page_id`, `visible`: `true`,
`false` or `toggle`) sets the stored `hidden` flag of a page. It is the same flag as the
panel's **Hide page / Show page** menu item, which dims the page in the strip and marks it
with an eye badge. A hidden page is left out of the device sync (`del_page`), of the
variable tracking and of overview pages; showing it sends it again and refreshes its
variables. If the remote is on the page when it is hidden, `device_sync` moves it to the
next visible page. The remote need not be connected; the change is synced on connect.
The `liza` LLM API exposes the flag too (`lizaip_update_page`, `hidden`).
A subpage that only hidden pages link to is hidden with them (`hidden_via`, derived in
`config/page_links.py` by `LizaRemoteStore.async_get_pages`, never stored).

```yaml
action: lizaip.set_page_visibility
target:
  device_id: 0123456789abcdef0123456789abcdef
data:
  page_id: 4
  visible: toggle
```

## Image Server (imgserv)

The integration bundles an on-demand PNG image rendering server at `/api/imgserv/`.
It generates PNG images suitable for pushing to device buttons or title bars.

**Key characteristics:**
- No authentication required (images are public). The one exception is `history:`,
  which only draws entities the integration itself put into a `history:` image
- Responses are cached with `Cache-Control: public, max-age=3600` (1 hour)
- Maximum image dimension: **512×512 pixels**
- Maximum text length: **200 characters**

### URL format

```
http://homeassistant:8123/api/imgserv/<source>:<value>?<params>
```

### How a request is rendered

Every request walks the same four steps, whatever the source type:

1. **Render** — the source draws its subject on a transparent canvas, in `fg`
2. **Crop** — the transparent margin is trimmed (`crop`, on by default)
3. **Mount** — the subject is composited onto `bg`; with `percent`, the lower band stays opaque and the upper remainder is dimmed via alpha, the two joined by a short gradient rather than a hard line. The band holding `percent` % of the glyph's *ink* is what stays opaque, not the bottom `percent` % of the rows
4. **Encode** — the PNG is written, flattened onto black unless `alpha=1`

### Query parameters

Every parameter works with every source type, except `font` and `font_size`
which only mean something for `text:` and for the words of a pair.

| Parameter | Description | Default |
|-----------|-------------|---------|
| `size` | `tile` (50×52), `title` (200×50), `tooltip` (200×40), `WxH` in pixels, or single integer (square) | `tile` |
| `fg` | Foreground color: hex `RRGGBB` / `RRGGBBAA`, or name (see below). `linear_gradient(A,B,...)` fades what is drawn in it through those colours, spaced evenly from its top to its bottom; parts in colours of their own (emoji, logos, covers) keep them | `white` |
| `color` | Alias for `fg`. If both are given, `fg` wins | — |
| `bg` | Background color mounted behind the subject: same format as `fg`. `linear_gradient(A,B,...)` runs through those colours, spaced evenly from the top to the bottom of the whole picture | transparent |
| `radius` | Corner radius, 0–100 % of the shorter side (100 = round), of a whole picture: a `media:` picture, or any other on a `bg`. Never words (`text:`), never a `box` piece | `100` for `media:`, `0` otherwise |
| `mode` | `dark` (white default fg) or `light` (black default fg) — sets the default **foreground only**, never the background | — |
| `crop` | Trim the transparent margin: `1`/`true` or `0`/`false`/`no`. `text:` is cut to the font's full reach above and below the baseline, whatever the letters, and keeps its sides. Never cropped when `bg` paints a colour: the background fills the whole requested size, and a picture drawn smaller (`text:` is as wide as its words) is centred on it | `1` (enabled) |
| `alpha` | Keep the alpha channel (`1`) instead of flattening onto black (`0`). Use `1` for browser previews, `0` for the device | `0` |
| `percent` | Fill level `0`–`100`: the band holding N % of the icon's ink stays fully opaque; the upper remainder is dimmed via alpha (`70%`), with the boundary feathered across ~8 % of the height so it reads as a level rather than a cut. Measured in ink rather than rows so transparent gaps cost nothing — see **Fill is measured in ink** below. `0` and `100` are uniform, having no boundary | — |
| `font` | Font ID for `text:` source (see [Available Fonts](#available-fonts)) | `roboto-light` |
| `emoji` | The font emoji in words are drawn in: a font ID, or `none` for the text font only | found as in [Available Fonts](#available-fonts) |
| `font_size` | Font size in pixels for `text:` source | `title` 48, `tooltip` 24, otherwise the image height |
| `hours` | How far back a `history:` graph looks, `1`–`168` | `24` |
| `days` | The same period in days, `1`–`7`. Cannot be combined with `hours` | — |
| `start_time` | Start of an absolute `history:` period, ISO 8601 (`2026-10-10T08:00:00Z`). Without a zone it is read in Home Assistant's time zone | — |
| `end_time` | End of an absolute `history:` period, same format. Given alone, the period is `hours`/`days` long and ends there | now |

### Several things in one picture

A source may name any number of parts, drawn side by side in the order they
were written:

```
logo:sonos Küche
mdi:television text:Wohnzimmer
logo:hue text:Hue mdi:lightbulb
```

A new part starts at any word shaped like a source — `logo:`, `text:`, `mdi:`,
`media:` — so no separator is needed between two of them. A `logo:` value is a
shipped filename and an `mdi:` value is a hyphenated slug, so neither can hold
a space: after one of those, plain words start a part too and are read as the
`text:` they would have to be spelled as anywhere else.

**Words set the scale.** A mark beside a name is drawn at the name's own font
size, so `logo:hue Wohnzimmer` is a roundel as tall as the W next to it rather
than a badge of a fixed size. When the row is too wide the font shrinks, and
the marks shrink with it. Marks on their own have no font to follow and share
the box between them instead.

Parts stand side by side on a wide size; the classic pairing of one mark and
one line of words stacks on a square one, so a tile can carry both.

On a title strip the words shrink only as far as stays readable and then let
the picture grow wider than the strip, which the remote scrolls; on a square
tile, which nothing scrolls, they shrink further and are cut short with `…`.
They are drawn in `fg`, or white — never in `mode`'s colour, a title strip
being black whoever is looking at it — and they take `font`/`font_size` like
any other words.

Spaces around a `+` are part of the separator, so `text:1+1` is still a sum.

A `percent` outside `0`–`100` is answered with `400 Bad Request` before any
rendering work is done.

**Color names:** `white`, `black`, `yellow`, `blue`, `red`, `green`, `inactive`, `transparent`

| Name | Hex value |
|------|-----------|
| `white` | `FFFFFFFF` |
| `black` | `000000FF` |
| `yellow` | `FED430FF` |
| `blue` | `48CBF5FF` |
| `red` | `EA5A5CFF` |
| `green` | `66CAB3FF` |
| `inactive` | `8C8FA6FF` |
| `transparent` | `00000000` |

### Source types

#### `mdi:<icon-name>` — Material Design Icons

Renders any MDI icon from the bundled icon set as a monochrome PNG.

```
imgserv://mdi:home?size=tile&fg=white
imgserv://mdi:lightbulb?size=tile&fg=FFD700
imgserv://mdi:play-circle?size=title&fg=yellow
imgserv://mdi:battery?size=tile&fg=green&percent=40       # 40 % filled
imgserv://mdi:home?size=tile&fg=white&bg=333333&crop=0    # padded dark tile
```

#### `<set>:<icon-name>` — Icon sets registered in the browser

Renders icons from any dashboard plugin that registers an icon set, such as
[custom-brand-icons](https://github.com/elax46/custom-brand-icons) (`phu:`) or
[hass-hue-icons](https://github.com/arallsopp/hass-hue-icons) (`hue:`). A set is
registered in the browser, so its shapes reach imgserv the same way: the config panel looks each
one up and uploads it, and imgserv draws it from the stored shape. Nothing is read off
disk, so it does not matter where the JS bundle was installed to.

```
imgserv://phu:ceiling-fan?size=tile&fg=white
imgserv://hue:bulb-group?size=tile&fg=FFD700
```

> **Note:** A name whose shape has not been uploaded yet returns 404, and is remembered
> as missing so the panel fills it in the next time it opens.

With `hue:` registered, a Hue scene the `scenes` source lists without an icon of
its own is drawn as the Hue app draws it: the scene's glyph (`hue:scene-relax`,
`hue:scene-read`, ..., read from the bridge's image id) in white on the app's
colour fade (`bg=linear_gradient(top,bottom)`). A gallery scene, whose photo the bridge
keeps, gets `mdi:palette` on a fade of its own two leading colours.

#### `logo:<name>` — Brand logos

Renders bundled brand logos and your own logos. Drop `.svg` or `.png` files into
`/config/www/logos/`, alongside the existing `/config/www/fonts/` directory.
For example, `/config/www/logos/my_logo.png` is used as `logo:my_logo`.
Create the directory if needed. Files survive integration updates and appear in
the picture field's `logo:` suggestions without restarting Home Assistant.
Names are case-sensitive and use ASCII letters, digits, `_`, `-`, `+` or `.`
(no spaces, leading dots or `..`). Use a flat directory without subdirectories.
A user logo takes precedence over a bundled logo with the same name,
including its shape variants. Add `my_logo_wide.svg` (or `.png`) for a wide
variant chosen automatically for wider canvases. Updated files are read on the
next uncached request; clients can retain an existing image for up to an hour.
Like fonts under `www`, these files are publicly available through HA's
`/local/logos/` URL, so do not put private images there.

Two rendering modes:

- **Native colour** — when no `fg`/`color` parameter is specified, a PNG logo is rendered
  with its original colours (SVG logos render monochrome).
- **Monochrome** — when `fg` is specified, the logo SVG paths are rendered in that colour.

`mode` alone does not count as asking for a colour — it only supplies a default
foreground — so a bundled PNG is still served in its own colours.

```
imgserv://logo:hue?size=tile                      # native colours
imgserv://logo:netflix?size=title                 # native colours
imgserv://logo:spotify?size=tile&fg=green         # monochrome green
imgserv://logo:sonos?size=tile&fg=white&alpha=1   # monochrome, transparent
```

**Available logos:** `android`, `appletv`, `disney`, `dreame`, `firetv`, `hue`, `knx`, `lg`, `loxone`, `netflix`, `prime`, `roku`, `samsung`, `sonos`, `sony`, `spotify`, `unifi`, `youtube`
(`android`, `appletv`, `firetv`, `lg`, `roku`, `samsung` and `sony` are from [Simple Icons](https://simpleicons.org), CC0;
the marks themselves remain their owners' trademarks)

#### `text:<content>` — Text rendering

Renders text on a canvas as wide as the string needs and as tall as `size` asks.
A source written without any `type:` is text too (`hello`, `Küche 2`, and on a
button `icon: 1`); a colon with a space after it writes no type, so
`Battery: ${level}` and `battery: 50` are words, while `battery:50` names a type. `\:` writes a colon that starts nothing: `text\:` draws "text:",
and `mdi\:home` the words "mdi:home" rather than the icon (in YAML, write it
unquoted or in single quotes). A `type:` imgserv does not know is refused, not
drawn as words: it may be an icon set the panel registers later.
Supports emoji via the optional `NotoEmoji-Regular.ttf` fallback font — if the primary
font lacks a glyph, the emoji font is used automatically.

| Parameter | Description | Default |
|-----------|-------------|---------|
| `font` | Font ID (see below) | `roboto-light` |
| `font_size` | Size in pixels | `title` 48, `tooltip` 24, otherwise the requested image height |

The font size is reduced until the font's full reach -- from the top of an
accented capital (`Ä`) to the bottom of a tail (`g`) -- fits the height, and that
band is centred. `crop` cuts the image to exactly that band and leaves the sides:
the band is the font's, not the ink's, so `Hi`, `Hg` and `xx` come back the same
size with the baseline in the same row, and a row of labels stands on one line.

```
imgserv://text:22°C?size=tile&fg=FF8800
imgserv://text:Living%20Room?size=title&fg=white
imgserv://text:Large?size=title&font=roboto-light&font_size=28&fg=white
imgserv://text:🎵%20Music?size=title&fg=white
imgserv://text:ON?size=tile&mode=light&bg=FFFFFF     # black on white
```

**Maximum text length:** 200 characters.

##### Available Fonts

| Font ID | File |
|---------|------|
| `roboto-light` | Roboto-Light (default, from Home Assistant's own frontend) |
| `roboto-regular`, `roboto-bold`, … | The other Roboto weights Home Assistant ships |

No fonts are shipped with the integration. Fonts come from Home Assistant itself or
from your own `/config/www/fonts/` (`/local/fonts`; `.ttf`, `.otf`, `.ttc`, `.woff`,
`.woff2`), so an update of the integration leaves them alone. A font's
ID is its file name without the extension, in lower case: `/config/www/fonts/Inter-Bold.ttf`
is `inter-bold`. A font in `/config/www/fonts/` wins over a Home Assistant one with the same ID.

**Emoji are optional.** `NotoColorEmoji.ttf` (colour) and `NotoEmoji-Regular.ttf`
(monochrome, tintable) are *not* shipped — they are 12 MB and not ours
to redistribute. Without them, `render_text` looks for a system NotoEmoji under
`/usr/share/fonts/`, and failing that draws emoji from the primary font, which
normally means a missing-glyph box. To get colour emoji back, download
`NotoColorEmoji.ttf` and drop it into `/config/www/fonts/` (survives updates; the
settings tab says so too); the same goes for `NotoEmoji-Regular.ttf`. They are picked
up on the next render, no restart needed.

**A theme picks the emoji font** -- `text: emoji: font:` in its file, the **Emoji** field
of the theme editor. Unset (**Automatic**) is the lookup above; `none` draws emoji in the
text font only; a font ID draws them in that font: a colour bitmap font (as
NotoColorEmoji) at its own size and scaled, an outline one (a COLR font such as Twemoji
in its own colours, a monochrome one in the text's) at the size of the words. It reaches
imgserv as `emoji=` on every picture that draws words, and only when a theme sets it, so
the URLs a remote has cached do not change.

Font lookup tries the exact ID first (your own fonts, then Home Assistant's), then a
case-insensitive fuzzy match over the same folders (hyphens, underscores, spaces are
interchangeable). If the requested font is not found, the default font (Roboto
Light) is used; DejaVu Sans Bold is only the last resort when even that is missing.

#### `media:<url-or-ha-path>` — Media thumbnails

Proxies and resizes any image HA can reach — album art from `/api/media_player_proxy/`,
files in `/local/` (Home Assistant's `/config/www/`), or artwork on an external CDN. The
value is either the **path** portion of an HA-internal URL (starting with `/`) or a full
`http(s)://` URL; no other scheme is fetched.

> **imgserv is open by design.** It answers anyone who can reach port 8123, without
> authentication, because the remote fetches its pictures without a token. This is a
> deliberate decision; a signature on outside addresses was tried and removed. `media:`
> fetches any `http(s)` picture on a *public* host. A host that resolves to a loopback,
> private or link-local address is fetched only if Home Assistant itself put that host and
> port into a picture it built (a TV's app icons, say), so a request cannot make Home
> Assistant read a camera or switch a device on the LAN. Upstream failures all answer the
> same `502`. What is also limited: HA paths must be one of HA's
> picture paths (`/local/`, `/api/media_player_proxy/`, `/api/camera_proxy/`,
> `/api/image_proxy/`, `/api/image/serve/`, `/media/`) and follow no redirect.
> An outside picture follows at most three redirects, to another host only when
> it resolves to public addresses. The answer is always a PNG: only JPEG, PNG,
> WebP, GIF and BMP up to 10 MB and 40 megapixels are decoded, anything else is
> a `502`. A title holds at most 8 parts, 4 of them pictures.

Percent-encode the value into a single path segment so any query string it carries does
not collide with imgserv's own options:

```
imgserv://media:%2Fapi%2Fmedia_player_proxy%2Fmedia_player.living_room?size=tile
imgserv://media:%2Flocal%2Fcover-art.jpg?size=title
imgserv://media:https%3A%2F%2Fcdn.example%2Fart.jpg%3Ftoken%3Dabc?size=tile
```

External `http(s)://` icons are rewritten to this form automatically during device sync,
so the device never fetches third-party hosts itself. Values without a query string may
still be written unencoded — existing configs keep working.

In a button field (`media:<url>` or a bare URL), imgserv's options are written in the
URL's own query and `shared.icon_urls.split_media_options` moves them onto the imgserv
URL: `size`, `box`, `fit` (`contain`/`fill`), `mode`, `fg`, `bg`, `crop`, `alpha`,
`percent` (0–100, wins over the field's derived one). A second `?` counts as `&`, so
`media:${_device.entity_picture}?size=120x120` works behind a URL that already has a
query. A quoted URL (`"…"`/`'…'`, matching pair) is sent to its host verbatim; only the
query after the closing quote is imgserv's.

HA fetches the image using its own internal session (authentication is handled
automatically), resizes it and returns a PNG. With `fit=contain` (the default) the
picture keeps its proportions and is as large as fits `size`; with `fit=fill` it is
stretched to exactly `size`. The URL builder writes `fit=fill` when a `size` was written
on the picture itself (the 3×3 cover grid needs its 180×186), and nothing otherwise.

A picture may stand in a composite title beside other parts:
`${_device.entity_picture} logo:sonos ${_device.friendly_name}`. `media:`, a bare HA
path and an `http(s)://` URL each start a part of their own and end at the first space.
The builder encodes each picture as its own `media:<encoded>` part.

**Notes:**
- If the media player is idle or the proxy returns a non-200 response, imgserv responds
  with `502 Bad Gateway`.
- Responses are cached for 1 hour like all other imgserv responses. Append a version
  query parameter on the imgserv URL (e.g. `&_v=2`) to bypass the cache when artwork
  changes.

#### `history:<entity_id>` — A graph of an entity's history

Draws the entity's recorded states over a period from the recorder — the last `hours`
(default 24) or `days`, or the absolute period `start_time`/`end_time` name:
a numeric entity as a line with a faint fill, scaled to its own minimum and maximum; any
other entity as a band that is bright while it was `on`, `open`, `home` or `playing`.
`unknown` and `unavailable` stretches stay empty. The line or band is drawn in `fg`.
Not croppable: trimming would stretch the time axis.

```
imgserv://history:sensor.outdoor_temperature?size=tile
imgserv://history:sensor.outdoor_temperature?hours=6&size=title&fg=FF8800
imgserv://history:binary_sensor.front_door?hours=12&size=tooltip
imgserv://history:sensor.house_power?days=7&size=title
imgserv://history:sensor.house_power?start_time=2026-10-10T08:00:00Z&end_time=2026-10-10T20:00:00Z
```

- **The period**: `hours` and `days` spell the same thing, so asking for both is a `400`.
  `start_time` alone runs up to now, `end_time` alone ends a `hours`/`days`-long period
  there, and either way the period may not exceed 168 hours. An absolute period stands
  still, while the default one moves with every refresh.

- **Access** (`shared/history.py`): imgserv needs no login, so it graphs only entities
  for which `versioned_history_image` built a `history:` image — a remote's page payload
  or the panel's preview (`lizaip_config/resolve_variables`). Anything else gets `403`.
  The set is in memory; the first sync after a restart fills it again.
- **Refresh**: `versioned_history_image` adds `v=<last_changed>` to the value, and the
  variable listener counts the entity as a state read (`variables._token_reads`). A state
  change therefore moves the URL and goes to the remote through the variable push, at the
  remote's variables interval.
- **Errors**: `400` for a bad period, `503` when the recorder is not running.

## Config Panel

The integration provides a sidebar panel (**lizaIP Config**) for configuring button
assignments, pages, and the Action Library.

### Previews are the device's pictures

Every picture the panel previews -- a button face, the title strip, a tooltip,
the image fields -- is drawn from the URL the device is sent: the panel asks
`lizaip_config/image_urls` for it rather than building one itself, so a colour,
a text style or a source type becomes a URL in one place for both. The panel
adds only what a browser needs: `alpha=1`, so the picture sits on the panel's
own background, and `mode=light` on a light theme, where the device's white
glyphs would not show. Which picture a button shows is still worked out by the
panel; how that picture becomes a URL is not.

### Action Library

Actions are defined once in a shared library and referenced by buttons. Each action has:
- **ID** — unique identifier
- **Name** — display name
- **Icon** — MDI icon or image URL (rendered on the physical button)
- **Action config** — HA script action sequence (e.g. toggle a light, call a service)
- **State rules** — map entity states/attributes to icons for live updates

### State-based icon tracking

When an action has state rules defined, the integration watches the corresponding HA
entities. When their state changes, the device button icon is updated in real time:

1. Define state rules in an action (e.g. `light.living_room` → state `on` → icon `mdi:lightbulb`)
2. Assign the action to a button
3. When `light.living_room` turns on/off, the button icon updates automatically

State changes are debounced (500 ms) and deduplicated to avoid unnecessary device updates.

### Now playing: `${_device.media_title}`

Not a token of its own. `${_device.attribute}` already named the page's device for a
template page title; it now survives a Tooltip field too, so
`play:5 ${_state} - ${_device.media_title}` reaches the device as
"play:5 pause - Bohemian Rhapsody".

- **What actually changed.** `DOTTED_TOKEN_RE` in `shared/tooltips.py` widened from
  `_queue\.` to `(?:_queue|_device)\.`, so `is_token_only_tooltip` strips the token and
  sees a label made only of placeholders. The classification decides
  *tooltips* only — page titles never call it.
- **The page, not the target.** This is the cost of reusing the page device. The
  removed `${_song}` resolved against the *button's* own target and worked anywhere;
  `${_device.media_title}` resolves against the page's template entity through the
  `page_scope` ContextVar, so it says nothing on a hand-made page. Accepted
  deliberately: one reader of `media_title` beats two spellings to keep in step.
  Pinned by `test_the_same_label_off_the_page_says_only_the_state`.
- **No state gate.** The attribute's presence is the test, not the state word. A paused
  Sonos still reports its track, and so does one Home Assistant calls `idle` while the
  app shows a loaded queue; gating on `playing`/`paused` blanked tooltips that had a
  perfectly good title in hand.
- **An empty title takes its separator with it.** `_format_value` renders a missing or
  blank attribute as `""`, and `DANGLING_SEPARATOR_RE` then trims the dash, so
  `${_state} - ${_device.media_title}` on a silent speaker reads "Play". A
  whitespace-only title collapses the same way, because `SEPARATOR_CHARS` includes `\s`.
- **One consequence on the picture branch.** In a `text:` picture a blank value reaches
  `resolve_image_tokens`, which treats it as missing and falls back to the button's
  default icon.
- **Panel**: `_expandPageDevice` in `lizaip-helpers.js` rewrites the token to the
  page entity before `_substituteEntityTokens` resolves it, so the Tooltip preview shows
  the real current track — a beat late, because that resolution is an async websocket
  round-trip. `_tooltipHasMediaToken` and `_targetsMediaPlayer` gate the
  `label_media_hint` under the field, which is shown whenever the button targets a media
  player — discovery, not just explanation.
- **Suggestion list**: `matchTooltipTokens` (`lizaip-helpers.js`) puts the
  panel-side tokens at the head of the `${…}` completion list, which until then
  offered only the backend's variables. `_tooltipTokenOptions` builds the gated set
  per button — `${_state}` wherever there is a service, `${_queue.…}` only off a
  readable queue, `${_name}` only on a device-local command. The track is absent on
  purpose: the `_device` completion already offers it after the dot.

### Up next: `${_queue.next_song}` and friends

The same four values are also readable off the page's player as
`${_device.media_title_prev}`, `${_device.media_title_next}`,
`${_device.media_artist_prev}` and `${_device.media_artist_next}`:
`expand_device_alias` (and the panel's `_expandPageDevice`) rewrite those names to the
player's queue sensor (`config.media_queue.alias.DEVICE_QUEUE_ATTRIBUTES`), and the page's own
player gets a queue sensor even before a button points at it.

Four more label tokens — `${_queue.next_song}`, `${_queue.next_artist}`,
`${_queue.prev_song}`, `${_queue.prev_artist}` — naming the track **Next** or
**Previous** would actually move to, so `⏭` can say where it is going rather than
repeating what is already playing. `sonos-single.yaml`'s `button_9` and `button_11` ship
them: `"${_state} - ${_queue.next_song}"` reaches the device as
"Sonos Next - Stairway to Heaven".

These are the only placeholders here that cannot be answered from a state object:
Home Assistant publishes no queue property, and every integration that has one
exposes it its own way. So `custom_components/lizaip/config/media_queue/` makes the queue
into an entity, and the token into an alias for one of its attributes.

- **`sensor.<speaker>_queue`.** One sensor per Sonos speaker a button points at. Its state is the next track's title (`None` when there is
  none — an absence, not an empty string HA would happily keep), and its attributes
  are the four values. It subscribes to its speaker and recomputes on every change.
  The set of speakers is rebuilt from the config on `CONFIG_CHANGED_EVENT`, so a
  sensor appears as soon as a button targets a speaker and goes away when the last
  one stops. Membership is keyed on the *target*, not on whether a `${_queue.x}`
  token is present, so the sensor exists before the user types the token.
- **`${_queue.x}` is an alias.** `expand_queue_alias` rewrites it to
  `${sensor.<speaker>_queue.x}`. The sensor's entity id is set to exactly that, so the
  alias needs no lookup (renaming the sensor's entity id breaks it). From there it is an ordinary
  variable: watched by the state listener,
  visible in Developer Tools, and none of that had to be written. The bespoke
  substitution pass this feature used to need is gone.
- **Sonos only, in one file.** `config/media_queue/queue.py` calls `sonos.get_queue`
  (`SupportsResponse.ONLY`), reads `queue_position`/`queue_size`, and works out the
  neighbours (pure, no `hass`). A second integration gets its own reader when one is
  needed; there is deliberately no provider abstraction for a single provider.
- **The regex stays narrow.** `_queue.next_song` is shaped exactly like an entity id,
  so the alias has to run before the entity pass or `ENTITY_TOKEN_RE` would strip it
  as an unknown entity. `DOTTED_TOKEN_RE` is spelt `_queue\.` plus the four names
  rather than a general `_namespace.key` — a general one would also match
  `${_device.volume_level}`, which is an entity variable in disguise and has always
  classified as a *name*, so page titles everywhere would change meaning.
- **The queue is identified by its length**, not by `media_content_id` — that names
  the *current* track, so it changes on every skip and would refetch on exactly the
  button that reads it. The one case a length cannot tell apart, a different queue of
  the same length, is narrowed by cross-checking the held title at the current
  position against the live `media_title`; a mismatch drops the copy. That proves the
  playing slot only — a same-length edit leaving the current track in place goes
  unnoticed until the next refresh. `MIN_REFRESH_INTERVAL` (30 s, per speaker) bounds
  every path into a fetch; a request arriving inside it is held for the remainder
  rather than dropped, because the state change that spotted the stale copy is
  consumed once.
- **Empty on purpose**, in every case where the honest answer is "no": no queue
  position at all (radio, TV, line-in publish none), **shuffle** on (a fetched queue is
  in *stored* order while the speaker plays it shuffled, so the neighbouring entry is
  simply not the next track), either end of a queue without `repeat: all`, and a
  position past `MAX_TRACKS`. `repeat: one` is not blank: the next track genuinely is
  this one again. A confident wrong title is worse than no title — that is the whole
  reason these exist instead of printing `${_device.media_title}` beside the word "Next".
- **All four keys are always returned**, blank rather than absent: an absent key is
  stripped as wreckage and that path keeps the separator, so
  `"${_state} - ${_queue.next_song}"` on a radio stream would reach the device reading
  "Next -".
- **Two remotes.** The sensors describe speakers, not remotes, so there is one per
  speaker across every remote, added through whichever entry is loaded. When that entry
  unloads its sensors go with it, and the next sync adds them back through another.
- **A fixed glyph is not a fixed label.** The live rung in `state_listener.py` used to
  ask only "does the picture change?" — a toggle rule, a state-keyed glyph, or a tint.
  `media_next_track` is one-way so it has no state glyph, and a media_player is
  neither tintable nor fillable, so the button fell out of the flush entirely. A label
  containing `${` is now its own reason to repaint.
- **Panel**: `_targetsQueue` offers the four entries in `_tooltipTokenOptions` when the
  target's `sensor.<speaker>_queue` exists -- the backend keeps one for exactly the
  speakers it can read, so there is no list of integrations to mirror. `_displayTooltip`
  adds the keys as blanks, since only the backend can read a queue.

### A label made of tokens is a shape

`is_token_only_tooltip` decides whether a stored tooltip is a *name* or a *shape*
made only of placeholders. Either is printed as it reads; the classification only
keeps a shape from being handed out as the live tooltip's static fallback, and lets
the panel offer the derived `${_state}` in place of an auto-filled name.

A separator left between two placeholders is part of the shape, not a word:
`"${_state} - ${_device.media_title}"` is as unnamed as `"${_state}"`. The same character class
decides both this and which dangling separator `DANGLING_SEPARATOR_RE` takes away
when a token resolves to nothing — `SEPARATOR_CHARS` in `shared/tooltips.py` is the
one definition.

A stored label -- the user's, a template's, a source's -- is printed as it reads with
its placeholders filled, and nothing is put in front of it; if it reads as nothing,
the tooltip is empty. Only a label that is empty, or merely the library entry's own
name and not marked `tooltip_edited`, is derived (attribute state, next state, static
name, service word). `_isTokenOnlyTooltip` in `lizaip-helpers.js` is the panel's
twin, held to the same answers by `tests/label_parity_cases.json`.

#### The Action Library entry of a preset button

A button's tooltip names its Action Library entry. A tooltip built out of
placeholders (`"${_state} - ${_device.media_title}"`) is a shape, not a name, so
`generate.py → _register_action` names that entry after the service instead, as the
panel names a new action (`button_tooltips.for_service`, `_deriveActionName`):
`media_player.media_play_pause` is "Play Pause".

### Entity variables

Button tooltips (`tooltip`), button icons (`icon`, including context overrides) and
page titles (`title` of a page) accept `${domain.object_id}` and
`${domain.object_id.attribute}`. User documentation with examples, including a template
helper for battery icons: [README.public.md → Live values on the remote](../../README.public.md#live-values-on-the-remote).

- **The Variables switch** (Settings → Behaviour → Variables, option
  `variables_enabled`). On firmware `< 11.5.0` (or unknown), it is off by default
  (`DEFAULT_VARIABLES_ENABLED`): an entry without the option reads as off, and a stored
  True or False is kept. On firmware `>= 11.5.0`, variables are always enabled and the
  switch is hidden (the update-interval slider stays visible). Off, no `${…}` is read --
  `${sensor.x}`, calculations, `history:` graphs, and `${_device…}`, `${_queue…}`,
  `${_state}`, `${_name}` alike (`variables_scope` at every page build, live repaint
  and panel preview). In page titles each variable resolves to an empty string
  without changing the saved title. In other text it is
  `VARIABLE_OFF_TEXT_ICON` (`shared.tokens.silence_variables` leaves
  `VARIABLE_OFF_MARK`, which tooltip cleaning cannot trim; `show_variable_marks`
  turns it into an icon part in the drawn URLs and `resolve_variables`), and a picture or graph shows
  `VARIABLE_OFF_ICON`. The live listener watches nothing (`config.variables._token_reads`).
- **Value** (`const.entity_token_value`): the state rounded to the entity registry's
  `options.sensor.display_precision` (else `suggested_display_precision`) plus
  `unit_of_measurement`; an attribute as stored (lists joined with `, `, booleans
  `on`/`off`, whole floats without `.0`). `unknown`, `unavailable` or a missing entity
  yields `""`, and the token collapses together with a dangling separator.
- **Tooltips**: `substitute_tooltip_tokens(text, values, hass)` fills entity tokens before
  `${_state}`/`${_name}`, in both the sync ladder (`button_rendering`) and the live ladder
  (`action_controller/icons.py`). `${_state}`/`${_name}` never match the entity pattern
  (no dot), and a label of only an entity token counts as the user's own words.
- **Pictures in tooltips** (`tokens.finish_tooltip`): a tooltip that names a picture
  (`is_media_source`) is resolved by `resolve_image_tokens`, like an image or a title, in
  both ladders; `substitute_tooltip_tokens` only fills `${_state}`/`${_name}` in it and
  `clean_tooltip_text` leaves it alone.
- **Images and titles** (`button_rendering.with_resolved_icon`): all or nothing — if
  any token is empty the image is dropped and the derived icon is used (a title is
  blank). A token keeps its unit, as in a tooltip, unless it is glued into a name
  (`mdi:battery-${…}`): a unit there is not an icon.
- **Live updates** (`config/variables.py`): watches every entity named in a tooltip, image
  or page title, refreshes that set on `CONFIG_CHANGED_EVENT`, and on a state change
  runs `sync_config_to_device` at most every 2 s. The value is part of the page payload
  and therefore of the page hash, so only pages whose output changed are resent.
- **Panel**: `_entityTokenValue`, `_substituteEntityTokens`, `_resolveImageVariables`
  and `_resolvedPageTitle` in `lizaip-helpers.js` mirror the Python, reading
  `hass.states` and `hass.entities[…].display_precision`.

### Pages

The device supports multiple pages of buttons. Pages are managed via the config panel:
- Every page is equal — the first one holds no special status and can be renamed, reordered or deleted like any other
- A new page is posted without an ID and the backend mints one: `generate_page_id` returns `max(existing) + 1`. IDs are sequential, not gap-filling — a hole in the middle is never backfilled, but deleting the highest page frees its ID for the next add. The protocol's range is `1…4294967295` (0 is reserved, see `PROTOCOL.md` §3); the generator enforces the lower bound but not the upper one, so an overflow is only reachable by hand-editing a page file, and `is_valid_page_id` catches it during sync
- Pages are synced to the device using hash-based diffing (unchanged pages are skipped)
- **Max pages** (Settings → Device, options `max_pages_enabled`, on by default, and
  `max_pages`, at least 1, default 20) counts every page, subpages included. On firmware
  `>= 11.5.0`, the limit is always disabled (unlimited) and hidden in Settings.
  `config.page_limit.page_room_error` refuses only a change that grows the count past
  the limit (`page_limit_reached`): adding, duplicating, a template and a restore. A
  paginated template adds no part past it. Pages already over it are kept and can still
  be edited or deleted

#### Page templates

A template is a YAML file under `assets/templates/` (shipped),
`<config>/lizaip/templates/` or `<config>/www/templates/` (yours, offered under
**My Templates**). Template IDs are unique across all directories; an existing
template takes precedence over a duplicate in `www/templates/`. Files in
`www` are served by Home Assistant and may be accessible without authentication,
so keep secrets in the private `lizaip/templates/` directory instead. A button's
options subpages are templates under `assets/options/` (shipped) or
`<config>/lizaip/options/` (yours, under **My Templates**): offered only under
**Add options…**, with ids of their own (`options:<file stem>`), so
`options/sonos.yaml` never clashes with the Sonos page template. The options
folder works as the templates folder does -- subfolders, `_group.yaml`, `01_`
ordering -- and a subfolder's id is `options/<name>`, apart from a template
folder of the same name. An options template may leave `integration` out of its
`target_selector.device` -- it is reached only from a button that already drives
the device, so naming the domain is enough. An options template may also name
several pages: a button has one long touch and no more, so the first page is
what it opens and the rest are subpages its tiles lead to -- which is how
`options/light.yaml` offers a lamp's scenes behind the same button as its
colours. A button the device cannot use is left out with its own `requires`:
`requires: {capabilities: {supported_color_modes: [hs, rgb]}}` keeps it only
for a device whose entity registry declares *any* of those, and
`requires: {items: scene}` only when the `scene` placeholder lists something
for the target. A slot may also list tiles, best first: the device gets the
first it can use, so the light hub shows colours on a colour lamp and brightness
steps on a white or dimmable one. A slot nothing fits stays empty, and a subpage
whose last tile went with it is not created. Not everything needs a
page: a tile that names a slider capability in its `overrides` arms the
vertical slider while it is the selection, which is how the same file offers the whole 2000-6500 K white range
without a grid of presets. Inside a placeholder's `spec`, `@target` is the
entity the page was bound to and `@target_entry` its config entry --
`spec: {area: "@target"}` on the `scenes` source is the scenes of the room
the target sits in rather than the whole house's, and none for a target in no
area. A template
starts with `version: 2`, the template format it is written in: a file without one
is format 1 (buttons at the top level, `unbound`, `name_key`), which is no longer
read, and a file in a format this release does not know is skipped with a warning.
A page made from a template records the format too (`template.version`), so a page
of an older format can be brought up to date when it is read
(`config/store.py` `_migrate_page_file`, in memory; the next save writes the new
form). A stored page file says `title:` for its title and, on each button,
`tooltip:` / `tooltip_edited:` for its text and `icon:` / `icon_pinned:` for its
picture; files written by an earlier release said `image:` (title), `label:`,
`label_edited:`, `image:` and `image_pinned:` (button), and are read as the new names. Its
file level says what the template is — `name`, `icon`, `description`,
`target_selector` (none: bound to nothing, added without asking for a device), `placeholders` — and every page it makes is named
under `pages:`, a single page included. The first page is the one the remote
lands on; each page made remembers its name (`template.page`), which is how a
refresh finds its buttons again.

The file name is the template's id and its place: cards are listed by file name, so
`01_sonos.yaml` comes before `sonos-cover.yaml` (digits sort before letters), and the
leading `NN_` is no part of the id -- `01_sonos.yaml` is template `sonos`. A template without `pages:` makes one empty
page with no title (the blank page).

| Page key | Meaning |
|---|---|
| `buttons` | The page's buttons, keyed by slot (`button_1`…`button_12`, `button_back`, `slider_vertical`, …) |
| `title` | The page's title. A first page without one is headed with the template's `icon`; `{translate: <key>}` takes it from the `page_titles` translations, in the remote's language |
| `subpage` | `true`: left out of the remote's page order; only buttons lead to it |
| `template` | This page is another template's first page; `buttons` beside it are laid over that page |

**Translated words.** `{translate: <key>}` stands for words from a translation
table, in the reader's language; the key may also be the English words
(`{translate: Volume Up}` is `volume_up`), which are shown as written when no
table has them. Quote a key YAML would read otherwise (`{translate: "off"}`).
Translate the word and write the value beside it --
`tooltip: "{translate: brightness} 25 %"` -- rather than a wording per value.
The key may also be a variable -- `"{translate: ${_state}}"`,
`"text:{translate: ${switch.fan}}"` -- whose value is looked up once it is
filled in, and shown as it is when no table has it. The state reads the same
with or without `{translate: }`: as a label (`button_tooltips`, "Aus") when it
opens the tooltip, as a word in the sentence (`state_words`, "Lampe aus") when
it follows other words.

| Where | Table | Language |
|---|---|---|
| `name`, `description` (template or `_group.yaml`) | the panel's (`lizaip-i18n.js`) | the panel's |
| a page's whole `title` | `page_titles` | the remote's |
| a button's `tooltip` | `button_tooltips` | the remote's |
| inside any picture, tooltip or title: `text:{translate: volume}` | `button_tooltips`, then `page_titles` | the remote's, each time it is drawn |

**Numbers.** A number written as a button's `icon` is that number drawn as text
(`icon: 1` is `icon: "text:1"`), and one written as its `tooltip` is its text, so a
keypad needs no quotes.

A button with `goto_page: <name>` leads to that page of the same template; adding the
template turns it into the remote's own go-to-page command. The shipped templates end
a forward link's tooltip in an ellipsis (`"{translate: apps}…"`, read "Apps…") to say
another page follows; back buttons keep a plain label. All pages are added
as one set: **Change device…** on the first page moves them all, and deleting it
deletes the pages that came with it.

```yaml
version: 2
name: Sonos
icon: mdi:music-circle
target_selector:
  device: {integration: sonos, primary_domain: media_player}
pages:
  now-playing:
    title: "logo:sonos ${_device}"
    buttons:
      button_3: {tooltip: Playlists…, icon: mdi:playlist-music, goto_page: playlists}
      button_4: {tooltip: Radio…, icon: mdi:radio, goto_page: radio}
      # … artwork and transport
  playlists:
    subpage: true
    template: sonos-playlists
    buttons:
      button_back: {tooltip: Now Playing, goto_page: now-playing}
  radio:
    subpage: true
    template: sonos-radio
    buttons:
      button_back: {tooltip: Now Playing, goto_page: now-playing}
```

**Devices without entities.** `device: {integration: lizaip, subentry_type: ir_device}`
offers the devices of that kind of config subentry instead of asking for an entity
domain: an IR device has none, and its page's `@ir:<key>` values are filled with
that device's key names, each sent as a `lizaip.send_ir` of the key.

**Pages that grow with their items.** A page that says `paginate: <placeholder>`
is repeated while that placeholder has more items than the page shows: each
repeat (a *part*) shows the next run, every `@<placeholder>[N]` moved on by
the highest `N` on the page. Adding the template makes the first part; every
refresh then counts the items and adds the parts that are missing, up to
`max_parts` (default 4), or removes trailing parts whose items have all gone
(not one holding a button you put there). A source that cannot be read -- a
TV that is off -- leaves the parts as they are. A part has the page's title
with its number, is a subpage when the page is, and belongs to the set.
`goto_page: next` and `goto_page: previous` lead to the neighbouring part, and are
left empty where it does not exist. A button that is one thing on the last part and
another before it says both: `placeholder:` is what the last part shows, `more_parts:`
what the others show. `placeholder: "@app[12]"` with a `goto_page: next` under
`more_parts:` puts a twelfth item where the way on would be, so twelve fit one page;
items under `placeholder:` of such a button are not counted into the span.

```yaml
  apps:
    subpage: true
    paginate: app          # @app[1..11] here, @app[12..22] on part 2, …
    max_parts: 3
    buttons:
      button_1: "@app[1]"
      # … button_11: "@app[11]"
      button_12:
        placeholder: "@app[12]"            # on the last page
        more_parts:                        # while another follows
          {icon: mdi:dots-horizontal, tooltip: {translate: more}, goto_page: next}
      button_back: {icon: mdi:arrow-left, tooltip: {translate: back}, goto_page: [previous, remote]}
```

### Settings (gear tab)

The gear icon at the right end of the panel's tabs opens the settings of the selected
remote. While the [Fontbook](https://github.com/ruwidoaustria/lizaip_ha_fonts)
integration is installed, its row of sections has a **Fontbook** group beside **Appearance**,
showing Fontbook's own panel, where the fonts offered here are managed.

**Device → Reload on page change → Send a page again when it is opened** (on by
default on firmware `< 11.5.0`; always disabled and hidden on firmware `>= 11.5.0`). The remote keeps about 400 images and drops the oldest when it needs
room; it draws a page from that cache only, so a dropped image would stay blank.
With this on, each time the remote opens a page (and stays on it for half a
second) Home Assistant sends it that page again, unchanged, and the remote
fetches the images it is missing. The same happens when the remote is picked up
(its *in hand* report), for the page it shows. Switched off, the card warns that lizaIP might
not work as expected: on a remote with more than about 400 images, tiles can
stay blank.

**Device → Max pages → Limit the number of pages** (on by default) caps how many
pages, subpages included, the remote may hold (at least 1, 20 by default). Pages already
over the limit stay; only adding more is refused.

### Devel tab

The debug tools (report, traffic, logging, debug port, memory, random pages, adding an IR device from a dropped or pasted code table) live in the
separate `lizaip_devel` integration. While it is installed the panel shows a **Devel** tab
in place of the former Debug tab, showing `lizaip_devel`'s own panel. lizaIP loads it by
itself when the folder is there: it is not added under **Devices & services**, has no
entry of its own and adds no sidebar entry. Remove the folder to turn it off.

The **font** and **font size** of page **titles** and of **tooltips** belong to the
remote's [theme](#themes) and are edited there, not per remote: the font list holds
the bundled fonts and your own from `/config/www/fonts/`, and the size is limited to
what fits the image (titles 6–50 px, tooltips 6–40 px).

The **Icon options** card holds the two [icon tint and fill](#icon-tint-and-fill)
switches and the fill step (1–25 %, default 5 %). The switches both start off, so
neither the tint nor the fill appears until asked for. All three are stored
in the integration entry's options rather than in `settings.yaml`, and a change resyncs
the remote.

A change is saved at once to `/config/lizaip/<device_id>/settings.yaml` and pushed to
the remote:

```yaml
theme: default
longtouch:
  enabled: false
toggle:
  enabled: false
options:
  enabled: false
```

The file names the theme but never copies its text: a `title:` or `tooltip:` block an
older version left behind is ignored and dropped the next time the settings are saved,
so editing the theme reaches every remote drawing with it.

The remote caches images by URL, so the text style is part of the title and tooltip URLs
(`&font_size=…`, plus `&font=…` when it differs from the default); editing a theme
therefore re-sends the affected pages once. On the default theme the URLs are the same
as before the setting existed. A title that names its own `font=` or `font_size=` keeps
it. A font that is later removed is drawn in the default font until it is back. Edits
made to `settings.yaml` by hand take effect after a restart.

### Themes

A theme is one named set of the defaults a remote draws with, picked per remote
at the top of the gear tab and stored as `theme:` in its `settings.yaml`. It
sits below everything the user has configured:

```
built-in defaults -> theme -> settings.yaml -> page default_color
  -> per-button config -> live entity state
```

so a theme only replaces what would otherwise be a default: the tint palette,
the state colours, the default foreground, the title and tooltip text style,
and the default on/off glyphs. Picking one never overwrites a choice a user
made.

Colours, text and on/off icons are three parts a theme file describes. A
remote picks one theme for all three, so `theme:` normally holds a plain name;
the backend still reads and writes the mapping `{colors:, text:, icons:}`,
because a remote set up while the panel offered three rows may hold one and
must keep drawing as it did. `compose_id` joins the three with a
`.`; a dot cannot occur in a theme id, so `split_id` is unambiguous. It also
collapses, because `monochrome` and `monochrome.monochrome.monochrome` are the
same pixels and two URLs for one picture would halve the remote's image cache. `compose` builds
one `Theme` out of three — colours from the first, text from the second, icon
overrides from the third — and caches it, so everything downstream still sees a
single theme.

Picking a theme leaves both text blocks out of the save, so the incoming theme
seeds them: a font kept across the pick would hide the new theme's text behind
cards that are not on screen. The *Page title* and *Tooltip* cards appear only
under the panel's **Use my own text for this remote** switch — a transient
panel flag plus "the stored text differs from the resolved theme's", not a
stored setting.

`default` is a file like the others, `assets/themes/default.yaml`, and the
only place the defaults are written down: `imgserv/const.py` reads `COLOR_NAMES`,
`PALETTE_NAMES`, the default foreground and the title and tooltip font from it
when imported, and `shared/icon_defaults.py` reads its `icons:` block as the
shipped icon table. Only `black`, `transparent` and the canvas sizes stay in
code. A broken shipped `default.yaml` stops the integration from loading
rather than drawing from a second copy. The shipped default's `icons:` block
equals the table, so it overrides nothing and its revision is that of the
built-in values. It can be edited
the way a shipped theme is: a `default.yaml` in `/config/lizaip/themes` stands
in for it, and deleting that file puts the shipped one back. The other themes are read from
`custom_components/lizaip/assets/themes/*.yaml` and
from `/config/lizaip/themes/*.yaml`; a theme's id is its file name without the
extension, lowercased, and a user file stands in for a shipped one of the same
id. Both folders are read once at setup, so a new file needs a
restart.

No theme name and no digest travel in an image URL. imgserv takes only one
thing from a theme -- the colour a picture is drawn in -- so that colour is what
the URL carries, and only where it matters: an icon, words or a graph drawn in
one colour, or a logo shipped only as an SVG. It is written as given (`fg=white`,
or nothing for the foreground) while the remote's theme, the shipped default and
the default imgserv has loaded all draw it the same, and as the exact hex
(`fg=FFFF00`) otherwise. A `media:` cover, a logo in its own colours, or any
picture whose colour the theme leaves alone keeps its URL, so switching or
editing a theme makes the remote fetch again exactly the pictures that look
different -- the remote caches by URL, and a changed URL is all it needs.

A theme's `colors.palette` re-colours and reorders the swatches but never
shrinks what `?fg=` accepts — a button already configured with a colour the
palette leaves out still draws. `transparent` cannot be re-pointed at all.
The `icons:` block is merged over the shipped table (the `icons:` block of the
shipped `default.yaml`) one nesting level deep,
into a per-remote table; the module-level `icon_defaults` singleton is never
mutated, so two remotes on two themes cannot collide. A file section a theme
leaves out keeps its shipped values.

A theme may name a `tint:` instead of spelling out its colours. Every name in
`TINT_SHADES` is re-pointed at that colour mixed some way toward black, which
keeps the hue exactly and cannot invert the ramp the way moving a lightness
can when the tint is already dark. It is applied *before* the file's own
`colors:` block, so an explicit entry still wins. `black` and `transparent`
are left alone; `unavailable` sits below every other name, because one hue has
no other way to mark a dead tile.

`list_themes` carries each theme's resolved colours and text style plus the
glyphs it re-points (`Theme.icon_changes`) and which axes it moves at all
(`Theme.differences`). The custom theme editor folds that list per reuse row by
what each theme does on that axis, so a theme that moves only its text is never
offered as a colour that changes nothing. A `preset: false` file is offered
only there, never as a theme to pick.

Every picture in the theme card asks `image_urls` with a `theme` of its own,
which is what lets a tile show a theme before anything is saved: an item naming
a theme is drawn entirely in it, text style included, because what it previews
is the theme rather than this remote's settings. The tiles ask by the palette's
*names*, so they resolve through the theme exactly as the device does.

Hex values in a theme file have to be quoted. YAML reads an unquoted `859900`
as a number and an unquoted `001122` as octal, so the digits never reach the
parser; the built-in colour is kept and a warning naming the theme and the
colour is logged. `test_no_bundled_theme_loses_a_colour_to_yaml` reads the
shipped files as text so a bundled theme cannot regress into it.

See the user guide's **Themes** section for the file format.

### Config Panel WebSocket API

The frontend panel communicates with HA via these WebSocket commands. Access is
not uniform: commands scoped to one remote carry `config/access.py`'s
`require_device_access` and admit an administrator or a user the remote is
assigned to; the rest are either administrators-only or open to any
authenticated user (see the classification in `config/websocket/__init__.py`
and the AST pins in `tests/test_remote_access.py`).

| Command | Description |
|---------|-------------|
| `lizaip_config/list_devices` | List all configured lizaIP devices |
| `lizaip_config/get_blueprint` | Get the button template blueprint for a device's model (default when no `entry_id`) |
| `lizaip_config/get_actions` | Get the action library for a device |
| `lizaip_config/save_actions` | Save the action library |
| `lizaip_config/get_assignments` | Get button→action assignments for a page |
| `lizaip_config/get_all_assignments` | Get every page's assignments in one call (keyed by page id as a string) |
| `lizaip_config/save_assignments` | Save assignments and push to device |
| `lizaip_config/get_pages` | Get the pages list |
| `lizaip_config/set_pages` | Replace the pages list |
| `lizaip_config/update_page` | Update a page's `title` and/or default colour |
| `lizaip_config/get_settings` | Get a device's title/tooltip text settings, with the defaults, the installed fonts, the size limits, the theme list and the resolved theme |
| `lizaip_config/list_logos` | Sorted bundled and user-provided logo names, read afresh from disk |
| `lizaip_config/set_settings` | Validate and save the text settings and push them to the device |
| `lizaip_config/image_urls` | The `imgserv://` URL the device is sent for each `{value, kind: tile\|title\|tooltip, color, percent}`, built by the same `resolve_icon_url` / `resolve_title_url` / `resolve_tooltip_url` as the page sync |
| `lizaip_config/sync_custom_icons` | Report the browser's extra icon sets (`window.customIcons`); answers the names the remote asked for that imgserv has no shape for yet |
| `lizaip_config/store_custom_icons` | Upload icon shapes from those sets (`getIcon()`), which imgserv then draws |
| `lizaip_config/get_button_tooltips` | Translated action wordings for a device's language |
| `lizaip_config/subscribe_devices` | The caller's device list, re-sent whenever an assignment changes |
| `lizaip_config/list_persons` | Admin-only. Home Assistant persons with the user account behind each, and why one cannot be assigned |
| `lizaip_config/set_device_users` | Admin-only. Write a remote's assigned user ids to `entry.options[assigned_users]` |

## Localization

**Every user-facing string belongs in `strings.json`.** This follows Home
Assistant's [custom integration
localization](https://developers.home-assistant.io/docs/internationalization/custom_integration):
`strings.json` is the English source, and `translations/<lang>.json` is what HA
loads at runtime.

The integration's own wordings — `button_tooltips`, `state_words` and
`page_titles` — are not Home Assistant strings, and hassfest rejects them in
`strings.json`. They live in `i18n/<lang>.json`, with `i18n/en.json` as the
English source.

To add a string:

1. Add the key to `strings.json` (or `i18n/en.json` for a wording).
2. Run `python3 scripts/sync_translations.py --fix` to propagate it to every
   `translations/<lang>.json` (or `i18n/<lang>.json`), backfilling English
   where no translation exists.
3. Read it at runtime — never inline the text in Python or JavaScript.

`tests/test_translations.py` enforces this: key parity across languages,
matching `{placeholders}`, and a grep that fails if a translated wording is
pasted back into the panel sources.

### Button tooltips

The words a button prints for what a press *does* ("Mute", "Repeat all") live
under the `button_tooltips` key of `i18n/<lang>.json`. Both halves of the app
read the same file:

- **Python** — `shared.i18n.button_tooltips.get(key, lang)` reads
  `i18n/<lang>.json` directly. This is what the physical remote renders.
- **Panel JS** — fetches `lizaip_config/get_button_tooltips` at startup and on
  every device switch. It holds no table of its own, so the panel and the
  device cannot disagree.

Shipped languages: **English, German, French, Italian**. Missing keys fall back
to English, then to a title-cased key, so a gap is readable rather than blank.

> The German and Italian wordings for the attribute actions
> (shuffle/oscillate/repeat) are this project's own — Home Assistant has no
> upstream translation for them to defer to — and want a native-speaker review
> before anyone calls them final. French has no attribute wordings at all yet
> and falls back to English.

These are deliberately *not* taken from HA's `state_translated` /
`hass.localize`. Those name a **state** ("Playing"); these name the **action** a
press performs ("Repeat all"), and HA has no translation at all for `unmute`,
`shuffle_on`, `oscillate_*` or `repeat_*` as actions. Two wordings also diverge
from HA on purpose — see the comments in `shared/i18n.py`.

### Per-device language

Which of those four languages a remote prints is a **per-device option**, set
the same way as optimistic updates:

**Settings → Devices & Services → lizaIP → (device) → Configure → Device language**

| Value | Meaning |
|-------|---------|
| `Automatic` (default) | Follow the config panel's language, then Home Assistant's, then English. This is what every device did before the option existed. |
| `English` / `Deutsch` / `Français` / `Italiano` | Pin this remote to that language, whatever the browser or Home Assistant is set to. |

Per device and not global because the language belongs to the *hardware*: a
household can have a remote in the kitchen labelled in Italian and one in the
study in English, and the browser the panel happens to be open in says nothing
about either.

Changing it re-pushes the page immediately — the entry's update listener calls
`sync_config_to_device`, so the remote relabels without a restart. A device
that is offline at that moment picks the new wording up on its next sync.

Three places build a button label and all three read the option from the same
config entry, or the label would change under the user: `button_rendering` (at
save time), `action_controller/icons` (on the next state change) and
`action_controller/buttons` (the optimistic update on press).

## Light colour on button icons

A button bound to a colour-capable light renders its tile icon in the light's own
colour, the way Home Assistant tints a light's icon on a tile card. A red lamp and
a blue lamp no longer look identical on the remote.

`state_color.py` is a port of HA's `hui-tile-card._computeStateColor`:

```
rgb2hsv(rgb_color)          # h 0-360, s 0-1, v 0-255
if s < 0.1:   v = 225       # near-white: dim it instead of inventing a hue
elif s < 0.4: s = 0.4       # washed out: boost so it stays legible
hsv2rgb(...) -> hex         # handed to imgserv as ?fg=
```

...with one exemption: a light reporting `color_mode: color_temp` skips both
rules and is handed on exactly as HA computed it.

Those two rules are HA's, and right in HA — a dashboard can be on a light theme,
where a pale 5000 K white on white is invisible. This display is not that:
`imgserv` flattens every tile onto `FLATTEN_COLOR`, black, so a near-white tint
already reads, and the contrast they buy is contrast already had.

Applied to a tunable-white lamp they are actively destructive. The blackbody
line HA walks for `color_temp_kelvin` has a near-constant hue, so *saturation is
the only thing* separating 2700 K from 5000 K — and `s = 0.4` erases exactly
that. Measured over 2000-6500 K in 250 K steps, before the exemption:

| | distinct tints | worst collision |
| --- | --- | --- |
| with the clamps | 12 / 19 | 3750-5500 K, eight steps, all `FFC898` |
| exempt | 18 / 19 | one pair, 6000/6250 K |

So a 1750 K band across the most-used part of the range drew one identical tile
— dragging the temperature slider moved the icon not at all — and then the
near-white rule discarded the hue and snapped 5750 K upwards to grey. The one
surviving collision is the channel quantiser (`_QUANTIZE_STEP`, 8) merging two
RGBs that differ by less than a step, which is the URL-cache budget working as
intended rather than a rule eating the signal.

The exemption is deliberately narrow: an `rgb`/`hs`/`xy` light keeps HA's
behaviour unchanged, so the divergence is confined to the case that needs it.
`tests/parity_cases.json#icon_tint` carries cases on both sides of the gate.

The colour reaches the hardware as a normal `img_tile` URL — there is no new
protocol surface. Two producers build it and must agree, or a tile would visibly
change colour a second after the page loads:

* `page_payload._button_icon_style` — the full page sync.
* `action_controller/state_listener` — the live update, pushed as a partial
  `set_page` when the light changes. The state tracker fires on attribute
  changes too, so a colour change alone is enough.

Both resolve the colour from the button's *whole* target via
`state_icon.icon_style_for_entities`, never from the entity that happened to
change. A button bound to an area has several lights, and any of them firing
wakes it: the listener once tinted from that one lamp, so an off member
repainted the tile to the page colour while a lit member was still on, and with
two members dirty in one flush the winner came down to set-iteration order.

That resolver also returns the brightness fill alongside the tint, so both
facets come off the *same* member. Read facet-by-facet they could disagree — a
lit but colourless bulb supplying the level while a second, coloured lamp
supplied the tint, drawing a tile neither lamp was showing.

#### How smoothly the fill tracks the lamp

Two numbers and a gradient, all three there for the same reason — a fill that
snaps between a handful of poses reads as a status light, not as a level:

* **`state_brightness._QUANTIZE_STEP` (2)** is a pixel budget, not a round
  number. Every tile is 50 px (`SIZE_IDS`), so there is a hard ceiling on how
  many *distinguishable* fills the renderer can produce, and the step was picked
  to sit exactly on it. Running each candidate through `apply_percent_tint` and
  comparing the resulting alpha columns:

  | step | levels | distinct renders | adjacent levels that differ |
  | ---: | -----: | ---------------: | --------------------------: |
  |   10 |     10 |               10 |                      9 of 9 |
  |    5 |     20 |               20 |                    19 of 19 |
  |    2 |     50 |               50 |                    49 of 49 |
  |    1 |    100 |           **51** |                **50 of 99** |

  2 saturates the renderer — every level is its own picture. 1 adds fifty more
  levels and *one* more picture: half of its levels are byte-identical to their
  neighbour, so they are cache entries and `set_page` traffic buying a
  difference nobody can see. That cost is real, because the value goes into the
  image URL and one lamp can own a button on three pages.

  The old step of 20 used five of the available positions, jumping a fifth of
  the glyph at a time; 10 moved it ~4.8 px at a time, and that quantum was what
  remained of the "steppiness". Note none of this is a *frame-rate* choice —
  the remote's *update interval* setting (`variables_interval_ms`, 500 ms by default) caps pushes whatever the step is.
  What a finer step buys is that each of those frames lands on the value the
  finger is at rather than on the nearest multiple of 10.
  `tests/test_render.py::test_every_level_the_quantiser_can_emit_is_its_own_picture`
  asserts the table against the live constant, so tightening the step without
  re-measuring fails rather than shipping silently.

  The 5 above is only the *default*, and it is deliberately coarser than the
  table's ceiling of 2: the table says what the renderer can draw, not what the
  *device* can afford to fetch. A percent it has not cached costs it an image
  fetch before it can paint — p50 ~220 ms against ~58 ms cached — so 20 levels
  warm the cache 2.5× sooner than 50 while still rendering distinctly.
  **Gear tab → Icon options → Fill step** (WS `lizaip_config/set_icon_options`,
  stored in `entry.options`; it used to be an options-flow section)
  overrides it per entry, anywhere from 1 to 25. The table says what the
  renderer can draw; it cannot say what a given install should pay for, and the
  two considerations pull apart on a template that repeats one lamp across many
  pages, where each extra level multiplies into that many more `set_page`
  pushes and cached images. Reading it is `state_brightness.read_fill_step`,
  which is deliberately unshockable — options outlive the version that wrote
  them and can be hand-edited in `.storage`, and this runs inside a state
  callback, so a value it could not parse would take down the flush for every
  button on the page rather than mis-draw one. Anything unusable falls back to
  the default and anything out of range is clamped.

  Three places build a tile's style — the page push (`config/page_payload.py`),
  the live state listener, and the button entity — and all three resolve the
  step from the same entry options. They have to: they render into the same
  image URL, so one of them still assuming the default would keep re-pushing
  its own answer and the icon would oscillate between two fills instead of
  settling. `tests/test_state_icon.py::TestTheFillStepIsConfigurable` pins each
  path separately for that reason.

  The panel is the fourth renderer and the awkward one, because it draws its
  own preview rather than fetching the device's images. It learns the step over
  `lizaip_config/get_icon_options`, which is entry-scoped — unlike
  `get_features`, which answers for the whole build — and it asks per entry,
  alongside the pages, since two remotes can hold different steps and the panel
  switches between them without reloading. If the call fails it stays on the
  default, which is right for every entry that has not changed the setting.
  `tests/parity_cases.json` carries `icon_fill` cases at steps 1, 10 and 25 as
  well as the default, so the two quantisers are pinned against each other
  across the configurable range rather than only where they started.
* **`imgserv.const.PERCENT_FEATHER_FRACTION` (0.08)** ramps the alpha across the
  boundary instead of switching it. A hard switch drew a horizontal rule as
  prominent as the fill it described, and the ramp also hides what is left of
  the quantisation: adjacent levels overlap, so the fill appears to slide. The
  ramp is anchored to *end* at the boundary, so the filled band is never shaved
  — the filled band is fully opaque either way. `0` and `100` keep a hard
  edge, having no interior boundary to soften.
* **Fill is measured in ink, not in rows** (`render._ink_boundary_row`). Splitting
  the tile geometrically assumes the glyph is spread evenly down it, and icons
  are not drawn that way. `mdi:lightbulb-off` is the worst case: its bottom fifth
  is the detached screw base, then a transparent gap, then the body. Filling by
  row, low levels spent their whole budget on the base and the gap — the tile
  read as a lit indicator rather than a low level — and the levels whose boundary
  landed *in* the gap drew the identical picture, so the dimmer moved and the
  icon did not. Measured on the real glyph, consecutive 5 % levels changed the
  lit area by anywhere from 0.2 to 3.1 percentage points, and the top three
  levels were indistinguishable. Measuring in ink makes every step light the same
  amount of glyph (1.2–2.1 points on the same icon, no stalled levels), and costs
  nothing on an evenly-inked tile, where the two rules agree exactly. The boundary
  is deliberately *fractional*: snapping it to a whole row would trade the old
  dead zone for a new one, since an ink-dense row would otherwise absorb a wide
  range of percentages into one identical picture.
* **The remote's update interval** (`variables_interval_ms`, default 500 ms) is
  the shortest gap between two live icon pushes; the listener never pushes more
  often. The first change after a quiet spell goes out at once (*leading* edge),
  later ones wait out what is left of the interval without restarting it, so a
  held dimmer still updates once per interval. `last_sent` drops any flush that
  would change nothing.

`action_controller/buttons` is the third, evaluating the tint against the
*predicted* state so a press that turns a lamp off does not briefly paint the off
icon in the colour the lamp is about to stop showing. A press on "turn on" is left
alone: it cannot predict the colour of a lamp that is still off, and the state
listener corrects the tile a moment later anyway.

#### Why the fill does not wait for the lamp

Even with all of the above, the fill lagged the user's finger by about a second.
None of it was our latency. Measured on real hardware:

| Stage | Cadence |
| --- | --- |
| Slider touch events from the remote | ~20–60 ms |
| `slider_throttle` outbound cap | 250 ms (`DEFAULT_SLIDER_MIN_INTERVAL_MS`) |
| Hue bridge → `EVENT_STATE_CHANGED` | **~1 s** (7 commands came back as 3 events) |
| Our push once the state lands | 0 ms on the leading edge |

**Sensitivity.** A vertical slider is relative: the first touch is the zero point and
the level moves by `travel × factor × range`. The factor is a 1–100 % slider in the
panel; unset, each control uses its default (lights 100 %, volume 50 %). Light groups
are throttled to at least 500 ms, and a volume slider also mutes at 0 and unmutes above.

The bottleneck is the third row, and it is not a polling problem — the bridge is
API v2, so the events arrive over SSE and it is *coalescing* rather than lagging.
Home Assistant's own Hue integration never fills that gap: `async_turn_on` awaits
the bridge PUT and returns, and `brightness` is read live from the resource,
updated only by the event stream. The value we just commanded is nowhere.

So `optimistic.py` keeps it. `slider_exec` already computes the exact target
brightness in order to send it, a quarter-second to a second before the lamp says
so; the tile is drawn from that until the lamp catches up. This is the pattern HA
uses wherever it has no fast authoritative answer — `light.template`,
`light.mqtt` and `demo` all set the attribute they just commanded and write state
immediately. The fill now moves at slider cadence rather than lamp cadence.

**The prediction is published ahead of the throttle, not alongside the command.**
That distinction is the whole point and it was missed at first. Row two of the
table caps `light.turn_on` at one call per 250 ms, because the bridge coalesces
a faster stream away — but nothing about that constraint applies to a local dict
write and a local event. Predicting inside `_Mechanics.write` meant the icon
inherited the command cadence: four updates a second, aliased against a 5/sec
flush, so the tile could be a whole throttle window *plus* a flush window behind
the finger. `_do_slide` now predicts on every touch event and lets the service
call stay thinned, which bounds the lag at the flush window alone. The
prediction is still skipped when the position has not actually moved, so a
device restating a held position cannot keep refreshing the TTL of an overlay
the lamp has already matched.

**The throttle thins by position; a second guard thins by value.** `has_moved`
asks whether the *finger* moved, but `value_at` clamps to the range. Inside a
clamped region — the finger below the bottom or above the top — every distinct
position yields an identical value, passes the movement check, and was written
once per interval for the whole gesture. On a light that is the worst case
there is: Home Assistant routes `brightness: 0` to `async_handle_light_off_service`,
so dragging down on an already-off lamp spent the gesture telling the bridge to
turn off a lamp that was already off. `_write` now skips the call when the
payload would repeat the last one, compared on the *rounded* value because that
is what reaches the service. It is recorded after the await, mirroring
`last_pos`: a failed call must not be remembered as sent, or the retry would be
deduped away.

Three rules keep it honest:

* **Brightness only.** A drag cannot change a lamp's colour, and guessing at
anything else would be inventing state we were never told.
* **`PREDICTION_TTL_SECONDS` (2.0).** A prediction the lamp never confirms —
because it clamped the value, was unreachable, or the command was lost — must
not outlive the moment it was plausible, or the tile lies until the next
gesture. The gesture keeps refreshing it, so this is only ever the tail after
the finger lifts.

#### Why only one icon update is in flight at a time

Everything above decides *what* the tile should show. This decides how it gets
there, and it was the larger share of the lag.

The device acknowledges a `set_page`, but the integration used to start the next
one on a timer regardless of whether the previous had come back. That is
open-loop: it assumes a service rate instead of observing one. Measured over a
dimmer ramp on real hardware, 22.5 % of the time two or more requests were
outstanding, peaking four deep, and the wait showed up exactly where you would
expect — p90 408 ms, p99 993 ms, worst case 1567 ms, against a device that
answers a single request in 51–111 ms. Those were not a slow device; they were
requests queued behind other requests.

So the push is now closed-loop (`config/icon_push.py`): one request in flight
per device, and anything arriving meanwhile is *merged into* the pending set
rather than queued behind it. The device's own acknowledgement becomes the
clock, so the push rate tracks whatever the hardware can absorb — quicker than a
fixed timer when it is idle, and automatically backing off when it is not,
instead of making a bad moment worse. Re-measured after the change, over a
168-step ramp: never more than one request outstanding, and the median
round-trip roughly halved, 111 ms → 60 ms.

Three details carry the design:

* **Coalescing merges per button, it does not replace.** A newer frame usually
carries only `img_tile`, because the state listener omits a tooltip that has not
changed to save the device a second image fetch — while still recording it as
sent. Replacing wholesale would discard a tooltip that could then never be
offered again, so newer keys win and older keys survive.
* **Dropping superseded frames is the point, not a concession.** A ramp's
intermediate values are stale the moment a newer one exists. The *final* value
is never dropped: a page is removed from the pending set immediately before it
is sent, so anything submitted mid-flight is still waiting afterwards.
* **The visible page goes first.** One lamp commonly owns a button on several
pages, and the sends are serialised, so the tile you are actually looking at
would otherwise wait a full round-trip behind a page nobody can see.

What remains is the device. With nothing queued inside the integration, the
occasional 1–2 s acknowledgement has no log activity between send and reply at
all — it is firmware or Wi-Fi, not something this code can schedule around.
That is why the listener paces pushes by the user's update interval setting
and not by a tighter built-in cap.

* **Settle on agreement, not on any update.** The prediction stands down when the
lamp lands within `_SETTLE_TOLERANCE` of it, so a report from *mid-ramp* does not
yank the tile back down. Exact equality would not do: Hue stores brightness as a
percentage and converts both ways, so a commanded 200 comes back as 199 or 201
and the prediction would be held to its full TTL on every drag. The tolerance is
sized against *that* round-trip error (~2 % of full scale) rather than against
the icon's quantise step — the step is a rendering choice and has already moved
twice, while the bridge's rounding has not. A lamp reporting `off` cancels
outright.

* **Zero is the one brightness that is not "on".** The prediction reports `off`
for a commanded brightness of 0 rather than a 0 % fill. Home Assistant coerces
the service value to an int, so anything under 1 reaches the lamp as 0, and
`light.turn_on` with 0 switches it off — measured on hardware. Forcing `on`
regardless used to light a tile for a dark lamp, and dragging *down* on an
already-off lamp had no safety net: the state never changes, so no event ever
arrives for the settle path to retire the prediction on, and the fill floors at
one whole step rather than 0 %. The result was a dimmed bulb with its base lit
for the entire gesture plus the TTL. The same rule pays off in the other
direction, too — a lit lamp dragged to the bottom now reads as off at once
instead of waiting on the bridge.

### The config panel previews the same colour

The panel's button previews are tinted too, so the preview matches the tile the
device is actually drawing — for a button bound to a single entity. A button
targeting an area or a device previews in the page colour, because the panel
resolves a step's entity from the config alone and has no area registry to
expand; the device still tints those correctly. The panel cannot call
`state_color.py`, so
`lizaip-helpers._entityIconColor` is a second implementation of the same
algorithm — including Python's banker's rounding in the quantiser, which
`Math.round` does not share.

Two implementations of one rule is exactly the drift this repo has been bitten by
before, so it is pinned rather than trusted: `tests/parity_cases.json#icon_tint`
holds the vectors, and `tests/test_parity.py` and `tests/js/parity.test.mjs`
assert them against their own side. Change the rule in one language and only that
side goes red, naming the case that moved.

### A group is drawn in its own colour, like HA draws it

A light *group* — a Hue room or zone, or HA's own light-group helper — is treated
as an ordinary light: it is drawn in the `rgb_color` it reports itself, which is
the value HA's tile card uses. So the room's button and the room's dashboard tile
always agree, even when they disagree with a lamp inside the room.

They can disagree. Hue derives a room's colour by majority vote among the lamps
that are *on* (`hue/v2/group.py::_update_values`), so an Office whose only
reachable lamp is green can still report 3312 K warm white, because two lamps the
bridge believes are on — but which HA shows `unavailable` — outvote it. The
dashboard shows warm white there, and so does the remote.

## Diagnostics

Download device diagnostics via **Settings → Devices & Services → lizaIP → (device) → ⋮ → Download diagnostics**.

The diagnostics export includes:

```json
{
  "entry": {
    "entry_id": "...",
    "title": "lizaIP",
    "unique_id": "lizaIP",
    "version": 1,
    "data": { "sw_version": "1.2.3" }
  },
  "device": {
    "connected": true,
    "protocol_version": 1,
    "device_version": "1.2.3",
    "device_mac": "AA:BB:CC:DD:EE:FF"
  },
  "capabilities": { ... }
}
```

## Examples

### Toggle a light on button press

```yaml
automation:
  - alias: "lizaIP Button 1 toggles living room light"
    trigger:
      - platform: state
        entity_id: event.lizaip_button_1
        attribute: event_type
        to: "click"
    action:
      - service: light.toggle
        target:
          entity_id: light.living_room
```

### React to slider position

```yaml
automation:
  - alias: "lizaIP slider sets media volume"
    trigger:
      - platform: state
        entity_id: number.lizaip_slider_volume
    action:
      - service: media_player.volume_set
        target:
          entity_id: media_player.living_room
        data:
          volume_level: "{{ states('number.lizaip_slider_volume') | float / 100 }}"
```

### Send a custom image to a button

```yaml
service: lizaip.send_image
data:
  image_url: "imgserv://mdi:lightbulb?size=tile&fg=FFD700"
  target_device: "<device_id>"
  target_button: "button_3"
```

### Dynamic icon based on entity state

```yaml
# In the Action Library, define an action with state rules:
# - entity: light.living_room
# - state "on"  → icon: imgserv://mdi:lightbulb?size=tile&fg=FFD700
# - state "off" → icon: imgserv://mdi:lightbulb-off?size=tile&fg=inactive
# Assign to a button — the icon updates automatically.
```

### Dark mode rendering

```yaml
# Use mode=dark for white-on-transparent icons (default dark theme)
service: lizaip.send_image
data:
  image_url: "imgserv://mdi:home?size=tile&mode=dark"
  target_device: "<device_id>"
  target_button: "button_1"

# Use mode=light for black-on-transparent icons (light theme)
service: lizaip.send_image
data:
  image_url: "imgserv://mdi:home?size=tile&mode=light"
  target_device: "<device_id>"
  target_button: "button_2"
```

## Known limitations

- **No slider-set command** — Protocol v1 does not support setting a slider value from HA
  to the device. Sliders are device→HA direction only.
- **Single connection per device** — Each device maintains one WebSocket. A new connection
  for the same `device_id` replaces the existing one, so a remote that rebooted is not locked
  out by its own stale socket.
- **No device→HA authentication** — HA's WebSocket endpoint trusts a connecting client based on
  `device_id`, which is the remote's MAC and is broadcast over mDNS. Connections are accepted
  only from loopback, private and link-local addresses, never through Home Assistant Cloud;
  behind a reverse proxy, list it in `trusted_proxies` so HA sees the real client address.
  Anyone on the local network can still pose as a remote: there is no credential check in this
  protocol version (see `Document/PROTOCOL.md` § Transport Security).
- **Certificate pinning only applies when HA terminates its own TLS** — during provisioning HA
  pushes its certificate (`wss_cert`) so the device can pin HA's identity, but only if HA's
  `http` integration has `ssl_certificate` configured directly. If HA sits behind a reverse
  proxy, Nabu Casa Cloud, or a Docker/ingress layer that terminates TLS in front of it, HA has
  no certificate of its own to hand out — the device falls back to a plain, unencrypted `ws://`
  connection in that case rather than failing to connect.
- **Discovery only** — Devices cannot be added manually; they must advertise via mDNS or
  connect to the WebSocket endpoint.
- **No offline buffering** — Commands sent while the device is disconnected will fail
  immediately.
- **Browser icon sets need the panel opened once** — `phu:`, `hue:` and the like exist
  only in the browser, so their shapes reach imgserv through the config panel. A name
  nobody has saved or synced yet renders as 404 until the panel next opens.
- **Bundled logo assets are not uniformly pre-cropped** — Several files under
  `custom_components/lizaip/assets/logos/` still contain transparent padding in the source
  image. Runtime `crop=1` trims the response, but the asset set itself is not yet normalized.
  Backlog item: autocrop all bundled logos in `assets/logos/*` so PNG/SVG variants start from
  equally tight source bounds.
- **Android TV hides its own on-screen keyboard by default** — While the `androidtv_remote`
  integration's *Enable IME* option is on (its default), Home Assistant registers itself with
  the TV as an input method, and the TV replaces its on-screen keyboard with
  *"Use keyboard on mobile device screen"*. A lizaIP remote has only a D-pad, so text fields
  cannot be filled in at all. This is a setting of that integration, not of lizaIP, and lizaIP
  deliberately does not change it — see *Android TV shows "Use keyboard on mobile device
  screen"* under Troubleshooting.
- **Android TV apps cannot be launched by application ID** — `androidtv_remote` sends a bare
  package name to the TV as `market://launch?id=<package>`, which the Play Store resolves. A
  Play Store update (~v52.x, mid-August 2026) stopped honouring those requests, so app buttons
  built from an application ID silently do nothing. Neither Home Assistant nor lizaIP can work
  around it: the remote protocol's launch message carries a URI, never a package name. Use the
  app's deep link instead (e.g. `https://on.orf.at/` for ORF ON) — the shipped Android TV
  template already does. Note that the app picker still offers package names, because it lists
  the apps configured on the Android TV Remote entry itself; putting the deep link in that
  entry's *Application ID* field fixes the picker and every button made from it at once.

## Troubleshooting

### Device not discovered

1. Ensure the device and HA are on the same network/VLAN.
2. Check that mDNS/Bonjour is not blocked by your router.
3. Look for `_lizaip._tcp` in the HA zeroconf logs:
   **Settings → System → Logs** → filter for `lizaip`.

### Device shows as unavailable

The device has disconnected from the WebSocket. Common causes:
- Device powered off or out of range
- Network interruption
- Device firmware crash — power-cycle the device

The device will automatically reconnect and re-provision when it comes back online.

### Actions fail with "not connected"

The target device is currently offline. Wait for it to reconnect or check the device's
power/network status.

### Image returns 404

- **MDI:** Check the icon name at [materialdesignicons.com](https://materialdesignicons.com)
- **Browser-registered sets (`phu:`, `hue:`, …):** Ensure the set's dashboard plugin is installed, then
  open the lizaIP config panel once so it uploads the shapes
- **Logo:** Check spelling against the available list above
- **File:** Ensure the file exists under `/config/www/` (not `/config/`)
- **Media:** A `404` from the upstream `media_player_proxy` (e.g. no artwork available) is forwarded as `502`; check that the media player entity is playing and has a `media_content_id`

### Android TV shows "Use keyboard on mobile device screen"

The TV is hiding its own on-screen keyboard because Home Assistant is announcing itself as a
keyboard. Turn that off:

**Settings → Devices & Services → Android TV Remote → (device) → Configure** → uncheck
**Enable IME** → **Submit**

The TV then behaves as it does with its normal remote and shows its built-in keyboard, which
the lizaIP D-pad can drive.

Two things change with the option off:

- Home Assistant can no longer type into the TV (`remote.send_command` with text, and the
  Assist/text entry in the TV's media player card).
- The media player's `app_id` attribute stops updating, so Home Assistant no longer reports
  which app is in the foreground. Anything built on that attribute — templates, automations,
  conditions — stops working for this device.

### Android TV app button does nothing

The button is launching the app by its application ID (package name), which the Play Store no
longer honours — see *Android TV apps cannot be launched by application ID* under Known
limitations. Point it at the app's deep link instead. The lasting fix is to edit the app in the
Android TV Remote entry, so the app picker offers the working value everywhere:

**Settings → Devices & Services → Android TV Remote → (device) → Configure** → replace the
app's *Application ID* with its deep link (e.g. `https://on.orf.at/`) → **Submit**

Then re-pick the app on the button. Deep links only work for apps that publish one; for the
rest there is currently no way to launch them from Home Assistant.

### Checking diagnostics

Go to **Settings → Devices & Services → lizaIP → (device) → ⋮ → Download diagnostics**
for connection state, protocol version, and capabilities.

## Removal

1. Go to **Settings → Devices & Services → lizaIP**
2. Click the entry → **Delete**
3. Optionally uninstall it from **Settings → Marketplace → lizaIP → ⋮ → Uninstall**
4. Restart Home Assistant
