package eg.smartmanager.manager;

import android.hardware.camera2.CameraAccessException;
import android.hardware.camera2.CameraCharacteristics;
import android.hardware.camera2.CameraManager;
import android.hardware.camera2.CaptureRequest;
import android.hardware.camera2.params.StreamConfigurationMap;
import android.util.Range;
import android.util.Size;
import android.view.Surface;

import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.List;

/**
 * The questions about a camera that are just arithmetic.
 *
 * Kept apart from the camera itself so the scanning screen stays about the
 * screen, and so a size or a frame rate can be reasoned about without a phone
 * in hand.
 */
final class CameraSizes {

    private CameraSizes() {
    }

    /** The back camera, or the first one the phone lists. */
    static String backCameraId(CameraManager manager) throws CameraAccessException {
        String fallback = null;
        for (String id : manager.getCameraIdList()) {
            CameraCharacteristics characteristics = manager.getCameraCharacteristics(id);
            Integer facing = characteristics.get(CameraCharacteristics.LENS_FACING);
            if (facing != null && facing == CameraCharacteristics.LENS_FACING_BACK) {
                return id;
            }
            if (fallback == null) {
                fallback = id;
            }
        }
        return fallback;
    }

    /** The closest sensible size to the shape of the view, never above 1920 wide. */
    static Size pickSize(Size[] sizes, int targetWidth, int targetHeight, int fallbackWidth) {
        if (sizes == null || sizes.length == 0) {
            return new Size(fallbackWidth, fallbackWidth * 3 / 4);
        }
        final double wanted = (double) targetWidth / Math.max(1, targetHeight);
        List<Size> sorted = new ArrayList<Size>();
        Collections.addAll(sorted, sizes);
        Collections.sort(sorted, new Comparator<Size>() {
            @Override
            public int compare(Size a, Size b) {
                return Long.compare((long) a.getWidth() * a.getHeight(),
                        (long) b.getWidth() * b.getHeight());
            }
        });
        Size best = sorted.get(sorted.size() - 1);
        double bestScore = Double.MAX_VALUE;
        for (Size size : sorted) {
            if (size.getWidth() > 1920) {
                continue;
            }
            double score = Math.abs((double) size.getWidth() / size.getHeight() - wanted)
                    + Math.abs(size.getWidth() - targetWidth) / 4000.0;
            if (score < bestScore) {
                bestScore = score;
                best = size;
            }
        }
        return best;
    }

    /** True when the phone can lock exposure to 50 Hz mains light. */
    static boolean supports50Hz(CameraCharacteristics characteristics) {
        int[] modes = characteristics.get(CameraCharacteristics.CONTROL_AE_AVAILABLE_ANTIBANDING_MODES);
        if (modes == null) {
            return false;
        }
        for (int mode : modes) {
            if (mode == CaptureRequest.CONTROL_AE_ANTIBANDING_MODE_50HZ) {
                return true;
            }
        }
        return false;
    }

    /**
     * A steady 30 fps if the phone offers one. A range that lets the camera drop to
     * 15 fps makes the preview visibly stutter, so a high lower bound wins.
     */
    static Range<Integer> pickFrameRate(CameraCharacteristics characteristics) {
        Range<Integer>[] ranges =
                characteristics.get(CameraCharacteristics.CONTROL_AE_AVAILABLE_TARGET_FPS_RANGES);
        if (ranges == null || ranges.length == 0) {
            return null;
        }
        Range<Integer> best = null;
        for (Range<Integer> range : ranges) {
            if (range.getLower() == 30 && range.getUpper() == 30) {
                return range;
            }
            if (range.getLower() >= 24 && range.getUpper() >= 30
                    && (best == null || range.getLower() > best.getLower())) {
                best = range;
            }
        }
        return best;
    }

    /** The clockwise turn from the sensor's own orientation to the screen's. */
    static int rotationHint(CameraCharacteristics characteristics, int displayRotation) {
        Integer sensor = characteristics.get(CameraCharacteristics.SENSOR_ORIENTATION);
        if (sensor == null) {
            return 90;                        // the usual back camera
        }
        int display;
        switch (displayRotation) {
            case Surface.ROTATION_90:
                display = 90;
                break;
            case Surface.ROTATION_180:
                display = 180;
                break;
            case Surface.ROTATION_270:
                display = 270;
                break;
            default:
                display = 0;
                break;
        }
        Integer facing = characteristics.get(CameraCharacteristics.LENS_FACING);
        boolean front = facing != null && facing == CameraCharacteristics.LENS_FACING_FRONT;
        return front ? (sensor + display) % 360 : ((sensor - display) + 360) % 360;
    }

    /** Null-safe check that the camera reports a stream map at all. */
    static StreamConfigurationMap streamMap(CameraCharacteristics characteristics) {
        return characteristics.get(CameraCharacteristics.SCALER_STREAM_CONFIGURATION_MAP);
    }
}
