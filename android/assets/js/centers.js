/* centers — السناتر اللي الطالب داخل عليها، واختيار واحد منهم */
(function (SM) {
  'use strict';

  // من باقي التطبيق
  var KEY_CENTER = SM.KEY_CENTER;
  var KEY_CENTERS = 'sm.centers';
  var KEY_SERVER = SM.KEY_SERVER;
  var KEY_STUDENT = SM.KEY_STUDENT;
  var KEY_TOKEN = SM.KEY_TOKEN;
  var state = SM.state;

  // دوال شاشات تانية
  var $ = function () { return SM.$.apply(this, arguments); };
  var esc = function () { return SM.esc.apply(this, arguments); };
  var openTab = function () { return SM.openTab.apply(this, arguments); };
  var read = function () { return SM.read.apply(this, arguments); };
  var showLogin = function () { return SM.showLogin.apply(this, arguments); };
  var showShell = function () { return SM.showShell.apply(this, arguments); };
  var store = function () { return SM.store.apply(this, arguments); };

  // ------------------------------------------------------------- the list
  // عنوان السنتر هو هويته على الموبايل: السنتر اللي على /c/<slug>/ عنوانه
  // بيخصه، فمفيش حاجة تانية محتاجة تتخزن عنه.
  function key(server) {
    return String(server || '').trim().replace(/\/+$/, '');
  }

  function usable(row) {
    return !!(row && typeof row.server === 'string' && row.server);
  }

  function parse(raw) {
    try {
      var rows = JSON.parse(raw || '[]');
      return Array.isArray(rows) ? rows.filter(usable) : [];
    } catch (e) { return []; }
  }

  function list() { return parse(read(KEY_CENTERS)); }

  function save(rows) { store(KEY_CENTERS, JSON.stringify(rows)); }

  function find(server) {
    var wanted = key(server);
    var rows = list();
    for (var i = 0; i < rows.length; i++) {
      if (key(rows[i].server) === wanted) { return rows[i]; }
    }
    return null;
  }

  function remember(entry) {
    var row = {
      server: key(entry.server),
      name: String(entry.name || ''),
      token: entry.token || '',
      student: entry.student || null,
      center: entry.center || null,
      stale: false
    };
    var rows = list().filter(function (item) { return key(item.server) !== row.server; });
    rows.push(row);
    save(rows);
    return row;
  }

  function forget(server) {
    save(list().filter(function (row) { return key(row.server) !== key(server); }));
  }

  function markStale(server) {
    save(list().map(function (row) {
      if (key(row.server) !== key(server)) { return row; }
      row.token = '';
      row.stale = true;
      return row;
    }));
  }

  // ------------------------------------------------------------- switching
  function activate(server) {
    var row = find(server);
    if (!row) { return false; }
    state.server = row.server;
    state.token = row.token || '';
    state.student = row.student || null;
    state.center = row.center || null;
    store(KEY_SERVER, state.server);
    store(KEY_TOKEN, state.token);
    store(KEY_STUDENT, row.student ? JSON.stringify(row.student) : null);
    store(KEY_CENTER, row.center ? JSON.stringify(row.center) : null);
    // بيانات سنتر تاني محفوظة على الموبايل ما تظهرش أبدًا بعد التبديل.
    if (SM.offline) { SM.offline.clear(); }
    showShell();
    openTab('home');
    return true;
  }

  function nameOf(server) {
    var row = find(server);
    return (row && row.name) || '';
  }

  function expiredMessage(name) {
    var label = String(name || '').trim();
    return label
      ? 'المفتاح خلص في ' + label + '. سجّل الدخول تاني للسنتر ده.'
      : 'المفتاح خلص. سجّل الدخول تاني.';
  }

  // ------------------------------------------------------------- the screen
  function rowHtml(row) {
    var name = row.name || 'سنتر';
    var action = row.stale || !row.token
      ? '<button class="btn small" type="button" data-login="' + esc(row.server) + '">دخول</button>'
      : '<button class="btn small" type="button" data-open="' + esc(row.server) + '">افتح</button>';
    var note = row.stale || !row.token ? '<span class="badge bad">محتاج دخول</span>' : '';
    return '<div class="row"><div class="main"><div class="title">' + esc(name) + '</div>' +
      '<div class="sub" dir="ltr">' + esc(row.server) + '</div></div>' +
      '<div class="side">' + note + ' ' + action + '</div></div>';
  }

  function renderCenters() {
    var rows = list();
    var box = $('centers-list');
    if (!box) { return; }
    box.innerHTML = rows.length
      ? rows.map(rowHtml).join('')
      : '<div class="empty">لسه مسجلتش في أي سنتر.</div>';
  }

  function openCenters() {
    if (!list().length) { showLogin(''); return; }
    renderCenters();
    $('shell').hidden = true;
    $('centers').hidden = false;
  }

  function closeCenters() {
    $('centers').hidden = true;
    if (state.token) { showShell(); } else { showLogin(''); }
  }

  function pick(server, action) {
    if (action === 'login') {
      state.server = key(server);
      $('centers').hidden = true;
      showLogin('ادخل على السنتر ده بكلمة السر بتاعته.');
      return;
    }
    activate(server);
  }

  SM.centers = {
    list: list, save: save, find: find, remember: remember, forget: forget,
    markStale: markStale, activate: activate, nameOf: nameOf,
    expiredMessage: expiredMessage
  };
  SM.openCenters = openCenters;
  SM.closeCenters = closeCenters;
  SM.renderCenters = renderCenters;
  SM.pickCenter = pick;
})(window.SM = window.SM || {});
