package eg.smartmanager.manager;

import android.app.Activity;
import android.graphics.Color;
import android.graphics.drawable.GradientDrawable;
import android.util.Size;
import android.view.Gravity;
import android.view.TextureView;
import android.view.View;
import android.view.ViewGroup;
import android.widget.Button;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.TextView;

/**
 * The scan screen's furniture: the preview, the guide box, the hint, and the
 * bar with the torch and cancel buttons. It owns no camera logic - it is built
 * once and then told to fit a frame size or to enable the torch.
 */
final class ScanScreen implements TextureView.SurfaceTextureListener {

    /** What the screen tells the activity when the surface is ready or resized. */
    interface Listener {
        void onSurfaceReady(android.graphics.SurfaceTexture texture, int width, int height);

        void onSurfaceResized(int width, int height);

        void onTap();
    }

    private final Activity activity;
    private final Listener listener;
    private final FrameLayout previewBox;
    private final TextureView preview;
    private final Button torchButton;
    private Size previewSize;
    private int rotationHint;

    ScanScreen(Activity activity, Listener listener) {
        this.activity = activity;
        this.listener = listener;
        this.previewBox = new FrameLayout(activity);
        this.preview = new TextureView(activity);
        this.torchButton = new Button(activity);
        build();
    }

    TextureView preview() {
        return preview;
    }

    Button torchButton() {
        return torchButton;
    }

    void setTorchAvailable(boolean available) {
        torchButton.setEnabled(available);
    }

    /** The camera's frame shape and its turn, so the picture is never stretched. */
    void setFrame(Size size, int rotation) {
        previewSize = size;
        rotationHint = rotation;
    }

    void fit(int viewWidth, int viewHeight) {
        if (previewSize == null || viewWidth == 0 || viewHeight == 0) {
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
        return Math.round(value * activity.getResources().getDisplayMetrics().density);
    }

    private void build() {
        FrameLayout root = new FrameLayout(activity);
        root.setBackgroundColor(Color.BLACK);

        // The picture keeps the camera's own shape: this box is sized to the frame
        // and centred, and the rest of the screen stays black. So the whole frame
        // is visible, nothing is stretched and nothing is cut off.
        FrameLayout.LayoutParams boxParams = new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT);
        boxParams.gravity = Gravity.CENTER;
        root.addView(previewBox, boxParams);

        preview.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                listener.onTap();             // tap the card to pull focus again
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
        View frame = new View(activity);
        frame.setBackground(box);
        FrameLayout.LayoutParams frameParams = new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, dp(150));
        frameParams.gravity = Gravity.CENTER;
        frameParams.leftMargin = dp(22);
        frameParams.rightMargin = dp(22);
        previewBox.addView(frame, frameParams);

        TextView hint = new TextView(activity);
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

        LinearLayout bar = new LinearLayout(activity);
        bar.setOrientation(LinearLayout.HORIZONTAL);
        bar.setGravity(Gravity.CENTER);
        bar.setBackgroundColor(Color.parseColor("#cc000000"));
        bar.setPadding(dp(12), dp(10), dp(12), dp(10));

        torchButton.setText("الكشاف");
        torchButton.setEnabled(false);
        bar.addView(torchButton);

        Button cancel = new Button(activity);
        cancel.setText("إلغاء");
        cancel.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                activity.setResult(Activity.RESULT_CANCELED);
                activity.finish();
            }
        });
        bar.addView(cancel);

        FrameLayout.LayoutParams barParams = new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        barParams.gravity = Gravity.BOTTOM;
        root.addView(bar, barParams);

        activity.setContentView(root);
    }

    // The surface callbacks are the activity's business; it passes them on.
    @Override
    public void onSurfaceTextureAvailable(android.graphics.SurfaceTexture texture, int width, int height) {
        listener.onSurfaceReady(texture, width, height);
    }

    @Override
    public void onSurfaceTextureSizeChanged(android.graphics.SurfaceTexture texture, int width, int height) {
        listener.onSurfaceResized(width, height);
    }

    @Override
    public boolean onSurfaceTextureDestroyed(android.graphics.SurfaceTexture texture) {
        return true;
    }

    @Override
    public void onSurfaceTextureUpdated(android.graphics.SurfaceTexture texture) {
    }
}
