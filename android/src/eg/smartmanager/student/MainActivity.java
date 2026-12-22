package eg.smartmanager.student;

import android.app.Activity;
import android.os.Bundle;
import android.view.KeyEvent;

import eg.smartmanager.shared.WebShell;

/**
 * The student app's native shell.
 *
 * The screens ship inside the APK (assets/index.html and its js/ files) and
 * talk to the center's Django server over the local network. Hosting the page
 * is WebShell's job, shared with the manager app; the only thing here is the
 * small surface the page can call.
 */
public class MainActivity extends Activity {

    private WebShell shell;

    @Override
    protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        shell = new WebShell(this);
        shell.web().addJavascriptInterface(new WebShell.Bridge(this), "AndroidApp");
        shell.show(saved);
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
