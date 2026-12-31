# Main goal

Make the map website generate the exact same room layout, room identities, and
rotations as SCP: Containment Breach for every current save and seed. Fix the
underlying generation causes, not individual seeds or room coordinates. Keep
this document updated whenever investigation, implementation, or verification
changes.

## Reference source policy

- Always use the live SCP-CB-CPP source repository as the game reference:
  `https://github.com/SCP-CB-CPP/scpcb.git`
- The canonical checkout is `Reference/scpcb`.
- Do not use or rely on the previously pinned `adc0023`/1.3.12.8 checkout for
  future update checks. The old checkout has been moved outside the repository
  as a backup.
- At the time of this update, the live `dx9` branch resolves to commit
  `bea4b72c94f1efc4e366ceb9d6862fac984c9877` and declares both
  `VersionNumber` and `CompatibleNumber` as `1.3.12.9`.
- Future game or event updates must be evaluated against the live checkout,
  then pinned for parity if a stable release/tag is selected.

## Planned addons and events

- An opt-in addon/event layer may change selected map-generation elements.
- It must be disabled by default so normal vanilla generation remains unchanged.
- The implementation location is `Webserver/Events/<event>_<year>/`.
- Folder names use `event_year`, for example `Christmas_2026`.
- Each addon has `addon.properties` and optional `rooms.ini`.
- `enabled=false` keeps an addon out of generation unless explicitly selected.
- The map API accepts `event=<Event_Year>` and the JSON response reports active
  event IDs through `events`.
- Optional Java event modules implement
  `ru.sooslick.scpcb.events.EventModule` and receive before/after generation hooks.
- `Christmas_2026` is reserved as a disabled placeholder; it contains no room
  templates or Java module until source-confirmed update files are provided.
- Each addon should contain a manifest and optional overrides for room templates,
  room placement, RNG/hooks, assets, events, item data, loading screens, and
  update-specific generation flags.
- Addons must not patch save-specific seeds or coordinates. They must describe
  source-confirmed behavior and expose focused assertions.
- Halloween and Christmas behavior must be separate presets. The live reference
  already contains event-specific data and item assets, including Christmas and
  Halloween sections in `Data/items.ini`.
- `Christmas_2026` is reserved as an update/addon name, but no implementation
  assumptions should be made until its source changes and assets are inspected.

## Workflow boundary

Do not run Git commands or change Git state (including staging, committing,
branching, or changing remotes) unless the user explicitly asks.

## Current status

- The repaired root `Seed_check.bat` delegates to
  `Scripts\map-tools.bat parity`, accepts save names/paths as arguments, and no
  longer clears the entered save name or recursively calls itself. It also
  preserves the parity command's exit code.
- Running it against the newly available `1111.cbsav` (game version
  `1.3.12.9`, prompt `1111`, numeric seed `287`) revealed a save-parser suffix
  of four zero bytes. The parser now accepts only this exact all-zero
  four-byte suffix in addition to the previously supported layouts.
- The `1111` comparison now completes: 105 saved records, 102 saved grid rooms,
  102 generated rooms, and 37 room identity/rotation mismatches. The first
  generation-order mismatch is at `(8,13)` (`room2_3` saved vs `room2`
  generated); all inferred room shapes match. This is a newly checked save and
  is not among the four previously verified current fixtures.
- The canonical live game source reference is `Reference/scpcb`, cloned from
  `https://github.com/SCP-CB-CPP/scpcb.git` on the `dx9` branch at commit
  `bea4b72c94f1efc4e366ceb9d6862fac984c9877`. This checkout reports game
  version `1.3.12.9`. Historical 1.3.12.7.1 and 1.3.12.8 evidence remains in
  this document for save-compatibility investigations, but neither checkout is
  the active source reference.
- `Webserver` is now the canonical project, source, and runtime folder. Java
  modules, frontend assets, `scpcbFiles`, Maven configuration, and server
  settings live there. The former `Files` folder has been removed.
- The original three supplied saves persist compatibility version `1.3.12.7.1`:
  `dark` (numeric seed `566`, 107 grid rooms), `NIL` (numeric seed `492`,
  103 grid rooms), and `0fg0t` (numeric seed `1952`, 101 grid rooms).
- The installed executable contains version `1.3.12.8` as well as compatible
  version `1.3.12.7.1`. The map comparisons therefore target the installed
  1.3.12.8 normal-mode behavior, not the save's compatibility label.
- The latest comparison covered all four current Steam saves:
  `787od3o` (seed `6147`, 112 grid rooms), `dark` (seed `566`, 107 rooms),
  `kw5d` (seed `881`, 109 rooms), and `NIL` (seed `492`, 103 rooms).
  Every save has zero room identity or rotation mismatches, identical room-list
  coordinate and template order, and zero inferred shape mismatches.
- Earlier targeted Java-only tracing compared its pre-overlap output to saves,
  which contain post-overlap rooms; it therefore did not establish whether the
  mismatches originate in initial assignment or overlap resolution. That
  conclusion was incorrect. The source-confirmed forest RNG correction below
  brought all four current saves to exact parity.
- `Scripts\map-tools.bat verify` compiles and runs focused, self-contained
  generator assertions; it does not load map JSON fixtures.
- The standalone legacy map fixtures report 32 and 42 map differences. They are
  separate from current save comparisons and are not run by `verify`.
- `ag25wla9` was not present in the default Steam Saves folder when retested,
  so its parity could not be rechecked with the sequential save decoder. Pass
  its full path to `parity` if the save is available elsewhere.
- The newer 132-byte trailing-layout saves `44` and `1` are now decoded by
  `map-tools.bat convert`; the converter accepts that layout extension instead
  of rejecting the save. `44` compares with zero room identity/rotation
  mismatches. Save `1` is fully decoded, with 95 saved and generated grid
  rooms. Its coordinates, rotations, and inferred shapes all match. The
  decoded save has a known `room012` at `(14,15)`, which matches the generated
  room there. Its separate identity mismatch is at `(14,13)`: template ID
  `100` is outside the vanilla `rooms.ini` IDs `0..99`, while the generator
  has `room2c2` there at the same rotation. The user reports an SCP-012 room
  for this map, but the available vanilla data cannot establish whether ID
  `100` is that room; the matching custom room-list ordering is unavailable.
- Save `4414` (numeric seed `312`) has 109 saved room records and 106 grid
  rooms, matching the generator's 106 grid rooms. Its coordinates and
  rotations match. The only difference is template identity at `(15,7)`:
  save ID `101` is not present in the 100-entry vanilla reference room list,
  while the generator has `room2ctunnel` there at the same rotation. The
  reference data cannot identify a non-vanilla template ID.

## Work completed

### Map generator and tests

The following generator changes are in the canonical `Files` project:

- `scpcbmap-core/src/ru/sooslick/scpcb/map/Map.java`: ported/maintained map
  layout, room assignment, and overlap behavior against the game source.
- `scpcbmap-core/src/ru/sooslick/scpcb/map/ScpcbRoom.java`: room-fill RNG
  behavior and game room-specific generation logic.
- `scpcbmap-core/src/ru/sooslick/scpcb/map/ScpcbDoor.java`: consumes the
  game's unconditional `Rand(8)` draw for each door creation.
- `scpcbmap-core/src/ru/sooslick/scpcb/map/ScpcbRoomTemplate.java`: parses room
  metadata, including short descriptions, and derives overlap bounds from
  opaque RMesh vertices like the game source.
- `scpcbmap-core/test/ru/sooslick/scpcb/MapJsonVerifier.java`: focused RNG
  assertions and existing map-fixture comparison.
- `scpcbFiles/rooms.ini`: current room definitions/descriptions used by the
  generator.

Source-confirmed RNG fixes made during this investigation:

1. `room2poffices2` simulation accounts for the three unconditional item
   rotations in the current game source. An earlier edit incorrectly removed
   two of these draws; save comparisons exposed the mistake, and it has been
   corrected. The fourth item is conditional on the birthday flag.
2. Confirmed the installed game binary contains version `1.3.12.8`; an
   experiment adding 1.3.12.7.1-only Halloween-candy RNG draws sharply
   worsened the original save comparisons and was reverted. Normal-mode
   assertions now protect the 1.3.12.8 behavior in `room2testroom2` and
   `room4info`.
3. Removed a `room2gw_b` decal-rotation draw that is commented out in the
   current game source.
4. Kept the unconditional door random draw because `Rand(8)` is the first
   operand in the game's `CreateDoor` condition and is therefore evaluated for
   every door.
5. Corrected `room2offices3` to cache the `Rand(0,1)` loop limit because Blitz
   evaluates the `For` limit once. Focused RNG-state assertions cover this and
   the verified `room2offices2` item/branch draw sequence. An initial
   `room2offices2` edit omitted the unconditional SNAV item draw; source review
   caught and reverted it before final verification.
6. Matched `Rand`'s single-precision multiplication in `BlitzRandom.bbRand`
   and added a precision-boundary regression assertion. This did not change
   the current save mismatch totals.
7. Matched source `room860` forest generation: roll `0` creates a rock while
   rolls `1`-`7` create trees; per-pixel prop draws run before the row's log
   item rotation; and tile iteration uses the source's exact `tx=0..9`,
   `ty=1..8` bounds. This removed every room identity and rotation mismatch in
   the four current saves.

The canonical `Files` project compiles and passes the focused RNG and
room-extents assertions. The four current saves compare with zero mismatches. The legacy
fixtures report 32 and 42 differences, so the verifier remains nonzero for
those fixtures.

### Website and server

The website's static assets now have one editable source in `Files/frontend`;
`Webserver` serves that shared folder rather than keeping a duplicate. The path
is configured by `frontend.path` in each project's `server.properties`.

- `Files/frontend/ui.js`, `Files/frontend/index.html`, and
  `Files/frontend/cb.css`: room names, coordinates, and short descriptions are
  displayed on hover/in room details.
- `scpcbmap-search/src/ru/sooslick/scpcb/MapExplorer.java`: map API includes
  room descriptions.
- `scpcbmap-webmap/src/ru/sooslick/scpcb/server/ScpWebHandler.java`: serves
  frontend assets with content types and rejects paths outside the frontend.
- `server.properties`, `map-tools.bat`, and `README.MD` in
  `Webserver`: server launch/configuration support.

Both Java server copies compile. The shared frontend path was tested through
the Webserver configuration: all 11 assets, the homepage, and the map API
returned HTTP 200. Maven is unavailable in this environment; JDK 21 is
available.

### Repeatable Windows commands

- `Scripts\map-tools.bat` is the canonical Windows command launcher. Run
  `Scripts\map-tools.bat help` for the command list.
- Root `Seed_check.bat [save-name or path] [--output]` is a compatibility
  wrapper for the parity command.
- `Scripts\map-tools.bat server` compiles and starts the map website/API.
- `Scripts\map-tools.bat check` verifies that the homepage and map API respond.
- `Scripts\map-tools.bat verify` compiles the canonical generator tests and runs
  focused assertions without loading map fixtures.
- `Scripts\map-tools.bat parity [--output] [save-name or path ...]` health-checks the
  server, recompiles the canonical generator, and compares selected saves or
  every Steam save when no names are supplied. Bare save names resolve from the
  default Steam Saves folder; `.cbsav` is added when omitted. `--verbose` (or
  `-v`) and `--output` print every room coordinate with the saved and generated
  room name and rotation.
- `Scripts\map-tools.bat convert [save-name or path or folder ...] [-o output-folder]`
  converts selected saves or all Steam saves into readable UTF-8 reports.
  Bare names resolve from the default Steam Saves folder and automatically get
  the `.cbsav` extension. Reports go to `.\Save_Converted` by default, or to
  the folder specified with `-o`.

## Investigation findings

- The source and installed game's `Data/rooms.ini` matched. The current
  generator configuration matches the vanilla placement values checked so far.
- The `0fg0t` save confirms the prompt and version, and its room records were
  parsed from the game's save format using room-template IDs from the source
  `rooms.ini`.
- All three supplied saves parsed to the source-defined room-record terminator;
  their embedded prompts and room counts were recovered as `dark`/110,
  `NIL`/106, and `0fg0t`/104. Each includes the three special rooms omitted
  from grid-room comparisons.
- The saved zone transitions are `[13, 7]` in all three fixtures, with custom
  forest and MT flags unset. This rules out saved zone-boundary differences as
  the cause of the earlier NIL topology discrepancy.
- The save contains 101 grid rooms and three special/off-grid rooms; comparison
  excludes those special rooms.
- Before the final forest correction, the comparator reported remaining
  mismatches in the game's room-creation order (descending Y, then ascending
  X). All four current saves now have zero differences.
- A field-by-field comparison found that generation-relevant room-template
  placement fields (`shape`, `zone1`-`zone3`, `commonness`, `set room`, and
  priority) in source `Data/rooms.ini` and project `scpcbFiles/rooms.ini` match.
  The source has three additional sections: `room ambience` (an
  ambient-only/non-map template) and the two Halloween rooms, both
  zero-commonness special rooms.
- Source comparison against tag `v1.3.12.7.1` found no changes to map layout,
  room counting, forced-room placement, room-range initialization, or
  room-template assignment. The changed `MapSystem.bb` lines concern RMesh
  loading and non-random room details; `Data/rooms.ini` and `Data/map.ini` are
  identical between the tag and the current checkout. The `1.3.12.8` checkout
  therefore does not explain the current map-layout mismatch.
- The exact `v1.3.12.7.1` tag contains unconditional `scp330` creation in
  `room2testroom2` and `room4info`; these calls became Halloween-conditional
  in 1.3.12.8. Each `scp330` consumes both an item-rotation draw and a candy
  state draw. The save version string alone was ambiguous because saves persist
  `CompatibleNumber`; the installed executable embeds `1.3.12.8`, which is the
  behavior currently modeled.
- After correcting the forced-ROOM1 zone bounds, the 1.3.12.7.1 candy-item
  draws were tested again against the original three saves. They produced 52/107,
  54/103, and 39/101 mismatches, versus 3/107, 3/103, and 1/101 with the
  installed 1.3.12.8 normal-mode behavior before the final forest correction,
  so the experiment was reverted.
- Before the final forest correction, a source-based reconstruction of fixed
  `ROOM2` slots using saved grid counts and current `rooms.ini` predicted the
  same pre-overlap assignments as Java (`room2closets`, `room2testroom2`,
  `room2storage`), while saved room records contained post-overlap rooms. The
  subsequent source-aligned forest correction resolved the current-save
  differences without seed- or coordinate-specific behavior.
- The attempted 1.3.12.7.1 candy-item model was reverted after the installed
  executable was confirmed to be 1.3.12.8. Its extra RNG draws worsened the
  three-save results substantially.
- Inferred room shapes from saved room adjacency and generated grid coordinates
  matched at every cell for the original three saves. The prior NIL topology
  discrepancy was caused by Java scanning the forced-ROOM1 candidates only
  through `y=11` in zone 1 and `y=5` in zone 2; the source scans through
  `transition[i-1]-1` (respectively `y=12` and `y=6`). Java now uses the
  zone maximum directly. This source-derived fix reduced NIL from 41 to 3
  mismatches at that stage and removed all coordinate-order and shape
  differences.
- The previous low mismatch totals (`dark` 10, `NIL` 44, and `0fg0t` 11) were
  produced with invalid zero-width room bounds and represent the maps before
  Java overlap resolution. With source-derived bounds, the resolver increased
  the totals to 41/51/38 at that stage. Disabling overlap resolution
  temporarily reproduced the earlier 10/44/11 counts.
- Comparing overlap-relevant RMesh assets with the installed game showed them
  byte-identical. The Java parser had skipped the drawn-mesh vertices and
  added trigger-box vertices instead, leaving most room bounds at zero. The
  game calculates template bounds from `GetMeshExtents(GetChild(r\obj,2))`;
  the room hierarchy puts the opaque mesh in that child slot. The parser now
  aggregates opaque drawn-mesh vertices, excludes alpha submeshes, initializes
  minima/maxima with infinities, and uses independent comparisons just like
  the source's `GetMeshExtents`. It does not derive bounds from trigger-box or
  invisible collision-mesh vertices.
- Audited all 113 project RMesh assets: their headers use the supported
  `RoomMesh` formats, and all 39 alpha-texture references exist in the
  installed game, validating the parser's opaque/alpha classification.
- Traced room-fill RNG through the called helpers: `CreateDoor` contributes its
  single `Rand(8)` draw, while `CreateDecal`, `CreateEmitter`, and
  `CreateSecurityCam` add no RNG draws. `CreateItem`'s rotation draw is modeled
  by the Java room-fill helper. The apparent `room1archive` discrepancy was
  not a bug: Blitz `Exit` leaves the innermost loop, matching Java's `break`;
  a temporary alternative changed legacy fixture mismatches from 44/55 to
  48/61 and was reverted.
- Sampled cached `roomdb.dat` bounds for `room2closets`, `room2testroom2`, and
  `room2storage` agree with their parsed mesh bounds. The Java-only cache
  override has now been removed because the game source computes bounds from
  meshes directly and does not load `roomdb.dat`. The cache implementation is
  deleted; the data file remains unused for reference. Focused assertions
  ensure these templates load finite, non-empty mesh bounds in both project
  copies.
- The game declares overlap-area values and accumulators as Blitz `#` floats;
  Java used `double` throughout. The resolver now rounds extents and overlap
  areas through floats to follow the source arithmetic. A further mismatch was
  found in `ScpcbRoom.calcExtents`: Java shrank the local bounds before
  translating and normalizing them, while `CalculateRoomExtents` translates
  both transformed corners, normalizes min/max, then applies the 0.05 wall
  shrink. The order matters for inverted extents at 90/270 degrees; Java could
  expand those bounds by 0.1 instead of shrinking them. The mirrored fix and a
  focused regression check lowered save mismatches from 41/51/38 to 4/41/3
  at that stage.
  Candidate/outer iteration-order experiments remain reverted.
- A source comparison of `GenForestGrid` found Java was rolling an extra
  `chance(0)` for each branch candidate, skipping the source's boundary checks,
  and aborting all later branch attempts when a candidate was blocked. The
  implementation now follows the game's bounds checks and only skips that
  candidate; the extra RNG draw is removed. Original-save mismatches fell from
  4/41/3 to 3/41/1 at that stage.
- The final save mismatches came from Java's `room860` forest simulation. In
  `PlaceForestProps`, source `Rand(0,treeProp)` selects a rock only for roll
  zero, with tree draws for rolls one through seven. Java had those draw paths
  reversed. It also consumed each log item's rotation before that tile's
  prop draws, whereas source calls `PlaceForestProps` first, and its tile loop
  omitted `tx=0` while including `ty=9`. Matching these source details brought
  `787od3o`, `dark`, `kw5d`, and `NIL` to zero identity/rotation mismatches.
- Do not hard-code seed behavior or individual map coordinates. The current
  save results were verified by the all-save comparator after the
  source-aligned forest correction.
- Save `1`'s ID `100` is preserved by the sequential save decoder rather than
  dropped by the older room-record walker. A known `room012` at `(14,15)`
  matches the generated map. The remaining mismatch is the separate ID `100`
  record at `(14,13)` versus generated `room2c2`; the user reports an SCP-012
  room for this map, but the available data does not prove that ID `100` names
  that room. Do not hard-code an identity or seed-specific result without the
  matching custom room list.

## Verification plan for the current saves

1. Read each map file for its prompt/numeric seed, version, room dimensions,
   room IDs, coordinates, and rotations. Preserve an unmodified copy of each
   input as the comparison source.
2. Generate each map from the same seed through the local API and through the
   actual generator implementation. Compare every grid coordinate, room name,
   and normalized rotation; report exact per-map counts and first divergence.
3. Compare the generator's maze shape, forced-room placement, template ordering,
   weighted selection, RNG state progression, room-fill draws, and door draws
   against the matching 1.3.12.7 game source and each map's version/config.
4. Fix only source- or fixture-verified root causes. Mirror each generator
   change and its focused tests from `Files` to `Webserver`.
5. After every change, rerun the four current save comparisons and focused
   assertions. Current save results are zero coordinate, room-name, and
   rotation mismatches.
6. Smoke-test the website/API and compile the runnable `Webserver` build after
   generator changes. Update this document with files changed, evidence,
   measured results, and remaining work.

## Files and resources to use

- `Reference/scpcb/MapSystem.bb`: authoritative map layout, room assignment,
  room fill, and door-generation logic.
- `Reference/scpcb/Main.bb`: seed conversion and door creation behavior.
- `Reference/scpcb/Save.bb`: saved map and room-record serialization.
- `Reference/scpcb/Data/rooms.ini` and `Reference/scpcb/Data/map.ini`: source
  room order and generation configuration.
- `Files/` and `Webserver/`: the project source and runnable website copy.
- The current Steam `.cbsav` files: authoritative fixtures for the four
  verified save comparisons.
