# Utility scripts for SCP: Containment Breach

### Run the web server

Requirements: JDK 17 or newer. Start the consolidated tool from the project root:

```powershell
.\Scripts\map-tools.bat server
```

The script compiles the map generator and HTTP server, then serves the frontend and API at
`http://localhost:1499/`. Keep the working directory at this project root so the server can
read `scpcbFiles` and `server.properties`. The editable website files live once in
`..\Files\frontend`; `frontend.path` in `server.properties` points to that shared folder.

Change the port or API settings in `server.properties`. The server binds to all network
interfaces; allow inbound traffic on the configured port only if you intend to expose it
outside your computer.

Features:
- (Core) BlitzRandom: random numbers generator from Blitz3D engine
- (Core) SeedGenerator: generate seed and rooms' events
- (Search) SeedFinder: analyze and filter SCP:CB maps by speedrunning routes
- (Webmap) Server: host web seed previewer for yourself
- (Misc) SeedTester: find vanilla game seeds with same seed number and filter them by text pattern (mostly scrapped)
- (Misc) Tester914: simulate omni card rolls with blitz3d random (mostly scrapped)

### Compile and launch

Requirements:
- Maven 3
- Java 17

The `run-server.ps1` launcher compiles Java sources from `..\Files` and uses
`..\Files\scpcbFiles` plus `..\Files\frontend` for assets. This folder is only
a thin runnable wrapper; make project edits in `..\Files`.

### If you change map generator code

Launch tests via `MapJsonVerifier` main method to quick check everything is OK. Tests are located in `scpcbmap-core` module.

### Updated game assets

The room meshes synchronized with the current game source are adapted from SCP: Containment Breach by the SCP-CB-CPP project contributors, at [SCP-CB-CPP/scpcb](https://github.com/SCP-CB-CPP/scpcb/tree/adc0023). The source is licensed under [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/); these adaptations are provided under this project's compatible CC BY-SA 4.0 license.

### Online seed previewer

Launch app with following command:
`mvn exec:java -pl scpcbmap-webmap`

Or build .jar using `mvn compile assembly:single -pl scpcbmap-webmap`, and then simply launch .jar-file

Or launch main method in `ru.sooslick.scpcb.server.ServerMain` from your IDE. Class is located in `scpcbmap-webmap` module.

Server will be available at port 1499 by default (unless other port is specified in `server.properties`).

Index page: http://localhost:1499/index.html

### Seed finder

SeedFinder is bruteforce script that will generate every possible seed and analyze routes using various pathfinders.
Script supports following argline parameters:
- `--start` - seed number to start from (inclusive);
- `--end` - seed number to stop (inclusive);
- `--seed` - single seed to analyze (if present then --start and --end will be ignored);
- `--print-maze` - draw map to console like S-NAV;
- `--print-json` - print json output to console (like /map web endpoint do);
- `--path-finders` - PathFinder java class that will perform map analysis, and threshold route length, separated by colon.
  Example value: `fully.qualified.Classname:123`.
  If you want multiple pathfinders, separate them by comma;
- `--list-path-finders` - script will print all known pathfinder classes and then terminates.

Example command:  
`java -jar scpcbmap-search.jar --print-maze --start=10000 --end=20000 --path-finders=ru.sooslick.scpcb.pathfinder.SSPathFinder:42,ru.sooslick.scpcb.pathfinder.SSIPathFinder:66`  
This command will generate seeds from 10000 to 19999, printing each found seed.

Existing Pathfinder classes and recommended scores for WR-tier seeds:
- `SSPathFinder:30` - Set Seed Inbounds A1/B1 with PD route;
- `SSLegacyPathFinder:45` - Set Seed Inbounds A1/B1 with classic route;
- `SSIPathFinder:50` - Set Seed Intended A1/B1;
- `AnyPercent914PathFinder:30` - Any% route (Out of Bounds)

Other experimental pathfinders also may be available in `ru.sooslick.scpcb.pathfinder` package (or just run the script with `--list-path-finders`)