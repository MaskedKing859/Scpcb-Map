package ru.sooslick.scpcb.map;

import ru.sooslick.scpcb.BlitzRandom;

import javax.imageio.ImageIO;
import java.awt.image.BufferedImage;
import java.io.FileInputStream;
import java.util.Collections;
import java.util.LinkedList;
import java.util.List;
import java.util.Set;

import static ru.sooslick.scpcb.map.Map.ROOM1;
import static ru.sooslick.scpcb.map.Map.ROOM2;
import static ru.sooslick.scpcb.map.Map.ROOM2C;
import static ru.sooslick.scpcb.map.Map.ROOM3;
import static ru.sooslick.scpcb.map.Map.ROOM4;

public class ScpcbRoom {
    private static final float ROOM_SCALE = 8f / 2048f;
    private static final BufferedImage[] hmap = new BufferedImage[ROOM4 + 1];

    private static boolean room2gwBrokenDoor = false;
    private static double room2gw_x;
    private static double room2gw_z;

    static {
        try {
            hmap[ROOM1] = ImageIO.read(new FileInputStream("scpcbFiles/forest1h.png"));
            hmap[ROOM2] = ImageIO.read(new FileInputStream("scpcbFiles/forest2h.png"));
            hmap[ROOM2C] = ImageIO.read(new FileInputStream("scpcbFiles/forest2Ch.png"));
            hmap[ROOM3] = ImageIO.read(new FileInputStream("scpcbFiles/forest3h.png"));
            hmap[ROOM4] = ImageIO.read(new FileInputStream("scpcbFiles/forest4h.png"));
        } catch (Exception e) {
            throw new RuntimeException("Error reading Forest textures", e);
        }
    }

    private final BlitzRandom rng;
    private final ScpcbDoor.DoorFactory doors;
    private final Set<String> enabledEvents;

    public int zone;
    public double x, z;
    public int angle;
    public int shape;

    public ScpcbRoomTemplate roomTemplate;
    public ScpcbDoor adjDoorBottom;
    public ScpcbDoor adjDoorRight;

    public float minX, minY, minZ;
    public float maxX, maxY, maxZ;
    int extentsAngle;
    MeshExtents extents;

    public String rndInfo = null;
    public String overlaps = null;
    public ScpcbEvent linkedEventNormal;
    public ScpcbEvent linkedEventKeter;

    public ScpcbRoom(BlitzRandom rng, ScpcbDoor.DoorFactory doorFactory) {
        this(rng, doorFactory, Collections.emptySet());
    }

    public ScpcbRoom(BlitzRandom rng, ScpcbDoor.DoorFactory doorFactory, Set<String> enabledEvents) {
        this.rng = rng;
        this.doors = doorFactory;
        this.enabledEvents = enabledEvents;
    }

    public void fill() {
        switch (roomTemplate.name) {
            case "room860":
                doors.createDoor(false, 0);
                doors.createDoor(true, 0);
                doors.createDoor(false, 0);
                doors.createDoor(false, 0);
                genForestGrid();
                createItem();
                createItem();
                break;
            case "lockroom":
            case "lockroom_ez":
            case "room205":
            case "room2doors":
            case "lockroom3":
                doors.createDoor(true, 0);
                doors.createDoor(true, 0);
                break;
            case "lockroom2":
                for (int i = 0; i <= 5; i++) {
                    // random decals
                    rng.bbRand(2, 3);
                    rng.bbRnd(-392, 520);
                    rng.bbRnd(0, 0.001f);
                    rng.bbRnd(-392, 520);
                    rng.bbRnd(0, 360);
                    rng.bbRnd(0.3f, 0.6f);

                    rng.bbRand(15, 16);
                    rng.bbRnd(-392, 520);
                    rng.bbRnd(0, 0.001f);
                    rng.bbRnd(-392, 520);
                    rng.bbRnd(0, 360);
                    rng.bbRnd(0.1f, 0.6f);

                    rng.bbRand(15, 16);
                    rng.bbRnd(-0.5f, 0.5f);
                    rng.bbRnd(0, 0.001f);
                    rng.bbRnd(-0.5f, 0.5f);
                    rng.bbRnd(0, 360);
                    rng.bbRnd(0.1f, 0.6f);
                }
                break;
            case "gatea":
                doors.createDoor(false, 0);
                doors.createDoor(false, 0);
                doors.createDoor(false, 0);
                doors.createDoor(false, 0);
                // this door probably may cause some issues with maps without gate A, but everything is fine rn
                doors.createDoor(false, 3);
                break;
            case "gateaentrance":
                doors.createDoor(true, 3);
                doors.createDoor(false, 1);
                break;
            case "exit1":
                doors.createDoor(false, 1);
                doors.createDoor(true, 3);
                doors.createDoor(false, 3);
                doors.createDoor(false, 0);
                doors.createDoor(false, 0);
                doors.createDoor(false, 0);
                doors.createDoor(false, 0);
                break;
            case "roompj":
                createItem();
                createItem();
                doors.createDoor(true, 1);
                break;
            case "room079":
                doors.createDoor(false, 1);
                doors.createDoor(false, 1);
                doors.createDoor(false, 0);
                rng.bbRnd(0, 360);
                break;
            case "checkpoint1":
            case "checkpoint2":
                doors.createDoor(false, 0);
                doors.createDoor(false, 0);
                if (shape == ROOM1) {
                    doors.createDoor(false, 0);
                    // My workaround for checkpoint rooms
                    // SCP:CB works with checkpoint as if they are ROOM2s, but with some extra code
                    // I'd simplified a lot of scp:cb code by making dead end checkpoints ROOM1,
                    // but I have to set it back to ROOM2 to generate doors correctly
                    shape = ROOM2;
                }
                break;
            case "room2testroom2":
                doors.createDoor(false, 0);
                doors.createDoor(false, 0);
                createItem();
                createItem();
                break;
            case "room2storage":
                doors.createDoor(false, 0);
                doors.createDoor(false, 0);
                doors.createDoor(false, 0);
                doors.createDoor(false, 0);
                doors.createDoor(false, 0);
                doors.createDoor(false, 0);
                createItem();
                createItem();
                createItem();
                createItem();
                break;
            case "room2sroom":
                doors.createDoor(false, 0);
                createItem();
                createItem();
                createItem();
                createItem();
                createItem();
                break;
            case "room3offices":
                doors.createDoor(false, 0);
                break;
            case "room2shaft":
                doors.createDoor(false, 0);
                doors.createDoor(false, 0);
                createItem();
                createItem();
                createItem();
                createItem();
                createItem();
                rng.bbRnd(0, 360);
                break;
            case "room2poffices":
                doors.createDoor(false, 0);
                doors.createDoor(false, 0);
                doors.createDoor(false, 0);
                createItem();
                createItem();
                createItem();
                createItem();
                createItem();
                break;
            case "room2sl":
                doors.createDoor(false, 0);
                doors.createDoor(false, 0);
                doors.createDoor(false, 0);
                break;
            case "room2poffices2":
                doors.createDoor(false, 0);
                doors.createDoor(false, 0);
                rng.bbRnd(0, 360);
                rng.bbRnd(0, 360);
                rng.bbRnd(0, 360);
                createItem();
                createItem();
                createItem();
                break;
            case "room2elevator":
                doors.createDoor(false, 3);
                break;
            case "room2cafeteria":
                createItem();
                createItem();
                createItem();
                createItem();
                createItem();
                break;
            case "room2nuke":
                doors.createDoor(false, 0);
                doors.createDoor(false, 0);
                doors.createDoor(true, 3);
                doors.createDoor(false, 3);
                createItem();
                createItem();
                break;
            case "room2tunnel":
                doors.createDoor(true, 3);
                doors.createDoor(true, 3);
                doors.createDoor(false, 1);
                rng.bbRnd(0, 360);
                createItem();
                break;
            case "008":
                doors.createDoor(true, 0);
                doors.createDoor(false, 0);
                doors.createDoor(false, 0);
                createItem();
                createItem();
                break;
            case "room035":
                doors.createDoor(true, 0);
                doors.createDoor(false, 0);
                doors.createDoor(false, 0);
                doors.createDoor(false, 0);
                createItem();
                createItem();
                createItem();
                createItem();
                createItem();
                break;
            case "room513":
                doors.createDoor(false, 0);
                createItem();
                createItem();
                createItem();
                break;
            case "room966":
                doors.createDoor(false, 0);
                doors.createDoor(false, 0);
                createItem();
                break;
            case "room3storage":
                doors.createDoor(true, 3);
                doors.createDoor(false, 3);
                doors.createDoor(true, 3);
                doors.createDoor(false, 3);
                switch (rng.bbRand(1, 3)) {
                    case 1:
                        rndInfo = "Hand near nvgs";
                        break;
                    case 2:
                        rndInfo = "Hand at the middle";
                        break;
                    case 3:
                        rndInfo = "Hand behind crates";
                        break;
                }
                createItem();
                createItem();
                rng.bbRnd(0, 360);
                doors.createDoor(false, 2);
                doors.createDoor(false, 2);
                doors.createDoor(false, 2);
                doors.createDoor(false, 2);
                break;
            case "room049":
                doors.createDoor(true, 3);
                doors.createDoor(false, 3);
                doors.createDoor(true, 3);
                doors.createDoor(false, 3);
                doors.createDoor(false, 0);
                doors.createDoor(false, 0);
                doors.createDoor(false, 0);
                doors.createDoor(false, 2);
                createItem();
                createItem();
                createItem();
                doors.createDoor(true, 1);
                doors.createDoor(false, 2);
                doors.createDoor(false, 2);
                break;
            case "room012":
                doors.createDoor(false, 0);
                doors.createDoor(false, 0);
                createItem();
                createItem();
                rng.bbRnd(0, 360);
                break;
            case "room2servers":
                doors.createDoor(false, 2);
                doors.createDoor(true, 0);
                doors.createDoor(true, 0);
                doors.createDoor(false, 0);
                break;
            case "room3servers":
                createItem();
                if (rng.bbRand(1, 2) == 1)
                    createItem();
                if (rng.bbRand(1, 2) == 1)
                    createItem();
                createItem();
                break;
            case "room3servers2":
                createItem();
                createItem();
                break;
            case "testroom":
                doors.createDoor(false, 2);
                doors.createDoor(true, 0);
                createItem();
                break;
            case "room2closets":
                createItem();
                createItem();
                createItem();
                if (rng.bbRand(1, 2) == 1)
                    createItem();
                if (rng.bbRand(1, 2) == 1)
                    createItem();
                createItem();
                createItem();
                createItem();
                doors.createDoor(false, 0);
                break;
            case "room2offices":
                createItem();
                createItem();
                createItem();
                createItem();
                break;
            case "room2offices2":
                createItem();
                createItem();
                rng.bbRand(1, 2);
                createItem();
                createItem();
                rng.bbRand(1, 4);
                break;
            case "room2offices3":
                rng.bbRand(1, 2);
                createItem();
                createItem();
                createItem();
                createItem();
                int itemCount = rng.bbRand(0, 1);
                for (int i = 0; i <= itemCount; i++)
                    createItem();
                createItem();
                if (rng.bbRand(1, 2) == 1)
                    createItem();
                if (rng.bbRand(1, 2) == 1)
                    createItem();
                doors.createDoor(true, 0);
                break;
            case "start":
                doors.createDoor(true, 1);
                doors.createDoor(false, 0);
                doors.createDoor(true, 0);
                doors.createDoor(false, 0);
                doors.createDoor(true, 0);
                doors.createDoor(false, 0);
                rng.bbRnd(0, 360);
                rng.bbRnd(0, 360);
                break;
            case "room4info":
                if (enabledEvents.contains("Christmas_2026")) {
                    createItem();
                    createItem();
                }
                break;
            case "room2scps":
                doors.createDoor(true, 0);
                doors.createDoor(true, 0);
                doors.createDoor(true, 0);
                doors.createDoor(true, 0);
                doors.createDoor(true, 0);
                doors.createDoor(true, 0);
                createItem();
                createItem();
                createItem();
                createItem();
                createItem();
                for (int i = 0; i <= 14; i++) {
                    rng.bbRand(15, 16);
                    rng.bbRand(1, 360);
                    if (i > 10)
                        rng.bbRnd(0.2f, 0.25f);
                    else
                        rng.bbRnd(0.1f, 0.17f);
                }
                break;
            case "endroom":
                doors.createDoor(false, 1);
                break;
            case "endroomc":
                doors.createDoor(false, 2);
                break;
            case "coffin":
                doors.createDoor(false, 1);
                createItem();
                createItem();
                createItem();
                break;
            case "914":
                doors.createDoor(false, 1);
                doors.createDoor(true, 0);
                doors.createDoor(true, 0);
                createItem();
                createItem();
                createItem();
                break;
            case "173":
                doors.createDoor(false, 1);
                rng.bbRand(4, 5);
                rng.bbRnd(0, 360);
                for (int x = 0; x <= 1; x++)
                    for (int z = 0; z <= 1; z++) {
                        rng.bbRand(4, 6);
                        rng.bbRnd(-0.5f, 0.5f);
                        rng.bbRnd(0.001f, 0.0018f);
                        rng.bbRnd(-0.5f, 0.5f);
                        rng.bbRnd(0, 360);
                        rng.bbRnd(0.5f, 0.8f);
                        rng.bbRnd(0.8f, 1.0f);
                    }
                doors.createDoor(true, 0);
                doors.createDoor(true, 0);
                doors.createDoor(true, 0);
                doors.createDoor(true, 0);
                doors.createDoor(false, 0);
                doors.createDoor(true, 0);
                doors.createDoor(false, 0);
                doors.createDoor(false, 0);
                for (int z = 0; z <= 1; z++) {
                    doors.createDoor(false, 0);
                    doors.createDoor(false, 0);
                    for (int x = 0; x <= 2; x++)
                        doors.createDoor(false, 0);
                    for (int x = 0; x <= 4; x++)
                        doors.createDoor(false, 0);
                }
                createItem();
                break;
            case "room2ccont":
            case "room1162":
            case "room2offices4":
                doors.createDoor(false, 0);
                createItem();
                break;
            case "room106":
                createItem();
                createItem();
                createItem();
                doors.createDoor(false, 0);
                doors.createDoor(false, 0);
                doors.createDoor(false, 0);
                break;
            case "room1archive":
                List<String> items = new LinkedList<>();
                for (int i = 0; i <= 1; i++) {
                    for (int j = 0; j <= 2; j++) {
                        for (int k = 0; k <= 2; k++) {
                            String tempStr = "bat";
                            int chance = rng.bbRand(-10, 100);
                            if (chance < 0)
                                break;
                            else if (chance < 40) {
                                tempStr = "doc";
                                switch (rng.bbRand(1, 6)) {
                                    case 1:
                                        tempStr += "1123";
                                        break;
                                    case 2:
                                        tempStr += "1048";
                                        break;
                                    case 3:
                                        tempStr += "939";
                                        break;
                                    case 4:
                                        tempStr += "682";
                                        break;
                                    case 5:
                                        tempStr += "079";
                                        break;
                                    case 6:
                                        tempStr += "966";
                                        break;
                                }
                            } else if (chance < 45) {
                                tempStr = "K" + rng.bbRand(1, 2);
                            } else if (chance < 50)
                                tempStr = "med";
                            else if (chance < 60)
                                tempStr = "bat";
                            else if (chance < 70)
                                tempStr = "nav";
                            else if (chance < 85)
                                tempStr = "radio";
                            else if (chance < 95)
                                tempStr = "clipboard";
                            else {
                                if (rng.bbRand(1, 3) < 3)
                                    tempStr = "K0";
                            }
                            if (tempStr != null)
                                items.add(tempStr);
                            rng.bbRnd(-96, 96);
                            createItem();
                        }
                    }
                }
                rndInfo = "Items: " + String.join(", ", items);
                doors.createDoor(false, 0);
                break;
            case "room2test1074":
                // wtf is this room?
                doors.createDoor(false, 3);
                doors.createDoor(true, 3);
                doors.createDoor(true, 3);
                doors.createDoor(false, 3);
                createItem();
                break;
            case "room1123":
                createItem();
                createItem();
                createItem();
                createItem();
                doors.createDoor(false, 0);
                doors.createDoor(false, 0);
                doors.createDoor(false, 0);
                break;
            case "pocketdimension":
                createItem();
                doors.createDoor(false, 0);
                doors.createDoor(false, 0);
                rng.bbRnd(0.8f, 0.8f);
                for (int i = 1; i <= 8; i++) {
                    if (i < 6)
                        rng.bbRnd(0.5f, 0.5f);
                }
                break;
            case "room2servers2":
                doors.createDoor(false, 0);
                doors.createDoor(false, 0);
                doors.createDoor(false, 0);
                createItem();
                rng.bbRand(0, 245);
                break;
            case "room2gw":
            case "room2gw_b":
                // ENDSHN, your code for these rooms is unreadable mess (i'm sorry)
                doors.createDoor(false, 0);
                doors.createDoor(false, 0);
                if (roomTemplate.name.equals("room2gw")) {
                    boolean bd_temp = (room2gwBrokenDoor && room2gw_x == x && room2gw_z == z);
                    if ((rng.bbRand(1, 2) == 1 && !room2gwBrokenDoor) || bd_temp) {
                        room2gwBrokenDoor = true;
                        room2gw_x = x;
                        room2gw_z = z;
                    }
                }
                break;
            case "room3gw":
                doors.createDoor(false, 0);
                doors.createDoor(false, 0);
                doors.createDoor(false, 0);
                doors.createDoor(false, 0);
                break;
            case "room2scps2":
                doors.createDoor(false, 0);
                doors.createDoor(false, 0);
                doors.createDoor(false, 0);
                createItem();
                createItem();
                createItem();
                createItem();
                break;
            case "medibay":
                createItem();
                createItem();
                createItem();
                doors.createDoor(false, 0);
                break;
            case "room2cpit":
                doors.createDoor(false, 2);
                createItem();
                break;
        }

        // Const MaxRoomLights% = 32
        for (int i = 0; i < Math.min(32, roomTemplate.lightsAmount); i++) {
            rng.bbRand(1, 360);
            rng.bbRand(1, 10);
        }

        // no rnd calls at CreateScreen, CreateWaypoint
    }

    public void calcExtents() {
        if (roomTemplate.disableOverlapCheck)
            return;

        extentsAngle = angle;
        extents = roomTemplate.extents.copyTransform(ROOM_SCALE, angle);
        minX = extents.minX + (float) x;
        minY = extents.minY;
        minZ = extents.minZ + (float) z;
        maxX = extents.maxX + (float) x;
        maxY = extents.maxY;
        maxZ = extents.maxZ + (float) z;

        if (minX > maxX) {
            float a = minX;
            minX = maxX;
            maxX = a;
        }
        if (minZ > maxZ) {
            float a = minZ;
            minZ = maxZ;
            maxZ = a;
        }

        minX += 0.05f;
        minY += 0.05f;
        minZ += 0.05f;
        maxX -= 0.05f;
        maxY -= 0.05f;
        maxZ -= 0.05f;
    }

    // I assume I haven't any need in vanilla extents after generating map,
    // so I mess up vanilla extents to find out real overlaps
    public void fixExtents() {
        if (extents == null)
            return;

        float extMinX = Math.min(extents.minX, extents.maxX);
        float extMaxX = Math.max(extents.minX, extents.maxX);
        float extMinZ = Math.min(extents.minZ, extents.maxZ);
        float extMaxZ = Math.max(extents.minZ, extents.maxZ);

        // shrink the extents slightly - we don't care if the overlap is smaller than the thickness of the walls
        minX = extMinX + 0.05f + (float) x;
        minZ = extMinZ + 0.05f + (float) z;
        maxX = extMaxX - 0.05f + (float) x;
        maxZ = extMaxZ - 0.05f + (float) z;
    }

    public void addOverlap(ScpcbRoom other) {
        String add = (int) (other.x / 8) + "-" + (int) (other.z / 8);
        if (overlaps == null)
            overlaps = add;
        else
            overlaps+= "," + add;
    }

    private void genForestGrid() {
        int gridSize = 10;
        int deviationChance = 40;
        int returnChance = 27;
        int branchChance = 65;
        int maxDeviationDistance = 3;
        int center = 5;
        int branchMaxLife = 4;
        int branchDieChance = 18;

        int door1pos, door2pos;
        int i, j;
        door1pos = rng.bbRand(3, 7);
        door2pos = rng.bbRand(3, 7);

        // weird 2dimension array declaration from original game
        int[] grid = new int[gridSize * gridSize + 11];

        // set the position of the concrete and doors
        grid[door1pos] = 3;
        grid[(gridSize - 1) * gridSize + door2pos] = 3;

        // generate the path
        int pathx = door2pos;
        int pathy = 1;
        int dir = 1;
        grid[((gridSize - 1 - pathy) * gridSize) + pathx] = 1;

        boolean deviated;

        while (pathy < gridSize - 4) {
            if (dir == 1) {
                // determine whether to go forward or to the side
                if (chance(deviationChance)) {
                    // pick a branch direction
                    dir = 2 * rng.bbRand(0, 1);
                    // make sure you have not passed max side distance
                    dir = turnIfDeviating(maxDeviationDistance, pathx, center, dir);
                    // VERY suspicious call here in original game - line 917
                    deviated = turnIfDeviatingBool(maxDeviationDistance, pathx, center, dir);
                    if (deviated)
                        grid[((gridSize - 1 - pathy) * gridSize) + pathx] = 1;
                    pathx = moveForward(dir, pathx, pathy, 0);
                    pathy = moveForward(dir, pathx, pathy, 1);
                }
            } else {
                // we are going to the side, so determine whether to keep going or go forward again
                dir = turnIfDeviating(maxDeviationDistance, pathx, center, dir);
                // VERY suspicious call here in original game - line 926
                deviated = turnIfDeviatingBool(maxDeviationDistance, pathx, center, dir);
                if (deviated || chance(returnChance))
                    dir = 1;

                pathx = moveForward(dir, pathx, pathy, 0);
                pathy = moveForward(dir, pathx, pathy, 1);
                // if we just started going forward go twice so as to avoid creating a potential 2x2 line
                if (dir == 1) {
                    grid[((gridSize - 1 - pathy) * gridSize) + pathx] = 1;
                    pathx = moveForward(dir, pathx, pathy, 0);
                    pathy = moveForward(dir, pathx, pathy, 1);
                }
            }

            // add our position to the grid
            grid[((gridSize - 1 - pathy) * gridSize) + pathx] = 1;
        }
        // finally, bring the path back to the door now that we have reached the end
        dir = 1;
        while (pathy < gridSize - 2) {
            pathx = moveForward(dir, pathx, pathy, 0);
            pathy = moveForward(dir, pathx, pathy, 1);
            grid[((gridSize - 1 - pathy) * gridSize) + pathx] = 1;
        }

        if (pathx != door1pos) {
            dir = 0;
            if (door1pos > pathx)
                dir = 2;
            while (pathx != door1pos) {
                pathx = moveForward(dir, pathx, pathy, 0);
                pathy = moveForward(dir, pathx, pathy, 1);
                grid[((gridSize - 1 - pathy) * gridSize) + pathx] = 1;
            }
        }

        //attempt to create new branches
        int newy, tempy, newx;
        int branchPos;
        newy = -3;  // used for counting off; branches will only be considered once every 4 units so as to avoid potentially too many branches
        while (newy < gridSize - 6) {
            newy += 4;
            tempy = newy;
            if (chance(branchChance)) {
                // create a branch at this spot
                // determine if on left or on right
                branchPos = 2 * rng.bbRand(0, 1);
                // get leftmost or rightmost path in this row
                int leftMost = gridSize - 1;
                int rightMost = 0;
                for (i = 0; i < gridSize; i++) {
                    if (grid[((gridSize - 1 - newy) * gridSize) + i] == 1) {
                        if (i < leftMost)
                            leftMost = i;
                        if (i > rightMost)
                            rightMost = i;
                    }
                }
                if (branchPos == 0)
                    newx = leftMost - 1;
                else
                    newx = rightMost + 1;
                // before creating a branch make sure it won't pass the border and there are no 1's above or below
                if (newx >= 0 && newx < gridSize &&
                        grid[((gridSize - 1 - tempy - 1) * gridSize) + newx] != 1 &&
                        grid[((gridSize - 1 - tempy + 1) * gridSize) + newx] != 1) {
                    grid[((gridSize - 1 - tempy) * gridSize) + newx] = -1;
                    if (branchPos == 0)
                        newx = leftMost - 2;
                    else
                        newx = rightMost + 2;
                    // before continuing the branch make sure it won't pass the border
                    if (newx >= 0 && newx < gridSize) {
                        grid[((gridSize - 1 - tempy) * gridSize) + newx] = -1;
                        i = 2;
                        while (i < branchMaxLife) {
                            i++;
                            if (chance(branchDieChance))
                                break;
                            if (rng.bbRand(0, 3) == 0) {
                                if (branchPos == 0)
                                    newx--;
                                else
                                    newx++;
                            } else
                                tempy++;

                            // before continuing the branch make sure it won't pass the border and there are no 1's above
                            if (newx < 0 || newx >= gridSize ||
                                    grid[((gridSize - 1 - tempy - 1) * gridSize) + newx] == 1)
                                break;

                            grid[((gridSize - 1 - tempy) * gridSize) + newx] = -1;
                            if (tempy >= gridSize - 2)
                                break;
                        }
                    }
                }
            }
        }

        // change branches from 4s to 1s (they were 4s so that they didn't accidently
        for (i = 0; i <= gridSize - 1; i++) {
            for (j = 0; j <= gridSize - 1; j++) {
                if (grid[(i * gridSize) + j] == -1)
                    grid[(i * gridSize) + j] = 1;
            }
        }

        // Function PlaceForest
        boolean[] itemPlaced = new boolean[4];
        for (int tx = 0; tx < gridSize; tx++) {
            for (int ty = 1; ty < gridSize - 1; ty++) {
                if (grid[ty * gridSize + tx] == 1) {
                    int tileType = 0;
                    boolean hasHorConnection = false;
                    boolean hasVertConnection = false;
                    if (tx + 1 < gridSize) {
                        tileType = grid[(ty * gridSize) + tx + 1] > 0 ? 1 : 0;
                        hasHorConnection = grid[(ty * gridSize) + tx + 1] > 0;
                    }
                    if (tx - 1 >= 0) {
                        tileType += grid[(ty * gridSize) + tx - 1] > 0 ? 1 : 0;
                        hasHorConnection = hasHorConnection || grid[(ty * gridSize) + tx - 1] > 0;
                    }
                    if (ty + 1 < gridSize) {
                        tileType += grid[((ty + 1) * gridSize) + tx] > 0 ? 1 : 0;
                        hasVertConnection = grid[((ty + 1) * gridSize) + tx] > 0;
                    }
                    if (ty - 1 >= 0) {
                        tileType += grid[((ty - 1) * gridSize) + tx] > 0 ? 1 : 0;
                        hasVertConnection = hasVertConnection || grid[((ty - 1) * gridSize) + tx] > 0;
                    }

                    if (tileType > 2)
                        tileType++;
                    else if (tileType == 2 && hasHorConnection && hasVertConnection)
                        tileType = ROOM2C;

                    if (tileType > 0) {

                        // place trees and other details
                        // only placed on spots where the value of the heightmap is above 100
                        BufferedImage img = hmap[tileType];
                        int width = img.getWidth();
                        for (int lx = 3; lx <= width - 2; lx++) {
                            for (int ly = 3; ly <= width - 2; ly++) {
                                int rgb = img.getRGB(lx, width - ly);
                                int red = (rgb & 0x00ff0000) >> 16;

                                if (red > rng.bbRand(100, 260)) {
                                    int roll = rng.bbRand(0, 7);
                                    if (roll == 0) {
                                        rng.bbRnd(1.0f, 1.0f);
                                        rng.bbRnd(0, 360.0f);
                                    } else {
                                        rng.bbRnd(0.25f, 0.4f);

                                        for (i = 0; i <= 3; i++) {
                                            rng.bbRnd(-20, 20);
                                        }

                                        rng.bbRnd(3.0f, 3.2f);
                                        rng.bbRnd(-5, 5);
                                        rng.bbRnd(0, 360.0f);
                                    }
                                }
                            }
                        }

                        // 2, 5, 8
                        if (ty % 3 == 2 && !itemPlaced[ty / 3]) {
                            itemPlaced[ty / 3] = true;
                            createItem();

                            grid[ty * gridSize + tx] = 255; // custom Sooslick stuff for painting webmap cells
                        }
                    }
                }
            }
        }

        StringBuilder sb = new StringBuilder();
        for (i = 0; i < gridSize; i++) {
            for (j = gridSize - 1; j >= 0; j--) {
                if (grid[(i * gridSize) + j] == 255)
                    sb.append("H");
                else if (grid[(i * gridSize) + j] != 0)
                    sb.append("X");
                else
                    sb.append(".");
            }
            sb.append("|");
        }
        rndInfo = "forest=" + sb;
    }

    private boolean chance(int prob) {
        return rng.bbRand(0, 100) <= prob;
    }

    private int turnIfDeviating(int maxDeviationDistance, int pathx, int center, int dir) {
        // check if deviating and return the answer. if deviating, turn around
        int currDeviation = center - pathx;
        if ((dir == 0 && currDeviation >= maxDeviationDistance) || (dir == 2 && currDeviation <= -maxDeviationDistance)) {
            dir = (dir + 2) % 4;
        }
        return dir;
    }

    private boolean turnIfDeviatingBool(int maxDeviationDistance, int pathx, int center, int dir) {
        // check if deviating and return the answer. if deviating, turn around
        int currDeviation = center - pathx;
        return (dir == 0 && currDeviation >= maxDeviationDistance) || (dir == 2 && currDeviation <= -maxDeviationDistance);
    }

    private int moveForward(int dir, int pathx, int pathy, int rv) {
        // move 1 unit along the grid in the designated direction
        if (dir == 1) {
            if (rv == 0)
                return pathx;
            else
                return pathy + 1;
        }
        if (rv == 0)
            return pathx - 1 + dir;
        else
            return pathy;
    }

    protected void createItem() {
        rng.bbRand(1, 360); // just rotation ._.
    }

    public String toString() {
        return roomTemplate.name + " at " + x + "," + z;
    }
}
