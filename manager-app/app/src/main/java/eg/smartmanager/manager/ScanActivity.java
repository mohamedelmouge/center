package eg.smartmanager.manager;

import android.app.Activity;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.graphics.SurfaceTexture;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.HandlerThread;
import android.view.View;
import android.widget.Toast;

/**
 * The camera screen for the attendance check.
 *
 * This file is only the wiring: it builds the screen, hands the camera and the
 * frames their jobs, and answers the caller with the first readable card code.
 * The screen's furniture is {@link ScanScreen}, the camera is {@link ScanCamera},
 * the frames and the decoder thread are {@link ScanFrames}, and the reading
 * itself is {@link CardDecoder}. Nothing is written here: the page sends the
 * code to the server exactly as it does for a typed code, so the attendance
 * rules and the manager-only permission stay where they already live.
 */
public class ScanActivity extends Activity implements ScanScreen.Listener,
        ScanCamera.Listener, ScanFrames.Listener {

    public static final String EXTRA_CODE = "code";

    private HandlerThread workerThread;
    private Handler worker;
    private ScanScreen screen;
    private ScanCamera camera;
    private ScanFrames frames;
    private boolean finished;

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

        screen = new ScanScreen(this, this);
        screen.preview().setSurfaceTextureListener(screen);

        workerThread = new HandlerThread("scan-camera");
        workerThread.start();
        worker = new Handler(workerThread.getLooper());

        frames = new ScanFrames(this);
        camera = new ScanCamera(this, worker, frames, this);

        screen.torchButton().setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                camera.toggleTorch();
            }
        });
    }

    // ----------------------------------------------------------------- surface

    @Override
    public void onSurfaceReady(SurfaceTexture texture, final int width, final int height) {
        camera.open(texture, width, height, new Runnable() {
            @Override
            public void run() {
                screen.setFrame(camera.previewSize(), camera.rotationHint());
                screen.fit(width, height);
            }
        });
    }

    @Override
    public void onSurfaceResized(int width, int height) {
        screen.fit(width, height);
    }

    @Override
    public void onTap() {
        camera.nudgeFocus();
    }

    // ------------------------------------------------------------------ answers

    @Override
    public void onCode(String code) {
        if (finished) {
            return;
        }
        finished = true;
        Intent result = new Intent();
        result.putExtra(EXTRA_CODE, code);
        setResult(RESULT_OK, result);
        finish();
    }

    @Override
    public void onFailed(final String message) {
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

    // --------------------------------------------------------------------- life

    @Override
    protected void onPause() {
        camera.close();
        super.onPause();
    }

    @Override
    protected void onDestroy() {
        camera.close();
        frames.shutdown();
        if (workerThread != null) {
            workerThread.quitSafely();
        }
        super.onDestroy();
    }
}
