package eg.smartmanager.manager;

/**
 * The QR attempt, which needs the whole picture rather than a band.
 *
 * A QR card carries its code coarsely, so a smaller copy is enough - and a
 * smaller picture is what keeps the preview's frame rate. This runs only after
 * the barcode bands found nothing.
 */
final class CardQr {

    private static final int LONG_SIDE = 900;

    private CardQr() {
    }

    static String scan(byte[] frame, int width, int height) {
        byte[] picture = frame;
        int w = width;
        int h = height;
        int longSide = Math.max(w, h);
        if (longSide > LONG_SIDE) {
            int factor = (longSide + LONG_SIDE - 1) / LONG_SIDE;
            picture = CardBands.shrink(picture, w, h, factor);
            w = w / factor;
            h = h / factor;
        }
        return CardReaders.qr(picture, w, h);
    }
}
