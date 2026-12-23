package eg.smartmanager.shared;

import android.app.Activity;
import android.content.Intent;
import android.graphics.Color;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.view.KeyEvent;
import android.view.ViewGroup;
import android.webkit.JavascriptInterface;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

/**
 * The native shell both phone apps share.
 *
 * Each app ships its screens inside its own APK and talks to the center's
 * Django server over the local network. Everything about hosting that page -
 * the WebView settings that let it keep its sign-in, opening a link outside the
 * app, the back button that lets the page navigate first, saving state on
 * rotation, and handing an answer back to the page: is the same for both, so
 * it lives here once. Each app only adds what is its own: the manager's camera
 * scanner, the student's version check.
 */
public final class WebShell {

    private static final String START_PAGE = "file:///android_asset/index.html";
    private final Activity host;
    private final WebView web;

    public WebShell(Activity host) {
        this.host = host;
        this.web = new WebView(host);
        web.setBackgroundColor(Color.parseColor("#f5f6f8"));
        web.setLayoutParams(new ViewGroup.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));

        WebSettings settings = web.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);          // keeps the sign-in between launches
        settings.setAllowFileAccess(true);
        settings.setAllowContentAccess(false);
        settings.setAllowFileAccessFromFileURLs(true);
        settings.setAllowUniversalAccessFromFileURLs(true);
        settings.setMixedContentMode(WebSettings.MIXED_CONTENT_ALWAYS_ALLOW);
        settings.setSupportZoom(false);
        settings.setBuiltInZoomControls(false);
        settings.setDisplayZoomControls(false);
        settings.setUseWideViewPort(true);
        settings.setLoadWithOverviewMode(false);
        settings.setCacheMode(WebSettings.LOAD_DEFAULT);

        web.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView view, String url) {
                if (url == null || url.startsWith("file://")) {
                    return false;
                }
                // A phone number or a link leaves the app.
                try {
                    host.startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(url)));
                } catch (Exception ignored) {
                    // no handler installed; stay in the app
                }
                return true;
            }
        });
        web.setWebChromeClient(new WebChromeClient());
    }

    public WebView web() {
        return web;
    }

    /** Put the page on screen, resuming it if the phone rotated. */
    public void show(Bundle saved) {
        host.setContentView(web);
        if (saved != null) {
            web.restoreState(saved);
        } else {
            web.loadUrl(START_PAGE);
        }
    }

    public void save(Bundle out) {
        web.saveState(out);
    }

    /** Lets the page handle back first; closes the app when it says "exit". */
    public boolean backPressed() {
        web.evaluateJavascript("window.appBack ? window.appBack() : 'exit'",
                new ValueCallback<String>() {
                    @Override
                    public void onReceiveValue(String value) {
                        if (value == null || value.indexOf("exit") >= 0) {
                            host.finish();
                        }
                    }
                });
        return true;
    }

    /** Runs a JSON payload through the page's callback (the scan answer). */
    public void answer(final String callback, final String payload) {
        web.post(new Runnable() {
            @Override
            public void run() {
                web.evaluateJavascript(
                        "window." + callback + " && window." + callback + "(" + payload + ")", null);
            }
        });
    }

    /** One JSON string value, quoted and escaped. */
    public static String jsonString(String value) {
        StringBuilder out = new StringBuilder(value.length() + 8);
        for (int i = 0; i < value.length(); i++) {
            char c = value.charAt(i);
            if (c == '"' || c == '\\') {
                out.append('\\').append(c);
            } else if (c < 0x20) {
                out.append(String.format("\\u%04x", (int) c));
            } else {
                out.append(c);
            }
        }
        return out.toString();
    }

    /**
     * What every page may call: which platform it is on, and how to leave.
     * An app extends this to add its own calls (the manager's camera).
     */
    public static class Bridge {
        private final Activity host;

        public Bridge(Activity host) {
            this.host = host;
        }

        @JavascriptInterface
        public String platform() {
            return "android";
        }

        /** What the phone calls itself, so the manager's devices list is readable. */
        @JavascriptInterface
        public String deviceName() {
            String maker = Build.MANUFACTURER == null ? "" : Build.MANUFACTURER.trim();
            String model = Build.MODEL == null ? "" : Build.MODEL.trim();
            if (model.length() == 0) {
                return maker;
            }
            if (maker.length() == 0 || model.toLowerCase().startsWith(maker.toLowerCase())) {
                return model;
            }
            return maker + " " + model;
        }

        @JavascriptInterface
        public void exit() {
            host.runOnUiThread(new Runnable() {
                @Override
                public void run() {
                    host.finish();
                }
            });
        }
    }

    /** True when the key event was the back button this shell handled. */
    public boolean handles(int keyCode) {
        return keyCode == KeyEvent.KEYCODE_BACK;
    }
}
