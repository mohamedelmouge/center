package eg.smartmanager.manager;

import android.hardware.camera2.CameraAccessException;
import android.hardware.camera2.CameraCaptureSession;
import android.hardware.camera2.CameraDevice;
import android.hardware.camera2.CaptureRequest;
import android.hardware.camera2.CaptureResult;
import android.hardware.camera2.TotalCaptureResult;
import android.os.Handler;
import android.view.Surface;

/**
 * Keeps the card in focus.
 *
 * Continuous autofocus alone goes passive on a card held close and can stay
 * soft; a fresh pass brings it back. A pass only fires when the camera says it
 * is not focused, and it backs off each time it fails, so the picture never
 * breathes - which is what makes a barcode unreadable frame after frame.
 */
final class ScanFocus {

    /** How often to check that the picture is still in focus, and how far that backs off. */
    private static final int FIRST_CHECK_MS = 900;
    private static final int MAX_INTERVAL_MS = 5000;

    /** Applies the exposure settings that keep the picture still to any request. */
    interface Steady {
        void apply(CaptureRequest.Builder builder);
    }

    private final Handler worker;
    private final Steady steady;
    private CameraDevice camera;
    private CameraCaptureSession session;
    private Surface preview;
    private Surface analysis;
    /** Last autofocus state the camera reported; -1 until the first frame. */
    private volatile int afState = -1;
    private int interval = FIRST_CHECK_MS;

    ScanFocus(Handler worker, Steady steady) {
        this.worker = worker;
        this.steady = steady;
    }

    /** Points the focus at a live session; called once the session is configured. */
    void attach(CameraDevice camera, CameraCaptureSession session, Surface preview, Surface analysis) {
        this.camera = camera;
        this.session = session;
        this.preview = preview;
        this.analysis = analysis;
        afState = -1;
        interval = FIRST_CHECK_MS;
        worker.removeCallbacks(ticker);
        worker.postDelayed(ticker, interval);
    }

    void detach() {
        if (worker != null) {
            worker.removeCallbacks(ticker);
        }
        session = null;
        camera = null;
        preview = null;
        analysis = null;
        afState = -1;
        interval = FIRST_CHECK_MS;
    }

    /** The callback the repeating request reports through. */
    CameraCaptureSession.CaptureCallback watcher() {
        return new CameraCaptureSession.CaptureCallback() {
            @Override
            public void onCaptureCompleted(CameraCaptureSession done, CaptureRequest request,
                                           TotalCaptureResult result) {
                Integer state = result.get(CaptureResult.CONTROL_AF_STATE);
                if (state != null) {
                    afState = state.intValue();
                }
            }
        };
    }

    private final Runnable ticker = new Runnable() {
        @Override
        public void run() {
            if (session == null) {
                return;
            }
            if (focused()) {
                interval = FIRST_CHECK_MS;
            } else {
                nudge();
                interval = Math.min(MAX_INTERVAL_MS, interval * 2);
            }
            worker.postDelayed(this, interval);
        }
    };

    private boolean focused() {
        int state = afState;
        return state == CaptureResult.CONTROL_AF_STATE_PASSIVE_FOCUSED
                || state == CaptureResult.CONTROL_AF_STATE_FOCUSED_LOCKED;
    }

    /** One autofocus sweep: what a tap on the picture does. */
    void nudge() {
        if (camera == null || session == null || preview == null || analysis == null) {
            return;
        }
        try {
            CaptureRequest.Builder single = camera.createCaptureRequest(CameraDevice.TEMPLATE_PREVIEW);
            single.addTarget(preview);
            single.addTarget(analysis);
            single.set(CaptureRequest.CONTROL_AF_MODE,
                    CaptureRequest.CONTROL_AF_MODE_CONTINUOUS_PICTURE);
            single.set(CaptureRequest.CONTROL_AF_TRIGGER, CaptureRequest.CONTROL_AF_TRIGGER_START);
            if (steady != null) {
                steady.apply(single);
            }
            session.capture(single.build(), null, worker);
        } catch (CameraAccessException ignored) {
            // focus is a nicety: the frame is still read without it
        } catch (IllegalStateException ignored) {
        } catch (IllegalArgumentException ignored) {
        }
    }
}
