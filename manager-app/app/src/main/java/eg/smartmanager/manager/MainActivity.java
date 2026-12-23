package eg.smartmanager.manager;

import android.Manifest;
import android.app.Activity;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.os.Build;
import android.os.Bundle;
import android.view.KeyEvent;
import android.webkit.JavascriptInterface;

import eg.smartmanager.shared.WebShell;

/**
 * The management app's native shell.
 *
 * The screens ship inside the APK (assets/index.html and its js/ files) and
 * talk to the center's Django server over the local network, using the same
 * JSON API the browser portal's data comes from. Hosting the page is
 * WebShell's job, shared with the student app; what is only the manager's is
 * the card scanner below.
 */
public class MainActivity extends Activity {

    private static final int REQUEST_CAMERA = 9101;
    private static final int REQUEST_SCAN = 9102;
    private WebShell shell;

    @Override
    protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        shell = new WebShell(this);
        shell.web().addJavascriptInterface(new ManagerBridge(this), "AndroidApp");
        shell.show(saved);
    }

    /** The manager's own calls; platform and exit come from the shared bridge. */
    private class ManagerBridge extends WebShell.Bridge {
        ManagerBridge(Activity host) {
            super(host);
        }

        /** "granted" or "ask": the page uses it to decide whether to show the camera button. */
        @JavascriptInterface
        public String camera() {
            if (Build.VERSION.SDK_INT < 23) {
                return "granted";
            }
            return checkSelfPermission(Manifest.permission.CAMERA) == PackageManager.PERMISSION_GRANTED
                    ? "granted" : "ask";
        }

        /**
         * Sends a PDF the server drew to a printer on this phone's network.
         * Returns "ok" or a reason, so the page can show what happened.
         */
        @JavascriptInterface
        public String printPdf(String base64, String host, int port, String protocol, String path, String title) {
            byte[] document;
            try {
                document = android.util.Base64.decode(base64, android.util.Base64.DEFAULT);
            } catch (Exception problem) {
                return "المستند مش مقروء";
            }
            String problem = eg.smartmanager.shared.Printer.send(host, port, protocol, path, title, document);
            return problem == null ? "ok" : problem;
        }

        /** Opens the card scanner; the answer comes back through window.onNativeScan. */
        @JavascriptInterface
        public void scan() {
            runOnUiThread(new Runnable() {
                @Override
                public void run() {
                    startScan();
                }
            });
        }
    }

    private void startScan() {
        if (Build.VERSION.SDK_INT >= 23
                && checkSelfPermission(Manifest.permission.CAMERA) != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(new String[]{Manifest.permission.CAMERA}, REQUEST_CAMERA);
            return;
        }
        openScanner();
    }

    private void openScanner() {
        try {
            startActivityForResult(new Intent(this, ScanActivity.class), REQUEST_SCAN);
        } catch (Exception unavailable) {
            answerScan("{\"error\":\"unavailable\"}");
        }
    }

    @Override
    public void onRequestPermissionsResult(int requestCode, String[] permissions, int[] results) {
        if (requestCode != REQUEST_CAMERA) {
            super.onRequestPermissionsResult(requestCode, permissions, results);
            return;
        }
        boolean granted = results.length > 0 && results[0] == PackageManager.PERMISSION_GRANTED;
        if (granted) {
            openScanner();
        } else {
            // No camera permission: the page keeps the typed code and says why.
            answerScan("{\"error\":\"permission\"}");
        }
    }

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        if (requestCode != REQUEST_SCAN) {
            super.onActivityResult(requestCode, resultCode, data);
            return;
        }
        String code = resultCode == RESULT_OK && data != null
                ? data.getStringExtra(ScanActivity.EXTRA_CODE) : null;
        if (code == null || code.length() == 0) {
            answerScan("{\"cancelled\":true}");
        } else {
            answerScan("{\"code\":\"" + WebShell.jsonString(code) + "\"}");
        }
    }

    private void answerScan(String payload) {
        shell.answer("onNativeScan", payload);
    }

    @Override
    protected void onSaveInstanceState(Bundle out) {
        super.onSaveInstanceState(out);
        shell.save(out);
    }

    @Override
    public boolean onKeyDown(int keyCode, KeyEvent event) {
        if (shell != null && shell.handles(keyCode)) {
            return shell.backPressed();
        }
        return super.onKeyDown(keyCode, event);
    }
}
