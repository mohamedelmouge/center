import com.google.zxing.BarcodeFormat;
import com.google.zxing.common.BitMatrix;
import com.google.zxing.oned.Code128Writer;
import com.google.zxing.oned.Code39Writer;
import com.google.zxing.qrcode.QRCodeWriter;

import eg.smartmanager.manager.CardDecoder;

import java.io.IOException;
import java.io.InputStream;
import java.nio.file.DirectoryStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.ArrayList;
import java.util.List;
import java.util.Random;

/**
 * Runs the app's own decoder (CardDecoder, the class ScanActivity calls) over
 * frames built from the center's real card renderer and over degraded synthetic
 * frames. Plain JVM: no phone needed.
 *
 *   java -cp <zxing core>:. ScanDecodeTest build/test-cards
 */
public final class ScanDecodeTest {

    private static int passed;
    private static int readAnyway;
    private static int failed;
    private static final List<String> failures = new ArrayList<String>();

    public static void main(String[] args) throws Exception {
        Path dir = Paths.get(args.length > 0 ? args[0] : "build/test-cards");

        System.out.println("== frames from center/barcode.py (the printed cards)");
        List<Path> frames = new ArrayList<Path>();
        DirectoryStream<Path> stream = Files.newDirectoryStream(dir, "*.gray");
        for (Path path : stream) {
            frames.add(path);
        }
        stream.close();
        java.util.Collections.sort(frames);
        for (Path path : frames) {
            String name = path.getFileName().toString();
            String expected = name.substring(0, name.lastIndexOf('_'));
            Frame frame = readGray(path);
            String got = CardDecoder.decode(frame.luma, frame.width, frame.height);
            if (isHardCase(name)) {
                // Beyond what the scanner is for (card across the room, very soft
                // frame). Reported, but a miss here is not a defect.
                report(name, expected, got);
            } else {
                check(name, expected, got);
            }
        }

        System.out.println("== synthetic Code 128, four orientations and heavy degradation");
        for (String text : new String[]{"1001", "1002", "1014", "10014", "S-1002"}) {
            byte[] upright = barcode(text, 420, 130);
            int w = 420;
            int h = 130;
            check("synthetic " + text + " upright", text, CardDecoder.decode(upright, w, h));
            byte[] turned = rotate(upright, w, h, 1);
            check("synthetic " + text + " turned 90", text, CardDecoder.decode(turned, h, w));
            byte[] upside = rotate(upright, w, h, 2);
            check("synthetic " + text + " upside down", text, CardDecoder.decode(upside, w, h));
            byte[] side = rotate(upright, w, h, 3);
            check("synthetic " + text + " turned 270", text, CardDecoder.decode(side, h, w));
            byte[] soft = degrade(barcode(text, 900, 300), 900, 300, 2, 15, 5);
            check("synthetic " + text + " soft frame", text, CardDecoder.decode(soft, 900, 300));
            byte[] harsh = degrade(barcode(text, 900, 300), 900, 300, 3, 26, 5);
            report("synthetic " + text + " very soft frame", text, CardDecoder.decode(harsh, 900, 300));
        }

        System.out.println("== QR cards (what the center prints now)");
        for (String text : new String[]{"1001", "1001#G3", "2048#M2"}) {
            byte[] qr = otherSymbol(new QRCodeWriter(), text);
            check("QR " + text + " upright", text, CardDecoder.decode(qr, 320, 320));
            byte[] qrTurned = rotate(qr, 320, 320, 1);
            check("QR " + text + " turned 90", text, CardDecoder.decode(qrTurned, 320, 320));
            byte[] qrSmall = paste(new QRCodeWriter().encode(text, BarcodeFormat.QR_CODE, 120, 120), 320, 320);
            check("QR " + text + " small on a wide frame", text, CardDecoder.decode(qrSmall, 320, 320));
        }

        System.out.println("== must stay silent (no false attendance)");
        check("blank frame", null, CardDecoder.decode(white(640, 480), 640, 480));
        check("random noise", null, CardDecoder.decode(noise(640, 480, 3), 640, 480));
        byte[] code39 = otherSymbol(new Code39Writer(), "1001");
        check("Code 39 is not a card", null, CardDecoder.decode(code39, 320, 120));

        System.out.println("== the sensor frame the app really decodes (1280x960, card sideways)");
        List<Path> sensorFrames = new ArrayList<Path>();
        for (Path path : frames) {
            if (path.getFileName().toString().endsWith("_phone.gray")) {
                sensorFrames.add(path);
            }
        }
        for (Path path : sensorFrames) {
            String name = path.getFileName().toString();
            Frame frame = readGray(path);
            check(name + " with the camera's own rotation", expectedOf(name),
                    CardDecoder.decode(frame.luma, frame.width, frame.height, 90));
        }

        System.out.println("== frame budget: the scanner has to keep up with the camera");
        // Warm the JVM first: a cold start is not what the phone sees.
        for (int pass = 0; pass < 2; pass++) {
            for (Path path : sensorFrames) {
                Frame frame = readGray(path);
                CardDecoder.decode(frame.luma, frame.width, frame.height, 90);
            }
        }
        long total = 0;
        for (Path path : sensorFrames) {
            Frame frame = readGray(path);
            long start = System.nanoTime();
            CardDecoder.decode(frame.luma, frame.width, frame.height, 90);
            total += System.nanoTime() - start;
        }
        double mean = sensorFrames.isEmpty() ? 0 : total / 1e6 / sensorFrames.size();
        System.out.printf("  mean %.1f ms per 1280x960 frame%n", mean);
        budget("a sensor frame is read in under 60 ms", mean < 60, String.format("%.1f ms", mean));

        double worst = 0;
        String worstName = "";
        for (Path path : frames) {
            Frame frame = readGray(path);
            long start = System.nanoTime();
            CardDecoder.decode(frame.luma, frame.width, frame.height);
            double took = (System.nanoTime() - start) / 1e6;
            if (took > worst) {
                worst = took;
                worstName = path.getFileName().toString();
            }
        }
        System.out.printf("  slowest frame %.1f ms (%s)%n", worst, worstName);
        budget("no single frame takes over 400 ms", worst < 400, String.format("%.1f ms", worst));

        System.out.println();
        System.out.println("required checks: passed " + passed + ", failed " + failed);
        System.out.println("hard cases read anyway: " + readAnyway);
        for (String failure : failures) {
            System.out.println("  FAIL " + failure);
        }
        System.exit(failed == 0 ? 0 : 1);
    }

    // ------------------------------------------------------------------ frames

    private static final class Frame {
        byte[] luma;
        int width;
        int height;
    }

    private static Frame readGray(Path path) throws IOException {
        InputStream in = Files.newInputStream(path);
        try {
            StringBuilder header = new StringBuilder();
            int c;
            while ((c = in.read()) != -1 && c != '\n') {
                header.append((char) c);
            }
            String[] parts = header.toString().trim().split("\\s+");
            Frame frame = new Frame();
            frame.width = Integer.parseInt(parts[0]);
            frame.height = Integer.parseInt(parts[1]);
            frame.luma = new byte[frame.width * frame.height];
            int read = 0;
            while (read < frame.luma.length) {
                int got = in.read(frame.luma, read, frame.luma.length - read);
                if (got < 0) {
                    break;
                }
                read += got;
            }
            if (read != frame.luma.length) {
                throw new IOException("short frame " + path);
            }
            return frame;
        } finally {
            in.close();
        }
    }

    /** A barcode as luminance: black bars on white, with a quiet zone around it. */
    private static byte[] barcode(String text, int width, int height) throws Exception {
        BitMatrix matrix = new Code128Writer().encode(text, BarcodeFormat.CODE_128, width - 80, height - 60);
        return paste(matrix, width, height);
    }

    private static byte[] otherSymbol(Object writer, String text) throws Exception {
        BitMatrix matrix;
        if (writer instanceof QRCodeWriter) {
            matrix = ((QRCodeWriter) writer).encode(text, BarcodeFormat.QR_CODE, 240, 240);
            return paste(matrix, 320, 320);
        }
        matrix = ((Code39Writer) writer).encode(text, BarcodeFormat.CODE_39, 240, 60);
        return paste(matrix, 320, 120);
    }

    private static byte[] paste(BitMatrix matrix, int width, int height) {
        byte[] out = white(width, height);
        int left = (width - matrix.getWidth()) / 2;
        int top = (height - matrix.getHeight()) / 2;
        for (int y = 0; y < matrix.getHeight(); y++) {
            for (int x = 0; x < matrix.getWidth(); x++) {
                int px = left + x;
                int py = top + y;
                if (px >= 0 && py >= 0 && px < width && py < height && matrix.get(x, y)) {
                    out[py * width + px] = 16;
                }
            }
        }
        return out;
    }

    private static byte[] white(int width, int height) {
        byte[] out = new byte[width * height];
        for (int i = 0; i < out.length; i++) {
            out[i] = (byte) 255;
        }
        return out;
    }

    private static byte[] noise(int width, int height, long seed) {
        Random random = new Random(seed);
        byte[] out = new byte[width * height];
        random.nextBytes(out);
        return out;
    }

    /** Box blur plus grain: a hand-held frame rather than a flat scan. */
    private static byte[] degrade(byte[] src, int width, int height, int radius, int grain, long seed) {
        byte[] blurred = new byte[src.length];
        for (int y = 0; y < height; y++) {
            for (int x = 0; x < width; x++) {
                int sum = 0;
                int count = 0;
                for (int dy = -radius; dy <= radius; dy++) {
                    int py = Math.min(height - 1, Math.max(0, y + dy));
                    for (int dx = -radius; dx <= radius; dx++) {
                        int px = Math.min(width - 1, Math.max(0, x + dx));
                        sum += src[py * width + px] & 0xff;
                        count++;
                    }
                }
                blurred[y * width + x] = (byte) (sum / count);
            }
        }
        Random random = new Random(seed);
        for (int i = 0; i < blurred.length; i++) {
            int value = (blurred[i] & 0xff) + random.nextInt(grain * 2 + 1) - grain;
            blurred[i] = (byte) Math.max(0, Math.min(255, value));
        }
        return blurred;
    }

    private static byte[] rotate(byte[] src, int width, int height, int quarters) {
        byte[] current = src;
        int w = width;
        int h = height;
        for (int q = 0; q < quarters; q++) {
            byte[] out = new byte[current.length];
            for (int y = 0; y < w; y++) {
                for (int x = 0; x < h; x++) {
                    out[y * h + x] = current[(h - 1 - x) * w + y];
                }
            }
            current = out;
            int swap = w;
            w = h;
            h = swap;
        }
        return current;
    }

    // ------------------------------------------------------------------ report

    private static String expectedOf(String name) {
        return name.substring(0, name.lastIndexOf('_'));
    }

    /** A budget check: the scanner has to stay inside a frame time, not just read correctly. */
    private static void budget(String label, boolean ok, String detail) {
        if (ok) {
            passed++;
            System.out.println("  ok   " + label + " (" + detail + ")");
        } else {
            failed++;
            failures.add(label + " (" + detail + ")");
            System.out.println("  FAIL " + label + " (" + detail + ")");
        }
    }

    private static boolean isHardCase(String name) {
        return name.endsWith("_small.gray") || name.endsWith("_far.gray") || name.endsWith("_blurry.gray");
    }

    /** A hard case: printed for the record, never counted as a failure. */
    private static void report(String name, String expected, String actual) {
        boolean ok = expected == null ? actual == null : expected.equals(actual);
        System.out.println("  info " + (ok ? "read" : "missed") + "  " + name
                + (ok ? " -> " + actual : " (outside the scanner's range)"));
        if (ok) {
            readAnyway++;
        }
    }

    private static void check(String name, String expected, String actual) {
        if (expected == null ? actual == null : expected.equals(actual)) {
            passed++;
            System.out.println("  ok   " + name + " -> " + (actual == null ? "(nothing)" : actual));
        } else {
            failed++;
            String line = name + ": expected " + expected + ", got " + actual;
            failures.add(line);
            System.out.println("  FAIL " + line);
        }
    }
}
