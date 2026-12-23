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
 * The ZXing readers, configured once per thread.
 *
 * The decoding is ZXing core (com.google.zxing:core, Apache-2.0). Only two
 * symbologies are accepted: Code 128, because the cards already in the
 * students' hands carry it, and QR, because the center prints QR cards now. A
 * Code 39 label or a random square in the room is still not a card.
 */
final class CardReaders {

    private CardReaders() {
    }

    /** One configured reader per thread: ZXing keeps the hints between calls. */
    private static final ThreadLocal<MultiFormatReader> BARCODE = new ThreadLocal<MultiFormatReader>() {
        @Override
        protected MultiFormatReader initialValue() {
            return configured(EnumSet.of(BarcodeFormat.CODE_128));
        }
    };

    private static final ThreadLocal<MultiFormatReader> QR = new ThreadLocal<MultiFormatReader>() {
        @Override
        protected MultiFormatReader initialValue() {
            return configured(EnumSet.of(BarcodeFormat.QR_CODE));
        }
    };

    private static MultiFormatReader configured(EnumSet<BarcodeFormat> formats) {
        MultiFormatReader reader = new MultiFormatReader();
        Map<DecodeHintType, Object> hints = new EnumMap<DecodeHintType, Object>(DecodeHintType.class);
        hints.put(DecodeHintType.POSSIBLE_FORMATS, formats);
        hints.put(DecodeHintType.TRY_HARDER, Boolean.TRUE);
        reader.setHints(hints);
        return reader;
    }

    /**
     * A Code 128 strip anywhere in this picture.
     *
     * Uneven light across the card (a window behind it, a desk lamp) defeats the
     * local threshold, so the plain one is tried second.
     */
    static String barcode(byte[] luma, int width, int height) {
        PlanarYUVLuminanceSource source =
                new PlanarYUVLuminanceSource(luma, width, height, 0, 0, width, height, false);
        MultiFormatReader reader = BARCODE.get();
        String text = read(reader, new BinaryBitmap(new HybridBinarizer(source)));
        if (text == null) {
            text = read(reader, new BinaryBitmap(new GlobalHistogramBinarizer(source)));
        }
        return text;
    }

    /** A QR code anywhere in this picture; ZXing finds it at any rotation. */
    static String qr(byte[] picture, int width, int height) {
        PlanarYUVLuminanceSource source =
                new PlanarYUVLuminanceSource(picture, width, height, 0, 0, width, height, false);
        MultiFormatReader reader = QR.get();
        String text = read(reader, new BinaryBitmap(new HybridBinarizer(source)));
        if (text == null) {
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
}
