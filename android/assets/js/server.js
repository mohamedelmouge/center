/* server — عنوان السنتر: مفيش عنوان جوه التطبيق، أول تشغيل بيسأل عنه */
(function (SM) {
  'use strict';

  var KEY_SERVER = SM.KEY_SERVER;
  var state = SM.state;

  var $ = function () { return SM.$.apply(this, arguments); };
  var api = function () { return SM.api.apply(this, arguments); };
  var normalizeServer = function () { return SM.normalizeServer.apply(this, arguments); };
  var store = function () { return SM.store.apply(this, arguments); };

  // Any of the three doors answers this with its own name, so the app can tell
  // a center's server from a web page that happens to be on the same network.
  var APPS = { student: 1, teacher: 1, manager: 1 };

  function looksLikeServer(body) {
    return !!(body && body.api === 1 && APPS[String(body.app || '')]);
  }

  function saved() {
    return normalizeServer(SM.read(KEY_SERVER) || '');
  }

  function needsSetup() {
    return !saved();
  }

  function showServerError(message) {
    var box = $('server-error');
    if (!box) { return; }
    if (message) { box.textContent = message; box.hidden = false; }
    else { box.hidden = true; }
  }

  function showServerSetup(message) {
    state.serverReady = false;
    $('login').hidden = true;
    $('shell').hidden = true;
    if ($('centers')) { $('centers').hidden = true; }
    $('server-setup').hidden = false;
    $('server-input').value = saved();
    showServerError(message || '');
  }

  // A saved address is only kept once the server answers as one of ours.
  function saveServer(raw, done) {
    var address = normalizeServer(raw);
    if (!address) {
      showServerError('اكتب عنوان السيرفر زي http://192.168.1.10:8000');
      return;
    }
    var button = $('server-save');
    if (button) { button.disabled = true; button.textContent = 'بيتحقق…'; }
    function finish(message) {
      if (button) { button.disabled = false; button.textContent = 'تحقق واحفظ'; }
      if (message) { showServerError(message); return; }
      state.server = address;
      state.serverReady = true;
      store(KEY_SERVER, address);
      $('server-setup').hidden = true;
      if (done) { done(address); }
    }
    // The ping goes to the address being tested, not to the saved one.
    var previous = state.server;
    state.server = address;
    api('/api/ping/', { method: 'GET' }, function (err, status, data) {
      state.server = previous;
      if (err) {
        finish(err === 'timeout'
          ? 'السيرفر ماردّش. اتأكد إن البرنامج شغّال على اللابتوب.'
          : 'مش قادر أوصل للعنوان ده. اتأكد إنه صح وإن الموبايل على نفس الواي فاي.');
        return;
      }
      if (status !== 200 || !looksLikeServer(data)) {
        finish('العنوان ده مش سيرفر سنتر. اكتب عنوان اللابتوب اللي شغّال عليه البرنامج.');
        return;
      }
      finish('');
    });
  }

  function wireServerSetup(onSaved) {
    var form = $('server-form');
    if (!form) { return; }
    form.onsubmit = function (event) {
      if (event) { event.preventDefault(); }
      saveServer($('server-input').value, onSaved);
    };
    var change = $('server-change');
    if (change) {
      change.onclick = function () { showServerSetup(''); };
    }
  }

  SM.server = {
    saved: saved,
    needsSetup: needsSetup,
    save: saveServer,
    looksLikeServer: looksLikeServer
  };
  SM.showServerSetup = showServerSetup;
  SM.wireServerSetup = wireServerSetup;
})(window.SM = window.SM || {});
