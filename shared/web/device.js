/* device */
(function (SM) {
  'use strict';

  // One key per phone, made once and kept. The server knows a phone by this
  // key and refuses every call from a phone it has not approved, so the app
  // registers before it shows anything that talks to the server.
  var KEY_DEVICE = 'sm.device';

  var MESSAGES = {
    pending: 'الموبايل ده مستني موافقة إدارة السنتر. افتح البرنامج على اللابتوب، ادخل على «الأجهزة»، ووافق على الموبايل ده.',
    revoked: 'الموبايل ده متوقف من إدارة السنتر. كلّم المدير لو محتاجه تاني.',
    unknown_device: 'السيرفر مش عارف الموبايل ده. جرّب تاني، ولو فضلت المشكلة كلّم إدارة السنتر.'
  };

  function key() {
    var stored = SM.read(KEY_DEVICE) || '';
    if (!stored) {
      stored = 'ph' + Date.now().toString(36) + Math.random().toString(36).slice(2, 10);
      SM.store(KEY_DEVICE, stored);
    }
    return stored;
  }

  // The manager sees this name in the devices list, so it should say which
  // phone it is. The Android shell answers with the model when it can.
  function name() {
    try {
      // The Android shell registers its bridge as AndroidApp (see WebShell).
      var bridge = window.AndroidApp || window.Android;
      if (bridge && typeof bridge.deviceName === 'function') {
        var named = String(bridge.deviceName() || '').trim();
        if (named) { return named.slice(0, 120); }
      }
    } catch (e) { /* no bridge on this build: the model below still works */ }
    var agent = String(navigator.userAgent || '');
    var model = agent.match(/Android[^;]*;\s*([^)]+?)\)/);
    return (model ? model[1] : 'موبايل').slice(0, 120);
  }

  function post(server, path, body, done) {
    var xhr = new XMLHttpRequest();
    try { xhr.open('POST', server + path, true); } catch (e) { done('network', null); return; }
    xhr.timeout = 20000;
    xhr.setRequestHeader('Content-Type', 'application/json');
    xhr.setRequestHeader('X-Device-Id', key());
    xhr.onload = function () {
      var data = null;
      try { data = JSON.parse(xhr.responseText); } catch (e) { data = null; }
      done(null, data);
    };
    xhr.onerror = function () { done('network', null); };
    xhr.ontimeout = function () { done('timeout', null); };
    try { xhr.send(JSON.stringify(body || {})); } catch (e) { done('network', null); }
  }

  function register(server, app, versionCode, versionName, done) {
    post(server, '/api/device/register/', {
      device_id: key(),
      name: name(),
      platform: 'android',
      app: app,
      version_code: versionCode || 0,
      version_name: versionName || ''
    }, done);
  }

  function showWait(status, retry) {
    var login = document.getElementById('login');
    var shell = document.getElementById('shell');
    var box = document.getElementById('device-wait');
    if (login) { login.hidden = true; }
    if (shell) { shell.hidden = true; }
    if (!box) { return; }
    box.hidden = false;
    var note = document.getElementById('device-wait-note');
    if (note) { note.textContent = MESSAGES[status] || MESSAGES.pending; }
    var shown = document.getElementById('device-wait-key');
    if (shown) { shown.textContent = key(); }
    var button = document.getElementById('device-retry');
    if (button) { button.onclick = function () { retry(); }; }
  }

  function hideWait() {
    var box = document.getElementById('device-wait');
    if (box) { box.hidden = true; }
  }

  // Registers this phone, then calls ready() only when the center has approved
  // it. A phone with no connection goes straight through: the sign-in form
  // reports the connection itself, and the server refuses nothing silently.
  function ensure(server, app, versionCode, versionName, ready) {
    if (!server) { ready(); return; }
    register(server, app, versionCode, versionName, function (err, data) {
      if (err) { ready(); return; }
      if (data && data.approved) { hideWait(); ready(); return; }
      showWait((data && data.status) || 'pending', function () {
        ensure(server, app, versionCode, versionName, ready);
      });
    });
  }

  SM.deviceKey = key;
  SM.deviceName = name;
  SM.registerDevice = register;
  SM.ensureDevice = ensure;
  SM.showDeviceWait = showWait;
  SM.hideDeviceWait = hideWait;
})(window.SM = window.SM || {});
