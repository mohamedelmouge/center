/* device-data */
(function (SM) {
  'use strict';

  // من باقي التطبيق
  var KEY_CENTER = SM.KEY_CENTER;
  var KEY_STUDENT = SM.KEY_STUDENT;
  var KEY_TOKEN = SM.KEY_TOKEN;
  var state = SM.state;

  // دوال شاشات تانية
  var $ = function () { return SM.$.apply(this, arguments); };
  var api = function () { return SM.api.apply(this, arguments); };
  var esc = function () { return SM.esc.apply(this, arguments); };
  var openTab = function () { return SM.openTab.apply(this, arguments); };
  var renderHome = function () { return SM.renderHome.apply(this, arguments); };
  var signOut = function () { return SM.signOut.apply(this, arguments); };
  var store = function () { return SM.store.apply(this, arguments); };
  var studentLabel = function () { return SM.studentLabel.apply(this, arguments); };

  // ------------------------------------------------------------- chrome bits
  // ------------------------------------------------------- بياناته على الموبايل
  // نسخة من بياناته هو بس - مفيش أي طالب تاني ولا قايمة سنتر. بتتخزن بعد كل
  // تحميل ناجح، وبتتعرض لو مفيش نت. راجع assets/offline.js.
  var offline = (typeof window !== 'undefined' && window.Offline)
    ? new window.Offline({
        http: function (path, options, done) { api(path, options, done); }
      })
    : null;

  function clockLabel(iso) {
    var when = new Date(iso);
    if (isNaN(when.getTime())) { return ''; }
    var hours = when.getHours();
    var minutes = when.getMinutes();
    return (hours < 10 ? '0' : '') + hours + ':' + (minutes < 10 ? '0' : '') + minutes;
  }

  function cacheSnapshot() {
    if (!offline || !state.token) { return; }
    api('/api/sync/', { method: 'GET' }, function (err, status, data) {
      if (!err && status === 200 && data) { offline.saveSnapshot(data); }
    });
  }

  function renderCached() {
    if (!offline) { return false; }
    var snap = offline.snapshot();
    if (!snap) { return false; }
    renderHome({
      center: snap.center,
      student: snap.student,
      month: snap.month,
      grades: snap.grades || [],
      attendance: snap.attendance || [],
      payments: snap.payments || [],
      average: null,
      next_session: null
    });
    var view = $('view');
    var note = document.createElement('div');
    note.className = 'card';
    note.innerHTML = '<div class="hint-line">دي بياناتك المحفوظة على الموبايل — آخر تحديث ' +
      esc(clockLabel(offline.lastSync())) + '. هتتحدث لوحدها أول ما النت يرجع.</div>';
    view.insertBefore(note, view.firstChild);
    return true;
  }

  function showLogin(message) {
    state.role = 'student';
    state.token = '';
    store(KEY_TOKEN, null);
    $('shell').hidden = true;
    $('login').hidden = false;
    var box = $('login-error');
    if (message) { box.textContent = message; box.hidden = false; }
    else { box.hidden = true; }
    $('server').value = state.server || '';
    $('code').value = state.code || '';
    $('login-btn').disabled = false;
    $('login-btn').textContent = 'دخول';
  }

  function showShell() {
    $('login').hidden = true;
    $('shell').hidden = false;
    var center = state.center || {};
    if (state.role === 'teacher') {
      // المدرس ليه صفحة واحدة: فصوله وحساب الشهر. مفيش تبويبات.
      var teacher = state.teacher || {};
      $('me-name').textContent = teacher.name || 'مدرس';
      $('center-name').textContent = center.name || 'السنتر';
      $('tabbar').hidden = true;
      return;
    }
    var student = state.student || {};
    $('me-name').textContent = studentLabel(student);
    $('center-name').textContent = center.name || 'السنتر';
    $('tabbar').hidden = false;
  }

  function setTab(tab) {
    state.tab = tab;
    var lit = tab === 'videos' ? 'home' : tab;
    var buttons = document.querySelectorAll('.tab');
    for (var i = 0; i < buttons.length; i++) {
      var active = buttons[i].getAttribute('data-tab') === lit;
      buttons[i].className = 'tab' + (active ? ' active' : '');
    }
    window.scrollTo(0, 0);
  }

  function loading() {
    $('view').innerHTML =
      '<div class="card"><div class="skeleton"><i></i><i></i><i></i></div></div>' +
      '<div class="card"><div class="skeleton"><i></i><i></i><i></i></div></div>';
  }

  function errorBox(title, detail, retry) {
    $('view').innerHTML =
      '<div class="card"><div class="error-box">' +
      '<h2 style="font-size:15px">' + esc(title) + '</h2>' +
      '<p>' + esc(detail) + '</p>' +
      '<button class="btn small" type="button" id="retry-btn">جرّب تاني</button>' +
      '</div></div>';
    $('retry-btn').onclick = retry;
  }

  function networkError(err) {
    var detail = err === 'timeout'
      ? 'السيرفر بطّأ في الرد. اتأكد إن اللابتوب شغّال والواي فاي متوصل.'
      : 'مش قادر أوصل للسيرفر. اتأكد إن البرنامج شغّال على اللابتوب وإن الموبايل على نفس الشبكة، وإن العنوان مكتوب صح.';
    errorBox('مفيش اتصال', detail, function () { openTab(state.tab); });
  }

  function load(path, render) {
    loading();
    api(path, { method: 'GET' }, function (err, status, data) {
      if (err) {
        if (path === '/api/home/' && renderCached()) { return; }
        networkError(err);
        return;
      }
      if (status === 401) {
        // The message names the center: a student with two centers is never
        // left guessing which one signed him out.
        var name = (state.center && state.center.name) || SM.centers.nameOf(state.server);
        SM.centers.markStale(state.server);
        showLogin(SM.centers.expiredMessage(name));
        return;
      }
      if (status === 403) {
        errorBox('الحساب مش حساب طالب', (data && data.error) || 'كلّم إدارة السنتر.', function () { signOut(); });
        return;
      }
      if (status !== 200 || !data) {
        errorBox('حصلت مشكلة', (data && data.error) || 'السيرفر رد بشكل غير متوقع (' + status + ').',
          function () { openTab(state.tab); });
        return;
      }
      if (data.student) { state.student = data.student; store(KEY_STUDENT, JSON.stringify(data.student)); }
      if (data.center) { state.center = data.center; store(KEY_CENTER, JSON.stringify(data.center)); showShell(); }
      render(data);
      if (path === '/api/home/') { cacheSnapshot(); }
    });
  }

  SM.clockLabel = clockLabel;
  SM.cacheSnapshot = cacheSnapshot;
  SM.renderCached = renderCached;
  SM.showLogin = showLogin;
  SM.showShell = showShell;
  SM.setTab = setTab;
  SM.loading = loading;
  SM.errorBox = errorBox;
  SM.networkError = networkError;
  SM.load = load;
  SM.offline = offline;
})(window.SM = window.SM || {});
