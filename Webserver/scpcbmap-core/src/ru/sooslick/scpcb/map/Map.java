package ru.sooslick.scpcb.map;

import ru.sooslick.scpcb.BlitzRandom;
import ru.sooslick.scpcb.events.EventModule;
import ru.sooslick.scpcb.events.EventRegistry;
import ru.sooslick.scpcb.events.MapOptions;

import java.util.LinkedHashSet;
import java.util.Set;

public class Map {

    public static final int ROOM1 = 1;
    public static final int ROOM2 = 2;
    public static final int ROOM2C = 3;
    public static final int ROOM3 = 4;
    public static final int ROOM4 = 5;

    public static final int MAP_WIDTH = 18;
    public static final int MAP_HEIGHT = 18;
    public static final int MT_SIZE = 19;
    public static final int ZONE_AMOUNT = 3;

    // rng things
    private final BlitzRandom rng = new BlitzRandom();
    private final ScpcbDoor.DoorFactory doors = new ScpcbDoor.DoorFactory(rng);

    // maze
    private final int[][] mapTemp = new int[Map.MAP_WIDTH + 1][Map.MAP_HEIGHT + 1];

    // room count
    private final int[] room1Amount = new int[3];
    private final int[] room2Amount = new int[3];
    private final int[] room2cAmount = new int[3];
    private final int[] room3Amount = new int[3];
    private final int[] room4Amount = new int[3];

    // set of generated rooms
    public Set<ScpcbRoom> savedRooms;
    public Set<ScpcbEvent> savedEventsNormal;
    public Set<ScpcbEvent> savedEventsKeter;

    // maze fill queue
    private String[][] mapRoom;
    private int[][] minPositions;
    private int[][] maxPositions;

    public int state106;
    public int playerAngle;
    public String loadingScreen;

    public int seed;
    private final MapOptions options;
    private final java.util.List<EventModule> eventModules;

    public Map(int seed) {
        this(seed, new MapOptions());
    }

    public Map(int seed, MapOptions options) {
        this.seed = seed;
        this.options = options == null ? new MapOptions() : options;
        this.eventModules = EventRegistry.getActiveModules(this.options);
        createMap(seed);
    }

    private void createMap(int seed) {
        rng.bbSeedRnd(seed);
        eventModules.forEach(module -> module.beforeGeneration(this));
        generateMaze();
        countRooms();
        forceRooms();
        initializeRoomRanges();
        setRooms();
        createRooms();
        preventRoomOverlaps();
        createDoors();

        state106 = rng.bbRand(12, 17);
        createDecals();
        playerAngle = rng.bbRand(160, 200);

        int savedState = rng.getRndState();
        Events events = new Events(savedRooms, false, rng);
        savedEventsNormal = events.createEvents();

        rng.bbSeedRnd(savedState);
        events = new Events(savedRooms, true, rng);
        savedEventsKeter = events.createEvents();

        savedEventsNormal.forEach(e -> e.room.linkedEventNormal = e);
        savedEventsKeter.forEach(e -> e.room.linkedEventKeter = e);

        createTunnels();
        defineLoadingScreen();

        findPDExitTunnel();
        reportOverlaps();
        eventModules.forEach(module -> module.afterGeneration(this));
    }

    public MapOptions getOptions() {
        return options;
    }

    private int getZone(int y) {
        return (int) Math.min(Map.ZONE_AMOUNT - 1, Math.floor((double) (Map.MAP_HEIGHT - y) / Map.MAP_HEIGHT * Map.ZONE_AMOUNT));
    }

    ///////////////////////////////////////////

    private int getHorizontalConnections(int[][] map, int x, int y) {
        return Math.min(1, mapTempSafe(x + 1, y)) + Math.min(1, mapTempSafe(x - 1, y));
    }

    private int getVerticalConnections(int[][] map, int x, int y) {
        return Math.min(1, mapTempSafe(x, y + 1)) + Math.min(1, mapTempSafe(x, y - 1));
    }

    private int getConnections(int[][] map, int x, int y) {
        return getVerticalConnections(map, x, y) + getHorizontalConnections(map, x, y);
    }

    ///////////////////////////////////////////

    private void setRoom(String roomName, int roomType, int pos, int minPos, int maxPos) {
        if (maxPos <= minPos)
            return;

        if (pos >= (minPos + maxPos) / 2.0) {
            if (!setRoomUpper(roomName, roomType, pos, maxPos))
                setRoomLower(roomName, roomType, pos - 1, minPos);
        } else {
            if (!setRoomLower(roomName, roomType, pos, minPos))
                setRoomUpper(roomName, roomType, pos + 1, maxPos);
        }
    }

    private boolean setRoomUpper(String roomName, int roomType, int pos, int maxPos) {
        if (pos >= maxPos)
            return false;
        while (mapRoom[roomType][pos] != null) {
            pos++;
            if (pos >= maxPos)
                return false;
        }
        mapRoom[roomType][pos] = roomName;
        return true;
    }

    private boolean setRoomLower(String roomName, int roomType, int pos, int minPos) {
        if (pos < minPos)
            return false;
        while (mapRoom[roomType][pos] != null) {
            pos--;
            if (pos < minPos)
                return false;
        }
        mapRoom[roomType][pos] = roomName;
        return true;
    }

    private ScpcbRoom createRoom(int zone, int roomShape, int x, int z, String name) {
        ScpcbRoom r = new ScpcbRoom(rng, doors);
        r.shape = roomShape;

        r.zone = zone;

        r.x = x;
        r.z = z;

        if (name != null && name.length() > 0) {
            name = name.toLowerCase();
            ScpcbRoomTemplate rt = ScpcbRoomTemplate.findByName(name, options.getEnabledEvents());
            if (rt != null) {
                r.roomTemplate = rt;
                fillRoom(r);
            }
            // add light cones - seems no random here
            r.calcExtents();
//            System.out.println("Room " + r.roomTemplate.name + " at " + x + ", " + z);
            return r;
        }

        int temp = 0;
        for (ScpcbRoomTemplate rt : ScpcbRoomTemplate.getTemplates(options.getEnabledEvents())) {

            for (int i = 0; i <= 4; i++) {
                if (rt.zone[i] == zone) {
                    if (rt.shape == roomShape) {
                        temp += rt.commonness;
                        break;
                    }
                }
            }
        }

        int randomRoom = rng.bbRand(1, temp);
        temp = 0;
        for (ScpcbRoomTemplate rt : ScpcbRoomTemplate.getTemplates(options.getEnabledEvents())) {
            for (int i = 0; i <= 4; i++) {
                if (rt.zone[i] == zone && rt.shape == roomShape) {
                    temp += rt.commonness;
                    if (randomRoom > temp - rt.commonness && randomRoom <= temp) {
                        r.roomTemplate = rt;
                        fillRoom(r);
                        // add light cones - seems no random here
                        r.calcExtents();
//                        System.out.println("Room " + r.roomTemplate.name + " at " + x + ", " + z);
                        return r;
                    }
                }
            }
        }

        // unreachable return in normal scenario
        return r;
    }

    private void fillRoom(ScpcbRoom room) {
        room.fill();
        eventModules.forEach(module -> module.afterRoomFill(room));
    }

    private void preventRoomOverlaps() {
        savedRooms.forEach(this::preventRoomOverlap);

        float totalOverlaps = 0;
        for (ScpcbRoom room : savedRooms)
            totalOverlaps += calcAllRoomOverlaps(room);
        if (totalOverlaps > 16)
            savedRooms.forEach(this::preventRoomOverlap);
    }

    private void preventRoomOverlap(ScpcbRoom room) {
        if (shouldSkipOverlapCandidate(room))
            return;

        float overlapBefore = calcAllRoomOverlaps(room);
        if (overlapBefore == 0)
            return;

        if (room.roomTemplate.shape == Map.ROOM2) {
            room.angle += 180;
            room.calcExtents();
            float overlapAfter = calcAllRoomOverlaps(room);
            if (overlapAfter == 0)
                return;
            if (overlapBefore > overlapAfter)
                overlapBefore = overlapAfter;
            else {
                room.angle -= 180;
                room.calcExtents();
            }
        }

        for (ScpcbRoom other : savedRooms) {
            if (other == room || room.roomTemplate.shape != other.roomTemplate.shape ||
                    room.zone != other.zone || shouldSkipOverlapCandidate(other))
                continue;

            float otherOverlapBefore = calcAllRoomOverlaps(other);
            float candidateOverlapBefore = calcOverlapArea(room, other);

            double oldX = room.x;
            double oldZ = room.z;
            int oldAngle = room.angle;
            double otherOldX = other.x;
            double otherOldZ = other.z;
            int otherOldAngle = other.angle;

            room.x = otherOldX;
            room.z = otherOldZ;
            room.angle = otherOldAngle;
            room.calcExtents();

            other.x = oldX;
            other.z = oldZ;
            other.angle = oldAngle;
            other.calcExtents();

            float candidateOverlapAfter = calcOverlapArea(room, other);
            float overlapAfter = 0;
            float otherOverlapAfter = 0;
            for (ScpcbRoom candidate : savedRooms) {
                if (!candidate.roomTemplate.disableOverlapCheck) {
                    if (candidate != room)
                        overlapAfter += calcOverlapArea(room, candidate);
                    if (candidate != other)
                        otherOverlapAfter += calcOverlapArea(other, candidate);
                }
            }

            if (overlapAfter == 0 && otherOverlapAfter == 0)
                return;

            if (overlapAfter + otherOverlapAfter - candidateOverlapAfter <
                    overlapBefore + otherOverlapBefore - candidateOverlapBefore) {
                overlapBefore = overlapAfter;
            } else {
                room.x = oldX;
                room.z = oldZ;
                room.angle = oldAngle;
                room.calcExtents();

                other.x = otherOldX;
                other.z = otherOldZ;
                other.angle = otherOldAngle;
                other.calcExtents();
            }
        }
    }

    private boolean shouldSkipOverlapCandidate(ScpcbRoom room) {
        String name = room.roomTemplate.name;
        return room.roomTemplate.disableOverlapCheck || name.equals("checkpoint1") ||
                name.equals("checkpoint2") || name.equals("start");
    }

    private float calcAllRoomOverlaps(ScpcbRoom room) {
        float overlapArea = 0;
        for (ScpcbRoom other : savedRooms) {
            if (!other.roomTemplate.disableOverlapCheck && other != room)
                overlapArea += calcOverlapArea(room, other);
        }
        return overlapArea;
    }

    private boolean checkRoomOverlap(ScpcbRoom r1, ScpcbRoom r2) {
        return calcOverlapArea(r1, r2) > 0;
    }

    private float calcOverlapArea(ScpcbRoom r1, ScpcbRoom r2) {
        float r1MinX = (float) r1.minX;
        float r1MaxX = (float) r1.maxX;
        float r1MinY = (float) r1.minY;
        float r1MaxY = (float) r1.maxY;
        float r1MinZ = (float) r1.minZ;
        float r1MaxZ = (float) r1.maxZ;
        float r2MinX = (float) r2.minX;
        float r2MaxX = (float) r2.maxX;
        float r2MinY = (float) r2.minY;
        float r2MaxY = (float) r2.maxY;
        float r2MinZ = (float) r2.minZ;
        float r2MaxZ = (float) r2.maxZ;

        if (r1MaxX <= r2MinX || r1MaxY <= r2MinY || r1MaxZ <= r2MinZ ||
                r1MinX >= r2MaxX || r1MinY >= r2MaxY || r1MinZ >= r2MaxZ)
            return 0;
        float width = Math.min(r1MaxX, r2MaxX) - Math.max(r1MinX, r2MinX);
        float depth = Math.min(r1MaxZ, r2MaxZ) - Math.max(r1MinZ, r2MinZ);
        return width * depth;
    }

    private ScpcbRoom findRoom(int x, int z) {
        return savedRooms.stream()
                .filter(r -> (int) r.x / 8 == x)
                .filter(r -> (int) r.z / 8 == z)
                .findFirst()
                .orElse(null);
    }

    private void generateMaze() {

        int x = Map.MAP_WIDTH / 2;
        int y = Map.MAP_HEIGHT - 2;

        // define start room
        mapTemp[x][Map.MAP_HEIGHT - 1] = 1;

        int width, height;
        int temp = 0;
        do {
            // generate horizontal line
            width = rng.bbRand(10, 15);

            if (x > Map.MAP_WIDTH * 0.6)
                width = -width;
            else if (x > Map.MAP_WIDTH * 0.4)
                x = x - width / 2;

            // make sure the hallway doesn't go outside the array
            if (x + width > Map.MAP_WIDTH - 3)
                width = Map.MAP_WIDTH - 3 - x;
            else if (x + width < 2)
                width = -x + 2;

            x = Math.min(x, x + width);
            width = Math.abs(width);
            for (int i = x; i <= x + width; i++)
                mapTemp[i][y] = 1;

            // generate vertical connections
            height = rng.bbRand(3, 4);
            if (y - height < 1)
                height = y - 1;

            int yHallways = rng.bbRand(4, 5);

            if (getZone(y - height) != getZone(y - height + 1))
                height--;

            for (int i = 1; i <= yHallways; i++) {

                int x2 = Math.max(2, Math.min(Map.MAP_WIDTH - 2, rng.bbRand(x, x + width - 1)));
                while (mapTemp[x2 - 1][y - 1] != 0 || mapTemp[x2][y - 1] != 0 || mapTemp[x2 + 1][y - 1] != 0)
                    x2++;

                if (x2 < x + width) {
                    int tempHeight;
                    if (i == 1) {
                        // make sure that we generate at least one connection to next horizontal line
                        tempHeight = height;
                        if (rng.bbRand(1, 2) == 1)
                            x2 = x;
                        else
                            x2 = x + width;
                    } else
                        tempHeight = rng.bbRand(1, height);

                    for (int y2 = y - tempHeight; y2 <= y; y2++) {
                        if (getZone(y2) != getZone(y2 + 1))
                            mapTemp[x2][y2] = 255;    //a room leading from zone to another
                        else
                            mapTemp[x2][y2] = 1;
                    }

                    if (tempHeight == height)
                        temp = x2;
                }
            }

            x = temp;
            y = y - height;
        } while (y >= 2);
    }

    private void countRooms() {
        int zone;
        // count the amount of rooms
        for (int y = 1; y < Map.MAP_HEIGHT; y++) {
            zone = getZone(y);

            for (int x = 1; x <= Map.MAP_WIDTH - 1; x++) {
                if (mapTemp[x][y] > 0) {
                    if (mapTemp[x][y] < 255)
                        mapTemp[x][y] = getConnections(mapTemp, x, y);
                    switch (mapTemp[x][y]) {
                        case 1:
                            room1Amount[zone]++;
                            break;
                        case 2:
                            int connections = getHorizontalConnections(mapTemp, x, y);
                            if (connections == 1)
                                room2cAmount[zone]++;
                            else
                                room2Amount[zone]++;
                            break;
                        case 3:
                            room3Amount[zone]++;
                            break;
                        case 4:
                            room4Amount[zone]++;
                            break;
                    }
                }
            }
        }
    }

    private void forceRoom1s() {
        for (int zone = 0; zone < ZONE_AMOUNT; zone++) {
            int roomsLeft = 5 - room1Amount[zone];
            int yMin = getZoneMinY(zone);
            int yMax = getZoneMaxY(zone);
            for (int y = yMin; roomsLeft > 0 && y <= yMax; y++) {
                for (int x = 1; roomsLeft > 0 && x <= Map.MAP_WIDTH - 2; x++) {
                    if (mapTemp[x][y] != 0 || getConnections(mapTemp, x, y) != 1)
                        continue;

                    int x2 = x;
                    int y2 = y;
                    if (mapTemp[x + 1][y] != 0)
                        x2++;
                    else if (mapTemp[x - 1][y] != 0)
                        x2--;
                    else if (mapTemp[x][y + 1] != 0)
                        y2++;
                    else if (mapTemp[x][y - 1] != 0)
                        y2--;

                    int neighbor = mapTemp[x2][y2];
                    if (neighbor <= 1 || neighbor >= 4 || !(y < yMax || y2 < y || zone == 0))
                        continue;

                    boolean placed = false;
                    if (neighbor == 2 &&
                            (getHorizontalConnections(mapTemp, x2, y2) == 2 || getVerticalConnections(mapTemp, x2, y2) == 2)) {
                        room2Amount[zone]--;
                        room3Amount[zone]++;
                        placed = true;
                    } else if (neighbor == 3) {
                        room3Amount[zone]--;
                        room4Amount[zone]++;
                        placed = true;
                    }

                    if (placed) {
                        mapTemp[x2][y2]++;
                        mapTemp[x][y] = 1;
                        room1Amount[zone]++;
                        roomsLeft--;
                    }
                }
            }
        }
    }

    private void forceRooms() {
        forceRoom1s();
        for (int zone = 0; zone < ZONE_AMOUNT; zone++) {
            forceRoom4(zone);
            forceRoom2c(zone);
        }
    }

    private int getZoneMinY(int zone) {
        if (zone == 2)
            return 1;
        if (zone == 1)
            return (int) Math.floor(Map.MAP_HEIGHT / 3.0) + 1;
        return (int) Math.floor(Map.MAP_HEIGHT * (2.0 / 3.0)) + 1;
    }

    private int getZoneMaxY(int zone) {
        if (zone == 2)
            return (int) Math.floor(Map.MAP_HEIGHT / 3.0);
        if (zone == 1)
            return (int) Math.floor(Map.MAP_HEIGHT * (2.0 / 3.0));
        return Map.MAP_HEIGHT - 2;
    }

    private void forceRoom4(int zone) {
        int remaining = 1 - room4Amount[zone];
        if (remaining <= 0)
            return;

        remaining = 0;
        int yMin = getZoneMinY(zone);
        int yMax = zone == 0 ? getZoneMaxY(zone) : getZoneMaxY(zone) - 1;
        int xMin = 1;
        int xMax = Map.MAP_WIDTH - 2;
        for (int y = yMin; y <= yMax; y++) {
            for (int x = xMin; x <= xMax; x++) {
                if (mapTemp[x][y] == 3) {
                    boolean placed = false;
                    if (x != xMax && sum(mapTemp[x + 1][y], mapTemp[x + 1][y + 1],
                            mapTemp[x + 1][y - 1], mapTemp[x + 2][y]) == 0) {
                        mapTemp[x + 1][y] = 1;
                        placed = true;
                    } else if (x != xMin && sum(mapTemp[x - 1][y], mapTemp[x - 1][y + 1],
                            mapTemp[x - 1][y - 1], mapTemp[x - 2][y]) == 0) {
                        mapTemp[x - 1][y] = 1;
                        placed = true;
                    } else if ((zone != 0 || y != yMax) &&
                            sum(mapTemp[x][y + 1], mapTemp[x + 1][y + 1],
                                    mapTemp[x - 1][y + 1], mapTemp[x][y + 2]) == 0) {
                        mapTemp[x][y + 1] = 1;
                        placed = true;
                    } else if ((zone == 2 || y != yMin) &&
                            sum(mapTemp[x][y - 1], mapTemp[x + 1][y - 1],
                                    mapTemp[x - 1][y - 1], mapTempSafe(x, y - 2)) == 0) {
                        mapTemp[x][y - 1] = 1;
                        placed = true;
                    }

                    if (placed) {
                        mapTemp[x][y] = 4;
                        room4Amount[zone]++;
                        room3Amount[zone]--;
                        room1Amount[zone]++;
                        remaining--;
                    }
                }
                if (remaining == 0)
                    break;
            }
            if (remaining == 0)
                break;
        }
    }

    private void forceRoom2c(int zone) {
        int remaining = 1 - room2cAmount[zone];
        if (remaining <= 0)
            return;

        int yMin = getZoneMinY(zone);
        int yMax = zone == 0 ? getZoneMaxY(zone) : getZoneMaxY(zone) - 1;
        int xMin = 1;
        int xMax = Map.MAP_WIDTH - 2;
        for (int y = yMax; y >= yMin; y--) {
            for (int x = xMin; x <= xMax; x++) {
                if (mapTemp[x][y] != 1)
                    continue;

                boolean placed = false;
                if (mapTemp[x - 1][y] > 0) {
                    if (x < xMax && sum(mapTemp[x + 1][y - 1], mapTemp[x + 1][y + 1],
                            mapTemp[x + 2][y]) == 0) {
                        if (sum(mapTempSafe(x + 1, y - 2), mapTemp[x + 2][y - 1]) == 0 &&
                                (y > yMin || zone == 2)) {
                            mapTemp[x][y] = 2;
                            mapTemp[x + 1][y] = 2;
                            mapTemp[x + 1][y - 1] = 1;
                            placed = true;
                        } else if (sum(mapTemp[x + 1][y + 2], mapTemp[x + 2][y + 1]) == 0 &&
                                (y < yMax || zone > 0)) {
                            mapTemp[x][y] = 2;
                            mapTemp[x + 1][y] = 2;
                            mapTemp[x + 1][y + 1] = 1;
                            placed = true;
                        }
                    }
                } else if (mapTemp[x + 1][y] > 0) {
                    if ((x - 2 < 0 || mapTemp[x - 2][y] == 0) &&
                            sum(mapTemp[x - 1][y - 1], mapTemp[x - 1][y + 1]) == 0 && x > xMin) {
                        if ((x - 2 < 0 || mapTemp[x - 2][y - 1] == 0) &&
                                mapTempSafe(x - 1, y - 2) == 0 && (y > yMin || zone == 2)) {
                            mapTemp[x][y] = 2;
                            mapTemp[x - 1][y] = 2;
                            mapTemp[x - 1][y - 1] = 1;
                            placed = true;
                        } else if ((x - 2 < 0 || mapTemp[x - 2][y + 1] == 0) &&
                                mapTemp[x - 1][y + 2] == 0 && (y < yMax || zone > 0)) {
                            mapTemp[x][y] = 2;
                            mapTemp[x - 1][y] = 2;
                            mapTemp[x - 1][y + 1] = 1;
                            placed = true;
                        }
                    }
                } else if (mapTemp[x][y - 1] > 0) {
                    if (sum(mapTemp[x - 1][y + 1], mapTemp[x + 1][y + 1],
                            mapTemp[x][y + 2]) == 0 && (y < yMax || zone > 0)) {
                        if ((x - 2 < 0 || mapTemp[x - 2][y + 1] == 0) &&
                                mapTemp[x - 1][y + 2] == 0 && x > xMin) {
                            mapTemp[x][y] = 2;
                            mapTemp[x][y + 1] = 2;
                            mapTemp[x - 1][y + 1] = 1;
                            placed = true;
                        } else if (sum(mapTemp[x + 2][y + 1], mapTemp[x + 1][y + 2]) == 0 &&
                                x < xMax) {
                            mapTemp[x][y] = 2;
                            mapTemp[x][y + 1] = 2;
                            mapTemp[x + 1][y + 1] = 1;
                            placed = true;
                        }
                    }
                } else if (mapTemp[x][y + 1] > 0) {
                    if (sum(mapTemp[x - 1][y - 1], mapTemp[x + 1][y - 1],
                            mapTempSafe(x, y - 2)) == 0 && (y > yMin || zone == 2)) {
                        if ((x - 2 < 0 || mapTemp[x - 2][y - 1] == 0) &&
                                mapTempSafe(x - 1, y - 2) == 0 && x > xMin) {
                            mapTemp[x][y] = 2;
                            mapTemp[x][y - 1] = 2;
                            mapTemp[x - 1][y - 1] = 1;
                            placed = true;
                        } else if (sum(mapTemp[x + 2][y - 1], mapTempSafe(x + 1, y - 2)) == 0 &&
                                x < xMax) {
                            mapTemp[x][y] = 2;
                            mapTemp[x][y - 1] = 2;
                            mapTemp[x + 1][y - 1] = 1;
                            placed = true;
                        }
                    }
                }

                if (placed) {
                    room2cAmount[zone]++;
                    room2Amount[zone]++;
                    remaining--;
                }
                if (remaining == 0)
                    break;
            }
            if (remaining == 0)
                break;
        }
    }

    private int sum(int... values) {
        int total = 0;
        for (int value : values)
            total += value;
        return total;
    }

    private int mapTempSafe(int x, int y) {
        if (x < 0 || y < 0 || x >= mapTemp.length || y >= mapTemp[x].length)
            return 0;
        return mapTemp[x][y];
    }

    private void initializeRoomRanges() {
        int maxRooms = 55 * Map.MAP_WIDTH / 20;
        for (int shape = Map.ROOM1; shape <= Map.ROOM4; shape++) {
            maxRooms = Math.max(maxRooms, getTotalRoomAmount(shape) + 1);
        }

        mapRoom = new String[Map.ROOM4 + 1][maxRooms + 1];
        minPositions = new int[Map.ROOM4 + 1][ZONE_AMOUNT];
        maxPositions = new int[Map.ROOM4 + 1][ZONE_AMOUNT];
        for (int shape = Map.ROOM1; shape <= Map.ROOM4; shape++) {
            for (int zone = 0; zone < ZONE_AMOUNT; zone++) {
                minPositions[shape][zone] = zone == 0 ? 0 :
                        roomAmount(shape, 0) + (zone > 1 ? roomAmount(shape, 1) : 0);
                maxPositions[shape][zone] = minPositions[shape][zone] + roomAmount(shape, zone);
            }
        }
    }

    private int getTotalRoomAmount(int shape) {
        return roomAmount(shape, 0) + roomAmount(shape, 1) + roomAmount(shape, 2);
    }

    private int roomAmount(int shape, int zone) {
        switch (shape) {
            case Map.ROOM1:
                return room1Amount[zone];
            case Map.ROOM2:
                return room2Amount[zone];
            case Map.ROOM2C:
                return room2cAmount[zone];
            case Map.ROOM3:
                return room3Amount[zone];
            case Map.ROOM4:
                return room4Amount[zone];
            default:
                return 0;
        }
    }

    private void setRooms() {
        mapRoom[Map.ROOM1][0] = "start";
        mapRoom[Map.ROOM1][maxPositions[Map.ROOM1][2] - 2] = "exit1";
        mapRoom[Map.ROOM1][maxPositions[Map.ROOM1][2] - 1] = "gateaentrance";

        for (ScpcbRoomTemplate template : ScpcbRoomTemplate.getTemplates(options.getEnabledEvents())) {
            if (template.setRoom < 0 || template.shape < Map.ROOM1 || template.shape > Map.ROOM4)
                continue;

            for (int zone = 0; zone < ZONE_AMOUNT; zone++) {
                if (template.zone[zone] == 0)
                    continue;
                int roomZone = template.zone[zone] - 1;
                int start = minPositions[template.shape][roomZone];
                int pos = start + (int) Math.floor(template.setRoom * roomAmount(template.shape, roomZone));
                setRoom(template.name, template.shape, pos, start, maxPositions[template.shape][roomZone]);
            }
        }
    }

    private void createRooms() {
        int zone, connections;
        int[] mapRoomID = new int[Map.ROOM4 + 1];
        savedRooms = new LinkedHashSet<>();
        ScpcbRoom r = null;
        for (int y = Map.MAP_HEIGHT - 1; y >= 0; y--) {

            if (y < Map.MAP_HEIGHT / 3 + 1)
                zone = 3;
            else if (y < Map.MAP_HEIGHT * (2f / 3f))
                zone = 2;
            else
                zone = 1;

            for (int x = 1; x <= Map.MAP_WIDTH - 2; x++) {
                connections = getConnections(mapTemp, x, y);
                if (mapTemp[x][y] == 255) {
                    // this is my workaround for checkpoint rooms
                    // check ScpcbRoom#fill checkpoint branch for more details
                    int type = connections == 2 ? Map.ROOM2 : Map.ROOM1;
                    if (y > Map.MAP_HEIGHT / 2)     // zone = 2
                        r = createRoom(zone, type, x * 8, y * 8, "checkpoint1");
                    else    // zone = 3
                        r = createRoom(zone, type, x * 8, y * 8, "checkpoint2");
                } else if (mapTemp[x][y] > 0) {
                    String mapName = null;
                    switch (connections) {     // number of rooms in adjacement cells
                        case 1:
                            if (mapRoom[Map.ROOM1][mapRoomID[Map.ROOM1]] != null)
                                mapName = mapRoom[Map.ROOM1][mapRoomID[Map.ROOM1]];

                            r = createRoom(zone, Map.ROOM1, x * 8, y * 8, mapName);
                            if (mapTempSafe(x, y + 1) > 0)
                                r.angle = 180;
                            else if (mapTempSafe(x - 1, y) > 0)
                                r.angle = 270;
                            else if (mapTempSafe(x + 1, y) > 0)
                                r.angle = 90;
                            else
                                r.angle = 0;
                            mapRoomID[Map.ROOM1]++;
                            break;
                        case 2:
                            if (getHorizontalConnections(mapTemp, x, y) == 2) {
                                if (mapRoom[Map.ROOM2][mapRoomID[Map.ROOM2]] != null)
                                    mapName = mapRoom[Map.ROOM2][mapRoomID[Map.ROOM2]];
                                int angle = rng.bbRand(1, 2) == 1 ? 90 : 270;
                                r = createRoom(zone, Map.ROOM2, x * 8, y * 8, mapName);
                                r.angle = angle;
                                mapRoomID[Map.ROOM2]++;
                            } else if (getVerticalConnections(mapTemp, x, y) == 2) {
                                if (mapRoom[Map.ROOM2][mapRoomID[Map.ROOM2]] != null)
                                    mapName = mapRoom[Map.ROOM2][mapRoomID[Map.ROOM2]];
                                int angle = rng.bbRand(1, 2) == 1 ? 180 : 0;
                                r = createRoom(zone, Map.ROOM2, x * 8, y * 8, mapName);
                                r.angle = angle;
                                mapRoomID[Map.ROOM2]++;
                            } else {
                                if (mapRoom[Map.ROOM2C][mapRoomID[Map.ROOM2C]] != null)
                                    mapName = mapRoom[Map.ROOM2C][mapRoomID[Map.ROOM2C]];

                                if (mapTempSafe(x - 1, y) > 0 && mapTempSafe(x, y + 1) > 0) {
                                    r = createRoom(zone, Map.ROOM2C, x * 8, y * 8, mapName);
                                    r.angle = 180;
                                } else if (mapTempSafe(x + 1, y) > 0 && mapTempSafe(x, y + 1) > 0) {
                                    r = createRoom(zone, Map.ROOM2C, x * 8, y * 8, mapName);
                                    r.angle = 90;
                                } else if (mapTempSafe(x - 1, y) > 0 && mapTempSafe(x, y - 1) > 0) {
                                    r = createRoom(zone, Map.ROOM2C, x * 8, y * 8, mapName);
                                    r.angle = 270;
                                } else
                                    r = createRoom(zone, Map.ROOM2C, x * 8, y * 8, mapName);
                                mapRoomID[Map.ROOM2C]++;
                            }
                            break;
                        case 3:
                            if (mapRoom[Map.ROOM3][mapRoomID[Map.ROOM3]] != null)
                                mapName = mapRoom[Map.ROOM3][mapRoomID[Map.ROOM3]];

                            r = createRoom(zone, Map.ROOM3, x * 8, y * 8, mapName);
                            if (mapTempSafe(x, y - 1) == 0)
                                r.angle = 180;
                            else if (mapTempSafe(x - 1, y) == 0)
                                r.angle = 90;
                            else if (mapTempSafe(x + 1, y) == 0)
                                r.angle = 270;
                            mapRoomID[Map.ROOM3]++;
                            break;
                        case 4:
                            if (mapRoom[Map.ROOM4][mapRoomID[Map.ROOM4]] != null)
                                mapName = mapRoom[Map.ROOM4][mapRoomID[Map.ROOM4]];

                            r = createRoom(zone, Map.ROOM4, x * 8, y * 8, mapName);
                            mapRoomID[Map.ROOM4]++;
                            break;
                    }
                }
                if (r != null) {
                    r.calcExtents();
                    savedRooms.add(r);
                }
            }
        }

        createRoom(0, Map.ROOM1, (Map.MAP_WIDTH - 1) * 8, 8, "gatea");
        mapRoomID[Map.ROOM1]++;

        createRoom(0, Map.ROOM1, (Map.MAP_WIDTH - 1) * 8, (Map.MAP_HEIGHT - 1) * 8, "pocketdimension");
        mapRoomID[Map.ROOM1]++;

        // intro skipped (although "173" room contains some Rnd calls, intro banned by speedrun rules)

        r = createRoom(0, Map.ROOM1, 8, 0, "dimension1499");
        mapRoomID[Map.ROOM1]++;

    }

    private void createDoors() {
        int iZoneTransition0 = 13;
        int iZoneTransition1 = 7;

        int zone, type = 0;
        ScpcbDoor d;
        boolean shouldSpawnDoor;
        for (int y = Map.MAP_HEIGHT; y >= 0; y--) {
            if (y < iZoneTransition1 - 1)
                zone = 3;
            else if (y >= iZoneTransition1 - 1 && y < iZoneTransition0 - 1)
                zone = 2;
            else
                zone = 1;

            for (int x = Map.MAP_WIDTH; x >= 0; x--) {
                if (mapTemp[x][y] > 0) {
                    if (zone == 2)
                        type = 2;
                    else
                        type = 0;
                }

                ScpcbRoom r = findRoom(x, y);
                if (r != null) {
                    r.angle = r.angle % 360;
                    shouldSpawnDoor = false;
                    switch (r.shape) {
                        case Map.ROOM1:
                            if (r.angle == 90)
                                shouldSpawnDoor = true;
                            break;
                        case Map.ROOM2:
                            if (r.angle == 90 || r.angle == 270)
                                shouldSpawnDoor = true;
                            break;
                        case Map.ROOM2C:
                            if (r.angle == 0 || r.angle == 90)
                                shouldSpawnDoor = true;
                            break;
                        case Map.ROOM3:
                            if (r.angle == 0 || r.angle == 90 || r.angle == 180)
                                shouldSpawnDoor = true;
                            break;
                        default:
                            shouldSpawnDoor = true;
                    }
                    if (shouldSpawnDoor) {
                        if (x < Map.MAP_WIDTH) {
                            if (mapTemp[x + 1][y] > 0) {
                                d = doors.createDoor(Math.max(rng.bbRand(-3, 1), 0) > 0, type);
                                r.adjDoorRight = d;
                            }
                        }
                    }

                    shouldSpawnDoor = false;
                    switch (r.shape) {
                        case Map.ROOM1:
                            if (r.angle == 180)
                                shouldSpawnDoor = true;
                            break;
                        case Map.ROOM2:
                            if (r.angle == 0 || r.angle == 180)
                                shouldSpawnDoor = true;
                            break;
                        case Map.ROOM2C:
                            if (r.angle == 90 || r.angle == 180)
                                shouldSpawnDoor = true;
                            break;
                        case Map.ROOM3:
                            if (r.angle == 90 || r.angle == 180 || r.angle == 270)
                                shouldSpawnDoor = true;
                            break;
                        default:
                            shouldSpawnDoor = true;
                    }
                    if (shouldSpawnDoor) {
                        if (y < Map.MAP_HEIGHT) {
                            if (mapTemp[x][y + 1] > 0) {
                                d = doors.createDoor(Math.max(rng.bbRand(-3, 1), 0) > 0, type);
                                r.adjDoorBottom = d;
                            }
                        }
                    }
                }
            }
        }
    }

    private void createDecals() {
        for (ScpcbRoom r : savedRooms) {
            if (!r.roomTemplate.disableDecals) {
                randomDecals();
            }
            if (r.roomTemplate.name.equals("start")) {
                r.createItem();
                r.createItem();
            }
        }
        //I'd removed these rooms from list, so I have to create decals outside rooms cycle
        randomDecals(); // "gatea"
        randomDecals(); // "pocketdimension"
    }

    private void randomDecals() {
        if (rng.bbRand(1, 4) == 1) {
            rng.bbRand(2, 3);
            rng.bbRnd(-2, 2);
            rng.bbRnd(-2, 2);
            rng.bbRand(0, 360);
            rng.bbRnd(0.1f, 0.4f);
            rng.bbRnd(0.85f, 0.95f);
        }
        if (rng.bbRand(1, 4) == 1) {
            rng.bbRnd(-2, 2);
            rng.bbRnd(-2, 2);
            rng.bbRand(0, 360);
            rng.bbRnd(0.5f, 0.7f);
            rng.bbRnd(0.7f, 0.85f);
        }
    }

    private void createTunnels() {
        int[] grid = new int[MT_SIZE * MT_SIZE];
        rng.bbSeedRnd(seed);

        // 0 = right
        // 1 = up
        // 2 = left
        // 3 = down
        int dir = rng.bbRand(0, 1) << 1;
        int ix = MT_SIZE / 2 + rng.bbRand(-2, 2);
        int iy = MT_SIZE / 2 + rng.bbRand(-2, 2);
        grid[ix + (iy * MT_SIZE)] = 1;
        if (dir == 2) {
            grid[(ix + 1) + (iy * MT_SIZE)] = 1;
        } else {
            grid[(ix - 1) + (iy * MT_SIZE)] = 1;
        }

        int count = 2;
        int turns = 0;
        while (count < 100 && turns++ < 100) {
            int tempInt = rng.bbRand(1, 5) << rng.bbRand(1, 2);
            for (int i = 1; i <= tempInt; i++) {

                boolean tempInt2 = true;    // Regalis??? hello

                switch (dir) {
                    case 0:
                        if (ix < MT_SIZE - 2 - (i % 2))
                            ix = ix + 1;
                        else
                            tempInt2 = false;
                        break;
                    case 1:
                        if (iy < MT_SIZE - 2 - (i % 2))
                            iy = iy + 1;
                        else
                            tempInt2 = false;
                        break;
                    case 2:
                        if (ix > 1 + (i % 2))
                            ix = ix - 1;
                        else
                            tempInt2 = false;
                        break;
                    case 3:
                        if (iy > 1 + (i % 2))
                            iy = iy - 1;
                        else
                            tempInt2 = false;
                        break;
                }

                if (tempInt2) {
                    if (grid[ix + (iy * MT_SIZE)] == 0) {
                        grid[ix + (iy * MT_SIZE)] = 1;
                        count = count + 1;
                    }
                } else
                    break;
            }

            dir += (rng.bbRand(0, 1) << 1) - 1;
            if (dir < 0)
                dir += 4;
            else if (dir > 3)
                dir -= 4;
        }

        for (int x = 0; x < MT_SIZE; x++) {
            for (int y = 0; y < MT_SIZE; y++) {
                if (grid[x + ((y) * MT_SIZE)] > 0)
                    grid[x + ((y) * MT_SIZE)] = Math.min(grid[x + ((y + 1) * MT_SIZE)], 1) +
                            Math.min(grid[x + ((y - 1) * MT_SIZE)], 1) +
                            Math.min(grid[(x + 1) + (y * MT_SIZE)], 1) +
                            Math.min(grid[(x - 1) + (y * MT_SIZE)], 1);
            }
        }

        int maxX = MT_SIZE - 1;
        boolean canRetry = false;
        int retries = 0;

        for (ix = 0; ix <= maxX; ix++) {
            for (iy = 0; iy <= MT_SIZE - 1; iy++) {
                if (grid[ix + 1 + (iy * MT_SIZE)] > 0) {
                    maxX = ix;
                    if (grid[ix + 1 + ((iy + 1) * MT_SIZE)] < 3 && grid[ix + 1 + ((iy - 1) * MT_SIZE)] < 3) {
                        canRetry = true;
                        if (rng.bbRand(0, 1) == 1) {
                            grid[ix + 1 + ((iy) * MT_SIZE)] = grid[ix + 1 + ((iy) * MT_SIZE)] + 1;
                            grid[ix + ((iy) * MT_SIZE)] = 7;
                            canRetry = false;
                            break;
                        }
                    }
                }
            }
            if (canRetry && retries++ < 20)
                ix--;
        }

        // Regalis??? hello what's wrong with your vars initialization
        int firstX = -1;
        int lastX = 0;
        int firstY = 0;
        int lastY = -1;

        for (iy = 0; iy < MT_SIZE; iy++) {
            for (ix = 0; ix < MT_SIZE; ix++) {
                if (grid[ix + (iy * MT_SIZE)] == 2) {
                    if (grid[(ix + 1) + ((iy) * MT_SIZE)] > 0 && grid[(ix - 1) + ((iy) * MT_SIZE)] > 0) {
                        // horizontal
                        if (firstX == -1 || firstY == -1) {
                            if (grid[ix - 1 + (iy * MT_SIZE)] < 3 && grid[ix + 1 + (iy * MT_SIZE)] < 3 && grid[ix + ((iy - 1) * MT_SIZE)] < 3 && grid[ix + ((iy + 1) * MT_SIZE)] < 3) {
                                if (grid[ix - 1 + ((iy - 1) * MT_SIZE)] < 1 && grid[ix + 1 + ((iy - 1) * MT_SIZE)] < 1 && grid[ix + 1 + ((iy - 1) * MT_SIZE)] < 1 && grid[ix - 1 + ((iy + 1) * MT_SIZE)] < 1) {
                                    firstX = ix;
                                    firstY = iy;
                                }
                            }
                        }
                        if (grid[ix - 1 + (iy * MT_SIZE)] < 3 && grid[ix + 1 + (iy * MT_SIZE)] < 3 && grid[ix + ((iy - 1) * MT_SIZE)] < 3 && grid[ix + ((iy + 1) * MT_SIZE)] < 3) {
                            if (grid[ix - 1 + ((iy - 1) * MT_SIZE)] < 1 && grid[ix + 1 + ((iy - 1) * MT_SIZE)] < 1 && grid[ix + 1 + ((iy - 1) * MT_SIZE)] < 1 && grid[ix - 1 + ((iy + 1) * MT_SIZE)] < 1) {
                                lastX = ix;
                                lastY = iy;
                            }
                        }
                    } else if (grid[(ix) + ((iy + 1) * MT_SIZE)] > 0 && grid[(ix) + ((iy - 1) * MT_SIZE)] > 0) {
                        // vertical
                        if (firstX == -1 || firstY == -1) {
                            if (grid[ix - 1 + (iy * MT_SIZE)] < 3 && grid[ix + 1 + (iy * MT_SIZE)] < 3 && grid[ix + ((iy - 1) * MT_SIZE)] < 3 && grid[ix + ((iy + 1) * MT_SIZE)] < 3) {
                                if (grid[ix - 1 + ((iy - 1) * MT_SIZE)] < 1 && grid[ix + 1 + ((iy - 1) * MT_SIZE)] < 1 && grid[ix + 1 + ((iy - 1) * MT_SIZE)] < 1 && grid[ix - 1 + ((iy + 1) * MT_SIZE)] < 1) {
                                    firstX = ix;
                                    firstY = iy;
                                }
                            }
                        }
                        if (grid[ix - 1 + (iy * MT_SIZE)] < 3 && grid[ix + 1 + (iy * MT_SIZE)] < 3 && grid[ix + ((iy - 1) * MT_SIZE)] < 3 && grid[ix + ((iy + 1) * MT_SIZE)] < 3) {
                            if (grid[ix - 1 + ((iy - 1) * MT_SIZE)] < 1 && grid[ix + 1 + ((iy - 1) * MT_SIZE)] < 1 && grid[ix + 1 + ((iy - 1) * MT_SIZE)] < 1 && grid[ix - 1 + ((iy + 1) * MT_SIZE)] < 1) {
                                lastX = ix;
                                lastY = iy;
                            }
                        }
                    }
                }
            }
        }

        if (firstX >= 0 && firstY >= 0)
            grid[firstX + (firstY * MT_SIZE)] = 5;
        if (lastX >= 0 && lastY >= 0)
            grid[lastX + (lastY * MT_SIZE)] = 6;

        // I assume the following code does not generate any valuable info
        // UpdateEvents.bb #3236

        StringBuilder sb = new StringBuilder();
        for (int i = 0; i < MT_SIZE; i++) {
            for (int j = 0; j < MT_SIZE; j++) {
                if (grid[(i * MT_SIZE) + j] >= 7)
                    sb.append("H");
                else if (grid[(i * MT_SIZE) + j] >= 5)
                    sb.append("E");
                else if (grid[(i * MT_SIZE) + j] > 0)
                    sb.append("X");
                else
                    sb.append(".");
            }
            sb.append("|");
        }
        savedRooms.stream()
                .filter(r -> r.roomTemplate.name.contains("room2tunnel"))
                .findFirst()
                .ifPresent(r -> r.rndInfo = "tunnels=" + sb);
    }

    private void defineLoadingScreen() {
        rng.bbSeedRnd(seed);
        loadingScreen = LoadingScreens.find(rng.bbRand(1, 32));
    }

    private void reportOverlaps() {
        savedRooms.forEach(ScpcbRoom::fixExtents);

        int totalRooms = savedRooms.size();
        ScpcbRoom[] rooms = new ScpcbRoom[totalRooms];
        savedRooms.toArray(rooms);

        for (int i = 0; i < totalRooms - 1; i++) {
            for (int j = i + 1; j < totalRooms; j++) {
                ScpcbRoom r1 = rooms[i];
                ScpcbRoom r2 = rooms[j];

                if (checkRoomOverlap(r1, r2)) {
                    r1.addOverlap(r2);
                    r2.addOverlap(r1);
                }
            }
        }
    }

    private void findPDExitTunnel() {
        for (ScpcbRoom r : savedRooms) {
            if ("tunnel".equals(r.roomTemplate.name)) {
                r.rndInfo = "Pocket Dimension exit";
                return;
            }
        }
    }
}
