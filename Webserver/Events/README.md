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
module=
```

- `enabled=false` keeps the addon disabled by default.
- `enabled=true` enables it automatically for every generated map.
- `module` is an optional fully-qualified Java class implementing
  `ru.sooslick.scpcb.events.EventModule`.
- Event modules receive `beforeGeneration(Map)` and `afterGeneration(Map)` hooks.

## rooms.ini

An addon may add or replace room templates through `rooms.ini`. New or replacement
templates use the same keys as `scpcbFiles/rooms.ini`, including `mesh path`,
`shape`, `commonness`, `zone1` through `zone4`, `set room`, and
`set room priority`.

Disabled addons are never included in vanilla weighted room selection.

`Christmas_2026` is registered as an opt-in event. Select it in the map
website's Event addon control to generate the Christmas-mode map; the default
Vanilla selection does not enable its map-generation behavior.
