package eg.smartmanager.manager;

import android.graphics.ImageFormat;
import android.media.Image;
import android.media.ImageReader;
import android.os.Handler;

import java.nio.ByteBuffer;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.atomic.AtomicBoolean;

/**
 * Reads frames off the camera and turns them into card codes.
 *
 * The frame's brightness plane is copied on the camera's own thread and handed
 * to one decoder thread, so the preview keeps its buffers and its frame rate
 * while the frame is being read. Reading on the camera's thread is what used to
 * freeze the picture for a second or more per frame.
 */
final class ScanFrames implements ImageReader.OnImageAvailableListener {

    /** The one thing this class reports: a readable card. */
    interface Listener {
        void onCode(String code);
    }

    private final Listener listener;
    private final ExecutorService decoder = Executors.newSingleThreadExecutor();
    /** One frame at a time: the newest, never a queue of stale ones. */
    private final AtomicBoolean decoding = new AtomicBoolean(false);
    private byte[] frameBuffer;
    private ImageReader reader;
    private int rotationHint;
    private volatile boolean stopped;

    ScanFrames(Listener listener) {
        this.listener = listener;
    }

    ImageReader start(int width, int height, int rotation, Handler worker) {
        rotationHint = rotation;
        reader = ImageReader.newInstance(width, height, ImageFormat.YUV_420_888, 2);
        reader.setOnImageAvailableListener(this, worker);
        return reader;
    }

    ImageReader reader() {
        return reader;
    }

    void stop() {
        stopped = true;
        decoding.set(false);
        if (reader != null) {
            reader.close();
            reader = null;
        }
    }

    void shutdown() {
        stop();
        decoder.shutdownNow();
    }

    @Override
    public void onImageAvailable(ImageReader source) {
        Image image = null;
        try {
            image = source.acquireLatestImage();
            if (image == null || stopped) {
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
                    if (code != null && !stopped) {
                        listener.onCode(code);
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
}
