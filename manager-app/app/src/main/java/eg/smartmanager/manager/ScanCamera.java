package eg.smartmanager.manager;

import android.app.Activity;
import android.content.Context;
import android.graphics.ImageFormat;
import android.graphics.SurfaceTexture;
import android.hardware.camera2.CameraAccessException;
import android.hardware.camera2.CameraCaptureSession;
import android.hardware.camera2.CameraCharacteristics;
import android.hardware.camera2.CameraDevice;
import android.hardware.camera2.CameraManager;
import android.hardware.camera2.CaptureRequest;
import android.hardware.camera2.CaptureResult;
import android.hardware.camera2.TotalCaptureResult;
import android.hardware.camera2.params.StreamConfigurationMap;
import android.os.Handler;
import android.util.Range;
import android.util.Size;
import android.view.Surface;

import java.util.ArrayList;
import java.util.List;

/**
 * The camera itself: opening it, keeping its picture still, and closing it.
 *
 * It knows nothing about the page or the result; a frame that reads as a card
 * comes back through {@link ScanFrames.Listener}, and anything that goes wrong
 * is reported once through {@link Listener}.
 */
final class ScanCamera {

    interface Listener {
        void onFailed(String message);
    }

    private static final int REQUESTED_IMAGE_WIDTH = 1280;

    private final Activity activity;
    private final Handler worker;
    private final ScanFocus focus;
    private final ScanFrames frames;
    private final Listener listener;

    private CameraDevice camera;
    private CameraCaptureSession session;
    private CaptureRequest.Builder requestBuilder;
    private Surface previewSurface;
    private Size previewSize;
    private boolean torchOn;
    private boolean antiBanding50;
    private Range<Integer> frameRate;
    private int rotationHint;

    ScanCamera(Activity activity, Handler worker, ScanFrames frames, Listener listener) {
        this.activity = activity;
        this.worker = worker;
        this.frames = frames;
        this.listener = listener;
        this.focus = new ScanFocus(worker, new ScanFocus.Steady() {
            @Override
            public void apply(CaptureRequest.Builder builder) {
                applySteadiness(builder);
            }
        });
    }

    Size previewSize() {
        return previewSize;
    }

    int rotationHint() {
        return rotationHint;
    }

    boolean torchOn() {
        return torchOn;
    }

    /** Opens the back camera and starts the preview into the given surface. */
    void open(SurfaceTexture texture, int viewWidth, int viewHeight, final Runnable onPreviewSizeKnown) {
        final CameraManager manager = (CameraManager) activity.getSystemService(Context.CAMERA_SERVICE);
        try {
            String id = CameraSizes.backCameraId(manager);
            if (id == null) {
                listener.onFailed("مفيش كاميرا على الجهاز");
                return;
            }
            final CameraCharacteristics characteristics = manager.getCameraCharacteristics(id);
            StreamConfigurationMap map = CameraSizes.streamMap(characteristics);
            if (map == null) {
                listener.onFailed("الكاميرا مش متاحة");
                return;
            }
            previewSize = CameraSizes.pickSize(map.getOutputSizes(SurfaceTexture.class),
                    viewWidth, viewHeight, REQUESTED_IMAGE_WIDTH);
            Size imageSize = CameraSizes.pickSize(map.getOutputSizes(ImageFormat.YUV_420_888),
                    REQUESTED_IMAGE_WIDTH, REQUESTED_IMAGE_WIDTH * viewHeight / Math.max(1, viewWidth),
                    REQUESTED_IMAGE_WIDTH);

            rotationHint = CameraSizes.rotationHint(characteristics,
                    activity.getWindowManager().getDefaultDisplay().getRotation());
            antiBanding50 = CameraSizes.supports50Hz(characteristics);
            frameRate = CameraSizes.pickFrameRate(characteristics);
            frames.start(imageSize.getWidth(), imageSize.getHeight(), rotationHint, worker);

            Boolean flash = characteristics.get(CameraCharacteristics.FLASH_INFO_AVAILABLE);
            final boolean torchAvailable = flash != null && flash.booleanValue();

            if (onPreviewSizeKnown != null) {
                onPreviewSizeKnown.run();
            }
            manager.openCamera(id, new CameraDevice.StateCallback() {
                @Override
                public void onOpened(CameraDevice device) {
                    camera = device;
                    startPreview(texture);
                }

                @Override
                public void onDisconnected(CameraDevice device) {
                    device.close();
                    camera = null;
                    listener.onFailed("الكاميرا اتفصلت");
                }

                @Override
                public void onError(CameraDevice device, int error) {
                    device.close();
                    camera = null;
                    listener.onFailed("حصلت مشكلة في الكاميرا");
                }
            }, worker);
            setTorchAvailable(torchAvailable);
        } catch (CameraAccessException denied) {
            listener.onFailed("مش قادر أفتح الكاميرا");
        } catch (SecurityException denied) {
            listener.onFailed("التطبيق محتاج إذن الكاميرا");
        } catch (IllegalArgumentException bad) {
            listener.onFailed("إعدادات الكاميرا مش مناسبة للجهاز");
        }
    }

    /** The torch button is enabled only when the phone has a flash. */
    private void setTorchAvailable(final boolean available) {
        if (torchCallback != null) {
            torchCallback.onTorchAvailability(available);
        }
    }

    interface TorchCallback {
        void onTorchAvailability(boolean available);
    }

    private TorchCallback torchCallback;

    void onTorchAvailability(TorchCallback callback) {
        torchCallback = callback;
    }

    private void startPreview(SurfaceTexture texture) {
        if (camera == null || previewSize == null || texture == null) {
            return;
        }
        texture.setDefaultBufferSize(previewSize.getWidth(), previewSize.getHeight());
        previewSurface = new Surface(texture);
        try {
            requestBuilder = camera.createCaptureRequest(CameraDevice.TEMPLATE_PREVIEW);
            requestBuilder.addTarget(previewSurface);
            requestBuilder.addTarget(frames.reader().getSurface());
            requestBuilder.set(CaptureRequest.CONTROL_AF_MODE,
                    CaptureRequest.CONTROL_AF_MODE_CONTINUOUS_PICTURE);
            requestBuilder.set(CaptureRequest.CONTROL_AE_MODE,
                    CaptureRequest.CONTROL_AE_MODE_ON);
            applySteadiness(requestBuilder);
            requestBuilder.set(CaptureRequest.FLASH_MODE, CaptureRequest.FLASH_MODE_OFF);

            List<Surface> targets = new ArrayList<Surface>();
            targets.add(previewSurface);
            targets.add(frames.reader().getSurface());

            camera.createCaptureSession(targets, new CameraCaptureSession.StateCallback() {
                @Override
                public void onConfigured(CameraCaptureSession ready) {
                    session = ready;
                    focus.attach(camera, ready, previewSurface, frames.reader().getSurface());
                    repeatPreview();
                    focus.nudge();
                }

                @Override
                public void onConfigureFailed(CameraCaptureSession failed) {
                    listener.onFailed("مش قادر أشغّل الكاميرا");
                }
            }, worker);
        } catch (CameraAccessException denied) {
            listener.onFailed("مش قادر أشغّل الكاميرا");
        }
    }

    private void repeatPreview() {
        if (session == null || requestBuilder == null) {
            return;
        }
        try {
            session.setRepeatingRequest(requestBuilder.build(), focus.watcher(), worker);
        } catch (CameraAccessException ignored) {
            listener.onFailed("الكاميرا وقفت");
        }
    }

    /** Flips the light on the back of the phone, for a card in a dim room. */
    boolean toggleTorch() {
        if (requestBuilder == null) {
            return torchOn;
        }
        torchOn = !torchOn;
        requestBuilder.set(CaptureRequest.FLASH_MODE,
                torchOn ? CaptureRequest.FLASH_MODE_TORCH : CaptureRequest.FLASH_MODE_OFF);
        repeatPreview();
        return torchOn;
    }

    /**
     * The settings that keep the picture still.
     *
     * Left alone, the camera re-decides these every frame: under 50 Hz mains light
     * it can swing exposure between frames (a visible flicker), and it can slide its
     * frame rate up and down (a wobble). Pinning both removes the guesswork.
     */
    private void applySteadiness(CaptureRequest.Builder builder) {
        if (antiBanding50) {
            builder.set(CaptureRequest.CONTROL_AE_ANTIBANDING_MODE,
                    CaptureRequest.CONTROL_AE_ANTIBANDING_MODE_50HZ);
        }
        if (frameRate != null) {
            builder.set(CaptureRequest.CONTROL_AE_TARGET_FPS_RANGE, frameRate);
        }
    }

    /** A fresh focus sweep: what a tap on the picture does. */
    void nudgeFocus() {
        focus.nudge();
    }

    /** Closes everything; safe to call twice, and after a failure. */
    void close() {
        focus.detach();
        if (session != null) {
            session.close();
            session = null;
        }
        if (camera != null) {
            camera.close();
            camera = null;
        }
        if (previewSurface != null) {
            previewSurface.release();
            previewSurface = null;
        }
        frames.stop();
        requestBuilder = null;
        torchOn = false;
    }
}
