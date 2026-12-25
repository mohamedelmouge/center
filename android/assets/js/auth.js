/* auth */
(function (SM) {
  'use strict';

  // من باقي التطبيق
  var KEY_CENTER = SM.KEY_CENTER;
  var KEY_SERVER = SM.KEY_SERVER;
  var KEY_STUDENT = SM.KEY_STUDENT;
  var KEY_TOKEN = SM.KEY_TOKEN;
  var offline = SM.offline;
  var state = SM.state;

  // دوال شاشات تانية
  var $ = function () { return SM.$.apply(this, arguments); };
  var api = function () { return SM.api.apply(this, arguments); };
  var checkUpdate = function () { return SM.checkUpdate.apply(this, arguments); };
  var normalizeServer = function () { return SM.normalizeServer.apply(this, arguments); };
  var openTab = function () { return SM.openTab.apply(this, arguments); };
  var showLogin = function () { return SM.showLogin.apply(this, arguments); };
  var showShell = function () { return SM.showShell.apply(this, arguments); };
  var store = function () { return SM.store.apply(this, arguments); };

  // ------------------------------------------------------------------ auth
  function signOut(message) {
    if (offline) { offline.clear(); }
    if (state.token) {
      var token = state.token;
      api('/api/logout/', { method: 'POST' }, function () { void token; });
    }
    // الخروج من سنتر واحد بيسيبه في القايمة محتاج دخول، ومش بيمسح باقي السناتر.
    if (state.server) { SM.centers.markStale(state.server); }
    state.student = null;
    state.center = null;
    store(KEY_STUDENT, null);
    store(KEY_CENTER, null);
    showLogin(message || '');
  }

  function doLogin(event) {
    if (event) { event.preventDefault(); }
    var server = normalizeServer($('server').value);
    var code = String($('code').value || '').trim();
    var password = String($('password').value || '');
    var box = $('login-error');

    if (!server) { box.textContent = 'اكتب عنوان السيرفر زي http://192.168.1.10:8000'; box.hidden = false; return; }
    if (!code || !password) { box.textContent = 'اكتب رقم الطالب وكلمة السر.'; box.hidden = false; return; }

    state.server = server;
    state.code = code;
    state.token = '';
    store(KEY_SERVER, server);
    box.hidden = true;

    var button = $('login-btn');
    button.disabled = true;
    button.textContent = 'بيدخل…';

    api('/api/login/', { method: 'POST', body: { code: code, password: password } },
      function (err, status, data) {
        button.disabled = false;
        button.textContent = 'دخول';
        if (err) {
          box.textContent = err === 'timeout'
            ? 'السيرفر ماردّش. اتأكد إن البرنامج شغّال على اللابتوب.'
            : 'مش قادر أوصل للسيرفر. اتأكد من العنوان ومن نفس شبكة الواي فاي.';
          box.hidden = false;
          return;
        }
        if (status !== 200 || !data || !data.token) {
          box.textContent = (data && data.error) || 'حصلت مشكلة في الدخول (' + status + ').';
          box.hidden = false;
          return;
        }
        state.token = data.token;
        state.student = data.student || null;
        state.center = data.center || null;
        store(KEY_TOKEN, state.token);
        store(KEY_STUDENT, JSON.stringify(state.student || {}));
        store(KEY_CENTER, JSON.stringify(state.center || {}));
        SM.centers.remember({
          server: state.server,
          name: (data.center || {}).name || '',
          token: state.token,
          student: state.student,
          center: data.center || null
        });
        $('password').value = '';
        showShell();
        openTab('home');
        checkUpdate();
      });
  }

  SM.signOut = signOut;
  SM.doLogin = doLogin;
})(window.SM = window.SM || {});
