package eg.smartmanager.manager;

import com.google.zxing.BarcodeFormat;
import com.google.zxing.BinaryBitmap;
import com.google.zxing.DecodeHintType;
import com.google.zxing.MultiFormatReader;
import com.google.zxing.PlanarYUVLuminanceSource;
import com.google.zxing.Result;
import com.google.zxing.common.GlobalHistogramBinarizer;
import com.google.zxing.common.HybridBinarizer;

import java.util.EnumMap;
import java.util.EnumSet;
import java.util.Map;

/**
 * Turns one camera frame into a card code.
 *
 * The decoding itself is ZXing core (com.google.zxing:core, Apache-2.0) - the
 * same library Android scanner apps are built on. This class only decides
 * <em>what</em> to hand it. The center prints QR cards now (see center/qr.py),
 * and the cards already in the students' hands carry the old Code 128 barcode
 * (center/barcode.py), so both are read: Code 128 first, because that is the
 * cheap path and the old cards must keep working, then QR.
 *
 * A Code 39 label or a random square in the room is still not a card: only
 * those two symbologies are accepted.
 *
 * A camera frame arrives sideways: the sensor is mounted rotated against the
 * screen, so a card held flat in front of the phone has its barcode strip
 * running up and down the raw buffer. Instead of decoding the whole frame four
 * times over - which cost a second per frame on a desktop JVM, and several
 * seconds on a phone, so the preview stalled and nothing was ever read - this
 * copies only the middle band of the frame, already turned the right way up,
 * and gives ZXing one chance per band. {@link #decode(byte[], int, int, int)}
 * takes the rotation the camera reports so the first attempt is the right one.
 *
 * Deliberately plain Java - no Android types - so the same code runs in the
 * desktop tests in manager-app/test.
 */
public final class CardDecoder {

    /** Frames with a longer side than this are averaged down first: less work, still enough detail. */
    private static final int MAX_LONG_SIDE = 1400;

    /**
     * Bands to try, as a share of the upright frame's height, centred, in order.
     * The first is the guide box on the scan screen, the second covers a card held
     * a little high or low, and the last is the whole picture - so a card anywhere
     * in the frame the user can see is read, not just one in the middle.
     */
    private static final double[] BANDS = {0.34, 0.60, 1.0};

    /** Bands are never thinner than this, so a small frame is read whole. */
    private static final int MIN_BAND_HEIGHT = 32;

    /** One configured reader per thread: ZXing keeps the hints between calls. */
    private static final ThreadLocal<MultiFormatReader> READER = new ThreadLocal<MultiFormatReader>() {
        @Override
        protected MultiFormatReader initialValue() {
            MultiFormatReader reader = new MultiFormatReader();
            Map<DecodeHintType, Object> hints =
                    new EnumMap<DecodeHintType, Object>(DecodeHintType.class);
            hints.put(DecodeHintType.POSSIBLE_FORMATS, EnumSet.of(BarcodeFormat.CODE_128));
            hints.put(DecodeHintType.TRY_HARDER, Boolean.TRUE);
            reader.setHints(hints);
            return reader;
        }
    };

    /** QR only, and only ever pointed at a whole frame: a QR card needs the picture. */
    private static final ThreadLocal<MultiFormatReader> QR_READER = new ThreadLocal<MultiFormatReader>() {
        @Override
        protected MultiFormatReader initialValue() {
            MultiFormatReader reader = new MultiFormatReader();
            Map<DecodeHintType, Object> hints =
                    new EnumMap<DecodeHintType, Object>(DecodeHintType.class);
            hints.put(DecodeHintType.POSSIBLE_FORMATS, EnumSet.of(BarcodeFormat.QR_CODE));
            hints.put(DecodeHintType.TRY_HARDER, Boolean.TRUE);
            reader.setHints(hints);
            return reader;
        }
    };

    /**
     * QR is tried on a smaller copy than the barcode bands: a card's code is
     * coarse, and a smaller picture keeps the frame rate the preview needs.
     */
    private static final int QR_LONG_SIDE = 900;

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
            frame = shrink(frame, w, h, factor);
            w = w / factor;
            h = h / factor;
        }

        int first = ((rotationDegrees % 360) + 360) % 360 / 90;
        for (int turn = 0; turn < 4; turn++) {
            String code = scan(frame, w, h, ((first + turn) % 4) * 90);
            if (code != null) {
                return code;
            }
        }
        // No barcode anywhere: a QR card, which needs the whole picture rather
        // than a band. ZXing finds a QR at any rotation, so one try is enough.
        return scanQr(frame, w, h);
    }

    private static String scanQr(byte[] frame, int width, int height) {
        byte[] picture = frame;
        int w = width;
        int h = height;
        int longSide = Math.max(w, h);
        if (longSide > QR_LONG_SIDE) {
            int factor = (longSide + QR_LONG_SIDE - 1) / QR_LONG_SIDE;
            picture = shrink(picture, w, h, factor);
            w = w / factor;
            h = h / factor;
        }
        MultiFormatReader reader = QR_READER.get();
        PlanarYUVLuminanceSource source =
                new PlanarYUVLuminanceSource(picture, w, h, 0, 0, w, h, false);
        String text = read(reader, new BinaryBitmap(new HybridBinarizer(source)));
        if (text == null) {
            text = read(reader, new BinaryBitmap(new GlobalHistogramBinarizer(source)));
        }
        return text;
    }

    private static String scan(byte[] luma, int width, int height, int rotation) {
        int uprightWidth = rotation % 180 == 0 ? width : height;
        int uprightHeight = rotation % 180 == 0 ? height : width;

        for (int i = 0; i < BANDS.length; i++) {
            int bandHeight = Math.max(MIN_BAND_HEIGHT, (int) Math.round(uprightHeight * BANDS[i]));
            if (bandHeight > uprightHeight) {
                bandHeight = uprightHeight;
            }
            int top = (uprightHeight - bandHeight) / 2;
            byte[] band = uprightBand(luma, width, height, rotation, top, bandHeight);
            String code = read(band, uprightWidth, bandHeight);
            if (code != null) {
                return code;
            }
        }
        return null;
    }

    private static String read(byte[] luma, int width, int height) {
        MultiFormatReader reader = READER.get();
        PlanarYUVLuminanceSource source =
                new PlanarYUVLuminanceSource(luma, width, height, 0, 0, width, height, false);
        String text = read(reader, new BinaryBitmap(new HybridBinarizer(source)));
        if (text == null) {
            // Uneven light across the card (a window behind it, a desk lamp) needs the
            // plain threshold instead of the local one.
            text = read(reader, new BinaryBitmap(new GlobalHistogramBinarizer(source)));
        }
        return text;
    }

    private static String read(MultiFormatReader reader, BinaryBitmap bitmap) {
        try {
            Result result = reader.decodeWithState(bitmap);
            if (result == null) {
                return null;
            }
            String text = result.getText();
            return text == null || text.length() == 0 ? null : text;
        } catch (Exception notFound) {
            return null;                      // the usual case: no barcode in this band
        }
    }

    /**
     * Copies one horizontal band of the frame, already turned upright, so the
     * decoder never has to rotate or rescan a whole frame.
     */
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
    private static byte[] shrink(byte[] src, int width, int height, int factor) {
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
