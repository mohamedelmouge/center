/* إدارة السنتر — تطبيق الموبايل.
   كل رقم واسم وحالة بتيجي من السيرفر (center/api_manager.py) من نفس قاعدة بيانات
   السنتر اللي المتصفح بيشتغل عليها. الواجهة هنا بترسم بس، ومفيش أي بيانات مكتوبة
   جوه التطبيق غير نصوص الشاشات نفسها. */
(function () {
  'use strict';

  // The server reads this when publishing a build, so the manager slot can
  // never take the student app by mistake.
  var APP_ID = 'manager';

  var KEY_SERVER = 'sm.server';
  // Kept in step with the manifest by build_apk.sh; the server compares against it.
  var APP_VERSION_CODE = 21;
  var APP_VERSION_NAME = '3.0';
  var KEY_DEVICE = 'sm.device';
  var KEY_TOKEN = 'sm.mtoken';
  var KEY_USER = 'sm.muser';
  var KEY_MANAGER = 'sm.manager';
  var KEY_CENTER = 'sm.center';

  var state = {
    server: '',
    token: '',
    username: '',
    manager: null,
    center: null,
    options: null,
    tab: 'home',
    query: '',
    lastScan: null,
    scanQueue: [],
    bulkMode: false,
    lastScanCode: '',
    scanSubmit: null,
    online: true
  };

  var history = [];
  var groupsCache = null;

  // ------------------------------------------------------------------ utils
  function $(id) { return document.getElementById(id); }

  // The Android shell exposes AndroidApp.scan(); a plain browser has no camera button.
  function nativeScan() {
    return (window.AndroidApp && typeof window.AndroidApp.scan === 'function') ? window.AndroidApp : null;
  }

  function esc(value) {
    return String(value === null || value === undefined ? '' : value)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
  }

  function store(key, value) {
    try {
      if (value === null) { window.localStorage.removeItem(key); }
      else { window.localStorage.setItem(key, value); }
    } catch (e) { /* storage blocked: the session still works */ }
  }

  function read(key) {
    try { return window.localStorage.getItem(key); } catch (e) { return null; }
  }

  // ------------------------------------------------------- work without a server
  // The phone keeps a snapshot of the center's data and a queue of the scans it
  // made with no server. See assets/offline.js for the store itself.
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

  var autoTimer = null;

  function paintSync() {
    var box = $('sync-pill');
    if (!box || !offline) { return; }
    var waiting = offline.pendingCount();
    var review = offline.reviewCount();
    var last = offline.lastSync();
    var age = offline.ageHours();
    var bits = [state.online ? 'متصل' : 'غير متصل'];
    if (last) { bits.push('آخر تحديث ' + clockLabel(last)); }
    if (waiting) { bits.push(waiting + ' بانتظار المزامنة'); }
    if (review) { bits.push(review + ' محتاج مراجعة'); }
    if (age !== null && age > 72) { bits.push('البيانات قديمة'); }
    box.textContent = bits.join(' · ');
    box.className = 'topbar-sync' + (state.online ? '' : ' offline') + (waiting ? ' pending' : '');
  }

  // The address is the server's to set. The phone only ever follows it.
  function adoptServerAddress(body) {
    var next = ServerAddr.fromSnapshot(body);
    if (!next || next === state.server) { return; }
    state.server = next;
    store(KEY_SERVER, next);
    paintServerShown();
  }

  // The newest build lives on the server. Nothing is downloaded from chat.
  function deviceKey() {
    var key = read(KEY_DEVICE) || '';
    if (!key) {
      key = 'd-' + Math.random().toString(36).slice(2, 10) + Date.now().toString(36).slice(-4);
      store(KEY_DEVICE, key);
    }
    return key;
  }

  function deviceName() {
    var manager = state.manager || {};
    return String(manager.name || manager.username || state.username || 'موبايل');
  }

  function checkUpdate() {
    if (!state.server) { return; }
    var pending = offline ? offline.pendingCount() : 0;
    var query = '?device=' + encodeURIComponent(deviceKey()) +
      '&device_name=' + encodeURIComponent(deviceName()) +
      '&version_code=' + APP_VERSION_CODE + '&version_name=' + encodeURIComponent(APP_VERSION_NAME) +
      '&pending=' + pending;
    api('/api/app/latest/' + query, {}, function (error, status, body) {
      if (error || status !== 200 || !body || !body.published) { return; }
      var newer = body.version_code && body.version_code > APP_VERSION_CODE;
      if (!newer && !body.targeted) { return; }
      var bar = $('update-bar');
      if (!bar) { return; }
      bar.hidden = false;
      bar.innerHTML = '<span>فيه نسخة جديدة ' + esc(body.version_name || '') + '</span>' +
        '<a class="btn small" id="update-link" href="' + esc(body.url) + '">نزّل</a>';
    });
  }

  function paintServerShown() {
    var box = $('server-shown');
    if (box) { box.textContent = state.server || ServerAddr.DEFAULT; }
  }

  function refreshSnapshot(done) {
    if (!offline || !state.token || !state.server) { if (done) { done(false); } return; }
    var who = '?device=' + encodeURIComponent(deviceKey()) +
      '&device_name=' + encodeURIComponent(deviceName()) +
      '&version_code=' + APP_VERSION_CODE + '&version_name=' + encodeURIComponent(APP_VERSION_NAME) +
      '&pending=' + (offline ? offline.pendingCount() : 0);
    api('/api/manage/sync/' + who, {}, function (error, status, body) {
      var ok = !error && status === 200 && body;
      if (ok) {
        offline.saveSnapshot(body);
        state.online = true;
        adoptServerAddress(body);
      }
      else if (error) { state.online = false; }
      paintSync();
      if (done) { done(ok); }
    });
  }

  function runSync(done) {
    if (!offline) { if (done) { done(); } return; }
    if (state.syncing) { if (done) { done(); } return; }
    state.syncing = true;
    state.lastAttemptAt = Date.now();
    offline.sync(function (error, body) {
      state.syncing = false;
      if (!error) { state.online = true; }
      paintSync();
      if (done) { done(error, body); }
      else if (!error) { armAutoSync(); }
    });
  }

  // Push the queue by itself: on open, when the connection comes back, when the
  // app returns to the front, and every minute while anything is still waiting.
  function armAutoSync() {
    if (autoTimer) { clearTimeout(autoTimer); autoTimer = null; }
    if (!offline) { return; }
    var decision = AutoSync.plan({
      pending: offline.pendingCount(),
      online: state.online !== false && (typeof navigator === 'undefined' || navigator.onLine !== false),
      syncing: state.syncing,
      now: Date.now(),
      lastAttemptAt: state.lastAttemptAt || 0
    });
    if (decision.act === 'sync') {
      runSync();
      return;
    }
    if (decision.act === 'wait' && decision.delay > 0) {
      autoTimer = setTimeout(armAutoSync, decision.delay);
    }
  }

  function makeupButtonHTML(result) {
    var data = (result && result.data) || {};
    if (result.status !== 409 || data.status !== 'not_enrolled') { return ''; }
    return '<button class="btn" id="makeup-btn" type="button" style="margin-top:6px">سجّله تعويض</button>';
  }

  function renderScan(result) {
    var box = $('scan-result');
    if (!box) { return; }
    box.innerHTML = scanResultHTML(result) + makeupButtonHTML(result);
    var makeup = $('makeup-btn');
    if (!makeup) { return; }
    makeup.onclick = function () {
      makeup.disabled = true;
      send('/api/manage/attendance/makeup/', { code: state.lastScanCode },
        function (status, body) {
          makeup.disabled = false;
          state.lastScan = { status: status, data: body || {} };
          renderScan(state.lastScan);
          toast((body && body.message) || 'تم');
        });
    };
  }

  /* A scan with no server: answered from the snapshot, kept in the queue. */
  function offlineScan(code) {
    state.online = false;
    if (!offline) { toast('مفيش اتصال ومفيش بيانات محفوظة'); return; }
    var answer = offline.resolve(code);
    var result;
    if (answer.status === 'ok') {
      offline.queue(answer.student.code, answer.group.code);
      armAutoSync();
      result = {
        status: 200,
        data: {
          status: 'ok',
          message: 'تم تسجيل حضور ' + answer.student.name + ' — ' + answer.group.name
            + ' (هيترفع للسيرفر لما النت يرجع)'
        }
      };
    } else if (answer.status === 'already') {
      result = {
        status: 200,
        data: { status: 'already', message: answer.student.name + ' مسجل بالفعل في ' + answer.group.name }
      };
    } else if (answer.status === 'not_enrolled') {
      result = {
        status: 409,
        data: {
          status: 'not_enrolled',
          message: answer.student.name + ' مش مسجل في ' + answer.group.name
        }
      };
    } else if (answer.status === 'unknown') {
      result = { status: 404, data: { status: 'unknown', message: 'كود غير موجود: ' + answer.code } };
    } else if (answer.status === 'no_data') {
      result = { status: 400, data: { status: 'no_data', message: 'مفيش بيانات محفوظة على الموبايل. وصّل بالسيرفر مرة واحدة.' } };
    } else {
      result = { status: 400, data: { status: answer.status, message: 'مش قادر أقرا الكارت من البيانات المحفوظة' } };
    }
    state.lastScan = result;
    renderScan(result);
    paintSync();
  }

  function money(value) { return value && value.label ? value.label : '—'; }

  function amount(value) { return Number((value && value.value) || 0) || 0; }

  function toast(text) {
    var box = $('toast');
    box.textContent = text;
    box.hidden = false;
    window.clearTimeout(toast._timer);
    toast._timer = window.setTimeout(function () { box.hidden = true; }, 3400);
  }

  function closestAttr(node, attr) {
    while (node && node !== document) {
      if (node.getAttribute && node.getAttribute(attr) !== null) { return node; }
      node = node.parentNode;
    }
    return null;
  }

  // Arabic counts: 1 / 2 / 3-10 / 11+ each take a different form.
  function count(n, one, two, few, many) {
    n = Number(n) || 0;
    if (n === 1) { return one; }
    if (n === 2) { return two; }
    if (n >= 3 && n <= 10) { return n + ' ' + few; }
    return n + ' ' + many;
  }

  // ------------------------------------------------------------------ http
  function normalizeServer(raw) {
    var value = String(raw || '').trim().replace(/\/+$/, '');
    if (!value) { return ''; }
    if (!/^https?:\/\//i.test(value)) { value = 'http://' + value; }
    if (!/^https?:\/\/[^\s\/]+/i.test(value)) { return ''; }
    return value;
  }

  function api(path, options, done) {
    var xhr = new XMLHttpRequest();
    var opts = options || {};
    try {
      xhr.open(opts.method || 'GET', state.server + path, true);
    } catch (e) {
      done('network', 0, null);
      return;
    }
    xhr.timeout = 20000;
    if (state.token) { xhr.setRequestHeader('Authorization', 'Bearer ' + state.token); }
    if (opts.body) { xhr.setRequestHeader('Content-Type', 'application/json'); }
    xhr.onload = function () {
      var data = null;
      try { data = JSON.parse(xhr.responseText); } catch (e) { data = null; }
      done(null, xhr.status, data);
    };
    xhr.onerror = function () { done('network', 0, null); };
    xhr.ontimeout = function () { done('timeout', 0, null); };
    try {
      xhr.send(opts.body ? JSON.stringify(opts.body) : null);
    } catch (e) {
      done('network', 0, null);
    }
  }

  // ------------------------------------------------------------- chrome bits
  function showLogin(message) {
    state.token = '';
    store(KEY_TOKEN, null);
    history = [];
    $('shell').hidden = true;
    $('login').hidden = false;
    var box = $('login-error');
    if (message) { box.textContent = message; box.hidden = false; }
    else { box.hidden = true; }
    paintServerShown();
    $('username').value = state.username || '';
    $('login-btn').disabled = false;
    $('login-btn').textContent = 'دخول';
  }

  function paintTopbar() {
    var manager = state.manager || {};
    var center = state.center || {};
    $('me-name').textContent = manager.name || (manager.assistant ? 'مساعد السنتر' : 'مدير السنتر');
    $('center-name').textContent = center.name || 'السنتر';
    paintRole();
  }

  function showShell() {
    $('login').hidden = true;
    $('shell').hidden = false;
    paintTopbar();
  }

  function setTab(tab) {
    state.tab = tab;
    var buttons = document.querySelectorAll('.tab');
    for (var i = 0; i < buttons.length; i++) {
      var active = buttons[i].getAttribute('data-tab') === tab;
      buttons[i].className = 'tab' + (active ? ' active' : '');
    }
  }

  function setView(html) {
    $('view').innerHTML = html;
    window.scrollTo(0, 0);
  }

  function loading() {
    setView(
      '<div class="card"><div class="skeleton"><i></i><i></i><i></i></div></div>' +
      '<div class="card"><div class="skeleton"><i></i><i></i><i></i></div></div>'
    );
  }

  function errorBox(title, detail, retry) {
    setView(
      '<div class="card"><div class="error-box">' +
      '<h2 style="font-size:15px">' + esc(title) + '</h2>' +
      '<p>' + esc(detail) + '</p>' +
      '<button class="btn small" type="button" id="retry-btn">جرّب تاني</button>' +
      '</div></div>'
    );
    $('retry-btn').onclick = retry;
  }

  function networkError(err) {
    var detail = err === 'timeout'
      ? 'السيرفر بطّأ في الرد. اتأكد إن اللابتوب شغّال والواي فاي متوصل.'
      : 'مش قادر أوصل للسيرفر. اتأكد إن البرنامج شغّال على اللابتوب وإن الموبايل على نفس الشبكة، وإن العنوان مكتوب صح.';
    errorBox('مفيش اتصال', detail, function () { refreshCurrent(); });
  }

  function sessionEnded(message) {
    showLogin(message || 'انتهت الجلسة. سجّل الدخول تاني.');
  }

  // ------------------------------------------------------------- navigation
  function show(screen) {
    history.push(screen);
    screen();
  }

  function refreshCurrent() {
    if (!history.length) { return; }
    history[history.length - 1]();
  }

  function goBack() {
    if (history.length > 1) {
      history.pop();
      history[history.length - 1]();
      return true;
    }
    return false;
  }

  // The Android back button asks this: "back" stays in the app, "exit" closes it.
  window.appBack = function () {
    if ($('shell').hidden) { return 'exit'; }
    return goBack() ? 'back' : 'exit';
  };

  // A counter assistant: attendance and collecting only. The money and reports
  // tabs are taken off his bar, and the server refuses those pages anyway.
  function isAssistant() {
    return !!(state.manager && state.manager.assistant);
  }

  function paintRole() {
    var assistant = isAssistant();
    var buttons = document.querySelectorAll('.tab');
    for (var i = 0; i < buttons.length; i++) {
      var name = buttons[i].getAttribute('data-tab');
      var hidden = assistant && (name === 'money' || name === 'reports');
      buttons[i].hidden = hidden;
      buttons[i].style.display = hidden ? 'none' : '';
    }
    document.body.setAttribute('data-role', assistant ? 'assistant' : 'manager');
  }

  function goTab(tab) {
    if (isAssistant() && (tab === 'money' || tab === 'reports')) { tab = 'home'; }
    if (tab === 'notices') { return openNotices(); }
    setTab(tab);
    history = [];
    if (tab === 'home') { show(screenHome); }
    else if (tab === 'attendance') { show(screenAttendance); }
    else if (tab === 'students') { show(screenStudents); }
    else if (tab === 'money') { show(screenMoney); }
    else { show(screenReports); }
  }

  // ------------------------------------------------------------- data loads
  function load(path, render) {
    loading();
    api(path, { method: 'GET' }, function (err, status, data) {
      if (err) { networkError(err); return; }
      if (status === 401) { sessionEnded(); return; }
      if (status === 403) {
        var code = (data && data.code) || '';
        if (code === 'assistant_forbidden' || code === 'assistant_scope') {
          toast((data && data.error) || 'الحساب ده مش مسموح له بالحاجة دي.');
          goTab('home');
          return;
        }
        sessionEnded((data && data.error) || 'الحساب ده مش حساب إدارة.');
        return;
      }
      if (status !== 200 || !data) {
        errorBox('حصلت مشكلة', (data && data.error) || 'السيرفر رد بشكل غير متوقع (' + status + ').',
          function () { refreshCurrent(); });
        return;
      }
      if (data.center) { state.center = data.center; store(KEY_CENTER, JSON.stringify(data.center)); paintTopbar(); }
      if (data.manager) { state.manager = data.manager; store(KEY_MANAGER, JSON.stringify(data.manager)); paintTopbar(); }
      render(data);
    });
  }

  // A load that does not paint the screen (used to fill the forms).
  function fetchJSON(path, cb) {
    api(path, { method: 'GET' }, function (err, status, data) {
      if (err) { networkError(err); return; }
      if (status === 401) { sessionEnded(); return; }
      if (status !== 200 || !data) { toast((data && data.error) || 'تعذّر تحميل البيانات'); return; }
      cb(data);
    });
  }

  function send(path, body, done) {
    api(path, { method: 'POST', body: body || {} }, function (err, status, data) {
      if (err) { networkError(err); return; }
      if (status === 401) { sessionEnded(); return; }
      if (status === 403) { sessionEnded((data && data.error) || 'الحساب ده مش حساب إدارة.'); return; }
      done(status, data);
    });
  }

  function ensureOptions(cb) {
    if (state.options) { cb(state.options); return; }
    fetchJSON('/api/manage/me/', function (data) {
      state.options = data.options || { pay_types: [], payment_kinds: [] };
      if (data.manager) { state.manager = data.manager; store(KEY_MANAGER, JSON.stringify(data.manager)); paintTopbar(); }
      cb(state.options);
    });
  }

  function ensureGroups(cb) {
    if (groupsCache) { cb(groupsCache); return; }
    fetchJSON('/api/manage/groups/', function (data) {
      groupsCache = data.groups || [];
      cb(groupsCache);
    });
  }

  // ------------------------------------------------------------- fragments
  function badge(text, tone) {
    return '<span class="badge ' + (tone || 'neutral') + '">' + esc(text) + '</span>';
  }

  function stat(label, value, hint, cls) {
    return '<div class="stat' + (cls ? ' ' + cls : '') + '">' +
      '<div class="label">' + esc(label) + '</div>' +
      '<div class="value" style="font-size:17px">' + esc(value) + '</div>' +
      (hint ? '<div class="hint">' + esc(hint) + '</div>' : '') +
      '</div>';
  }

  function mini(value, label) {
    return '<div class="mini"><div class="v">' + esc(value === undefined || value === null ? 0 : value) + '</div>' +
      '<div class="l">' + esc(label) + '</div></div>';
  }

  function cell(label, value) {
    return '<div class="cell"><div class="k">' + esc(label) + '</div><div class="v">' + esc(value || '—') + '</div></div>';
  }

  function empty(text) { return '<div class="empty">' + esc(text) + '</div>'; }

  function section(title, body, headExtra) {
    return '<div class="section">' +
      '<div class="section-head"><h2>' + esc(title) + '</h2>' + (headExtra || '') + '</div>' +
      '<div class="section-body tight">' + body + '</div>' +
      '</div>';
  }

  function subHead(title) {
    return '<div class="sub-head">' +
      '<button class="back-btn" type="button" data-act="back">' +
      '<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M15 6l-6 6 6 6"/></svg>' +
      'رجوع</button>' +
      '<div class="sub-title">' + esc(title) + '</div>' +
      '</div>';
  }

  function groupTone(group) {
    var total = group.students || 0;
    var present = group.present || 0;
    return (total > 0 && present >= total) ? 'ok' : (present ? 'warn' : 'neutral');
  }

  // "3 / 5" is two numbers around a neutral slash: inside an RTL line the
  // browser would show them swapped, so the count keeps its own direction.
  function groupCount(group) {
    return '<span dir="ltr">' + esc((group.present || 0) + ' / ' + (group.students || 0)) + '</span>';
  }

  function groupRow(group) {
    var line = [group.teacher, group.time, group.days].filter(function (part) { return !!part; }).join(' • ');
    return '<div class="row tap" id="grow-' + esc(group.id) + '" data-act="group" data-id="' + esc(group.id) + '">' +
      '<div class="main"><div class="title">' + esc(group.name) + '</div>' +
      '<div class="sub">' + esc(line || 'من غير مدرس أو ميعاد') + '</div></div>' +
      '<div class="side"><span class="badge ' + groupTone(group) + '">' + groupCount(group) + '</span></div>' +
      '</div>';
  }

  // After a scan or a mark the row updates in place: no reload, no re-render.
  function patchGroupRow(group) {
    var row = $('grow-' + group.id);
    if (!row) { return; }
    var box = row.querySelector('.side .badge');
    if (box) {
      box.className = 'badge ' + groupTone(group);
      box.innerHTML = groupCount(group);
    }
  }

  function studentRow(row) {
    var pay = row.paid === true ? badge('مدفوع', 'ok')
      : row.paid === false ? badge('ناقص', 'bad')
      : badge('بالحصة', 'neutral');
    return '<div class="row tap" data-act="student" data-id="' + esc(row.id) + '">' +
      '<div class="main"><div class="title">' + esc(row.name) + '</div>' +
      '<div class="sub">كود ' + esc(row.code) + (row.group ? ' • ' + esc(row.group) : ' • من غير مجموعة') +
      (row.school_label ? ' • ' + esc(row.school_label) : '') + '</div></div>' +
      '<div class="side"><div class="pill-row" style="justify-content:flex-end">' + pay +
      '<span class="hint-line">' + esc(row.attended) + '/' + esc(row.per) + '</span></div></div>' +
      '</div>';
  }

  // ------------------------------------------------------------------ home
  function screenHome() {
    load('/api/manage/home/', function (data) {
      var month = data.month || {};
      var counts = data.counts || {};
      var groups = data.groups || [];
      var recent = data.recent || [];
      var html = '';

      html += '<div class="chips">' +
        '<span class="chip accent">' + esc(month.label) + '</span>' +
        '<span class="chip">' + esc((data.today || {}).label || '') + '</span>' +
        (data.center && data.center.demo ? '<span class="chip">بيانات تجريبية</span>' : '') +
        '</div>';

      if (isAssistant()) {
        html += shiftCardHTML(data.shift || {}, data.shift_month || {});
        html += '<div class="card" style="padding:10px 12px">' +
          '<button class="btn primary block" type="button" data-act="pay-scan">تحصيل بكارت الطالب (QR)</button>' +
          '</div>';
      } else {
        html += '<div class="grid-2">' +
          stat('إيراد الشهر', money(data.revenue)) +
          stat('مصروفات الشهر', money(data.expenses)) +
          stat('الصافي', money(data.net), '', 'primary') +
          stat('ناقصين الاشتراك', String(counts.unpaid || 0), 'طالب شهري') +
          '</div>';
        html += assistantsCardHTML(data.assistants_today || []);
      }

      html += '<div class="grid-3">' +
        mini(counts.students, 'طالب نشط') +
        mini(counts.groups, 'مجموعة') +
        mini(counts.present_today, 'حضور النهاردة') +
        '</div>';

      html += section('حصص النهاردة', groups.length
        ? '<div class="rows">' + groups.map(groupRow).join('') + '</div>'
        : empty('مفيش مجموعات ليها حصة النهاردة'), '');

      html += section('آخر الحركة', recent.length
        ? '<div class="rows">' + recent.map(function (item) {
            return '<div class="row"><div class="main"><div class="title" style="font-weight:600">' + esc(item.text) + '</div>' +
              '<div class="sub">' + esc((item.date || {}).label || '') + '</div></div></div>';
          }).join('') + '</div>'
        : empty('مفيش حركة مسجلة لسه'), '');

      setView(html);
    });
  }

  // ---------------------------------------------- the assistant's own attendance
  /* Two buttons on his home screen. The server stamps the time and owns the
     row, so a phone with the wrong clock cannot move his day. */
  function shiftCardHTML(shift, month) {
    var state = shift.state || 'none';
    var line = state === 'in'
      ? 'حضورك اتسجل النهاردة الساعة ' + esc(shift.open_since)
      : state === 'out'
        ? 'خلصت النهاردة — ' + esc(shift.hours_text || '0') + ' ساعة. لو رجعت تاني اضغط حضور.'
        : 'لسه مسجلتش حضور النهاردة.';
    var html = '<div class="card form">' +
      '<div class="field-label">حضوري النهاردة</div>' +
      '<div class="hint-line" style="font-size:14px">' + line + '</div>' +
      '<div class="grid-2" style="margin-top:10px">' +
      '<button class="btn block' + (state === 'in' ? '' : ' primary') + '" type="button" data-act="shift-in"' +
      (state === 'in' ? ' disabled' : '') + '>تسجيل حضور</button>' +
      '<button class="btn block' + (state === 'in' ? ' primary' : '') + '" type="button" data-act="shift-out"' +
      (state === 'in' ? '' : ' disabled') + '>تسجيل انصراف</button>' +
      '</div>' +
      '<div id="shift-msg"></div>' +
      '<div class="grid-3" style="margin-top:10px">' +
      mini(month.days || 0, 'يوم حضور') +
      mini(month.hours_text || '0', 'ساعة') +
      mini(month.avg_in || '—', 'متوسط الحضور') +
      '</div>' +
      (month.late_days
        ? '<div class="hint-line">متأخر في ' + esc(month.late_days) + ' يوم' +
          (month.late_avg ? ' بمتوسط ' + esc(month.late_avg) + ' دقيقة' : '') + '</div>'
        : '') +
      '</div>';
    return html;
  }

  function doShift(kind) {
    var msg = $('shift-msg');
    if (msg) { msg.innerHTML = '<div class="hint-line">بنسجّل…</div>'; }
    api('/api/manage/assistant/' + kind + '/', { method: 'POST', body: { device: deviceName() } },
      function (err, status, data) {
        if (err) { toast('التسجيل محتاج نت — جرّب لما الشبكة ترجع'); if (msg) { msg.innerHTML = ''; } return; }
        if (status === 401) { sessionEnded(); return; }
        if (status !== 200 || !data) {
          toast((data && data.error) || 'تعذّر التسجيل');
          if (msg) { msg.innerHTML = ''; }
          return;
        }
        toast(data.message || 'تم');
        history = [];
        setTab('home');
        screenHome();
      });
  }

  /* The manager's list: who is in today, and each one's month. */
  function assistantsCardHTML(rows) {
    if (!rows || !rows.length) { return ''; }
    var body = rows.map(function (row) {
      var t = row.today || {};
      var m = row.month || {};
      var pill = t.state === 'in' ? badge('داخل من ' + t.open_since, 'ok')
        : t.state === 'out' ? badge('خرج ' + t.out, 'neutral')
          : badge('لسه مسجلش', 'warn');
      return '<div class="row tap" data-act="assistant" data-id="' + esc(row.id) + '">' +
        '<div class="main"><div class="title">' + esc(row.name) + '</div>' +
        '<div class="sub">' + esc(m.days || 0) + ' يوم الشهر ده · ' + esc(m.hours_text || '0') + ' ساعة</div></div>' +
        '<div class="side"><div class="pill-row" style="justify-content:flex-end">' + pill + '</div></div>' +
        '</div>';
    }).join('');
    return section('المساعدين النهاردة', '<div class="rows">' + body + '</div>',
      '<button class="btn small" type="button" data-act="assistants">الكل</button>');
  }

  function screenAssistants() {
    load('/api/manage/assistants/', function (data) {
      var rows = data.assistants || [];
      var month = data.month || {};
      var html = subHead('حضور المساعدين') +
        '<div class="chips"><span class="chip accent">' + esc(month.label || '') + '</span></div>';
      html += assistantsCardHTML(rows) || '<div class="card">' + empty('مفيش حسابات مساعدين. اعمل واحد من صفحة الحسابات على المتصفح.') + '</div>';
      html += section('إزاي بيتسجل', '<div class="hint-line">المساعد بيدخل بحسابه ويضغط «تسجيل حضور» و«تسجيل انصراف». ' +
        'في آخر كل شهر بيوصلك إشعار بملخص الشهر في تبويب الإشعارات.</div>');
      setView(html);
    });
  }

  function openAssistant(id) {
    show(function () {
      load('/api/manage/assistants/' + id + '/', function (data) {
        var m = data.month || {};
        var log = data.log || [];
        var html = subHead((data.assistant || {}).name || 'مساعد') +
          '<div class="chips"><span class="chip accent">' + esc(m.label || '') + '</span>' +
          (m.shift_start ? '<span class="chip">بداية الشغل ' + esc(m.shift_start) + '</span>' : '') +
          '</div>' +
          '<div class="grid-2">' +
          stat('أيام الحضور', String(m.days || 0)) +
          stat('إجمالي الساعات', m.hours_text || '0') +
          stat('متوسط الحضور', m.avg_in || '—') +
          stat('التأخير', m.late_days ? m.late_days + ' يوم' : '—', m.late_avg ? 'متوسط ' + m.late_avg + ' دقيقة' : '') +
          '</div>' +
          (m.missing ? '<div class="alert warn">' + esc(m.missing) + ' يوم من غير انصراف — بيتحسب صفر ساعات.</div>' : '') +
          section('السجل', log.length
            ? '<div class="rows">' + log.map(function (row) {
                return '<div class="row"><div class="main">' +
                  '<div class="title" style="font-weight:600">' + esc(row.weekday) + ' ' + esc(row.date_label) + '</div>' +
                  '<div class="sub">حضور ' + esc(row.in) + (row.out ? ' · انصراف ' + esc(row.out) : ' · من غير انصراف') + '</div>' +
                  '</div><div class="side"><div class="pill-row" style="justify-content:flex-end">' +
                  badge(row.open ? 'مفتوح' : row.hours_text + ' ساعة', row.open ? 'warn' : 'ok') +
                  '</div></div></div>';
              }).join('') + '</div>'
            : empty('مفيش حضور في الشهر ده'));
        setView(html);
      });
    });
  }

  // ------------------------------------------------------------ attendance
  function scanResultHTML(result) {
    if (!result) { return ''; }
    var data = result.data || {};
    var tone = 'bad';
    if (result.status === 200 && data.status === 'ok') { tone = 'ok'; }
    else if (result.status === 200 && data.status === 'already') { tone = 'warn'; }
    var extra = '';
    if (amount(data.collected) > 0) {
      extra = '<div class="hint-line" style="margin-top:3px;color:inherit">وتم تحصيل الحصة ' + esc(data.collected.label) + '</div>';
    }
    return '<div class="alert ' + tone + '">' + esc(data.message || 'تعذّر تسجيل الحضور') + extra + '</div>';
  }

  function screenAttendance() {
    load('/api/manage/groups/', function (data) {
      var groups = data.groups || [];
      var html = '';

      html += '<div class="card form">' +
        '<div class="field-label">تسجيل حضور بكود الطالب</div>' +
        '<div class="scan">' +
        '<input id="scan-code" type="text" inputmode="numeric" dir="ltr" placeholder="1001" autocomplete="off" spellcheck="false">' +
        '<button class="btn primary" id="scan-btn" type="button">حضور</button>' +
        '</div>' +
        (nativeScan()
          ? '<button class="btn camera" id="scan-camera" type="button">' +
            '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">' +
            '<path d="M3 8.5h3l1.6-2.2h8.8L18 8.5h3v10.5H3z"/><circle cx="12" cy="13.4" r="3.2"/></svg>' +
            '<span>مسح الكارت بالكاميرا</span></button>'
          : '') +
        '<button class="btn" id="bulk-toggle" type="button">مسح متتابع: سجّل كذا طالب مرة واحدة</button>' +
        '<div id="scan-queue"></div>' +
        '<div id="scan-result">' + scanResultHTML(state.lastScan) + '</div>' +
        '<div class="hint-line">اكتب كود الكارت أو رقم الطالب، أو امسحه بالكاميرا. الطالب اللي بيدفع بالحصة بيتحسب له تحصيل الحصة أوتوماتيك.</div>' +
        '</div>';

      html += section('كل المجموعات — ' + esc((data.today || {}).label || ''),
        groups.length ? '<div class="rows">' + groups.map(groupRow).join('') + '</div>'
          : empty('مفيش مجموعات. ضيف مجموعة من المتصفح الأول.'), '');

      setView(html);

      var input = $('scan-code');
      var button = $('scan-btn');
      function run() {
        var code = String(input.value || '').trim();
        if (!code) { toast('اكتب كود الطالب'); input.focus(); return; }
        if (state.bulkMode) {
          if (state.scanQueue.indexOf(code) < 0) { state.scanQueue.push(code); }
          input.value = '';
          paintQueue();
          input.focus();
          return;
        }
        state.lastScanCode = code;
        button.disabled = true;
        // Sent with api() and not send(): send() turns a dead connection into the
        // full-screen "مفيش اتصال" page, which killed the offline answer. A scan
        // made with no server is answered from the phone's copy and queued.
        api('/api/manage/attendance/scan/', { method: 'POST', body: { code: code } },
          function (err, status, body) {
          button.disabled = false;
          if (err) { offlineScan(code); return; }              // no server: answer from the phone
          if (status === 401) { sessionEnded(); return; }
          if (status === 403) {
            sessionEnded((body && body.error) || 'الحساب ده مش حساب إدارة.');
            return;
          }
          state.online = true;
          state.lastScan = { status: status, data: body || {} };
          groupsCache = null;
          renderScan(state.lastScan);
          if (body && body.group) { patchGroupRow(body.group); }
          paintSync();
          toast((body && body.message) || 'تم');
        });
      }
      button.onclick = run;
      input.onkeydown = function (event) {
        if (event.key === 'Enter' || event.keyCode === 13) { event.preventDefault(); run(); }
      };
      var camera = $('scan-camera');
      if (camera) { camera.onclick = function () { nativeScan().scan(); }; }

      // Bulk mode: every card goes into a list, one button records the lot.
      var toggle = $('bulk-toggle');
      function paintQueue() {
        var box = $('scan-queue');
        if (!box) { return; }
        if (!state.scanQueue.length) { box.innerHTML = ''; return; }
        box.innerHTML =
          '<div class="card" style="margin-top:8px"><div class="card-head" style="padding:8px 10px">' +
          '<b>' + state.scanQueue.length + ' كارت في القائمة</b>' +
          '<span class="spacer"></span>' +
          '<button class="btn small" id="bulk-clear" type="button">مسح القائمة</button></div>' +
          '<div class="rows">' + state.scanQueue.map(function (item) {
            return '<div class="row"><div class="main"><div class="title" dir="ltr">' + esc(item) + '</div></div>' +
              '<button class="btn small" type="button" data-queue-remove="' + esc(item) + '">شيل</button></div>';
          }).join('') + '</div>' +
          '<div style="padding:10px"><button class="btn primary block" id="bulk-submit" type="button">' +
          'سجّل حضور ' + state.scanQueue.length + ' طالب</button></div></div>';
        var submit = $('bulk-submit');
        if (submit) { submit.onclick = submitQueue; }
        var clear = $('bulk-clear');
        if (clear) { clear.onclick = function () { state.scanQueue = []; paintQueue(); }; }
        var removes = box.querySelectorAll('[data-queue-remove]');
        for (var i = 0; i < removes.length; i++) {
          removes[i].onclick = function () {
            var code = this.getAttribute('data-queue-remove');
            state.scanQueue = state.scanQueue.filter(function (item) { return item !== code; });
            paintQueue();
          };
        }
      }
      function paintToggle() {
        toggle.textContent = state.bulkMode
          ? 'مسح متتابع شغّال — كل كارت بيتضاف للقائمة'
          : 'مسح متتابع: سجّل كذا طالب مرة واحدة';
        toggle.className = 'btn' + (state.bulkMode ? ' primary' : '');
      }
      function submitQueue() {
        var codes = state.scanQueue.slice();
        if (!codes.length) { toast('القائمة فاضية'); return; }
        var submit = $('bulk-submit');
        if (submit) { submit.disabled = true; }
        api('/api/manage/attendance/scan-bulk/', { method: 'POST', body: { codes: codes } },
          function (err, status, body) {
            if (err) {
              codes.forEach(function (code) { offlineScan(code); });
              state.scanQueue = [];
              paintQueue();
              toast('مفيش اتصال: التسجيلات اتخزنت وهتترفع لما النت يرجع');
              return;
            }
            if (status === 401) { sessionEnded(); return; }
            if (status === 403) { sessionEnded((body && body.error) || 'الحساب ده مش حساب إدارة.'); return; }
            state.online = true;
            state.scanQueue = [];
            groupsCache = null;
            paintQueue();
            var rows = (body && body.results) || [];
            var bad = rows.filter(function (row) { return row.status !== 'ok'; });
            state.lastScan = {
              status: bad.length ? 409 : 200,
              data: {
                status: bad.length ? 'bulk_partial' : 'ok',
                message: 'تم تسجيل ' + ((body && body.ok) || 0) + ' من ' + ((body && body.count) || rows.length) +
                  (bad.length ? ' — ' + bad.length + ' كارت ماسجلش: ' + bad.map(function (r) {
                    return r.code + ' (' + r.label + ')';
                  }).join('، ') : '')
              }
            };
            renderScan(state.lastScan);
            paintSync();
            toast(state.lastScan.data.message);
            // the group counters changed: redraw the screen from the server
            if (typeof refreshCurrent === 'function') { refreshCurrent(); }
          });
      }
      if (toggle) {
        paintToggle();
        toggle.onclick = function () {
          state.bulkMode = !state.bulkMode;
          paintToggle();
          if (input) { input.focus(); }
        };
      }
      paintQueue();

      // The camera answer comes back to window.onNativeScan, which submits it here.
      state.scanSubmit = run;
    });
  }

  // ------------------------------------------------------------ group sheet
  function openGroup(id) {
    show(function () {
      load('/api/manage/groups/' + id + '/', function (data) { renderGroupSheet(id, data); });
    });
  }

  function rosterRow(row) {
    var statusBadge = row.status === 'present' ? badge('حاضر', 'ok')
      : row.status === 'makeup' ? badge('تعويض', 'warn')
      : badge('غايب', 'neutral');
    var payBadge = row.paid === true ? badge('مدفوع', 'ok')
      : row.paid === false ? badge('ناقص اشتراك', 'bad')
      : badge('بالحصة', 'neutral');
    var actions;
    if (row.status) {
      actions = '<button class="btn small" type="button" data-act="del-att" data-id="' + esc(row.record_id) +
        '" data-group="' + esc(row.group_id) + '">حذف</button>';
    } else {
      actions = '<button class="btn small primary" type="button" data-act="mark" data-id="' + esc(row.id) +
        '" data-group="' + esc(row.group_id) + '" data-status="present">حضور</button>' +
        '<button class="btn small" type="button" data-act="mark" data-id="' + esc(row.id) +
        '" data-group="' + esc(row.group_id) + '" data-status="makeup">تعويض</button>';
    }
    var collected = amount(row.collected) > 0 ? badge('تحصيل ' + row.collected.label, 'ok') : '';
    return '<div class="row" id="srow-' + esc(row.id) + '"><div class="main">' +
      '<div class="title">' + esc(row.name) + '</div>' +
      '<div class="sub">كود ' + esc(row.code) + ' • حضور ' + esc(row.attended) + '/' + esc(row.per) + '</div>' +
      '<div class="meta">' + statusBadge + payBadge + collected + '</div>' +
      '</div><div class="side"><div class="actions">' + actions + '</div></div></div>';
  }

  function renderGroupSheet(id, data) {
    var group = data.group || {};
    var rows = data.rows || [];
    state.candidates = data.candidates || [];
    state.sheetGroup = id;
    var stats = data.stats || {};
    var html = subHead('حصة المجموعة');

    html += '<div class="card form">' +
      '<div class="pill-row"><div class="sub-title">' + esc(group.name) + '</div>' +
      '<span class="badge ' + ((stats.total && stats.present >= stats.total) ? 'ok' : 'neutral') + '" id="group-badge">' +
      esc((stats.present || 0) + ' حاضر من ' + (stats.total || 0)) + '</span>' +
      '</div>' +
      '<div class="kv">' +
      cell('المدرس', group.teacher) + cell('الميعاد', group.time) +
      cell('المرحلة والسنة', group.school_label || '—') +
      cell('الأيام', group.days) + cell('سعر الحصة', money(group.session_price)) +
      '</div>' +
      '<div class="hint-line">حصة يوم ' + esc((data.date || {}).label || '') + '</div>' +
      '</div>';

    html += section('الطلاب (' + rows.length + ')',
      rows.length ? '<div class="rows roster" id="roster-rows">' + rows.map(rosterRow).join('') + '</div>'
        : empty('مفيش طلاب في المجموعة دي'), '');

    html += '<button class="btn primary block" type="button" data-act="enroll-open" style="margin-top:10px">+ إضافة طالب للمجموعة</button>';

    setView(html);
  }

  // Adding a student to this class, from the class itself.
  function openEnroll(groupId) {
    var rows = state.candidates || [];
    var html = subHead('إضافة طالب للمجموعة');
    html += '<div class="card">' +
      '<div class="hint-line">اختار الطالب، وهيتضاف للمجموعة دي على طول. اللي في المجموعة بالفعل مش ظاهر هنا.</div>' +
      '</div>';
    html += section('الطلاب اللي مش في المجموعة (' + rows.length + ')',
      rows.length
        ? '<div class="rows">' + rows.map(function (row) {
            return '<div class="row tap" data-act="enroll" data-id="' + esc(row.id) + '" data-group="' + esc(groupId) + '">' +
              '<div class="main"><div class="title">' + esc(row.name) + '</div>' +
              '<div class="sub">كود ' + esc(row.code) + (row.group ? ' • ' + esc(row.group) : '') + '</div></div>' +
              '<div class="side">' +
                (item.can_join === false
                  ? '<span class="badge neutral">مرحلة مختلفة</span>'
                  : '<span class="badge ok">ضم</span>') +
              '</div></div>';
          }).join('') + '</div>'
        : empty('كل الطلاب في المجموعة دي بالفعل'), '');
    setView(html);
  }

  function enrollStudent(groupId, studentId) {
    send('/api/manage/groups/' + groupId + '/enroll/', { student_id: Number(studentId) }, function (code, data) {
      if (code === 200 && data && data.ok) {
        groupsCache = null;
        toast(data.message || 'تم الضم');
        if (data.warning) { toast(data.warning); }
        history.pop();
        openGroup(groupId);
      } else {
        toast((data && data.error) || 'تعذّر ضم الطالب');
      }
    });
  }

  // The sheet's numbers come back with the answer, so the screen is patched in
  // place: no page reload and no scroll jump.
  function patchSheet(groupId, stats, row) {
    var box = $('group-badge');
    if (box && stats) {
      box.textContent = (stats.present || 0) + ' حاضر من ' + (stats.total || 0);
      box.className = 'badge ' + ((stats.total && stats.present >= stats.total) ? 'ok' : 'neutral');
    }
    if (row) {
      var line = $('srow-' + row.id);
      if (line) { line.outerHTML = rosterRow(row); }
    }
    groupsCache = null;
    if (!row) { refreshSheetSilently(groupId); }
  }

  function refreshSheetSilently(groupId) {
    fetchJSON('/api/manage/groups/' + groupId + '/', function (data) {
      var rows = data.rows || [];
      var box = $('roster-rows');
      if (box) { box.innerHTML = rows.map(rosterRow).join(''); }
      var badgeBox = $('group-badge');
      var stats = data.stats || {};
      if (badgeBox) {
        badgeBox.textContent = (stats.present || 0) + ' حاضر من ' + (stats.total || 0);
        badgeBox.className = 'badge ' + ((stats.total && stats.present >= stats.total) ? 'ok' : 'neutral');
      }
    });
  }

  function markAttendance(groupId, studentId, status, button) {
    if (button) { button.disabled = true; }
    send('/api/manage/groups/' + groupId + '/mark/', { student_id: Number(studentId), status: status },
      function (code, data) {
        if (code === 200 && data && data.ok) {
          toast(data.created ? 'تم تسجيل الحضور' : 'مسجل حضور بالفعل النهاردة');
          patchSheet(groupId, data.stats, data.row);
        } else {
          if (button) { button.disabled = false; }
          toast((data && data.error) || 'تعذّر تسجيل الحضور');
        }
      });
  }

  function deleteAttendance(groupId, recordId, button) {
    if (button) { button.disabled = true; }
    send('/api/manage/attendance/' + recordId + '/delete/', {}, function (code, data) {
      if (code === 200) {
        toast((data && data.message) || 'تم الحذف');
        patchSheet(groupId, null, null);
      } else {
        if (button) { button.disabled = false; }
        toast((data && data.error) || 'تعذّر الحذف');
      }
    });
  }

  // ---------------------------------------------------------------- students
  function screenStudents() {
    var path = '/api/manage/students/';
    if (state.query) { path += '?q=' + encodeURIComponent(state.query); }
    load(path, function (data) {
      var rows = data.rows || [];
      var html = '';

      html += '<div class="card form">' +
        '<div class="scan">' +
        '<input id="student-q" type="text" placeholder="اسم الطالب أو الكود أو الموبايل" autocomplete="off" value="' + esc(state.query) + '">' +
        '<button class="btn" id="student-search" type="button">بحث</button>' +
        '</div>' +
        '<div class="actions-row">' +
        '<button class="btn primary" type="button" data-act="new-student">+ طالب جديد</button>' +
        '</div>' +
        '<div class="hint-line">' + esc(count(rows.length, 'طالب واحد', 'طالبين', 'طلاب', 'طالب')) +
        (state.query ? ' في نتيجة البحث' : '') + ' • إجمالي ' + esc(data.total) + '</div>' +
        '</div>';

      html += section('الطلاب', rows.length
        ? '<div class="rows">' + rows.map(studentRow).join('') + '</div>'
        : empty(state.query ? 'مفيش طالب بالاسم أو الكود ده' : 'مفيش طلاب مسجلين لسه'), '');

      setView(html);

      // The classes sit on the same screen as the students: this is the admin
      // view of the center, a list of the groups and a list of the students.
      fetchJSON('/api/manage/groups/', function (groupsData) {
        var groups = (groupsData && groupsData.groups) || [];
        if (!groups.length || !$('student-q')) { return; }   // the screen moved on
        var holder = document.createElement('div');
        holder.innerHTML = section('المجموعات (' + groups.length + ')',
          '<div class="hint-line" style="padding:6px 10px">دوس على أي مجموعة عشان تضيف طالب أو تسجّل حضور.</div>' +
          '<div class="rows">' + groups.map(groupRow).join('') + '</div>', '');
        $('view').appendChild(holder);
      });

      var input = $('student-q');
      var timer = null;
      function search() {
        state.query = String(input.value || '').trim();
        refreshCurrent();
      }
      $('student-search').onclick = search;
      input.onkeydown = function (event) {
        if (event.key === 'Enter' || event.keyCode === 13) { event.preventDefault(); search(); }
      };
      input.oninput = function () {
        window.clearTimeout(timer);
        timer = window.setTimeout(function () {
          if (String(input.value || '').trim() === state.query) { return; }
          state.query = String(input.value || '').trim();
          refreshCurrent();
        }, 450);
      };
    });
  }

  function openStudent(id) {
    show(function () {
      load('/api/manage/students/' + id + '/', function (data) { renderStudent(id, data); });
    });
  }

  function subjectNames(student) {
    var rows = student.subjects || [];
    if (!rows.length) { return student.group || 'من غير مواد'; }
    return rows.map(function (row) { return row.name; }).join('، ');
  }

  function subjectList(student) {
    var rows = student.subjects || [];
    if (!rows.length) { return empty('الطالب مش متسجل في أي مادة'); }
    return '<div class="rows">' + rows.map(function (row) {
      var paid = row.paid === null
        ? badge('بالحصة', 'neutral')
        : (row.paid ? badge('مدفوع', 'ok') : badge('غير مدفوع', 'bad'));
      return '<div class="row"><div class="main">' +
        '<div class="title">' + esc(row.name) + (row.main ? ' <span class="sub">(الأساسية)</span>' : '') + '</div>' +
        '<div class="sub">اشتراك الشهر ' + esc(money(row.due)) + ' • ' + esc(row.per) + ' حصة</div>' +
        '<div class="meta" style="margin-top:4px">' + paid + '</div></div>' +
        '<div class="side">' +
        (student.pay_type === 'month' && row.paid === false
          ? '<button class="btn small primary" type="button" data-act="collect" data-id="' + esc(student.id) +
            '" data-group="' + esc(row.id) + '">تحصيل</button>'
          : '') +
        '</div></div>';
    }).join('') + '</div>';
  }

  function renderStudent(id, data) {
    var student = data.student || {};
    var payments = data.payments || [];
    var records = data.attendance || [];
    var month = data.month || {};
    var html = subHead('ملف الطالب');

    html += '<div class="card form">' +
      '<div class="pill-row"><div class="sub-title">' + esc(student.name) + '</div>' +
      badge('كود ' + student.code, 'neutral') +
      (student.active ? '' : badge('موقوف', 'bad')) +
      '</div>' +
      '<div class="kv">' +
      cell('المواد', subjectNames(student)) +
      cell('المدرس', student.teacher) +
      cell('نوع الدفع', student.pay_label) +
      cell('موبايل الطالب', student.phone) +
      cell('موبايل ولي الأمر', student.guardian_phone) +
      cell('مدفوع حتى', student.paid_through_label || 'لا') +
      cell('المرحلة والسنة', student.school_label || '—') +
      '</div>' +
      '<div class="divider"></div>' +
      '<div class="kv">' +
      cell('حضور ' + month.label, esc(student.attended) + ' من ' + esc(student.per)) +
      cell('الباقي', String(student.remaining)) +
      cell('اشتراك الشهر', money(student.due_total || student.monthly_fee)) +
      cell('إجمالي المدفوع', money(data.paid_total)) +
      '</div>' +
      '</div>';

    html += section('المواد والاشتراك', subjectList(student));

    html += '<div class="actions-row">' +
      (student.pay_type === 'month'
        ? '<button class="btn primary" type="button" data-act="collect" data-id="' + esc(student.id) + '">تحصيل اشتراك ' + esc(month.label) + '</button>'
        : '') +
      '<button class="btn" type="button" data-act="pay-add" data-id="' + esc(student.id) + '">تسجيل دفعة</button>' +
      '<button class="btn" type="button" data-act="edit-student" data-id="' + esc(student.id) + '">تعديل البيانات</button>' +
      '</div>';

    html += section('آخر المدفوعات', payments.length
      ? '<div class="rows">' + payments.map(function (row) {
          return '<div class="row"><div class="main"><div class="title">' + esc(row.kind_label) + '</div>' +
            '<div class="sub">' + esc((row.date || {}).label) + (row.note ? ' • ' + esc(row.note) : '') + '</div></div>' +
            '<div class="side"><div class="amount">' + esc(money(row.amount)) + '</div></div></div>';
        }).join('') + '</div>'
      : empty('مفيش مدفوعات مسجلة'), '');

    html += section('آخر الحضور', records.length
      ? '<div class="rows">' + records.map(function (row) {
          return '<div class="row"><div class="main"><div class="title">' + esc((row.date || {}).label) + '</div>' +
            '<div class="sub">' + esc(row.group || '—') + (row.time ? ' • ' + esc(row.time) : '') + '</div></div>' +
            '<div class="side">' + badge(row.status_label, row.status === 'makeup' ? 'warn' : 'ok') + '</div></div>';
        }).join('') + '</div>'
      : empty('مفيش حضور مسجل'), '');

    setView(html);
  }

  function collectMonth(studentId, groupId, button) {
    if (button) { button.disabled = true; }
    var payload = { student_id: Number(studentId) };
    if (groupId) { payload.group_id = Number(groupId); }
    send('/api/manage/payments/collect/', payload, function (code, data) {
      if (code === 200 && data && data.ok) {
        toast(data.message || 'تم التحصيل');
        groupsCache = null;
        refreshCurrent();
      } else {
        if (button) { button.disabled = false; }
        toast((data && data.error) || 'تعذّر التحصيل');
      }
    });
  }

  // ------------------------------------------------------------- student form
  function openStudentForm(student) {
    show(function () {
      ensureGroups(function (groups) {
        ensureOptions(function (options) { renderStudentForm(student, groups, options); });
      });
    });
  }

  function optionTags(items, selected) {
    return items.map(function (item) {
      return '<option value="' + esc(item.value) + '"' + (item.value === selected ? ' selected' : '') + '>' +
        esc(item.label) + '</option>';
    }).join('');
  }

  function schoolStageOptions(options, selected) {
    var stages = (options && options.school_stages) || [];
    var html = '<option value="">— من غير مرحلة —</option>';
    html += stages.map(function (row) {
      return '<option value="' + esc(row.value) + '"' + (row.value === selected ? ' selected' : '') + '>' +
        esc(row.label) + '</option>';
    }).join('');
    return html;
  }

  function schoolGradeOptions(options, stage, selected) {
    var grades = ((options && options.school_grades) || {})[stage] || [];
    if (!stage) { return '<option value="">اختار المرحلة الأول</option>'; }
    var html = '<option value="">— من غير سنة —</option>';
    html += grades.map(function (row) {
      return '<option value="' + esc(row.value) + '"' + (row.value === selected ? ' selected' : '') + '>' +
        esc(row.label) + '</option>';
    }).join('');
    return html;
  }

  function groupOptions(groups, selectedId) {
    var html = '<option value="">— من غير مجموعة —</option>';
    html += groups.map(function (group) {
      return '<option value="' + esc(group.id) + '"' + (String(group.id) === String(selectedId) ? ' selected' : '') + '>' +
        esc(group.name) + '</option>';
    }).join('');
    return html;
  }

  function subjectChecks(groups, value) {
    var picked = {};
    if (value && value.subjects) {
      value.subjects.forEach(function (row) { picked[String(row.id)] = true; });
    } else if (value && value.group_id) {
      picked[String(value.group_id)] = true;
    }
    if (!groups.length) { return '<div class="sub">مفيش مواد مضافة لسه</div>'; }
    return groups.map(function (group) {
      var id = 'subj-' + group.id;
      return '<label class="check" for="' + id + '" style="display:flex;align-items:center;gap:8px;padding:4px 0">' +
        '<input id="' + id + '" type="checkbox" value="' + esc(group.id) + '"' +
        (picked[String(group.id)] ? ' checked' : '') + '>' +
        '<span>' + esc(group.name) + '</span></label>';
    }).join('');
  }

  function renderStudentForm(student, groups, options) {
    var editing = !!student;
    var value = student || { name: '', code: '', group_id: '', phone: '', guardian_phone: '',
      pay_type: 'month', session_price: { value: '0' }, monthly_fee: { value: '0' }, active: true };
    var html = subHead(editing ? 'تعديل بيانات الطالب' : 'طالب جديد');

    html += '<form class="card form" id="student-form">' +
      '<label class="field"><span class="field-label">اسم الطالب</span>' +
      '<input id="f-name" type="text" value="' + esc(value.name) + '" autocomplete="off"></label>' +

      '<label class="field"><span class="field-label">الكود</span>' +
      '<input id="f-code" type="text" dir="ltr" inputmode="numeric" value="' + esc(value.code) + '" autocomplete="off">' +
      '<span class="field-hint">' + (editing ? 'تقدر تغيّره، بشرط ما يكونش مستخدم لطالب تاني.' : 'سيبه فاضي والتطبيق هياخد الكود اللي بعده.') + '</span></label>' +

      '<label class="field"><span class="field-label">المرحلة الدراسية</span>' +
      '<select id="f-school-stage">' + schoolStageOptions(options, value.school_stage) + '</select></label>' +

      '<label class="field"><span class="field-label">السنة الدراسية</span>' +
      '<select id="f-school-grade">' + schoolGradeOptions(options, value.school_stage, value.school_grade) + '</select>' +
      '<span class="field-hint">اختار المرحلة الأول، والسنة بتظهر جواها.</span></label>' +

      '<label class="field"><span class="field-label">المادة الأساسية</span>' +
      '<select id="f-group">' + groupOptions(groups, value.group_id) + '</select>' +
      '<span class="field-hint">المادة اللي الكارت القديم من غير # بيسجل فيها.</span></label>' +

      '<div class="field"><span class="field-label">المواد اللي بيحضرها</span>' +
      '<div id="f-groups">' + subjectChecks(groups, value) + '</div>' +
      '<span class="field-hint">علّم على كل مادة بيحضرها. المادة الأساسية بتتضاف لوحدها.</span></div>' +

      '<div class="form-2">' +
      '<label class="field"><span class="field-label">موبايل الطالب</span>' +
      '<input id="f-phone" type="tel" dir="ltr" value="' + esc(value.phone) + '" autocomplete="off"></label>' +
      '<label class="field"><span class="field-label">موبايل ولي الأمر</span>' +
      '<input id="f-guardian" type="tel" dir="ltr" value="' + esc(value.guardian_phone) + '" autocomplete="off"></label>' +
      '</div>' +

      '<label class="field"><span class="field-label">نوع الدفع</span>' +
      '<select id="f-pay">' + optionTags(options.pay_types || [], value.pay_type) + '</select></label>' +

      '<div class="form-2">' +
      '<label class="field"><span class="field-label">قيمة الحصة</span>' +
      '<input id="f-session" type="number" inputmode="decimal" min="0" step="0.01" dir="ltr" value="' + esc(value.session_price && value.session_price.value) + '"></label>' +
      '<label class="field"><span class="field-label">اشتراك الشهر</span>' +
      '<input id="f-month" type="number" inputmode="decimal" min="0" step="0.01" dir="ltr" value="' + esc(value.monthly_fee && value.monthly_fee.value) + '"></label>' +
      '</div>' +

      (editing ? '<label class="field"><span class="field-label">حالة الطالب</span>' +
        '<select id="f-active">' +
        '<option value="1"' + (value.active ? ' selected' : '') + '>نشط</option>' +
        '<option value="0"' + (value.active ? '' : ' selected') + '>موقوف</option>' +
        '</select></label>' : '') +

      '<div id="form-error" class="alert bad" hidden></div>' +
      '<button class="btn primary block" type="submit" id="form-save">' + (editing ? 'حفظ التعديلات' : 'إضافة الطالب') + '</button>' +
      '</form>';

    setView(html);

    $('student-form').onsubmit = function (event) {
      event.preventDefault();
      var payload = {
        name: String($('f-name').value || '').trim(),
        code: String($('f-code').value || '').trim(),
        group_id: String($('f-group').value || ''),
        phone: String($('f-phone').value || '').trim(),
        guardian_phone: String($('f-guardian').value || '').trim(),
        pay_type: String($('f-pay').value || 'month'),
        school_stage: String(($('f-school-stage') || {}).value || ''),
        school_grade: String(($('f-school-grade') || {}).value || ''),
        session_price: String($('f-session').value || '0'),
        monthly_fee: String($('f-month').value || '0'),
        group_ids: []
      };
      var boxes = document.querySelectorAll('#f-groups input[type=checkbox]');
      for (var i = 0; i < boxes.length; i += 1) {
        if (boxes[i].checked) { payload.group_ids.push(Number(boxes[i].value)); }
      }
      if ($('f-active')) { payload.active = $('f-active').value === '1'; }
      var box = $('form-error');
      if (!payload.name) {
        box.textContent = 'اكتب اسم الطالب';
        box.hidden = false;
        return;
      }
      // A new student must say his stage and year: the class he joins has to be
      // the same stage and year. An older student keeps them optional.
      if (!editing && (!payload.school_stage || !payload.school_grade)) {
        box.textContent = 'اختار المرحلة الدراسية والسنة الدراسية الأول';
        box.hidden = false;
        return;
      }
      box.hidden = true;
      var button = $('form-save');
      button.disabled = true;
      button.textContent = 'بنحفظ...';
      var path = editing ? '/api/manage/students/' + student.id + '/' : '/api/manage/students/';
      send(path, payload, function (code, data) {
        button.disabled = false;
        button.textContent = editing ? 'حفظ التعديلات' : 'إضافة الطالب';
        if ((code === 200 || code === 201) && data && data.ok) {
          groupsCache = null;
          toast(data.message || 'تم الحفظ');
          state.query = '';
          history.pop();          // leave the form
          if (editing) { openStudent(student.id); }
          else { goTab('students'); }
        } else {
          box.textContent = (data && data.error) || 'تعذّر الحفظ';
          box.hidden = false;
        }
      });
    };
  }

  // -------------------------------------------------------------- payment form
  function openPaymentForm(student) {
    show(function () {
      ensureOptions(function (options) { renderPaymentForm(student, options); });
    });
  }

  function todayISO() {
    var now = new Date();
    var month = String(now.getMonth() + 1);
    var day = String(now.getDate());
    if (month.length < 2) { month = '0' + month; }
    if (day.length < 2) { day = '0' + day; }
    return now.getFullYear() + '-' + month + '-' + day;
  }

  function renderPaymentForm(student, options) {
    var html = subHead('تسجيل دفعة');
    html += '<form class="card form" id="pay-form">' +
      '<div class="hint-line">دفعة للطالب: <b>' + esc(student.name) + '</b> — كود ' + esc(student.code) + '</div>' +
      '<label class="field"><span class="field-label">المبلغ</span>' +
      '<input id="p-amount" type="number" inputmode="decimal" min="0" step="0.01" dir="ltr" value="' +
      esc((student.monthly_fee && student.monthly_fee.value) || '0') + '"></label>' +
      '<label class="field"><span class="field-label">نوع الدفعة</span>' +
      '<select id="p-kind">' + optionTags(options.payment_kinds || [], 'month') + '</select></label>' +
      '<div class="hint-line">التاريخ: النهاردة — بيتسجل لوحده</div>' +
      '<label class="field"><span class="field-label">ملاحظة</span>' +
      '<input id="p-note" type="text" placeholder="اختياري" autocomplete="off"></label>' +
      '<div id="pay-error" class="alert bad" hidden></div>' +
      '<button class="btn primary block" type="submit" id="pay-save">تسجيل الدفعة</button>' +
      '</form>';
    setView(html);

    $('pay-form').onsubmit = function (event) {
      event.preventDefault();
      var box = $('pay-error');
      var button = $('pay-save');
      var payload = {
        student_id: Number(student.id),
        amount: String($('p-amount').value || ''),
        kind: String($('p-kind').value || 'other'),
        note: String($('p-note').value || '').trim()
      };
      button.disabled = true;
      send('/api/manage/payments/add/', payload, function (code, data) {
        button.disabled = false;
        if (code === 201 && data && data.ok) {
          toast(data.message || 'تم تسجيل الدفعة');
          groupsCache = null;
          history.pop();
          openStudent(student.id);
        } else {
          box.textContent = (data && data.error) || 'تعذّر تسجيل الدفعة';
          box.hidden = false;
        }
      });
    };
  }

  // ------------------------------------------------------------- pay by card
  /* The assistant at the desk takes the subscription: he scans the student's
     card, the screen says who he is and which month he still owes, one button
     records it and it lands in today's revenue. */
  function openScanPay() {
    show(function () { renderScanPay(null); });
  }

  function lookupPay(code) {
    var box = $('pay-found');
    if (box) { box.innerHTML = '<div class="hint-line">بندوّر على الكارت…</div>'; }
    api('/api/manage/payments/scan/', { method: 'POST', body: { code: code } },
      function (err, status, body) {
        if (err) {
          if (box) { box.innerHTML = ''; }
          toast('الدفع محتاج نت — مفيش اتصال بالسيرفر');
          return;
        }
        if (status === 401) { sessionEnded(); return; }
        if (status === 403) {
          sessionEnded((body && body.error) || 'الحساب ده مش حساب إدارة.');
          return;
        }
        if (status === 200 && body && body.status === 'ok') { renderScanPay(body); return; }
        if (box) { box.innerHTML = ''; }
        toast((body && body.message) || 'الكارت مش معروف');
      });
  }

  function renderScanPay(found) {
    if (!found) {
      var html = subHead('تحصيل بكارت الطالب') +
        '<div class="card form">' +
        '<div class="hint-line">امسح كارت الطالب بالـQR وقت ما تستلم الاشتراك — هتلاقي اللي عليه والشهر اللي عليه، وتقدر تسجّل الدفعة على طول.</div>' +
        '<div class="scan">' +
        '<input id="pay-code" type="text" inputmode="numeric" dir="ltr" placeholder="1001" autocomplete="off" spellcheck="false">' +
        '<button class="btn primary" id="pay-find" type="button">بحث</button>' +
        '</div>' +
        (nativeScan()
          ? '<button class="btn camera block" id="pay-camera" type="button">امسح الكارت بالكاميرا</button>'
          : '') +
        '<div id="pay-found"></div>' +
        '</div>';
      setView(html);

      var input = $('pay-code');
      function find() {
        var code = String(input.value || '').trim();
        if (!code) { toast('امسح الكارت أو اكتب الكود'); input.focus(); return; }
        state.lastPayCode = code;
        lookupPay(code);
      }
      state.scanSubmit = find;
      $('pay-find').onclick = find;
      input.onkeydown = function (event) {
        if (event.key === 'Enter' || event.keyCode === 13) { event.preventDefault(); find(); }
      };
      var camera = $('pay-camera');
      if (camera) { camera.onclick = function () { nativeScan().scan(); }; }
      return;
    }

    var student = found.student || {};
    var group = found.group || {};
    var months = found.months || [];
    var paidNow = found.paid === true;
    var body = subHead('تحصيل بكارت الطالب') +
      '<div class="card form">' +
      '<div class="hint-line">الطالب: <b>' + esc(student.name || '') + '</b> — كود ' + esc(student.code || '') + '</div>' +
      '<div class="chips" style="margin:6px 0 10px">' +
      badge(group.name || 'بدون مادة', 'neutral') +
      (paidNow ? badge('الشهر ده مدفوع', 'ok') : badge('عليه ' + ((found.month || {}).label || 'الشهر'), 'warn')) +
      '</div>' +
      '<label class="field"><span class="field-label">الشهر</span>' +
      '<select id="pay-month">' +
      months.map(function (row) {
        return '<option value="' + esc(row.key) + '"' + (row.key === (found.month || {}).key ? ' selected' : '') + '>' +
          esc(row.label) + (row.paid ? ' — مدفوع' : ' — عليه') + '</option>';
      }).join('') +
      '</select></label>' +
      '<label class="field"><span class="field-label">المبلغ</span>' +
      '<input id="pay-amount" type="number" inputmode="decimal" min="0" step="0.01" dir="ltr" value="' +
      esc((found.fee && found.fee.value) || '0') + '"></label>' +
      '<div class="hint-line">التاريخ: النهاردة — بيتسجل لوحده</div>' +
      '<div id="pay-error" class="alert bad" hidden></div>' +
      '<button class="btn primary block" type="button" id="pay-save">تسجيل الدفعة</button>' +
      '<button class="btn block" type="button" id="pay-again" style="margin-top:8px">امسح كارت تاني</button>' +
      '</div>';
    setView(body);

    $('pay-again').onclick = function () { renderScanPay(null); };
    $('pay-save').onclick = function () {
      var box = $('pay-error');
      var button = $('pay-save');
      var payload = {
        student_id: Number(student.id),
        amount: String($('pay-amount').value || ''),
        month: String($('pay-month').value || '')
      };
      if (found.group_id) { payload.group_id = Number(found.group_id); }
      button.disabled = true;
      button.textContent = 'بنسجّل…';
      send('/api/manage/payments/collect/', payload, function (code, data) {
        button.disabled = false;
        button.textContent = 'تسجيل الدفعة';
        if ((code === 200 || code === 201) && data && data.ok) {
          groupsCache = null;
          toast(data.message || 'تم تسجيل الدفعة');
          history.pop();
          goTab('money');
        } else {
          box.textContent = (data && data.error) || 'تعذّر تسجيل الدفعة';
          box.hidden = false;
        }
      });
    };
  }

  // ------------------------------------------------------------------ money
  function screenMoney() {
    load('/api/manage/payments/', function (data) {
      var month = data.month || {};
      var unpaid = data.unpaid || [];
      var rows = data.rows || [];
      var html = '';

      html += '<div class="card" style="padding:10px 12px">' +
        '<div class="chips" style="margin:0 0 8px">' +
        '<span class="chip accent">' + esc(((data.today || {}).weekday || '') + ' ' + ((data.today || {}).label || '')) + '</span>' +
        '<span class="chip">' + esc((data.today || {}).count || 0) + ' دفعة النهاردة</span>' +
        '</div>' +
        '<div class="grid-3">' +
        mini(money((data.today || {}).total), 'إيراد النهاردة') +
        mini(money((data.today || {}).collected), 'تحصيل طلاب') +
        mini(money((data.today || {}).expenses), 'مصروفات النهاردة') +
        '</div>' +
        '<button class="btn primary block" type="button" data-act="pay-scan" style="margin-top:8px">تحصيل بكارت الطالب (QR)</button>' +
        '</div>';

      html += '<div class="chips"><span class="chip accent">' + esc(month.label) + '</span>' +
        '<span class="chip">' + esc(data.unpaid_count) + ' اشتراك ناقص</span></div>';

      html += '<div class="grid-3">' +
        mini(money(data.collected), 'محصّل الشهر') +
        mini(money(data.expenses), 'مصروفات') +
        mini(money(data.net), 'الصافي') +
        '</div>';

      html += section('اشتراكات ناقصة (' + unpaid.length + ')', unpaid.length
        ? '<div class="rows">' + unpaid.map(function (row) {
            return '<div class="row"><div class="main">' +
              '<div class="title">' + esc(row.name) + '</div>' +
              '<div class="sub">كود ' + esc(row.code) + (row.group ? ' • ' + esc(row.group) : '') +
      (row.school_label ? ' • ' + esc(row.school_label) : '') + '</div>' +
              '<div class="meta" style="display:flex;gap:5px;margin-top:4px">' +
              badge('اشتراك ' + money(row.monthly_fee), 'neutral') +
              (row.paid_through_label ? badge('دفع ' + row.paid_through_label, 'warn') : badge('ما دفعش', 'bad')) +
              '</div></div>' +
              '<div class="side"><button class="btn small primary" type="button" data-act="collect" data-id="' +
              esc(row.id) + '" data-group="' + esc(row.group_id) + '">تحصيل</button></div></div>';
          }).join('') + '</div>'
        : empty('كل الطلبة الشهرية دفعت اشتراك الشهر ده'), '');

      html += section('مدفوعات الشهر (' + rows.length + ')', rows.length
        ? '<div class="rows">' + rows.map(function (row) {
            return '<div class="row"><div class="main"><div class="title">' + esc(row.student) + '</div>' +
              '<div class="sub">' + esc(row.kind_label) + ' • ' + esc((row.date || {}).label) +
              (row.note ? ' • ' + esc(row.note) : '') + '</div></div>' +
              '<div class="side"><div class="amount">' + esc(money(row.amount)) + '</div></div></div>';
          }).join('') + '</div>'
        : empty('مفيش مدفوعات الشهر ده'), '');

      setView(html);
    });
  }

  // ---------------------------------------------------------------- reports
  function screenReports() {
    load('/api/manage/reports/', function (data) {
      var revenue = data.revenue || {};
      var expenses = data.expenses || {};
      var groups = data.groups || [];
      var absent = data.absent || [];
      var teachers = data.teachers || [];
      var html = '';

      html += '<div class="chips"><span class="chip accent">' + esc((data.month || {}).label) + '</span></div>';

      html += '<div class="grid-2">' +
        stat('إيراد الشهر', money(revenue.total)) +
        stat('مصروفات الشهر', money(expenses.total)) +
        stat('الصافي', money(data.net), '', 'primary') +
        stat('نسبة الحضور', String(data.attendance_rate || 0) + '%') +
        '</div>';

      html += section('المجموعات', groups.length
        ? '<div class="rows">' + groups.map(function (row) {
            var tone = row.rate >= 80 ? 'ok' : row.rate >= 50 ? 'warn' : 'bad';
            return '<div class="row"><div class="main"><div class="title">' + esc(row.group) + '</div>' +
              '<div class="sub">' + esc(row.teacher || 'من غير مدرس') + ' • ' +
              esc(count(row.days, 'يوم واحد', 'يومين', 'أيام', 'يوم')) +
              ' • حضور ' + esc(row.present) + ' / غياب ' + esc(row.absent) + '</div></div>' +
              '<div class="side">' + badge(esc(row.rate) + '%', tone) + '</div></div>';
          }).join('') + '</div>'
        : empty('مفيش مجموعات'), '');

      html += section('أكثر غياب', absent.length
        ? '<div class="rows">' + absent.map(function (row) {
            return '<div class="row"><div class="main"><div class="title">' + esc(row.student) + '</div>' +
              '<div class="sub">كود ' + esc(row.code) + '</div></div>' +
              '<div class="side">' + badge(esc(row.absent) + ' غياب', 'bad') + '</div></div>';
          }).join('') + '</div>'
        : empty('مفيش غياب مسجل'), '');

      html += section('المدرسين', teachers.length
        ? '<div class="rows">' + teachers.map(function (row) {
            return '<div class="row"><div class="main"><div class="title">' + esc(row.name) + '</div>' +
              '<div class="sub">' + esc(row.subject || '—') + ' • ' + esc(row.sessions) + ' حصة</div></div>' +
              '<div class="side"><div class="amount">' + esc(money(row.due)) + '</div></div></div>';
          }).join('') + '</div>'
        : empty('مفيش مدرسين مسجلين'), '');

      html += section('المصروفات', (expenses.rows || []).length
        ? '<div class="rows">' + expenses.rows.map(function (row) {
            return '<div class="row"><div class="main"><div class="title">' + esc(row.title) + '</div>' +
              '<div class="sub">' + esc((row.date || {}).label) + (row.category ? ' • ' + esc(row.category) : '') + '</div></div>' +
              '<div class="side"><div class="amount">' + esc(money(row.amount)) + '</div></div></div>';
          }).join('') + '</div>'
        : empty('مفيش مصروفات الشهر ده'), '');

      setView(html);
    });
  }

  // ------------------------------------------------------------------ events
  function signOut() {
    if (offline) { offline.clear(); }
    var token = state.token;
    state.token = '';
    store(KEY_TOKEN, null);
    if (token) { api('/api/manage/logout/', { method: 'POST', body: {} }, function () { }); }
    state.options = null;
    groupsCache = null;
    state.query = '';
    state.lastScan = null;
    showLogin();
  }

  function wire() {
    $('login-form').onsubmit = function (event) {
      event.preventDefault();
      var server = ServerAddr.resolve(state.server);
      var username = String($('username').value || '').trim();
      var password = String($('password').value || '');
      var box = $('login-error');
      var button = $('login-btn');

      function fail(message) {
        box.textContent = message;
        box.hidden = false;
        button.disabled = false;
        button.textContent = 'دخول';
      }

      if (!server) { fail('عنوان السيرفر مش مضبوط. امسح كود السيرفر من إعدادات السنتر.'); return; }
      if (!username || !password) { fail('اكتب اسم المستخدم وكلمة السر'); return; }

      state.server = server;
      store(KEY_SERVER, server);
      box.hidden = true;
      button.disabled = true;
      button.textContent = 'بنحاول...';

      api('/api/manage/login/', { method: 'POST', body: { username: username, password: password } },
        function (err, status, data) {
          if (err) { fail('مش قادر أوصل للسيرفر. اتأكد من العنوان والواي فاي.'); return; }
          if (status === 200 && data && data.token) {
            state.token = data.token;
            state.username = username;
            store(KEY_TOKEN, data.token);
            store(KEY_USER, username);
            state.manager = data.manager || null;
            state.center = data.center || null;
            store(KEY_MANAGER, JSON.stringify(state.manager || {}));
            store(KEY_CENTER, JSON.stringify(state.center || {}));
            state.options = null;
            groupsCache = null;
            state.query = '';
            state.lastScan = null;
            button.disabled = false;
            button.textContent = 'دخول';
            $('password').value = '';
            if (offline) { offline.clear(); }
            showShell();
            goTab('home');
            checkUpdate();
            ensureOptions(function () { });
            refreshSnapshot();
            return;
          }
          fail((data && data.error) || ('مش قادر أدخل (' + status + ')'));
        });
    };

    $('logout-btn').onclick = signOut;

    var scanServer = $('scan-server-btn');
    if (scanServer) {
      scanServer.onclick = function () {
        state.scanTarget = 'server';
        try { nativeScan().scan(); } catch (e) { toast('الكاميرا مش متاحة على الجهاز'); }
      };
    }

    var pill = $('sync-pill');
    if (pill) {
      pill.onclick = function () {
        toast('بزامن...');
        runSync(function (error) {
          if (error) { toast('مش قادر أوصل للسيرفر'); return; }
          refreshSnapshot(function () { toast('تمت المزامنة'); });
        });
      };
    }

    window.addEventListener('online', function () {
      state.online = true;
      armAutoSync();
    });
    window.addEventListener('offline', function () { state.online = false; paintSync(); });
    document.addEventListener('visibilitychange', function () {
      if (!document.hidden) { armAutoSync(); }
    });
    setInterval(function () { armAutoSync(); }, 60000);

    var tabs = document.querySelectorAll('.tab');
    for (var i = 0; i < tabs.length; i++) {
      tabs[i].onclick = function () { goTab(this.getAttribute('data-tab')); };
    }

    $('view').addEventListener('click', function (event) {
      var node = closestAttr(event.target, 'data-act');
      if (!node) { return; }
      var act = node.getAttribute('data-act');
      var id = node.getAttribute('data-id');
      var groupId = node.getAttribute('data-group');

      if (act === 'back') { goBack(); return; }
      if (act === 'group') { openGroup(id); return; }
      if (act === 'student') { openStudent(id); return; }
      if (act === 'mark') { markAttendance(groupId, id, node.getAttribute('data-status'), node); return; }
      if (act === 'del-att') { deleteAttendance(groupId, id, node); return; }
      if (act === 'collect') { collectMonth(id, node.getAttribute('data-group'), node); return; }
      if (act === 'new-student') { openStudentForm(null); return; }
      if (act === 'edit-student') {
        fetchJSON('/api/manage/students/' + id + '/', function (data) { openStudentForm(data.student); });
        return;
      }
      if (act === 'pay-add') {
        fetchJSON('/api/manage/students/' + id + '/', function (data) { openPaymentForm(data.student); });
        return;
      }
      if (act === 'pay-scan') { openScanPay(); return; }
      if (act === 'enroll-open') { openEnroll(node.getAttribute('data-group') || state.sheetGroup); return; }
      if (act === 'enroll') { enrollStudent(node.getAttribute('data-group'), id); return; }
      if (act === 'shift-in') { doShift('checkin'); return; }
      if (act === 'shift-out') { doShift('checkout'); return; }
      if (act === 'assistants') { show(screenAssistants); return; }
      if (act === 'assistant') { openAssistant(id); return; }
    });
  }

  // Answer from the native card scanner (MainActivity -> window.onNativeScan).
  window.onNativeScan = function (result) {
    if (!result) { return; }
    if (result.error === 'permission') {
      toast('التطبيق محتاج إذن الكاميرا. اسمح بالكاميرا من إعدادات الموبايل وجرّب تاني.');
      return;
    }
    if (result.error) { toast('الكاميرا مش متاحة على الجهاز، اكتب الكود بإيدك'); return; }
    if (result.cancelled || !result.code) { return; }
    if (state.scanTarget === 'server') {
      state.scanTarget = '';
      var address = ServerAddr.fromCode(result.code);
      if (!address) { toast('الكود ده مش كود سيرفر'); return; }
      state.server = address;
      store(KEY_SERVER, address);
      paintServerShown();
      toast('عنوان السيرفر اتغيّر: ' + address);
      return;
    }
    var input = $('scan-code') || $('pay-code');
    if (!input || !state.scanSubmit) { return; }   // not on a screen that takes a card
    input.value = String(result.code);
    state.scanSubmit();
  };

  // ------------------------------------------------------------------- start
  function start() {
    state.server = ServerAddr.resolve(read(KEY_SERVER));
    state.username = read(KEY_USER) || '';
    state.token = read(KEY_TOKEN) || '';
    try { state.manager = JSON.parse(read(KEY_MANAGER) || 'null'); } catch (e) { state.manager = null; }
    try { state.center = JSON.parse(read(KEY_CENTER) || 'null'); } catch (e) { state.center = null; }

    wire();

    if (state.server && state.token) {
      showShell();
      goTab('home');
      paintSync();
      checkUpdate();
      refreshSnapshot(function (ok) {
        if (ok) { runSync(); return; }  // whatever was queued while offline goes now
        if (state.server !== ServerAddr.DEFAULT) {
          // The server may have moved back to its own default address.
          state.server = ServerAddr.DEFAULT;
          store(KEY_SERVER, state.server);
          refreshSnapshot(function (okAgain) { if (okAgain) { runSync(); } });
        }
      });
    } else {
      showLogin();
    }
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', start);
  } else {
    start();
  }

  // -------------------------------------------------------------------------
  // notifications: numbered, inbox style, only what is new
  // -------------------------------------------------------------------------
  function noticeBadge(count) {
    var tab = document.querySelector('.tab[data-tab="notices"]');
    if (!tab) { return; }
    if (count > 0) { tab.setAttribute('data-badge', count > 9 ? '9+' : String(count)); }
    else { tab.removeAttribute('data-badge'); }
  }

  function renderNotices(feed, offline) {
    var items = feed.items || [];
    var waiting = Notices.unconfirmed(feed);
    var badge = Notices.unread(feed);
    var html = '<div class="card"><div class="card-head"><h2>الإشعارات</h2>' +
      '<span class="muted small">' + (badge ? badge + ' جديد' : 'مفيش جديد') + '</span></div>';
    if (offline) {
      html += '<div class="card-body small muted">مش متصل — دي آخر إشعارات وصلت للموبايل. أي حاجة لسه ما اتأكدتش من السيرفر معلّمة «لسه ما اتأكدش».</div>';
    }
    if (waiting.length) {
      html += '<div class="notice-list">';
      waiting.forEach(function (note) {
        html += '<div class="notice pending"><div class="n-title">' + esc(note.title) + '</div>' +
          '<div class="n-body">' + esc(note.body || '') + '</div>' +
          '<div class="n-meta">لسه ما اتأكدش · ' + esc(String(note.at || '').slice(0, 16).replace('T', ' ')) + '</div></div>';
      });
      html += '</div>';
    }
    if (!items.length && !waiting.length) {
      html += '<div class="empty">مفيش إشعارات لسه</div>';
    } else if (items.length) {
      html += '<div class="notice-list">';
      items.forEach(function (item) {
        var isNew = item.seq > (feed.readUpTo || 0);
        html += '<div class="notice' + (isNew ? ' unread' : '') + '">' +
          '<div class="n-title">' + esc(item.title) + '</div>' +
          '<div class="n-body">' + esc(item.body || '') + '</div>' +
          '<div class="n-meta">#' + item.seq + ' · ' + esc(String(item.at || '').slice(0, 16).replace('T', ' ')) + '</div>' +
          '</div>';
      });
      html += '</div>';
    }
    html += '</div>';
    setView(html);
    noticeBadge(badge);
  }

  function openNotices() {
    setTab('notices');
    var feed = Notices.load();
    renderNotices(feed, false);
    api(Notices.query(feed), {}, function (err, status, data) {
      if (err || status !== 200 || !data || !data.items) {
        var cached = Notices.load();
        renderNotices(cached, true);
        noticeBadge(Notices.unread(cached));
        return;
      }
      var merged = Notices.save(Notices.merge(Notices.load(), data));
      renderNotices(merged, false);
      if (Notices.unread(merged) > 0) {
        var upTo = Notices.newest(merged);
        api('/api/manage/notices/read/', { method: 'POST', body: { up_to: upTo } }, function (e2, s2, d2) {
          if (e2 || s2 !== 200 || !d2) { return; }
          var read = Notices.load();
          read.readUpTo = Math.max(read.readUpTo || 0, d2.read_up_to || 0);
          Notices.save(read);
          noticeBadge(Notices.unread(read));
        });
      }
    });
  }

})();
