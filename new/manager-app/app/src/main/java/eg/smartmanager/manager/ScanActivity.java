package eg.smartmanager.manager;

import android.app.Activity;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.graphics.Color;
import android.graphics.ImageFormat;
import android.graphics.SurfaceTexture;
import android.graphics.drawable.GradientDrawable;
import android.hardware.camera2.CameraAccessException;
import android.hardware.camera2.CameraCaptureSession;
import android.hardware.camera2.CameraCharacteristics;
import android.hardware.camera2.CameraDevice;
import android.hardware.camera2.CameraManager;
import android.hardware.camera2.CaptureRequest;
import android.hardware.camera2.CaptureResult;
import android.hardware.camera2.TotalCaptureResult;
import android.hardware.camera2.params.StreamConfigurationMap;
import android.media.Image;
import android.media.ImageReader;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.HandlerThread;
import android.util.Range;
import android.util.Size;
import android.view.Gravity;
import android.view.Surface;
import android.view.TextureView;
import android.view.View;
import android.view.ViewGroup;
import android.widget.Button;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.TextView;
import android.widget.Toast;

import java.nio.ByteBuffer;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.atomic.AtomicBoolean;

/**
 * Camera screen for the attendance check.
 *
 * Opens the back camera, reads frames off a YUV reader, and hands each one to
 * {@link CardDecoder} on its own thread; the first readable card code comes
 * back to the caller as {@link #EXTRA_CODE}. Nothing is written here: the page sends the code to
 * the server exactly as it does for a typed code, so the attendance rules and
 * the manager-only permission stay where they already live.
 */
public class ScanActivity extends Activity implements TextureView.SurfaceTextureListener {

    public static final String EXTRA_CODE = "code";

    private static final int REQUESTED_IMAGE_WIDTH = 1280;

    /** How often to check that the picture is still in focus, and how far that backs off. */
    private static final int FOCUS_FIRST_CHECK_MS = 900;
    private static final int FOCUS_MAX_INTERVAL_MS = 5000;

    private TextureView preview;
    private TextView hint;
    private Button torchButton;
    private ImageReader reader;
    private CameraDevice camera;
    private CameraCaptureSession session;
    private CaptureRequest.Builder requestBuilder;
    private HandlerThread workerThread;
    private Handler worker;
    private Size previewSize;
    private boolean torchOn;
    private boolean finished;
    /** Clockwise turn that makes a camera frame upright on screen. */
    private int rotationHint;
    /** One frame at a time: the newest, never a queue of stale ones. */
    private final AtomicBoolean decoding = new AtomicBoolean(false);
    private ExecutorService decoder;
    private byte[] frameBuffer;
    private Surface previewSurface;
    private boolean antiBanding50;
    private Range<Integer> frameRate;
    /** Last autofocus state the camera reported; -1 until the first frame. */
    private volatile int afState = -1;
    private int focusInterval = FOCUS_FIRST_CHECK_MS;
    /** Holds the preview at the camera frame's own shape, centred. */
    private FrameLayout previewBox;

    // ------------------------------------------------------------------ setup

    @Override
    protected void onCreate(Bundle saved) {
        super.onCreate(saved);

        if (Build.VERSION.SDK_INT >= 23
                && checkSelfPermission(android.Manifest.permission.CAMERA) != PackageManager.PERMISSION_GRANTED) {
            Toast.makeText(this, "التطبيق محتاج إذن الكاميرا", Toast.LENGTH_LONG).show();
            setResult(RESULT_CANCELED);
            finish();
            return;
        }

        buildScreen();

        workerThread = new HandlerThread("scan-camera");
        workerThread.start();
        worker = new Handler(workerThread.getLooper());
        decoder = Executors.newSingleThreadExecutor();

        preview.setSurfaceTextureListener(this);
    }

    private void buildScreen() {
        FrameLayout root = new FrameLayout(this);
        root.setBackgroundColor(Color.BLACK);

        // The picture keeps the camera's own shape: this box is sized to the frame
        // in fitPreviewBox and centred, and the rest of the screen stays black. So
        // the whole frame is visible, nothing is stretched and nothing is cut off.
        previewBox = new FrameLayout(this);
        FrameLayout.LayoutParams boxParams = new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT);
        boxParams.gravity = Gravity.CENTER;
        root.addView(previewBox, boxParams);

        preview = new TextureView(this);
        preview.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                focusInterval = FOCUS_FIRST_CHECK_MS;
                nudgeFocus();                 // tap the card to pull focus again
            }
        });
        previewBox.addView(preview, new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));

        // Guide only: the scanner reads the whole picture, this just shows where
        // the strip of the card usually lands.
        GradientDrawable box = new GradientDrawable();
        box.setColor(Color.TRANSPARENT);
        box.setStroke(dp(3), Color.parseColor("#f8fafc"));
        box.setCornerRadius(dp(14));
        View frame = new View(this);
        frame.setBackground(box);
        FrameLayout.LayoutParams frameParams = new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, dp(150));
        frameParams.gravity = Gravity.CENTER;
        frameParams.leftMargin = dp(22);
        frameParams.rightMargin = dp(22);
        previewBox.addView(frame, frameParams);

        hint = new TextView(this);
        hint.setText("وجّه الكاميرا على باركود الكارت");
        hint.setTextColor(Color.WHITE);
        hint.setTextSize(16);
        hint.setGravity(Gravity.CENTER);
        hint.setShadowLayer(6f, 0f, 1f, Color.BLACK);
        FrameLayout.LayoutParams hintParams = new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        hintParams.gravity = Gravity.TOP;
        hintParams.topMargin = dp(20);
        previewBox.addView(hint, hintParams);

        LinearLayout bar = new LinearLayout(this);
        bar.setOrientation(LinearLayout.HORIZONTAL);
        bar.setGravity(Gravity.CENTER);
        bar.setBackgroundColor(Color.parseColor("#cc000000"));
        bar.setPadding(dp(12), dp(10), dp(12), dp(10));

        torchButton = new Button(this);
        torchButton.setText("الكشاف");
        torchButton.setEnabled(false);
        torchButton.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                toggleTorch();
            }
        });
        bar.addView(torchButton);

        Button cancel = new Button(this);
        cancel.setText("إلغاء");
        cancel.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                setResult(RESULT_CANCELED);
                finish();
            }
        });
        bar.addView(cancel);

        FrameLayout.LayoutParams barParams = new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        barParams.gravity = Gravity.BOTTOM;
        root.addView(bar, barParams);

        setContentView(root);
    }

    /**
     * Sizes the preview to the shape of the camera frame.
     *
     * The frame is 4:3 against a much taller screen, so filling the screen would
     * stretch the picture (or crop it, if it is scaled up to cover). This keeps the
     * frame's own proportions, shows all of it, and leaves the rest black.
     */
    private void fitPreviewBox(int viewWidth, int viewHeight) {
        if (previewSize == null || previewBox == null || viewWidth == 0 || viewHeight == 0) {
            return;
        }
        double aspect = rotationHint % 180 == 0
                ? (double) previewSize.getWidth() / previewSize.getHeight()
                : (double) previewSize.getHeight() / previewSize.getWidth();
        int width = viewWidth;
        int height = (int) Math.round(width / aspect);
        if (height > viewHeight) {
            height = viewHeight;
            width = (int) Math.round(height * aspect);
        }
        FrameLayout.LayoutParams params = new FrameLayout.LayoutParams(width, height);
        params.gravity = Gravity.CENTER;
        previewBox.setLayoutParams(params);
    }

    private int dp(int value) {
        return Math.round(value * getResources().getDisplayMetrics().density);
    }

    // ----------------------------------------------------------------- camera

    @Override
    public void onSurfaceTextureAvailable(SurfaceTexture texture, int width, int height) {
        openCamera(width, height);
    }

    @Override
    public void onSurfaceTextureSizeChanged(SurfaceTexture texture, int width, int height) {
        fitPreviewBox(width, height);
    }

    @Override
    public boolean onSurfaceTextureDestroyed(SurfaceTexture texture) {
        return true;
    }

    @Override
    public void onSurfaceTextureUpdated(SurfaceTexture texture) {
    }

    private void openCamera(int viewWidth, int viewHeight) {
        CameraManager manager = (CameraManager) getSystemService(CAMERA_SERVICE);
        try {
            String id = backCameraId(manager);
            if (id == null) {
                fail("مفيش كاميرا على الجهاز");
                return;
            }
            CameraCharacteristics characteristics = manager.getCameraCharacteristics(id);
            StreamConfigurationMap map =
                    characteristics.get(CameraCharacteristics.SCALER_STREAM_CONFIGURATION_MAP);
            if (map == null) {
                fail("الكاميرا مش متاحة");
                return;
            }
            previewSize = pickSize(map.getOutputSizes(SurfaceTexture.class), viewWidth, viewHeight);
            Size imageSize = pickSize(map.getOutputSizes(ImageFormat.YUV_420_888),
                    REQUESTED_IMAGE_WIDTH, REQUESTED_IMAGE_WIDTH * viewHeight / Math.max(1, viewWidth));

            rotationHint = rotationHint(characteristics);
            antiBanding50 = supports50Hz(characteristics);
            frameRate = pickFrameRate(characteristics);

            Boolean flash = characteristics.get(CameraCharacteristics.FLASH_INFO_AVAILABLE);
            torchButton.setEnabled(flash != null && flash.booleanValue());

            reader = ImageReader.newInstance(imageSize.getWidth(), imageSize.getHeight(),
                    ImageFormat.YUV_420_888, 2);
            reader.setOnImageAvailableListener(new ImageReader.OnImageAvailableListener() {
                @Override
                public void onImageAvailable(ImageReader source) {
                    readFrame(source);
                }
            }, worker);

            fitPreviewBox(viewWidth, viewHeight);
            manager.openCamera(id, new CameraDevice.StateCallback() {
                @Override
                public void onOpened(CameraDevice device) {
                    camera = device;
                    startPreview();
                }

                @Override
                public void onDisconnected(CameraDevice device) {
                    device.close();
                    camera = null;
                    fail("الكاميرا اتفصلت");
                }

                @Override
                public void onError(CameraDevice device, int error) {
                    device.close();
                    camera = null;
                    fail("حصلت مشكلة في الكاميرا");
                }
            }, worker);
        } catch (CameraAccessException denied) {
            fail("مش قادر أفتح الكاميرا");
        } catch (SecurityException denied) {
            fail("التطبيق محتاج إذن الكاميرا");
        } catch (IllegalArgumentException bad) {
            fail("إعدادات الكاميرا مش مناسبة للجهاز");
        }
    }

    private String backCameraId(CameraManager manager) throws CameraAccessException {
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

    private Size pickSize(Size[] sizes, int targetWidth, int targetHeight) {
        if (sizes == null || sizes.length == 0) {
            return new Size(REQUESTED_IMAGE_WIDTH, REQUESTED_IMAGE_WIDTH * 3 / 4);
        }
        double wanted = (double) targetWidth / Math.max(1, targetHeight);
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

    private void startPreview() {
        if (camera == null || previewSize == null || reader == null) {
            return;
        }
        SurfaceTexture texture = preview.getSurfaceTexture();
        if (texture == null) {
            return;
        }
        texture.setDefaultBufferSize(previewSize.getWidth(), previewSize.getHeight());
        previewSurface = new Surface(texture);
        try {
            requestBuilder = camera.createCaptureRequest(CameraDevice.TEMPLATE_PREVIEW);
            requestBuilder.addTarget(previewSurface);
            requestBuilder.addTarget(reader.getSurface());
            requestBuilder.set(CaptureRequest.CONTROL_AF_MODE,
                    CaptureRequest.CONTROL_AF_MODE_CONTINUOUS_PICTURE);
            requestBuilder.set(CaptureRequest.CONTROL_AE_MODE,
                    CaptureRequest.CONTROL_AE_MODE_ON);
            applySteadiness(requestBuilder);
            requestBuilder.set(CaptureRequest.FLASH_MODE, CaptureRequest.FLASH_MODE_OFF);

            List<Surface> targets = new ArrayList<Surface>();
            targets.add(previewSurface);
            targets.add(reader.getSurface());

            camera.createCaptureSession(targets, new CameraCaptureSession.StateCallback() {
                @Override
                public void onConfigured(CameraCaptureSession ready) {
                    session = ready;
                    repeatPreview();
                    nudgeFocus();
                    worker.removeCallbacks(focusTicker);
                    worker.postDelayed(focusTicker, focusInterval);
                }

                @Override
                public void onConfigureFailed(CameraCaptureSession failed) {
                    fail("مش قادر أشغّل الكاميرا");
                }
            }, worker);
        } catch (CameraAccessException denied) {
            fail("مش قادر أشغّل الكاميرا");
        }
    }

    private void repeatPreview() {
        if (session == null || requestBuilder == null) {
            return;
        }
        try {
            session.setRepeatingRequest(requestBuilder.build(), afWatcher, worker);
        } catch (CameraAccessException ignored) {
            fail("الكاميرا وقفت");
        }
    }

    private void toggleTorch() {
        if (requestBuilder == null) {
            return;
        }
        torchOn = !torchOn;
        requestBuilder.set(CaptureRequest.FLASH_MODE,
                torchOn ? CaptureRequest.FLASH_MODE_TORCH : CaptureRequest.FLASH_MODE_OFF);
        repeatPreview();
    }

    /**
     * Copies the frame's brightness plane and hands it to the decoder thread.
     *
     * The image goes back to the camera as soon as the copy is done, so the
     * preview keeps its buffers and its frame rate while the frame is read.
     * Reading on the camera's own thread is what used to freeze the picture
     * for a second or more per frame.
     */
    private void readFrame(ImageReader source) {
        Image image = null;
        try {
            image = source.acquireLatestImage();
            if (image == null || finished) {
                return;
            }
            if (!decoding.compareAndSet(false, true)) {
                return;                       // the frame before this one is still being read
            }
            final int width = image.getWidth();
            final int height = image.getHeight();
            final int hint = rotationHint;
            final byte[] luma = luminance(image, width, height);
            image.close();
            image = null;
            decoder.execute(new Runnable() {
                @Override
                public void run() {
                    String code = null;
                    try {
                        code = CardDecoder.decode(luma, width, height, hint);
                    } catch (RuntimeException broken) {
                        code = null;          // a bad frame is a miss, not a crash
                    } finally {
                        decoding.set(false);
                    }
                    if (code != null) {
                        deliver(code);
                    }
                }
            });
        } catch (IllegalStateException gone) {
            // the reader was closed while the frame was queued
        } catch (RejectedExecutionException shuttingDown) {
            decoding.set(false);
        } finally {
            if (image != null) {
                image.close();
            }
        }
    }

    /** The Y plane of a YUV frame, one byte per pixel, in a buffer reused between frames. */
    private byte[] luminance(Image image, int width, int height) {
        Image.Plane plane = image.getPlanes()[0];
        ByteBuffer buffer = plane.getBuffer();
        int rowStride = plane.getRowStride();
        int pixelStride = plane.getPixelStride();
        if (frameBuffer == null || frameBuffer.length != width * height) {
            frameBuffer = new byte[width * height];
        }
        byte[] out = frameBuffer;
        if (pixelStride == 1 && rowStride == width) {
            buffer.get(out);
            return out;
        }
        for (int y = 0; y < height; y++) {
            int rowStart = y * rowStride;
            for (int x = 0; x < width; x++) {
                out[y * width + x] = buffer.get(rowStart + x * pixelStride);
            }
        }
        return out;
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

    private boolean supports50Hz(CameraCharacteristics characteristics) {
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
    private Range<Integer> pickFrameRate(CameraCharacteristics characteristics) {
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

    /**
     * Keeps an eye on the focus.
     *
     * Continuous autofocus alone goes passive on a card held close and can stay
     * soft; a fresh pass brings it back. It only fires when the camera says it is
     * not focused, and it backs off each time it fails, so it never hunts for its
     * own sake - which is what would make the picture breathe.
     */
    private final Runnable focusTicker = new Runnable() {
        @Override
        public void run() {
            if (finished || session == null) {
                return;
            }
            if (focused()) {
                focusInterval = FOCUS_FIRST_CHECK_MS;
            } else {
                nudgeFocus();
                focusInterval = Math.min(FOCUS_MAX_INTERVAL_MS, focusInterval * 2);
            }
            if (worker != null) {
                worker.postDelayed(this, focusInterval);
            }
        }
    };

    private final CameraCaptureSession.CaptureCallback afWatcher =
            new CameraCaptureSession.CaptureCallback() {
                @Override
                public void onCaptureCompleted(CameraCaptureSession done, CaptureRequest request,
                                               TotalCaptureResult result) {
                    Integer state = result.get(CaptureResult.CONTROL_AF_STATE);
                    if (state != null) {
                        afState = state.intValue();
                    }
                }
            };

    private boolean focused() {
        int state = afState;
        return state == CaptureResult.CONTROL_AF_STATE_PASSIVE_FOCUSED
                || state == CaptureResult.CONTROL_AF_STATE_FOCUSED_LOCKED;
    }

    /**
     * One autofocus pass. The preview keeps focusing by itself; this is the
     * extra sweep when the card is held close, plus what a tap does.
     */
    private void nudgeFocus() {
        if (camera == null || session == null || previewSurface == null || reader == null || finished) {
            return;
        }
        try {
            CaptureRequest.Builder single = camera.createCaptureRequest(CameraDevice.TEMPLATE_PREVIEW);
            single.addTarget(previewSurface);
            single.addTarget(reader.getSurface());
            single.set(CaptureRequest.CONTROL_AF_MODE,
                    CaptureRequest.CONTROL_AF_MODE_CONTINUOUS_PICTURE);
            single.set(CaptureRequest.CONTROL_AF_TRIGGER, CaptureRequest.CONTROL_AF_TRIGGER_START);
            applySteadiness(single);
            session.capture(single.build(), null, worker);
        } catch (CameraAccessException ignored) {
            // focus is a nicety: the frame is still read without it
        } catch (IllegalStateException ignored) {
        } catch (IllegalArgumentException ignored) {
        }
    }

    /** The clockwise turn from the sensor's own orientation to the screen's. */
    private int rotationHint(CameraCharacteristics characteristics) {
        Integer sensor = characteristics.get(CameraCharacteristics.SENSOR_ORIENTATION);
        if (sensor == null) {
            return 90;                        // the usual back camera
        }
        int display;
        switch (getWindowManager().getDefaultDisplay().getRotation()) {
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

    private void deliver(final String code) {
        if (finished) {
            return;
        }
        finished = true;
        runOnUiThread(new Runnable() {
            @Override
            public void run() {
                Intent result = new Intent();
                result.putExtra(EXTRA_CODE, code);
                setResult(RESULT_OK, result);
                finish();
            }
        });
    }

    private void fail(final String message) {
        if (finished) {
            return;
        }
        finished = true;
        runOnUiThread(new Runnable() {
            @Override
            public void run() {
                Toast.makeText(ScanActivity.this, message, Toast.LENGTH_LONG).show();
                setResult(RESULT_CANCELED);
                finish();
            }
        });
    }


    // ------------------------------------------------------------------- life

    @Override
    protected void onPause() {
        closeCamera();
        super.onPause();
    }

    @Override
    protected void onDestroy() {
        closeCamera();
        if (decoder != null) {
            decoder.shutdownNow();
            decoder = null;
        }
        if (workerThread != null) {
            workerThread.quitSafely();
        }
        super.onDestroy();
    }

    private void closeCamera() {
        if (worker != null) {
            worker.removeCallbacks(focusTicker);
        }
        afState = -1;
        focusInterval = FOCUS_FIRST_CHECK_MS;
        if (session != null) {
            session.close();
            session = null;
        }
        if (camera != null) {
            camera.close();
            camera = null;
        }
        if (reader != null) {
            reader.close();
            reader = null;
        }
    }
}
