package ru.sooslick.scpcb.map;

public class MeshExtents {
    public float minX, minY, minZ;
    public float maxX, maxY, maxZ;

    public MeshExtents(float minX, float minY, float minZ, float maxX, float maxY, float maxZ) {
        this.minX = minX;
        this.minY = minY;
        this.minZ = minZ;
        this.maxX = maxX;
        this.maxY = maxY;
        this.maxZ = maxZ;
    }

    public MeshExtents rotate(int angle) {
        angle%= 360;
        float rads = (float) Math.toRadians(angle);
        float cos = (float) Math.cos(rads);
        float sin = (float) Math.sin(rads);

        float xr = minX * cos - minZ * sin;
        float zr = minX * sin + minZ * cos;
        minX = xr;
        minZ = zr;

        xr = maxX * cos - maxZ * sin;
        zr = maxX * sin + maxZ * cos;
        maxX = xr;
        maxZ = zr;

        // fix inverted Min/Max values
//        if (minX > maxX) {
//            double a = minX;
//            minX = maxX;
//            maxX = a;
//        }
//        if (minZ > maxZ) {
//            double a = minZ;
//            minZ = maxZ;
//            maxZ = a;
//        }

        return this;
    }

    public MeshExtents scale(float scale) {
        minX*= scale;
        minY*= scale;
        minZ*= scale;
        maxX*= scale;
        maxY*= scale;
        maxZ*= scale;

        return this;
    }

    public MeshExtents copyTransform(float scale, int angle) {
        return new MeshExtents(minX, minY, minZ, maxX, maxY, maxZ)
                .scale(scale)
                .rotate(angle);
    }

    public String toString() {
        return String.format("%s, %s, %s / %s, %s, %s",
                minX, minY, minZ,
                maxX, maxY, maxZ);
    }
}
