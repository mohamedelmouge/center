package eg.smartmanager.manager;

/**
 * The middle bands of a frame, already turned upright.
 *
 * A camera frame arrives sideways: the sensor is mounted rotated against the
 * screen, so a card held flat in front of the phone has its barcode strip
 * running up and down the raw buffer. Decoding the whole frame four times over
 * cost a second per frame on a desktop JVM and several seconds on a phone, so
 * the preview stalled and nothing was ever read. This copies only a band,
 * already the right way up, and gives ZXing one chance per band.
 */
final class CardBands {

    /**
     * Bands to try, as a share of the upright frame's height, centred, in order.
     * The first is the guide box on the scan screen, the second covers a card held
     * a little high or low, and the last is the whole picture - so a card anywhere
     * in the frame the user can see is read, not just one in the middle.
     */
    private static final double[] BANDS = {0.34, 0.60, 1.0};

    /** Bands are never thinner than this, so a small frame is read whole. */
    private static final int MIN_BAND_HEIGHT = 32;

    private CardBands() {
    }

    /** @return the code in this orientation of the frame, or null. */
    static String scan(byte[] luma, int width, int height, int rotation) {
        int uprightWidth = rotation % 180 == 0 ? width : height;
        int uprightHeight = rotation % 180 == 0 ? height : width;

        for (int i = 0; i < BANDS.length; i++) {
            int bandHeight = Math.max(MIN_BAND_HEIGHT, (int) Math.round(uprightHeight * BANDS[i]));
            if (bandHeight > uprightHeight) {
                bandHeight = uprightHeight;
            }
            int top = (uprightHeight - bandHeight) / 2;
            byte[] band = uprightBand(luma, width, height, rotation, top, bandHeight);
            String code = CardReaders.barcode(band, uprightWidth, bandHeight);
            if (code != null) {
                return code;
            }
        }
        return null;
    }

    /** Copies one horizontal band, already turned upright. */
    private static byte[] uprightBand(byte[] src, int width, int height,
                                      int rotation, int top, int bandHeight) {
        int uprightWidth = rotation % 180 == 0 ? width : height;
        byte[] out = new byte[uprightWidth * bandHeight];

        if (rotation == 0) {
            System.arraycopy(src, top * width, out, 0, out.length);
            return out;
        }
        if (rotation == 180) {
            for (int y = 0; y < bandHeight; y++) {
                int srcRow = (height - 1 - (top + y)) * width;
                int dstRow = y * uprightWidth;
                for (int x = 0; x < uprightWidth; x++) {
                    out[dstRow + x] = src[srcRow + (width - 1 - x)];
                }
            }
            return out;
        }
        if (rotation == 90) {
            // dst(x, y) = src(y, height - 1 - x)
            for (int y = 0; y < bandHeight; y++) {
                int dstRow = y * uprightWidth;
                int column = top + y;
                for (int x = 0; x < uprightWidth; x++) {
                    out[dstRow + x] = src[(height - 1 - x) * width + column];
                }
            }
            return out;
        }
        // 270: dst(x, y) = src(width - 1 - y, x)
        for (int y = 0; y < bandHeight; y++) {
            int dstRow = y * uprightWidth;
            int column = width - 1 - (top + y);
            for (int x = 0; x < uprightWidth; x++) {
                out[dstRow + x] = src[x * width + column];
            }
        }
        return out;
    }

    /** Integer box average, `factor` by `factor`. */
    static byte[] shrink(byte[] src, int width, int height, int factor) {
        int nw = width / factor;
        int nh = height / factor;
        byte[] out = new byte[nw * nh];
        int area = factor * factor;
        for (int y = 0; y < nh; y++) {
            for (int x = 0; x < nw; x++) {
                int sum = 0;
                for (int dy = 0; dy < factor; dy++) {
                    int base = (y * factor + dy) * width + x * factor;
                    for (int dx = 0; dx < factor; dx++) {
                        sum += src[base + dx] & 0xff;
                    }
                }
                out[y * nw + x] = (byte) (sum / area);
            }
        }
        return out;
    }
}
