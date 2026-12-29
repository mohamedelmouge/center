/* server-setup — أول تشغيل: مفيش عنوان جوه التطبيق، فبنسأل عنه ونتأكد منه */
(function (SM) {
  'use strict';

  var KEY_SERVER = SM.KEY_SERVER;
  var state = SM.state;

  var $ = function () { return SM.$.apply(this, arguments); };
  var api = function () { return SM.api.apply(this, arguments); };
  var read = function () { return SM.read.apply(this, arguments); };
  var store = function () { return SM.store.apply(this, arguments); };
  var toast = function () { return SM.toast.apply(this, arguments); };

  function error(message) {
    var box = $('server-error');
    if (!box) { return; }
    if (message) { box.textContent = message; box.hidden = false; }
    else { box.hidden = true; }
  }

  function showServerSetup(message) {
    var login = $('login');
    if (login) { login.hidden = true; }
    if ($('shell')) { $('shell').hidden = true; }
    $('server-setup').hidden = false;
    $('server-input').value = ServerAddr.resolve(read(KEY_SERVER) || '');
    error(message || '');
  }

  // An address is only kept once a center's server answers at it.
  function saveServer(raw, done) {
    var address = ServerAddr.clean(raw);
    if (!address) {
      error('اكتب عنوان السيرفر زي http://192.168.1.10:8000');
      return;
    }
    var button = $('server-save');
    if (button) { button.disabled = true; button.textContent = 'بيتحقق…'; }

    function finish(message) {
      if (button) { button.disabled = false; button.textContent = 'تحقق واحفظ'; }
      if (message) { error(message); return; }
      state.server = address;
      store(KEY_SERVER, address);
      $('server-setup').hidden = true;
      if (done) { done(address); }
    }

    var previous = state.server;
    state.server = address;
    api('/api/manage/ping/', { method: 'GET' }, function (err, status, data) {
      state.server = previous;
      if (err) {
        finish(err === 'timeout'
          ? 'السيرفر ماردّش. اتأكد إن البرنامج شغّال على اللابتوب.'
          : 'مش قادر أوصل للعنوان ده. اتأكد إنه صح وإن الموبايل على نفس الواي فاي.');
        return;
      }
      if (status !== 200 || !ServerAddr.looksLikeServer(data)) {
        finish('العنوان ده مش سيرفر سنتر. اكتب عنوان اللابتوب اللي شغّال عليه البرنامج.');
        return;
      }
      finish('');
    });
  }

  // The scan button on this screen asks the phone's camera for a server code.
  function scan() {
    state.scanTarget = 'server';
    try { nativeScan().scan(); } catch (e) { toast('الكاميرا مش متاحة على الجهاز'); }
  }

  function wireServerSetup(after) {
    var form = $('server-form');
    if (!form) { return; }
    state.afterServerSave = after;
    form.onsubmit = function (event) {
      if (event) { event.preventDefault(); }
      saveServer($('server-input').value, after);
    };
    var button = $('scan-setup-btn');
    if (button) { button.onclick = scan; }
  }

  SM.showServerSetup = showServerSetup;
  SM.saveServer = saveServer;
  SM.wireServerSetup = wireServerSetup;
})(window.SM = window.SM || {});
