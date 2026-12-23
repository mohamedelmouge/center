package eg.smartmanager.manager;

/**
 * Turns one camera frame into a card code.
 *
 * The work is split three ways: {@link CardBands} copies the bands of the frame
 * upright and reads them as Code 128, {@link CardQr} looks for a QR code in the
 * whole picture, and {@link CardReaders} owns the ZXing readers themselves.
 * This class is the order they are tried in, and nothing else.
 *
 * Deliberately plain Java - no Android types - so the same code runs in the
 * desktop tests in manager-app/test.
 */
public final class CardDecoder {

    /** Frames with a longer side than this are averaged down first: less work, still enough detail. */
    private static final int MAX_LONG_SIDE = 1400;

    private CardDecoder() {
    }

    /**
     * @return the decoded text, or null when this frame holds no readable card.
     * Tries all four orientations, so a frame of unknown orientation still reads.
     */
    public static String decode(byte[] luma, int width, int height) {
        return decode(luma, width, height, 0);
    }

    /**
     * @param rotationDegrees clockwise rotation that makes the frame upright on
     *                        screen - {@code CameraCharacteristics.SENSOR_ORIENTATION}
     *                        on a phone held in its natural orientation. Tried first;
     *                        the other three follow only if it reads nothing.
     * @return the decoded text, or null when this frame holds no readable card.
     */
    public static String decode(byte[] luma, int width, int height, int rotationDegrees) {
        if (luma == null || width < 8 || height < 8 || luma.length < width * height) {
            return null;
        }

        byte[] frame = luma;
        int w = width;
        int h = height;
        int longSide = Math.max(w, h);
        if (longSide > MAX_LONG_SIDE) {
            int factor = (longSide + MAX_LONG_SIDE - 1) / MAX_LONG_SIDE;
            frame = CardBands.shrink(frame, w, h, factor);
            w = w / factor;
            h = h / factor;
        }

        int first = ((rotationDegrees % 360) + 360) % 360 / 90;
        for (int turn = 0; turn < 4; turn++) {
            String code = CardBands.scan(frame, w, h, ((first + turn) % 4) * 90);
            if (code != null) {
                return code;
            }
        }
        // No barcode anywhere: a QR card, which needs the whole picture.
        return CardQr.scan(frame, w, h);
    }
}
