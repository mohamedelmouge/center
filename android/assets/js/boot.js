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

    // An install from before the center list keeps working: the center it is
    // signed into becomes the first row of the list.
    if (state.server && state.token) {
      SM.centers.remember({
        server: state.server,
        name: (state.center || {}).name || '',
        token: state.token,
        student: state.student,
        center: state.center
      });
    }

    state.role = read('sm.role') === 'teacher' ? 'teacher' : 'student';
    if (state.role === 'teacher') {
      try { state.teacher = JSON.parse(read('sm.teacher') || 'null'); } catch (e) { state.teacher = null; }
    }

    $('login-form').onsubmit = function (event) {
      if (state.teacherLogin) { SM.doTeacherLogin(event); return; }
      doLogin(event);
    };
    $('teacher-toggle').onclick = function () { SM.teacherMode(!state.teacherLogin); };
    $('center-name').onclick = function () {
      // المدرس في سنتر واحد، فمفيش قايمة يختار منها.
      if (state.role === 'teacher') { return; }
      SM.openCenters();
    };
    $('centers-add').onclick = function () { $('centers').hidden = true; showLogin(''); };
    $('centers-back').onclick = function () { SM.closeCenters(); };
    $('centers-list').onclick = function (event) {
      var node = event.target.closest ? event.target.closest('[data-open],[data-login]') : null;
      if (!node) { return; }
      if (node.hasAttribute('data-open')) { SM.pickCenter(node.getAttribute('data-open'), 'open'); return; }
      SM.pickCenter(node.getAttribute('data-login'), 'login');
    };
    $('logout-btn').onclick = function () {
      if (state.role === 'teacher') { SM.signOutTeacher('خرجت من الحساب.'); return; }
      signOut('خرجت من الحساب.');
    };

    // The exam screen's own buttons: start, next, previous, submit.
    document.getElementById('view').addEventListener('click', function (event) {
      var node = event.target.closest ? event.target.closest('[data-act]') : null;
      if (!node) { return; }
      var act = node.getAttribute('data-act');
      if (act === 'exam-open') { SM.openExam(node.getAttribute('data-id')); return; }
      if (act === 'exam-next') { SM.examMove(1); return; }
      if (act === 'exam-prev') { SM.examMove(-1); return; }
      if (act === 'exam-submit') { SM.submitExam(false); return; }
      if (act === 'exam-done') { SM.openTab('exam'); return; }
    });

    var tabs = document.querySelectorAll('.tab');
    for (var i = 0; i < tabs.length; i++) {
      tabs[i].onclick = function () { openTab(this.getAttribute('data-tab')); };
    }

    // No address is built into the app: a fresh install asks for one and does
    // not go further until the server answers.
    if (SM.server.needsSetup()) {
      SM.wireServerSetup(begin);
      SM.showServerSetup('');
      return;
    }
    SM.wireServerSetup(begin);
    begin();
  }

  // Everything that needs a server address starts here.
  function begin() {
    // The server refuses a phone it has not approved, so registration comes
    // first; the sign-in form reports a connection problem by itself.
    SM.ensureDevice(state.server, 'student', versionCode(), versionName(), function () {
      if (state.server && state.token && state.role === 'teacher') {
        showShell();
        SM.openTeacher();
        checkUpdate();
        return;
      }
      if (state.server && state.token) {
        showShell();
        openTab('home');
        checkUpdate();
        return;
      }
      showLogin('');
    });
  }

  // The build script writes these two into app.js; the server compares them.
  function versionCode() { return typeof APP_VERSION_CODE === 'number' ? APP_VERSION_CODE : 0; }
  function versionName() { return typeof APP_VERSION_NAME === 'string' ? APP_VERSION_NAME : ''; }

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
