# Map event addons

Event addons live in `Webserver/Events/<event>_<year>/`.

Folder names use the format `event_year`, for example:

- `Christmas_2026`
- `Halloween_2026`

## addon.properties

Each addon contains `addon.properties`:

```properties
name=Christmas 2026
description=Christmas 2026 map changes
enabled=false
module=ru.sooslick.scpcb.events.christmas2026.Christmas2026EventModule
```

- `enabled=false` keeps the addon disabled by default.
- `enabled=true` enables it automatically for every generated map.
- `module` is an optional fully-qualified Java class implementing
  `ru.sooslick.scpcb.events.EventModule`. Store addon-specific Java sources
  inside that event's folder; the server compiles them with the core.
- Event modules receive `beforeGeneration(Map)`, `afterRoomFill(ScpcbRoom)`,
  and `afterGeneration(Map)` hooks.

## rooms.ini

An addon may add or replace room templates through `rooms.ini`. New or replacement
templates use the same keys as `scpcbFiles/rooms.ini`, including `mesh path`,
`shape`, `commonness`, `zone1` through `zone4`, `set room`, and
`set room priority`.

Disabled addons are never included in vanilla weighted room selection.

`Christmas_2026` is registered as an opt-in event. Its module adds the two
Christmas-only `room4info` item-placement RNG draws. Select it in the map
website's Event addon control to generate the Christmas-mode map; the default
Vanilla selection does not enable its behavior.

## Adding an event

1. Create `Events/<Event>_<year>/addon.properties` with the event name,
   description, enabled state, and fully-qualified module class.
2. Put the module under that folder's `src/` directory and implement
   `EventModule`. Use `afterRoomFill(ScpcbRoom)` for room-specific changes.
3. Restart the server. No central event list or Java build configuration needs
   editing.

Event-specific behavior, templates, and assets belong in the event folder.
The core only provides the shared addon API and invokes enabled modules.
