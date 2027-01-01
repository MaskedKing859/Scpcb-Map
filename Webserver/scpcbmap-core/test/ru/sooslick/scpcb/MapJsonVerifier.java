package ru.sooslick.scpcb;

import ru.sooslick.scpcb.events.EventRegistry;
import ru.sooslick.scpcb.map.Map;
import ru.sooslick.scpcb.map.MeshExtents;
import ru.sooslick.scpcb.map.ScpcbDoor;
import ru.sooslick.scpcb.map.ScpcbRoom;
import ru.sooslick.scpcb.map.ScpcbRoomTemplate;

import java.io.FileNotFoundException;
import java.io.IOException;
import java.io.InputStream;
import java.util.LinkedList;
import java.nio.charset.StandardCharsets;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

public class MapJsonVerifier {
    private static final Pattern ROOM_PATTERN = Pattern.compile(
            "\\{\\s*\"name\"\\s*:\\s*\"([a-z0-9_]*)\"\\s*,\\s*\"x\"\\s*:\\s*(\\d+)\\s*,\\s*\"y\"\\s*:\\s*(\\d+)\\s*,\\s*\"angle\"\\s*:\\s*(\\d+)");

    private final String pathJson;
    private final int seed;
    private final LinkedList<RoomMeta> expectedRooms = new LinkedList<>();

    public MapJsonVerifier(String pathJson, String seed) {
        this.pathJson = pathJson;
        this.seed = SeedGenerator.generateSeedNumber(seed);
    }

    public MapJsonVerifier(String pathJson, int seed) {
        this.pathJson = pathJson;
        this.seed = seed;
    }

    public void test() throws IOException {
        String testpath = pathJson.startsWith("/") ? pathJson : "/" + pathJson;
        InputStream is = this.getClass().getResourceAsStream(testpath);
        if (is == null)
            throw new FileNotFoundException("Resource " + testpath + " is not exist");
        byte[] json = is.readAllBytes();

        Matcher rooms = ROOM_PATTERN.matcher(new String(json, StandardCharsets.UTF_8));
        while (rooms.find())
            expectedRooms.add(new RoomMeta(rooms.group(1), Integer.parseInt(rooms.group(2)),
                    Integer.parseInt(rooms.group(3)), Integer.parseInt(rooms.group(4))));

        int failures = 0;
        RoomMeta[][] expectedGrid = new RoomMeta[Map.MAP_WIDTH][Map.MAP_HEIGHT];
        for (RoomMeta expectedRoom : expectedRooms) {
            if (expectedRoom.x >= 0 && expectedRoom.x < Map.MAP_WIDTH &&
                    expectedRoom.y >= 0 && expectedRoom.y < Map.MAP_HEIGHT)
                expectedGrid[expectedRoom.x][expectedRoom.y] = expectedRoom;
        }

        Map map = SeedGenerator.generateMap(seed);
        ScpcbRoom[][] grid = new ScpcbRoom[Map.MAP_WIDTH][Map.MAP_HEIGHT];
        for (ScpcbRoom r : map.savedRooms) {
            int x = (int) (r.x / 8);
            int y = (int) (r.z / 8);
            grid[x][y] = r;
        }

        for (RoomMeta expectedRoom : expectedRooms) {
            ScpcbRoom actualRoom = grid[expectedRoom.x][expectedRoom.y];
            if (actualRoom == null) {
                failures++;
                System.out.printf("Expected room at %d:%d%n", expectedRoom.x, expectedRoom.y);
            } else if (!actualRoom.roomTemplate.name.equals(expectedRoom.name)) {
                failures++;
                System.out.printf("Expected %s at %d:%d but got %s%n", expectedRoom.name, expectedRoom.x, expectedRoom.y, actualRoom.roomTemplate.name);
            } else if (actualRoom.angle % 360 != expectedRoom.angle % 360) {
                failures++;
                System.out.printf("Wrong room rotation at %d:%d (%s)%n", expectedRoom.x, expectedRoom.y, expectedRoom.name);
            }
            // todo add test: doors, events, map constants
        }
        for (int x = 1; x < Map.MAP_WIDTH - 1; x++) {
            for (int y = 1; y < Map.MAP_HEIGHT; y++) {
                if (expectedGrid[x][y] == null && grid[x][y] != null) {
                    failures++;
                    System.out.printf("Unexpected %s at %d:%d%n", grid[x][y].roomTemplate.name, x, y);
                }
            }
        }
        if (failures == 0) {
            System.out.println("\u001B[32mTests passed for seed '" + seed + "'\u001B[37m");
        } else {
            System.out.println("\u001B[31mDetected " + failures + " map errors for seed '" + seed + "'\u001B[37m");
        }
    }

    private record RoomMeta(String name, int x, int y, int angle) {}

    /////////////////////////

    // todo pipeline mvn test
    public static void main(String[] args) throws IOException {
        if (args.length > 0 && "--focused".equals(args[0])) {
            verifyFocusedAssertions();
            return;
        }
        if (args.length > 0)
            throw new IllegalArgumentException("Unknown verifier option: " + args[0]);

        verifyFocusedAssertions();
        new MapJsonVerifier("1312/1312-n790.json", "n790").test();
        new MapJsonVerifier("1312/1312-453918283.json", 453918283).test();
    }

    private static void verifyFocusedAssertions() {
        verifyRoomTemplateExtents();
        verifyRoomExtentsShrinkOrder();
        verifyBlitzRandUsesSinglePrecision();
        verifyDoorRandomConsumption();
        verifyLockroomEzRoomFill();
        verifyRoom2Testroom2NormalModeRoomFill();
        verifyRoom4InfoNormalModeRoomFill();
        verifyRoom2Poffices2RoomFill();
        verifyRoom2Offices2RoomFill();
        verifyRoom2Offices3RoomFill();
        verifyRoom2GwBRoomFill();
        System.out.println("Focused generator assertions passed.");
    }

    private static void verifyRoomTemplateExtents() {
        for (String name : new String[]{"room2closets", "room2testroom2", "room2storage"}) {
            MeshExtents extents = ScpcbRoomTemplate.findByName(name).extents;
            if (extents == null || !Double.isFinite(extents.minX) || !Double.isFinite(extents.minY) ||
                    !Double.isFinite(extents.minZ) || !Double.isFinite(extents.maxX) ||
                    !Double.isFinite(extents.maxY) || !Double.isFinite(extents.maxZ) ||
                    extents.minX >= extents.maxX || extents.minY >= extents.maxY ||
                    extents.minZ >= extents.maxZ)
                throw new AssertionError(name + " must load valid bounds from its collision mesh");
        }
    }

    private static void verifyRoomExtentsShrinkOrder() {
        ScpcbRoomTemplate template = new ScpcbRoomTemplate();
        template.extents = new MeshExtents(-100, -10, -50, 100, 10, 50);
        BlitzRandom rng = new BlitzRandom();
        ScpcbRoom room = new ScpcbRoom(rng, new ScpcbDoor.DoorFactory(rng));
        room.roomTemplate = template;
        room.x = 2048;
        room.z = 1024;
        room.angle = 90;
        room.calcExtents();

        MeshExtents transformed = template.extents.copyTransform(8f / 2048f, room.angle);
        float expectedMinX = transformed.minX + (float) room.x;
        float expectedMaxX = transformed.maxX + (float) room.x;
        float expectedMinZ = transformed.minZ + (float) room.z;
        float expectedMaxZ = transformed.maxZ + (float) room.z;
        if (expectedMinX > expectedMaxX) {
            float temp = expectedMinX;
            expectedMinX = expectedMaxX;
            expectedMaxX = temp;
        }

        if (expectedMinZ > expectedMaxZ) {
            float temp = expectedMinZ;
            expectedMinZ = expectedMaxZ;
            expectedMaxZ = temp;
        }
        expectedMinX += 0.05f;
        expectedMaxX -= 0.05f;
        expectedMinZ += 0.05f;
        expectedMaxZ -= 0.05f;

        if (room.minX != expectedMinX || room.maxX != expectedMaxX ||
                room.minZ != expectedMinZ || room.maxZ != expectedMaxZ)
            throw new AssertionError("Room extents must translate and normalize before applying the source wall shrink");
    }

    private static void verifyBlitzRandUsesSinglePrecision() {
        BlitzRandom rng = new BlitzRandom();
        rng.bbSeedRnd(405);
        int actual = rng.bbRand(0, 696);
        if (actual != 213)
            throw new AssertionError("Blitz Rand must round its multiplication at single precision");
    }

    private static void verifyDoorRandomConsumption() {
        int seed = 356;
        BlitzRandom actual = new BlitzRandom();
        actual.bbSeedRnd(seed);
        new ScpcbDoor(false, 0, actual);
        new ScpcbDoor(true, 3, actual);
        new ScpcbDoor(true, 0, actual);

        BlitzRandom expected = new BlitzRandom();
        expected.bbSeedRnd(seed);
        expected.bbRand(1, 8);
        expected.bbRand(1, 8);
        expected.bbRand(1, 8);

        if (actual.getRndState() != expected.getRndState())
            throw new AssertionError("Every door creation should consume an auto-close random draw");
    }

    private static void verifyLockroomEzRoomFill() {
        int seed = 356;
        BlitzRandom actual = new BlitzRandom();
        actual.bbSeedRnd(seed);
        ScpcbRoom room = new ScpcbRoom(actual, new ScpcbDoor.DoorFactory(actual));
        room.roomTemplate = ScpcbRoomTemplate.findByName("lockroom_ez");
        if (room.roomTemplate == null)
            throw new AssertionError("The current room templates must include lockroom_ez");
        room.fill();

        BlitzRandom expected = new BlitzRandom();
        expected.bbSeedRnd(seed);
        expected.bbRand(1, 8);
        expected.bbRand(1, 8);
        for (int i = 0; i < Math.min(32, room.roomTemplate.lightsAmount); i++) {
            expected.bbRand(1, 360);
            expected.bbRand(1, 10);
        }

        if (actual.getRndState() != expected.getRndState())
            throw new AssertionError("lockroom_ez must use the current game room-fill random draws");
    }

    private static void verifyRoom2Poffices2RoomFill() {
        int seed = 356;
        BlitzRandom actual = new BlitzRandom();
        actual.bbSeedRnd(seed);
        ScpcbRoom room = new ScpcbRoom(actual, new ScpcbDoor.DoorFactory(actual));
        room.roomTemplate = ScpcbRoomTemplate.findByName("room2poffices2");
        room.fill();

        BlitzRandom expected = new BlitzRandom();
        expected.bbSeedRnd(seed);
        expected.bbRand(1, 8);
        expected.bbRand(1, 8);
        expected.bbRand(0, 360);
        expected.bbRand(0, 360);
        expected.bbRand(0, 360);
        expected.bbRand(1, 360);
        expected.bbRand(1, 360);
        expected.bbRand(1, 360);
        for (int i = 0; i < Math.min(32, room.roomTemplate.lightsAmount); i++) {
            expected.bbRand(1, 360);
            expected.bbRand(1, 10);
        }

        if (actual.getRndState() != expected.getRndState())
            throw new AssertionError("room2poffices2 must match normal-mode item and decal random draws");
    }

    private static void verifyRoom2Testroom2NormalModeRoomFill() {
        int seed = 356;
        BlitzRandom actual = new BlitzRandom();
        actual.bbSeedRnd(seed);
        ScpcbRoom room = new ScpcbRoom(actual, new ScpcbDoor.DoorFactory(actual));
        room.roomTemplate = ScpcbRoomTemplate.findByName("room2testroom2");
        room.fill();

        BlitzRandom expected = new BlitzRandom();
        expected.bbSeedRnd(seed);
        expected.bbRand(1, 8);
        expected.bbRand(1, 8);
        expected.bbRand(1, 360);
        expected.bbRand(1, 360);
        for (int i = 0; i < Math.min(32, room.roomTemplate.lightsAmount); i++) {
            expected.bbRand(1, 360);
            expected.bbRand(1, 10);
        }

        if (actual.getRndState() != expected.getRndState())
            throw new AssertionError("room2testroom2 must match normal-mode 1.3.12.8 item draws");
    }

    private static void verifyRoom4InfoNormalModeRoomFill() {
        int seed = 356;
        if (EventRegistry.resolveOptions((String) null).isEventEnabled("Christmas_2026"))
            throw new AssertionError("Christmas_2026 must remain disabled by default");

        BlitzRandom actual = new BlitzRandom();
        actual.bbSeedRnd(seed);
        ScpcbRoom room = new ScpcbRoom(actual, new ScpcbDoor.DoorFactory(actual));
        room.roomTemplate = ScpcbRoomTemplate.findByName("room4info");
        room.fill();

        BlitzRandom expected = new BlitzRandom();
        expected.bbSeedRnd(seed);
        for (int i = 0; i < Math.min(32, room.roomTemplate.lightsAmount); i++) {
            expected.bbRand(1, 360);
            expected.bbRand(1, 10);
        }

        if (actual.getRndState() != expected.getRndState())
            throw new AssertionError("room4info must skip its Halloween-only item in normal mode");

        BlitzRandom christmasActual = new BlitzRandom();
        christmasActual.bbSeedRnd(seed);
        var christmasOptions = EventRegistry.resolveOptions("Christmas_2026");
        if (!christmasOptions.isEventEnabled("Christmas_2026"))
            throw new AssertionError("Christmas_2026 must be selectable by event ID");
        ScpcbRoom christmasRoom = new ScpcbRoom(christmasActual, new ScpcbDoor.DoorFactory(christmasActual));
        christmasRoom.roomTemplate = ScpcbRoomTemplate.findByName("room4info");
        christmasRoom.fill();
        var christmasModules = EventRegistry.getActiveModules(christmasOptions);
        if (christmasModules.size() != 1
                || !"Christmas_2026".equals(christmasModules.get(0).getEventId())) {
            throw new AssertionError("Christmas_2026 must load its folder-owned event module");
        }
        christmasModules.get(0).afterRoomFill(christmasRoom);

        BlitzRandom christmasExpected = new BlitzRandom();
        christmasExpected.bbSeedRnd(seed);
        for (int i = 0; i < Math.min(32, christmasRoom.roomTemplate.lightsAmount); i++) {
            christmasExpected.bbRand(1, 360);
            christmasExpected.bbRand(1, 10);
        }
        christmasExpected.bbRand(1, 360);
        christmasExpected.bbRand(1, 360);

        if (christmasActual.getRndState() != christmasExpected.getRndState())
            throw new AssertionError("Christmas room4info must consume its two source item-rotation draws");
    }

    private static void verifyRoom2GwBRoomFill() {
        int seed = 356;
        BlitzRandom actual = new BlitzRandom();
        actual.bbSeedRnd(seed);
        ScpcbRoom room = new ScpcbRoom(actual, new ScpcbDoor.DoorFactory(actual));
        room.roomTemplate = ScpcbRoomTemplate.findByName("room2gw_b");
        room.fill();

        BlitzRandom expected = new BlitzRandom();
        expected.bbSeedRnd(seed);
        expected.bbRand(1, 8);
        expected.bbRand(1, 8);
        for (int i = 0; i < Math.min(32, room.roomTemplate.lightsAmount); i++) {
            expected.bbRand(1, 360);
            expected.bbRand(1, 10);
        }

        if (actual.getRndState() != expected.getRndState())
            throw new AssertionError("room2gw_b must not consume the commented decal random draw");
    }

    private static void verifyRoom2Offices2RoomFill() {
        int seed = 356;
        BlitzRandom actual = new BlitzRandom();
        actual.bbSeedRnd(seed);
        ScpcbRoom room = new ScpcbRoom(actual, new ScpcbDoor.DoorFactory(actual));
        room.roomTemplate = ScpcbRoomTemplate.findByName("room2offices2");
        room.fill();

        BlitzRandom expected = new BlitzRandom();
        expected.bbSeedRnd(seed);
        expected.bbRand(1, 360);
        expected.bbRand(1, 360);
        expected.bbRand(1, 2);
        expected.bbRand(1, 360);
        expected.bbRand(1, 360);
        expected.bbRand(1, 4);
        for (int i = 0; i < Math.min(32, room.roomTemplate.lightsAmount); i++) {
            expected.bbRand(1, 360);
            expected.bbRand(1, 10);
        }

        if (actual.getRndState() != expected.getRndState())
            throw new AssertionError("room2offices2 must consume its four item rotation draws");
    }

    private static void verifyRoom2Offices3RoomFill() {
        int seed = 356;
        BlitzRandom actual = new BlitzRandom();
        actual.bbSeedRnd(seed);
        ScpcbRoom room = new ScpcbRoom(actual, new ScpcbDoor.DoorFactory(actual));
        room.roomTemplate = ScpcbRoomTemplate.findByName("room2offices3");
        room.fill();

        BlitzRandom expected = new BlitzRandom();
        expected.bbSeedRnd(seed);
        expected.bbRand(1, 2);
        for (int i = 0; i < 4; i++)
            expected.bbRand(1, 360);
        int extraItems = expected.bbRand(0, 1);
        for (int i = 0; i <= extraItems; i++)
            expected.bbRand(1, 360);
        expected.bbRand(1, 360);
        if (expected.bbRand(1, 2) == 1)
            expected.bbRand(1, 360);
        if (expected.bbRand(1, 2) == 1)
            expected.bbRand(1, 360);
        expected.bbRand(1, 8);
        for (int i = 0; i < Math.min(32, room.roomTemplate.lightsAmount); i++) {
            expected.bbRand(1, 360);
            expected.bbRand(1, 10);
        }

        if (actual.getRndState() != expected.getRndState())
            throw new AssertionError("room2offices3 must evaluate its random loop limit once");
    }

}
