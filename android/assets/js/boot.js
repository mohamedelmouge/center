/* boot */
(function (SM) {
  'use strict';

  // من باقي التطبيق
  var KEY_CENTER = SM.KEY_CENTER;
  var KEY_SERVER = SM.KEY_SERVER;
  var KEY_STUDENT = SM.KEY_STUDENT;
  var KEY_TOKEN = SM.KEY_TOKEN;
  var state = SM.state;

  // دوال شاشات تانية
  var $ = function () { return SM.$.apply(this, arguments); };
  var checkUpdate = function () { return SM.checkUpdate.apply(this, arguments); };
  var doLogin = function () { return SM.doLogin.apply(this, arguments); };
  var loading = function () { return SM.loading.apply(this, arguments); };
  var normalizeServer = function () { return SM.normalizeServer.apply(this, arguments); };
  var openTab = function () { return SM.openTab.apply(this, arguments); };
  var read = function () { return SM.read.apply(this, arguments); };
  var showLogin = function () { return SM.showLogin.apply(this, arguments); };
  var showShell = function () { return SM.showShell.apply(this, arguments); };
  var signOut = function () { return SM.signOut.apply(this, arguments); };

  // ------------------------------------------------------------------ boot
  function boot() {
    state.server = normalizeServer(read(KEY_SERVER) || '');
    state.token = read(KEY_TOKEN) || '';
    try { state.student = JSON.parse(read(KEY_STUDENT) || 'null'); } catch (e) { state.student = null; }
    try { state.center = JSON.parse(read(KEY_CENTER) || 'null'); } catch (e) { state.center = null; }

    $('login-form').onsubmit = doLogin;
    $('logout-btn').onclick = function () { signOut('خرجت من الحساب.'); };

    var tabs = document.querySelectorAll('.tab');
    for (var i = 0; i < tabs.length; i++) {
      tabs[i].onclick = function () { openTab(this.getAttribute('data-tab')); };
    }

    if (state.server && state.token) {
      showShell();
      openTab('home');
      checkUpdate();
    } else {
      showLogin('');
    }
  }

  // Back button: leave the tab, or leave the app.
  window.appBack = function () {
    if ($('shell').hidden) { return 'exit'; }
    if (state.tab !== 'home') { openTab('home'); return 'handled'; }
    return 'exit';
  };

  // The version check runs on every launch, and again after signing in, so a
  // phone that was closed for a while learns about a new build immediately.
  window.appCheckUpdate = function () { checkUpdate(); };

  window.appReload = function () { openTab(state.tab); };

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', boot);
  } else {
    boot();
  }

  SM.boot = boot;
})(window.SM = window.SM || {});
