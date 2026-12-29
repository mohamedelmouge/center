/* boot */
(function (SM) {
  'use strict';

  // من باقي التطبيق
  var KEY_CENTER = SM.KEY_CENTER;
  var KEY_MANAGER = SM.KEY_MANAGER;
  var KEY_SERVER = SM.KEY_SERVER;
  var KEY_TOKEN = SM.KEY_TOKEN;
  var KEY_USER = SM.KEY_USER;
  var offline = SM.offline;
  var state = SM.state;

  // دوال شاشات تانية
  var checkUpdate = function () { return SM.checkUpdate.apply(this, arguments); };
  var goTab = function () { return SM.goTab.apply(this, arguments); };
  var paintSync = function () { return SM.paintSync.apply(this, arguments); };
  var read = function () { return SM.read.apply(this, arguments); };
  var refreshSnapshot = function () { return SM.refreshSnapshot.apply(this, arguments); };
  var runSync = function () { return SM.runSync.apply(this, arguments); };
  var showLogin = function () { return SM.showLogin.apply(this, arguments); };
  var showShell = function () { return SM.showShell.apply(this, arguments); };
  var store = function () { return SM.store.apply(this, arguments); };
  var wire = function () { return SM.wire.apply(this, arguments); };

  // The build script writes these two into app.js; the server compares them.
  function versionCode() { return typeof APP_VERSION_CODE === 'number' ? APP_VERSION_CODE : 0; }
  function versionName() { return typeof APP_VERSION_NAME === 'string' ? APP_VERSION_NAME : ''; }

  // What the app does once the center has approved this phone.
  function resume() {
    if (state.server && state.token) {
      showShell();
      goTab('home');
      paintSync();
      checkUpdate();
      refreshSnapshot(function (ok) {
        if (ok) { runSync(); return; }  // whatever was queued while offline goes now
      });
      return;
    }
    showLogin();
  }

  // ------------------------------------------------------------------- start
  function start() {
    state.server = ServerAddr.resolve(read(KEY_SERVER));
    state.username = read(KEY_USER) || '';
    state.token = read(KEY_TOKEN) || '';
    try { state.manager = JSON.parse(read(KEY_MANAGER) || 'null'); } catch (e) { state.manager = null; }
    try { state.center = JSON.parse(read(KEY_CENTER) || 'null'); } catch (e) { state.center = null; }

    wire();

    // No address is built into the app: a fresh install asks for one, and
    // nothing else happens until a server answers.
    SM.wireServerSetup(continueWithServer);
    if (!state.server) {
      SM.showServerSetup('');
      return;
    }
    continueWithServer(state.server);
  }

  // Everything that needs an address starts here.
  function continueWithServer() {
    SM.ensureDevice(state.server, 'manager', versionCode(), versionName(), resume);
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', start);
  } else {
    start();
  }

  SM.start = start;
})(window.SM = window.SM || {});
